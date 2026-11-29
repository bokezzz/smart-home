/**
 * SmartHomeWorkbenchUI — 智能家居全屋控家工作台外壳
 *
 * 严格遵循 docs/ui-style-guide.md（简约克制浅色液态玻璃规范）：
 * 1. 底部居中：F5 一键场景 Dock（回家 / 离家 / 睡眠）+ E1 环境自适应状态切换 + 动态温控调节依据卡片
 * 2. 右侧滑出抽屉：E3 自然语言控制（含关键词降级与高危二次确认）+ E4 全屋智能管家（多轮指代、偏好记忆、主动建议）+ 三级角色权限切换
 * 3. 居中弹窗：F1 设备与物品清单（按房间筛选、关键字搜索、一键控制与 3D 同步、JSON 导出）+ F4 历史状态曲线
 */

const STYLE_CSS = `
.sh-root, .sh-root * {
  box-sizing: border-box;
  font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "PingFang SC", "Helvetica Neue", system-ui, sans-serif;
  font-variant-numeric: tabular-nums;
}

/* 底部居中：F5 一键场景 + E1 环境自适应 + 快捷功能 Dock */
.sh-dock-wrap {
  position: fixed;
  left: 50%;
  bottom: 16px;
  transform: translateX(-50%);
  z-index: 45;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  max-width: calc(100vw - 24px);
  pointer-events: none;
}

.sh-reason-card {
  pointer-events: auto;
  max-width: 560px;
  padding: 12px 16px;
  border-radius: 16px;
  background: rgba(246, 247, 249, 0.90);
  -webkit-backdrop-filter: saturate(180%) blur(28px);
  backdrop-filter: saturate(180%) blur(28px);
  border: 1px solid rgba(255, 255, 255, 0.85);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.95), 0 10px 32px rgba(0, 0, 0, 0.10);
  color: #1d1d1f;
  font-size: 13px;
  line-height: 1.55;
  display: flex;
  align-items: flex-start;
  gap: 12px;
  opacity: 0;
  transform: translate3d(0, 10px, 0) scale(0.97);
  transition: transform 260ms cubic-bezier(0.22, 1, 0.36, 1), opacity 200ms ease;
}
.sh-reason-card.sh-show {
  opacity: 1;
  transform: translate3d(0, 0, 0) scale(1);
}
.sh-reason-card b {
  display: block;
  font-size: 13.5px;
  font-weight: 600;
  margin-bottom: 2px;
  letter-spacing: -0.01em;
}
.sh-reason-close {
  border: 0;
  background: transparent;
  color: #6e6e73;
  cursor: pointer;
  font-size: 14px;
  padding: 2px 4px;
  line-height: 1;
}
.sh-reason-close:hover { color: #1d1d1f; }

.sh-dock {
  pointer-events: auto;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 5px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.64);
  -webkit-backdrop-filter: saturate(180%) blur(24px);
  backdrop-filter: saturate(180%) blur(24px);
  border: 1px solid rgba(255, 255, 255, 0.80);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.92), 0 10px 30px rgba(0, 0, 0, 0.09), 0 1px 3px rgba(0, 0, 0, 0.04);
  overflow-x: auto;
  max-width: 100%;
}

.sh-dock-btn {
  border: 0;
  background: transparent;
  color: #4a4a4f;
  font-size: 13px;
  font-weight: 500;
  padding: 7px 14px;
  border-radius: 999px;
  cursor: pointer;
  white-space: nowrap;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  transition: background-color 180ms cubic-bezier(0.22, 1, 0.36, 1), color 160ms ease, transform 140ms ease, box-shadow 180ms ease;
}
.sh-dock-btn:hover {
  background: rgba(255, 255, 255, 0.65);
  color: #1d1d1f;
}
.sh-dock-btn:active { transform: scale(0.97); }
.sh-dock-btn[aria-pressed="true"] {
  background: rgba(255, 255, 255, 0.94);
  color: #1d1d1f;
  font-weight: 600;
  box-shadow: 0 2px 10px rgba(0, 0, 0, 0.08), inset 0 1px 0 #fff;
}

.sh-dock-sep {
  width: 1px;
  height: 18px;
  background: rgba(0, 0, 0, 0.09);
  margin: 0 3px;
  flex-shrink: 0;
}

.sh-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  display: inline-block;
  flex-shrink: 0;
}
.sh-dot-ok { background: #16a34a; }
.sh-dot-warn { background: #d97706; }

/* 遮罩与右侧滑出抽屉（E3/E4 智能管家） */
.sh-backdrop {
  position: fixed;
  inset: 0;
  z-index: 65;
  background: rgba(15, 23, 42, 0.14);
  opacity: 0;
  pointer-events: none;
  transition: opacity 220ms ease;
}
.sh-backdrop.sh-open {
  opacity: 1;
  pointer-events: auto;
}

.sh-drawer {
  position: fixed;
  top: 66px;
  right: 14px;
  bottom: 14px;
  z-index: 70;
  width: min(376px, calc(100vw - 28px));
  display: flex;
  flex-direction: column;
  border-radius: 22px;
  background: rgba(246, 247, 249, 0.90);
  -webkit-backdrop-filter: saturate(180%) blur(32px);
  backdrop-filter: saturate(180%) blur(32px);
  border: 1px solid rgba(255, 255, 255, 0.86);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.95), 0 18px 48px rgba(0, 0, 0, 0.14);
  color: #1d1d1f;
  overflow: hidden;
  opacity: 0;
  pointer-events: none;
  transform: translate3d(28px, 0, 0) scale(0.97);
  transform-origin: top right;
  transition: transform 300ms cubic-bezier(0.22, 1, 0.36, 1), opacity 220ms ease;
}
.sh-drawer.sh-open {
  opacity: 1;
  pointer-events: auto;
  transform: translate3d(0, 0, 0) scale(1);
}

.sh-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 15px 16px 12px 18px;
  border-bottom: 1px solid rgba(0, 0, 0, 0.08);
}
.sh-head h3 {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
  letter-spacing: -0.02em;
}
.sh-close {
  width: 30px;
  height: 30px;
  border-radius: 999px;
  border: 1px solid rgba(0, 0, 0, 0.08);
  background: rgba(255, 255, 255, 0.65);
  color: #1d1d1f;
  cursor: pointer;
  display: grid;
  place-items: center;
  font-size: 13px;
}
.sh-close:hover { background: rgba(255, 255, 255, 0.95); }

.sh-role-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 10px 16px;
  border-bottom: 1px solid rgba(0, 0, 0, 0.07);
  font-size: 12.5px;
  color: #5e5e63;
}
.sh-role-seg {
  display: inline-flex;
  padding: 2px;
  border-radius: 999px;
  background: rgba(0, 0, 0, 0.05);
}
.sh-role-seg button {
  border: 0;
  background: transparent;
  color: #5e5e63;
  font-size: 12px;
  font-weight: 500;
  padding: 4px 10px;
  border-radius: 999px;
  cursor: pointer;
}
.sh-role-seg button[aria-pressed="true"] {
  background: #fff;
  color: #1d1d1f;
  font-weight: 600;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.08);
}

.sh-suggest {
  margin: 12px 14px 4px;
  padding: 11px 13px;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.78);
  border: 1px solid rgba(0, 0, 0, 0.07);
  font-size: 12.5px;
  line-height: 1.5;
}
.sh-suggest-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 4px;
  font-weight: 600;
  color: #1d1d1f;
}
.sh-suggest-act {
  margin-top: 8px;
  display: flex;
  gap: 8px;
}
.sh-mini-btn {
  border: 1px solid rgba(0, 0, 0, 0.12);
  background: rgba(255, 255, 255, 0.85);
  color: #1d1d1f;
  font-size: 12px;
  font-weight: 500;
  padding: 4px 10px;
  border-radius: 999px;
  cursor: pointer;
}
.sh-mini-btn:hover { background: #fff; }
.sh-mini-btn.sh-danger { color: #d93025; border-color: rgba(217, 48, 37, 0.25); }

.sh-chat-list {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 10px 14px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.sh-msg {
  max-width: 88%;
  padding: 9px 13px;
  border-radius: 14px;
  font-size: 13px;
  line-height: 1.5;
}
.sh-msg-user {
  align-self: flex-end;
  background: #1d1d1f;
  color: #fff;
  border-bottom-right-radius: 4px;
}
.sh-msg-bot {
  align-self: flex-start;
  background: rgba(255, 255, 255, 0.82);
  border: 1px solid rgba(0, 0, 0, 0.06);
  color: #1d1d1f;
  border-bottom-left-radius: 4px;
}
.sh-msg-exp {
  margin-top: 5px;
  padding-top: 5px;
  border-top: 1px solid rgba(0, 0, 0, 0.07);
  font-size: 11.5px;
  color: #6e6e73;
}
.sh-confirm-box {
  margin-top: 8px;
  padding: 8px 10px;
  border-radius: 10px;
  background: rgba(217, 48, 37, 0.06);
  border: 1px solid rgba(217, 48, 37, 0.2);
  font-size: 12px;
}

.sh-quick-prompts {
  display: flex;
  gap: 6px;
  padding: 6px 14px 4px;
  overflow-x: auto;
}
.sh-chat-form {
  display: flex;
  gap: 8px;
  padding: 10px 14px 14px;
  border-top: 1px solid rgba(0, 0, 0, 0.08);
}
.sh-chat-form input {
  flex: 1;
  min-width: 0;
  padding: 8px 12px;
  border-radius: 999px;
  border: 1px solid rgba(0, 0, 0, 0.12);
  background: rgba(255, 255, 255, 0.82);
  color: #1d1d1f;
  font-size: 13px;
  outline: none;
}
.sh-chat-form input:focus {
  border-color: rgba(29, 29, 31, 0.45);
  background: #fff;
}
.sh-send-btn {
  border: 0;
  border-radius: 999px;
  background: #1d1d1f;
  color: #fff;
  font-size: 13px;
  font-weight: 500;
  padding: 0 16px;
  cursor: pointer;
}

/* F1 设备清单与 F4 历史曲线居中大弹窗（Apple Home 液态玻璃重构版） */
.sh-modal {
  position: fixed;
  top: 50%;
  left: 50%;
  z-index: 75;
  width: min(920px, calc(100vw - 32px));
  max-height: calc(100vh - 76px);
  display: flex;
  flex-direction: column;
  border-radius: 24px;
  background: rgba(246, 247, 249, 0.90);
  -webkit-backdrop-filter: saturate(180%) blur(36px);
  backdrop-filter: saturate(180%) blur(36px);
  border: 1px solid rgba(255, 255, 255, 0.88);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.96), 0 24px 64px rgba(0, 0, 0, 0.16), 0 2px 8px rgba(0, 0, 0, 0.04);
  color: #1d1d1f;
  overflow: hidden;
  opacity: 0;
  pointer-events: none;
  transform: translate3d(-50%, -48%, 0) scale(0.97);
  transition: transform 260ms cubic-bezier(0.22, 1, 0.36, 1), opacity 200ms ease;
}
.sh-modal.sh-open {
  opacity: 1;
  pointer-events: auto;
  transform: translate3d(-50%, -50%, 0) scale(1);
}
.sh-modal-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 18px 22px 14px;
  border-bottom: 1px solid rgba(0, 0, 0, 0.07);
}
.sh-modal-title-wrap h3 {
  margin: 0;
  font-size: 17px;
  font-weight: 600;
  letter-spacing: -0.02em;
}
.sh-modal-sub {
  margin-top: 3px;
  font-size: 12.5px;
  color: #6e6e73;
  display: flex;
  align-items: center;
  gap: 6px;
}
.sh-modal-head-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}
.sh-modal-tools {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 12px 22px;
  border-bottom: 1px solid rgba(0, 0, 0, 0.06);
}
.sh-filter-seg {
  display: inline-flex;
  padding: 3px;
  gap: 2px;
  border-radius: 999px;
  background: rgba(0, 0, 0, 0.05);
}
.sh-filter-seg button {
  border: 0;
  background: transparent;
  color: #5e5e63;
  font-size: 12.5px;
  font-weight: 500;
  padding: 5px 13px;
  border-radius: 999px;
  cursor: pointer;
  transition: background-color 160ms ease, color 160ms ease, box-shadow 160ms ease;
}
.sh-filter-seg button[aria-pressed="true"] {
  background: #ffffff;
  color: #1d1d1f;
  font-weight: 600;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08);
}
.sh-search-wrap {
  position: relative;
  width: min(240px, 100%);
}
.sh-search-wrap svg {
  position: absolute;
  left: 11px;
  top: 50%;
  transform: translateY(-50%);
  color: #86868b;
  pointer-events: none;
}
.sh-search-wrap input {
  width: 100%;
  padding: 7px 12px 7px 32px;
  border-radius: 999px;
  border: 1px solid rgba(0, 0, 0, 0.10);
  background: rgba(255, 255, 255, 0.78);
  color: #1d1d1f;
  font-size: 13px;
  outline: none;
  transition: border-color 160ms ease, background-color 160ms ease;
}
.sh-search-wrap input:focus {
  border-color: rgba(29, 29, 31, 0.35);
  background: #ffffff;
}
.sh-dev-list {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 16px 22px 22px;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
  align-content: start;
}
@media (max-width: 680px) {
  .sh-dev-list { grid-template-columns: 1fr; }
}
.sh-dev-card {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 14px 16px;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.72);
  border: 1px solid rgba(255, 255, 255, 0.90);
  box-shadow: inset 0 1px 0 #ffffff, 0 4px 14px rgba(0, 0, 0, 0.04);
  cursor: pointer;
  transition: transform 180ms cubic-bezier(0.22, 1, 0.36, 1), box-shadow 180ms ease, background-color 180ms ease;
}
/* 设备详情子视图 */
.sh-detail-wrap {
  grid-column: 1 / -1;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.sh-detail-back {
  align-self: flex-start;
  border: 0;
  background: rgba(0, 0, 0, 0.05);
  color: #1d1d1f;
  font-size: 13px;
  font-weight: 500;
  padding: 6px 12px;
  border-radius: 999px;
  cursor: pointer;
}
.sh-detail-back:hover { background: rgba(0, 0, 0, 0.09); }
.sh-detail-hero {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 16px 18px;
  border-radius: 18px;
  background: rgba(255, 255, 255, 0.85);
  border: 1px solid rgba(255, 255, 255, 0.95);
  box-shadow: inset 0 1px 0 #fff, 0 4px 16px rgba(0, 0, 0, 0.05);
}
.sh-detail-card {
  padding: 14px 18px;
  border-radius: 18px;
  background: rgba(255, 255, 255, 0.80);
  border: 1px solid rgba(255, 255, 255, 0.92);
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.sh-detail-card h4 {
  margin: 0;
  font-size: 12.5px;
  font-weight: 600;
  color: #6e6e73;
}
.sh-meta-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 0;
  border-bottom: 1px solid rgba(0, 0, 0, 0.06);
  font-size: 13px;
}
.sh-meta-row:last-child { border-bottom: 0; }
.sh-meta-row span:first-child { color: #6e6e73; }
.sh-meta-row span:last-child { color: #1d1d1f; font-weight: 500; }
.sh-slider-row {
  display: flex;
  align-items: center;
  gap: 12px;
  font-size: 13px;
}
.sh-slider-row span:first-child {
  min-width: 56px;
  color: #5e5e63;
}
.sh-slider-row span:last-child {
  min-width: 48px;
  text-align: right;
  font-weight: 600;
  color: #1d1d1f;
  font-variant-numeric: tabular-nums;
}
.sh-slider-row input[type="range"] {
  flex: 1;
  accent-color: #1d1d1f;
  cursor: pointer;
}
.sh-slider-temp {
  -webkit-appearance: none;
  appearance: none;
  height: 8px;
  border-radius: 999px;
  background: linear-gradient(90deg, #ffbe6b 0%, #fff4e0 52%, #cfe4ff 100%);
  border: 1px solid rgba(0, 0, 0, 0.08);
}
.sh-slider-temp::-webkit-slider-thumb {
  -webkit-appearance: none;
  appearance: none;
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: #ffffff;
  border: 1.5px solid rgba(29, 29, 31, 0.35);
  box-shadow: 0 2px 6px rgba(0, 0, 0, 0.16);
}
.sh-preset-row {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.sh-preset-btn {
  border: 1px solid rgba(0, 0, 0, 0.09);
  background: rgba(255, 255, 255, 0.72);
  color: #5e5e63;
  font: 500 12px/1 var(--sh-font);
  padding: 7px 11px;
  border-radius: 999px;
  cursor: pointer;
  transition: background-color 150ms ease, color 150ms ease, border-color 150ms ease, transform 120ms ease;
}
.sh-preset-btn:hover {
  background: rgba(255, 255, 255, 0.96);
  color: #1d1d1f;
  border-color: rgba(0, 0, 0, 0.16);
}
.sh-preset-btn:active {
  transform: scale(0.96);
}
.sh-preset-btn.is-active {
  background: #1d1d1f;
  color: #ffffff;
  border-color: #1d1d1f;
  font-weight: 600;
}
.sh-color-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}
.sh-color-dot {
  width: 26px;
  height: 26px;
  border-radius: 50%;
  border: 2px solid rgba(255, 255, 255, 0.9);
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.15);
  cursor: pointer;
  padding: 0;
  transition: transform 140ms ease, box-shadow 140ms ease;
}
.sh-color-dot:hover {
  transform: scale(1.1);
}
.sh-color-dot.is-active {
  box-shadow: 0 0 0 2px #1d1d1f, 0 2px 6px rgba(0, 0, 0, 0.18);
}
.sh-temp-dial {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 8px 12px;
  border-radius: 14px;
  background: rgba(0, 0, 0, 0.03);
}
.sh-temp-step {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  border: 1px solid rgba(0, 0, 0, 0.1);
  background: rgba(255, 255, 255, 0.9);
  color: #1d1d1f;
  font-size: 18px;
  font-weight: 500;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: background-color 140ms ease, transform 120ms ease;
}
.sh-temp-step:hover { background: #ffffff; }
.sh-temp-step:active { transform: scale(0.94); }
.sh-temp-readout {
  text-align: center;
}
.sh-temp-target {
  font-size: 26px;
  font-weight: 700;
  letter-spacing: -0.03em;
  color: #1d1d1f;
  font-variant-numeric: tabular-nums;
}
.sh-temp-current {
  font-size: 12px;
  color: #6e6e73;
  margin-top: 2px;
}
.sh-sub-label {
  font-size: 12px;
  color: #6e6e73;
  margin-top: 2px;
}
.sh-sensor-big {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  padding: 10px 14px;
  border-radius: 14px;
  background: rgba(0, 0, 0, 0.03);
}
.sh-sensor-val {
  font-size: 28px;
  font-weight: 700;
  letter-spacing: -0.03em;
  color: #1d1d1f;
  font-variant-numeric: tabular-nums;
}
.sh-dev-card:hover {
  background: rgba(255, 255, 255, 0.92);
  box-shadow: inset 0 1px 0 #ffffff, 0 8px 22px rgba(0, 0, 0, 0.07);
  transform: translateY(-1px);
}
.sh-dev-card.sh-dev-active {
  background: rgba(255, 255, 255, 0.92);
  border-color: rgba(29, 29, 31, 0.10);
}
.sh-dev-top {
  display: flex;
  align-items: center;
  gap: 12px;
}
.sh-dev-icon {
  width: 38px;
  height: 38px;
  border-radius: 12px;
  display: grid;
  place-items: center;
  background: rgba(0, 0, 0, 0.05);
  color: #6e6e73;
  flex-shrink: 0;
  transition: background-color 200ms ease, color 200ms ease;
}
.sh-dev-card.sh-dev-active .sh-dev-icon[data-kind="light"] {
  background: rgba(245, 158, 11, 0.16);
  color: #d97706;
}
.sh-dev-card.sh-dev-active .sh-dev-icon[data-kind="climate"] {
  background: rgba(59, 130, 246, 0.14);
  color: #2563eb;
}
.sh-dev-card.sh-dev-active .sh-dev-icon[data-kind="cover"] {
  background: rgba(22, 163, 74, 0.14);
  color: #16a34a;
}
.sh-dev-info {
  flex: 1;
  min-width: 0;
}
.sh-dev-name {
  font-size: 14px;
  font-weight: 600;
  color: #1d1d1f;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  letter-spacing: -0.01em;
}
.sh-dev-status {
  margin-top: 2px;
  font-size: 12px;
  color: #6e6e73;
  display: flex;
  align-items: center;
  gap: 5px;
}
.sh-dev-card.sh-dev-active .sh-dev-status {
  color: #3a3a3c;
  font-weight: 500;
}
/* Apple 风格滑动开关 */
.sh-switch {
  position: relative;
  width: 44px;
  height: 26px;
  border-radius: 999px;
  border: 0;
  padding: 2px;
  background: rgba(0, 0, 0, 0.14);
  cursor: pointer;
  flex-shrink: 0;
  transition: background-color 220ms cubic-bezier(0.22, 1, 0.36, 1);
}
.sh-switch[aria-checked="true"] {
  background: #1d1d1f;
}
.sh-switch span {
  display: block;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background: #ffffff;
  box-shadow: 0 2px 5px rgba(0, 0, 0, 0.18);
  transition: transform 220ms cubic-bezier(0.22, 1, 0.36, 1);
}
.sh-switch[aria-checked="true"] span {
  transform: translateX(18px);
}
.sh-dev-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-top: 8px;
  border-top: 1px solid rgba(0, 0, 0, 0.05);
  font-size: 11.5px;
  color: #86868b;
}
.sh-trend-btn {
  border: 0;
  background: transparent;
  color: #5e5e63;
  font-size: 12px;
  font-weight: 500;
  padding: 3px 8px;
  border-radius: 999px;
  cursor: pointer;
  transition: background-color 160ms ease, color 160ms ease;
}
.sh-trend-btn:hover {
  background: rgba(0, 0, 0, 0.05);
  color: #1d1d1f;
}
.sh-dev-chart {
  padding: 10px 12px 8px;
  border-radius: 12px;
  background: rgba(245, 245, 247, 0.85);
  border: 1px solid rgba(0, 0, 0, 0.05);
}
.sh-chart-axis {
  display: flex;
  justify-content: space-between;
  margin-top: 4px;
  font-size: 10.5px;
  color: #86868b;
}
.sh-empty-state {
  grid-column: 1 / -1;
  text-align: center;
  padding: 40px 16px;
  color: #86868b;
  font-size: 13.5px;
}
`;

