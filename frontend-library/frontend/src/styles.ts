import { css } from "lit";

/** Restrained Liquid Glass UI tokens (over warm cardboard 3D stage). */
export const tokens = css`
  :host {
    --fp3d-bg: #f5f5f7;
    --fp3d-bg2: #ebebf0;
    --fp3d-chrome: rgba(255, 255, 255, 0.54);
    --fp3d-chrome-solid: rgba(255, 255, 255, 0.72);
    --fp3d-panel: rgba(255, 255, 255, 0.72);
    --fp3d-glass-blur: saturate(180%) blur(22px);
    --fp3d-glass-border: rgba(255, 255, 255, 0.72);
    --fp3d-glass-specular: inset 0 1px 0 rgba(255, 255, 255, 0.92), inset 0 -0.5px 0 rgba(0, 0, 0, 0.04);
    --fp3d-line: rgba(0, 0, 0, 0.08);
    --fp3d-text: #1d1d1f;
    --fp3d-muted: #6e6e73;
    --fp3d-accent: #1d1d1f;
    --fp3d-accent-text: #ffffff;
    --fp3d-soft: #86868b;
    --fp3d-warm: #d97706;
    --fp3d-danger: #d93025;
    --fp3d-shadow: 0 8px 28px rgba(0, 0, 0, 0.07), 0 1px 3px rgba(0, 0, 0, 0.04);
    --fp3d-font: -apple-system, BlinkMacSystemFont, "SF Pro Text", "PingFang SC", "Helvetica Neue", system-ui, sans-serif;
    --fp3d-title-font: -apple-system, BlinkMacSystemFont, "SF Pro Display", "PingFang SC", "Helvetica Neue", system-ui, sans-serif;
    color-scheme: light;
    font-family: var(--fp3d-font);
    font-variant-numeric: tabular-nums;
    color: var(--fp3d-text);
  }
`;

