# frontend/src 展示层模块化架构说明（v3.0 · 归属：组长）

展示层采用 **React 19 + Vite** 构建，严格遵循五层单向架构（所有平面图、房间、家具与电器状态均以 FastAPI 后端 SQLite 为单一数据源，前端不含任何温控、冲突仲裁或过载判定逻辑），并通过五子模块防腐适配层接入 `frontend-library/` 中的 **NeonPlan 3D** 底座，实现 **3D 实景房屋与内置“空间布局” 2D 编辑器一体化同源联动**。

## 目录与子模块映射

```text
frontend/src/
├── api/                                # 统一通信出口（对齐 docs/api-contract.md）
│   ├── endpoints.js                    # REST 与 WebSocket 端点常量
│   ├── client.js                       # HTTP 请求封装与 WS 指数退避重连
│   └── fallbackTypes.js                # 与 seed_*.sql 对齐的只读兜底类型目录
├── hooks/
│   └── useFloorplanEditor.js           # 【M1.3 持久化同步编排】将“空间布局”编辑器的房间/门窗/增删改家具差异同步落库
├── pages/
│   ├── workspace/WorkspacePage.jsx     # 沉浸式液态玻璃主控台（顶部悬浮负荷条 + 3D/空间布局视口 + 底部 Dock + 右侧滑出抽屉）
│   ├── login/LoginModal.jsx            # 【M3.1】单家庭主控口令登录弹窗
│   └── scene-editor/SceneAndPowerModal.jsx # 【M3.2】一键场景动作与用电安全阈值在线配置弹窗
├── components/
│   ├── canvas/
│   │   └── renderer3d/                 # 【M1.1 空间布局适配 & M1.2 3D 渲染与状态投影子包】
│   │       ├── modelCatalog.js         # 1. 模型、实体域与地板材质静态配置表（支持保留细分 3D 外观与未知新类型自动兜底）
│   │       ├── geometryProjector.js    # 2. 空间几何与布局编辑双向投影器（纯函数：坐标映射、门窗推导、编辑保存差异计算）
│   │       ├── stateProjector.js       # 3. 设备与环境状态双向投影器（纯函数：灯光/空调/窗帘/室温 ↔ 3D 状态与点击反查）
│   │       ├── hassHostAdapter.js      # 4. 第三方引擎防腐宿主（按需懒加载、隔离 callWS/callService、提供 focusEntity 镜头定位）
│   │       └── NeonPlan3DView.jsx      # 5. React 视口薄容器（挂载立体房屋与内置空间布局编辑器、切换纸板/日光/写实风格）
│   ├── device-form/
│   │   └── DeviceControlPanel.jsx      # 【M2.1】配置驱动动态能力控制表单、实时功率与过载告警展示
│   ├── inventory/
│   │   └── InventoryModal.jsx          # 【M2.2】卡片工作台（行内开关/滑块、展开曲线、3D 镜头定位）+ 表格编辑与 JSON/CSV 导入导出
│   ├── monitor/
│   │   └── DeviceHistoryChart.jsx      # 【M2.3】设备状态与实时功率历史趋势曲线
│   └── strategy-panel/
│       ├── PowerSafetyBar.jsx          # 【M3.3】全屋总闸与分回路实时用电负荷条
│       └── AdaptivePanel.jsx           # 【M3.3】E1 房间环境读数与手动接管倒计时/恢复面板
└── styles/
    └── glass.css                       # 简约克制浅色液态玻璃样式系统（遵循 docs/ui-style-guide.md）
```

## 关键架构约束

1. **零重复静态挂载**：`vite.config.js` 通过 `neonplanAssetsPlugin` 在开发期直接映射 `../frontend-library/custom_components/neonplan3d/frontend/` 并在生产构建时复制至 `dist/neonplan3d/`，仓库内不重复存放编译产物。
2. **第三方协议严格隔离**：所有 NeonPlan 3D 特有的坐标与宿主协议均封装在 `components/canvas/renderer3d/` 内部，严禁泄露至 `WorkspacePage`、控制表单或后端契约。
3. **单一建图入口与单一数据源**：统一使用视口自带的「空间布局」2D 编辑器完成房间绘制、门窗开设、家具拖放与旋转，保存时经由 `diffNeonBuildingChanges` + `useFloorplanEditor` 增量同步至后端 `floorplans`、`rooms`、`furniture` 与 `devices` 表。
