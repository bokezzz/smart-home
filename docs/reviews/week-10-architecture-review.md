# 第 10 周新架构评审与修复清单

- **日期**：2026-11-29
- **评审对象**：v2.1 五层单向架构当前骨架代码与接口契约（`backend/`、`simulator/`、`sql/schema.sql`、`docs/api-contract.md`，不含归档在 `frontend-library/` 的旧原型）
- **适用范围**：遵循 `AGENTS.md` 目录锁，供三人小组按角色并行整改与追踪验收

---

## 1. 评审结论与整改总览

v2.1 新架构在顶层分层（展示层 → 策略层 → 控制层 → 设备层 + 数据层）、配置驱动模型和 `DeviceGateway` 解耦方向上已经成型；但在代码骨架与契约落地的衔接处，存在 **11 项需要提前修平的结构性问题**，建议在全面铺开业务路由与前端开发前优先清零 P0 项。

| 编号 | 优先级 | 问题简述 | 归属角色 | 主要涉及文件 | 状态 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| R01 | **P0** | 平面图 JSON 与关系表双写冲突 | 组长 + 组员 1 | `docs/api-contract.md`, `backend/storage/floorplan_repo.py` | [x] 已完成 |
| R02 | **P0** | `schema.sql` 缺外键级联、索引与字段 | 组员 1 | `sql/schema.sql`, `backend/storage/database.py` | [x] 已完成 |
| R03 | **P0** | 控制层异常语义丢失与手动接管粒度错位 | 组员 1 + 组员 2 | `backend/control/gateway.py`, `dispatcher.py`, `http_gateway.py` | [x] 已完成 |
| R04 | **P0** | 缺少统一依赖装配与生命周期管理 | 组员 1 | `backend/main.py` | [x] 已完成 |
| R05 | **P1** | 动态温控春秋分支回落错误且阈值写死 | 组员 2 | `backend/strategy/thermal_policy.py`, `tests/unit/test_core_skeleton.py` | [ ] 待处理 |
| R06 | **P1** | 高危护栏忽略结构化意图、令牌无 TTL/归属 | 组员 2 | `backend/strategy/safety_guard.py` | [ ] 待处理 |
| R07 | **P1** | CORS 冲突、WS 无鉴权及内部上报未隔离 | 组员 1 + 组员 2 | `backend/main.py`, `ws_manager.py`, `config.py`, `internal_routes.py` | [ ] 待处理 |
| R08 | **P1** | 家具仓储层混入 JSON/CSV 格式编解码 | 组长 | `backend/storage/furniture_repo.py` | [ ] 待处理 |
| R09 | **P2** | 模拟器主动上报、调参接口与物理反馈缺失 | 组员 2 | `simulator/main.py`, `env_engine.py`, `device_engine.py` | [ ] 待处理 |
| R10 | **P2** | 参数校验缺项与 `requestId` 幂等未落地 | 组员 1 + 组员 2 | `backend/control/validator.py`, `simulator/main.py` | [ ] 待处理 |
| R11 | **P2** | 缺 `.env.example`、单 worker 约束与前端骨架 | 组员 1 + 组长 | `requirements.txt`, `docker-compose.yml`, `start.sh`, `frontend/` | [ ] 待处理 |

---

## 2. 阶段一：契约与核心底座冻结（P0，开工前必做）

### R01. 消除平面图 JSON 与关系表的双写冲突
- **归属**：组长（改契约与空间仓储）+ 组员 1（核对建表约定）
- **涉及文件**：`docs/api-contract.md`、`backend/storage/floorplan_repo.py`
- **现状问题**：`floorplans.data_json` 计划存放完整平面图（含房间与家具坐标），而 `rooms` 和 `furniture` 表又各自存了一份结构化坐标。通过 `PUT /api/furniture/{id}` 或批量导入修改家具后，两处数据容易不同步；`PUT /api/floorplan` 全量覆写也容易破坏 `devices` 绑定关系。
- **修复步骤**：
  - [x] 在 `docs/api-contract.md` 中明确：`floorplans.data_json` 仅存建筑结构（墙体、门窗、画布元数据），房间与家具坐标统一以 `rooms` / `furniture` 表为准。
  - [x] `GET /api/floorplan` 由后端拼接建筑 JSON 与 `rooms` / `furniture` 表数据返回。
  - [x] `PUT /api/floorplan` 在同一事务中保存建筑 JSON，并对已有房间/家具按 ID 增量更新，禁止粗暴清空重建。
- **验收标准**：调用 `PUT /api/furniture/{id}` 修改位置后，立即调用 `GET /api/floorplan` 能读到更新后的坐标，且关联 `device_id` 不丢失。

