# 前后端与模拟器接口契约（v1.0 重构冻结版）

> **说明**：本文件是三人（展示层 / 数据与控制层 / 策略与设备层）并行开发的唯一接口基准，对应范围：**F1～F5 + E1 + E3 + 基础鉴权**。任何字段或路径变更，必须先更新本文件并同步全组。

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
  - 错误码约定：`0` 成功；`4001` 参数/元数据校验失败；`4010` 未登录或 Token 失效；`4030` 角色权限不足；`4040` 资源不存在；`5001` 设备离线；`5002` 指令执行超时；`5003` 传感器数据异常。
- **鉴权头**：除登录接口外，请求头携带 `Authorization: Bearer <token>`。
- **时间格式**：ISO 8601 字符串，例如 `"2026-11-29T14:30:00+08:00"`。

---

## 2. 认证与角色权限（M3.1 / M4.1）

- `POST /api/auth/login`
  - 请求：`{ "username": "admin", "password": "******" }`
  - 响应：`{ "token": "<jwt-or-token>", "user": { "user_id": "u-admin", "username": "admin", "role": "admin", "display_name": "家庭管理员" } }`
  - 角色枚举：`admin`（全部权限）、`member`（控制设备/场景/NL，不可改空间布局）、`guest`（仅可查看与控制公共区域基础设备，禁止卧室控制与高危操作）。
- `GET /api/auth/me`：返回当前登录用户信息与权限列表。

---

## 3. 房间与平面图（F1 / F3，M1.3 / M4.2）

> **单一数据源约定（R01 防双写冲突）**：`floorplans.data_json` **仅保存建筑结构**（墙体、门窗、楼层画布元数据，统一以**米**为单位）；房间属性与家具/设备空间坐标统一以 `rooms`、`furniture` 关系表为唯一真相源。

- `GET /api/floorplan`：后端事务读取建筑结构 JSON 并拼接 `rooms`、`furniture` 表中的最新数据后统一返回。
- `PUT /api/floorplan`：在同一事务中更新建筑结构 JSON，并对提交的房间与家具按 ID 执行**增量更新 / 新增**（禁止清空重建，以保护 `devices` 实例与历史日志绑定关系；仅 `admin` 可调用）。
- `GET /api/rooms`：获取房间列表。
- `POST /api/rooms`：新建房间（`floor_id`、`name`、`area`、`is_public`、`polygon`）。

---

## 4. 家具类型库与物品管理（F1 / F2，M2.1 / M2.2 / M4.3 / M5.1）

### 4.1 家具/设备类型库（配置驱动核心）
- `GET /api/furniture-types`：返回全部类型模板与 `capabilities` 能力元数据。
- `POST /api/furniture-types`：注册新设备类型与能力配置（`admin` 可用，验证“新增设备类型不改核心代码”）。
  ```json
  {
    "type_id": "ac_wall",
    "name": "壁挂式空调",
    "category": "appliance",
    "is_smart": true,
    "default_size": { "width": 0.9, "depth": 0.25, "height": 0.3 },
    "icon": "ac-icon",
    "preview_image": "/assets/types/ac_wall.svg",
    "capabilities": [
      { "key": "power", "label": "开关", "data_type": "boolean", "writable": true },
      { "key": "mode", "label": "模式", "data_type": "enum", "options": ["cool", "heat", "dry", "fan"], "writable": true },
      { "key": "target_temp", "label": "目标温度", "data_type": "number", "min": 16, "max": 30, "step": 1, "unit": "℃", "writable": true },
      { "key": "fan_speed", "label": "风速", "data_type": "enum", "options": ["auto", "low", "mid", "high"], "writable": true }
    ]
  }
  ```

### 4.2 家具与物品 CRUD + 筛选 + 导入导出
- `GET /api/furniture?room_id=&category=&q=`：按房间、类别筛选与关键字搜索。
- `POST /api/furniture`：新增家具（含 `room_id`、坐标 `x/y/z`、旋转角 `rotation`、`type_id`、`name`；若 `is_smart=true` 自动创建关联设备实例）。
- `PUT /api/furniture/{id}`：修改位置、旋转角、所属房间或属性。
- `DELETE /api/furniture/{id}`：删除家具及关联设备实例。
- `GET /api/furniture/export?format=json|csv`：批量导出 JSON 或 CSV 文件。
- `POST /api/furniture/import`：上传或提交 JSON / CSV 批量导入物品数据。

---

## 5. 设备控制与状态查询（F4，M2.3 / M5.2 / M6 / M7）

- `GET /api/devices`：返回全部设备实例、绑定家具与房间、`online` 状态、当前 `state` 字典及 `updated_at`。
- `POST /api/devices/{id}/commands`：下发统一四元组控制命令（同时触发该房间 E1 手动接管让位）。
  - 请求：
    ```json
    {
      "deviceId": "dev-ac-01",
      "capability": "target_temp",
      "value": 26,
      "requestId": "req-20261129-0001"
    }
    ```
  - 响应：
    ```json
    {
      "requestId": "req-20261129-0001",
      "deviceId": "dev-ac-01",
      "status": "success",
      "retries": 0,
      "state": { "power": true, "mode": "cool", "target_temp": 26, "fan_speed": "auto" },
      "manual_override_until": "2026-11-29T15:00:00+08:00",
      "error": null
    }
    ```
