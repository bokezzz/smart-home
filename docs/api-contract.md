# 前后端与模拟器接口契约（v3.0 用电安全聚焦版）

> **说明**：本文件是三人并行开发的唯一接口基准，对应范围：**必做 F1～F5 + 核心特色「居家用电安全（防大功率电器并发过载与错峰调度）」+ E1 环境感知与自适应 + 单家庭口令登录**（已按评审反馈移除 E3 语音/自然语言控制与多角色权限）。

---

## 1. 通用约定

- **后端基础路径**：`/api`（端口 `8000`，前端开发期代理转发）
- **模拟器基础路径**：`/sim`（独立进程端口 `8001`，仅由后端控制层 `HttpSimulatorGateway` 访问）
- **WebSocket 路径**：`WS /ws/state`
- **健康检查**：`GET /api/health`（公开），返回 `device_adapter`、`seed_mode`/`actual_seed_mode`、`require_auth`、`architecture` 等运行时信息。
- **统一响应包裹格式**：
  ```json
  {
    "code": 0,
    "message": "ok",
    "data": {}
  }
  ```
  - 错误码约定：`0` 成功；`4001` 参数/元数据校验失败；`4009` 场景标识重名；`4010` 未登录或 Token 失效；`4040` 资源不存在；`5001` 设备离线；`5002` 指令执行超时；`5003` 传感器数据异常/控制层未装配；**`5004` 用电安全过载/大功率并发启动拦截**。
- **鉴权头**：除 `POST /api/auth/login`、`GET /api/health` 与 `/api/internal/*` 外，请求头携带 `Authorization: Bearer <token>`；未登录或 Token 失效返回 HTTP 401 + `{"code":4010,"message":...,"data":null}`。`REQUIRE_AUTH=false` 仅用于本地调试。
- **WebSocket 鉴权**：`WS /ws/state?token=<Bearer Token>`，缺失或非法 Token 以关闭码 `4401` 拒绝。
- **内部接口鉴权**：模拟器调用 `/api/internal/*` 时携带 `X-Internal-Token`（与后端 `INTERNAL_API_TOKEN` 一致），缺失或错误返回 HTTP 403。
- **时间格式**：ISO 8601 字符串，例如 `"2026-12-06T14:30:00+08:00"`。

---

## 2. 单家庭口令登录（M3.1 / M4.1）

- `POST /api/auth/login`
  - 请求：`{ "username": "home", "password": "******" }`
  - 响应：`{ "token": "<token>", "user": { "user_id": "u-home", "username": "home", "display_name": "家庭主控账户" } }`
- `GET /api/auth/me`：返回当前登录用户信息。
- Token 为无状态 HMAC-SHA256 令牌，有效期由 `AUTH_TOKEN_TTL_MINUTES` 控制（默认 480 分钟）；口令哈希采用 scrypt（同时兼容历史 PBKDF2/SHA-256 种子）。

---

## 3. 房间与平面图（F1 / F3，M1.3 / M4.2）

> **单一数据源约定**：`floorplans.data_json` **仅保存建筑结构**（墙体、门窗、楼层画布元数据，统一以**米**为单位）；房间属性与家具/设备空间坐标统一以 `rooms`、`furniture` 关系表为唯一真相源。

- `GET /api/floorplan`：后端事务读取建筑结构 JSON 并拼接 `rooms`、`furniture` 表最新数据后统一返回。
- `PUT /api/floorplan`：在同一事务中更新建筑结构 JSON，并对房间与家具按 ID 执行**增量更新 / 新增**（禁止清空重建，以保护 `devices` 实例与历史日志绑定）。
  - 可选字段：`delete_room_ids`（显式删除空房）、`delete_furniture_ids`（显式删除家具，级联设备）、`create_furniture`（同事务新建家具与智能设备）、`sync_rooms`（以本次提交的 `rooms` 为准清理不在列表中的房间）；同一事务内任一操作失败则整笔回滚；
  - 新增/删除的智能设备会在事务成功后经 `DeviceGateway` 幂等同步/注销到模拟器；模拟器暂不可达时响应 `data.sync_warning` 提示、后续控制自动重试同步。