### R02. 补齐 `schema.sql` 的外键级联、索引与缺失字段
- **归属**：组员 1
- **涉及文件**：`sql/schema.sql`（及后续数据库连接初始化模块）
- **现状问题**：SQLite 默认不开启外键检查且高并发写易锁库；`devices` 与 `device_state_logs` 缺少删除级联；日志表无索引；`env_logs` 缺传感器在线状态字段。
- **修复步骤**：
  - [x] 为 `devices.furniture_id`、`device_state_logs.device_id` 增加 `ON DELETE CASCADE`（或在删除家具事务中显式先清理关联日志与设备）。
  - [x] `devices` 表增加 `last_seen_at TEXT`；`env_logs` 表增加 `sensor_online INTEGER DEFAULT 1`。
  - [x] 新增复合索引：
    ```sql
    CREATE INDEX IF NOT EXISTS idx_device_logs_dev_time ON device_state_logs(device_id, created_at);
    CREATE INDEX IF NOT EXISTS idx_env_logs_room_time ON env_logs(room_id, created_at);
    ```
  - [x] 数据库建连时统一执行 `PRAGMA foreign_keys = ON;`、`PRAGMA journal_mode = WAL;` 和 `PRAGMA busy_timeout = 5000;`。
- **验收标准**：开启外键约束后可正常删除带智能设备的家具；模拟器高频上报与前端控制并发执行不报 `database is locked`。

### R03. 修通控制层异常翻译、指令来源与手动接管回传
- **归属**：组员 1（`gateway.py`、`dispatcher.py`）+ 组员 2（`http_gateway.py`）
- **涉及文件**：`backend/control/gateway.py`、`backend/control/dispatcher.py`、`backend/control/http_gateway.py`
- **现状问题**：
  1. `httpx` 超时抛出的是 `httpx.TimeoutException`（非内置 `TimeoutError`），`dispatcher.py` 当前捕获不到，且失败后一律返回 `status="failed"`，无法区分 `timeout`（5002）与 `offline`（5001）。
  2. `HttpSimulatorGateway` 每次请求新建销毁 `AsyncClient`，重试无退避，遇到超时故障会长时间占锁。
  3. `dispatcher.py` 回调传的是 `deviceId` 且丢弃返回值，而 `AdaptiveEngine.mark_manual_override` 需要 `room_id`，且未区分手动与自动策略来源。
- **修复步骤**：
  - [x] 在 `gateway.py` 定义领域异常 `DeviceOfflineError`、`DeviceTimeoutError`。
  - [x] `HttpSimulatorGateway` 复用同一个 `httpx.AsyncClient`（提供 `close()` 方法），将 `httpx.TimeoutException` 转为 `DeviceTimeoutError`，将 HTTP 503 与连接异常转为 `DeviceOfflineError`。
  - [x] `CommandDispatcher.dispatch` 分别捕获上述异常，准确返回 `status="offline"` 或 `status="timeout"`，并在重试间加入短退避（如 `0.2s`）。
  - [x] 为 `dispatch` 增加 `source: Literal["manual", "scene", "adaptive", "nl"]` 与 `room_id: str | None` 参数；将回调签名调整为 `on_manual_control: Callable[[str], datetime | None] | None`，仅在 `manual` / `nl` 来源下触发房间级手动接管，并把返回值写入 `DeviceCommandResult.manual_override_until`。
- **验收标准**：注入 `offline_503` 与 `timeout` 故障时，响应状态与错误码（`5001`/`5002`）一一对应；手动控制返回非空 `manual_override_until`，场景/自适应控制不误触发接管。

### R04. 在 `backend/main.py` 建立统一依赖装配与生命周期管理
- **归属**：组员 1
- **涉及文件**：`backend/main.py`
- **现状问题**：目前仅有 `ws_manager = WSManager()`，缺少统一初始化与依赖注入规范，后续三人分写路由时极易各自实例化导致锁、心跳、接管窗口、确认令牌状态分裂。
- **修复步骤**：
  - [x] 使用 FastAPI `lifespan` 统一初始化数据库连接、各 Repository、按 `settings.device_adapter` 创建的 `DeviceGateway`、`CommandDispatcher`、`WSManager`、`HeartbeatMonitor`、`AdaptiveEngine`、`SafetyGuard`。
  - [x] 在 `lifespan` 中启动后台定时任务，周期调用 `HeartbeatMonitor.find_offline_devices()`，将离线设备回写数据库并推送 `device_offline_alert`。
  - [x] 在关闭阶段释放 `HttpSimulatorGateway` 客户端与数据库连接；通过 `app.state` + `Depends` 向 `backend/api/*` 注入依赖，禁止路由层自行 `new` 核心组件。
