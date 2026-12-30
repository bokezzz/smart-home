/**
 * 展示层唯一后端通信出口（HTTP + WS），严格对齐 docs/api-contract.md（v3.0 用电安全聚焦版）。
 * 归属：组长
 */
export const API_ENDPOINTS = {
  login: "/api/auth/login",
  me: "/api/auth/me",
  floorplan: "/api/floorplan",
  floorplanPresets: "/api/floorplan/presets",
  activateFloorplanPreset: (id) => `/api/floorplan/presets/${encodeURIComponent(id)}/activate`,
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
  powerSummary: "/api/power/summary",
  powerConfig: "/api/power/config",
  envLatest: "/api/env/latest",
  roomOccupancy: (roomId) => `/api/env/rooms/${encodeURIComponent(roomId)}/occupancy`,
  adaptiveStatus: "/api/adaptive/status",
  adaptiveConfig: "/api/adaptive/config",
  adaptiveRelease: "/api/adaptive/override/release",
  wsState: "/ws/state",
};