- `GET /api/rooms`：获取房间列表。
- `POST /api/rooms`：新建房间（`floor_id`、`name`、`area`、`polygon`）。
- `DELETE /api/rooms/{room_id}`：删除空房间；房间内仍有家具或设备时返回 `code=4001`（提示先移除/迁移），避免误删资产。
- `GET /api/floorplan/presets`：获取三套直连后端数据库的精装示例房屋列表（`demo-120` 120㎡ 现代三室两厅、`demo-240` 240㎡ 云端大平层、`demo-320` 320㎡ 双层独栋别墅），返回 `preset_id`、`floorplan_id`、`name`、`floors`、`rooms`、`device_count` 与 `active` 状态。
- `POST /api/floorplan/presets/{preset_id}/activate`：在单次事务中切换当前活跃示例房屋（保留用户账号与类型库），自动注销旧设备并同步新设备与新房间列表至模拟器，随后广播 `floorplan_preset_switched` 事件。

---

## 4. 家具类型库与物品管理（F1 / F2，M2.1 / M2.2 / M4.3 / M5.1）

### 4.1 家具/设备类型库（配置驱动 + 功率元数据）
- `GET /api/furniture-types`：返回全部类型模板、`rated_power_w` / `is_high_power` / `power_priority` 及 `capabilities` 能力元数据。
- `POST /api/furniture-types`：注册新设备类型与能力/功率配置（验证“新增设备类型不改核心代码”）；`type_id` 重名或能力元数据非法返回 `code=4001`。数值型能力必须声明 `min < max`，枚举型必须声明非空 `options`。
  ```json
  {
    "type_id": "ac_wall",
    "name": "壁挂式空调",
    "category": "appliance",
    "is_smart": true,
    "rated_power_w": 1800,
    "is_high_power": true,
    "power_priority": 2,
    "default_size": { "width": 0.9, "depth": 0.25, "height": 0.3 },
    "icon": "ac-icon",
    "preview_image": "/assets/types/ac_wall.svg",
    "capabilities": [
      { "key": "power", "label": "开关", "data_type": "boolean", "writable": true },
      { "key": "mode", "label": "模式", "data_type": "enum", "options": ["cool", "heat", "dry", "fan"], "writable": true },
      { "key": "target_temp", "label": "目标温度", "data_type": "number", "min": 16, "max": 30, "step": 1, "unit": "℃", "writable": true },
      { "key": "fan_speed", "label": "风速", "data_type": "enum", "options": ["auto", "low", "mid", "high"], "writable": true },
      { "key": "power_w", "label": "实时功率", "data_type": "number", "min": 0, "max": 5000, "unit": "W", "writable": false }
    ]
  }
  ```

### 4.2 家具与物品 CRUD + 筛选 + 导入导出
- `GET /api/furniture?room_id=&category=&q=`：按房间、类别筛选与关键字搜索。
- `POST /api/furniture`：新增家具（含 `room_id`、坐标 `x/y/z`、旋转角 `rotation`、`type_id`、`name`、`circuit`；若 `is_smart=true` 自动创建关联设备实例）。
- `PUT /api/furniture/{id}`：修改位置、旋转角、所属房间、所属回路或属性。
- `DELETE /api/furniture/{id}`：删除家具及关联设备实例，并通知模拟器注销对应设备。
- `GET /api/furniture/export?format=json|csv`：批量导出 JSON 或 CSV 文件。
- `POST /api/furniture/import`：上传或提交 JSON / CSV 批量导入物品数据；响应 `data` 含 `imported`、`synced_devices`、`gateway_synced`。
- 新增/修改家具时若类型为智能设备，关联设备会立即幂等同步到模拟器；模拟器暂不可达时返回 `sync_warning`（下次控制自动重同步）。

---

## 5. 设备直接控制、实时参数与历史查询（F4，M2.1 / M2.3 / M5.2 / M6 / M7）

- `GET /api/devices`：返回全部设备实例、所属房间与回路 `circuit`、`online` 状态、额定功率 `rated_power_w`、大功率标记 `is_high_power`、错峰优先级 `power_priority`、实时功率 `current_power_w`、完整 `state` 字典、能力元数据 `capabilities` 及 `updated_at`（供 UI 直接控电器与查看参数；注意列表字段采用 snake_case `device_id`）。
  ```json
  [
    {
      "device_id": "dev-cooker-1",
      "furniture_id": "furn-cooker-1",
      "room_id": "room-kitchen",
      "type_id": "induction_cooker",
      "name": "厨房电磁炉",
      "circuit": "kitchen",
      "online": true,
      "rated_power_w": 2200,
      "is_high_power": true,
      "power_priority": 3,
      "current_power_w": 2200,
      "state": { "power": true, "heat_level": 7, "power_w": 2200 },
      "capabilities": [
        { "key": "power", "label": "开关", "data_type": "boolean", "writable": true },
        { "key": "heat_level", "label": "火力档位", "data_type": "number", "min": 1, "max": 9, "step": 1, "unit": "档", "writable": true },
        { "key": "power_w", "label": "实时功率", "data_type": "number", "min": 0, "max": 3000, "unit": "W", "writable": false }
      ],
      "last_seen_at": "2026-12-06T14:25:00+08:00",
      "updated_at": "2026-12-06T14:25:00+08:00"
    }
  ]
  ```
