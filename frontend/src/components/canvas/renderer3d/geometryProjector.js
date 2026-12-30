/**
 * M1.1 & M1.2-2 空间几何与布局编辑双向投影器（纯函数，零 DOM 依赖 · 归属：组长）
 * 职责：
 * 1. 正向：将后端 /api/floorplan ({ structure, rooms, furniture }) 投影为 NeonPlan 3D 的 building JSON；
 *    - 自动转换米制平面坐标 (x, y) -> (x, z)，保留细分 3D 模型外观与朝向；
 *    - 自动推导未显式定义门窗时的相邻房间门洞与外墙采光窗，自动计算居中俯视相机视角。
 * 2. 反向：当用户在“空间布局（2D 编辑器）”内画房间、挖门窗、拖入/移动/旋转/删除家具并点保存时，
 *    精准计算出 floorplanPayload（房间+门窗+已有家具坐标朝向更新）、toCreate（新增家具/电器）与 toDeleteIds（被删家具）。
 */
import {
  inferBackendTypeFrom3DModel,
  resolve3DSpec,
  resolveFloorMaterial,
  resolveModelDisplayName,
  toEntityId,
} from "./modelCatalog.js";

function computePolygonArea(points) {
  if (!Array.isArray(points) || points.length < 3) return 0;
  let sum = 0;
  for (let i = 0; i < points.length; i++) {
    const [x1, y1] = points[i];
    const [x2, y2] = points[(i + 1) % points.length];
    sum += Number(x1 || 0) * Number(y2 || 0) - Number(x2 || 0) * Number(y1 || 0);
  }
  return Number((Math.abs(sum) / 2).toFixed(2));
}

function getRoomBounds(points) {
  if (!Array.isArray(points) || points.length === 0) return { minX: 0, minZ: 0, maxX: 6, maxZ: 5 };
  const xs = points.map((p) => Number(p[0] || 0));
  const zs = points.map((p) => Number(p[1] || 0));
  return {
    minX: Math.min(...xs),
    maxX: Math.max(...xs),
    minZ: Math.min(...zs),
    maxZ: Math.max(...zs),
  };
}

function pointInPolygon(x, z, polygon) {
  if (!Array.isArray(polygon) || polygon.length < 3) return false;
  let inside = false;
  for (let i = 0, j = polygon.length - 1; i < polygon.length; j = i++) {
    const xi = polygon[i][0];
    const zi = polygon[i][1];
    const xj = polygon[j][0];
    const zj = polygon[j][1];
    const intersect = zi > z !== zj > z && x < ((xj - xi) * (z - zi)) / (zj - zi || 1e-9) + xi;
    if (intersect) inside = !inside;
  }
  return inside;
}

function matchRoomIdForPoint(x, z, rooms) {
  for (const r of rooms || []) {
    if (pointInPolygon(x, z, r.polygon)) return r.room_id;
  }
  return rooms?.[0]?.room_id || null;
}

