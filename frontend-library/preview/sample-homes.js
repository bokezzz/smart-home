/**
 * 两套大尺寸精装智能家居例房：
 * 1. 260㎡ 环幕云端大平层（20.0m × 13.0m，15 间功能区，单层豪宅）
 * 2. 352㎡ 现代双层独栋别墅（16.0m × 11.0m × 2 层，19 间功能区，含 U 型楼梯贯通二层）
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

function makeBuilders(prefix) {
  let furnSeq = 0;
  let openSeq = 0;
  const item = (type, x, z, w, d, h, rotation = 0, extra = {}) => ({
    id: `${prefix}_m${++furnSeq}`,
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
  const hole = (type, room_id, edge, offset, width, extra = {}) => ({
    id: `${prefix}_o${++openSeq}`,
    room_id,
    edge,
    offset,
    width,
    type,
    sill: type === "door" ? 0 : 0.8,
    height: type === "door" ? 2.2 : 1.6,
    cover: null,
    contact: null,
    tilt: null,
    ...extra,
  });
  const place = (entity_id, x, z, y = null) => ({ entity_id, x, z, y });
  return { item, hole, place };
}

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

// ============================================================================
// 例房一：260㎡ 环幕云端大平层（20.0m × 13.0m）
// ============================================================================
const b260 = makeBuilders("f260");

const FLAT260_ROOMS = [
  // 西翼：x 0 ~ 5.0
  rect("f260_kitchen", "中西厨岛台", "f260_kitchen", 0, 0, 5.0, 4.2, "tiles"),
  rect("f260_laundry", "家政洗衣间", "f260_laundry", 0, 4.2, 2.6, 7.0, "tiles"),
  rect("f260_bath_guest", "公共客卫", "f260_bath_guest", 2.6, 4.2, 5.0, 7.0, "tiles"),
  rect("f260_elder", "南向长辈套房", "f260_elder", 0, 7.0, 5.0, 11.0, "wood"),
  rect("f260_west_balc", "西向观景露台", "f260_west_balc", 0, 11.0, 5.0, 13.0, "tiles"),
  // 中轴：x 5.0 ~ 14.4
  rect("f260_entry", "独立门厅玄关", "f260_entry", 5.0, 0, 8.6, 2.6, "stone"),
  rect("f260_study", "品茗书房", "f260_study", 8.6, 0, 14.4, 3.8, "oak"),
  rect("f260_dining", "宴会大餐厅", "f260_dining", 5.0, 2.6, 10.6, 6.2, "oak"),
  rect("f260_hall", "艺术过渡廊", "f260_hall", 10.6, 3.8, 14.4, 6.2, "oak"),
  rect("f260_living", "全景会客厅", "f260_living", 5.0, 6.2, 14.4, 11.0, "oak"),
  rect("f260_balcony", "环幕景观阳台", "f260_balcony", 5.0, 11.0, 14.4, 13.0, "tiles"),
  // 东翼：x 14.4 ~ 20.0
  rect("f260_kids", "儿童套房", "f260_kids", 14.4, 0, 20.0, 4.4, "wood"),
  rect("f260_closet", "步入式衣帽间", "f260_closet", 14.4, 4.4, 17.2, 7.0, "wood"),
  rect("f260_bath_master", "双台盆主卫", "f260_bath_master", 17.2, 4.4, 20.0, 7.0, "tiles"),
  rect("f260_master", "行政豪华主卧", "f260_master", 14.4, 7.0, 20.0, 13.0, "wood"),
];

const FLAT260_OPENINGS = [
  // 入户大门与室内通道
  b260.hole("door", "f260_entry", 0, 1.8, 1.4, { contact: "binary_sensor.f260_front_door" }),
  b260.hole("door", "f260_entry", 2, 1.8, 2.0, { style: "passage" }),
  b260.hole("door", "f260_kitchen", 1, 3.2, 1.6, { style: "passage" }),
  b260.hole("door", "f260_laundry", 0, 1.3, 0.9),
  b260.hole("door", "f260_bath_guest", 1, 1.4, 0.9),
  b260.hole("door", "f260_dining", 2, 2.8, 4.2, { style: "passage" }),
  b260.hole("door", "f260_hall", 3, 1.2, 1.6, { style: "passage" }),
  b260.hole("door", "f260_hall", 2, 1.9, 2.8, { style: "passage" }),
  b260.hole("door", "f260_study", 2, 3.8, 1.1),
  b260.hole("door", "f260_elder", 1, 1.5, 1.0),
  b260.hole("door", "f260_elder", 2, 2.5, 2.4, { style: "passage", height: 2.3, cover: "cover.f260_elder_curtain" }),
  b260.hole("door", "f260_living", 2, 4.7, 7.2, { style: "passage", height: 2.4, cover: "cover.f260_living_curtain" }),
  b260.hole("door", "f260_kids", 3, 4.0, 1.0),
  b260.hole("door", "f260_closet", 3, 1.3, 1.0),
  b260.hole("door", "f260_closet", 2, 1.4, 1.3, { style: "passage" }),
  b260.hole("door", "f260_bath_master", 3, 1.3, 0.9),
  // 环幕全景大窗
  b260.hole("window", "f260_west_balc", 2, 2.5, 4.2, { sill: 0.15, height: 2.4 }),
  b260.hole("window", "f260_balcony", 2, 4.7, 8.4, { sill: 0.15, height: 2.4 }),
  b260.hole("window", "f260_master", 2, 2.8, 4.4, { sill: 0.3, height: 2.2, cover: "cover.f260_master_curtain" }),
  b260.hole("window", "f260_master", 1, 3.0, 3.2, { sill: 0.4, height: 2.0 }),
  b260.hole("window", "f260_kitchen", 0, 2.5, 2.6),
  b260.hole("window", "f260_study", 0, 2.9, 3.4, { cover: "cover.f260_study_curtain" }),
  b260.hole("window", "f260_kids", 0, 2.8, 3.2, { cover: "cover.f260_kids_curtain" }),
  b260.hole("window", "f260_bath_master", 1, 1.3, 1.2, { sill: 1.1, height: 1.1 }),
];

const FLAT260_FURNITURE = [
  // 全景会客厅
  b260.item("rug", 9.6, 8.4, 4.8, 3.2, 0.02, 0),
  b260.item("sofa_u", 9.6, 7.6, 4.2, 2.4, 0.85, 0),
  b260.item("coffee_table", 9.6, 8.6, 1.8, 0.95, 0.42, 0),
  b260.item("armchair", 6.2, 8.6, 0.92, 0.92, 0.82, 90),
  b260.item("armchair", 13.0, 8.6, 0.92, 0.92, 0.82, 270),
  b260.item("tv_board", 9.6, 10.6, 3.8, 0.5, 0.48, 180),
  b260.item("tv_wall", 9.6, 10.8, 2.2, 0.08, 1.25, 180, { entity: "media_player.f260_living_tv" }),
  b260.item("plant", 5.6, 10.3, 0.65, 0.65, 1.75, 0),
  b260.item("plant", 13.7, 10.3, 0.65, 0.65, 1.65, 0),
  b260.item("lamp_ceiling", 9.6, 8.4, 0.95, 0.95, 0.14, 0, { entity: "light.f260_living_main" }),
  b260.item("lamp_floor", 6.0, 7.0, 0.45, 0.45, 1.75, 0, { entity: "light.f260_living_floor" }),
  b260.item("led_strip", 9.6, 10.75, 3.6, 0.06, 0.04, 0, { entity: "light.f260_living_strip" }),
  b260.item("robot_vacuum", 13.8, 6.8, 0.38, 0.38, 0.1, 0, { entity: "vacuum.f260_robot" }),

  // 环幕景观阳台 & 西露台 & 艺术过渡廊
  b260.item("sofa", 8.2, 12.1, 2.2, 0.88, 0.78, 180),
  b260.item("coffee_table", 8.2, 11.4, 1.0, 0.55, 0.42, 0),
  b260.item("armchair", 11.8, 12.0, 0.85, 0.85, 0.78, 210),
  b260.item("plant", 5.6, 12.4, 0.55, 0.55, 1.45, 0),
  b260.item("plant", 13.8, 12.4, 0.55, 0.55, 1.45, 0),
  b260.item("lamp_wall", 9.6, 11.15, 0.25, 0.25, 0.3, 0, { entity: "light.f260_balcony" }),
  b260.item("lamp_downlight", 12.5, 5.0, 0.2, 0.2, 0.05, 0, { entity: "light.f260_hall" }),
  b260.item("armchair", 2.5, 12.0, 0.85, 0.85, 0.78, 180),
  b260.item("plant", 0.7, 12.3, 0.5, 0.5, 1.35, 0),

  // 宴会大餐厅
  b260.item("table", 7.8, 4.4, 2.6, 1.1, 0.76, 0),
  b260.item("chair", 6.9, 3.6, 0.46, 0.46, 0.86, 0),
  b260.item("chair", 7.8, 3.6, 0.46, 0.46, 0.86, 0),
  b260.item("chair", 8.7, 3.6, 0.46, 0.46, 0.86, 0),
  b260.item("chair", 6.9, 5.2, 0.46, 0.46, 0.86, 180),
  b260.item("chair", 7.8, 5.2, 0.46, 0.46, 0.86, 180),
  b260.item("chair", 8.7, 5.2, 0.46, 0.46, 0.86, 180),
  b260.item("sideboard", 10.2, 4.4, 0.45, 2.2, 0.88, 270),
  b260.item("lamp_pendant", 7.8, 4.4, 0.6, 0.6, 0.35, 0, { entity: "light.f260_dining" }),

  // 中西厨岛台
  b260.item("kitchen", 2.4, 0.4, 4.2, 0.65, 0.92, 0),
  b260.item("stove", 1.5, 0.4, 0.8, 0.6, 0.94, 0),
  b260.item("sink", 3.4, 0.4, 0.8, 0.6, 0.94, 0),
  b260.item("island", 2.6, 2.4, 2.2, 0.95, 0.92, 0),
  b260.item("fridge_smart", 0.48, 2.4, 0.86, 0.78, 1.96, 90, { entity: "switch.f260_fridge" }),
  b260.item("dishwasher", 0.4, 3.6, 0.62, 0.62, 0.86, 90, { entity: "switch.f260_dishwasher" }),
  b260.item("lamp_ceiling", 2.5, 2.1, 0.55, 0.55, 0.1, 0, { entity: "light.f260_kitchen" }),

  // 家政间 & 客卫
  b260.item("washer", 0.45, 5.2, 0.64, 0.64, 0.86, 90, { entity: "switch.f260_washer" }),
  b260.item("dryer", 0.45, 6.0, 0.64, 0.64, 0.86, 90, { entity: "switch.f260_dryer" }),
  b260.item("lamp_downlight", 1.3, 5.6, 0.18, 0.18, 0.05, 0, { entity: "light.f260_laundry" }),
  b260.item("toilet", 3.2, 4.7, 0.42, 0.66, 0.78, 0),
  b260.item("shower", 4.3, 4.8, 1.0, 1.0, 2.1, 0),
  b260.item("vanity", 3.8, 6.6, 1.2, 0.5, 0.84, 180),
  b260.item("lamp_downlight", 3.8, 5.6, 0.18, 0.18, 0.05, 0, { entity: "light.f260_bath_guest" }),

  // 玄关 & 品茗书房
  b260.item("tall_cabinet", 5.3, 1.3, 0.45, 1.8, 2.4, 90),
  b260.item("bench", 8.1, 1.3, 0.45, 1.2, 0.46, 270),
  b260.item("lamp_downlight", 6.8, 1.3, 0.2, 0.2, 0.05, 0, { entity: "light.f260_entry" }),
  b260.item("desk", 11.5, 1.2, 2.0, 0.85, 0.75, 0),
  b260.item("office_chair", 11.5, 2.05, 0.6, 0.6, 0.96, 180),
  b260.item("bookshelf", 9.0, 1.9, 0.4, 2.6, 2.3, 90),
  b260.item("sofa", 13.7, 1.9, 1.8, 0.82, 0.78, 270),
  b260.item("lamp_ceiling", 11.5, 1.9, 0.55, 0.55, 0.1, 0, { entity: "light.f260_study" }),

  // 南向长辈套房
  b260.item("bed", 2.0, 9.0, 1.8, 2.1, 0.6, 90),
  b260.item("nightstand", 0.5, 7.6, 0.5, 0.45, 0.52, 90),
  b260.item("nightstand", 0.5, 10.4, 0.5, 0.45, 0.52, 90),
  b260.item("wardrobe", 4.5, 9.4, 0.6, 2.2, 2.3, 270),
  b260.item("lamp_ceiling", 2.5, 9.0, 0.55, 0.55, 0.1, 0, { entity: "light.f260_elder" }),

  // 儿童套房
  b260.item("bed", 18.2, 1.8, 1.5, 2.05, 0.58, 270),
  b260.item("nightstand", 19.3, 3.1, 0.46, 0.44, 0.5, 270),
  b260.item("desk", 16.2, 0.8, 1.5, 0.7, 0.74, 0),
  b260.item("office_chair", 16.2, 1.5, 0.56, 0.56, 0.92, 180),
  b260.item("wardrobe", 14.8, 2.2, 0.6, 2.2, 2.3, 90),
  b260.item("lamp_fan", 17.2, 2.2, 1.0, 1.0, 0.28, 0, { entity: "light.f260_kids" }),

  // 步入式衣帽间 & 双台盆主卫
  b260.item("wardrobe", 15.8, 4.75, 2.4, 0.55, 2.4, 0),
  b260.item("wardrobe", 16.85, 6.0, 0.55, 1.6, 2.4, 270),
  b260.item("lamp_downlight", 15.8, 5.7, 0.18, 0.18, 0.05, 0, { entity: "light.f260_closet" }),
  b260.item("bathtub", 19.3, 5.7, 0.85, 1.85, 0.58, 270),
  b260.item("vanity", 18.2, 4.75, 1.5, 0.52, 0.84, 0),
  b260.item("toilet", 17.8, 6.5, 0.42, 0.66, 0.78, 180),
  b260.item("lamp_downlight", 18.6, 5.7, 0.18, 0.18, 0.05, 0, { entity: "light.f260_bath_master" }),

  // 行政豪华主卧
  b260.item("rug", 17.4, 9.8, 3.4, 2.8, 0.02, 0),
  b260.item("bed", 18.4, 9.8, 2.1, 2.2, 0.62, 270),
  b260.item("nightstand", 19.5, 8.3, 0.55, 0.48, 0.52, 270),
  b260.item("nightstand", 19.5, 11.3, 0.55, 0.48, 0.52, 270),
  b260.item("sofa", 15.4, 10.0, 1.8, 0.85, 0.78, 90),
  b260.item("coffee_table", 16.4, 10.0, 0.75, 0.75, 0.42, 0),
  b260.item("lamp_ceiling", 17.2, 9.8, 0.72, 0.72, 0.12, 0, { entity: "light.f260_master_main" }),
  b260.item("lamp_wall", 19.8, 8.3, 0.22, 0.22, 0.35, 270, { entity: "light.f260_master_bedside" }),
];

const FLAT260_PLACEMENTS = [
  b260.place("climate.f260_living_ac", 14.0, 8.4),
  b260.place("cover.f260_living_curtain", 9.6, 10.9),
  b260.place("fan.f260_air_purifier", 5.5, 8.4),
  b260.place("media_player.f260_living_speaker", 7.8, 10.4),
  b260.place("sensor.f260_living_temp", 8.8, 6.8),
  b260.place("sensor.f260_living_humidity", 10.4, 6.8),
  b260.place("sensor.f260_living_lux", 9.6, 6.8),
  b260.place("sensor.f260_living_pm25", 11.4, 6.8),
  b260.place("sensor.f260_home_power", 5.5, 1.8),
  b260.place("binary_sensor.f260_living_presence", 9.6, 8.8),
  b260.place("binary_sensor.f260_hall_presence", 12.5, 5.0),
  b260.place("climate.f260_master_ac", 15.0, 8.0),
  b260.place("cover.f260_master_curtain", 17.2, 12.8),
  b260.place("sensor.f260_master_temp", 16.2, 9.2),
  b260.place("sensor.f260_master_humidity", 16.2, 10.4),
  b260.place("fan.f260_bath_master_fan", 18.6, 5.0),
  b260.place("binary_sensor.f260_bath_leak", 18.0, 5.2),
  b260.place("climate.f260_study_ac", 13.8, 1.0),
  b260.place("cover.f260_study_curtain", 11.5, 0.3),
  b260.place("climate.f260_kids_ac", 15.0, 1.0),
  b260.place("cover.f260_kids_curtain", 17.2, 0.3),
  b260.place("climate.f260_elder_ac", 4.5, 8.0),
  b260.place("cover.f260_elder_curtain", 2.5, 10.8),
  b260.place("lock.f260_front_door", 6.8, 0.45),
  b260.place("binary_sensor.f260_front_door", 6.8, 0.2),
  b260.place("binary_sensor.f260_kitchen_smoke", 2.5, 1.5),
  b260.place("binary_sensor.f260_kitchen_leak", 3.4, 0.9),
  b260.place("binary_sensor.f260_laundry_leak", 1.2, 5.6),
];

const FLAT260_DEVICES = [
  // 照明（17路）
  dev("light.f260_living_main", "f260_living", "on", "会客厅主吸顶灯", { brightness: 220, color_temp_kelvin: 4000, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp"] }),
  dev("light.f260_living_floor", "f260_living", "on", "会客厅落地灯", { brightness: 175, color_temp_kelvin: 3000, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp", "rgb"] }),
  dev("light.f260_living_strip", "f260_living", "on", "环幕电视背景灯带", { brightness: 155, color_temp_kelvin: 3200, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, rgb_color: [255, 196, 120], supported_color_modes: ["color_temp", "rgb"] }),
  dev("light.f260_balcony", "f260_balcony", "on", "环幕阳台氛围壁灯", { brightness: 140, color_temp_kelvin: 3000, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp", "rgb"] }),
  dev("light.f260_hall", "f260_hall", "on", "艺术过渡廊射灯", { brightness: 165, color_temp_kelvin: 3600, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp"] }),
  dev("light.f260_dining", "f260_dining", "on", "宴会餐厅吊灯", { brightness: 200, color_temp_kelvin: 3300, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp"] }),
  dev("light.f260_kitchen", "f260_kitchen", "on", "中西厨岛台主灯", { brightness: 210, color_temp_kelvin: 4800, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp"] }),
  dev("light.f260_laundry", "f260_laundry", "off", "家政洗衣间筒灯", { color_temp_kelvin: 5000, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp"] }),
  dev("light.f260_entry", "f260_entry", "on", "门厅迎宾筒灯", { brightness: 180, color_temp_kelvin: 3500, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp"] }),
  dev("light.f260_study", "f260_study", "on", "品茗书房主灯", { brightness: 210, color_temp_kelvin: 4400, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp"] }),
  dev("light.f260_elder", "f260_elder", "on", "长辈套房吸顶灯", { brightness: 155, color_temp_kelvin: 3200, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp"] }),
  dev("light.f260_kids", "f260_kids", "on", "儿童套房风扇灯", { brightness: 200, color_temp_kelvin: 4000, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp", "rgb"] }),
  dev("light.f260_closet", "f260_closet", "on", "衣帽间感应灯", { brightness: 190, color_temp_kelvin: 4000, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp"] }),
  dev("light.f260_bath_master", "f260_bath_master", "off", "主卫浴霸射灯", { color_temp_kelvin: 4800, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp"] }),
  dev("light.f260_bath_guest", "f260_bath_guest", "off", "客卫射灯", { color_temp_kelvin: 4800, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp"] }),
  dev("light.f260_master_main", "f260_master", "off", "行政主卧主灯", { color_temp_kelvin: 3500, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp"] }),
  dev("light.f260_master_bedside", "f260_master", "on", "主卧床头壁灯", { brightness: 110, color_temp_kelvin: 2800, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp", "rgb"] }),
  // 空调与新风净化（7台）
  dev("climate.f260_living_ac", "f260_living", "cool", "会客厅中央空调", { temperature: 25, current_temperature: 27.6, min_temp: 16, max_temp: 30, hvac_modes: ["off", "cool", "heat", "dry", "fan_only", "auto"], fan_mode: "auto", fan_modes: ["auto", "low", "medium", "high"], swing_mode: "vertical", swing_modes: ["off", "vertical", "horizontal", "both"] }),
  dev("climate.f260_master_ac", "f260_master", "cool", "行政主卧空调", { temperature: 26, current_temperature: 26.2, min_temp: 16, max_temp: 30, hvac_modes: ["off", "cool", "heat", "dry", "fan_only", "auto"], fan_mode: "low", fan_modes: ["auto", "low", "medium", "high"], swing_mode: "off", swing_modes: ["off", "vertical", "horizontal", "both"] }),
  dev("climate.f260_study_ac", "f260_study", "off", "品茗书房空调", { temperature: 25, current_temperature: 26.9, min_temp: 16, max_temp: 30, hvac_modes: ["off", "cool", "heat", "dry", "fan_only", "auto"], fan_mode: "auto", fan_modes: ["auto", "low", "medium", "high"], swing_mode: "off", swing_modes: ["off", "vertical", "horizontal", "both"] }),
  dev("climate.f260_kids_ac", "f260_kids", "off", "儿童套房空调", { temperature: 26, current_temperature: 26.7, min_temp: 16, max_temp: 30, hvac_modes: ["off", "cool", "heat", "dry", "fan_only", "auto"], fan_mode: "auto", fan_modes: ["auto", "low", "medium", "high"], swing_mode: "off", swing_modes: ["off", "vertical", "horizontal", "both"] }),
  dev("climate.f260_elder_ac", "f260_elder", "cool", "长辈房柔风空调", { temperature: 27, current_temperature: 26.5, min_temp: 16, max_temp: 30, hvac_modes: ["off", "cool", "heat", "dry", "fan_only", "auto"], fan_mode: "low", fan_modes: ["auto", "low", "medium", "high"], swing_mode: "off", swing_modes: ["off", "vertical", "horizontal", "both"] }),
  dev("fan.f260_air_purifier", "f260_living", "on", "全屋新风空气净化器", { percentage: 60, preset_mode: "auto" }),
  dev("fan.f260_bath_master_fan", "f260_bath_master", "off", "主卫智能浴霸排风", { percentage: 0 }),
  // 电动窗帘（5套）
  dev("cover.f260_living_curtain", "f260_living", "open", "环幕阳台电动窗帘", { current_position: 90, supported_features: 15 }),
  dev("cover.f260_master_curtain", "f260_master", "open", "主卧落地电动窗帘", { current_position: 40, supported_features: 15 }),
  dev("cover.f260_elder_curtain", "f260_elder", "open", "长辈房露台电动窗帘", { current_position: 70, supported_features: 15 }),
  dev("cover.f260_study_curtain", "f260_study", "open", "品茗书房百叶窗帘", { current_position: 80, supported_features: 15 }),
  dev("cover.f260_kids_curtain", "f260_kids", "closed", "儿童房遮光电动窗帘", { current_position: 0, supported_features: 15 }),
  // 影音与智能家电（7台）
  dev("media_player.f260_living_tv", "f260_living", "playing", "会客厅 98寸激光电视", { volume_level: 0.35, media_title: "4K 家庭影院" }),
  dev("media_player.f260_living_speaker", "f260_living", "paused", "会客厅智能音箱", { volume_level: 0.4, media_title: "轻音乐电台" }),
  dev("vacuum.f260_robot", "f260_living", "docked", "全能基站扫拖机器人", { battery_level: 96, fan_speed: "标准" }),
  dev("switch.f260_fridge", "f260_kitchen", "on", "对开门智能冰箱", { power_w: 68 }),
  dev("switch.f260_dishwasher", "f260_kitchen", "off", "嵌入式智能洗碗机", { power_w: 0 }),
  dev("switch.f260_washer", "f260_laundry", "on", "滚筒智能洗衣机", { power_w: 420 }),
  dev("switch.f260_dryer", "f260_laundry", "off", "热泵智能烘干机", { power_w: 0 }),
  // 智能门锁、环境监测与安防传感器（13台）
  dev("lock.f260_front_door", "f260_entry", "locked", "入户人脸指纹智能锁", { battery_level: 88 }),
  dev("sensor.f260_living_temp", "f260_living", "27.6", "会客厅温度传感器", { unit_of_measurement: "℃", device_class: "temperature" }),
  dev("sensor.f260_living_humidity", "f260_living", "62", "会客厅湿度传感器", { unit_of_measurement: "%", device_class: "humidity" }),
  dev("sensor.f260_living_lux", "f260_living", "310", "会客厅光照传感器", { unit_of_measurement: "lx", device_class: "illuminance" }),
  dev("sensor.f260_living_pm25", "f260_living", "14", "全屋 PM2.5 空气质量", { unit_of_measurement: "µg/m³", device_class: "pm25" }),
  dev("sensor.f260_home_power", "f260_entry", "1680", "全屋实时总功率", { unit_of_measurement: "W", device_class: "power" }),
  dev("sensor.f260_master_temp", "f260_master", "26.2", "主卧温度传感器", { unit_of_measurement: "℃", device_class: "temperature" }),
  dev("sensor.f260_master_humidity", "f260_master", "54", "主卧湿度传感器", { unit_of_measurement: "%", device_class: "humidity" }),
  dev("binary_sensor.f260_living_presence", "f260_living", "on", "会客厅人体存在传感器", { device_class: "occupancy" }),
  dev("binary_sensor.f260_hall_presence", "f260_hall", "off", "艺术廊人体感应传感器", { device_class: "occupancy" }),
  dev("binary_sensor.f260_front_door", "f260_entry", "off", "门厅子母门门磁", { device_class: "door" }),
  dev("binary_sensor.f260_kitchen_smoke", "f260_kitchen", "off", "厨房烟雾报警器", { device_class: "smoke" }),
  dev("binary_sensor.f260_kitchen_leak", "f260_kitchen", "off", "厨房水槽水浸传感器", { device_class: "moisture" }),
  dev("binary_sensor.f260_laundry_leak", "f260_laundry", "off", "洗衣间水浸传感器", { device_class: "moisture" }),
  dev("binary_sensor.f260_bath_leak", "f260_bath_master", "off", "主卫水浸传感器", { device_class: "moisture" }),
];

export const FLAT_260_PLAN = {
  id: "flat_260",
  name: "260㎡ 云端大平层",
  icon: "🏢",
  site: null,
  building: {
    version: 1,
    settings: {
      wall_exterior: 0.24,
      wall_interior: 0.12,
      grid: 0.05,
      sky: false,
      sun_shadow: false,
      roof: { type: "none" },
      start_view: { target: { x: 10.0, y: 0.5, z: 6.5 }, radius: 24.5, theta: 0.56, phi: 0.85 },
    },
    floors: [
      {
        id: "f260_1",
        name: "260㎡ 环幕云端大平层",
        elevation: 0,
        height: 3.0,
        cut_height: 1.35,
        rooms: FLAT260_ROOMS,
        openings: FLAT260_OPENINGS,
        furniture: FLAT260_FURNITURE,
        placements: FLAT260_PLACEMENTS,
        background: null,
      },
    ],
  },
};

// ============================================================================
// 例房二：352㎡ 现代双层独栋别墅（16.0m × 11.0m × 2 层）
// ============================================================================
const b340 = makeBuilders("v340");

const VILLA_F1_ROOMS = [
  rect("v340_entry", "一层门厅", "v340_entry", 0, 0, 3.6, 3.0, "stone"),
  rect("v340_kitchen", "中西双厨", "v340_kitchen", 3.6, 0, 8.4, 4.2, "tiles"),
  rect("v340_stairs1", "挑空楼梯间", "v340_stairs1", 8.4, 0, 11.8, 4.2, "oak"),
  rect("v340_guest1", "一层长辈套房", "v340_guest1", 11.8, 0, 16.0, 4.2, "wood"),
  rect("v340_bath1", "一层客卫", "v340_bath1", 0, 3.0, 3.6, 5.4, "tiles"),
  rect("v340_tea", "家庭影音茶室", "v340_tea", 0, 5.4, 3.6, 9.2, "wood"),
  rect("v340_dining", "宴会大餐厅", "v340_dining", 3.6, 4.2, 8.4, 9.2, "oak"),
  rect("v340_living", "挑高会客厅", "v340_living", 8.4, 4.2, 16.0, 9.2, "oak"),
  rect("v340_terrace1", "南向花园露台", "v340_terrace1", 0, 9.2, 16.0, 11.0, "tiles"),
];

const VILLA_F1_OPENINGS = [
  b340.hole("door", "v340_entry", 0, 1.8, 1.4, { contact: "binary_sensor.v340_front_door" }),
  b340.hole("door", "v340_entry", 1, 1.5, 1.5, { style: "passage" }),
  b340.hole("door", "v340_kitchen", 2, 2.4, 3.0, { style: "passage" }),
  b340.hole("door", "v340_bath1", 1, 1.2, 0.9),
  b340.hole("door", "v340_tea", 1, 1.9, 1.4, { style: "passage" }),
  b340.hole("door", "v340_dining", 1, 2.5, 3.8, { style: "passage" }),
  b340.hole("door", "v340_stairs1", 2, 1.7, 2.2, { style: "passage" }),
  b340.hole("door", "v340_guest1", 2, 1.2, 1.0),
  b340.hole("door", "v340_living", 2, 3.8, 5.8, { style: "passage", height: 2.5, cover: "cover.v340_living_curtain" }),
  b340.hole("door", "v340_dining", 2, 2.4, 3.2, { style: "passage", height: 2.4, cover: "cover.v340_dining_curtain" }),
  b340.hole("window", "v340_terrace1", 2, 8.0, 13.6, { sill: 0.15, height: 2.4 }),
  b340.hole("window", "v340_kitchen", 0, 2.4, 2.8),
  b340.hole("window", "v340_guest1", 0, 2.1, 2.4, { cover: "cover.v340_guest1_curtain" }),
  b340.hole("window", "v340_tea", 3, 1.9, 2.0),
];

const VILLA_F1_FURNITURE = [
  // 一层挑高会客厅
  b340.item("rug", 12.2, 6.8, 4.4, 3.0, 0.02, 0),
  b340.item("sofa_l", 11.8, 6.0, 3.6, 2.1, 0.85, 0),
  b340.item("coffee_table", 12.0, 7.1, 1.6, 0.85, 0.42, 0),
  b340.item("armchair", 14.8, 6.8, 0.9, 0.9, 0.82, 270),
  b340.item("tv_board", 12.2, 8.8, 3.2, 0.48, 0.48, 180),
  b340.item("tv_wall", 12.2, 9.0, 2.1, 0.08, 1.2, 180, { entity: "media_player.v340_living_tv" }),
  b340.item("plant", 9.0, 8.6, 0.6, 0.6, 1.7, 0),
  b340.item("plant", 15.3, 8.6, 0.6, 0.6, 1.6, 0),
  b340.item("lamp_ceiling", 12.2, 6.8, 0.9, 0.9, 0.14, 0, { entity: "light.v340_living_main" }),
  b340.item("lamp_floor", 9.4, 5.4, 0.42, 0.42, 1.75, 0, { entity: "light.v340_living_floor" }),
  b340.item("led_strip", 12.2, 8.95, 3.0, 0.06, 0.04, 0, { entity: "light.v340_living_strip" }),
  b340.item("robot_vacuum", 15.4, 5.2, 0.38, 0.38, 0.1, 0, { entity: "vacuum.v340_robot" }),

  // 挑空楼梯间（U 型楼梯贴北墙靠西放置，自动贯通二层楼板，东侧与南侧留出宽敞走廊）
  b340.item("stairs_u", 9.65, 1.55, 2.2, 2.75, 3.1, 0),
  b340.item("lamp_pendant", 9.65, 1.55, 0.55, 0.55, 0.5, 0, { entity: "light.v340_stairs" }),

  // 一层宴会餐厅 & 中西双厨
  b340.item("table", 6.0, 6.6, 2.4, 1.05, 0.76, 0),
  b340.item("chair", 5.2, 5.8, 0.46, 0.46, 0.86, 0),
  b340.item("chair", 6.0, 5.8, 0.46, 0.46, 0.86, 0),
  b340.item("chair", 6.8, 5.8, 0.46, 0.46, 0.86, 0),
  b340.item("chair", 5.2, 7.4, 0.46, 0.46, 0.86, 180),
  b340.item("chair", 6.0, 7.4, 0.46, 0.46, 0.86, 180),
  b340.item("chair", 6.8, 7.4, 0.46, 0.46, 0.86, 180),
  b340.item("lamp_pendant", 6.0, 6.6, 0.55, 0.55, 0.35, 0, { entity: "light.v340_dining" }),
  b340.item("kitchen", 6.0, 0.4, 4.0, 0.65, 0.92, 0),
  b340.item("stove", 5.0, 0.4, 0.8, 0.6, 0.94, 0),
  b340.item("sink", 6.9, 0.4, 0.8, 0.6, 0.94, 0),
  b340.item("island", 6.0, 2.3, 2.2, 0.9, 0.92, 0),
  b340.item("fridge_smart", 4.1, 2.3, 0.86, 0.76, 1.95, 90, { entity: "switch.v340_fridge" }),
  b340.item("dishwasher", 7.9, 2.3, 0.62, 0.62, 0.86, 270, { entity: "switch.v340_dishwasher" }),
  b340.item("lamp_ceiling", 6.0, 2.1, 0.55, 0.55, 0.1, 0, { entity: "light.v340_kitchen" }),

  // 门厅、客卫、茶室、一层长辈房、花园露台
  b340.item("tall_cabinet", 0.4, 1.5, 0.45, 1.8, 2.4, 90),
  b340.item("lamp_downlight", 1.8, 1.5, 0.18, 0.18, 0.05, 0, { entity: "light.v340_entry" }),
  b340.item("toilet", 0.6, 3.6, 0.42, 0.66, 0.78, 90),
  b340.item("vanity", 1.8, 5.0, 1.2, 0.5, 0.84, 180),
  b340.item("lamp_downlight", 1.8, 4.2, 0.18, 0.18, 0.05, 0, { entity: "light.v340_bath1" }),
  b340.item("sofa", 0.8, 7.3, 2.0, 0.85, 0.8, 90),
  b340.item("coffee_table", 2.0, 7.3, 0.8, 1.2, 0.42, 0),
  b340.item("lamp_ceiling", 1.8, 7.3, 0.48, 0.48, 0.1, 0, { entity: "light.v340_tea" }),
  b340.item("bed", 14.3, 2.3, 1.8, 2.05, 0.6, 270),
  b340.item("nightstand", 15.4, 1.0, 0.48, 0.44, 0.5, 270),
  b340.item("wardrobe", 12.2, 1.8, 0.58, 2.0, 2.3, 90),
  b340.item("lamp_ceiling", 13.9, 2.4, 0.5, 0.5, 0.1, 0, { entity: "light.v340_guest1" }),
  b340.item("sofa", 6.0, 10.2, 2.2, 0.85, 0.78, 180),
  b340.item("armchair", 11.5, 10.1, 0.85, 0.85, 0.78, 210),
  b340.item("plant", 1.2, 10.3, 0.55, 0.55, 1.5, 0),
  b340.item("plant", 14.8, 10.3, 0.55, 0.55, 1.5, 0),
  b340.item("lamp_wall", 8.0, 9.35, 0.25, 0.25, 0.3, 0, { entity: "light.v340_terrace1" }),
];

const VILLA_F1_PLACEMENTS = [
  b340.place("climate.v340_living_ac", 15.4, 6.8),
  b340.place("climate.v340_guest1_ac", 12.3, 3.6),
  b340.place("fan.v340_fresh_air", 9.0, 5.0),
  b340.place("media_player.v340_tea_speaker", 2.0, 6.0),
  b340.place("cover.v340_living_curtain", 12.2, 9.1),
  b340.place("cover.v340_dining_curtain", 6.0, 9.1),
  b340.place("cover.v340_guest1_curtain", 13.9, 0.3),
  b340.place("lock.v340_front_door", 1.8, 0.45),
  b340.place("sensor.v340_living_temp", 11.2, 5.0),
  b340.place("sensor.v340_living_humidity", 12.8, 5.0),
  b340.place("sensor.v340_living_lux", 12.0, 5.0),
  b340.place("sensor.v340_living_pm25", 13.6, 5.0),
  b340.place("sensor.v340_home_power", 0.6, 0.6),
  b340.place("binary_sensor.v340_living_presence", 12.2, 7.0),
  b340.place("binary_sensor.v340_front_door", 1.8, 0.2),
  b340.place("binary_sensor.v340_kitchen_smoke", 6.0, 1.4),
  b340.place("binary_sensor.v340_kitchen_leak", 6.9, 0.9),
  b340.place("binary_sensor.v340_bath1_leak", 1.8, 4.6),
];

// 二层：16.0m × 11.0m（elevation: 3.1m, height: 2.9m）
const VILLA_F2_ROOMS = [
  rect("v340_closet2", "主卧衣帽间", "v340_closet2", 0, 0, 3.0, 4.2, "wood"),
  rect("v340_bath2_m", "主卧星空卫浴", "v340_bath2_m", 3.0, 0, 5.8, 4.2, "tiles"),
  rect("v340_study2", "二层总裁书房", "v340_study2", 5.8, 0, 8.4, 4.2, "oak"),
  rect("v340_stairs2", "二层楼梯间", "v340_stairs2", 8.4, 0, 11.8, 4.2, "oak"),
  rect("v340_bath2_g", "二层公共卫浴", "v340_bath2_g", 11.8, 0, 16.0, 3.0, "tiles"),
  rect("v340_kids2", "二层儿童房", "v340_kids2", 11.8, 3.0, 16.0, 6.8, "wood"),
  rect("v340_bed2", "二层南向次卧", "v340_bed2", 11.8, 6.8, 16.0, 11.0, "wood"),
  rect("v340_master2", "二层豪华主卧", "v340_master2", 0, 4.2, 6.4, 9.2, "wood"),
  rect("v340_lounge2", "二层起居茶厅", "v340_lounge2", 6.4, 4.2, 11.8, 9.2, "oak"),
  rect("v340_terrace2", "二层星空露台", "v340_terrace2", 0, 9.2, 11.8, 11.0, "tiles"),
];

const VILLA_F2_OPENINGS = [
  b340.hole("door", "v340_stairs2", 2, 1.7, 2.2, { style: "passage" }),
  b340.hole("door", "v340_study2", 2, 1.3, 1.0),
  b340.hole("door", "v340_master2", 1, 2.0, 1.1),
  b340.hole("door", "v340_closet2", 2, 1.5, 1.2, { style: "passage" }),
  b340.hole("door", "v340_bath2_m", 2, 1.4, 0.9),
  b340.hole("door", "v340_bath2_g", 3, 0.85, 0.9),
  b340.hole("door", "v340_kids2", 3, 1.9, 1.0),
  b340.hole("door", "v340_bed2", 3, 1.2, 1.0),
  b340.hole("door", "v340_master2", 2, 3.2, 3.4, { style: "passage", height: 2.3, cover: "cover.v340_master_curtain" }),
  b340.hole("door", "v340_lounge2", 2, 2.7, 3.2, { style: "passage", height: 2.3, cover: "cover.v340_lounge2_curtain" }),
  b340.hole("window", "v340_terrace2", 2, 5.9, 10.4, { sill: 0.15, height: 2.2 }),
  b340.hole("window", "v340_bed2", 2, 2.1, 2.8, { sill: 0.4, height: 1.9, cover: "cover.v340_bed2_curtain" }),
  b340.hole("window", "v340_kids2", 1, 1.9, 2.2, { cover: "cover.v340_kids2_curtain" }),
  b340.hole("window", "v340_study2", 0, 1.3, 1.8),
  b340.hole("window", "v340_bath2_m", 0, 1.4, 1.4, { sill: 1.1, height: 1.1 }),
];

const VILLA_F2_FURNITURE = [
  // 注：一层 stairs_u（高 3.1m）会自动在二层楼板精准切割楼梯洞口并与顶步齐平，无需额外叠加 stairwell
  // 二层豪华主卧
  b340.item("rug", 3.0, 6.8, 3.2, 2.6, 0.02, 0),
  b340.item("bed", 1.8, 6.8, 2.1, 2.2, 0.62, 90),
  b340.item("nightstand", 0.5, 5.4, 0.5, 0.46, 0.52, 90),
  b340.item("nightstand", 0.5, 8.2, 0.5, 0.46, 0.52, 90),
  b340.item("sofa", 5.2, 6.8, 1.8, 0.82, 0.78, 270),
  b340.item("lamp_ceiling", 3.2, 6.8, 0.7, 0.7, 0.12, 0, { entity: "light.v340_master2_main" }),
  b340.item("lamp_wall", 0.25, 5.4, 0.22, 0.22, 0.35, 90, { entity: "light.v340_master2_bedside" }),
  // 衣帽间 & 主卫 & 总裁书房
  b340.item("wardrobe", 0.45, 2.0, 0.55, 2.8, 2.4, 90),
  b340.item("wardrobe", 2.55, 2.0, 0.55, 2.4, 2.4, 270),
  b340.item("lamp_downlight", 1.5, 2.1, 0.18, 0.18, 0.05, 0, { entity: "light.v340_closet2" }),
  b340.item("bathtub", 4.4, 0.85, 1.8, 0.85, 0.58, 0),
  b340.item("vanity", 4.4, 3.7, 1.4, 0.5, 0.84, 180),
  b340.item("toilet", 3.5, 2.2, 0.42, 0.66, 0.78, 90),
  b340.item("lamp_downlight", 4.4, 2.1, 0.18, 0.18, 0.05, 0, { entity: "light.v340_bath2_m" }),
  b340.item("desk", 7.1, 1.2, 1.8, 0.8, 0.75, 0),
  b340.item("office_chair", 7.1, 2.0, 0.58, 0.58, 0.94, 180),
  b340.item("bookshelf", 6.1, 2.2, 0.38, 2.2, 2.2, 90),
  b340.item("lamp_ceiling", 7.1, 2.1, 0.48, 0.48, 0.1, 0, { entity: "light.v340_study2" }),
  // 二层起居茶厅
  b340.item("sofa", 9.1, 5.8, 2.4, 0.9, 0.82, 0),
  b340.item("coffee_table", 9.1, 7.0, 1.2, 0.7, 0.42, 0),
  b340.item("armchair", 7.3, 7.0, 0.82, 0.82, 0.8, 90),
  b340.item("lamp_ceiling", 9.1, 6.8, 0.6, 0.6, 0.12, 0, { entity: "light.v340_lounge2" }),
  // 二层儿童房、次卧、客卫、星空露台
  b340.item("bed", 14.4, 4.9, 1.45, 2.0, 0.58, 270),
  b340.item("desk", 12.8, 3.6, 1.3, 0.65, 0.74, 0),
  b340.item("office_chair", 12.8, 4.3, 0.52, 0.52, 0.9, 180),
  b340.item("lamp_fan", 13.9, 4.9, 0.92, 0.92, 0.26, 0, { entity: "light.v340_kids2" }),
  b340.item("bed", 14.3, 8.8, 1.8, 2.05, 0.6, 270),
  b340.item("wardrobe", 12.2, 8.8, 0.58, 2.0, 2.3, 90),
  b340.item("lamp_ceiling", 13.9, 8.9, 0.55, 0.55, 0.1, 0, { entity: "light.v340_bed2" }),
  b340.item("shower", 15.2, 0.8, 1.0, 1.0, 2.1, 0),
  b340.item("vanity", 13.6, 0.45, 1.2, 0.5, 0.84, 0),
  b340.item("toilet", 15.2, 2.3, 0.42, 0.66, 0.78, 270),
  b340.item("lamp_downlight", 13.9, 1.5, 0.18, 0.18, 0.05, 0, { entity: "light.v340_bath2_g" }),
  b340.item("armchair", 3.6, 10.1, 0.85, 0.85, 0.78, 180),
  b340.item("armchair", 8.2, 10.1, 0.85, 0.85, 0.78, 180),
  b340.item("plant", 0.8, 10.3, 0.55, 0.55, 1.45, 0),
  b340.item("plant", 11.0, 10.3, 0.55, 0.55, 1.45, 0),
  b340.item("lamp_wall", 5.9, 9.35, 0.25, 0.25, 0.3, 0, { entity: "light.v340_terrace2" }),
];

const VILLA_F2_PLACEMENTS = [
  b340.place("climate.v340_master2_ac", 5.8, 5.4),
  b340.place("climate.v340_study2_ac", 7.8, 0.8),
  b340.place("fan.v340_bath2_m_fan", 4.4, 1.6),
  b340.place("cover.v340_master_curtain", 3.2, 9.1),
  b340.place("cover.v340_lounge2_curtain", 9.1, 9.1),
  b340.place("cover.v340_kids2_curtain", 15.7, 4.9),
  b340.place("cover.v340_bed2_curtain", 13.9, 10.8),
  b340.place("sensor.v340_master2_temp", 3.4, 5.0),
  b340.place("sensor.v340_master2_humidity", 4.4, 5.0),
  b340.place("binary_sensor.v340_lounge2_presence", 9.1, 5.0),
  b340.place("binary_sensor.v340_bath2_m_leak", 4.4, 3.2),
  b340.place("climate.v340_kids2_ac", 12.4, 6.2),
  b340.place("climate.v340_bed2_ac", 12.4, 10.4),
];

const VILLA_DEVICES = [
  // 照明（21路）
  dev("light.v340_living_main", "v340_living", "on", "一层挑高客厅主灯", { brightness: 225, color_temp_kelvin: 4000, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp"] }),
  dev("light.v340_living_floor", "v340_living", "on", "一层客厅落地灯", { brightness: 170, color_temp_kelvin: 3000, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp", "rgb"] }),
  dev("light.v340_living_strip", "v340_living", "on", "客厅电视氛围灯带", { brightness: 150, color_temp_kelvin: 3200, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, rgb_color: [255, 196, 120], supported_color_modes: ["color_temp", "rgb"] }),
  dev("light.v340_stairs", "v340_stairs1", "on", "挑空中庭水晶吊灯", { brightness: 210, color_temp_kelvin: 3400, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp"] }),
  dev("light.v340_dining", "v340_dining", "on", "一层宴会餐厅吊灯", { brightness: 195, color_temp_kelvin: 3300, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp"] }),
  dev("light.v340_kitchen", "v340_kitchen", "on", "中西双厨主灯", { brightness: 215, color_temp_kelvin: 4800, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp"] }),
  dev("light.v340_entry", "v340_entry", "on", "一层门厅筒灯", { brightness: 185, color_temp_kelvin: 3500, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp"] }),
  dev("light.v340_bath1", "v340_bath1", "off", "一层客卫射灯", { color_temp_kelvin: 4800, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp"] }),
  dev("light.v340_tea", "v340_tea", "on", "影音茶室暖光灯", { brightness: 140, color_temp_kelvin: 2900, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp", "rgb"] }),
  dev("light.v340_guest1", "v340_guest1", "off", "一层长辈房主灯", { color_temp_kelvin: 3200, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp"] }),
  dev("light.v340_terrace1", "v340_terrace1", "on", "一层花园露台氛围灯", { brightness: 145, color_temp_kelvin: 3000, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp", "rgb"] }),
  dev("light.v340_master2_main", "v340_master2", "on", "二层主卧吸顶灯", { brightness: 180, color_temp_kelvin: 3400, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp"] }),
  dev("light.v340_master2_bedside", "v340_master2", "on", "二层主卧床头壁灯", { brightness: 105, color_temp_kelvin: 2800, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp", "rgb"] }),
  dev("light.v340_closet2", "v340_closet2", "on", "主卧衣帽间感应灯", { brightness: 180, color_temp_kelvin: 4000, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp"] }),
  dev("light.v340_bath2_m", "v340_bath2_m", "off", "主卧星空卫浴射灯", { color_temp_kelvin: 4500, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp"] }),
  dev("light.v340_bath2_g", "v340_bath2_g", "off", "二层公共卫浴射灯", { color_temp_kelvin: 4800, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp"] }),
  dev("light.v340_study2", "v340_study2", "on", "二层总裁书房主灯", { brightness: 220, color_temp_kelvin: 4500, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp"] }),
  dev("light.v340_lounge2", "v340_lounge2", "on", "二层起居厅吸顶灯", { brightness: 165, color_temp_kelvin: 3600, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp"] }),
  dev("light.v340_kids2", "v340_kids2", "on", "二层儿童房风扇灯", { brightness: 200, color_temp_kelvin: 4000, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp", "rgb"] }),
  dev("light.v340_bed2", "v340_bed2", "off", "二层次卧主灯", { color_temp_kelvin: 3400, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp"] }),
  dev("light.v340_terrace2", "v340_terrace2", "on", "二层星空露台壁灯", { brightness: 135, color_temp_kelvin: 2900, min_color_temp_kelvin: 2700, max_color_temp_kelvin: 6500, supported_color_modes: ["color_temp", "rgb"] }),
  // 空调与新风（8台）
  dev("climate.v340_living_ac", "v340_living", "cool", "一层客厅中央空调", { temperature: 25, current_temperature: 27.2, min_temp: 16, max_temp: 30, hvac_modes: ["off", "cool", "heat", "dry", "fan_only", "auto"], fan_mode: "auto", fan_modes: ["auto", "low", "medium", "high"], swing_mode: "vertical", swing_modes: ["off", "vertical", "horizontal", "both"] }),
  dev("climate.v340_guest1_ac", "v340_guest1", "off", "一层长辈房柔风空调", { temperature: 27, current_temperature: 26.4, min_temp: 16, max_temp: 30, hvac_modes: ["off", "cool", "heat", "dry", "fan_only", "auto"], fan_mode: "low", fan_modes: ["auto", "low", "medium", "high"], swing_mode: "off", swing_modes: ["off", "vertical", "horizontal", "both"] }),
  dev("climate.v340_master2_ac", "v340_master2", "cool", "二层主卧空调", { temperature: 26, current_temperature: 25.8, min_temp: 16, max_temp: 30, hvac_modes: ["off", "cool", "heat", "dry", "fan_only", "auto"], fan_mode: "low", fan_modes: ["auto", "low", "medium", "high"], swing_mode: "off", swing_modes: ["off", "vertical", "horizontal", "both"] }),
  dev("climate.v340_study2_ac", "v340_study2", "off", "二层书房空调", { temperature: 25, current_temperature: 26.2, min_temp: 16, max_temp: 30, hvac_modes: ["off", "cool", "heat", "dry", "fan_only", "auto"], fan_mode: "auto", fan_modes: ["auto", "low", "medium", "high"], swing_mode: "off", swing_modes: ["off", "vertical", "horizontal", "both"] }),
  dev("climate.v340_kids2_ac", "v340_kids2", "off", "二层儿童房空调", { temperature: 26, current_temperature: 26.5, min_temp: 16, max_temp: 30, hvac_modes: ["off", "cool", "heat", "dry", "fan_only", "auto"], fan_mode: "auto", fan_modes: ["auto", "low", "medium", "high"], swing_mode: "off", swing_modes: ["off", "vertical", "horizontal", "both"] }),
  dev("climate.v340_bed2_ac", "v340_bed2", "off", "二层次卧空调", { temperature: 26, current_temperature: 26.8, min_temp: 16, max_temp: 30, hvac_modes: ["off", "cool", "heat", "dry", "fan_only", "auto"], fan_mode: "auto", fan_modes: ["auto", "low", "medium", "high"], swing_mode: "off", swing_modes: ["off", "vertical", "horizontal", "both"] }),
  dev("fan.v340_fresh_air", "v340_living", "on", "别墅全热交换新风系统", { percentage: 50, preset_mode: "auto" }),
  dev("fan.v340_bath2_m_fan", "v340_bath2_m", "off", "主卧星空卫浴排风浴霸", { percentage: 0 }),
  // 电动窗帘（7套）
  dev("cover.v340_living_curtain", "v340_living", "open", "一层花园落地电动窗帘", { current_position: 95, supported_features: 15 }),
  dev("cover.v340_dining_curtain", "v340_dining", "open", "一层餐厅落地电动窗帘", { current_position: 80, supported_features: 15 }),
  dev("cover.v340_guest1_curtain", "v340_guest1", "open", "一层长辈房电动窗帘", { current_position: 65, supported_features: 15 }),
  dev("cover.v340_master_curtain", "v340_master2", "open", "二层主卧露台电动窗帘", { current_position: 60, supported_features: 15 }),
  dev("cover.v340_lounge2_curtain", "v340_lounge2", "open", "二层起居厅露台窗帘", { current_position: 85, supported_features: 15 }),
  dev("cover.v340_kids2_curtain", "v340_kids2", "closed", "二层儿童房遮光窗帘", { current_position: 0, supported_features: 15 }),
  dev("cover.v340_bed2_curtain", "v340_bed2", "open", "二层次卧电动窗帘", { current_position: 50, supported_features: 15 }),
  // 影音与智能家电（5台）
  dev("media_player.v340_living_tv", "v340_living", "playing", "一层客厅 100寸巨幕电视", { volume_level: 0.38, media_title: "杜比视界影音" }),
  dev("media_player.v340_tea_speaker", "v340_tea", "playing", "影音茶室 Hi-Fi 音箱", { volume_level: 0.28, media_title: "古琴茶韵" }),
  dev("vacuum.v340_robot", "v340_living", "docked", "一层基站扫拖机器人", { battery_level: 100, fan_speed: "安静" }),
  dev("switch.v340_fridge", "v340_kitchen", "on", "双开门智能保鲜冰箱", { power_w: 75 }),
  dev("switch.v340_dishwasher", "v340_kitchen", "off", "大容量智能洗碗机", { power_w: 0 }),
  // 智能门锁、环境监测与安防传感器（13台）
  dev("lock.v340_front_door", "v340_entry", "locked", "别墅入户3D人脸智能锁", { battery_level: 92 }),
  dev("sensor.v340_living_temp", "v340_living", "27.2", "一层客厅温度传感器", { unit_of_measurement: "℃", device_class: "temperature" }),
  dev("sensor.v340_living_humidity", "v340_living", "58", "一层客厅湿度传感器", { unit_of_measurement: "%", device_class: "humidity" }),
  dev("sensor.v340_living_lux", "v340_living", "340", "一层客厅光照传感器", { unit_of_measurement: "lx", device_class: "illuminance" }),
  dev("sensor.v340_living_pm25", "v340_living", "12", "别墅全屋 PM2.5 监测", { unit_of_measurement: "µg/m³", device_class: "pm25" }),
  dev("sensor.v340_home_power", "v340_entry", "2140", "别墅实时总功率", { unit_of_measurement: "W", device_class: "power" }),
  dev("sensor.v340_master2_temp", "v340_master2", "25.8", "二层主卧温度传感器", { unit_of_measurement: "℃", device_class: "temperature" }),
  dev("sensor.v340_master2_humidity", "v340_master2", "53", "二层主卧湿度传感器", { unit_of_measurement: "%", device_class: "humidity" }),
  dev("binary_sensor.v340_living_presence", "v340_living", "on", "一层客厅人体存在传感器", { device_class: "occupancy" }),
  dev("binary_sensor.v340_lounge2_presence", "v340_lounge2", "on", "二层起居厅人体传感器", { device_class: "occupancy" }),
  dev("binary_sensor.v340_front_door", "v340_entry", "off", "别墅入户门磁", { device_class: "door" }),
  dev("binary_sensor.v340_kitchen_smoke", "v340_kitchen", "off", "别墅厨房烟雾报警器", { device_class: "smoke" }),
  dev("binary_sensor.v340_kitchen_leak", "v340_kitchen", "off", "厨房水槽水浸传感器", { device_class: "moisture" }),
  dev("binary_sensor.v340_bath1_leak", "v340_bath1", "off", "一层客卫水浸传感器", { device_class: "moisture" }),
  dev("binary_sensor.v340_bath2_m_leak", "v340_bath2_m", "off", "二层主卫水浸传感器", { device_class: "moisture" }),
];

export const VILLA_340_PLAN = {
  id: "villa_340",
  name: "352㎡ 双层独栋别墅",
  icon: "🏡",
  site: null,
  building: {
    version: 1,
    settings: {
      wall_exterior: 0.24,
      wall_interior: 0.12,
      grid: 0.05,
      sky: false,
      sun_shadow: false,
      roof: { type: "none" },
      start_view: { target: { x: 8.0, y: 2.2, z: 5.5 }, radius: 23.0, theta: 0.62, phi: 0.88 },
    },
    floors: [
      {
        id: "v340_f1",
        name: "一层 · 挑高会客与花园层",
        elevation: 0,
        height: 3.1,
        cut_height: 1.4,
        rooms: VILLA_F1_ROOMS,
        openings: VILLA_F1_OPENINGS,
        furniture: VILLA_F1_FURNITURE,
        placements: VILLA_F1_PLACEMENTS,
        background: null,
      },
      {
        id: "v340_f2",
        name: "二层 · 全套房私密居住层",
        elevation: 3.1,
        height: 2.9,
        cut_height: 1.35,
        rooms: VILLA_F2_ROOMS,
        openings: VILLA_F2_OPENINGS,
        furniture: VILLA_F2_FURNITURE,
        placements: VILLA_F2_PLACEMENTS,
        background: null,
      },
    ],
  },
};

export const EXTRA_PLANS = [FLAT_260_PLAN, VILLA_340_PLAN];

export const EXTRA_FLOORS = {
  f260_1: { floor_id: "f260_1", name: "260㎡ 云端大平层", level: 0 },
  v340_f1: { floor_id: "v340_f1", name: "一层 · 挑高会客层", level: 0 },
  v340_f2: { floor_id: "v340_f2", name: "二层 · 套房居住层", level: 1 },
};

export const EXTRA_AREAS = Object.fromEntries([
  ...FLAT260_ROOMS.map((r) => [r.area_id, { area_id: r.area_id, name: r.name, floor_id: "f260_1" }]),
  ...VILLA_F1_ROOMS.map((r) => [r.area_id, { area_id: r.area_id, name: r.name, floor_id: "v340_f1" }]),
  ...VILLA_F2_ROOMS.map((r) => [r.area_id, { area_id: r.area_id, name: r.name, floor_id: "v340_f2" }]),
]);

const ALL_EXTRA_DEVICES = [...FLAT260_DEVICES, ...VILLA_DEVICES];
export const EXTRA_ENTITIES = Object.fromEntries(ALL_EXTRA_DEVICES.map((d) => [d.entry.entity_id, d.entry]));
export const EXTRA_STATES = Object.fromEntries(ALL_EXTRA_DEVICES.map((d) => [d.state.entity_id, d.state]));
