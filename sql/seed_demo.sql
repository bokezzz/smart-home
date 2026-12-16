-- 完整演示初始化数据（v3.0 用电安全聚焦版，M4.3，归属：组长）
-- 默认登录账号：username = 'home'，password = 'home123'（标准库 scrypt 加盐哈希，见 backend/storage/auth_repo.py）

INSERT OR IGNORE INTO users (user_id, username, password_hash, display_name, created_at) VALUES
('u-home', 'home', 'scrypt$736d617274686f6d652d64656d6f2d73616c74$bcedca19b7f9e86696848b57810b06edc52ebb8559367dc0b3347b856209442c', '家庭主控账户', '2026-12-06T00:00:00+08:00');

-- 1. 家具与智能设备类型库（三层配置驱动：类型 — 功率与能力元数据 — 状态）
INSERT OR IGNORE INTO furniture_types (
    type_id, name, category, is_smart, rated_power_w, is_high_power, power_priority,
    default_size_json, icon, preview_image, capabilities_json
) VALUES
(
    'sofa_3seat', '三人沙发', 'furniture', 0, 0, 0, 9,
    '{"width": 2.2, "depth": 0.9, "height": 0.85}', 'sofa', '/assets/types/sofa.svg', '[]'
),
(
    'bed_queen', '双人床', 'furniture', 0, 0, 0, 9,
    '{"width": 1.8, "depth": 2.0, "height": 0.55}', 'bed', '/assets/types/bed.svg', '[]'
),
(
    'dining_table', '餐桌', 'furniture', 0, 0, 0, 9,
    '{"width": 1.6, "depth": 0.9, "height": 0.75}', 'table', '/assets/types/table.svg', '[]'
),
(
    'light_ceiling', '智能吸顶灯', 'lighting', 1, 36, 0, 4,
    '{"width": 0.5, "depth": 0.5, "height": 0.1}', 'light', '/assets/types/light.svg',
    '[
      {"key":"power","label":"开关","data_type":"boolean","writable":true},
      {"key":"brightness","label":"亮度","data_type":"number","min":0,"max":100,"step":5,"unit":"%","writable":true},
      {"key":"color_temp","label":"色温","data_type":"number","min":2700,"max":6500,"step":100,"unit":"K","writable":true},
      {"key":"power_w","label":"实时功率","data_type":"number","min":0,"max":200,"unit":"W","writable":false}
    ]'
),
(
    'curtain_motor', '智能电动窗帘', 'curtain', 1, 45, 0, 6,
    '{"width": 2.0, "depth": 0.15, "height": 2.4}', 'curtain', '/assets/types/curtain.svg',
    '[
      {"key":"position","label":"开合度","data_type":"number","min":0,"max":100,"step":10,"unit":"%","writable":true},
      {"key":"power_w","label":"实时功率","data_type":"number","min":0,"max":200,"unit":"W","writable":false}
    ]'
),
(
    'ac_wall', '变频空调', 'climate', 1, 1800, 1, 2,
    '{"width": 0.9, "depth": 0.25, "height": 0.3}', 'ac', '/assets/types/ac_wall.svg',
    '[
      {"key":"power","label":"开关","data_type":"boolean","writable":true},
      {"key":"mode","label":"模式","data_type":"enum","options":["cool","heat","dry","fan"],"writable":true},
      {"key":"target_temp","label":"目标温度","data_type":"number","min":16,"max":30,"step":1,"unit":"℃","writable":true},
      {"key":"fan_speed","label":"风速","data_type":"enum","options":["auto","low","mid","high"],"writable":true},
      {"key":"power_w","label":"实时功率","data_type":"number","min":0,"max":4000,"unit":"W","writable":false}
    ]'
),
(
    'induction_cooker', '厨房电磁炉', 'kitchen', 1, 2200, 1, 3,
    '{"width": 0.4, "depth": 0.4, "height": 0.08}', 'cooker', '/assets/types/cooker.svg',
    '[
      {"key":"power","label":"开关","data_type":"boolean","writable":true},
      {"key":"heat_level","label":"火力档位","data_type":"number","min":1,"max":9,"step":1,"unit":"档","writable":true},
      {"key":"power_w","label":"实时功率","data_type":"number","min":0,"max":3000,"unit":"W","writable":false}
    ]'
),
(
    'electric_oven', '嵌入式电烤箱', 'kitchen', 1, 2000, 1, 4,
    '{"width": 0.6, "depth": 0.55, "height": 0.6}', 'oven', '/assets/types/oven.svg',
    '[
      {"key":"power","label":"开关","data_type":"boolean","writable":true},
      {"key":"bake_temp","label":"烘焙温度","data_type":"number","min":60,"max":230,"step":10,"unit":"℃","writable":true},
      {"key":"power_w","label":"实时功率","data_type":"number","min":0,"max":3000,"unit":"W","writable":false}
    ]'
),
(
    'water_heater', '储水式电热水器', 'appliance', 1, 2200, 1, 2,
    '{"width": 0.75, "depth": 0.4, "height": 0.4}', 'heater', '/assets/types/water_heater.svg',
    '[
      {"key":"power","label":"开关","data_type":"boolean","writable":true},
      {"key":"water_temp","label":"设定水温","data_type":"number","min":35,"max":75,"step":5,"unit":"℃","writable":true},
      {"key":"power_w","label":"实时功率","data_type":"number","min":0,"max":3500,"unit":"W","writable":false}
    ]'
),
(
    'space_heater', '踢脚线电暖器', 'climate', 1, 1500, 1, 5,
    '{"width": 1.0, "depth": 0.15, "height": 0.25}', 'radiator', '/assets/types/heater.svg',
    '[
      {"key":"power","label":"开关","data_type":"boolean","writable":true},
      {"key":"level","label":"档位","data_type":"enum","options":["low","high"],"writable":true},
      {"key":"power_w","label":"实时功率","data_type":"number","min":0,"max":2500,"unit":"W","writable":false}
    ]'
),
(
    'env_sensor', '温湿光人体传感器', 'sensor', 1, 2, 0, 1,
    '{"width": 0.08, "depth": 0.08, "height": 0.03}', 'sensor', '/assets/types/sensor.svg',
    '[
      {"key":"temp","label":"室内温度","data_type":"number","min":-20,"max":60,"unit":"℃","writable":false},
      {"key":"humidity","label":"相对湿度","data_type":"number","min":0,"max":100,"unit":"%","writable":false},
      {"key":"illuminance","label":"光照强度","data_type":"number","min":0,"max":10000,"unit":"lux","writable":false},
      {"key":"occupancy","label":"人体存在","data_type":"boolean","writable":false}
    ]'
);

