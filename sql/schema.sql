-- 智能家居系统核心建表脚本（M4 / M5，归属：组员 1）
-- 采用“设备类型 — 能力元数据 — 设备实例与状态”三层抽象模型

CREATE TABLE IF NOT EXISTS users (
    user_id TEXT PRIMARY KEY,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('admin', 'member', 'guest')),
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
    floorplan_id TEXT REFERENCES floorplans(floorplan_id),
    floor_id TEXT NOT NULL DEFAULT 'floor-1',
    name TEXT NOT NULL,
    area REAL DEFAULT 0,
    is_public INTEGER DEFAULT 1,
    polygon_json TEXT DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS furniture_types (
    type_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    is_smart INTEGER DEFAULT 0,
    default_size_json TEXT NOT NULL,
    icon TEXT DEFAULT '',
    preview_image TEXT DEFAULT '',
    capabilities_json TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS furniture (
    furniture_id TEXT PRIMARY KEY,
    type_id TEXT NOT NULL REFERENCES furniture_types(type_id),
    room_id TEXT REFERENCES rooms(room_id),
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
    online INTEGER DEFAULT 1,
    state_json TEXT NOT NULL DEFAULT '{}',
    last_seen_at TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS device_state_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id TEXT NOT NULL REFERENCES devices(device_id) ON DELETE CASCADE,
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

CREATE INDEX IF NOT EXISTS idx_device_logs_dev_time ON device_state_logs(device_id, created_at);
CREATE INDEX IF NOT EXISTS idx_env_logs_room_time ON env_logs(room_id, created_at);
