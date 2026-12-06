/**
 * 与 sql/seed_demo.sql / seed_empty.sql 对齐的只读兜底类型库（归属：组长）。
 * 说明：
 * - 前端优先使用组员 1 提供的 GET /api/furniture-types 返回结果；
 * - 仅当 /api/furniture-types 尚未上线或返回空数组时作为只读兜底，确保 F3 家具拖放与 M2.2 新增可独立验证。
 */
export const FALLBACK_FURNITURE_TYPES = [
  {
    type_id: "sofa_3seat",
    name: "三人沙发",
    category: "furniture",
    is_smart: false,
    rated_power_w: 0,
    default_size: { width: 2.2, depth: 0.9, height: 0.85 },
  },
  {
    type_id: "bed_queen",
    name: "双人床",
    category: "furniture",
    is_smart: false,
    rated_power_w: 0,
    default_size: { width: 1.8, depth: 2.0, height: 0.55 },
  },
  {
    type_id: "dining_table",
    name: "餐桌",
    category: "furniture",
    is_smart: false,
    rated_power_w: 0,
    default_size: { width: 1.6, depth: 0.9, height: 0.75 },
  },
  {
    type_id: "light_ceiling",
    name: "智能吸顶灯",
    category: "lighting",
    is_smart: true,
    rated_power_w: 36,
    default_size: { width: 0.5, depth: 0.5, height: 0.1 },
  },
  {
    type_id: "curtain_motor",
    name: "智能电动窗帘",
    category: "curtain",
    is_smart: true,
    rated_power_w: 45,
    default_size: { width: 2.0, depth: 0.15, height: 2.4 },
  },
  {
    type_id: "ac_wall",
    name: "变频空调",
    category: "climate",
    is_smart: true,
    rated_power_w: 1800,
    default_size: { width: 0.9, depth: 0.25, height: 0.3 },
  },
  {
    type_id: "induction_cooker",
    name: "厨房电磁炉",
    category: "kitchen",
    is_smart: true,
    rated_power_w: 2200,
    default_size: { width: 0.4, depth: 0.4, height: 0.08 },
  },
  {
    type_id: "electric_oven",
    name: "嵌入式电烤箱",
    category: "kitchen",
    is_smart: true,
    rated_power_w: 2000,
    default_size: { width: 0.6, depth: 0.55, height: 0.6 },
  },
  {
    type_id: "water_heater",
    name: "储水式电热水器",
    category: "appliance",
    is_smart: true,
    rated_power_w: 2200,
    default_size: { width: 0.75, depth: 0.4, height: 0.4 },
  },
  {
    type_id: "space_heater",
    name: "踢脚线电暖器",
    category: "climate",
    is_smart: true,
    rated_power_w: 1500,
    default_size: { width: 1.0, depth: 0.15, height: 0.25 },
  },
  {
    type_id: "env_sensor",
    name: "温湿光人体传感器",
    category: "sensor",
    is_smart: true,
    rated_power_w: 2,
    default_size: { width: 0.08, depth: 0.08, height: 0.03 },
  },
];

export function defaultCircuitForType(typeObj) {
  if (!typeObj) return "general";
  if (typeObj.category === "kitchen") return "kitchen";
  if (typeObj.category === "climate") return "ac";
  return "general";
}