-- 2. 建筑平面图（仅存墙体/门窗结构，统一米制单位，含合理建筑动线门窗 np3d_openings）
INSERT OR IGNORE INTO floorplans (floorplan_id, name, data_json, updated_at) VALUES
(
    'fp-demo',
    '120㎡ 现代三室两厅演示住宅',
    '{"unit":"m","width":12.0,"depth":10.0,"walls":[{"id":"w-1","x1":0,"y1":0,"x2":12,"y2":0},{"id":"w-2","x1":12,"y1":0,"x2":12,"y2":10},{"id":"w-3","x1":12,"y1":10,"x2":0,"y2":10},{"id":"w-4","x1":0,"y1":10,"x2":0,"y2":0},{"id":"w-5","x1":6,"y1":0,"x2":6,"y2":6},{"id":"w-6","x1":0,"y1":6,"x2":12,"y2":6},{"id":"w-7","x1":6,"y1":6,"x2":6,"y2":10}],"doors":[{"id":"door-1","wall_id":"w-4","offset":2.5,"width":1.0}],"windows":[{"id":"win-1","wall_id":"w-1","offset":2.0,"width":2.4}],"np3d_openings":[{"id":"d120-d1","room_id":"room-living","edge":1,"offset":1.5,"width":1.0,"type":"door","sill":0,"height":2.1},{"id":"d120-d2","room_id":"room-living","edge":1,"offset":4.5,"width":0.95,"type":"door","sill":0,"height":2.1},{"id":"d120-d3","room_id":"room-master","edge":0,"offset":4.8,"width":0.95,"type":"door","sill":0,"height":2.1},{"id":"d120-d4","room_id":"room-study","edge":0,"offset":1.2,"width":0.95,"type":"door","sill":0,"height":2.1},{"id":"d120-w1","room_id":"room-living","edge":3,"offset":3.0,"width":2.2,"type":"window","sill":0.85,"height":1.45},{"id":"d120-w2","room_id":"room-kitchen","edge":0,"offset":3.0,"width":1.8,"type":"window","sill":1.05,"height":1.2},{"id":"d120-w3","room_id":"room-bath","edge":1,"offset":1.5,"width":1.1,"type":"window","sill":1.25,"height":1.0},{"id":"d120-w4","room_id":"room-master","edge":2,"offset":3.0,"width":2.2,"type":"window","sill":0.85,"height":1.45},{"id":"d120-w5","room_id":"room-study","edge":2,"offset":3.0,"width":2.2,"type":"window","sill":0.85,"height":1.45}]}',
    '2026-12-06T00:00:00+08:00'
);

