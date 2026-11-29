# frontend/src 模块化重构说明（展示层 · 归属：组长）

原前端原型（3D 渲染内核、142/260/352㎡ 精装例房数据与液态玻璃 UI 参考）已整体归档至仓库根目录的 `frontend-library/` 作为素材库。本目录用于按模块从零规范组织展示层代码，彻底剥离所有业务规则（温控计算、关键词解析、假历史曲线）：

- `api/`：统一 HTTP 与 WebSocket 客户端（严格对齐 `docs/api-contract.md`）
- `stores/`：前端只读状态投影与本地缓存（以服务端为单一数据源）
- `pages/`：
  - `login/`（M3.1 登录与角色视图）
  - `workspace/`（主控台布局）
  - `scene-editor/`（M3.2 场景与阈值可视化配置页）
- `components/`：
  - `canvas/`（M1.1~M1.3 2D/3D 空间画布与平面图持久化适配）
  - `device-form/`（M2.1 配置驱动动态能力表单，禁止按设备类型写死分支）
  - `inventory/`（M2.2 物品资产筛选/CRUD/JSON&CSV 导入导出）
  - `monitor/`（M2.3 设备状态监控与真实历史曲线）
  - `strategy-panel/`（M3.3 E1 环境自适应看板、手动接管倒计时与 E3 自然语言抽屉）
