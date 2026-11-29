# AGENTS.md — 智能家居项目 AI 协作与编码约束（v2.1 均衡再分工版）

本项目为软件工程课程设计（3 人小组，全员使用 AI 辅助开发）。**任何 AI 助手在生成或修改代码前，必须严格遵守本文件及 `docs/api-contract.md` 的约定。**

- **功能范围**：必做 **F1～F5** + 选做 **E1（环境感知与自适应）** + **E3（自然语言控制与降级）**。（明确不做 E4 多轮智能管家，聚焦把 F1～F5 + E1 + E3 做深做扎实。）
- **模块体系**：严格遵循 **五层单向架构 → 10 个一级模块 → 27 个二级子模块**（其中 `M6.3` 由组员 1 与组员 2 分文件协同完成，完整清单见 `docs/00-小组分工与进度.md`）。

---

## 1. 模块目录锁（严禁越界修改）

为避免三人并行开发产生 Git 冲突，按角色锁定主修改目录与文件（**严禁多人同时修改同一业务文件**）：

- **组长（展示层 + 空间资产后端：`M1.1~M1.3`、`M2.1~M2.3`、`M3.1~M3.3`、`M4.2`、`M4.3`）**：
  - 主改目录：`frontend/`、`backend/storage/floorplan_repo.py`、`backend/storage/furniture_repo.py`、`backend/api/space_routes.py`、`sql/seed_demo.sql`、`sql/seed_empty.sql`、`docs/00-选题报告.md`、`docs/04-详细设计说明书.md`（统稿）、`docs/06-用户手册.md`、`docs/api-contract.md`。
  - UI 规范：所有前端新增页面与控件必须严格遵守 `docs/ui-style-guide.md`（简约克制浅色液态玻璃 UI，禁止米色底色或黑底霓虹）。
- **组员 1（后端核心底座：`M4.1`、`M5.1~M5.2`、`M6.1~M6.3(Mock)`、`M7.2`）**：
  - 主改目录：`backend/models/`、`backend/storage/auth_repo.py`、`backend/storage/device_type_repo.py`、`backend/storage/device_repo.py`、`backend/control/validator.py`、`backend/control/dispatcher.py`、`backend/control/gateway.py`、`backend/control/ws_manager.py`、`backend/api/auth_routes.py`、`backend/api/device_routes.py`、`backend/main.py`、`sql/schema.sql`、`docker-compose.yml`、`start.sh`、`docs/01-可行性报告.md`、`docs/03-概要设计说明书.md`。
- **组员 2（策略层 + 设备层 + 上报链路：`M6.3(HTTP)`、`M7.1`、`M8.1~M8.3`、`M9.1~M9.2`、`M10.1~M10.3`）**：
  - 主改目录：`backend/strategy/`、`backend/control/heartbeat.py`、`backend/control/http_gateway.py`、`backend/api/strategy_routes.py`、`backend/api/internal_routes.py`、`simulator/`、`tests/`、`docs/02-需求规格说明书.md`、`docs/05-测试报告.md`。
- **跨目录约定**：禁止在未通知团队的情况下修改他人目录或擅自更改 `docs/api-contract.md` 中的字段名与路径。

---

## 2. 强制五层单向架构（核心考核点）

依赖方向严格单向，**禁止反向依赖与跨层调用**：

```text
展示层 (frontend/src/)
   ↓
策略层 (backend/strategy/)      ← M8 动态场景与E1 / M9 E3自然语言
   ↓
控制层 (backend/control/)       ← M6 指令编排与网关 / M7 状态同步与WS
   ↓
设备层 (simulator/)             ← M10 独立设备与环境模拟器进程
```