-- 3. 房间列表
INSERT OR IGNORE INTO rooms (room_id, floorplan_id, floor_id, name, area, polygon_json) VALUES
('room-living', 'fp-demo', 'floor-1', '客厅', 36.0, '[[0,0],[6,0],[6,6],[0,6]]'),
('room-kitchen', 'fp-demo', 'floor-1', '厨房', 18.0, '[[6,0],[12,0],[12,3],[6,3]]'),
('room-bath', 'fp-demo', 'floor-1', '卫生间', 12.0, '[[6,3],[12,3],[12,6],[6,6]]'),
('room-master', 'fp-demo', 'floor-1', '主卧', 24.0, '[[0,6],[6,6],[6,10],[0,10]]'),
('room-study', 'fp-demo', 'floor-1', '书房', 24.0, '[[6,6],[12,6],[12,10],[6,10]]');

-- 4. 家具与智能电器实例（含空间坐标、朝向与精装软装 3D 模型元数据，全部避让门窗净空区）
INSERT OR IGNORE INTO furniture (furniture_id, type_id, room_id, name, x, y, z, rotation, extra_json) VALUES
-- 客厅：会客区（西半区）+ 餐厅区（南中区），全面避开东墙厨房门(6,1.5)、卫生间门(6,4.5)与南墙主卧门(4.8,6.0)
('furn-sofa-1', 'sofa_3seat', 'room-living', '客厅L型沙发', 2.2, 3.6, 0, 180, '{"np3d_type":"sofa_l","w":2.4,"d":1.55,"h":0.85}'),
('furn-rug-liv', 'sofa_3seat', 'room-living', '客厅地毯', 2.2, 2.3, 0, 0, '{"np3d_type":"rug","w":2.6,"d":1.9,"h":0.02}'),
('furn-ct-liv', 'dining_table', 'room-living', '客厅茶几', 2.2, 2.25, 0, 0, '{"np3d_type":"coffee_table","w":1.15,"d":0.62,"h":0.42}'),
('furn-tvb-liv', 'sofa_3seat', 'room-living', '客厅电视柜', 2.2, 0.52, 0, 0, '{"np3d_type":"tv_board","w":2.0,"d":0.44,"h":0.46}'),
('furn-plant-liv', 'sofa_3seat', 'room-living', '客厅龟背竹', 0.65, 0.7, 0, 0, '{"np3d_type":"plant","w":0.55,"d":0.55,"h":1.35}'),
('furn-table-liv', 'dining_table', 'room-living', '客厅餐桌', 4.35, 2.9, 0, 90, '{"np3d_type":"table","w":1.4,"d":0.8,"h":0.76}'),
('furn-ch1-liv', 'dining_table', 'room-living', '餐椅1', 3.7, 2.55, 0, 90, '{"np3d_type":"chair","w":0.44,"d":0.44,"h":0.85}'),
('furn-ch2-liv', 'dining_table', 'room-living', '餐椅2', 3.7, 3.25, 0, 90, '{"np3d_type":"chair","w":0.44,"d":0.44,"h":0.85}'),
('furn-ch3-liv', 'dining_table', 'room-living', '餐椅3', 5.0, 2.55, 0, 270, '{"np3d_type":"chair","w":0.44,"d":0.44,"h":0.85}'),
('furn-ch4-liv', 'dining_table', 'room-living', '餐椅4', 5.0, 3.25, 0, 270, '{"np3d_type":"chair","w":0.44,"d":0.44,"h":0.85}'),
('furn-light-living', 'light_ceiling', 'room-living', '客厅主灯', 3.0, 3.0, 2.7, 0, '{}'),
('furn-curtain-living', 'curtain_motor', 'room-living', '客厅窗帘', 0.2, 3.0, 1.4, 90, '{}'),
('furn-ac-living', 'ac_wall', 'room-living', '客厅空调', 0.23, 2.5, 2.2, 90, '{}'),
('furn-sensor-living', 'env_sensor', 'room-living', '客厅环境传感器', 5.91, 3.0, 1.14, 270, '{}'),
-- 厨房：北墙一字橱柜远离西墙门(6,1.5)
('furn-kit-cab1', 'dining_table', 'room-kitchen', '厨房橱柜', 7.55, 0.55, 0, 0, '{"np3d_type":"kitchen","w":1.3,"d":0.6,"h":0.9}'),
('furn-kit-sink', 'dining_table', 'room-kitchen', '厨房水槽', 9.5, 0.55, 0, 0, '{"np3d_type":"sink","w":0.9,"d":0.6,"h":0.9}'),
('furn-kit-fridge', 'sofa_3seat', 'room-kitchen', '厨房储物高柜', 11.4, 0.65, 0, 0, '{"np3d_type":"kitchen_tall","w":0.85,"d":0.62,"h":2.1}'),
('furn-cooker-1', 'induction_cooker', 'room-kitchen', '厨房电磁炉', 8.6, 0.55, 0.9, 0, '{}'),
('furn-oven-1', 'electric_oven', 'room-kitchen', '厨房电烤箱', 10.45, 0.55, 0.85, 0, '{}'),
-- 卫生间：卫浴洁具全部位于中东区，留空西墙门(6,4.5)与南墙书房过道门(7.2,6.0)
('furn-bath-shw', 'sofa_3seat', 'room-bath', '干湿分离淋浴房', 11.2, 3.8, 0, 0, '{"np3d_type":"shower","w":1.1,"d":1.1,"h":2.1}'),
('furn-bath-sink', 'dining_table', 'room-bath', '浴室洗手台', 8.0, 3.55, 0, 0, '{"np3d_type":"washbasin","w":1.0,"d":0.52,"h":0.85}'),
('furn-bath-wc', 'sofa_3seat', 'room-bath', '智能马桶', 9.3, 3.55, 0, 0, '{"np3d_type":"wc","w":0.45,"d":0.68,"h":0.78}'),
('furn-bath-wash', 'sofa_3seat', 'room-bath', '浴室储物柜', 11.2, 5.45, 0, 180, '{"np3d_type":"tall_cabinet","w":0.62,"d":0.5,"h":1.8}'),
('furn-heater-bath', 'water_heater', 'room-bath', '浴室电热水器', 10.25, 3.29, 2.1, 0, '{"np3d_type":"water_heater","w":0.62,"d":0.46,"h":0.95}'),
-- 主卧：东墙为完整实墙，大衣柜稳靠东墙不挡任何门；北门在(4.8,6.0)
('furn-bed-1', 'bed_queen', 'room-master', '主卧双人床', 2.4, 8.6, 0, 180, '{"np3d_type":"bed","w":1.85,"d":2.08,"h":0.62}'),
('furn-ns1-m', 'dining_table', 'room-master', '主卧左床头柜', 1.15, 9.3, 0, 180, '{"np3d_type":"nightstand","w":0.5,"d":0.45,"h":0.52}'),
('furn-ns2-m', 'dining_table', 'room-master', '主卧右床头柜', 3.65, 9.3, 0, 180, '{"np3d_type":"nightstand","w":0.5,"d":0.45,"h":0.52}'),
('furn-rug-m', 'sofa_3seat', 'room-master', '主卧床尾地毯', 2.4, 7.6, 0, 0, '{"np3d_type":"rug","w":2.6,"d":1.8,"h":0.02}'),
('furn-ward-m', 'sofa_3seat', 'room-master', '主卧大衣柜', 5.45, 8.3, 0, 270, '{"np3d_type":"wardrobe","w":2.2,"d":0.6,"h":2.2}'),
('furn-dress-m', 'dining_table', 'room-master', '主卧梳妆台', 1.3, 6.45, 0, 0, '{"np3d_type":"dresser","w":1.2,"d":0.48,"h":0.78}'),
('furn-ac-master', 'ac_wall', 'room-master', '主卧空调', 0.23, 8.0, 2.2, 90, '{}'),
('furn-light-master', 'light_ceiling', 'room-master', '主卧主灯', 3.0, 8.0, 2.7, 0, '{}'),
-- 书房：北门在(7.2,6.0)，西/东/南三面完整实墙
('furn-desk-st', 'dining_table', 'room-study', '书房实木书桌', 9.5, 7.35, 0, 0, '{"np3d_type":"desk","w":1.6,"d":0.75,"h":0.76}'),
('furn-och-st', 'dining_table', 'room-study', '人体工学办公椅', 9.5, 8.2, 0, 180, '{"np3d_type":"office_chair","w":0.6,"d":0.6,"h":0.95}'),
('furn-shelf-st', 'sofa_3seat', 'room-study', '书房满墙书架', 11.55, 8.0, 0, 270, '{"np3d_type":"shelf","w":2.4,"d":0.38,"h":2.1}'),
('furn-arm-st', 'sofa_3seat', 'room-study', '书房阅读单椅', 7.1, 8.8, 0, 45, '{"np3d_type":"armchair","w":0.85,"d":0.85,"h":0.85}'),
('furn-plant-st', 'sofa_3seat', 'room-study', '书房琴叶榕', 11.1, 6.65, 0, 0, '{"np3d_type":"plant","w":0.5,"d":0.5,"h":1.3}'),
('furn-radiator-study', 'space_heater', 'room-study', '书房电暖器', 9.2, 9.81, 0.2, 180, '{"np3d_type":"radiator","w":1.05,"d":0.16,"h":0.58}');

