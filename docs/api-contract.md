# 前后端与模拟器接口契约（v0.1 草案）

> **说明**：本文件是三人（前端 3D / 后端 / 设备模拟器）并行开发的唯一接口基准。**任何字段或路径变更，必须先修改本文件并在小组群对齐。**

---

## 1. 通用约定

- **后端基础路径**：`/api`（前端通过 Vite 代理转发，避免跨域）
- **WebSocket 路径**：`/ws/state`
- **统一响应包裹格式**：
  ```json
  {
    "code": 0,
    "message": "ok",
    "data": {}
  }
  ```
  - `code = 0` 表示成功；非 `0` 表示业务或参数错误（如 `4001` 参数校验失败、`4040` 资源不存在、`5001` 设备离线、`5002` 指令执行超时）。
- **时间格式**：ISO 8601 字符串，例如 `"2026-11-23T14:30:00+08:00"`。

---

## 2. 房间与平面图（F1 / F3）

### 2.1 获取/保存完整平面图（对齐 Home3D）
- `GET /api/floorplan`：获取当前家庭平面图完整 JSON（墙体、门窗、房间区域、家具实例坐标）。
- `PUT /api/floorplan`：全量保存平面图 JSON，后端同时同步更新房间与家具坐标落库。

### 2.2 房间管理
- `GET /api/rooms`：获取房间列表。
- `POST /api/rooms`：新建房间。
  ```json
  {
    "name": "客厅",
    "area": 32.5,
    "polygon": [[0, 0], [6, 0], [6, 5.4], [0, 5.4]]
  }
  ```

---

## 3. 家具类型库与物品管理（F1 / F2）

### 3.1 获取家具/设备类型库（配置驱动）
- `GET /api/furniture-types`
- 返回每类家具/设备的默认尺寸、图标/3D 模型标识，以及“能力（capabilities）”元数据：
  ```json
  {
    "type_id": "ac_wall",
    "name": "壁挂式空调",
    "category": "appliance",
    "is_smart": true,
    "default_size": { "width": 0.9, "depth": 0.25, "height": 0.3 },
    "icon": "ac-icon",
    "capabilities": [
      { "key": "power", "label": "开关", "data_type": "boolean", "writable": true },
      { "key": "mode", "label": "模式", "data_type": "enum", "options": ["cool", "heat", "dry", "fan"], "writable": true },
      { "key": "target_temp", "label": "目标温度", "data_type": "number", "min": 16, "max": 30, "step": 1, "unit": "℃", "writable": true },
      { "key": "fan_speed", "label": "风速", "data_type": "enum", "options": ["auto", "low", "mid", "high"], "writable": true }
    ]
  }
  ```
  > 前端应根据 `capabilities` 动态生成控制表单，确保新增设备类型不改前端代码。

### 3.2 家具与物品 CRUD + 筛选 + 导入导出
- `GET /api/furniture?room_id=&category=&q=`：按房间/类别筛选与关键字搜索。
- `POST /api/furniture`：新增家具（含所属房间与 2D/3D 坐标、旋转角；若 `is_smart=true`，后端自动绑定/创建设备实例）。
- `PUT /api/furniture/{id}`：修改位置坐标、旋转角、名称或自定义属性。
- `DELETE /api/furniture/{id}`：删除家具及关联设备实例。
- `GET /api/furniture/export?format=json|csv`：批量导出。
- `POST /api/furniture/import`：JSON 或 CSV 批量导入。

---

## 4. 设备控制与状态查询（F4）

### 4.1 设备列表与状态
- `GET /api/devices`：返回所有设备实例及其类型、绑定家具/房间、在线状态（`online` / `offline`）、当前状态字典及 `updated_at`。
  ```json
  {
    "device_id": "dev-ac-01",
    "furniture_id": "furn-102",
    "room_id": "room-living",
    "type_id": "ac_wall",
    "name": "客厅空调",
    "online": true,
    "state": {
      "power": true,
      "mode": "cool",
      "target_temp": 26,
      "fan_speed": "auto"
    },
    "updated_at": "2026-11-23T14:20:00+08:00"
  }
  ```

### 4.2 下发控制命令（统一四元组报文）
- `POST /api/devices/{id}/commands`
- 请求体：
  ```json
  {
    "deviceId": "dev-ac-01",
    "capability": "target_temp",
    "value": 26,
    "requestId": "req-20261123-0001"
  }
  ```
- 响应体（包含真实执行结果与超时/失败反馈）：
  ```json
  {
    "requestId": "req-20261123-0001",
    "deviceId": "dev-ac-01",
    "status": "success",
    "state": { "power": true, "mode": "cool", "target_temp": 26, "fan_speed": "auto" },
    "error": null
  }
  ```

