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

-- 2. 建筑平面图（仅存墙体/门窗结构，统一米制单位）
INSERT OR IGNORE INTO floorplans (floorplan_id, name, data_json, updated_at) VALUES
(
    'fp-demo',
    '120㎡ 现代三室两厅演示住宅',
    '{"unit":"m","width":12.0,"depth":10.0,"walls":[{"id":"w-1","x1":0,"y1":0,"x2":12,"y2":0},{"id":"w-2","x1":12,"y1":0,"x2":12,"y2":10},{"id":"w-3","x1":12,"y1":10,"x2":0,"y2":10},{"id":"w-4","x1":0,"y1":10,"x2":0,"y2":0},{"id":"w-5","x1":6,"y1":0,"x2":6,"y2":6},{"id":"w-6","x1":0,"y1":6,"x2":12,"y2":6},{"id":"w-7","x1":6,"y1":6,"x2":6,"y2":10}],"doors":[{"id":"door-1","wall_id":"w-4","offset":2.5,"width":1.0}],"windows":[{"id":"win-1","wall_id":"w-1","offset":2.0,"width":2.4}]}',
    '2026-12-06T00:00:00+08:00'
);

-- 3. 房间列表
INSERT OR IGNORE INTO rooms (room_id, floorplan_id, floor_id, name, area, polygon_json) VALUES
('room-living', 'fp-demo', 'floor-1', '客厅', 36.0, '[[0,0],[6,0],[6,6],[0,6]]'),
('room-kitchen', 'fp-demo', 'floor-1', '厨房', 18.0, '[[6,0],[12,0],[12,3],[6,3]]'),
('room-bath', 'fp-demo', 'floor-1', '卫生间', 12.0, '[[6,3],[12,3],[12,6],[6,6]]'),
('room-master', 'fp-demo', 'floor-1', '主卧', 24.0, '[[0,6],[6,6],[6,10],[0,10]]'),
('room-study', 'fp-demo', 'floor-1', '书房', 24.0, '[[6,6],[12,6],[12,10],[6,10]]');

-- 4. 家具与智能电器实例（含空间坐标与朝向）
INSERT OR IGNORE INTO furniture (furniture_id, type_id, room_id, name, x, y, z, rotation, extra_json) VALUES
('furn-sofa-1', 'sofa_3seat', 'room-living', '客厅布艺沙发', 2.8, 3.6, 0, 0, '{}'),
('furn-bed-1', 'bed_queen', 'room-master', '主卧双人床', 2.5, 8.0, 0, 0, '{}'),
('furn-light-living', 'light_ceiling', 'room-living', '客厅主灯', 3.0, 3.0, 2.7, 0, '{}'),
('furn-curtain-living', 'curtain_motor', 'room-living', '客厅窗帘', 3.0, 0.2, 1.4, 0, '{}'),
('furn-ac-living', 'ac_wall', 'room-living', '客厅空调', 0.4, 2.5, 2.2, 90, '{}'),
('furn-sensor-living', 'env_sensor', 'room-living', '客厅环境传感器', 5.5, 2.8, 1.5, 0, '{}'),
('furn-cooker-1', 'induction_cooker', 'room-kitchen', '厨房电磁炉', 8.0, 1.0, 0.85, 0, '{}'),
('furn-oven-1', 'electric_oven', 'room-kitchen', '厨房电烤箱', 10.2, 1.0, 0.85, 0, '{}'),
('furn-heater-bath', 'water_heater', 'room-bath', '浴室电热水器', 9.5, 4.5, 2.1, 0, '{}'),
('furn-ac-master', 'ac_wall', 'room-master', '主卧空调', 0.4, 8.0, 2.2, 90, '{}'),
('furn-light-master', 'light_ceiling', 'room-master', '主卧主灯', 3.0, 8.0, 2.7, 0, '{}'),
('furn-radiator-study', 'space_heater', 'room-study', '书房电暖器', 9.0, 8.8, 0.2, 0, '{}');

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