- **验收标准**：所有路由共享同一组内存单例；服务启动和关闭过程无资源泄漏。

---

## 3. 阶段二：策略层缺陷修正与安全加固（P1，第 11~12 周完成）

### R05. 修复 `DynamicThermalPolicy` 春秋分支漏洞并改为可配置阈值
- **归属**：组员 2
- **涉及文件**：`backend/strategy/thermal_policy.py`、`tests/unit/test_core_skeleton.py`
- **现状问题**：春秋过渡季室外温度不在 `18~26℃` 时（如秋老虎 29℃），代码直接掉进冬季制热分支；且舒适温度区间和湿度阈值硬编码在类内，不支持现场修改配置生效。
- **修复步骤**：
  - [ ] 修正过渡季逻辑：室外温度 `> 26℃` 走制冷评估，`< 18℃` 走制热评估，`18~26℃` 建议自然通风。
  - [ ] 将夏季区间、冬季区间、高湿阈值、滞回步长改为通过配置参数注入（从 `RuleConfigRepository` 读取），保留默认配置兜底。
  - [ ] 补充春秋高温、春秋低温及自定义阈值的单元测试用例。
- **验收标准**：`season="autumn", outdoor_temp=29, indoor_temp=30` 返回制冷模式；修改配置区间后计算结果与调节依据文本同步生效。

### R06. 加固 `SafetyGuard` 高危校验与令牌隔离
- **归属**：组员 2
- **涉及文件**：`backend/strategy/safety_guard.py`
- **现状问题**：`is_dangerous` 忽略了 `parsed_quad` 参数，遇到委婉表达会漏判；`_pending_tokens` 无过期时间且未绑定 `user_id`，存在越权确认和内存持续增长问题。
- **修复步骤**：
  - [ ] `is_dangerous` 同时检查原始文本关键词和 `parsed_quad` 语义（如全屋/批量关闭或总断电意图）。
  - [ ] `create_confirm_token` 绑定 `user_id` 与过期时间（如 120 秒 TTL），`consume_confirm_token(token, user_id)` 校验归属与有效期，并清理过期条目。
- **验收标准**：大模型解析出的高危操作必定触发二次确认；过期或非本人生成的 `confirm_token` 无法执行。

### R07. 修复 CORS 配置并补齐 WebSocket 与内部上报接口鉴权
- **归属**：组员 1（`main.py`、`ws_manager.py`、`config.py`）+ 组员 2（`internal_routes.py`）
- **涉及文件**：`backend/main.py`、`backend/control/ws_manager.py`、`backend/config.py`、`backend/api/internal_routes.py`
- **现状问题**：`allow_origins=["*"]` 与 `allow_credentials=True` 同时配置违反浏览器 CORS 规范；`/ws/state` 无鉴权且未对 `guest` 屏蔽非公共房间；`/api/internal/*` 缺少调用来源校验。
- **修复步骤**：
  - [ ] 将 CORS 来源改为从 `settings` 读取的白名单（默认 `["http://localhost:5173", "http://127.0.0.1:5173"]`）。
  - [ ] `/ws/state` 握手时校验 `?token=...`，在 `WSManager` 记录每个连接的 `role`，推送设备状态时对 `guest` 过滤 `is_public=0` 的房间设备。
  - [ ] `config.py` 增加 `internal_api_token`，`/api/internal/*` 校验请求头 `X-Internal-Token`，模拟器上报请求同步携带。
- **验收标准**：未登录无法连接 `/ws/state`；`guest` 收不到卧室设备更新；缺少内部 Token 调用 `/api/internal/*` 返回 401/403。

### R08. 保持 `FurnitureRepository` 数据层职责纯粹
- **归属**：组长
- **涉及文件**：`backend/storage/furniture_repo.py`
- **现状问题**：`export_furniture` / `import_furniture` 把 JSON/CSV 字符串编解码放进了数据仓储层。
- **修复步骤**：
  - [ ] 将 JSON/CSV 解析与序列化拆至独立辅助模块或路由层处理，`FurnitureRepository` 仅提供结构化批量读写方法（如 `bulk_create_furniture(items)`）。
- **验收标准**：`backend/storage/` 下所有仓储类只做持久化存取，不掺杂文件格式解析。

---

## 4. 阶段三：模拟器贯通与工程化补齐（P2，第 11~13 周联调前完成）