/** Segmented buttons, chips and form controls — Liquid Glass surfaces. */
export const controls = css`
  .fp3d-seg {
    display: inline-flex;
    padding: 3px;
    gap: 2px;
    border-radius: 999px;
    background: var(--fp3d-chrome);
    -webkit-backdrop-filter: var(--fp3d-glass-blur);
    backdrop-filter: var(--fp3d-glass-blur);
    border: 1px solid var(--fp3d-glass-border);
    box-shadow: var(--fp3d-glass-specular), var(--fp3d-shadow);
  }
  .fp3d-seg button,
  .fp3d-chip {
    font: inherit;
    font-size: 13px;
    font-weight: 500;
    letter-spacing: -0.01em;
    border: none;
    background: none;
    color: var(--fp3d-muted);
    padding: 6px 13px;
    border-radius: 999px;
    cursor: pointer;
    white-space: nowrap;
    min-height: 32px;
    transition: background-color 180ms cubic-bezier(0.22, 1, 0.36, 1), color 180ms ease, transform 140ms cubic-bezier(0.22, 1, 0.36, 1);
  }
  .fp3d-seg button:hover:not(:disabled):not([aria-pressed="true"]),
  .fp3d-chip:hover:not(:disabled):not([aria-pressed="true"]) {
    color: var(--fp3d-text);
    background: rgba(255, 255, 255, 0.45);
  }
  .fp3d-seg button:active:not(:disabled),
  .fp3d-chip:active:not(:disabled),
  .fp3d-btn:active:not(:disabled) {
    transform: scale(0.97);
  }
  .fp3d-seg button[aria-pressed="true"],
  .fp3d-chip[aria-pressed="true"] {
    background: rgba(255, 255, 255, 0.92);
    color: var(--fp3d-text);
    font-weight: 600;
    box-shadow: 0 2px 10px rgba(0, 0, 0, 0.08), inset 0 1px 0 rgba(255, 255, 255, 1);
  }
  .fp3d-seg button:disabled {
    opacity: 0.38;
    cursor: default;
  }
  .fp3d-chip {
    background: var(--fp3d-chrome);
    -webkit-backdrop-filter: var(--fp3d-glass-blur);
    backdrop-filter: var(--fp3d-glass-blur);
    color: var(--fp3d-text);
    border: 1px solid var(--fp3d-glass-border);
    box-shadow: var(--fp3d-glass-specular), var(--fp3d-shadow);
  }
  button:focus-visible,
  input:focus-visible,
  select:focus-visible {
    outline: 2px solid rgba(29, 29, 31, 0.45);
    outline-offset: 2px;
  }
  .fp3d-btn {
    font: inherit;
    font-size: 13px;
    font-weight: 500;
    border: 1px solid var(--fp3d-line);
    background: rgba(255, 255, 255, 0.65);
    -webkit-backdrop-filter: blur(12px);
    backdrop-filter: blur(12px);
    color: var(--fp3d-text);
    border-radius: 10px;
    padding: 6px 12px;
    cursor: pointer;
    min-height: 32px;
    transition: background-color 160ms ease, border-color 160ms ease, transform 140ms ease;
  }
  @media (prefers-reduced-motion: reduce) {
    .fp3d-seg button,
    .fp3d-chip,
    .fp3d-btn {
      transition: none;
    }
    .fp3d-seg button:active,
    .fp3d-chip:active,
    .fp3d-btn:active {
      transform: none;
    }
  }
  .fp3d-btn:hover {
    border-color: var(--fp3d-accent);
  }
  .fp3d-btn.fp3d-danger {
    color: var(--fp3d-danger);
  }
  .fp3d-btn.fp3d-primary {
    background: var(--fp3d-accent);
    color: var(--fp3d-accent-text);
    border-color: transparent;
  }
  .fp3d-field {
    display: grid;
    gap: 4px;
    font-size: 12px;
    color: var(--fp3d-muted);
  }
  .fp3d-field input,
  .fp3d-field select {
    font: inherit;
    font-size: 14px;
    color: var(--fp3d-text);
    background: rgba(255, 255, 255, 0.68);
    border: 1px solid rgba(0, 0, 0, 0.12);
    border-radius: 10px;
    padding: 7px 10px;
    min-width: 0;
  }
  .fp3d-field input[type="range"] {
    padding: 0;
    accent-color: var(--fp3d-accent);
  }
  /* a colour picker shows its colour as a full swatch, not a line inside the text field's padding */
  .fp3d-field input[type="color"] {
    padding: 3px;
    height: 36px;
    width: 100%;
    cursor: pointer;
  }
  .fp3d-field select option,
  select option {
    /* the opened list keeps the dark look (else light text on the browser's white list) */
    background: var(--fp3d-chrome-solid);
    color: var(--fp3d-text);
  }
  /* the group titles of an opened list (the styles): dark too, else a white bar with light text */
  .fp3d-field select optgroup,
  select optgroup {
    background: var(--fp3d-chrome-solid);
    color: var(--fp3d-accent);
    font-style: normal;
    font-weight: 700;
  }
  /* a list to edit line by line (a module's sentences): ✕ per line, a field to add one */
  .fp3d-lines {
    display: grid;
    gap: 4px;
    font-size: 12px;
    color: var(--fp3d-muted);
  }
  .fp3d-lines-row {
    display: flex;
    align-items: center;
    gap: 6px;
    padding: 4px 4px 4px 9px;
    border: 1px solid var(--fp3d-line);
    border-radius: 8px;
    font-size: 14px;
    color: var(--fp3d-text);
  }
  .fp3d-lines-row span {
    flex: 1;
    min-width: 0;
    overflow-wrap: anywhere;
  }
  .fp3d-lines-row button {
    border: 0;
    background: none;
    color: var(--fp3d-muted);
    font: inherit;
    cursor: pointer;
    padding: 2px 8px;
    border-radius: 6px;
  }
  .fp3d-lines-row button:hover:not(:disabled) {
    color: var(--fp3d-danger);
  }
  .fp3d-lines-add {
    display: flex;
    gap: 6px;
  }
  .fp3d-lines-add input {
    flex: 1;
    min-width: 0;
    font: inherit;
    font-size: 14px;
    color: var(--fp3d-text);
    background: rgba(255, 255, 255, 0.04);
    border: 1px solid var(--fp3d-line);
    border-radius: 8px;
    padding: 7px 9px;
  }
  /* fingers need 40 px */
  @media (pointer: coarse) {
    .fp3d-seg button,
    .fp3d-chip,
    .fp3d-btn {
      min-height: 40px;
    }
  }
`;