- `POST /api/devices/{id}/commands`：下发统一四元组控制命令；若为开机指令，先经 **M9 用电安全守卫** 校验总功率、回路上限、并发大功率台数与错峰窗口。
  - 处理链路：Bearer 鉴权 → 设备存在性 → `CommandValidator` 能力元数据校验（能力存在/可写/类型/范围/步长/枚举/NaN）→ `DeviceExecutionService` 跨设备并发准入（准入锁内合并待启动预占后调用 `PowerSafetyGuard.check_startup`）→ `CommandDispatcher` 设备级锁与网关执行（单次 3s 超时、最多重试 1 次）→ 单一数据源回写与 WS 广播；
  - 幂等：同一 `deviceId:requestId` 的已成功结果会直接复返回；并发重复请求共享同一执行；模拟器侧另以 `requestId` 做 500 条 LRU 去重；
  - 拒绝/失败：`accepted=false` 时返回 `failed` 且不重试；失败或拦截仅追加 `device_state_logs.source="command_failed"`，不改写设备状态；
  - 手动接管：仅 `source=manual` 且能力为 `target_temp/mode/fan_speed/swing` 时返回 `manual_override_until`；灯光/窗帘等非温控能力不触发接管；
  - 请求：
    ```json
    {
      "deviceId": "dev-oven-01",
      "capability": "power",
      "value": true,
      "requestId": "req-20261206-0001"
    }
    ```
  - 正常响应：
    ```json
    {
      "requestId": "req-20261206-0001",
      "deviceId": "dev-oven-01",
      "status": "success",
      "retries": 0,
      "state": { "power": true, "power_w": 2000 },
      "current_power_w": 2000,
      "manual_override_until": "2026-12-06T15:00:00+08:00",
      "suggested_delay_ms": null,
      "error": null
    }
    ```
  - 用电安全拦截响应（`code: 5004`）：
    ```json
    {
      "requestId": "req-20261206-0001",
      "deviceId": "dev-oven-01",
      "status": "power_blocked",
      "retries": 0,
      "state": { "power": false, "power_w": 0 },
      "current_power_w": 0,
      "suggested_delay_ms": 2400,
      "error": "用电安全拦截：开启「厨房电烤箱」(2000W) 将使 kitchen 回路功率达 4600W，超过安全上限 4000W。"
    }
    ```
- `GET /api/devices/{id}/state-logs?limit=50`：返回真实历史状态与实时功率时间序列（供前端绘制状态与功率趋势曲线）；每条包含 `device_id`、`power_w`、`state`、`source`（`init/manual/simulator/scene/adaptive/command/command_failed`）与 `created_at`。
- 设备离线（`online=false` 或模拟器 503）、指令超时、网关拒绝与 `power_blocked` 分别映射为 `5001 / 5002 / 4001 / 5004`；控制结果状态为 `success | failed | timeout | offline | power_blocked`。

---

## 6. 一键场景与动态温控/错峰启动（F5，M3.2 / M8.1 / M8.2 / M9）

- `GET /api/scenes`：获取已配置的场景列表（后端将数据库 `scenes.config_json` 扁平展开为顶层字段返回，含内置回家、离家、睡眠与自定义场景）。
  ```json
  [
    {
      "scene_id": "scene-home",
      "name": "回家模式",
      "use_dynamic_thermal": true,
      "auto_stagger_high_power": true,
      "is_sleep_mode": false,
      "condition": null,
      "actions": [
        { "deviceId": "dev-light-living", "capability": "power", "value": true, "delay_ms": 0 },
        { "deviceId": "dev-ac-living", "capability": "power", "value": true, "delay_ms": 0 }
      ],
      "updated_at": "2026-12-06T00:00:00+08:00"
    }
  ]
  ```
  > `condition` 为可选触发条件对象，当前支持 `season`（`summer/winter/spring/autumn`）、`room_id`、`min_temp`、`max_temp`、`min_humidity`、`occupied` 等字段；条件不满足时触发返回全部动作 `skipped` 及中文原因。

- `POST /api/scenes`：新增场景配置（前端提交扁平字段 `name`、`use_dynamic_thermal`、`auto_stagger_high_power`、`is_sleep_mode`、`condition`、`actions`，后端打包落入 `scenes.config_json`）；`scene_id` 重名返回 `code=4009`。
  ```json
  {
    "name": "节能观影模式",
    "use_dynamic_thermal": true,
    "auto_stagger_high_power": true,
    "condition": { "season": "summer" },
    "actions": [
      { "deviceId": "dev-light-living", "capability": "brightness", "value": 20, "delay_ms": 0 }
    ]
  }
  ```
