/**
 * 中国现代 142㎡ 精装四室两厅一厨两卫大平层（南北通透 · 餐客一体 · 主卧套房 · 南向景观阳台）
 * 总尺寸：14.6m × 10.2m，全屋 55+ 件真实内置 3D 家具、厨卫洁具与智能设备
 */

const rect = (id, name, area_id, x0, z0, x1, z1, floor_material = "wood") => ({
  id,
  name,
  area_id,
  points: [
    [x0, z0],
    [x1, z0],
    [x1, z1],
    [x0, z1],
  ],
  floor_material,
});

let furnSeq = 0;
const item = (type, x, z, w, d, h, rotation = 0, extra = {}) => ({
  id: `cn_m${++furnSeq}`,
  type,
  x,
  z,
  w,
  d,
  h,
  rotation,
  variant: null,
  ...extra,
});

const place = (entity_id, x, z) => ({ entity_id, x, z, y: null });

export const APT_FLOORS = {
  f1: { floor_id: "f1", name: "精装大平层", level: 0 },
};

export const APT_AREAS = {
  living: { area_id: "living", name: "客厅", floor_id: "f1" },
  dining: { area_id: "dining", name: "餐厅", floor_id: "f1" },
  balcony: { area_id: "balcony", name: "南向阳台", floor_id: "f1" },
  kitchen: { area_id: "kitchen", name: "厨房", floor_id: "f1" },
  entry: { area_id: "entry", name: "玄关", floor_id: "f1" },
  hallway: { area_id: "hallway", name: "走廊", floor_id: "f1" },
  master: { area_id: "master", name: "主卧", floor_id: "f1" },
  closet: { area_id: "closet", name: "衣帽间", floor_id: "f1" },
  bath_master: { area_id: "bath_master", name: "主卫", floor_id: "f1" },
  bath_guest: { area_id: "bath_guest", name: "客卫", floor_id: "f1" },
  elder: { area_id: "elder", name: "老人房", floor_id: "f1" },
  study: { area_id: "study", name: "书房", floor_id: "f1" },
  kids: { area_id: "kids", name: "儿童房", floor_id: "f1" },
};

const ROOMS = [
  // 南向采光区
  rect("elder", "老人房", "elder", 0, 4.8, 3.4, 10.2, "wood"),
  rect("living", "客厅", "living", 3.4, 4.8, 10.8, 8.6, "oak"),
  rect("balcony", "南向阳台", "balcony", 3.4, 8.6, 10.8, 10.2, "tiles"),
  rect("master", "主卧", "master", 10.8, 5.4, 14.6, 10.2, "wood"),
  // 主卧套房配套（衣帽间 + 独立主卫）
  rect("closet", "衣帽间", "closet", 10.8, 3.4, 12.6, 5.4, "wood"),
  rect("bath_master", "主卫", "bath_master", 12.6, 3.4, 14.6, 5.4, "tiles"),
  // 北向餐厨、客卫与动静分区
  rect("kitchen", "厨房", "kitchen", 0, 0, 3.4, 3.4, "tiles"),
  rect("bath_guest", "客卫", "bath_guest", 0, 3.4, 3.4, 4.8, "tiles"),
  rect("entry", "玄关", "entry", 3.4, 0, 5.4, 1.8, "tiles"),
  rect("dining", "餐厅", "dining", 3.4, 1.8, 7.4, 4.8, "oak"),
  rect("hallway", "走廊", "hallway", 7.4, 3.4, 10.8, 4.8, "oak"),
  rect("study", "书房", "study", 7.4, 0, 10.8, 3.4, "wood"),
  rect("kids", "儿童房", "kids", 10.8, 0, 14.6, 3.4, "wood"),
];

let openSeq = 0;
function hole(type, room_id, edge, offset, width, extra = {}) {
  return {
    id: `cn_o${++openSeq}`,
    room_id,
    edge,
    offset,
    width,
    type,
    sill: type === "door" ? 0 : 0.8,
    height: type === "door" ? 2.15 : 1.5,
    cover: null,
    contact: null,
    tilt: null,
    ...extra,
  };
}