### 4.3 状态历史日志
- `GET /api/devices/{id}/state-logs?limit=50`：返回设备历史状态时间序列（供前端绘制历史曲线）。

---

## 5. 一键场景与环境感知（F5 / E1 / E3）

### 5.1 场景列表与触发
- `GET /api/scenes`：获取已配置的场景列表（至少含回家、离家、睡眠）。
- `POST /api/scenes`：新增/更新可配置场景（支持现场演示即兴修改）。
- `POST /api/scenes/{id}/trigger`：一键触发场景，返回动作执行明细及**动态策略调节依据**：
  ```json
  {
    "scene_id": "scene-home",
    "scene_name": "回家模式",
    "reasoning": "当前室温 32℃、湿度 75%，处于夏季区间，按照舒适温控策略开启空调制冷并设定目标温度 26℃（滞回区间 1℃）。",
    "actions": [
      { "deviceId": "dev-light-01", "capability": "power", "value": true, "status": "success" },
      { "deviceId": "dev-ac-01", "capability": "target_temp", "value": 26, "status": "success" }
    ]
  }
  ```

### 5.2 环境数据（F5 / E1）
- `GET /api/env/latest`：获取最新室内外环境参数：
  ```json
  {
    "season": "summer",
    "outdoor_temp": 34.5,
    "rooms": [
      {
        "room_id": "room-living",
        "temp": 32.0,
        "humidity": 75,
        "illuminance": 180,
        "occupancy": true,
        "updated_at": "2026-11-23T14:25:00+08:00"
      }
    ]
  }
  ```

### 5.3 自然语言控制（E3）
- `POST /api/nl-command`
  - 请求：`{ "text": "把客厅空调调到26度", "confirmed": false }`
  - 响应：解析为四元组 `{ "room", "device", "capability", "value" }`，标注 `source: "llm" | "keyword_fallback"`；若涉及危险操作，先返回 `require_confirmation: true`，用户确认后携带 `confirmed: true` 再次提交执行。

### 5.4 智能管家多轮对话与主动建议（E4）
- `POST /api/assistant/chat`
  - 请求：
    ```json
    {
      "session_id": "sess-001",
      "user_id": "user-admin",
      "message": "有点热，把刚才那个调低两度",
      "confirmed": false
    }
    ```
  - 响应（含指代消解结果、执行状态与“为什么这么做”的解释）：
    ```json
    {
      "reply": "已将客厅空调从 26℃ 调低至 24℃。",
      "explanation": "结合您上一轮操作的客厅空调与您偏好的夏季 24~26℃ 区间，已下调 2℃。",
      "parsed_action": { "room": "客厅", "device": "客厅空调", "capability": "target_temp", "value": 24 },
      "require_confirmation": false,
      "executed": true
    }
    ```
- `GET /api/assistant/suggestions?user_id=user-admin`
  - 返回基于历史操作挖掘出的主动建议列表（含推荐动作与解释理由）。
- `GET / PUT /api/assistant/preferences?user_id=user-admin`
  - 查询或更新用户长期偏好记忆（如常用温度区间、夜间灯光亮度偏好）。

---

## 6. 后端 ↔ 设备模拟器内部通信协议（控制层 ↔ 设备层）

模拟器作为独立进程运行（默认端口如 `http://localhost:8001`），供后端控制层调用：

1. **后端调用模拟器执行命令**：`POST http://localhost:8001/sim/devices/{id}/execute`
   - 请求：`{ "deviceId": "dev-ac-01", "capability": "target_temp", "value": 26, "requestId": "..." }`
   - 响应：`{ "requestId": "...", "accepted": true, "state": { ... }, "latency_ms": 45 }`
   - 支持故障注入参数（如模拟离线返回 `503` 或延迟超时）。
2. **模拟器主动上报状态/环境变化**：`POST http://localhost:8000/api/internal/devices/{id}/report` 及 `/api/internal/env/report`
   - 后端接收后更新数据库，并通过 WebSocket 广播给所有前端连接。

---

## 7. WebSocket 实时推送协议（`WS /ws/state`）

服务端向前端推送统一事件消息：

```json
{
  "event": "device_state_updated",
  "timestamp": "2026-11-23T14:26:00+08:00",
  "payload": {
    "deviceId": "dev-ac-01",
    "online": true,
    "state": { "power": true, "target_temp": 26 }
  }
}
```
- 支持的事件类型：`device_state_updated`、`env_updated`、`scene_executed`、`device_offline_alert`。
