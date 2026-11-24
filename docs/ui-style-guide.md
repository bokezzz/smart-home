# 简约克制·浅色液态玻璃卡片 UI 设计规范

> **适用范围**：所有 Web 悬浮面板、控制栏、弹窗、侧边抽屉与交互控件（登录页、物品管理、配置表单、历史曲线看板、一键场景、智能管家抽屉等）。
> **核心基调**：**简约、克制、通透、无彩色灰度层级——浅色半透明液态玻璃（Restrained Light Liquid Glass）。**

---

## 1. 六条核心设计原则

1. **通透磨砂，而非死白或黑底**
   - 卡片基底使用 `rgba(255, 255, 255, 0.58 ~ 0.64)`，配合 `backdrop-filter: saturate(180%) blur(22px)`，呈现柔和、清透的光学折射层次。
2. **极细镜面高光边 + 超轻环境微影**
   - 外边框使用 `1px solid rgba(255, 255, 255, 0.72 ~ 0.78)` 模拟玻璃边缘反光；
   - 顶部内阴影使用 `inset 0 1px 0 rgba(255, 255, 255, 0.90)` 勾勒 1px 液态镜面高光；
   - 外部投影采用轻盈双层环境影，克制不发黑。
3. **纯净无彩色灰度层级**
   - 页面与画布底色采用纯净冷白灰（`#f5f5f7` / `#eef0f4 → #dce0e8`）；
   - 文字仅使用深石墨黑 `#1d1d1f` 与中性灰 `#5e5e63 / #6e6e73`；
   - 彩色严格克制，**仅用于语义状态**（正常/成功 `#16a34a`、警告/提醒 `#d97706`、错误/危险 `#d93025`）。
4. **激活态轻盈不压黑**
   - 选中的导航项、选项卡或胶囊按钮使用 **亮白高光胶囊**（`rgba(255, 255, 255, 0.92)` + `#1d1d1f` 加粗文字 + 轻阴影），保持整体轻盈通透。
5. **统一大卡片 + 发丝分隔**
   - 同一面板内的多项内容放在 **单张统一玻璃卡片内，以 `1px solid rgba(0, 0, 0, 0.08)` 发丝线分隔**，避免碎片化嵌套小卡片。
6. **排版细节与克制动效**
   - 标题采用微负字距 `letter-spacing: -0.02em`；所有动态数值必须启用 `font-variant-numeric: tabular-nums`（等宽防抖动）；
   - 按钮点击采用轻柔微缩反馈 `active { transform: scale(0.97) }`，并兼容 `prefers-reduced-motion: reduce`。

---

## 2. 禁止事项

- ❌ 禁止使用发黄的米色/奶油底色；
- ❌ 禁止出现厚重黑底白字大色块或高饱和荧光发光边框；
- ❌ 禁止为装饰目的堆砌彩色渐变背景或多余图标。

---

## 3. CSS Design Tokens

```css
:root {
  /* 画布基底（纯净冷白灰） */
  --glass-canvas-bg: #f5f5f7;

  /* 液态玻璃表面 */
  --glass-bg: rgba(255, 255, 255, 0.60);
  --glass-bg-strong: rgba(255, 255, 255, 0.72);
  --glass-pill-active: rgba(255, 255, 255, 0.92);
  --glass-blur: saturate(180%) blur(22px);
  --glass-border: rgba(255, 255, 255, 0.75);
  --glass-specular: inset 0 1px 0 rgba(255, 255, 255, 0.90), inset 0 -0.5px 0 rgba(0, 0, 0, 0.04);

  /* 分隔线与投影 */
  --glass-divider: rgba(0, 0, 0, 0.08);
  --glass-shadow-card: 0 8px 28px rgba(0, 0, 0, 0.08), 0 1px 3px rgba(0, 0, 0, 0.04);
  --glass-shadow-pill: 0 2px 10px rgba(0, 0, 0, 0.08);

  /* 文字与语义色 */
  --glass-text-primary: #1d1d1f;
  --glass-text-secondary: #5e5e63;
  --glass-text-muted: #6e6e73;
  --glass-status-ok: #16a34a;
  --glass-status-warn: #d97706;
  --glass-status-danger: #d93025;

  /* 圆角层级 */
  --glass-radius-modal: 22px;   /* 弹窗 / 侧边大抽屉 */
  --glass-radius-card: 16px;    /* 悬浮信息卡片 */
  --glass-radius-control: 10px; /* 输入框 / 下拉 / 次级按钮 */
  --glass-radius-pill: 999px;   /* 导航胶囊 / 开关 / 标签 */

  /* 字体与缓动 */
  --glass-font: -apple-system, BlinkMacSystemFont, "SF Pro Text", "PingFang SC", "Helvetica Neue", system-ui, sans-serif;
  --glass-ease: cubic-bezier(0.22, 1, 0.36, 1);
}
```

---

## 4. 核心组件 CSS 模板

### 4.1 液态玻璃弹窗 / 侧边抽屉卡片
```css
.glass-card {
  background: var(--glass-bg);
  -webkit-backdrop-filter: var(--glass-blur);
  backdrop-filter: var(--glass-blur);
  border: 1px solid var(--glass-border);
  border-radius: var(--glass-radius-modal);
  box-shadow: var(--glass-specular), var(--glass-shadow-card);
  color: var(--glass-text-primary);
  font-family: var(--glass-font);
  font-variant-numeric: tabular-nums;
}

.glass-card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px 18px 12px;
  border-bottom: 1px solid var(--glass-divider);
  font-size: 16px;
  font-weight: 600;
  letter-spacing: -0.02em;
}
```

### 4.2 悬浮分段器与亮白激活胶囊
```css
.glass-segmented {
  display: inline-flex;
  padding: 3px;
  gap: 2px;
  border-radius: var(--glass-radius-pill);
  background: rgba(255, 255, 255, 0.54);
  -webkit-backdrop-filter: var(--glass-blur);
  backdrop-filter: var(--glass-blur);
  border: 1px solid var(--glass-border);
  box-shadow: var(--glass-specular), var(--glass-shadow-card);
}

.glass-segmented button {
  border: 0;
  background: transparent;
  color: var(--glass-text-muted);
  font: 500 13px var(--glass-font);
  padding: 6px 14px;
  border-radius: var(--glass-radius-pill);
  cursor: pointer;
  transition: background-color 180ms var(--glass-ease), color 180ms ease, transform 140ms var(--glass-ease);
}

.glass-segmented button[aria-pressed="true"] {
  background: var(--glass-pill-active);
  color: var(--glass-text-primary);
  font-weight: 600;
  box-shadow: var(--glass-shadow-pill), inset 0 1px 0 #ffffff;
}

.glass-segmented button:active {
  transform: scale(0.97);
}
```

### 4.3 发丝分隔列表与玻璃输入控件
```css
.glass-list-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 11px 16px;
  border-bottom: 1px solid var(--glass-divider);
}
.glass-list-row:last-child {
  border-bottom: 0;
}

.glass-input {
  width: 100%;
  padding: 8px 12px;
  border-radius: var(--glass-radius-control);
  border: 1px solid rgba(0, 0, 0, 0.12);
  background: rgba(255, 255, 255, 0.65);
  color: var(--glass-text-primary);
  font: 400 14px var(--glass-font);
  outline: none;
}
.glass-input:focus {
  border-color: rgba(29, 29, 31, 0.45);
  background: rgba(255, 255, 255, 0.88);
}

@media (prefers-reduced-motion: reduce) {
  .glass-segmented button {
    transition: none;
  }
  .glass-segmented button:active {
    transform: none;
  }
}
```