// rect 边序号：0=北(z0), 1=东(x1), 2=南(z1), 3=西(x0)
const OPENINGS = [
  // 入户子母大门（北侧玄关）
  hole("door", "entry", 0, 1.0, 1.15, { contact: "binary_sensor.front_door" }),
  // 玄关 → 餐厅敞口
  hole("door", "entry", 2, 1.0, 1.6, { style: "passage" }),
  // 餐厅 ↔ 客厅 超大餐客一体敞口
  hole("door", "dining", 2, 2.0, 3.2, { style: "passage" }),
  // 餐厅 ↔ 走廊 敞口
  hole("door", "dining", 1, 2.3, 1.2, { style: "passage" }),
  // 客厅 ↔ 阳台 4.6m 宽通透落地垭口（带电动窗帘，无平开门扇遮挡）
  hole("door", "living", 2, 3.7, 4.6, { style: "passage", height: 2.25, cover: "cover.living_curtain" }),
  // 餐厅 ↔ 厨房 玻璃推拉门
  hole("door", "kitchen", 1, 2.4, 1.2),
  // 客卫门（朝餐厅/过道）
  hole("door", "bath_guest", 1, 0.7, 0.8),
  // 老人房门（朝客厅西侧）
  hole("door", "elder", 1, 0.8, 0.9),
  // 书房门（朝走廊）
  hole("door", "study", 2, 1.7, 0.9),
  // 儿童房门（朝走廊东端）
  hole("door", "kids", 3, 2.7, 0.9),
  // 走廊 → 主卧衣帽间 → 主卧 / 主卫
  hole("door", "closet", 3, 1.0, 0.9),
  hole("door", "closet", 2, 0.9, 1.0, { style: "passage" }),
  hole("door", "bath_master", 3, 1.0, 0.8),

  // 南向全景大落地窗
  hole("window", "elder", 2, 1.7, 2.2, { sill: 0.45, height: 1.85 }),
  hole("window", "balcony", 2, 3.7, 6.6, { sill: 0.15, height: 2.25 }),
  hole("window", "master", 2, 1.9, 2.6, { sill: 0.4, height: 1.95, cover: "cover.master_curtain" }),
  // 北向采光窗
  hole("window", "kitchen", 0, 1.7, 1.6),
  hole("window", "study", 0, 1.7, 1.8),
  hole("window", "kids", 0, 1.9, 2.0),
  // 东/西侧明卫小窗
  hole("window", "bath_guest", 3, 0.7, 0.8, { sill: 1.2, height: 0.9 }),
  hole("window", "bath_master", 1, 1.0, 0.9, { sill: 1.2, height: 0.9 }),
];

