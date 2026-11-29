/**
 * 展示层唯一后端通信出口（HTTP + WS），严格对齐 docs/api-contract.md。
 * 归属：组长（后续将 preview/smart-home-adapter.js 中真实后端逻辑平滑迁移至此，剥离 Mock 业务规则）。
 */
export const API_ENDPOINTS = {
  login: "/api/auth/login",
  me: "/api/auth/me",
  floorplan: "/api/floorplan",
  rooms: "/api/rooms",
  furnitureTypes: "/api/furniture-types",
  furniture: "/api/furniture",
  furnitureExport: "/api/furniture/export",
  furnitureImport: "/api/furniture/import",
  devices: "/api/devices",
  deviceCommand: (id) => `/api/devices/${encodeURIComponent(id)}/commands`,
  deviceLogs: (id) => `/api/devices/${encodeURIComponent(id)}/state-logs`,
  scenes: "/api/scenes",
  sceneTrigger: (id) => `/api/scenes/${encodeURIComponent(id)}/trigger`,
  envLatest: "/api/env/latest",
  adaptiveStatus: "/api/adaptive/status",
  adaptiveConfig: "/api/adaptive/config",
  adaptiveRelease: "/api/adaptive/override/release",
  nlCommand: "/api/nl-command",
  wsState: "/ws/state",
};
