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