function deriveAutoOpenings(npRooms, totalMinX, totalMinZ, totalMaxX, totalMaxZ) {
  const openings = [];
  let seq = 1;
  const pairOpened = new Set();

  for (let i = 0; i < npRooms.length; i++) {
    const rA = npRooms[i];
    if (!Array.isArray(rA.points) || rA.points.length !== 4) continue;
    const bA = getRoomBounds(rA.points);

    const edges = [
      { edge: 0, axis: "x", fixed: bA.minZ, start: bA.minX, end: bA.maxX, isOuter: Math.abs(bA.minZ - totalMinZ) < 0.15 },
      { edge: 1, axis: "z", fixed: bA.maxX, start: bA.minZ, end: bA.maxZ, isOuter: Math.abs(bA.maxX - totalMaxX) < 0.15 },
      { edge: 2, axis: "x", fixed: bA.maxZ, start: bA.minX, end: bA.maxX, isOuter: Math.abs(bA.maxZ - totalMaxZ) < 0.15 },
      { edge: 3, axis: "z", fixed: bA.minX, start: bA.minZ, end: bA.maxZ, isOuter: Math.abs(bA.minX - totalMinX) < 0.15 },
    ];

    for (const e of edges) {
      const len = e.end - e.start;
      if (len < 1.4) continue;

      if (e.isOuter) {
        const winWidth = Math.min(2.2, Number((len * 0.45).toFixed(2)));
        openings.push({
          id: `auto_win_${seq++}`,
          room_id: rA.id,
          edge: e.edge,
          offset: Number((len / 2).toFixed(2)),
          width: winWidth,
          type: "window",
          sill: 0.85,
          height: 1.45,
          cover: null,
          contact: null,
          tilt: null,
        });
        continue;
      }

      for (let j = i + 1; j < npRooms.length; j++) {
        const rB = npRooms[j];
        if (!Array.isArray(rB.points) || rB.points.length !== 4) continue;
        const pairKey = `${rA.id}__${rB.id}`;
        if (pairOpened.has(pairKey)) continue;

        const bB = getRoomBounds(rB.points);
        let overlapStart = 0;
        let overlapEnd = 0;
        let shared = false;

        if (e.axis === "x" && (Math.abs(e.fixed - bB.minZ) < 0.12 || Math.abs(e.fixed - bB.maxZ) < 0.12)) {
          overlapStart = Math.max(bA.minX, bB.minX);
          overlapEnd = Math.min(bA.maxX, bB.maxX);
          shared = overlapEnd - overlapStart >= 1.2;
        } else if (e.axis === "z" && (Math.abs(e.fixed - bB.minX) < 0.12 || Math.abs(e.fixed - bB.maxX) < 0.12)) {
          overlapStart = Math.max(bA.minZ, bB.minZ);
          overlapEnd = Math.min(bA.maxZ, bB.maxZ);
          shared = overlapEnd - overlapStart >= 1.2;
        }

        if (shared) {
          pairOpened.add(pairKey);
          const midCoord = (overlapStart + overlapEnd) / 2;
          const offset = Number(Math.abs(midCoord - e.start).toFixed(2));
          openings.push({
            id: `auto_door_${seq++}`,
            room_id: rA.id,
            edge: e.edge,
            offset,
            width: 0.95,
            type: "door",
            sill: 0,
            height: 2.1,
            cover: null,
            contact: null,
            tilt: null,
          });
        }
      }
    }
  }
  return openings;
}