- `GET /api/devices/{id}/state-logs?limit=50`：返回真实历史状态时间序列（供前端绘制历史趋势曲线）。

---

## 6. 一键场景与动态温控配置（F5，M3.2 / M8.1 / M8.2）

- `GET /api/scenes`：获取已配置的场景列表（内置回家、离家、睡眠，支持自定义新增）。
- `POST /api/scenes`：新增场景配置（含名称、条件、动作集与可选延时 `delay_ms`、是否启用动态温控）。
- `PUT /api/scenes/{id}`：修改已有场景动作集或温控阈值配置（**支撑答辩现场即兴修改并生效**）。
- `DELETE /api/scenes/{id}`：删除自定义场景。
- `POST /api/scenes/{id}/trigger`：一键触发场景，返回动作执行明细及**动态策略调节依据**：
  ```json
  {
    "scene_id": "scene-home",
    "scene_name": "回家模式",
    "season": "summer",
    "reasoning": "当前客厅室温 32.0℃、湿度 75%，室外 34.5℃，处于夏季高湿区间；按动态舒适温控策略设定空调制冷 25℃（舒适区间 24～28℃，启停滞回缓冲 1℃）。",
    "actions": [
      { "deviceId": "dev-light-01", "capability": "power", "value": true, "delay_ms": 0, "status": "success" },
      { "deviceId": "dev-ac-01", "capability": "target_temp", "value": 25, "delay_ms": 500, "status": "success" }
    ]
  }
  ```

---

## 7. 环境感知与自适应策略（E1，M3.3 / M8.3）

- `GET /api/env/latest`：获取最新季节、室外温度及各房间温湿度、光照、人体存在、传感器在线状态。
- `GET /api/adaptive/status`：获取当前 E1 自适应总开关、各房间规则阈值、冲突仲裁优先级及**手动接管让位倒计时**。
- `PUT /api/adaptive/config`：在线修改 E1 阈值（如暗光开灯阈值、高湿除湿阈值、无人延时关闭分钟数、滞回步长）。
- `POST /api/adaptive/override/release`：提前结束某房间的手动接管窗口，恢复自动策略（请求：`{ "room_id": "room-living" }`）。

---

## 8. 自然语言控制与安全护栏（E3，M3.3 / M9.1 / M9.2）

- `POST /api/nl-command`
  - 请求：`{ "text": "把客厅空调调到26度", "confirmed": false, "confirm_token": null }`
  - 响应：
    ```json
    {
      "parsed_quad": { "room": "客厅", "device": "客厅空调", "capability": "target_temp", "value": 26 },
      "source": "llm",
      "require_confirmation": false,
      "confirm_token": null,
      "executed": true,
      "reply": "已将客厅空调目标温度设定为 26℃。",
      "reasoning": "大模型语义解析并通过设备能力白名单校验（范围 16~30℃）。"
    }
    ```
  - 降级说明：当大模型超时或不可用时，`source` 返回 `"keyword_fallback"`，仍可正常完成基础指令解析与执行。
  - 高危确认：命中“关闭全屋/总断电”等危险操作时，首次返回 `require_confirmation: true` 与 `confirm_token`；用户确认后携带 `confirmed: true` 与 `confirm_token` 再次提交执行。

---

## 9. 后端 ↔ 设备模拟器内部协议（M6.3 / M7.1 / M10）

1. **后端调用模拟器执行命令**：`POST http://localhost:8001/sim/devices/{id}/execute`
   - 请求：`{ "deviceId": "dev-ac-01", "capability": "target_temp", "value": 26, "requestId": "..." }`
   - 响应：`{ "requestId": "...", "accepted": true, "state": { ... }, "latency_ms": 45 }`
2. **模拟器主动上报状态/环境**：
   - `POST http://localhost:8000/api/internal/devices/{id}/report`
   - `POST http://localhost:8000/api/internal/env/report`
3. **演示与故障注入控制接口（模拟器 `8001` 提供）**：
   - `POST http://localhost:8001/sim/env/override`：手动设置季节、室外温度或某房间温湿度/光照/人体存在（便于现场演示 F5 和 E1）。
   - `POST http://localhost:8001/sim/faults`：注入或清除故障（`device_id`、`fault_type`: `"none" | "offline_503" | "timeout" | "dirty_sensor"`）。

---

## 10. WebSocket 实时推送协议（`WS /ws/state`，M7.2）

服务端统一推送事件消息：

```json
{
  "event": "device_state_updated",
  "timestamp": "2026-11-29T14:26:00+08:00",
  "payload": {
    "deviceId": "dev-ac-01",
    "online": true,
    "state": { "power": true, "target_temp": 26 }
  }
}
```

- 支持的事件类型：`device_state_updated`、`env_updated`、`scene_executed`、`adaptive_override_changed`、`device_offline_alert`。