const FURNITURE = [
  // ========== 1. 客厅（超大横厅）==========
  item("rug", 6.8, 6.7, 3.6, 2.5, 0.02, 0),
  item("sofa_l", 6.6, 5.7, 3.2, 1.9, 0.82, 0),
  item("armchair", 9.3, 6.7, 0.88, 0.88, 0.82, 270),
  item("coffee_table", 6.9, 7.1, 1.35, 0.75, 0.42, 0),
  item("tv_board", 6.9, 8.3, 2.8, 0.46, 0.48, 180),
  item("tv_wall", 6.9, 8.48, 1.75, 0.08, 1.0, 180, { entity: "media_player.living_tv" }),
  item("plant", 4.0, 8.1, 0.55, 0.55, 1.55, 0),
  item("plant", 10.1, 8.1, 0.5, 0.5, 1.35, 0),
  item("lamp_floor", 4.5, 5.5, 0.4, 0.4, 1.65, 0, { entity: "light.living_floor" }),
  item("lamp_ceiling", 6.9, 6.8, 0.7, 0.7, 0.12, 0, { entity: "light.living_main" }),
  item("led_strip", 6.9, 8.45, 2.6, 0.06, 0.04, 0, { entity: "light.living_strip" }),
  item("robot_vacuum", 9.9, 5.4, 0.36, 0.36, 0.1, 0, { entity: "vacuum.living_robot" }),

  // ========== 2. 南向 7.4m 景观与家政阳台 ==========
  item("washer", 3.9, 9.1, 0.62, 0.62, 0.85, 0, { entity: "switch.balcony_washer" }),
  item("dryer", 3.9, 9.75, 0.62, 0.62, 0.85, 0, { entity: "switch.balcony_dryer" }),
  item("lamp_wall", 6.9, 8.85, 0.22, 0.22, 0.28, 0, { entity: "light.balcony_wall" }),
  item("armchair", 8.8, 9.4, 0.8, 0.8, 0.78, 225),
  item("coffee_table", 7.9, 9.4, 0.55, 0.55, 0.45, 0),
  item("plant", 10.3, 9.6, 0.5, 0.5, 1.3, 0),
  item("plant", 5.2, 9.7, 0.45, 0.45, 1.1, 0),

  // ========== 3. 餐厅（餐客一体 + 西厨岛台）==========
  item("table", 5.3, 3.2, 1.8, 0.95, 0.76, 0),
  item("chair", 4.7, 2.55, 0.45, 0.45, 0.85, 0),
  item("chair", 5.3, 2.55, 0.45, 0.45, 0.85, 0),
  item("chair", 5.9, 2.55, 0.45, 0.45, 0.85, 0),
  item("chair", 4.7, 3.85, 0.45, 0.45, 0.85, 180),
  item("chair", 5.3, 3.85, 0.45, 0.45, 0.85, 180),
  item("chair", 5.9, 3.85, 0.45, 0.45, 0.85, 180),
  item("sideboard", 7.1, 3.2, 0.42, 1.8, 0.85, 270),
  item("lamp_pendant", 5.3, 3.2, 0.45, 0.45, 0.35, 0, { entity: "light.dining_pendant" }),

  // ========== 4. 玄关 ==========
  item("tall_cabinet", 5.1, 0.9, 0.42, 1.4, 2.3, 270),
  item("bench", 3.8, 0.9, 0.4, 1.0, 0.45, 90),
  item("lamp_downlight", 4.4, 0.9, 0.16, 0.16, 0.04, 0, { entity: "light.hallway_spot" }),

  // ========== 5. U 型中式大厨房 ==========
  item("kitchen", 1.7, 0.35, 3.0, 0.62, 0.9, 0),
  item("stove", 1.2, 0.35, 0.75, 0.58, 0.92, 0),
  item("sink", 2.4, 0.35, 0.7, 0.58, 0.92, 0),
  item("kitchen_wall", 1.7, 0.22, 2.4, 0.34, 0.72, 0),
  item("kitchen", 0.35, 1.8, 0.62, 2.2, 0.9, 90),
  item("dishwasher", 0.35, 2.6, 0.6, 0.6, 0.85, 90, { entity: "switch.kitchen_dishwasher" }),
  item("fridge", 2.95, 2.85, 0.82, 0.74, 1.92, 180, { entity: "switch.kitchen_fridge" }),
  item("lamp_ceiling", 1.7, 1.7, 0.45, 0.45, 0.08, 0, { entity: "light.kitchen_main" }),

  // ========== 6. 主卧套房 + 衣帽间 + 独立主卫 ==========
  item("rug", 12.7, 7.8, 2.8, 2.4, 0.02, 0),
  item("bed", 12.9, 7.6, 2.0, 2.15, 0.62, 270),
  item("nightstand", 13.8, 6.2, 0.5, 0.45, 0.52, 270),
  item("nightstand", 13.8, 9.0, 0.5, 0.45, 0.52, 270),
  item("dresser", 11.2, 8.2, 0.46, 1.2, 0.78, 90),
  item("lamp_ceiling", 12.7, 7.6, 0.55, 0.55, 0.1, 0, { entity: "light.master_main" }),
  item("lamp_wall", 14.3, 6.2, 0.22, 0.22, 0.28, 270, { entity: "light.master_bedside" }),
  // 衣帽间
  item("wardrobe", 11.7, 3.72, 1.6, 0.55, 2.35, 0),
  item("wardrobe", 12.32, 4.5, 0.5, 1.4, 2.35, 270),
  item("lamp_downlight", 11.7, 4.5, 0.16, 0.16, 0.04, 0, { entity: "light.closet_spot" }),
  // 独立主卫
  item("bathtub", 13.6, 3.85, 1.7, 0.78, 0.58, 0),
  item("wc", 14.1, 4.95, 0.42, 0.68, 0.78, 270),
  item("washbasin", 13.1, 5.05, 0.9, 0.48, 0.85, 180),
  item("lamp_downlight", 13.6, 4.4, 0.18, 0.18, 0.04, 0, { entity: "light.bath_master" }),

  // ========== 7. 干湿分离客卫 ==========
  item("shower", 0.55, 4.1, 0.95, 1.2, 2.1, 0),
  item("wc", 1.6, 3.78, 0.42, 0.68, 0.78, 0),
  item("washbasin", 2.55, 3.72, 0.85, 0.48, 0.85, 0),
  item("lamp_downlight", 1.7, 4.1, 0.18, 0.18, 0.04, 0, { entity: "light.bath_guest" }),

  // ========== 8. 老人房（南向次卧）==========
  item("rug", 1.7, 7.6, 2.4, 2.2, 0.02, 0),
  item("bed", 1.5, 7.6, 1.8, 2.05, 0.6, 90),
  item("nightstand", 0.55, 6.3, 0.46, 0.44, 0.52, 90),
  item("nightstand", 0.55, 8.9, 0.46, 0.44, 0.52, 90),
  item("wardrobe", 1.8, 5.15, 2.1, 0.58, 2.3, 0),
  item("armchair", 2.8, 9.3, 0.78, 0.78, 0.8, 315),
  item("lamp_ceiling", 1.7, 7.6, 0.5, 0.5, 0.1, 0, { entity: "light.elder_main" }),

  // ========== 9. 静谧书房 ==========
  item("desk", 9.1, 0.85, 1.6, 0.75, 0.75, 0),
  item("office_chair", 9.1, 1.55, 0.6, 0.6, 1.0, 180),
  item("shelf", 10.52, 1.7, 0.38, 2.4, 2.2, 270),
  item("armchair", 8.0, 2.5, 0.8, 0.8, 0.8, 45),
  item("plant", 7.8, 0.5, 0.45, 0.45, 1.2, 0),
  item("lamp_ceiling", 9.1, 1.7, 0.45, 0.45, 0.08, 0, { entity: "light.study_desk" }),

  // ========== 10. 儿童房 ==========
  item("bed", 13.4, 1.4, 1.35, 2.0, 0.58, 270),
  item("nightstand", 14.1, 2.6, 0.45, 0.42, 0.5, 270),
  item("desk", 11.7, 0.65, 1.3, 0.65, 0.74, 0),
  item("office_chair", 11.7, 1.3, 0.55, 0.55, 0.92, 180),
  item("wardrobe", 11.15, 2.3, 0.55, 1.5, 2.2, 90),
  item("lamp_fan", 12.7, 1.7, 0.9, 0.9, 0.25, 0, { entity: "light.kids_main" }),
];

