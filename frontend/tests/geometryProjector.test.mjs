/**
 * P2-03 / P2-04 / P2-10 前端核心几何投影与差异计算自动化回归测试（Node 原生 node:test，零新增依赖）。
 * 运行方式：node --test frontend/tests/geometryProjector.test.mjs
 */
import test from "node:test";
import assert from "node:assert/strict";
import {
  diffNeonBuildingChanges,
  floorplanToNeonBuilding,
} from "../src/components/canvas/renderer3d/geometryProjector.js";

test("P2-04: L 形房间（4x4 去掉 2x2）按多边形鞋带公式精确计算为 12 平方米", () => {
  const lShapePoints = [
    [0, 0],
    [4, 0],
    [4, 2],
    [2, 2],
    [2, 4],
    [0, 4],
  ];
  const building = {
    floors: [
      {
        name: "测试户型",
        rooms: [{ id: "room-l", name: "L形客厅", points: lShapePoints }],
        walls: [],
        openings: [],
        furniture: [],
        placements: [],
      },
    ],
  };
  const diff = diffNeonBuildingChanges(building, { floorplan_id: "fp-1", rooms: [], furniture: [] });
  assert.equal(diff.floorplanPayload.rooms.length, 1);
  assert.equal(diff.floorplanPayload.rooms[0].area, 12);
});

test("P2-03: 区分从未配置门窗（自动推导）与用户显式清空门窗（[] 不再自动补回）", () => {
  const baseRoom = {
    room_id: "room-1",
    name: "客厅",
    area: 20,
    polygon: [
      [0, 0],
      [5, 0],
      [5, 4],
      [0, 4],
    ],
  };

  // 从未配置门窗（structure 无 np3d_openings 字段）→ 自动推导门窗
  const autoRes = floorplanToNeonBuilding({
    name: "测试",
    structure: { unit: "m", width: 10, depth: 8 },
    rooms: [baseRoom],
    furniture: [],
  });
  assert.ok(autoRes.building.floors[0].openings.length > 0, "未配置门窗时应自动推导外墙窗");

  // 用户显式清空门窗（np3d_openings 为空数组 []）→ 刷新后保持为空，不自动补回
  const clearedRes = floorplanToNeonBuilding({
    name: "测试",
    structure: { unit: "m", width: 10, depth: 8, np3d_openings: [] },
    rooms: [baseRoom],
    furniture: [],
  });
  assert.deepEqual(clearedRes.building.floors[0].openings, []);
});

test("P1-03: 编辑器移除房间后 diffNeonBuildingChanges 准确输出 toDeleteRoomIds", () => {
  const prev = {
    floorplan_id: "fp-1",
    rooms: [
      { room_id: "room-1", name: "客厅", area: 20, polygon: [[0, 0], [5, 0], [5, 4], [0, 4]] },
      { room_id: "room-2", name: "空阳台", area: 6, polygon: [[5, 0], [8, 0], [8, 2], [5, 2]] },
    ],
    furniture: [],
  };
  const nextBuilding = {
    floors: [
      {
        name: "测试",
        rooms: [{ id: "room-1", name: "客厅", points: [[0, 0], [5, 0], [5, 4], [0, 4]] }],
        walls: [],
        openings: [],
        furniture: [],
        placements: [],
      },
    ],
  };
  const diff = diffNeonBuildingChanges(nextBuilding, prev);
  assert.deepEqual(diff.toDeleteRoomIds, ["room-2"]);
});

test("切换多楼层户型：start_view.target 为 {x,y,z} 对象且正确拆分一层/二层", () => {
  const res = floorplanToNeonBuilding({
    floorplan_id: "fp-villa-320",
    name: "320㎡ 双层独栋别墅",
    structure: { unit: "m", width: 16, depth: 10 },
    rooms: [
      { room_id: "r1", floor_id: "floor-1", name: "一层客厅", area: 48, polygon: [[0, 0], [8, 0], [8, 6], [0, 6]] },
      { room_id: "r2", floor_id: "floor-2", name: "二层主卧", area: 42, polygon: [[0, 0], [7, 0], [7, 6], [0, 6]] },
    ],
    furniture: [],
  });
  assert.equal(res.building.floors.length, 2);
  assert.equal(res.building.floors[0].elevation, 0);
  assert.equal(res.building.floors[1].elevation, 2.85);
  const target = res.building.settings.start_view.target;
  assert.equal(Array.isArray(target), false, "start_view.target 不能是数组，否则 ThreeJS 相机目标变 NaN");
  assert.equal(Number.isFinite(target.x), true);
  assert.equal(Number.isFinite(target.y), true);
  assert.equal(Number.isFinite(target.z), true);
});

test("双层别墅保存：保留二层门窗且二层家具归属二层房间（不掉到同坐标的一层）", () => {
  const prev = {
    floorplan_id: "fp-villa-320",
    name: "320㎡ 双层独栋别墅",
    rooms: [
      { room_id: "r1", floor_id: "floor-1", name: "一层客厅", area: 48, polygon: [[0, 0], [8, 0], [8, 6], [0, 6]] },
      { room_id: "r2", floor_id: "floor-2", name: "二层主卧", area: 48, polygon: [[0, 0], [8, 0], [8, 6], [0, 6]] },
    ],
    furniture: [
      { furniture_id: "f1-sofa", type_id: "sofa_3seat", room_id: "r1", name: "一层沙发", x: 3, y: 3, z: 0, rotation: 0 },
      { furniture_id: "f2-bed", type_id: "bed_queen", room_id: "r2", name: "二层大床", x: 3, y: 3, z: 0, rotation: 0 },
    ],
  };
  const building = {
    floors: [
      {
        id: "floor-1",
        name: "一层",
        rooms: [{ id: "r1", name: "一层客厅", points: [[0, 0], [8, 0], [8, 6], [0, 6]] }],
        walls: [],
        openings: [{ id: "op-f1", room_id: "r1", edge: 0, offset: 4, width: 1.5, type: "window" }],
        furniture: [{ id: "f1-sofa", type: "sofa_l", x: 3, z: 3, rotation: 0 }],
        placements: [],
      },
      {
        id: "floor-2",
        name: "二层",
        rooms: [{ id: "r2", name: "二层主卧", points: [[0, 0], [8, 0], [8, 6], [0, 6]] }],
        walls: [],
        openings: [{ id: "op-f2", room_id: "r2", edge: 2, offset: 4, width: 1.8, type: "window" }],
        furniture: [{ id: "f2-bed", type: "bed", x: 3.2, z: 3.1, rotation: 0 }],
        placements: [],
      },
    ],
  };
  const diff = diffNeonBuildingChanges(building, prev);
  assert.equal(diff.floorplanPayload.structure.np3d_openings.length, 2, "一二层门窗必须全部保留");
  const f2Bed = diff.floorplanPayload.furniture.find((item) => item.furniture_id === "f2-bed");
  assert.equal(f2Bed.room_id, "r2", "二层家具必须保持归属二层房间 r2，不可被一层 r1 抢走");
});
