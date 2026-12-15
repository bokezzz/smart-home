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

  const npRooms =
    rawRooms.length > 0
      ? rawRooms.map((r) => ({
          id: r.room_id,
          name: r.name,
          area_id: r.room_id,
          points: (r.polygon || []).map((pt) => [Number(pt[0] || 0), Number(pt[1] || 0)]),
          floor_material: resolveFloorMaterial(r.name),
        }))
      : [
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
        ];

  let minX = Infinity;
  let minZ = Infinity;
  let maxX = -Infinity;
  let maxZ = -Infinity;
  for (const r of npRooms) {
    const b = getRoomBounds(r.points);
    minX = Math.min(minX, b.minX);
    minZ = Math.min(minZ, b.minZ);
    maxX = Math.max(maxX, b.maxX);
    maxZ = Math.max(maxZ, b.maxZ);
  }
  if (!Number.isFinite(minX)) {
    minX = 0;
    minZ = 0;
    maxX = Number(structure.width || 12);
    maxZ = Number(structure.depth || 10);
  }

  const npFurniture = [];
  const npPlacements = [];
  const entityToDeviceMap = {};
  const entityToFurnitureMap = {};

  for (const item of rawFurniture) {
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
      npPlacements.push({
        entity_id: entityId,
        x: Number(item.x || 0),
        z: Number(item.y || 0),
        y: null,
      });
    }
  }

  for (const r of rawRooms) {
    const b = getRoomBounds(r.polygon);
    const tempEntity = `sensor.${String(r.room_id).replace(/[^a-zA-Z0-9_]/g, "_")}_temp`;
    npPlacements.push({
      entity_id: tempEntity,
      x: Number(((b.minX + b.maxX) / 2).toFixed(2)),
      z: Number(((b.minZ + b.maxZ) / 2).toFixed(2)),
      y: null,
    });
  }

  const hasExplicitOpenings = Array.isArray(structure.np3d_openings);
  const savedOpenings = hasExplicitOpenings ? structure.np3d_openings : null;
  const savedFreeWalls = Array.isArray(structure.np3d_walls) ? structure.np3d_walls : [];
  // 严格区分“从未配置门窗（自动推导）”与“用户显式清空门窗（空数组不再自动补回）”
  const openings = hasExplicitOpenings
    ? savedOpenings
    : rawRooms.length > 0
    ? deriveAutoOpenings(npRooms, minX, minZ, maxX, maxZ)
    : [];

  const spanX = Math.max(4, maxX - minX);
  const spanZ = Math.max(4, maxZ - minZ);
  const radius = Number((Math.max(spanX, spanZ) * 1.32).toFixed(2));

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
        target: [Number(((minX + maxX) / 2).toFixed(2)), 0.5, Number(((minZ + maxZ) / 2).toFixed(2))],
        radius,
        theta: 0.04,
        phi: 0.86,
      },
    },
    floors: [
      {
        id: "floor-1",
        name: floorplan?.name || "家庭空间平面图",
        elevation: 0,
        height: 2.8,
        cut_height: 1.25,
        rooms: npRooms,
        walls: savedFreeWalls,
        openings,
        furniture: npFurniture,
        placements: npPlacements,
        background: null,
      },
    ],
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
  const floor = building?.floors?.[0] || { rooms: [], furniture: [], openings: [], placements: [] };
  const prevRooms = prevFloorplan?.rooms || [];
  const prevFurn = prevFloorplan?.furniture || [];
  const prevById = new Map(prevFurn.map((f) => [f.furniture_id, f]));

  const rooms = (floor.rooms || [])
    .filter((r) => r.id !== "room-canvas-base")
    .map((r) => {
      const pts = (r.points || []).map((p) => [Number(Number(p[0] || 0).toFixed(2)), Number(Number(p[1] || 0).toFixed(2))]);
      const polyArea = computePolygonArea(pts);
      const matched = prevRooms.find((pr) => pr.room_id === r.id);
      return {
        room_id: r.id,
        floor_id: "floor-1",
        name: r.name || matched?.name || "房间",
        area: polyArea > 0 ? polyArea : matched?.area || 12.0,
        polygon: pts,
      };
    });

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

  for (const f of floor.furniture || []) {
    const x = Number(Number(f.x || 0).toFixed(2));
    const y = Number(Number(f.z || 0).toFixed(2));
    const rotation = Number(f.rotation || 0);
    const roomId = matchRoomIdForPoint(x, y, rooms);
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

  // 同步纯 placement 类设备（空调/窗帘/传感器）的新坐标，并保留不被误删
  const placementByEntity = new Map((floor.placements || []).map((pl) => [pl.entity_id, pl]));
  const toDeleteIds = [];

  for (const oldItem of prevFurn) {
    const spec = resolve3DSpec(oldItem.type_id, typesById[oldItem.type_id], oldItem.extra);
    if (spec.asPlacement && !spec.model) {
      const entityId = oldItem.device_id ? toEntityId(spec.domain, oldItem.device_id) : null;
      const movedPl = entityId ? placementByEntity.get(entityId) : null;
      const nx = movedPl ? Number(Number(movedPl.x).toFixed(2)) : oldItem.x;
      const ny = movedPl ? Number(Number(movedPl.z).toFixed(2)) : oldItem.y;
      updatedExistingFurniture.push({
        furniture_id: oldItem.furniture_id,
        type_id: oldItem.type_id,
        room_id: matchRoomIdForPoint(nx, ny, rooms) || oldItem.room_id || null,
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

  const floorplanPayload = {
    floorplan_id: prevFloorplan?.floorplan_id,
    name: floor.name || prevFloorplan?.name || "家庭空间平面图",
    structure: {
      ...(prevFloorplan?.structure || {}),
      unit: "m",
      width: maxW,
      depth: maxD,
      walls: derivedWalls.length > 0 ? derivedWalls : prevFloorplan?.structure?.walls || [],
      np3d_walls: floor.walls || [],
      np3d_openings: floor.openings || [],
    },
    rooms,
    furniture: updatedExistingFurniture,
  };

  return { floorplanPayload, toCreate, toDeleteIds, toDeleteRoomIds };
}
