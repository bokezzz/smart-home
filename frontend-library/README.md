# frontend-library（前端历史原型与素材库）

本目录完整归档了前期调研与原型阶段的前端资产，**仅供新模块化前端（`frontend/src/`）按需抽取素材与参考，不再直接作为主工程迭代**。

## 目录内容与可复用资产

| 目录 / 文件 | 可复用资产说明 | 对应新模块 |
| :--- | :--- | :--- |
| `frontend/` | NeonPlan 3D 汉化裁剪版源码（`Lit 3 + TypeScript + Three.js`，含 `zh.json` 与 2D/3D 编辑器内核） | M1.1 / M1.2 |
| `custom_components/neonplan3d/frontend/` | NeonPlan 3D 编译产物、字体与语言包 | M1.1 / M1.2 |
| `preview/apartment-140.js` | 142㎡ 四室两厅大平层户型与设备演示数据（可用于生成 `sql/seed_demo.sql`） | M4.3 / M1.3 |
| `preview/sample-homes.js` | 260㎡ 平层与 352㎡ 双层别墅户型演示数据 | 演示扩展素材 |
| `preview/smart-home-ui.js` | 浅色液态玻璃 UI 样式、悬浮面板与交互参考（注意：其中的 Mock 业务规则不可照搬到新前端） | M2 / M3 UI 参考 |
| `preview/smart-home-adapter.js` | 旧版 HTTP/WS 适配思路参考（新前端已统一收口至 `frontend/src/api/`） | `frontend/src/api/` |
| `preview/index.html` | 原型独立预览入口（内部相对路径保持不变，在 `frontend-library/` 下起静态服务即可打开参考） | — |
| `LICENSE` | NeonPlan 3D 开源协议（MIT License） | 开源合规 |

## 使用规范

1. 从本目录抽取样式、3D 组件或例房数据时，**禁止把本地 Mock 温控规则、关键词解析或硬编码设备分支带入 `frontend/src/`**。
2. 新前端业务代码一律在 `frontend/src/` 下按 `M1～M3` 子模块开发。
