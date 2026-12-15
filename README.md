# Smart Home System（智能家居与居家用电安全管理系统）

软件工程课程设计项目——面向单个家庭的智能家居 Web 系统，走通 **建图 — 布家具 — 直接控电器与看参数 — 历史曲线 — 一键场景** 主线，并聚焦 **居家用电安全管理（防多台大功率电器并发过载与错峰启动）** 与 **E1（环境感知与自适应）**。

- **仓库地址**：`https://github.com/bokezzz/smart-home`
- **架构约束**：严格单向五层架构 `展示层 → 策略层 → 控制层 → 设备层`（各层通过 Repository 接口访问 `数据层`），细分为 **10 个一级模块 / 25 个二级子模块**，严禁反向依赖与跨层调用。
- **开发必读**：编写任何代码前，请先阅读 [AGENTS.md](AGENTS.md)、[docs/00-小组分工与进度.md](docs/00-小组分工与进度.md) 与 [docs/api-contract.md](docs/api-contract.md)。
- **接口契约**：REST / WebSocket / 模拟器内部协议统一见 [docs/api-contract.md](docs/api-contract.md)；应用入口为 `backend/main.py`（`uvicorn backend.main:app`，端口 `8000`）。

---

## 1. 快速开始

环境要求：Python 3.10+（本项目验证于 Python 3.15）、Node.js 18+（前端开发/构建）；可选 Docker。

```powershell
# Windows：自动创建 .venv、安装依赖并启动后端(8000)+模拟器(8001)+前端(5173)
powershell -ExecutionPolicy Bypass -File .\start.ps1
# 空白环境从零建图：.\start.ps1 -Empty
# 重置本地数据库：.\start.ps1 -Reset
```

```bash
# Linux / macOS / Git Bash
bash start.sh            # 默认完整演示数据
bash start.sh --empty   # 空白环境
bash start.sh --reset   # 重置本地数据库后再启动

# 容器编排（backend / simulator / frontend 三服务）
docker compose up --build
```

- 打开前端 http://localhost:5173，默认账号 `home`，口令 `home123`（种子数据，演示用）；
- 后端健康检查：http://localhost:8000/api/health；模拟器健康检查：http://localhost:8001/sim/health；
- 首次启动按 `SEED_MODE` 在空库装载 `sql/seed_demo.sql`（演示住宅）或 `sql/seed_empty.sql`（空白环境），启动脚本默认 `demo`；
- 环境变量参考 [.env.example](.env.example)（复制为 `.env` 后按需修改，`.env` 不入仓）；
- SQLite 数据库自动生成在仓库根目录 `smart_home.db`（`*.db*` 已忽略，不提交）；
- 鉴权：登录接口返回 Bearer Token，业务请求携带 `Authorization: Bearer <token>`；前端 WebSocket `/ws/state` 自动附带 `?token=<token>`。

### 测试与构建

```powershell
# 后端全量测试（当前 78 例）
.venv\Scripts\python.exe -m pytest tests -q -p no:cacheprovider

# 前端构建与几何单测
npm --prefix frontend install
npm --prefix frontend run build
node --test frontend\tests\geometryProjector.test.mjs
```

---

## 2. 仓库结构与五层模块映射

```text
smart-home/
├── frontend/               # 【展示层 · 组长】M1~M3（3D/2D双视口画布、液态玻璃Dock与抽屉、直接控电器、用电安全看板）
│   └── src/                # 模块化业务代码（api / hooks / pages / components/canvas/renderer3d）
├── frontend-library/       # 【3D渲染底座与样板库】NeonPlan 3D 编译产物（由 Vite 插件按需挂载）与 142/260/352㎡ 样板户型
├── backend/                # 【后端服务 · FastAPI】按架构层严格分包
│   ├── api/                # 薄路由层（space_routes 组长 / auth+device_routes 组员1 / strategy+internal_routes 组员2）
│   ├── strategy/           # 【策略层 · 组员2】M8 动态温控与E1自适应 / M9 居家用电安全与防并发过载
│   ├── control/            # 【控制层 · 组员1+组员2】M6.1~6.3(Mock)/M7.2 组员1；M6.3(HTTP)/M7.1 组员2
│   │   └── execution_service.py # M6 跨设备并发准入、幂等、超时核对与状态回写协调
│   ├── storage/            # 【数据层 · 组员1+组长】M4.1/M5/database 组员1；M4.2/M4.3 空间与家具仓储 组长
│   ├── models/             # 【数据层 · 组员1】Pydantic 契约数据模型
│   ├── config.py           # 环境变量配置（禁止硬编码密钥）
│   └── main.py             # 应用入口、lifespan 单例装配与依赖注入
├── simulator/              # 【设备层 · 组员2】M10 独立设备、实时功耗与环境模拟器（含故障注入，端口 8001）
├── sql/                    # 【数据层 · 组员1+组长】schema.sql（组员1）+ seed_demo/seed_empty.sql（组长）
├── tests/                  # 【测试 · 组员2】单元测试、用电安全过载测试、故障注入与接口测试
├── docs/                   # 【全员共享】00~06 课程设计文档 + api-contract.md + reviews/
├── docker/                 # 后端/模拟器/前端三服务 Dockerfile
├── docker-compose.yml      # 容器编排配置
├── start.sh / start.ps1    # 本机一键启动脚本（Linux/macOS 与 Windows）
├── .env.example            # 环境变量示例
└── README.md
```

---

## 3. 团队分工（3 人小组 · 25 个二级子模块）

完整子模块清单见 [docs/00-小组分工与进度.md](docs/00-小组分工与进度.md)。

- **组长（展示层 + 空间资产后端 + 集成统筹）**：负责前端 `M1~M3`（2D/3D 画布、直接控电器与实时参数面板、用电安全负荷看板）、后端空间资产 `M4.2/M4.3` 与演示/空白两套 SQL；主笔/统稿 `00-选题报告.md`、`04-详细设计说明书.md`、`06-用户手册.md`。
- **组员 1（后端核心底座 + 部署）**：负责 `M4.1` 单口令登录、`M5.1~M5.2` 三层设备模型与日志、`M6.1~M6.3(Mock)` 指令编排、`M7.2` 状态回写与 WS 广播，以及 `sql/schema.sql`、`docker-compose.yml`、`start.sh`；主笔/统稿 `01-可行性报告.md`、`03-概要设计说明书.md`。
- **组员 2（策略层 + 设备层 + 上报链路 + 测试）**：负责 `M6.3(HTTP)`、`M7.1` 上报清洗与离线心跳、`M8.1~M8.3` 动态温控与 E1 自适应、`M9.1` 居家用电安全与防并发过载引擎、`M10.1~M10.3` 独立模拟器与实时功耗/故障注入，以及 `tests/`；主笔/统稿 `02-需求规格说明书.md`、`05-测试报告.md`。

---

## 4. 开源致谢

- 2D 平面图编辑与 3D 空间渲染素材底座基于开源项目 [NeonPlan 3D (`Mastershort/neonplan3d`)](https://github.com/Mastershort/neonplan3d)（MIT License, Copyright (c) 2026 Mastershort）进行汉化、裁剪与二次开发；前端模块化工作台、后端五层服务、设备模拟器与 F5/E1/用电安全策略均为本组自主研发。
