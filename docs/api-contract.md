# 前后端与模拟器接口契约（v3.0 用电安全聚焦版）

> **说明**：本文件是三人并行开发的唯一接口基准，对应范围：**必做 F1～F5 + 核心特色「居家用电安全（防大功率电器并发过载与错峰调度）」+ E1 环境感知与自适应 + 单家庭口令登录**（已按评审反馈移除 E3 语音/自然语言控制与多角色权限）。

---

## 1. 通用约定

- **后端基础路径**：`/api`（端口 `8000`，前端开发期代理转发）
- **模拟器基础路径**：`/sim`（独立进程端口 `8001`，仅由后端控制层 `HttpSimulatorGateway` 访问）
- **WebSocket 路径**：`WS /ws/state`
- **统一响应包裹格式**：
  ```json
  {
    "code": 0,
    "message": "ok",
    "data": {}
  }
  ```
  - 错误码约定：`0` 成功；`4001` 参数/元数据校验失败；`4010` 未登录或 Token 失效；`4040` 资源不存在；`5001` 设备离线；`5002` 指令执行超时；`5003` 传感器数据异常；**`5004` 用电安全过载/大功率并发启动拦截**。
- **鉴权头**：除登录接口外，请求头携带 `Authorization: Bearer <token>`。
- **时间格式**：ISO 8601 字符串，例如 `"2026-12-06T14:30:00+08:00"`。

---

## 2. 单家庭口令登录（M3.1 / M4.1）

- `POST /api/auth/login`
  - 请求：`{ "username": "home", "password": "******" }`
  - 响应：`{ "token": "<token>", "user": { "user_id": "u-home", "username": "home", "display_name": "家庭主控账户" } }`
- `GET /api/auth/me`：返回当前登录用户信息。

---

## 3. 房间与平面图（F1 / F3，M1.3 / M4.2）

> **单一数据源约定**：`floorplans.data_json` **仅保存建筑结构**（墙体、门窗、楼层画布元数据，统一以**米**为单位）；房间属性与家具/设备空间坐标统一以 `rooms`、`furniture` 关系表为唯一真相源。

- `GET /api/floorplan`：后端事务读取建筑结构 JSON 并拼接 `rooms`、`furniture` 表最新数据后统一返回。
- `PUT /api/floorplan`：在同一事务中更新建筑结构 JSON，并对房间与家具按 ID 执行**增量更新 / 新增**（禁止清空重建，以保护 `devices` 实例与历史日志绑定）。
- `GET /api/rooms`：获取房间列表。
- `POST /api/rooms`：新建房间（`floor_id`、`name`、`area`、`polygon`）。

---

## 4. 家具类型库与物品管理（F1 / F2，M2.1 / M2.2 / M4.3 / M5.1）

### 4.1 家具/设备类型库（配置驱动 + 功率元数据）
- `GET /api/furniture-types`：返回全部类型模板、`rated_power_w` / `is_high_power` / `power_priority` 及 `capabilities` 能力元数据。
- `POST /api/furniture-types`：注册新设备类型与能力/功率配置（验证“新增设备类型不改核心代码”）。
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
- `DELETE /api/furniture/{id}`：删除家具及关联设备实例。
- `GET /api/furniture/export?format=json|csv`：批量导出 JSON 或 CSV 文件。
- `POST /api/furniture/import`：上传或提交 JSON / CSV 批量导入物品数据。

---

## 5. 设备直接控制、实时参数与历史查询（F4，M2.1 / M2.3 / M5.2 / M6 / M7）

- `GET /api/devices`：返回全部设备实例、所属房间与回路 `circuit`、`online` 状态、额定功率 `rated_power_w`、实时功率 `current_power_w`、完整 `state` 字典及 `updated_at`（供 UI 直接控电器与查看参数；注意列表字段采用 snake_case `device_id`）。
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
      "current_power_w": 2200,
      "state": { "power": true, "heat_level": 7, "power_w": 2200 },
      "last_seen_at": "2026-12-06T14:25:00+08:00",
      "updated_at": "2026-12-06T14:25:00+08:00"
    }
  ]
  ```
- `POST /api/devices/{id}/commands`：下发统一四元组控制命令；若为开机指令，先经 **M9 用电安全守卫** 校验总功率、回路上限、并发大功率台数与错峰窗口。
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
- `GET /api/devices/{id}/state-logs?limit=50`：返回真实历史状态与实时功率时间序列（供前端绘制状态与功率趋势曲线）。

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
      "actions": [
        { "deviceId": "dev-light-living", "capability": "power", "value": true, "delay_ms": 0 },
        { "deviceId": "dev-ac-living", "capability": "power", "value": true, "delay_ms": 0 }
      ],
      "updated_at": "2026-12-06T00:00:00+08:00"
    }
  ]
  ```