- `PUT /api/scenes/{id}`：修改已有场景名称、动作集或温控/错峰配置（请求体结构同 `POST`，**支撑答辩现场即兴修改并生效**）。
- `DELETE /api/scenes/{id}`：删除自定义场景；内置场景（`scene-home/scene-away/scene-sleep`）需显式 `?force=true`，否则返回 `code=4001`。
- `POST /api/scenes/{id}/trigger`：一键触发场景，自动为场景内大功率电器注入错峰延时 `delay_ms`，返回执行明细及**动态温控调节依据**：
  ```json
  {
    "scene_id": "scene-home",
    "scene_name": "回家模式",
    "season": "summer",
    "reasoning": "当前客厅室温 32.0℃、湿度 75%，室外 34.5℃，按夏季舒适温控设定空调制冷 25℃；为避免大功率并发冲击，已自动对客厅空调与热水器错峰 3000ms 依次启动。",
    "thermal": { "mode": "cool", "target_temp": 25, "should_run_ac": true },
    "actions": [
      { "deviceId": "dev-light-01", "capability": "power", "value": true, "delay_ms": 0, "status": "success", "derived_by": null },
      { "deviceId": "dev-ac-01", "capability": "power", "value": true, "delay_ms": 0, "status": "success", "derived_by": null },
      { "deviceId": "dev-heater-01", "capability": "power", "value": true, "delay_ms": 3000, "status": "success", "derived_by": null }
    ],
    "summary": { "total": 3, "success": 3, "failed": 0, "skipped": 0 }
  }
  ```
  - 场景动作经 `DeviceExecutionService` 逐条执行：每条开机仍重新做并发/回路/错峰准入；单条结果状态为 `success | failed | timeout | offline | power_blocked | skipped`；超出场景最大延时的动作标记 `skipped`。

---

## 7. 居家用电安全管理（核心特色，M3.3 / M9）

- `GET /api/power/summary`：获取全屋实时总功率、负载率、安全等级（`normal | warning | overload`）、运行中大功率电器台数及各电路回路（`kitchen`/`ac`/`general`）实时负荷明细。
- `GET /api/power/config`：获取当前用电安全策略配置（总闸功率上限、分回路上限、大功率判定阈值、最大并发台数、错峰启动间隔 `stagger_interval_ms`、无人高功率超时断电分钟数）。
- `PUT /api/power/config`：在线修改用电安全阈值并立即生效（**支撑答辩现场即兴调低总功率上限触发拦截演示**）。

---

## 8. 环境感知与自适应策略（E1，M3.3 / M8.3）

- `GET /api/env/latest`：获取最新季节、室外温度及各房间温湿度、光照、人体存在、传感器在线状态。
  ```json
  {
    "season": "summer",
    "outdoor_temp": 33.5,
    "rooms": [
      {
        "room_id": "room-living",
        "room_name": "客厅",
        "temp": 28.5,
        "humidity": 68.0,
        "illuminance": 240.0,
        "occupancy": true,
        "sensor_online": true,
        "updated_at": "2026-12-06T14:25:00+08:00"
      }
    ]
  }
  ```
- `GET /api/adaptive/status`：获取当前 E1 自适应开关、各房间规则阈值、冲突仲裁优先级（**用电安全 > 手动接管 > 舒适 > 节能**）及房间级手动接管让位截止时间。
  ```json
  {
    "enabled": true,
    "rules": {
      "low_light_lux": 100,
      "high_humidity_pct": 75,
      "unoccupied_off_minutes": 10,
      "hysteresis": 1.0
    },
    "priority": ["power_safety", "manual_override", "comfort", "energy_saving"],
    "override_minutes": 30,
    "manual_overrides": {
      "room-living": { "until": "2026-12-06T15:30:00+08:00", "reason": "手动接管让位窗口" }
    },
    "env": {},
    "updated_at": "2026-12-06T00:00:00+08:00"
  }
  ```