-- 5. 绑定智能设备实例（含电路回路与初始实时功耗，默认开启客厅灯与厨房电磁炉便于演示）
INSERT OR IGNORE INTO devices (
    device_id, furniture_id, room_id, type_id, name, circuit, online, current_power_w, state_json, last_seen_at, updated_at
) VALUES
('dev-light-living', 'furn-light-living', 'room-living', 'light_ceiling', '客厅主灯', 'general', 1, 36, '{"power":true,"brightness":80,"color_temp":4200,"power_w":36}', '2026-12-06T00:00:00+08:00', '2026-12-06T00:00:00+08:00'),
('dev-curtain-living', 'furn-curtain-living', 'room-living', 'curtain_motor', '客厅窗帘', 'general', 1, 0, '{"position":80,"power_w":0}', '2026-12-06T00:00:00+08:00', '2026-12-06T00:00:00+08:00'),
('dev-ac-living', 'furn-ac-living', 'room-living', 'ac_wall', '客厅空调', 'ac', 1, 0, '{"power":false,"mode":"cool","target_temp":26,"fan_speed":"auto","power_w":0}', '2026-12-06T00:00:00+08:00', '2026-12-06T00:00:00+08:00'),
('dev-sensor-living', 'furn-sensor-living', 'room-living', 'env_sensor', '客厅环境传感器', 'general', 1, 2, '{"temp":28.5,"humidity":68,"illuminance":240,"occupancy":true}', '2026-12-06T00:00:00+08:00', '2026-12-06T00:00:00+08:00'),
('dev-cooker-1', 'furn-cooker-1', 'room-kitchen', 'induction_cooker', '厨房电磁炉', 'kitchen', 1, 2200, '{"power":true,"heat_level":7,"power_w":2200}', '2026-12-06T00:00:00+08:00', '2026-12-06T00:00:00+08:00'),
('dev-oven-1', 'furn-oven-1', 'room-kitchen', 'electric_oven', '厨房电烤箱', 'kitchen', 1, 0, '{"power":false,"bake_temp":180,"power_w":0}', '2026-12-06T00:00:00+08:00', '2026-12-06T00:00:00+08:00'),
('dev-heater-bath', 'furn-heater-bath', 'room-bath', 'water_heater', '浴室电热水器', 'general', 1, 0, '{"power":false,"water_temp":50,"power_w":0}', '2026-12-06T00:00:00+08:00', '2026-12-06T00:00:00+08:00'),
('dev-ac-master', 'furn-ac-master', 'room-master', 'ac_wall', '主卧空调', 'ac', 1, 0, '{"power":false,"mode":"cool","target_temp":26,"fan_speed":"low","power_w":0}', '2026-12-06T00:00:00+08:00', '2026-12-06T00:00:00+08:00'),
('dev-light-master', 'furn-light-master', 'room-master', 'light_ceiling', '主卧主灯', 'general', 1, 0, '{"power":false,"brightness":60,"color_temp":3200,"power_w":0}', '2026-12-06T00:00:00+08:00', '2026-12-06T00:00:00+08:00'),
('dev-radiator-study', 'furn-radiator-study', 'room-study', 'space_heater', '书房电暖器', 'general', 1, 0, '{"power":false,"level":"low","power_w":0}', '2026-12-06T00:00:00+08:00', '2026-12-06T00:00:00+08:00');