const PLACEMENTS = [
  // 客厅与阳台
  place("climate.living_ac", 10.5, 6.7),
  place("fan.living_purifier", 4.1, 6.8),
  place("media_player.living_speaker", 5.5, 8.2),
  place("cover.living_curtain", 7.0, 8.5),
  place("sensor.living_temp", 6.2, 5.2),
  place("sensor.living_humidity", 7.4, 5.2),
  place("sensor.living_lux", 6.8, 8.3),
  place("sensor.living_pm25", 8.6, 5.2),
  place("sensor.home_power", 4.0, 1.4),
  place("binary_sensor.living_presence", 6.8, 6.8),
  // 厨房与玄关
  place("lock.front_door", 4.4, 0.45),
  place("binary_sensor.kitchen_smoke", 1.7, 1.2),
  place("binary_sensor.kitchen_leak", 2.4, 0.9),
  place("binary_sensor.front_door", 4.4, 0.2),
  // 主卧、主卫、老人房、书房、儿童房
  place("climate.master_ac", 11.0, 6.6),
  place("cover.master_curtain", 12.7, 10.0),
  place("fan.bath_master_fan", 13.6, 3.9),
  place("binary_sensor.bath_master_leak", 13.1, 4.7),
  place("climate.elder_ac", 0.3, 6.2),
  place("sensor.elder_temp", 2.4, 6.4),
  place("climate.study_ac", 7.6, 1.5),
  place("sensor.study_lux", 9.1, 0.5),
  place("climate.kids_ac", 11.2, 1.2),
  place("binary_sensor.kids_presence", 12.6, 1.8),
];

export const APT_BUILDING = {
  version: 1,
  settings: {
    wall_exterior: 0.24,
    wall_interior: 0.12,
    grid: 0.05,
    sky: false,
    sun_shadow: false,
    roof: { type: "none" },
    start_view: {
      target: [7.3, 0.5, 5.1],
      radius: 18.2,
      theta: 0.58,
      phi: 0.86,
    },
  },
  floors: [
    {
      id: "f1",
      name: "142㎡ 精装四室两厅大平层",
      elevation: 0,
      height: 2.8,
      cut_height: 1.25,
      rooms: ROOMS,
      openings: OPENINGS,
      furniture: FURNITURE,
      placements: PLACEMENTS,
      background: null,
    },
  ],
};

