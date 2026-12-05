# AGENTS.md — 智能家居项目 AI 协作与编码约束（v3.0 用电安全聚焦版）

本项目为软件工程课程设计（3 人小组，全员使用 AI 辅助开发）。**任何 AI 助手在生成或修改代码前，必须严格遵守本文件及 `docs/api-contract.md` 的约定。**

- **功能范围**：必做 **F1～F5** + 核心特色 **居家用电安全管理（防多台大功率电器并发启动过载、分回路功率限额、场景自动错峰启动）** + **E1（环境感知与自适应）** + 简洁单家庭口令登录。（**明确不做** E3 语音/自然语言控制、E4 多轮管家、老人/小孩/访客多角色权限。）
- **UI 原则**：直观、简洁、实用——用户点选任意电器即可**直接控制开关/滑块/模式**，并**直接查看实时功率（W）、回路、温湿度与运行状态参数**，顶部/侧边清晰展示全屋用电负荷与过载提示。
- **模块体系**：严格遵循 **五层单向架构 → 10 个一级模块 → 25 个二级子模块**（完整清单见 `docs/00-小组分工与进度.md`）。

---

## 1. 模块目录锁（严禁越界修改）

为避免三人并行开发产生 Git 冲突，按角色锁定主修改目录与文件（**严禁多人同时修改同一业务文件**）：

- **组长（展示层 + 空间资产后端：`M1~M3`、`M4.2`、`M4.3`）**：
  - 主改目录：`frontend/`、`backend/storage/floorplan_repo.py`、`backend/storage/furniture_repo.py`、`backend/api/space_routes.py`、`sql/seed_demo.sql`、`sql/seed_empty.sql`、`docs/00-选题报告.md`、`docs/04-详细设计说明书.md`（统稿）、`docs/06-用户手册.md`、`docs/api-contract.md`。
  - UI 规范：遵守 `docs/ui-style-guide.md`（简约克制浅色液态玻璃 UI，禁止米色底色或黑底霓虹）。
- **组员 1（后端核心底座：`M4.1`、`M5.1~M5.2`、`M6.1~M6.3(Mock)`、`M7.2`）**：
  - 主改目录：`backend/models/`、`backend/storage/database.py`、`backend/storage/auth_repo.py`、`backend/storage/device_type_repo.py`、`backend/storage/device_repo.py`、`backend/control/validator.py`、`backend/control/dispatcher.py`、`backend/control/gateway.py`、`backend/control/ws_manager.py`、`backend/api/auth_routes.py`、`backend/api/device_routes.py`、`backend/main.py`、`sql/schema.sql`、`docker-compose.yml`、`start.sh`、`docs/01-可行性报告.md`、`docs/03-概要设计说明书.md`。
- **组员 2（策略层 + 设备层 + 上报链路：`M6.3(HTTP)`、`M7.1`、`M8.1~M8.3`、`M9.1`、`M10.1~M10.3`）**：
  - 主改目录：`backend/strategy/`、`backend/control/heartbeat.py`、`backend/control/http_gateway.py`、`backend/api/strategy_routes.py`、`backend/api/internal_routes.py`、`simulator/`、`tests/`、`docs/02-需求规格说明书.md`、`docs/05-测试报告.md`。

---

## 2. 强制五层单向架构（核心考核点）

依赖方向严格单向，**禁止反向依赖与跨层调用**：

```text
展示层 (frontend/src/)
   ↓
策略层 (backend/strategy/)      ← M8 动态场景与E1 / M9 用电安全与防并发过载
   ↓
控制层 (backend/control/)       ← M6 指令编排与网关 / M7 状态同步与WS
   ↓
设备层 (simulator/)             ← M10 独立设备、功耗与环境模拟器进程
```

- **数据层**（`backend/storage/` + `backend/models/`）通过 Repository 抽象接口被上述各层按需调用，数据层本身不含任何业务判断。
- **薄路由层**（`backend/api/`）仅做请求参数解析、Token 鉴权与响应包装，不写业务逻辑。
- **严禁事项**：
  1. 展示层不得包含 SQL 拼接、温控/过载计算规则或硬编码设备控制表单（必须由 `/api/furniture-types` 的 `capabilities` 驱动）。
  2. 策略层只回答“该做什么”（F5 温控、E1 自适应、M9 用电安全过载判定与错峰编排），**不得直接写 SQL 或直接发 HTTP 请求给模拟器**。
  3. 控制层只回答“怎么可靠地做到”（元数据校验、并发锁、重试、超时、状态回写、WS 广播），**严禁把“夏天设 26℃”或“厨房上限 4000W”等业务规则写死在控制层**。
  4. 设备层（模拟器）只回答“能不能做”（能力执行、实时功耗模拟、物理环境演进、故障注入），**不感知房间归属和用户身份**。

---

## 3. 核心设计原则与反硬编码要求

1. **配置驱动（“类型—功率与能力—状态”三层抽象）**：
   - 设备能力与额定功率必须通过元数据配置描述；新增一种电器类型时，只需注册配置与模拟器参数，**不得修改控制层与前端核心表单逻辑**。
2. **居家用电安全与防大功率并发过载（M9 核心特色）**：
   - 总功率上限、分回路功率上限（如 `kitchen`/`ac`/`general`）、大功率阈值、最大并发台数与错峰间隔必须持久化可配置（`power_safety_configs`），支持答辩现场即兴调低上限触发拦截演示。
   - 任何大功率电器开机前必须过 `PowerSafetyGuard.check_startup`；一键场景中的多台大功率电器必须经 `plan_staggered_actions` 自动错峰延时启动。
3. **F5 动态温控策略（禁止写死固定温度）**：
   - 结合季节、室内外温湿度动态计算目标温度（夏季 `24~28℃`、冬季 `18~22℃`、春秋优先建议自然通风），配合 **1℃ 滞回缓冲**并输出可读调节依据。
4. **控制层与设备层解耦（`DeviceGateway` 适配器模式）**：
   - 提供 `MockDeviceGateway`（`gateway.py`）与 `HttpSimulatorGateway`（`http_gateway.py`），通过环境变量 `DEVICE_ADAPTER` 切换。
5. **单一数据源与安全规范**：
   - 建筑结构存 `floorplans.data_json`，房间与家具坐标以 `rooms`/`furniture` 表为准；设备状态以服务端数据库为准。
   - 严禁硬编码密码或密钥，统一从 `.env` 读取；禁止提交 `.env`、`*.db`、`__pycache__/`、`node_modules/`。
