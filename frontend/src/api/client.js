/**
 * 展示层统一 HTTP + WebSocket 客户端（严格遵循 docs/api-contract.md v3.0）。
 * 严禁在前端编写温控或过载业务规则，所有状态与拦截结果一律以服务端为准。
 */
import { API_ENDPOINTS } from "./endpoints.js";

function authHeaders() {
  const token = localStorage.getItem("smarthome.token");
  return token ? { Authorization: `Bearer ${token}` } : {};
}

export function genRequestId() {
  return `req-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

async function request(url, options = {}) {
  const resp = await fetch(url, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...authHeaders(),
      ...(options.headers || {}),
    },
  });
  if (resp.status === 401) {
    localStorage.removeItem("smarthome.token");
    if (typeof window !== "undefined") {
      window.dispatchEvent(new CustomEvent("smarthome:unauthorized"));
    }
    const err = new Error("登录状态已失效，请重新登录");
    err.status = 401;
    throw err;
  }
  if (!resp.ok) {
    const err = new Error(`请求失败 (HTTP ${resp.status})`);
    err.status = resp.status;
    throw err;
  }
  const body = await resp.json();
  return body;
}

export const apiClient = {
  login: (username, password) =>
    request(API_ENDPOINTS.login, {
      method: "POST",
      body: JSON.stringify({ username, password }),
    }),
  getMe: () => request(API_ENDPOINTS.me),
  getFloorplan: () => request(API_ENDPOINTS.floorplan),
  listFloorplanPresets: () => request(API_ENDPOINTS.floorplanPresets),
  activateFloorplanPreset: (presetId) =>
    request(API_ENDPOINTS.activateFloorplanPreset(presetId), { method: "POST", body: JSON.stringify({}) }),
  saveFloorplan: (payload) =>
    request(API_ENDPOINTS.floorplan, { method: "PUT", body: JSON.stringify(payload) }),
  listRooms: () => request(API_ENDPOINTS.rooms),
  createRoom: (data) =>
    request(API_ENDPOINTS.rooms, { method: "POST", body: JSON.stringify(data) }),
  listFurnitureTypes: () => request(API_ENDPOINTS.furnitureTypes),
  listFurniture: (params = {}) => {
    const qs = new URLSearchParams(
      Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== "")
    ).toString();
    return request(qs ? `${API_ENDPOINTS.furniture}?${qs}` : API_ENDPOINTS.furniture);
  },
  createFurniture: (data) =>
    request(API_ENDPOINTS.furniture, { method: "POST", body: JSON.stringify(data) }),
  updateFurniture: (id, data) =>
    request(`${API_ENDPOINTS.furniture}/${encodeURIComponent(id)}`, {
      method: "PUT",
      body: JSON.stringify(data),
    }),
  deleteFurniture: (id) =>
    request(`${API_ENDPOINTS.furniture}/${encodeURIComponent(id)}`, { method: "DELETE" }),
  exportFurnitureUrl: (format = "json") =>
    `${API_ENDPOINTS.furnitureExport}?format=${encodeURIComponent(format)}`,
  exportFurniture: async (format = "json") => {
    const resp = await fetch(
      `${API_ENDPOINTS.furnitureExport}?format=${encodeURIComponent(format)}`,
      { headers: { ...authHeaders() } }
    );
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    return resp.blob();
  },
  importFurniture: (format, content) =>
    request(API_ENDPOINTS.furnitureImport, {
      method: "POST",
      body: JSON.stringify({ format, content }),
    }),
  listDevices: () => request(API_ENDPOINTS.devices),
  sendCommand: (deviceId, capability, value) =>
    request(API_ENDPOINTS.deviceCommand(deviceId), {
      method: "POST",
      body: JSON.stringify({
        deviceId,
        capability,
        value,
        requestId: genRequestId(),
      }),
    }),
  getDeviceLogs: (deviceId, limit = 50) =>
    request(`${API_ENDPOINTS.deviceLogs(deviceId)}?limit=${limit}`),
  getPowerSummary: () => request(API_ENDPOINTS.powerSummary),
  getPowerConfig: () => request(API_ENDPOINTS.powerConfig),
  updatePowerConfig: (config) =>
    request(API_ENDPOINTS.powerConfig, { method: "PUT", body: JSON.stringify(config) }),
  listScenes: () => request(API_ENDPOINTS.scenes),
  createScene: (payload) =>
    request(API_ENDPOINTS.scenes, { method: "POST", body: JSON.stringify(payload) }),
  updateScene: (id, payload) =>
    request(`${API_ENDPOINTS.scenes}/${encodeURIComponent(id)}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  deleteScene: (id) =>
    request(`${API_ENDPOINTS.scenes}/${encodeURIComponent(id)}`, {
      method: "DELETE",
    }),
  triggerScene: (id) =>
    request(API_ENDPOINTS.sceneTrigger(id), { method: "POST", body: JSON.stringify({}) }),
  getEnvLatest: () => request(API_ENDPOINTS.envLatest),
  setRoomOccupancy: (roomId, occupied) =>
    request(API_ENDPOINTS.roomOccupancy(roomId), {
      method: "PUT",
      body: JSON.stringify({ occupied: Boolean(occupied) }),
    }),
  getAdaptiveStatus: () => request(API_ENDPOINTS.adaptiveStatus),
  releaseAdaptiveOverride: (roomId) =>
    request(API_ENDPOINTS.adaptiveRelease, {
      method: "POST",
      body: JSON.stringify({ room_id: roomId }),
    }),
};

export function connectStateWebSocket(onEvent, onStatusChange) {
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  let ws = null;
  let closed = false;
  let retryDelay = 1000;

  function open() {
    if (closed) return;
    const token = localStorage.getItem("smarthome.token");
    const qs = token ? `?token=${encodeURIComponent(token)}` : "";
    const wsUrl = `${proto}//${window.location.host}${API_ENDPOINTS.wsState}${qs}`;
    ws = new WebSocket(wsUrl);
    ws.onopen = () => {
      retryDelay = 1000;
      onStatusChange?.("connected");
    };
    ws.onmessage = (evt) => {
      try {
        const msg = JSON.parse(evt.data);
        onEvent?.(msg);
      } catch {
        // 忽略非 JSON 心跳帧
      }
    };
    ws.onclose = () => {
      onStatusChange?.("disconnected");
      if (!closed) {
        setTimeout(open, retryDelay);
        retryDelay = Math.min(retryDelay * 2, 15000);
      }
    };
    ws.onerror = () => {
      ws?.close();
    };
  }

  open();
  return () => {
    closed = true;
    ws?.close();
  };
}