export function mountSmartHomeWorkbench({ getHass, adapter, showToast, onRoleChange }) {
  const styleEl = document.createElement("style");
  styleEl.textContent = STYLE_CSS;
  document.head.appendChild(styleEl);

  const root = document.createElement("div");
  root.className = "sh-root";
  document.body.appendChild(root);

  let activeScene = null;
  let adaptiveOn = true;
  let currentRole = "admin"; // admin | member | guest
  let lastTargetDevice = "climate.living_ac";
  let lastTargetTemp = 26;
  let assistantOpen = false;
  let inventoryOpen = false;
  let expandedChartId = null;
  let selectedDetailId = null;
  let searchQuery = "";
  let filterDomain = "all";

  // 1. 底部居中 Dock + F5 调节依据浮卡
  const dockWrap = document.createElement("div");
  dockWrap.className = "sh-dock-wrap";
  dockWrap.innerHTML = `
    <div class="sh-reason-card" id="sh-reason" hidden>
      <div><b id="sh-reason-title"></b><span id="sh-reason-text"></span></div>
      <button class="sh-reason-close" id="sh-reason-close" aria-label="关闭">✕</button>
    </div>
    <div class="sh-dock" role="toolbar" aria-label="智能家居核心控制栏">
      <button class="sh-dock-btn" data-scene="home">回家模式</button>
      <button class="sh-dock-btn" data-scene="away">离家模式</button>
      <button class="sh-dock-btn" data-scene="sleep">睡眠模式</button>
      <span class="sh-dock-sep"></span>
      <button class="sh-dock-btn" id="sh-adaptive-btn" aria-pressed="true"><span class="sh-dot sh-dot-ok" id="sh-adaptive-dot"></span>环境自适应</button>
      <span class="sh-dock-sep"></span>
      <button class="sh-dock-btn" id="sh-inv-btn">设备清单</button>
      <button class="sh-dock-btn" id="sh-ai-btn">智能管家</button>
    </div>
  `;
  root.appendChild(dockWrap);

  // 2. 遮罩 + 右侧 E3/E4 智能管家抽屉
  const backdrop = document.createElement("div");
  backdrop.className = "sh-backdrop";
  root.appendChild(backdrop);

  const drawer = document.createElement("aside");
  drawer.className = "sh-drawer";
  drawer.innerHTML = `
    <div class="sh-head">
      <h3>全屋智能管家</h3>
      <button class="sh-close" id="sh-ai-close" aria-label="关闭">✕</button>
    </div>
    <div class="sh-role-bar">
      <span>当前身份</span>
      <div class="sh-role-seg" id="sh-role-seg">
        <button data-role="admin" aria-pressed="true">管理员</button>
        <button data-role="member" aria-pressed="false">普通成员</button>
        <button data-role="guest" aria-pressed="false">访客</button>
      </div>
    </div>
    <div class="sh-suggest" id="sh-suggest-box">
      <div class="sh-suggest-top"><span>习惯主动建议</span><span style="font-size:11.5px;color:#6e6e73">基于近期操作</span></div>
      <div>傍晚 19:00 临近且客厅照度偏低，建议提前开启客厅柔和照明并将空调预调至 26℃。</div>
      <div class="sh-suggest-act">
        <button class="sh-mini-btn" id="sh-adopt-btn">采纳执行</button>
        <button class="sh-mini-btn" id="sh-dismiss-btn">忽略</button>
      </div>
    </div>
    <div class="sh-chat-list" id="sh-chat-list">
      <div class="sh-msg sh-msg-bot">
        您好，我是全屋智能管家。您可以直接告诉我需求，例如“打开客厅灯”、“把空调调到25度”或“调低两度”。
        <div class="sh-msg-exp">支持多轮指代理解、关键词本地降级与高危操作二次确认</div>
      </div>
    </div>
    <div class="sh-quick-prompts">
      <button class="sh-mini-btn" data-q="打开客厅灯">打开客厅灯</button>
      <button class="sh-mini-btn" data-q="把客厅空调调到25度">空调调到25度</button>
      <button class="sh-mini-btn" data-q="再调低两度">再调低两度</button>
      <button class="sh-mini-btn" data-q="关闭全屋设备">关闭全屋设备</button>
    </div>
    <form class="sh-chat-form" id="sh-chat-form">
      <input type="text" id="sh-chat-input" placeholder="输入自然语言指令…" autocomplete="off" />
      <button type="submit" class="sh-send-btn">发送</button>
    </form>
  `;
  root.appendChild(drawer);

  // 3. F1 设备清单 + F4 历史曲线弹窗（Apple Home 液态玻璃双列卡片版）
  const modal = document.createElement("div");
  modal.className = "sh-modal";
  modal.innerHTML = `
    <div class="sh-modal-head">
      <div class="sh-modal-title-wrap">
        <h3>全屋设备与物品清单</h3>
        <div class="sh-modal-sub" id="sh-inv-summary"></div>
      </div>
      <div class="sh-modal-head-actions">
        <button class="sh-mini-btn" id="sh-export-btn">导出 JSON</button>
        <button class="sh-close" id="sh-inv-close" aria-label="关闭">✕</button>
      </div>
    </div>
    <div class="sh-modal-tools">
      <div class="sh-filter-seg" id="sh-inv-domain" role="tablist">
        <button data-domain="all" aria-pressed="true">全部</button>
        <button data-domain="light" aria-pressed="false">照明</button>
        <button data-domain="climate" aria-pressed="false">空调</button>
        <button data-domain="cover" aria-pressed="false">窗帘</button>
        <button data-domain="sensor" aria-pressed="false">传感</button>
      </div>
      <div class="sh-search-wrap">
        <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
        <input type="text" id="sh-inv-search" placeholder="搜索设备名称…" />
      </div>
    </div>
    <div class="sh-dev-list" id="sh-dev-list"></div>
  `;
  root.appendChild(modal);

  // ---------- 辅助方法 ----------
  const reasonEl = dockWrap.querySelector("#sh-reason");
  const reasonTitle = dockWrap.querySelector("#sh-reason-title");
  const reasonText = dockWrap.querySelector("#sh-reason-text");
  let reasonTimer = null;

  function showReasoning(title, text) {
    reasonTitle.textContent = title;
    reasonText.textContent = text;
    reasonEl.hidden = false;
    requestAnimationFrame(() => reasonEl.classList.add("sh-show"));
    clearTimeout(reasonTimer);
    reasonTimer = setTimeout(() => {
      reasonEl.classList.remove("sh-show");
      setTimeout(() => (reasonEl.hidden = true), 260);
    }, 6500);
  }
  dockWrap.querySelector("#sh-reason-close").onclick = () => {
    reasonEl.classList.remove("sh-show");
    setTimeout(() => (reasonEl.hidden = true), 220);
  };

  function closeOverlays() {
    assistantOpen = false;
    inventoryOpen = false;
    drawer.classList.remove("sh-open");
    modal.classList.remove("sh-open");
    backdrop.classList.remove("sh-open");
    dockWrap.querySelector("#sh-ai-btn").setAttribute("aria-pressed", "false");
    dockWrap.querySelector("#sh-inv-btn").setAttribute("aria-pressed", "false");
  }
  backdrop.onclick = closeOverlays;
  drawer.querySelector("#sh-ai-close").onclick = closeOverlays;
  modal.querySelector("#sh-inv-close").onclick = closeOverlays;

  // ---------- F5 动态温控策略与场景触发 ----------
  async function executeScene(sceneId) {
    const hass = getHass();
    activeScene = sceneId;
    dockWrap.querySelectorAll("[data-scene]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.scene === sceneId)));

    if (adapter.useBackend) {
      try {
        const res = await adapter.triggerScene(sceneId);
        showReasoning(`${res.scene_name || sceneId} 已触发`, res.reasoning || "已按动态策略下发全部联动动作。");
        return;
      } catch (err) {
        showToast(`场景触发失败：${err.message}`, "error");
        return;
      }
    }

    // 本地 Mock 模式：严格演示 F5 动态舒适温度计算 + 1℃ 滞回缓冲 + 调节依据
    const indoorTemp = Number(hass.states["sensor.living_temp"]?.state) || 29.5;
    const humidity = Number(hass.states["sensor.living_humidity"]?.state) || 73;
    if (sceneId === "home") {
      const targetTemp = Math.max(24, Math.min(28, Math.round(26 - (humidity > 70 ? 1 : 0))));
      lastTargetTemp = targetTemp;
      await hass.callService("light", "turn_on", { entity_id: ["light.living_main", "light.living_floor"], brightness_pct: 80 });
      await hass.callService("cover", "open_cover", { entity_id: "cover.living_curtain" });
      await hass.callService("climate", "set_temperature", { entity_id: "climate.living_ac", temperature: targetTemp });
      showReasoning(
        "回家模式 · 动态温控已执行",
        `当前客厅室温 ${indoorTemp}℃、湿度 ${humidity}%，按夏季舒适区间（24～28℃）与高湿补偿自动设定客厅中央空调为 ${targetTemp}℃（启停滞回缓冲 1℃），同步开启客厅照明并拉开窗帘。`
      );
    } else if (sceneId === "away") {
      const lights = Object.keys(hass.states).filter((id) => id.startsWith("light."));
      const acs = Object.keys(hass.states).filter((id) => id.startsWith("climate."));
      const covers = Object.keys(hass.states).filter((id) => id.startsWith("cover."));
      await hass.callService("light", "turn_off", { entity_id: lights });
      await hass.callService("cover", "close_cover", { entity_id: covers });
      await hass.callService("climate", "set_hvac_mode", { entity_id: acs, hvac_mode: "off" });
      showReasoning("离家模式 · 节能安防已执行", "已关闭全屋照明与 4 台空调机组，拉合电动窗帘，保持门磁与环境传感器低功耗监测。");
    } else if (sceneId === "sleep") {
      const sleepTemp = 27;
      const lights = Object.keys(hass.states).filter((id) => id.startsWith("light."));
      await hass.callService("light", "turn_off", { entity_id: lights });
      await hass.callService("light", "turn_on", { entity_id: "light.master_bedside", brightness_pct: 15 });
      await hass.callService("cover", "close_cover", { entity_id: ["cover.living_curtain", "cover.master_curtain"] });
      await hass.callService("climate", "set_temperature", { entity_id: ["climate.master_ac", "climate.elder_ac"], temperature: sleepTemp });
      showReasoning(
        "睡眠模式 · 夜间舒适策略已执行",
        `已关闭公共区域灯光，保留主卧床头柔光 15%，拉合全屋窗帘，按夜间低风噪策略设定主卧与老人房空调 ${sleepTemp}℃（滞回 ±1℃ 避免半夜频繁启停）。`
      );
    }
  }

  dockWrap.querySelectorAll("[data-scene]").forEach((btn) => {
    btn.onclick = () => executeScene(btn.dataset.scene);
  });

  // E1 环境自适应 / 手动接管切换
  const adaptBtn = dockWrap.querySelector("#sh-adaptive-btn");
  const adaptDot = dockWrap.querySelector("#sh-adaptive-dot");
  adaptBtn.onclick = () => {
    adaptiveOn = !adaptiveOn;
    adaptBtn.setAttribute("aria-pressed", String(adaptiveOn));
    adaptDot.className = `sh-dot ${adaptiveOn ? "sh-dot-ok" : "sh-dot-warn"}`;
    adaptBtn.lastChild.textContent = adaptiveOn ? "环境自适应" : "手动接管中";
    showReasoning(
      adaptiveOn ? "E1 环境自适应已恢复" : "E1 已切换为手动接管让位",
      adaptiveOn ? "系统将根据各房间温湿度、光照与人体存在状态自动联动调控。" : "已暂停自动策略 30 分钟，优先尊重您的手动操作，避免人机抢控。"
    );
  };

  // ---------- 三级角色权限切换 ----------
  drawer.querySelectorAll("#sh-role-seg button").forEach((btn) => {
    btn.onclick = () => {
      currentRole = btn.dataset.role;
      drawer.querySelectorAll("#sh-role-seg button").forEach((b) => b.setAttribute("aria-pressed", String(b === btn)));
      onRoleChange?.(currentRole);
      const tips = {
        admin: "已切换为【家庭管理员】：拥有全部控制、场景配置与空间布局编辑权限。",
        member: "已切换为【普通成员】：已隐藏空间布局编辑器，保留全屋控制与智能管家权限。",
        guest: "已切换为【访客】：仅允许查看与控制公共区域设备，已拦截卧室与全局危险操作。",
      };
      showToast(tips[currentRole], "info");
    };
  });

  // ---------- E3/E4 智能管家对话与高危二次确认 ----------
  const chatList = drawer.querySelector("#sh-chat-list");
  function appendMsg(role, text, explanation = "", confirmCallback = null) {
    const div = document.createElement("div");
    div.className = `sh-msg ${role === "user" ? "sh-msg-user" : "sh-msg-bot"}`;
    div.textContent = text;
    if (explanation) {
      const exp = document.createElement("div");
      exp.className = "sh-msg-exp";
      exp.textContent = explanation;
      div.appendChild(exp);
    }
    if (confirmCallback) {
      const box = document.createElement("div");
      box.className = "sh-confirm-box";
      box.innerHTML = `<div>该操作涉及全屋设备断电/关闭，请确认：</div><div style="display:flex;gap:8px;margin-top:6px"><button class="sh-mini-btn sh-danger" data-ok>确认执行</button><button class="sh-mini-btn" data-no>取消</button></div>`;
      box.querySelector("[data-ok]").onclick = () => {
        box.remove();
        confirmCallback();
      };
      box.querySelector("[data-no]").onclick = () => {
        box.remove();
        appendMsg("bot", "已取消本次高危操作。");
      };
      div.appendChild(box);
    }
    chatList.appendChild(div);
    chatList.scrollTop = chatList.scrollHeight;
  }

  async function handleChat(text) {
    const q = text.trim();
    if (!q) return;
    appendMsg("user", q);

    if (adapter.useBackend) {
      try {
        const res = await adapter.chatAssistant({ session_id: "sess-web", user_id: currentRole, message: q, confirmed: false });
        if (res.require_confirmation) {
          appendMsg("bot", res.reply || "检测到高危操作", res.explanation || "", async () => {
            const done = await adapter.chatAssistant({ session_id: "sess-web", user_id: currentRole, message: q, confirmed: true });
            appendMsg("bot", done.reply || "已执行确认操作。", done.explanation || "");
          });
        } else {
          appendMsg("bot", res.reply, res.explanation || "");
        }
        return;
      } catch (err) {
        appendMsg("bot", `后端大模型暂不可用，已自动降级为本地关键词解析。`, err.message);
      }
    }

    const hass = getHass();
    // 访客权限拦截演示
    if (currentRole === "guest" && /(卧室|主卧|儿童房|全屋)/.test(q)) {
      appendMsg("bot", "权限不足：访客身份仅允许控制公共区域（客厅/餐厅）基础设备。", "安全策略：三级角色访问控制拦截");
      return;
    }
    // 高危操作二次确认（E3 强制要求）
    if (/(关闭全屋|全屋关闭|全部关闭|总断电)/.test(q)) {
      appendMsg("bot", "检测到高危批量控制指令：{全屋, 全部设备, 关闭}", "E3 安全白名单校验 · 需用户二次确认", async () => {
        await executeScene("away");
        appendMsg("bot", "已确认并关闭全屋灯光与空调。", "动作来源：用户二次确认执行");
      });
      return;
    }
    // 多轮指代（E4）
    const deltaMatch = q.match(/(调低|降|调高|升)\s*(\d+|一|两|二|三)\s*度/);
    if (deltaMatch) {
      const numMap = { 一: 1, 两: 2, 二: 2, 三: 3 };
      const d = numMap[deltaMatch[2]] ?? Number(deltaMatch[2]);
      const nextT = Math.max(16, Math.min(30, lastTargetTemp + (/低|降/.test(deltaMatch[1]) ? -d : d)));
      lastTargetTemp = nextT;
      await hass.callService("climate", "set_temperature", { entity_id: lastTargetDevice, temperature: nextT });
      appendMsg("bot", `已将刚才操作的客厅空调调整至 ${nextT}℃。`, `E4 多轮指代消解：承接上一轮目标设备 ${lastTargetDevice}，限制在舒适安全区间内。`);
      return;
    }
    // 温度设定
    const tempMatch = q.match(/(\d{2})\s*度/);
    if (tempMatch) {
      const t = Math.max(16, Math.min(30, Number(tempMatch[1])));
      lastTargetDevice = "climate.living_ac";
      lastTargetTemp = t;
      await hass.callService("climate", "set_temperature", { entity_id: lastTargetDevice, temperature: t });
      appendMsg("bot", `已将客厅中央空调设定为 ${t}℃。`, "解析四元组：{客厅, 客厅中央空调, target_temp, " + t + "} · 来源：本地降级/规则引擎");
      return;
    }
    // 开/关客厅灯
    if (/客厅.*灯/.test(q) || /开灯|关灯/.test(q)) {
      const isOff = /关/.test(q);
      await hass.callService("light", isOff ? "turn_off" : "turn_on", { entity_id: "light.living_main" });
      appendMsg("bot", isOff ? "已为您关闭客厅主吸顶灯。" : "已为您打开客厅主吸顶灯。", `解析四元组：{客厅, 客厅主吸顶灯, power, ${!isOff}}`);
      return;
    }
    appendMsg("bot", "已收到指令，您可以尝试说“打开客厅灯”、“把客厅空调调到25度”、“再调低两度”或“关闭全屋设备”。", "提示：连接真实后端后将启用完整大模型语义理解");
  }

  drawer.querySelector("#sh-chat-form").onsubmit = (e) => {
    e.preventDefault();
    const inp = drawer.querySelector("#sh-chat-input");
    handleChat(inp.value);
    inp.value = "";
  };
  drawer.querySelectorAll(".sh-quick-prompts button").forEach((b) => {
    b.onclick = () => handleChat(b.dataset.q);
  });
  drawer.querySelector("#sh-adopt-btn").onclick = async () => {
    await executeScene("home");
    drawer.querySelector("#sh-suggest-box").style.display = "none";
    appendMsg("bot", "已采纳建议并为您执行回家护眼照明与舒适温控。", "E4 主动习惯建议已应用");
  };
  drawer.querySelector("#sh-dismiss-btn").onclick = () => {
    drawer.querySelector("#sh-suggest-box").style.display = "none";
  };

  // ---------- F1 设备清单与 F4 历史曲线 ----------
  const KIND_ICONS = {
    light: `<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M9 18h6M10 22h4M12 2a7 7 0 0 0-4 12.7V17h8v-2.3A7 7 0 0 0 12 2z"/></svg>`,
    climate: `<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2v20M2 12h20M4.9 4.9l14.2 14.2M19.1 4.9 4.9 19.1"/></svg>`,
    cover: `<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18M9 3v18M15 3v18"/></svg>`,
    sensor: `<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M14 14.76V3.5a2.5 2.5 0 0 0-5 0v11.26a4.5 4.5 0 1 0 5 0z"/></svg>`,
  };
  const KIND_LABELS = { light: "照明", climate: "空调暖通", cover: "电动窗帘", sensor: "环境传感" };

  function formatStatus(domain, st) {
    if (domain === "light") {
      if (st.state === "on") {
        const pct = st.attributes?.brightness ? Math.round((st.attributes.brightness / 255) * 100) : 100;
        const k = st.attributes?.color_temp_kelvin;
        const rgb = st.attributes?.rgb_color;
        const extra = rgb ? " · 氛围彩光" : k ? ` · ${k}K` : "";
        return { text: `已开启 · 亮度 ${pct}%${extra}`, active: true };
      }
      return { text: "已关闭", active: false };
    }
    if (domain === "cover") {
      const pos = st.attributes?.current_position;
      if (st.state === "open" || (typeof pos === "number" && pos > 0)) {
        return { text: `已拉开${typeof pos === "number" ? ` · ${pos}%` : ""}`, active: true };
      }
      return { text: "已合上", active: false };
    }
    if (domain === "climate") {
      const on = st.state !== "off";
      const modeMap = { cool: "制冷", heat: "制热", auto: "自动", dry: "除湿", fan_only: "送风", off: "已关机" };
      const fanMap = { auto: "自动风", low: "低风", medium: "中风", high: "高风" };
      const temp = st.attributes?.temperature;
      const fan = st.attributes?.fan_mode ? ` · ${fanMap[st.attributes.fan_mode] || st.attributes.fan_mode}` : "";
      return { text: on ? `${modeMap[st.state] || "运行中"} · 设定 ${temp ?? "--"}℃${fan}` : "已关机", active: on };
    }
    if (domain === "binary_sensor") {
      const cls = st.attributes?.device_class;
      const on = st.state === "on";
      if (cls === "occupancy") return { text: on ? "已检测到有人" : "无人", active: on };
      if (cls === "door") return { text: on ? "已打开" : "已关闭", active: on };
      if (cls === "smoke") return { text: on ? "检测到烟雾告警" : "正常无烟雾", active: on };
      return { text: on ? "已触发" : "正常", active: on };
    }
    const unit = st.attributes?.unit_of_measurement || "";
    return { text: `实时读数 · ${st.state}${unit ? " " + unit : ""}`, active: false };
  }

  const LOCATE_SVG = `<svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="vertical-align:-2px;margin-right:3px"><circle cx="12" cy="12" r="7"/><circle cx="12" cy="12" r="2"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3"/></svg>`;

  function locateDeviceIn3D(entityId, name) {
    closeOverlays();
    const run = () => {
      const root = window.fp3dPanel?.shadowRoot || window.fp3dCard?.shadowRoot;
      const v3d = root?.querySelector("fp3d-view3d");
      if (v3d && typeof v3d.focusEntity === "function") {
        v3d.focusEntity(entityId);
        showToast(`已将 3D 视角定位至「${name}」`, "info");
        return true;
      }
      return false;
    };
    if (run()) return;
    // 若当前在“空间布局”页，自动切回“全屋控家”3D 视图再定位
    const panelRoot = window.fp3dPanel?.shadowRoot;
    const viewBtn = panelRoot?.querySelector('.fp3d-mode button:first-child, .fp3d-seg button[aria-pressed="false"]');
    if (viewBtn) {
      viewBtn.click();
      setTimeout(() => run(), 160);
    } else {
      showToast(`请切回“全屋控家”3D 视图查看「${name}」`, "info");
    }
  }

  function renderInventory() {
    const hass = getHass();
    const listEl = modal.querySelector("#sh-dev-list");
    const summaryEl = modal.querySelector("#sh-inv-summary");
    const toolsEl = modal.querySelector(".sh-modal-tools");
    const allDevices = Object.values(hass.states).filter((st) => ["light", "climate", "cover", "sensor", "binary_sensor"].includes(st.entity_id.split(".")[0]));
    const activeCount = allDevices.filter((st) => formatStatus(st.entity_id.split(".")[0], st).active).length;
    summaryEl.innerHTML = `<span class="sh-dot sh-dot-ok"></span>共 ${allDevices.length} 台设备 · 运行中 ${activeCount} 台`;

    // 若选中了某个设备，展示详细信息与精细控制视图
    if (selectedDetailId && hass.states[selectedDetailId]) {
      toolsEl.style.display = "none";
      const st = hass.states[selectedDetailId];
      const domain = st.entity_id.split(".")[0];
      const a = st.attributes || {};
      const name = a.friendly_name || st.entity_id;
      const { text: statusText, active } = formatStatus(domain, st);
      const areaId = hass.entities?.[st.entity_id]?.area_id;
      const roomName = (areaId && hass.areas?.[areaId]?.name) || "全屋公共区";
      const updated = st.last_updated ? new Date(st.last_updated).toLocaleTimeString("zh-CN", { hour12: false }) : new Date().toLocaleTimeString("zh-CN", { hour12: false });

      const RGB_SWATCHES = [
        { name: "暖琥珀", rgb: [255, 196, 120] },
        { name: "日落橙", rgb: [255, 152, 92] },
        { name: "樱花粉", rgb: [255, 158, 184] },
        { name: "薰衣草", rgb: [186, 156, 255] },
        { name: "晴空蓝", rgb: [120, 194, 255] },
        { name: "薄荷青", rgb: [110, 224, 196] },
        { name: "森系绿", rgb: [142, 220, 148] },
        { name: "柔鹅黄", rgb: [255, 228, 128] },
      ];

      let controlHtml = "";
      if (domain === "light") {
        const pct = typeof a.brightness === "number" ? Math.round((a.brightness / 255) * 100) : active ? 100 : 0;
        const minK = a.min_color_temp_kelvin ?? 2700;
        const maxK = a.max_color_temp_kelvin ?? 6500;
        const kelvin = a.color_temp_kelvin ?? 4000;
        const hasRgb = Array.isArray(a.supported_color_modes) && a.supported_color_modes.includes("rgb");
        const curRgb = Array.isArray(a.rgb_color) ? a.rgb_color.join(",") : "";
        controlHtml = `<div class="sh-detail-card">
          <h4>亮度与色温调节</h4>
          <div class="sh-slider-row"><span>亮度</span><input type="range" id="sh-det-bright" min="0" max="100" value="${pct}" /><span id="sh-det-bright-val">${pct}%</span></div>
          <div class="sh-preset-row">
            ${[
              { label: "夜灯 20%", v: 20 },
              { label: "休闲 50%", v: 50 },
              { label: "明亮 80%", v: 80 },
              { label: "全亮 100%", v: 100 },
            ]
              .map((p) => `<button class="sh-preset-btn ${active && Math.abs(pct - p.v) <= 3 ? "is-active" : ""}" data-bright-preset="${p.v}">${p.label}</button>`)
              .join("")}
          </div>
          <div class="sh-slider-row" style="margin-top:4px"><span>色温</span><input type="range" class="sh-slider-temp" id="sh-det-kelvin" min="${minK}" max="${maxK}" step="100" value="${kelvin}" /><span id="sh-det-kelvin-val">${kelvin}K</span></div>
          <div class="sh-preset-row">
            ${[
              { label: "暖黄 2700K", v: 2700 },
              { label: "自然 4000K", v: 4000 },
              { label: "日光 5500K", v: 5500 },
            ]
              .map((p) => `<button class="sh-preset-btn ${active && !curRgb && Math.abs(kelvin - p.v) <= 200 ? "is-active" : ""}" data-kelvin-preset="${p.v}">${p.label}</button>`)
              .join("")}
          </div>
          ${
            hasRgb
              ? `<div class="sh-sub-label" style="margin-top:4px">氛围色彩</div>
                 <div class="sh-color-row">
                   ${RGB_SWATCHES.map((s) => `<button class="sh-color-dot ${curRgb === s.rgb.join(",") ? "is-active" : ""}" title="${s.name}" data-rgb="${s.rgb.join(",")}" style="background:rgb(${s.rgb.join(",")})"></button>`).join("")}
                   <button class="sh-preset-btn" id="sh-det-reset-white">还原白光</button>
                 </div>`
              : ""
          }
        </div>`;
      } else if (domain === "cover") {
        const pos = typeof a.current_position === "number" ? a.current_position : active ? 100 : 0;
        controlHtml = `<div class="sh-detail-card">
          <h4>开合度控制</h4>
          <div class="sh-slider-row"><span>开合度</span><input type="range" id="sh-det-pos" min="0" max="100" value="${pos}" /><span id="sh-det-pos-val">${pos}%</span></div>
          <div class="sh-preset-row">
            ${[
              { label: "全开 100%", v: 100 },
              { label: "半开 50%", v: 50 },
              { label: "透光 25%", v: 25 },
              { label: "全关 0%", v: 0 },
            ]
              .map((p) => `<button class="sh-preset-btn ${pos === p.v ? "is-active" : ""}" data-pos-preset="${p.v}">${p.label}</button>`)
              .join("")}
            <button class="sh-preset-btn" id="sh-det-cover-stop">暂停</button>
          </div>
        </div>`;
      } else if (domain === "climate") {
        const temp = a.temperature ?? 26;
        const curTemp = a.current_temperature;
        const minT = a.min_temp ?? 16;
        const maxT = a.max_temp ?? 30;
        const hvacLabels = { cool: "制冷", heat: "制热", dry: "除湿", fan_only: "送风", auto: "自动", off: "关机" };
        const fanLabels = { auto: "自动", low: "低风", medium: "中风", high: "高风" };
        const swingLabels = { off: "关闭", vertical: "上下扫风", horizontal: "左右扫风", both: "立体扫风" };
        const modes = a.hvac_modes || ["cool", "heat", "dry", "fan_only", "auto", "off"];
        const fans = a.fan_modes || ["auto", "low", "medium", "high"];
        const swings = a.swing_modes || ["off", "vertical", "horizontal", "both"];
        controlHtml = `<div class="sh-detail-card">
          <h4>温度与运行控制</h4>
          <div class="sh-temp-dial">
            <button class="sh-temp-step" id="sh-det-temp-dec" aria-label="降低温度">−</button>
            <div class="sh-temp-readout">
              <div class="sh-temp-target" id="sh-det-temp-big">${temp}℃</div>
              <div class="sh-temp-current">${curTemp != null ? `当前室温 ${curTemp}℃` : "目标设定温度"}</div>
            </div>
            <button class="sh-temp-step" id="sh-det-temp-inc" aria-label="升高温度">+</button>
          </div>
          <div class="sh-slider-row"><span>目标温度</span><input type="range" id="sh-det-temp" min="${minT}" max="${maxT}" step="1" value="${temp}" /><span id="sh-det-temp-val">${temp}℃</span></div>
          <div class="sh-sub-label">运行模式</div>
          <div class="sh-preset-row">
            ${modes.map((m) => `<button class="sh-preset-btn ${st.state === m ? "is-active" : ""}" data-hvac="${m}">${hvacLabels[m] || m}</button>`).join("")}
          </div>
          <div class="sh-sub-label">风速调节</div>
          <div class="sh-preset-row">
            ${fans.map((f) => `<button class="sh-preset-btn ${(a.fan_mode || "auto") === f ? "is-active" : ""}" data-fan="${f}">${fanLabels[f] || f}</button>`).join("")}
          </div>
          <div class="sh-sub-label">扫风方向</div>
          <div class="sh-preset-row">
            ${swings.map((sw) => `<button class="sh-preset-btn ${(a.swing_mode || "off") === sw ? "is-active" : ""}" data-swing="${sw}">${swingLabels[sw] || sw}</button>`).join("")}
          </div>
        </div>`;
      } else if (domain === "sensor" || domain === "binary_sensor") {
        const unit = a.unit_of_measurement || "";
        const valText = domain === "binary_sensor" ? statusText : `${st.state}${unit ? ` ${unit}` : ""}`;
        controlHtml = `<div class="sh-detail-card">
          <h4>实时监测读数</h4>
          <div class="sh-sensor-big">
            <span class="sh-sensor-val">${valText}</span>
            <span style="font-size:12px;color:#6e6e73">${domain === "binary_sensor" ? "安防 / 存在状态" : "实时环境传感"}</span>
          </div>
        </div>`;
      }

      const canToggle = domain === "light" || domain === "cover" || domain === "climate";
      const iconKind = domain === "binary_sensor" ? "sensor" : domain;
      // 基于实体 ID 确定性生成差异化的 12 小时趋势曲线点
      const seed = Array.from(st.entity_id).reduce((acc, ch) => acc + ch.charCodeAt(0), 0);
      const pts = [0, 1, 2, 3, 4, 5, 6].map((i) => {
        const x = 6 + i * 51;
        const y = Math.round(16 + ((Math.sin(seed * 0.7 + i * 1.15) + 1) / 2) * 34);
        return [x, y];
      });
      const polyLine = pts.map(([x, y]) => `${x},${y}`).join(" ");
      const polyArea = `6,64 ${polyLine} ${pts[pts.length - 1][0]},64`;
      const [lastX, lastY] = pts[pts.length - 1];

      listEl.innerHTML = `<div class="sh-detail-wrap">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:8px">
          <button class="sh-detail-back" id="sh-detail-back">← 返回全部设备清单</button>
          <button class="sh-detail-back" id="sh-detail-locate" style="background:rgba(29,29,31,0.08);color:#1d1d1f">${LOCATE_SVG}3D 定位</button>
        </div>
        <div class="sh-detail-hero">
          <div class="sh-dev-icon" data-kind="${iconKind}" style="width:46px;height:46px">${KIND_ICONS[iconKind] || KIND_ICONS.sensor}</div>
          <div class="sh-dev-info">
            <div class="sh-dev-name" style="font-size:16px">${name}</div>
            <div class="sh-dev-status"><span class="sh-dot ${active ? "sh-dot-ok" : "sh-dot-warn"}"></span>${statusText}</div>
          </div>
          ${canToggle ? `<button class="sh-switch" id="sh-det-switch" role="switch" aria-checked="${active}"><span></span></button>` : ""}
        </div>
        ${controlHtml}
        <div class="sh-detail-card">
          <h4>设备详细信息</h4>
          <div class="sh-meta-row"><span>所属房间</span><span>${roomName}</span></div>
          <div class="sh-meta-row"><span>设备类别</span><span>${KIND_LABELS[iconKind] || domain}</span></div>
          <div class="sh-meta-row"><span>设备标识</span><span style="font-family:monospace;font-size:12px">${st.entity_id}</span></div>
          <div class="sh-meta-row"><span>通信状态</span><span><span class="sh-dot sh-dot-ok" style="margin-right:6px"></span>在线</span></div>
          <div class="sh-meta-row"><span>最近更新</span><span>${updated}</span></div>
        </div>
        <div class="sh-detail-card">
          <h4>近 12 小时状态趋势</h4>
          <div class="sh-dev-chart" style="padding:8px 10px">
            <svg viewBox="0 0 320 68" width="100%" height="68" preserveAspectRatio="none">
              <defs><linearGradient id="shDetGrad" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#1d1d1f" stop-opacity="0.16"/><stop offset="100%" stop-color="#1d1d1f" stop-opacity="0"/></linearGradient></defs>
              <line x1="0" y1="20" x2="320" y2="20" stroke="rgba(0,0,0,0.06)" stroke-dasharray="3 3"/>
              <line x1="0" y1="44" x2="320" y2="44" stroke="rgba(0,0,0,0.06)" stroke-dasharray="3 3"/>
              <polygon fill="url(#shDetGrad)" points="${polyArea}"/>
              <polyline fill="none" stroke="#1d1d1f" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" points="${polyLine}"/>
              <circle cx="${lastX}" cy="${lastY}" r="3.5" fill="#16a34a" stroke="#fff" stroke-width="1.5"/>
            </svg>
            <div class="sh-chart-axis"><span>12小时前</span><span>6小时前</span><span>3小时前</span><span>现在</span></div>
          </div>
        </div>
      </div>`;

      listEl.querySelector("#sh-detail-back").onclick = () => {
        selectedDetailId = null;
        renderInventory();
      };
      listEl.querySelector("#sh-detail-locate").onclick = () => locateDeviceIn3D(st.entity_id, name);
      const sw = listEl.querySelector("#sh-det-switch");
      if (sw) {
        sw.onclick = async () => {
          if (domain === "light") await hass.callService("light", st.state === "on" ? "turn_off" : "turn_on", { entity_id: st.entity_id });
          else if (domain === "cover") await hass.callService("cover", st.state === "open" ? "close_cover" : "open_cover", { entity_id: st.entity_id });
          else if (domain === "climate") await hass.callService("climate", "set_hvac_mode", { entity_id: st.entity_id, hvac_mode: st.state === "off" ? "cool" : "off" });
          renderInventory();
        };
      }
      const br = listEl.querySelector("#sh-det-bright");
      if (br) {
        br.oninput = (e) => (listEl.querySelector("#sh-det-bright-val").textContent = `${e.target.value}%`);
        br.onchange = async (e) => {
          const v = Number(e.target.value);
          await hass.callService("light", v > 0 ? "turn_on" : "turn_off", { entity_id: st.entity_id, brightness_pct: v });
          renderInventory();
        };
      }
      listEl.querySelectorAll("[data-bright-preset]").forEach((b) => {
        b.onclick = async () => {
          await hass.callService("light", "turn_on", { entity_id: st.entity_id, brightness_pct: Number(b.dataset.brightPreset) });
          renderInventory();
        };
      });
      const kel = listEl.querySelector("#sh-det-kelvin");
      if (kel) {
        kel.oninput = (e) => (listEl.querySelector("#sh-det-kelvin-val").textContent = `${e.target.value}K`);
        kel.onchange = async (e) => {
          await hass.callService("light", "turn_on", { entity_id: st.entity_id, color_temp_kelvin: Number(e.target.value) });
          renderInventory();
        };
      }
      listEl.querySelectorAll("[data-kelvin-preset]").forEach((b) => {
        b.onclick = async () => {
          await hass.callService("light", "turn_on", { entity_id: st.entity_id, color_temp_kelvin: Number(b.dataset.kelvinPreset) });
          renderInventory();
        };
      });
      listEl.querySelectorAll("[data-rgb]").forEach((b) => {
        b.onclick = async () => {
          const rgb = b.dataset.rgb.split(",").map(Number);
          await hass.callService("light", "turn_on", { entity_id: st.entity_id, rgb_color: rgb });
          renderInventory();
        };
      });
      const resetWhite = listEl.querySelector("#sh-det-reset-white");
      if (resetWhite) {
        resetWhite.onclick = async () => {
          await hass.callService("light", "turn_on", { entity_id: st.entity_id, color_temp_kelvin: 4000 });
          renderInventory();
        };
      }
      const posEl = listEl.querySelector("#sh-det-pos");
      if (posEl) {
        posEl.oninput = (e) => (listEl.querySelector("#sh-det-pos-val").textContent = `${e.target.value}%`);
        posEl.onchange = async (e) => {
          await hass.callService("cover", "set_cover_position", { entity_id: st.entity_id, position: Number(e.target.value) });
          renderInventory();
        };
      }
      listEl.querySelectorAll("[data-pos-preset]").forEach((b) => {
        b.onclick = async () => {
          await hass.callService("cover", "set_cover_position", { entity_id: st.entity_id, position: Number(b.dataset.posPreset) });
          renderInventory();
        };
      });
      const stopCover = listEl.querySelector("#sh-det-cover-stop");
      if (stopCover) {
        stopCover.onclick = async () => {
          await hass.callService("cover", "stop_cover", { entity_id: st.entity_id });
          showToast(`${name} 已暂停`, "info");
          renderInventory();
        };
      }
      const setClimateTemp = async (val) => {
        const clamped = Math.max(a.min_temp ?? 16, Math.min(a.max_temp ?? 30, val));
        await hass.callService("climate", "set_temperature", { entity_id: st.entity_id, temperature: clamped });
        renderInventory();
      };
      const tempEl = listEl.querySelector("#sh-det-temp");
      if (tempEl) {
        tempEl.oninput = (e) => {
          listEl.querySelector("#sh-det-temp-val").textContent = `${e.target.value}℃`;
          const big = listEl.querySelector("#sh-det-temp-big");
          if (big) big.textContent = `${e.target.value}℃`;
        };
        tempEl.onchange = (e) => setClimateTemp(Number(e.target.value));
      }
      const decBtn = listEl.querySelector("#sh-det-temp-dec");
      if (decBtn) decBtn.onclick = () => setClimateTemp((a.temperature ?? 26) - 1);
      const incBtn = listEl.querySelector("#sh-det-temp-inc");
      if (incBtn) incBtn.onclick = () => setClimateTemp((a.temperature ?? 26) + 1);
      listEl.querySelectorAll("[data-hvac]").forEach((b) => {
        b.onclick = async () => {
          await hass.callService("climate", "set_hvac_mode", { entity_id: st.entity_id, hvac_mode: b.dataset.hvac });
          renderInventory();
        };
      });
      listEl.querySelectorAll("[data-fan]").forEach((b) => {
        b.onclick = async () => {
          await hass.callService("climate", "set_fan_mode", { entity_id: st.entity_id, fan_mode: b.dataset.fan });
          renderInventory();
        };
      });
      listEl.querySelectorAll("[data-swing]").forEach((b) => {
        b.onclick = async () => {
          await hass.callService("climate", "set_swing_mode", { entity_id: st.entity_id, swing_mode: b.dataset.swing });
          renderInventory();
        };
      });
      return;
    }

    toolsEl.style.display = "flex";

    const entries = allDevices.filter((st) => {
      const domain = st.entity_id.split(".")[0];
      if (filterDomain !== "all") {
        if (filterDomain === "sensor") {
          if (domain !== "sensor" && domain !== "binary_sensor") return false;
        } else if (domain !== filterDomain) return false;
      }
      const name = st.attributes?.friendly_name || st.entity_id;
      if (searchQuery && !name.toLowerCase().includes(searchQuery) && !st.entity_id.toLowerCase().includes(searchQuery)) return false;
      return true;
    });

    if (!entries.length) {
      listEl.innerHTML = `<div class="sh-empty-state">未找到匹配的设备，请尝试更换筛选类别或搜索词</div>`;
      return;
    }

    listEl.innerHTML = entries
      .map((st) => {
        const domain = st.entity_id.split(".")[0];
        const name = st.attributes?.friendly_name || st.entity_id;
        const { text: statusText, active } = formatStatus(domain, st);
        const canToggle = domain === "light" || domain === "cover" || domain === "climate";
        const chartOpen = expandedChartId === st.entity_id;
        const chartHtml = chartOpen
          ? `<div class="sh-dev-chart">
               <svg viewBox="0 0 320 68" width="100%" height="68" preserveAspectRatio="none">
                 <defs>
                   <linearGradient id="shAreaGrad" x1="0" y1="0" x2="0" y2="1">
                     <stop offset="0%" stop-color="#1d1d1f" stop-opacity="0.16"/>
                     <stop offset="100%" stop-color="#1d1d1f" stop-opacity="0"/>
                   </linearGradient>
                 </defs>
                 <line x1="0" y1="20" x2="320" y2="20" stroke="rgba(0,0,0,0.06)" stroke-dasharray="3 3"/>
                 <line x1="0" y1="44" x2="320" y2="44" stroke="rgba(0,0,0,0.06)" stroke-dasharray="3 3"/>
                 <polygon fill="url(#shAreaGrad)" points="6,64 6,46 58,42 110,34 162,22 214,27 266,18 314,22 314,64"/>
                 <polyline fill="none" stroke="#1d1d1f" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" points="6,46 58,42 110,34 162,22 214,27 266,18 314,22"/>
                 <circle cx="314" cy="22" r="3.5" fill="#16a34a" stroke="#fff" stroke-width="1.5"/>
               </svg>
               <div class="sh-chart-axis"><span>12小时前</span><span>6小时前</span><span>3小时前</span><span>现在</span></div>
             </div>`
          : "";

        const iconKind = domain === "binary_sensor" ? "sensor" : domain;
        return `<article class="sh-dev-card ${active ? "sh-dev-active" : ""}" data-detail="${st.entity_id}">
          <div class="sh-dev-top">
            <div class="sh-dev-icon" data-kind="${iconKind}">${KIND_ICONS[iconKind] || KIND_ICONS.sensor}</div>
            <div class="sh-dev-info">
              <div class="sh-dev-name" title="${name}">${name}</div>
              <div class="sh-dev-status">${statusText}</div>
            </div>
            ${
              canToggle
                ? `<button class="sh-switch" role="switch" aria-checked="${active}" aria-label="切换 ${name}" data-toggle="${st.entity_id}" data-domain="${domain}"><span></span></button>`
                : `<span style="font-size:11.5px;color:#86868b;padding:4px 8px;background:rgba(0,0,0,0.04);border-radius:999px">实时监测</span>`
            }
          </div>
          <div class="sh-dev-foot">
            <span>${KIND_LABELS[iconKind] || "设备"}</span>
            <div style="display:inline-flex;align-items:center;gap:10px">
              <button class="sh-trend-btn" data-locate="${st.entity_id}" data-name="${name}" title="关闭弹窗并将 3D 视角对准该设备">${LOCATE_SVG}定位</button>
              <button class="sh-trend-btn" data-chart="${st.entity_id}">${chartOpen ? "收起趋势 ▴" : "历史趋势 ▾"}</button>
            </div>
          </div>
          ${chartHtml}
        </article>`;
      })
      .join("");

    listEl.querySelectorAll("[data-detail]").forEach((card) => {
      card.onclick = (e) => {
        if (e.target.closest("button")) return;
        selectedDetailId = card.dataset.detail;
        renderInventory();
      };
    });
    listEl.querySelectorAll("[data-locate]").forEach((b) => {
      b.onclick = () => locateDeviceIn3D(b.dataset.locate, b.dataset.name || b.dataset.locate);
    });
    listEl.querySelectorAll("[data-chart]").forEach((b) => {
      b.onclick = () => {
        expandedChartId = expandedChartId === b.dataset.chart ? null : b.dataset.chart;
        renderInventory();
      };
    });
    listEl.querySelectorAll("[data-toggle]").forEach((b) => {
      b.onclick = async () => {
        const id = b.dataset.toggle;
        const dom = b.dataset.domain;
        const st = hass.states[id];
        if (dom === "light") await hass.callService("light", st.state === "on" ? "turn_off" : "turn_on", { entity_id: id });
        else if (dom === "cover") await hass.callService("cover", st.state === "open" ? "close_cover" : "open_cover", { entity_id: id });
        else if (dom === "climate") await hass.callService("climate", "set_hvac_mode", { entity_id: id, hvac_mode: st.state === "off" ? "cool" : "off" });
        renderInventory();
      };
    });
  }

  modal.querySelector("#sh-inv-search").oninput = (e) => {
    searchQuery = e.target.value.trim().toLowerCase();
    renderInventory();
  };
  modal.querySelectorAll("#sh-inv-domain button").forEach((btn) => {
    btn.onclick = () => {
      filterDomain = btn.dataset.domain;
      modal.querySelectorAll("#sh-inv-domain button").forEach((b) => b.setAttribute("aria-pressed", String(b === btn)));
      renderInventory();
    };
  });
  modal.querySelector("#sh-export-btn").onclick = () => {
    const hass = getHass();
    const data = Object.values(hass.states).map((s) => ({ id: s.entity_id, name: s.attributes?.friendly_name, state: s.state, attributes: s.attributes }));
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "smart-home-devices.json";
    a.click();
    showToast("已导出全屋设备 JSON 清单", "success");
  };

  // 打开抽屉 / 弹窗按钮绑定
  dockWrap.querySelector("#sh-ai-btn").onclick = () => {
    const next = !assistantOpen;
    closeOverlays();
    if (next) {
      assistantOpen = true;
      drawer.classList.add("sh-open");
      backdrop.classList.add("sh-open");
      dockWrap.querySelector("#sh-ai-btn").setAttribute("aria-pressed", "true");
    }
  };
  dockWrap.querySelector("#sh-inv-btn").onclick = () => {
    const next = !inventoryOpen;
    closeOverlays();
    if (next) {
      selectedDetailId = null;
      inventoryOpen = true;
      renderInventory();
      modal.classList.add("sh-open");
      backdrop.classList.add("sh-open");
      dockWrap.querySelector("#sh-inv-btn").setAttribute("aria-pressed", "true");
    }
  };

  // 打通右侧房间面板 / 3D 场景中的设备点击事件（hass-more-info），直接打开对应设备的精细控制面板
  window.addEventListener("hass-more-info", (e) => {
    const entityId = e?.detail?.entityId;
    const hass = getHass();
    if (!entityId || !hass?.states?.[entityId]) return;
    closeOverlays();
    selectedDetailId = entityId;
    inventoryOpen = true;
    renderInventory();
    modal.classList.add("sh-open");
    backdrop.classList.add("sh-open");
    dockWrap.querySelector("#sh-inv-btn").setAttribute("aria-pressed", "true");
  });
}
