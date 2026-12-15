-- 空白环境初始化数据（v3.0 用电安全聚焦版，M4.3，归属：组长）
-- 用途：答辩现场从零绘制平面图、布放家具与电器及即兴配置演示
-- 说明：仅保留默认登录账号、完整 11 类标准家具/设备类型库、空画布与默认安全阈值，不预置任何房间与设备实例

INSERT OR IGNORE INTO users (user_id, username, password_hash, display_name, created_at) VALUES
('u-home', 'home', 'scrypt$736d617274686f6d652d64656d6f2d73616c74$bcedca19b7f9e86696848b57810b06edc52ebb8559367dc0b3347b856209442c', '家庭主控账户', '2026-12-06T00:00:00+08:00');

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

INSERT OR IGNORE INTO floorplans (floorplan_id, name, data_json, updated_at) VALUES
('fp-empty', '空白自定义住宅', '{"unit":"m","width":12.0,"depth":10.0,"walls":[],"doors":[],"windows":[]}', '2026-12-06T00:00:00+08:00');

INSERT OR IGNORE INTO adaptive_configs (config_id, enabled, rules_json, updated_at) VALUES
('default', 1, '{"low_light_lux":100,"high_humidity_pct":75,"unoccupied_off_minutes":10,"hysteresis":1.0}', '2026-12-06T00:00:00+08:00');

INSERT OR IGNORE INTO power_safety_configs (
    config_id, max_total_power_w, warn_ratio, high_power_threshold_w,
    max_concurrent_high_power, stagger_interval_ms, unattended_cutoff_minutes,
    circuit_limits_json, updated_at
) VALUES
('default', 8000, 0.8, 1000, 2, 3000, 15, '{"kitchen": 4000, "ac": 5000, "general": 3000}', '2026-12-06T00:00:00+08:00');
