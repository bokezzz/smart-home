-- 智能家居系统核心建表脚本（v3.0 用电安全聚焦版，归属：组员 1）
-- 采用“设备类型 — 能力元数据（含额定功率）— 设备实例与状态（含回路/实时功耗）”三层抽象模型

CREATE TABLE IF NOT EXISTS users (
    user_id TEXT PRIMARY KEY,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    display_name TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS floorplans (
    floorplan_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    data_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS rooms (
    room_id TEXT PRIMARY KEY,
    floorplan_id TEXT REFERENCES floorplans(floorplan_id) ON DELETE CASCADE,
    floor_id TEXT NOT NULL DEFAULT 'floor-1',
    name TEXT NOT NULL,
    area REAL DEFAULT 0,
    polygon_json TEXT DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS furniture_types (
    type_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    is_smart INTEGER DEFAULT 0,
    rated_power_w REAL NOT NULL DEFAULT 0,
    is_high_power INTEGER NOT NULL DEFAULT 0,
    power_priority INTEGER NOT NULL DEFAULT 5,
    default_size_json TEXT NOT NULL,
    icon TEXT DEFAULT '',
    preview_image TEXT DEFAULT '',
    capabilities_json TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS furniture (
    furniture_id TEXT PRIMARY KEY,
    type_id TEXT NOT NULL REFERENCES furniture_types(type_id),
    room_id TEXT REFERENCES rooms(room_id) ON DELETE SET NULL,
    name TEXT NOT NULL,
    x REAL DEFAULT 0,
    y REAL DEFAULT 0,
    z REAL DEFAULT 0,
    rotation REAL DEFAULT 0,
    extra_json TEXT DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS devices (
    device_id TEXT PRIMARY KEY,
    furniture_id TEXT REFERENCES furniture(furniture_id) ON DELETE CASCADE,
    room_id TEXT REFERENCES rooms(room_id) ON DELETE SET NULL,
    type_id TEXT NOT NULL REFERENCES furniture_types(type_id),
    name TEXT NOT NULL,
    circuit TEXT NOT NULL DEFAULT 'general',
    online INTEGER DEFAULT 1,
    current_power_w REAL NOT NULL DEFAULT 0,
    state_json TEXT NOT NULL DEFAULT '{}',
    last_seen_at TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS device_state_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id TEXT NOT NULL REFERENCES devices(device_id) ON DELETE CASCADE,
    power_w REAL NOT NULL DEFAULT 0,
    state_json TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'manual',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS env_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    room_id TEXT NOT NULL REFERENCES rooms(room_id) ON DELETE CASCADE,
    season TEXT NOT NULL,
    outdoor_temp REAL,
    temp REAL,
    humidity REAL,
    illuminance REAL,
    occupancy INTEGER,
    sensor_online INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS scenes (
    scene_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    config_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS adaptive_configs (
    config_id TEXT PRIMARY KEY,
    enabled INTEGER DEFAULT 1,
    rules_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS power_safety_configs (
    config_id TEXT PRIMARY KEY,
    max_total_power_w REAL NOT NULL DEFAULT 8000,
    warn_ratio REAL NOT NULL DEFAULT 0.8,
    high_power_threshold_w REAL NOT NULL DEFAULT 1000,
    max_concurrent_high_power INTEGER NOT NULL DEFAULT 2,
    stagger_interval_ms INTEGER NOT NULL DEFAULT 3000,
    unattended_cutoff_minutes INTEGER NOT NULL DEFAULT 15,
    circuit_limits_json TEXT NOT NULL DEFAULT '{"kitchen": 4000, "ac": 5000, "general": 3000}',
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_device_logs_dev_time ON device_state_logs(device_id, created_at);
CREATE INDEX IF NOT EXISTS idx_env_logs_room_time ON env_logs(room_id, created_at);