### R09. 补全模拟器主动上报、调参接口、脏数据故障与物理反馈
- **归属**：组员 2
- **涉及文件**：`simulator/main.py`、`simulator/env_engine.py`、`simulator/device_engine.py`
- **现状问题**：缺少契约定义的 `/sim/env/override` 路由；缺少周期上报后端的后台循环；`dirty_sensor` 故障无生效点；空调运行对房间温度无物理反馈。
- **修复步骤**：
  - [ ] 新增 `POST /sim/env/override` 路由对接 `env_engine.override_env`。
  - [ ] 使用 `lifespan` 启动定时上报任务，周期推送环境与设备心跳至后端 `/api/internal/*`（携带 `X-Internal-Token`）。
  - [ ] 在环境上报处接入 `dirty_sensor` 故障（注入超物理区间读数，如 `temp=999`），验证后端 M7.1 清洗拦截。
  - [ ] 增加简化物理演进：空调开启制冷/制热时，每个上报周期让对应室温向目标温度步进 0.3~0.5℃，便于现场演示 1℃ 滞回防频繁启停。
- **验收标准**：启动后端与模拟器后前端持续收到环境推送；注入 `dirty_sensor` 时脏数据被后端拦截不入库；空调制冷时室温可见平滑下降。

### R10. 完善参数校验边界与 `requestId` 幂等去重
- **归属**：组员 1（`validator.py`）+ 组员 2（`simulator/main.py`）
- **涉及文件**：`backend/control/validator.py`、`simulator/main.py`
- **现状问题**：`CommandValidator` 未校验 `string` 类型、`NaN`/`inf` 数值及 `step` 步长；`requestId` 尚未在模拟器端做幂等去重。
- **修复步骤**：
  - [ ] `CommandValidator` 补齐 `data_type == "string"` 类型判断、`math.isfinite(value)` 校验与可选 `step` 校验。
  - [ ] 模拟器维护固定容量（如 500 条）的 `requestId` 执行缓存，重复 `requestId` 直接返回上次结果。
- **验收标准**：传入 `NaN` 或非法类型被校验拦截；相同 `requestId` 重发两次不重复改动设备状态。

### R11. 补齐工程化配置、依赖选型与前端基础骨架
- **归属**：组员 1（后端部署与依赖）+ 组长（前端骨架）
- **涉及文件**：`backend/requirements.txt`、`docker-compose.yml`、`start.sh`、`.env.example`、`frontend/`
- **现状问题**：缺少 `.env.example`；鉴权密码哈希与 Token 库未明确；部署脚本未锁定单 worker；`frontend/` 尚未初始化构建与代理配置。
- **修复步骤**：
  - [ ] 仓库根目录新增 `.env.example`，列全 `DATABASE_URL`、`DEVICE_ADAPTER`、`SIMULATOR_BASE_URL`、`AUTH_SECRET`、`INTERNAL_API_TOKEN`、`CORS_ORIGINS`、`LLM_API_BASE`、`LLM_API_KEY`、`LLM_MODEL`。
  - [ ] 在 `backend/requirements.txt` 明确密码哈希与 JWT 依赖（或统一约定标准库 `hashlib.scrypt` + `hmac` 方案）。
  - [ ] 在 `start.sh` 与 `docker-compose.yml` 中显式以 `--workers 1` 启动后端，保护内存态锁、WS 连接与接管窗口。
  - [ ] 在 `frontend/` 初始化前端工程配置（`package.json`、开发服务器 `/api` 与 `/ws/state` 反向代理），明确 `frontend-library/` 3D 能力的组件化封装方式。
- **验收标准**：按 `.env.example` 复制 `.env` 后，一键脚本可拉起后端（8000）、模拟器（8001）与前端服务，联调链路畅通。

---

## 5. 按角色快速认领视图

- **组长**：`R01`（契约与平面图单一真相源）、`R08`（剥离家具仓储格式解析）、`R11`（前端工程骨架与开发代理）
- **组员 1**：`R01`（配合核对）、`R02`（`schema.sql` 级联/索引/PRAGMA）、`R03`（`gateway.py` 异常与 `dispatcher.py` 来源/接管）、`R04`（`main.py` `lifespan` 装配）、`R07`（CORS + WS 鉴权过滤）、`R10`（`validator.py`）、`R11`（`.env.example`、鉴权依赖与单 worker 启动脚本）
- **组员 2**：`R03`（`http_gateway.py` 客户端复用与异常翻译）、`R05`（`thermal_policy.py` 春秋分支与可配置阈值）、`R06`（`safety_guard.py` 语义判定与 TTL/用户绑定）、`R07`（`internal_routes.py` Token 校验）、`R09`（模拟器主动上报/调参/脏数据/物理演进）、`R10`（模拟器 `requestId` 幂等）