- **数据层**（`backend/storage/` + `backend/models/`）通过 Repository 抽象接口被上述各层按需调用，数据层本身不含任何业务判断。
- **薄路由层**（`backend/api/`）仅做请求参数解析、Token 鉴权与响应包装，不写业务逻辑。
- **严禁事项**：
  1. 展示层不得包含 SQL 拼接、温控/自适应规则、关键词解析或硬编码设备控制表单（必须由 `/api/furniture-types` 的 `capabilities` 驱动）。
  2. 策略层只回答“该做什么”（F5 温控、E1 自适应与冲突仲裁、E3 意图解析），**不得直接写 SQL 或直接发 HTTP 请求给模拟器**，必须通过数据层仓储接口读配置、通过控制层下发指令。
  3. 控制层只回答“怎么可靠地做到”（元数据校验、并发锁、重试、超时、状态回写、WS 广播），**严禁把“夏天设 26℃”等业务规则写进控制层**。
  4. 设备层（模拟器）只回答“能不能做”（能力执行、物理环境演进、故障注入），**不感知房间归属和用户角色**。

---

## 3. 核心设计原则与反硬编码要求

1. **配置驱动（“类型—能力—状态”三层抽象）**：
   - 设备能力必须通过元数据配置描述（键名、标签、数据类型、取值范围、单位、是否可写）。
   - 新增一种设备类型时，只需注册能力配置与对应模拟器配置，**不得修改控制层与前端核心表单逻辑**。
2. **F5 动态温控策略（禁止写死固定温度）**：
   - 一键场景（回家/离家/睡眠等）不得写死固定目标温度（如硬编码 `26` 或 `27`）。
   - 必须结合季节（春/夏/秋/冬）、室内外温度与湿度计算目标温度并限制在舒适区间（夏季 `24~28℃`、冬季 `18~22℃`、春秋优先建议自然通风）。
   - 必须实现 **1℃ 滞回缓冲状态机**（开启与关闭阈值分离），防止临界温度附近反复启停。
   - 每次自动调节必须生成**可读的调节依据说明**返回前端展示，且场景动作与阈值必须持久化可配置（支持答辩现场即兴修改生效）。
3. **E1 环境自适应与手动接管**：
   - 明确多目标冲突仲裁优先级规则；用户通过控制层手动操作设备后，必须触发对应房间/设备的**手动接管让位窗口**（默认 30 分钟，支持随时手动恢复）。
4. **E3 自然语言双通道降级与安全护栏**：
   - 优先大模型解析为 `{room, device, capability, value}` 四元组；超时或断网时自动无感降级为本地关键词/正则匹配，并在响应中标注 `source: "llm" | "keyword_fallback"`。
   - 必须经过设备能力白名单校验；全屋关闭/总断电等高危操作必须返回 `require_confirmation: true` 二次确认。
5. **控制层与设备层解耦（`DeviceGateway` 适配器模式）**：
   - 控制层必须通过抽象接口 `DeviceGateway` 调用设备层；同时提供 `MockDeviceGateway`（开发联调与单测用）与 `HttpSimulatorGateway`（对接独立模拟器服务），通过环境变量 `DEVICE_ADAPTER` 切换。
6. **单一数据源与安全规范**：
   - 设备与平面图状态以服务端数据库为准，前端只做视图投影与临时缓存。
   - 严禁在代码中硬编码数据库密码、Token 密钥或大模型 API Key，统一从 `.env` 读取；禁止提交 `.env`、`*.db`、`__pycache__/`、`node_modules/`。

---

## 4. 契约先行与 Git 协作规范

- **严格对齐接口**：前后端、后端与模拟器之间的所有 REST API、WebSocket 事件及字段名，**必须 100% 遵守 `docs/api-contract.md`**。
- **Git 规范**：禁止直接向 `main` 推送；开发必须在 `feature/<模块编号-简述>` 分支进行（如 `feature/m4-storage`、`feature/m8-strategy`）；提交信息使用 `feat:` / `fix:` / `docs:` / `refactor:` / `test:` 前缀；每周日固定开展三人轮转 PR 互审并在 `docs/reviews/` 留档。