-- 6. 初始历史状态与环境快照（供 F4 历史曲线首次加载有数据）
INSERT INTO device_state_logs (device_id, power_w, state_json, source, created_at) VALUES
('dev-cooker-1', 0, '{"power":false,"heat_level":0,"power_w":0}', 'init', '2026-12-06T00:00:00+08:00'),
('dev-cooker-1', 2200, '{"power":true,"heat_level":7,"power_w":2200}', 'manual', '2026-12-06T00:05:00+08:00'),
('dev-ac-living', 0, '{"power":false,"mode":"cool","target_temp":26,"power_w":0}', 'init', '2026-12-06T00:00:00+08:00');

INSERT INTO env_logs (room_id, season, outdoor_temp, temp, humidity, illuminance, occupancy, sensor_online, created_at) VALUES
('room-living', 'summer', 33.5, 28.5, 68.0, 240.0, 1, 1, '2026-12-06T00:00:00+08:00');

-- 7. F5 可配置场景（回家模式含多台大功率电器，自动经 M9 错峰延时启动）
INSERT OR IGNORE INTO scenes (scene_id, name, config_json, updated_at) VALUES
(
    'scene-home', '回家模式',
    '{"use_dynamic_thermal":true,"auto_stagger_high_power":true,"actions":[{"deviceId":"dev-light-living","capability":"power","value":true,"delay_ms":0},{"deviceId":"dev-curtain-living","capability":"position","value":100,"delay_ms":0},{"deviceId":"dev-ac-living","capability":"power","value":true,"delay_ms":0},{"deviceId":"dev-heater-bath","capability":"power","value":true,"delay_ms":0}]}',
    '2026-12-06T00:00:00+08:00'
),
(
    'scene-away', '离家模式',
    '{"use_dynamic_thermal":false,"auto_stagger_high_power":false,"actions":[{"deviceId":"dev-light-living","capability":"power","value":false,"delay_ms":0},{"deviceId":"dev-light-master","capability":"power","value":false,"delay_ms":0},{"deviceId":"dev-ac-living","capability":"power","value":false,"delay_ms":0},{"deviceId":"dev-ac-master","capability":"power","value":false,"delay_ms":0},{"deviceId":"dev-cooker-1","capability":"power","value":false,"delay_ms":0},{"deviceId":"dev-oven-1","capability":"power","value":false,"delay_ms":0},{"deviceId":"dev-heater-bath","capability":"power","value":false,"delay_ms":0},{"deviceId":"dev-radiator-study","capability":"power","value":false,"delay_ms":0}]}',
    '2026-12-06T00:00:00+08:00'
),
(
    'scene-sleep', '睡眠模式',
    '{"use_dynamic_thermal":true,"is_sleep_mode":true,"auto_stagger_high_power":true,"actions":[{"deviceId":"dev-light-living","capability":"power","value":false,"delay_ms":0},{"deviceId":"dev-curtain-living","capability":"position","value":0,"delay_ms":0},{"deviceId":"dev-ac-master","capability":"power","value":true,"delay_ms":0}]}',
    '2026-12-06T00:00:00+08:00'
);

-- 8. E1 自适应配置与 M9 居家用电安全配置（支持现场即兴修改生效）
INSERT OR IGNORE INTO adaptive_configs (config_id, enabled, rules_json, updated_at) VALUES
(
    'default', 1,
    '{"low_light_lux":100,"high_humidity_pct":75,"unoccupied_off_minutes":10,"hysteresis":1.0}',
    '2026-12-06T00:00:00+08:00'
);

INSERT OR IGNORE INTO power_safety_configs (
    config_id, max_total_power_w, warn_ratio, high_power_threshold_w,
    max_concurrent_high_power, stagger_interval_ms, unattended_cutoff_minutes,
    circuit_limits_json, updated_at
) VALUES
(
    'default', 8000, 0.8, 1000, 2, 3000, 15,
    '{"kitchen": 4000, "ac": 5000, "general": 3000}',
    '2026-12-06T00:00:00+08:00'
);
