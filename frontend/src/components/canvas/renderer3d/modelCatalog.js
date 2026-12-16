/**
 * M1.2-1 3D 模型、实体域与材质静态映射目录（纯配置，不含业务逻辑 · 归属：组长）
 * 说明：
 * - 将后端配置驱动的 type_id 映射到 NeonPlan 3D 内置几何模型与实体域前缀；
 * - 支持通过 item.extra.np3d_type 原样保留用户在“空间布局”编辑器中选用的 50+ 种细分 3D 家具外观；
 * - 未在此表显式列出的动态新增设备类型，自动按 default_size 与 category 规则兜底生成 3D 体块。
 */

export const NP3D_THEMES = [
  { id: "cardboard", label: "温馨纸板" },
  { id: "day", label: "明亮日光" },
  { id: "realistic", label: "写实材质" },
  { id: "cozy", label: "暖居光影" },
  { id: "blueprint", label: "工程蓝图" },
];

export const TYPE_TO_NP3D_SPEC = {
  sofa_3seat: { model: "sofa_l", w: 2.2, d: 0.95, h: 0.85, domain: null, asPlacement: false },
  bed_queen: { model: "bed", w: 1.8, d: 2.05, h: 0.6, domain: null, asPlacement: false },
  dining_table: { model: "table", w: 1.6, d: 0.9, h: 0.76, domain: null, asPlacement: false },
  light_ceiling: { model: "lamp_ceiling", w: 0.55, d: 0.55, h: 0.1, domain: "light", asPlacement: false },
  curtain_motor: { model: null, w: 2.0, d: 0.15, h: 2.3, domain: "cover", asPlacement: true },
  ac_wall: { model: "ac_unit", w: 0.92, d: 0.24, h: 0.3, domain: "climate", asPlacement: false },
  induction_cooker: { model: "stove", w: 0.75, d: 0.58, h: 0.9, domain: "switch", asPlacement: true },
  electric_oven: { model: "dishwasher", w: 0.62, d: 0.6, h: 0.88, domain: "switch", asPlacement: false },
  water_heater: { model: "water_heater", w: 0.62, d: 0.46, h: 0.95, domain: "switch", asPlacement: true },
  space_heater: { model: "radiator", w: 1.05, d: 0.16, h: 0.58, domain: "switch", asPlacement: false },
  env_sensor: { model: "wall_switch", w: 0.18, d: 0.06, h: 0.18, domain: "sensor", asPlacement: true },
};

const NP3D_MODEL_TO_BACKEND_TYPE = {
  sofa_l: "sofa_3seat",
  sofa: "sofa_3seat",
  armchair: "sofa_3seat",
  bed: "bed_queen",
  table: "dining_table",
  desk: "dining_table",
  chair: "dining_table",
  office_chair: "dining_table",
  lamp_ceiling: "light_ceiling",
  lamp_pendant: "light_ceiling",
  lamp_floor: "light_ceiling",
  lamp_wall: "light_ceiling",
  lamp_downlight: "light_ceiling",
  lamp_fan: "light_ceiling",
  led_strip: "light_ceiling",
  stove: "induction_cooker",
  dishwasher: "electric_oven",
  water_heater: "water_heater",
  radiator: "space_heater",
  ac_unit: "ac_wall",
  wall_switch: "env_sensor",
  washer: "water_heater",
  dryer: "water_heater",
};

const NP3D_MODEL_CN_NAMES = {
  sofa_l: "转角沙发",
  sofa_u: "U型大沙发",
  sofa: "双人沙发",
  armchair: "单人扶手椅",
  coffee_table: "茶几",
  tv_board: "电视柜",
  tv_wall: "壁挂电视",
  rug: "地毯",
  plant: "室内绿植",
  bed: "双人床",
  nightstand: "床头柜",
  wardrobe: "衣柜",
  dresser: "梳妆台",
  table: "餐桌",
  table_round: "休闲圆桌",
  chair: "餐椅",
  stool: "圆凳",
  bar_stool: "吧台凳",
  island: "厨房中岛",
  desk: "书桌",
  office_chair: "办公椅",
  shelf: "书架",
  sideboard: "餐边柜",
  tall_cabinet: "储物高柜",
  bench: "换鞋凳",
  coat_rack: "衣帽架",
  kitchen: "厨房橱柜",
  kitchen_wall: "厨房吊柜",
  stove: "厨房电磁炉",
  sink: "水槽",
  dishwasher: "嵌入式烤箱",
  fridge: "双开门冰箱",
  washer: "洗衣机",
  dryer: "烘干机",
  water_heater: "电热水器",
  radiator: "电暖器",
  ac_unit: "壁挂空调",
  wall_switch: "环境传感器面板",
  robot_vacuum: "扫地机器人",
  stairs: "直跑楼梯",
  stairs_u: "双跑楼梯",
  stairwell: "楼梯井",
  bathtub: "浴缸",
  shower: "淋浴房",
  wc: "马桶",
  washbasin: "洗手台",
  lamp_ceiling: "智能吸顶灯",
  lamp_pendant: "智能吊灯",
  lamp_floor: "智能落地灯",
  lamp_wall: "智能壁灯",
  lamp_downlight: "智能筒灯",
};

export function resolve3DSpec(typeId, typeMeta = null, extra = null) {
  const base = TYPE_TO_NP3D_SPEC[typeId];
  if (base) {
    return {
      ...base,
      model: extra?.np3d_type || base.model,
      w: Number(extra?.w || base.w),
      d: Number(extra?.d || base.d),
      h: Number(extra?.h || base.h),
    };
  }

  const size = typeMeta?.default_size || {};
  const cat = typeMeta?.category || "furniture";
  const isSmart = Boolean(typeMeta?.is_smart);

  let domain = isSmart ? "switch" : null;
  let model = extra?.np3d_type || "sideboard";
  let asPlacement = false;

  if (cat === "lighting") {
    domain = "light";
    model = extra?.np3d_type || "lamp_ceiling";
  } else if (cat === "climate") {
    domain = "climate";
    model = null;
    asPlacement = true;
  } else if (cat === "curtain") {
    domain = "cover";
    model = null;
    asPlacement = true;
  } else if (cat === "sensor") {
    domain = "sensor";
    model = null;
    asPlacement = true;
  } else if (cat === "kitchen") {
    domain = "switch";
    model = extra?.np3d_type || "stove";
  }

  return {
    model,
    w: Number(extra?.w || size.width || 0.8),
    d: Number(extra?.d || size.depth || 0.6),
    h: Number(extra?.h || size.height || 0.75),
    domain,
    asPlacement,
  };
}

export function inferBackendTypeFrom3DModel(npModel) {
  return NP3D_MODEL_TO_BACKEND_TYPE[npModel] || "sofa_3seat";
}

export function resolveModelDisplayName(npModel) {
  return NP3D_MODEL_CN_NAMES[npModel] || `家居物品 (${npModel})`;
}

export function resolveFloorMaterial(roomName = "") {
  if (/(厨|卫|浴|阳|玄关|kitchen|bath|balcony)/i.test(roomName)) return "tiles";
  if (/(客|餐|廊|living|dining)/i.test(roomName)) return "oak";
  return "wood";
}

export function toEntityId(domain, deviceId) {
  if (!domain || !deviceId) return null;
  const safeId = String(deviceId).replace(/[^a-zA-Z0-9_]/g, "_").toLowerCase();
  return `${domain}.${safeId}`;
}