function dev(entity_id, area_id, state, friendly_name, extraAttrs = {}) {
  return {
    entry: { entity_id, area_id, name: friendly_name },
    state: {
      entity_id,
      state,
      attributes: { friendly_name, ...extraAttrs },
      last_updated: new Date().toISOString(),
    },
  };
}

const DEVICES = [
  // 照明（13路）
  dev("light.living_main", "living", "on", "客厅主吸顶灯", { brightness: 215, color_temp_kelvin: 4000, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp"] }),
  dev("light.living_floor", "living", "on", "客厅落地灯", { brightness: 165, color_temp_kelvin: 3000, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp", "rgb"] }),
  dev("light.living_strip", "living", "on", "电视背景氛围灯带", { brightness: 140, color_temp_kelvin: 3200, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, rgb_color: [255, 196, 120], supported_color_modes: ["color_temp", "rgb"] }),
  dev("light.dining_pendant", "dining", "on", "餐厅吊灯", { brightness: 190, color_temp_kelvin: 3300, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp"] }),
  dev("light.kitchen_main", "kitchen", "off", "厨房主灯", { color_temp_kelvin: 5000, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp"] }),
  dev("light.master_main", "master", "off", "主卧吸顶灯", { color_temp_kelvin: 3500, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp"] }),
  dev("light.master_bedside", "master", "on", "主卧床头壁灯", { brightness: 95, color_temp_kelvin: 2800, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp", "rgb"] }),
  dev("light.elder_main", "elder", "on", "老人房柔光吸顶灯", { brightness: 150, color_temp_kelvin: 3200, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp"] }),
  dev("light.study_desk", "study", "on", "书房护眼主灯", { brightness: 220, color_temp_kelvin: 4500, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp"] }),
  dev("light.kids_main", "kids", "on", "儿童房风扇吸顶灯", { brightness: 205, color_temp_kelvin: 4000, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp", "rgb"] }),
  dev("light.hallway_spot", "entry", "on", "玄关走廊感应筒灯", { brightness: 170, color_temp_kelvin: 3500, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp"] }),
  dev("light.bath_master", "bath_master", "off", "主卫射灯", { color_temp_kelvin: 4800, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp"] }),
  dev("light.bath_guest", "bath_guest", "off", "客卫射灯", { color_temp_kelvin: 4800, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp"] }),
  dev("light.closet_spot", "closet", "on", "衣帽间感应筒灯", { brightness: 185, color_temp_kelvin: 4000, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp"] }),
  dev("light.balcony_wall", "balcony", "on", "南向阳台氛围壁灯", { brightness: 135, color_temp_kelvin: 3000, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp", "rgb"] }),
  // 空调暖通与新风（7台）
  dev("climate.living_ac", "living", "cool", "客厅中央空调", { temperature: 26, current_temperature: 29.2, min_temp: 16, max_temp: 30, hvac_modes: ["off", "cool", "heat", "dry", "fan_only", "auto"], fan_mode: "auto", fan_modes: ["auto", "low", "medium", "high"], swing_mode: "vertical", swing_modes: ["off", "vertical", "horizontal", "both"] }),
  dev("climate.master_ac", "master", "off", "主卧空调", { temperature: 26, current_temperature: 27.1, min_temp: 16, max_temp: 30, hvac_modes: ["off", "cool", "heat", "dry", "fan_only", "auto"], fan_mode: "low", fan_modes: ["auto", "low", "medium", "high"], swing_mode: "off", swing_modes: ["off", "vertical", "horizontal", "both"] }),
  dev("climate.elder_ac", "elder", "cool", "老人房柔和空调", { temperature: 27, current_temperature: 26.8, min_temp: 16, max_temp: 30, hvac_modes: ["off", "cool", "heat", "dry", "fan_only", "auto"], fan_mode: "low", fan_modes: ["auto", "low", "medium", "high"], swing_mode: "off", swing_modes: ["off", "vertical", "horizontal", "both"] }),
  dev("climate.study_ac", "study", "off", "书房空调", { temperature: 25, current_temperature: 27.4, min_temp: 16, max_temp: 30, hvac_modes: ["off", "cool", "heat", "dry", "fan_only", "auto"], fan_mode: "auto", fan_modes: ["auto", "low", "medium", "high"], swing_mode: "off", swing_modes: ["off", "vertical", "horizontal", "both"] }),
  dev("climate.kids_ac", "kids", "off", "儿童房防直吹空调", { temperature: 26, current_temperature: 26.9, min_temp: 16, max_temp: 30, hvac_modes: ["off", "cool", "heat", "dry", "fan_only", "auto"], fan_mode: "auto", fan_modes: ["auto", "low", "medium", "high"], swing_mode: "off", swing_modes: ["off", "vertical", "horizontal", "both"] }),
  dev("fan.living_purifier", "living", "on", "客厅智能空气净化器", { percentage: 55, preset_mode: "auto" }),
  dev("fan.bath_master_fan", "bath_master", "off", "主卫智能浴霸排风", { percentage: 0 }),
  // 电动窗帘（2套）
  dev("cover.living_curtain", "living", "open", "客厅阳台电动窗帘", { current_position: 85, supported_features: 15 }),
  dev("cover.master_curtain", "master", "closed", "主卧电动窗帘", { current_position: 0, supported_features: 15 }),
  // 影音与智能家电（7台）
  dev("media_player.living_tv", "living", "playing", "客厅 85寸 OLED 智能电视", { volume_level: 0.32, media_title: "家庭影音" }),
  dev("media_player.living_speaker", "living", "paused", "客厅智能语音音箱", { volume_level: 0.4, media_title: "舒缓爵士" }),
  dev("vacuum.living_robot", "living", "docked", "客厅扫拖一体机器人", { battery_level: 94, fan_speed: "标准" }),
  dev("switch.kitchen_fridge", "kitchen", "on", "厨房双开门智能冰箱", { power_w: 65 }),
  dev("switch.kitchen_dishwasher", "kitchen", "off", "嵌入式智能洗碗机", { power_w: 0 }),
  dev("switch.balcony_washer", "balcony", "on", "阳台滚筒智能洗衣机", { power_w: 390 }),
  dev("switch.balcony_dryer", "balcony", "off", "阳台热泵智能烘干机", { power_w: 0 }),
  // 智能门锁、环境与安防传感器（14台）
  dev("lock.front_door", "entry", "locked", "入户人脸指纹智能锁", { battery_level: 90 }),
  dev("sensor.living_temp", "living", "29.5", "客厅温度传感器", { unit_of_measurement: "℃", device_class: "temperature" }),
  dev("sensor.living_humidity", "living", "73", "客厅湿度传感器", { unit_of_measurement: "%", device_class: "humidity" }),
  dev("sensor.living_lux", "living", "180", "客厅光照传感器", { unit_of_measurement: "lx", device_class: "illuminance" }),
  dev("sensor.living_pm25", "living", "16", "客厅 PM2.5 空气质量", { unit_of_measurement: "µg/m³", device_class: "pm25" }),
  dev("sensor.home_power", "entry", "1320", "全屋实时总功率", { unit_of_measurement: "W", device_class: "power" }),
  dev("sensor.elder_temp", "elder", "26.8", "老人房温度传感器", { unit_of_measurement: "℃", device_class: "temperature" }),
  dev("sensor.study_lux", "study", "240", "书房光照传感器", { unit_of_measurement: "lx", device_class: "illuminance" }),
  dev("binary_sensor.living_presence", "living", "on", "客厅人体存在传感器", { device_class: "occupancy" }),
  dev("binary_sensor.kids_presence", "kids", "on", "儿童房人体存在传感器", { device_class: "occupancy" }),
  dev("binary_sensor.front_door", "entry", "off", "入户大门门磁", { device_class: "door" }),
  dev("binary_sensor.kitchen_smoke", "kitchen", "off", "厨房烟雾报警器", { device_class: "smoke" }),
  dev("binary_sensor.kitchen_leak", "kitchen", "off", "厨房水槽水浸传感器", { device_class: "moisture" }),
  dev("binary_sensor.bath_master_leak", "bath_master", "off", "主卫水浸传感器", { device_class: "moisture" }),
];

export const APT_ENTITIES = Object.fromEntries(DEVICES.map((d) => [d.entry.entity_id, d.entry]));
export const APT_STATES = Object.fromEntries(DEVICES.map((d) => [d.state.entity_id, d.state]));
