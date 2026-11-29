# Smart Home System（智能家居系统设计与实现）

软件工程课程设计项目——面向单个家庭的智能家居 Web 系统，走通 **建图 — 布家具 — 控制 — 看状态 — 触发场景** 主线，并深入实现 **E1（房间环境感知与自适应）** 与 **E3（自然语言控制与降级）**。

- **仓库地址**：`https://github.com/bokezzz/smart-home`
- **架构约束**：严格单向五层架构 `展示层 → 策略层 → 控制层 → 设备层`（各层通过 Repository 接口访问 `数据层`），细分为 **10 个一级模块 / 27 个二级子模块**，严禁反向依赖与跨层调用。
- **开发必读**：编写任何代码前，请先阅读 [AGENTS.md](AGENTS.md)、[docs/00-小组分工与进度.md](docs/00-小组分工与进度.md) 与 [docs/api-contract.md](docs/api-contract.md)。

---

## 1. 仓库结构与五层模块映射

```text
smart-home/
├── frontend/               # 【展示层 · 组长】M1~M3（2D/3D画布、配置驱动设备工作台、场景/E1/E3面板）
│   └── src/                # 模块化业务代码（api / stores / pages / components）
├── frontend-library/       # 【前端素材库】归档的前期原型（NeonPlan 3D 源码、142/260/352㎡例房、液态玻璃 UI 参考）
├── backend/                # 【后端服务 · FastAPI】按架构层严格分包
│   ├── api/                # 薄路由层（space_routes 组长 / auth+device_routes 组员1 / strategy+internal_routes 组员2）
│   ├── strategy/           # 【策略层 · 组员2】M8 动态温控与E1自适应 / M9 E3自然语言与安全护栏
│   ├── control/            # 【控制层 · 组员1+组员2】M6.1~6.3(Mock)/M7.2 组员1；M6.3(HTTP)/M7.1 组员2
│   ├── storage/            # 【数据层 · 组员1+组长】M4.1/M5 组员1；M4.2/M4.3 空间与家具仓储 组长
│   ├── models/             # 【数据层 · 组员1】ORM 与 Pydantic 数据模型
│   ├── config.py           # 环境变量配置（禁止硬编码密钥）
│   └── main.py             # 应用入口与依赖组装
├── simulator/              # 【设备层 · 组员2】M10 独立设备与环境模拟器（含故障注入，端口 8001）
├── sql/                    # 【数据层 · 组员1+组长】schema.sql（组员1）+ seed_demo/seed_empty.sql（组长）
├── tests/                  # 【测试 · 组员2】单元测试、接口集成测试、故障注入测试
├── docs/                   # 【全员共享】00~06 课程设计文档 + api-contract.md + reviews/
├── docker-compose.yml      # 容器编排配置
├── start.sh                # 本机一键启动脚本
└── README.md
```

---

## 2. 团队分工（3 人小组 · 27 个二级子模块）

完整子模块清单与周进度见 [docs/00-小组分工与进度.md](docs/00-小组分工与进度.md)。

- **组长（展示层 + 空间资产后端 + 集成统筹）**：负责前端 `M1.1~M1.3`、`M2.1~M2.3`、`M3.1~M3.3`，后端空间资产 `M4.2/M4.3` 与演示/空白两套 SQL；主笔/统稿 `00-选题报告.md`、`04-详细设计说明书.md`、`06-用户手册.md`、演示视频与答辩 PPT 统筹。
- **组员 1（后端核心底座 + 部署）**：负责 `M4.1` 鉴权、`M5.1~M5.2` 三层设备模型与日志、`M6.1~M6.3(Mock)` 指令编排、`M7.2` 状态回写与 WS 广播，以及 `sql/schema.sql`、`docker-compose.yml`、`start.sh`；主笔/统稿 `01-可行性报告.md`、`03-概要设计说明书.md`。
- **组员 2（策略层 + 设备层 + 上报链路 + 测试）**：负责 `M6.3(HTTP)`、`M7.1` 上报清洗与离线心跳、`M8.1~M8.3` 动态温控与 E1 自适应、`M9.1~M9.2` E3 自然语言与安全护栏、`M10.1~M10.3` 独立模拟器与故障注入，以及 `tests/`；主笔/统稿 `02-需求规格说明书.md`、`05-测试报告.md`。

---

## 3. Git 协作与开发红线

1. **分支开发**：禁止直接向 `main` 推送，按子模块切分支（如 `feature/m4-storage`、`feature/m8-strategy`、`feature/m2-dynamic-ui`），提交前缀统一用 `feat:` / `fix:` / `docs:` / `refactor:` / `test:`。
2. **每周互评**：每周日晚开展三人轮转 PR 互审（组长 → 组员 1 → 组员 2 → 组长），记录存入 `docs/reviews/`。
3. **四条红线**：严禁跨层/反向依赖；严禁在前端或控制层硬编码设备分支与固定温度；严禁提交 `.env`、`*.db`、`__pycache__/`、`node_modules/`；接口变更必须先同步 `docs/api-contract.md`。

---

## 4. 开源致谢

- 2D 平面图编辑与 3D 空间渲染底座基于开源项目 [NeonPlan 3D (`Mastershort/neonplan3d`)](https://github.com/Mastershort/neonplan3d)（MIT License, Copyright (c) 2026 Mastershort）进行汉化、裁剪与二次开发；前端模块化工作台、后端五层服务、设备模拟器与 F5/E1/E3 策略均为本组自主研发。