export function floorplanToNeonBuilding(floorplan, typesById = {}) {
  const structure = floorplan?.structure || { width: 12, depth: 10 };
  const rawRooms = floorplan?.rooms || [];
  const rawFurniture = floorplan?.furniture || [];

  // 按 floor_id 自动分组，同时支持单层住宅、双层独栋别墅及自定义楼层顺序/元数据
  const savedFloorOrder = Array.isArray(structure.np3d_floor_order)
    ? structure.np3d_floor_order.filter(Boolean)
    : null;
  const savedFloorsMeta =
    structure.np3d_floors && typeof structure.np3d_floors === "object"
      ? structure.np3d_floors
      : {};
  const roomFloorIdsSorted = Array.from(new Set(rawRooms.map((r) => r.floor_id || "floor-1"))).sort();
  let floorIds;
  if (savedFloorOrder && savedFloorOrder.length > 0) {
    const ordered = [];
    const seen = new Set();
    for (const fId of savedFloorOrder) {
      if (!seen.has(fId)) {
        seen.add(fId);
        ordered.push(fId);
      }
    }
    for (const fId of roomFloorIdsSorted) {
      if (!seen.has(fId)) {
        seen.add(fId);
        ordered.push(fId);
      }
    }
    floorIds = ordered;
  } else {
    floorIds = roomFloorIdsSorted.length > 0 ? roomFloorIdsSorted : ["floor-1"];
  }
  const roomFloorMap = new Map(rawRooms.map((r) => [r.room_id, r.floor_id || "floor-1"]));
  const floorNames = { "floor-1": "一层", "floor-2": "二层", "floor-3": "三层" };

  let minX = Infinity;
  let minZ = Infinity;
  let maxX = -Infinity;
  let maxZ = -Infinity;
  const entityToDeviceMap = {};
  const entityToFurnitureMap = {};
  const hasExplicitOpenings = Array.isArray(structure.np3d_openings);
  const savedOpenings = hasExplicitOpenings ? structure.np3d_openings : null;
  const savedFreeWalls = Array.isArray(structure.np3d_walls) ? structure.np3d_walls : [];
  const savedRoomStyles =
    structure.np3d_room_styles && typeof structure.np3d_room_styles === "object"
      ? structure.np3d_room_styles
      : {};

  const floors = floorIds.map((fId, fIdx) => {
    const floorRawRooms = rawRooms.filter((r) => (r.floor_id || "floor-1") === fId);
    const npRooms =
      floorRawRooms.length > 0
        ? floorRawRooms.map((r) => {
            const rs = savedRoomStyles[r.room_id] || {};
            return {
              id: r.room_id,
              name: r.name,
              area_id: r.room_id,
              points: (r.polygon || []).map((pt) => [Number(pt[0] || 0), Number(pt[1] || 0)]),
              floor_material: rs.floor_material || resolveFloorMaterial(r.name),
              ...(rs.wall_color ? { wall_color: rs.wall_color } : {}),
              ...(Array.isArray(rs.wall_colors) ? { wall_colors: rs.wall_colors } : {}),
              ...(Array.isArray(rs.wall_heights) ? { wall_heights: rs.wall_heights } : {}),
            };
          })
        : rawRooms.length === 0 && floorIds.length === 1
        ? [
            {
              id: "room-canvas-base",
              name: "待规划空间（点击右上角「空间布局」开始建图）",
              area_id: "room-canvas-base",
              points: [
                [0, 0],
                [Number(structure.width || 12), 0],
                [Number(structure.width || 12), Number(structure.depth || 10)],
                [0, Number(structure.depth || 10)],
              ],
              floor_material: "oak",
            },
          ]
        : [];

    let fMinX = Infinity;
    let fMinZ = Infinity;
    let fMaxX = -Infinity;
    let fMaxZ = -Infinity;
    for (const r of npRooms) {
      const b = getRoomBounds(r.points);
      fMinX = Math.min(fMinX, b.minX);
      fMinZ = Math.min(fMinZ, b.minZ);
      fMaxX = Math.max(fMaxX, b.maxX);
      fMaxZ = Math.max(fMaxZ, b.maxZ);
    }
    if (!Number.isFinite(fMinX)) {
      fMinX = 0;
      fMinZ = 0;
      fMaxX = Number(structure.width || 12);
      fMaxZ = Number(structure.depth || 10);
    }
    minX = Math.min(minX, fMinX);
    minZ = Math.min(minZ, fMinZ);
    maxX = Math.max(maxX, fMaxX);
    maxZ = Math.max(maxZ, fMaxZ);

    const npFurniture = [];
    const npPlacements = [];
    const floorFurn = rawFurniture.filter((it) => (roomFloorMap.get(it.room_id) || "floor-1") === fId);

    for (const item of floorFurn) {
      const typeMeta = typesById[item.type_id] || null;
      const spec = resolve3DSpec(item.type_id, typeMeta, item.extra);
      const entityId = item.device_id ? toEntityId(spec.domain, item.device_id) : null;

      if (entityId) {
        entityToDeviceMap[entityId] = item.device_id;
        entityToFurnitureMap[entityId] = item.furniture_id;
      }

      if (spec.model) {
        npFurniture.push({
          id: item.furniture_id,
          type: spec.model,
          x: Number(item.x || 0),
          z: Number(item.y || 0),
          w: spec.w,
          d: spec.d,
          h: spec.h,
          rotation: Number(item.rotation || 0),
          variant: item.extra?.variant ?? null,
          ...(entityId ? { entity: entityId } : {}),
        });
      }

      if (spec.asPlacement && entityId) {
        const defaultY =
          item.type_id === "env_sensor"
            ? 1.14
            : item.type_id === "induction_cooker"
            ? 0.92
            : item.type_id === "water_heater"
            ? 1.35
            : item.type_id === "curtain_motor"
            ? 2.25
            : Number(item.z) > 0
            ? Number(item.z)
            : null;
        npPlacements.push({
          entity_id: entityId,
          x: Number(item.x || 0),
          z: Number(item.y || 0),
          y: defaultY,
        });
      }
    }

    const floorRoomIdSet = new Set(npRooms.map((r) => r.id));
    const rawFloorOpenings = hasExplicitOpenings
      ? savedOpenings.filter((op) => !op?.room_id || floorRoomIdSet.has(op.room_id))
      : floorRawRooms.length > 0
      ? deriveAutoOpenings(npRooms, fMinX, fMinZ, fMaxX, fMaxZ)
      : [];
    const curtainByRoom = new Map();
    for (const item of floorFurn) {
      if (item.type_id === "curtain_motor" && item.device_id && item.room_id && !curtainByRoom.has(item.room_id)) {
        curtainByRoom.set(item.room_id, toEntityId("cover", item.device_id));
      }
    }
    const floorOpenings = rawFloorOpenings.map((op) =>
      op?.type === "window" && !op.cover && curtainByRoom.has(op.room_id)
        ? { ...op, cover: curtainByRoom.get(op.room_id) }
        : op
    );

    const meta = savedFloorsMeta[fId] || {};
    const elevation =
      meta.elevation != null && Number.isFinite(Number(meta.elevation))
        ? Number(meta.elevation)
        : Number((fIdx * 2.85).toFixed(2));
    const height =
      meta.height != null && Number.isFinite(Number(meta.height)) && Number(meta.height) > 0
        ? Number(meta.height)
        : 2.8;

    return {
      id: fId,
      name: meta.name || (floorIds.length > 1 ? floorNames[fId] || `${fIdx + 1}层` : floorplan?.name || "家庭空间平面图"),
      elevation,
      height,
      cut_height: 1.25,
      ...(meta.start_view ? { start_view: meta.start_view } : {}),
      rooms: npRooms,
      walls: fIdx === 0 ? savedFreeWalls : [],
      openings: floorOpenings,
      furniture: npFurniture,
      placements: npPlacements,
      background: meta.background || null,
    };
  });

  if (!Number.isFinite(minX)) {
    minX = 0;
    minZ = 0;
    maxX = Number(structure.width || 12);
    maxZ = Number(structure.depth || 10);
  }

  const spanX = Math.max(4, maxX - minX);
  const spanZ = Math.max(4, maxZ - minZ);
  const radius = Number((Math.max(spanX, spanZ) * (floorIds.length > 1 ? 1.48 : 1.32)).toFixed(2));

  const building = {
    version: 1,
    settings: {
      wall_exterior: 0.22,
      wall_interior: 0.12,
      grid: 0.05,
      sky: false,
      sun_shadow: false,
      roof: { type: "none" },
      start_view: {
        target: {
          x: Number(((minX + maxX) / 2).toFixed(2)),
          y: floorIds.length > 1 ? 2.1 : 0.5,
          z: Number(((minZ + maxZ) / 2).toFixed(2)),
        },
        radius,
        theta: 0.04,
        phi: 0.86,
      },
    },
    floors,
  };

  return { building, entityToDeviceMap, entityToFurnitureMap };
}