- `POST /api/scenes`：新增场景配置（前端提交扁平字段 `name`、`use_dynamic_thermal`、`auto_stagger_high_power`、`actions`，后端打包落入 `scenes.config_json`）。
  ```json
  {
    "name": "节能观影模式",
    "use_dynamic_thermal": true,
    "auto_stagger_high_power": true,
    "actions": [
      { "deviceId": "dev-light-living", "capability": "brightness", "value": 20, "delay_ms": 0 }
    ]
  }
  ```
- `PUT /api/scenes/{id}`：修改已有场景名称、动作集或温控/错峰配置（请求体结构同 `POST`，**支撑答辩现场即兴修改并生效**）。
- `DELETE /api/scenes/{id}`：删除自定义场景。
- `POST /api/scenes/{id}/trigger`：一键触发场景，自动为场景内大功率电器注入错峰延时 `delay_ms`，返回执行明细及**动态温控调节依据**：
  ```json
  {
    "scene_id": "scene-home",
    "scene_name": "回家模式",
    "season": "summer",
    "reasoning": "当前客厅室温 32.0℃、湿度 75%，室外 34.5℃，按夏季舒适温控设定空调制冷 25℃；为避免大功率并发冲击，已自动对客厅空调与热水器错峰 3000ms 依次启动。",
    "actions": [
      { "deviceId": "dev-light-01", "capability": "power", "value": true, "delay_ms": 0, "status": "success" },
      { "deviceId": "dev-ac-01", "capability": "power", "value": true, "delay_ms": 0, "status": "success" },
      { "deviceId": "dev-heater-01", "capability": "power", "value": true, "delay_ms": 3000, "status": "success" }
    ]
  }
  ```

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
    "priority_order": ["power_safety", "manual_override", "comfort", "energy_saving"],
    "manual_overrides": {
      "room-living": "2026-12-06T15:30:00+08:00"
    }
  }
  ```
- `PUT /api/adaptive/config`：在线修改 E1 阈值（暗光开灯、高湿除湿、无人延时关闭等）。
- `POST /api/adaptive/override/release`：提前结束某房间的手动接管窗口，恢复自动策略（请求：`{ "room_id": "room-living" }`）。

---

## 9. 后端 ↔ 设备模拟器内部协议（M6.3 / M7.1 / M10）

1. **后端调用模拟器执行命令**：`POST http://localhost:8001/sim/devices/{id}/execute`
   - 请求：`{ "deviceId": "dev-ac-01", "capability": "target_temp", "value": 26, "requestId": "..." }`
   - 响应：`{ "requestId": "...", "accepted": true, "state": { "power": true, "target_temp": 26, "power_w": 1800 }, "latency_ms": 45 }`
2. **模拟器主动上报状态/功耗/环境**：
   - `POST http://localhost:8000/api/internal/devices/{id}/report`
   - `POST http://localhost:8000/api/internal/env/report`
3. **演示与故障注入控制接口（模拟器 `8001` 提供）**：
   - `POST http://localhost:8001/sim/env/override`：手动设置季节、室外温度或某房间温湿度/光照/人体存在。
   - `POST http://localhost:8001/sim/faults`：注入或清除故障（`device_id`、`fault_type`: `"none" | "offline_503" | "timeout" | "dirty_sensor"`）。

---

## 10. WebSocket 实时推送协议（`WS /ws/state`，M7.2）

服务端统一推送事件消息：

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

- 支持的事件类型：`device_state_updated`、`env_updated`、`scene_executed`、`adaptive_override_changed`、`device_offline_alert`、`power_overload_alert`。