- `PUT /api/adaptive/config`：在线修改 E1 阈值（暗光开灯、高湿除湿、无人延时关闭等），请求 `{ "enabled": true, "rules": { ... } }`；修改后广播 `adaptive_config_changed`。
- `POST /api/adaptive/override/release`：提前结束某房间的手动接管窗口，恢复自动策略（请求：`{ "room_id": "room-living" }`）。
- `POST /api/adaptive/apply`：按房间预演或真实执行 E1 规则（请求 `{ "room_ids": ["room-living"], "dry_run": false }`，`room_ids` 可缺省表示全部已上报房间）。
  - 响应 `data`：`{ "enabled": true, "dry_run": false, "evaluated_rooms": 1, "actions": [{ "deviceId": "...", "capability": "mode", "value": "dry", "rule": "E1-R2", "priority": 90, "reason": "...", "roomId": "...", "status": "success" }], "summary": { "total": 1, "success": 1, "planned": 0, "failed": 0 } }`；
  - 真实执行经 `DeviceExecutionService` 统一下发；环境上报 `/api/internal/env/report` 成功后也会自动触发同一套 E1 评估与执行并返回 `data.adaptive` 汇总。

---

## 9. 后端 ↔ 设备模拟器内部协议（M6.3 / M7.1 / M10）

1. **后端调用模拟器执行命令**：`POST http://localhost:8001/sim/devices/{id}/execute`
   - 请求：`{ "deviceId": "dev-ac-01", "capability": "target_temp", "value": 26, "requestId": "..." }`
   - 响应：`{ "requestId": "...", "accepted": true, "state": { "power": true, "target_temp": 26, "power_w": 1800 }, "latency_ms": 45 }`
2. **模拟器主动上报状态/功耗/环境**：
   - `POST http://localhost:8000/api/internal/devices/{id}/report`：设备状态/实时功率/在线心跳；状态越界或非有限数值返回 `code=4001/4040`，成功回写单一数据源并广播 `device_state_updated`；
   - `POST http://localhost:8000/api/internal/env/report`：环境读数；越界读数整条丢弃（`code=5003`），成功落库、广播 `env_updated`，并自动评估/执行 E1 规则（响应 `data.adaptive`）；
   - 两者均需请求头 `X-Internal-Token`（缺失/错误返回 HTTP 403）。
3. **设备、房间同步与核对**：
   - `POST http://localhost:8001/sim/devices/sync`：请求 `{ "devices": [{ "device_id", "type_id", "room_id", "rated_power_w", "capabilities", "state" }] }`，幂等注册/同步设备并返回 `{ "synced": [...], "count": n }`；
   - `POST http://localhost:8001/sim/rooms/sync`：请求 `{ "room_ids": ["..."] }`，按后端当前活跃户型同步模拟环境引擎的房间列表（用于多户型切换与重启恢复对齐）；
   - `DELETE http://localhost:8001/sim/devices/{id}`：删除家具/设备时幂等注销设备；
   - `GET http://localhost:8001/sim/devices/{id}`：返回设备当前真实状态（用于指令超时后的核对）；
   - `GET http://localhost:8001/sim/env/snapshot` / `GET http://localhost:8001/sim/health`：查询模拟器当前环境快照与进程健康状态。
4. **演示与故障注入控制接口（模拟器 `8001` 提供）**：
   - `POST http://localhost:8001/sim/env/override`：手动设置季节、室外温度或某房间温湿度/光照/人体存在。
   - `POST http://localhost:8001/sim/faults`：注入或清除故障（`device_id`、`fault_type`: `"none" | "offline_503" | "timeout" | "dirty_sensor"`）。

---

## 10. WebSocket 实时推送协议（`WS /ws/state`，M7.2）

连接：`ws://<host>/ws/state?token=<Bearer Token>`（前端从本地登录态自动拼装；未授权连接以关闭码 `4401` 拒绝）。服务端统一推送事件消息：

```json
{
  "event": "device_state_updated",
  "timestamp": "2026-12-06T14:26:00+08:00",
  "payload": {
    "deviceId": "dev-ac-01",
    "online": true,
    "current_power_w": 1800,
    "state": { "power": true, "target_temp": 26, "power_w": 1800 }
  }
}
```

- 支持的事件类型：`device_state_updated`、`env_updated`、`scene_executed`、`adaptive_override_changed`、`adaptive_config_changed`、`power_config_changed`、`floorplan_preset_switched`、`device_offline_alert`、`power_overload_alert`。
- 典型载荷：
  - `device_state_updated`：`{ deviceId, online, current_power_w, state, updated_at }`
  - `power_overload_alert`：`{ deviceId, reason, suggested_delay_ms, projected_total_power_w, projected_circuit_power_w, conflict_devices }`
  - `scene_executed`：`{ sceneId, sceneName, summary, actions }`
  - `device_offline_alert`：`{ deviceId, online: false, detected_at }`
- 前端收到 `device_state_updated` 后会重新拉取 `/api/power/summary` 等汇总数据；断线重连后执行全量刷新对齐。