/**
 * 计算“空间布局”保存时相对于当前数据库状态的完整差异：
 * - floorplanPayload：用于 PUT /api/floorplan（更新建筑门窗、房间多边形及已有家具位置/朝向）
 * - toCreate：在编辑器中新拖入的家具/电器（需走 POST /api/furniture 自动创建关联设备）
 * - toDeleteIds：在编辑器中被移除的已有家具 ID（需走 DELETE /api/furniture/{id}）
 */
export function diffNeonBuildingChanges(building, prevFloorplan, typesById = {}) {
  const floors = Array.isArray(building?.floors) && building.floors.length > 0
    ? building.floors
    : [{ id: "floor-1", rooms: [], furniture: [], openings: [], placements: [] }];
  const floor = floors[0];
  const prevRooms = prevFloorplan?.rooms || [];
  const prevFurn = prevFloorplan?.furniture || [];
  const prevById = new Map(prevFurn.map((f) => [f.furniture_id, f]));

  const rooms = [];
  const roomsByFloor = new Map();
  for (const fl of floors) {
    const fId = fl.id || "floor-1";
    const flRooms = (fl.rooms || [])
      .filter((r) => r.id !== "room-canvas-base")
      .map((r) => {
        const pts = (r.points || []).map((p) => [Number(Number(p[0] || 0).toFixed(2)), Number(Number(p[1] || 0).toFixed(2))]);
        const polyArea = computePolygonArea(pts);
        const matched = prevRooms.find((pr) => pr.room_id === r.id);
        return {
          room_id: r.id,
          floor_id: fId || matched?.floor_id || "floor-1",
          name: r.name || matched?.name || "房间",
          area: polyArea > 0 ? polyArea : matched?.area || 12.0,
          polygon: pts,
        };
      });
    rooms.push(...flRooms);
    roomsByFloor.set(fId, flRooms);
  }

  const allFloorFurnitureWithFloor = floors.flatMap((fl) =>
    (fl.furniture || []).map((item) => ({ item, floorId: fl.id || "floor-1" }))
  );
  const allFloorPlacementsWithFloor = floors.flatMap((fl) =>
    (fl.placements || []).map((pl) => ({ pl, floorId: fl.id || "floor-1" }))
  );

  const nextRoomIdSet = new Set(rooms.map((r) => r.room_id));
  const toDeleteRoomIds = prevRooms
    .map((pr) => pr.room_id)
    .filter((rid) => rid && !nextRoomIdSet.has(rid));

  const derivedWalls = [];
  let wIdx = 1;
  for (const r of rooms) {
    const pts = r.polygon || [];
    for (let i = 0; i < pts.length; i++) {
      const p1 = pts[i];
      const p2 = pts[(i + 1) % pts.length];
      derivedWalls.push({
        id: `w-np-${wIdx++}`,
        x1: p1[0],
        y1: p1[1],
        x2: p2[0],
        y2: p2[1],
      });
    }
  }

  let maxW = Number(prevFloorplan?.structure?.width || 12);
  let maxD = Number(prevFloorplan?.structure?.depth || 10);
  for (const r of rooms) {
    const b = getRoomBounds(r.polygon);
    maxW = Math.max(maxW, Math.ceil(b.maxX + 1));
    maxD = Math.max(maxD, Math.ceil(b.maxZ + 1));
  }

  const updatedExistingFurniture = [];
  const toCreate = [];
  const seenExistingModelIds = new Set();

  for (const { item: f, floorId } of allFloorFurnitureWithFloor) {
    const x = Number(Number(f.x || 0).toFixed(2));
    const y = Number(Number(f.z || 0).toFixed(2));
    const rotation = Number(f.rotation || 0);
    const floorRooms = roomsByFloor.get(floorId) || rooms;
    const roomId = matchRoomIdForPoint(x, y, floorRooms);
    const existing = prevById.get(f.id);

    if (existing) {
      seenExistingModelIds.add(existing.furniture_id);
      updatedExistingFurniture.push({
        furniture_id: existing.furniture_id,
        type_id: existing.type_id,
        room_id: roomId || existing.room_id || null,
        name: existing.name,
        x,
        y,
        z: existing.z || 0,
        rotation,
        extra: {
          ...(existing.extra || {}),
          np3d_type: f.type,
          w: f.w,
          d: f.d,
          h: f.h,
          variant: f.variant ?? null,
        },
      });
    } else {
      toCreate.push({
        furniture_id: `furn-${f.id || Math.random().toString(36).slice(2, 9)}`,
        type_id: inferBackendTypeFrom3DModel(f.type),
        room_id: roomId,
        name: resolveModelDisplayName(f.type),
        x,
        y,
        z: 0,
        rotation,
        extra: {
          np3d_type: f.type,
          w: f.w,
          d: f.d,
          h: f.h,
          variant: f.variant ?? null,
        },
      });
    }
  }

  // 同步纯 placement 类设备（空调/窗帘/传感器）的新坐标，并按楼层匹配房间不被误删或错层
  const placementByEntity = new Map(allFloorPlacementsWithFloor.map((entry) => [entry.pl.entity_id, entry]));
  const toDeleteIds = [];

  for (const oldItem of prevFurn) {
    const spec = resolve3DSpec(oldItem.type_id, typesById[oldItem.type_id], oldItem.extra);
    if (spec.asPlacement && !spec.model) {
      const entityId = oldItem.device_id ? toEntityId(spec.domain, oldItem.device_id) : null;
      const movedEntry = entityId ? placementByEntity.get(entityId) : null;
      const movedPl = movedEntry?.pl || null;
      const nx = movedPl ? Number(Number(movedPl.x).toFixed(2)) : oldItem.x;
      const ny = movedPl ? Number(Number(movedPl.z).toFixed(2)) : oldItem.y;
      const plFloorRooms = movedEntry ? roomsByFloor.get(movedEntry.floorId) || rooms : rooms;
      updatedExistingFurniture.push({
        furniture_id: oldItem.furniture_id,
        type_id: oldItem.type_id,
        room_id: matchRoomIdForPoint(nx, ny, plFloorRooms) || oldItem.room_id || null,
        name: oldItem.name,
        x: nx,
        y: ny,
        z: oldItem.z || 0,
        rotation: oldItem.rotation || 0,
        extra: oldItem.extra || {},
      });
    } else if (!seenExistingModelIds.has(oldItem.furniture_id)) {
      toDeleteIds.push(oldItem.furniture_id);
    }
  }

  const np3dRoomStyles = {};
  for (const fl of floors) {
    for (const r of fl.rooms || []) {
      if (!r?.id || r.id === "room-canvas-base") continue;
      const entry = {};
      if (r.wall_color) entry.wall_color = r.wall_color;
      if (Array.isArray(r.wall_colors) && r.wall_colors.some(Boolean)) entry.wall_colors = r.wall_colors;
      if (Array.isArray(r.wall_heights) && r.wall_heights.some((v) => v != null)) entry.wall_heights = r.wall_heights;
      if (r.floor_material) entry.floor_material = r.floor_material;
      if (Object.keys(entry).length > 0) np3dRoomStyles[r.id] = entry;
    }
  }

  const np3dFloorOrder = floors.map((fl, idx) => fl.id || `floor-${idx + 1}`);
  const np3dFloors = {};
  floors.forEach((fl, idx) => {
    const fId = fl.id || `floor-${idx + 1}`;
    const entry = {
      name: fl.name || `${idx + 1}层`,
      elevation: Number(fl.elevation ?? Number((idx * 2.85).toFixed(2))),
      height: Number(fl.height ?? 2.8),
    };
    if (fl.start_view) entry.start_view = fl.start_view;
    if (fl.background) entry.background = fl.background;
    np3dFloors[fId] = entry;
  });

  const floorplanPayload = {
    floorplan_id: prevFloorplan?.floorplan_id,
    name: prevFloorplan?.name || floor.name || "家庭空间平面图",
    structure: {
      ...(prevFloorplan?.structure || {}),
      unit: "m",
      width: maxW,
      depth: maxD,
      walls: derivedWalls.length > 0 ? derivedWalls : prevFloorplan?.structure?.walls || [],
      np3d_walls: floors.flatMap((fl) => fl.walls || []),
      np3d_openings: floors.flatMap((fl) => fl.openings || []),
      np3d_room_styles: np3dRoomStyles,
      np3d_floor_order: np3dFloorOrder,
      np3d_floors: np3dFloors,
    },
    rooms,
    furniture: updatedExistingFurniture,
  };

  return { floorplanPayload, toCreate, toDeleteIds, toDeleteRoomIds };
}
