/**
 * SmartHomeAdapter — NeonPlan 3D 前端 ↔ 自研 FastAPI 后端通信适配层（Adapter Pattern）
 *
 * 严格遵循 docs/api-contract.md 契约规范：
 * - 支持双模式无缝切换：
 *   1. Mock 模式（默认，后端未启动时）：使用本地演示数据，并把平面图变更缓存到 localStorage
 *   2. Backend 真实后端模式（URL 传入 ?api=http://localhost:8000 或将 DEFAULT_API_BASE 设为后端地址）：
 *      - GET/PUT /api/floorplan          读写平面图 JSON
 *      - GET /api/devices                拉取设备列表与状态
 *      - POST /api/devices/{id}/commands 下发控制指令（四元组：deviceId/capability/value/requestId）
 *      - GET /api/devices/{id}/state-logs 拉取设备历史曲线
 *      - GET /api/furniture-types        拉取配置驱动的设备能力元数据
 *      - GET/POST /api/scenes & trigger  一键场景与动态温控调节依据
 *      - GET /api/env/latest             拉取室内外环境数据
 *      - POST /api/nl-command            E3 自然语言控制
 *      - POST /api/assistant/chat        E4 多轮智能管家对话
 *      - WS /ws/state                    实时状态推送（带指数退避重连）
 */

const STORAGE_FLOORPLAN_KEY = "smarthome.floorplan.apt140.v3";

function genRequestId() {
  return `req-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

/**
 * 将 NeonPlan 3D 的 HA 风格服务调用 (domain, service, data)
 * 翻译为 docs/api-contract.md 规定的标准四元组命令列表：
 * [{ deviceId, capability, value, requestId }]
 */
export function translateServiceToCommands(domain, service, data = {}) {
  const ids = [].concat(data?.entity_id ?? []);
  const commands = [];

  for (const deviceId of ids) {
    if (service === "turn_on") {
      commands.push({ deviceId, capability: "power", value: true, requestId: genRequestId() });
      if (domain === "light") {
        if (data.brightness_pct !== undefined) {
          commands.push({ deviceId, capability: "brightness", value: data.brightness_pct, requestId: genRequestId() });
        }
        if (data.color_temp_kelvin !== undefined) {
          commands.push({ deviceId, capability: "color_temp", value: data.color_temp_kelvin, requestId: genRequestId() });
        }
        if (data.rgb_color) {
          commands.push({ deviceId, capability: "rgb_color", value: data.rgb_color, requestId: genRequestId() });
        }
      }
    } else if (service === "turn_off") {
      commands.push({ deviceId, capability: "power", value: false, requestId: genRequestId() });
    } else if (service === "toggle") {
      commands.push({ deviceId, capability: "power", value: "toggle", requestId: genRequestId() });
    } else if (service === "open_cover") {
      commands.push({ deviceId, capability: "position", value: 100, requestId: genRequestId() });
    } else if (service === "close_cover") {
      commands.push({ deviceId, capability: "position", value: 0, requestId: genRequestId() });
    } else if (service === "set_cover_position") {
      commands.push({ deviceId, capability: "position", value: data.position, requestId: genRequestId() });
    } else if (service === "set_temperature") {
      commands.push({ deviceId, capability: "target_temp", value: data.temperature, requestId: genRequestId() });
    } else if (service === "set_hvac_mode") {
      commands.push({ deviceId, capability: "mode", value: data.hvac_mode, requestId: genRequestId() });
    } else if (service === "media_play_pause") {
      commands.push({ deviceId, capability: "media_state", value: "toggle", requestId: genRequestId() });
    } else if (service === "volume_set") {
      commands.push({ deviceId, capability: "volume", value: data.volume_level, requestId: genRequestId() });
    }
  }
  return commands;
}

/**
 * 将后端 /api/devices 或 WS /ws/state 返回的标准设备状态
 * 投影合并回 NeonPlan 3D 渲染所需的 hass.states 结构
 */
export function applyDeviceStateToHass(states, devicePayload) {
  const id = devicePayload.deviceId || devicePayload.device_id;
  if (!id) return states;

  const prev = states[id] || { entity_id: id, state: "off", attributes: { friendly_name: devicePayload.name || id } };
  const attrs = { ...(prev.attributes || {}) };
  const st = devicePayload.state || {};
  let mainState = prev.state;

  if (devicePayload.online === false) {
    mainState = "unavailable";
  } else {
    if ("power" in st) mainState = st.power ? "on" : "off";
    if ("mode" in st) mainState = st.mode;
    if ("target_temp" in st) attrs.temperature = st.target_temp;
    if ("brightness" in st) attrs.brightness = Math.round((Number(st.brightness) / 100) * 255);
    if ("color_temp" in st) attrs.color_temp_kelvin = st.color_temp;
    if ("rgb_color" in st) attrs.rgb_color = st.rgb_color;
    if ("position" in st) {
      attrs.current_position = st.position;
      mainState = Number(st.position) > 0 ? "open" : "closed";
    }
    if ("volume" in st) attrs.volume_level = st.volume;
    if ("value" in st) mainState = String(st.value);
  }

  return {
    ...states,
    [id]: {
      ...prev,
      state: mainState,
      attributes: attrs,
      last_updated: devicePayload.updated_at || new Date().toISOString(),
    },
  };
}

export class SmartHomeAdapter {
  /**
   * @param {Object} options
   * @param {string|null} options.apiBase 例如 "http://localhost:8000"；传 null 表示本地 Mock 模式
   * @param {function} options.onStateEvent WS 收到后端推送事件时的回调
   * @param {function} options.onToast 前端统一提示回调 (message, type)
   */
  constructor({ apiBase = null, onStateEvent = null, onToast = null } = {}) {
    this.apiBase = apiBase ? apiBase.replace(/\/+$/, "") : null;
    this.useBackend = Boolean(this.apiBase);
    this.token = localStorage.getItem("smarthome.token") || null;
    this.onStateEvent = onStateEvent;
    this.onToast = onToast || ((msg, type) => console.log(`[SmartHome ${type || "info"}]`, msg));
    this.ws = null;
    this.wsRetryMs = 1000;
  }

  async request(path, { method = "GET", body = undefined, timeoutMs = 5000 } = {}) {
    if (!this.useBackend) {
      throw new Error("当前处于本地 Mock 模式，未配置后端地址");
    }
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), timeoutMs);
    try {
      const headers = { "Content-Type": "application/json" };
      if (this.token) headers["Authorization"] = `Bearer ${this.token}`;
      const res = await fetch(`${this.apiBase}${path}`, {
        method,
        headers,
        body: body !== undefined ? JSON.stringify(body) : undefined,
        signal: ctrl.signal,
      });
      const json = await res.json().catch(() => ({ code: res.status, message: res.statusText, data: null }));
      if (!res.ok || (typeof json.code === "number" && json.code !== 0)) {
        throw new Error(json.message || `HTTP ${res.status}`);
      }
      return json.data !== undefined ? json.data : json;
    } catch (err) {
      if (err.name === "AbortError") throw new Error("请求超时，请检查后端或设备模拟器状态");
      throw err;
    } finally {
      clearTimeout(timer);
    }
  }

  // ---------- F3 平面图读写 ----------
  async loadFloorplan(fallbackBuilding) {
    if (this.useBackend) {
      return await this.request("/api/floorplan");
    }
    try {
      const cached = localStorage.getItem(STORAGE_FLOORPLAN_KEY);
      if (cached) return JSON.parse(cached);
    } catch {}
    return fallbackBuilding;
  }

  async saveFloorplan(building) {
    if (this.useBackend) {
      const data = await this.request("/api/floorplan", { method: "PUT", body: { building } });
      this.onToast("平面图已保存到后端数据库", "success");
      return data;
    }
    try {
      localStorage.setItem(STORAGE_FLOORPLAN_KEY, JSON.stringify(building));
      this.onToast("平面图已保存（本地 Mock 缓存）", "info");
    } catch {}
    return { saved: true };
  }

  // ---------- F1 / F2 家具类型与物品管理 ----------
  async getFurnitureTypes() {
    return await this.request("/api/furniture-types");
  }

  async getFurniture(params = {}) {
    const qs = new URLSearchParams(params).toString();
    return await this.request(`/api/furniture${qs ? `?${qs}` : ""}`);
  }

  // ---------- F4 设备列表、控制命令与历史曲线 ----------
  async getDevices() {
    return await this.request("/api/devices");
  }

  async sendDeviceCommand({ deviceId, capability, value, requestId = genRequestId() }) {
    const payload = { deviceId, capability, value, requestId };
    if (!this.useBackend) {
      console.debug("[Mock Command -> api-contract]", payload);
      return { requestId, deviceId, status: "success", error: null };
    }
    const result = await this.request(`/api/devices/${encodeURIComponent(deviceId)}/commands`, {
      method: "POST",
      body: payload,
      timeoutMs: 4000,
    });
    if (result.status !== "success") {
      throw new Error(result.error || "设备执行失败");
    }
    return result;
  }

  async getDeviceStateLogs(deviceId, limit = 50) {
    return await this.request(`/api/devices/${encodeURIComponent(deviceId)}/state-logs?limit=${limit}`);
  }

  // ---------- F5 一键场景 & E1 环境感知 ----------
  async getScenes() {
    return await this.request("/api/scenes");
  }

  async triggerScene(sceneId) {
    return await this.request(`/api/scenes/${encodeURIComponent(sceneId)}/trigger`, { method: "POST" });
  }

  async getLatestEnv() {
    return await this.request("/api/env/latest");
  }

  // ---------- E3 自然语言控制 & E4 智能管家 ----------
  async sendNLCommand(text, confirmed = false) {
    return await this.request("/api/nl-command", { method: "POST", body: { text, confirmed } });
  }

  async chatAssistant({ session_id, user_id, message, confirmed = false }) {
    return await this.request("/api/assistant/chat", {
      method: "POST",
      body: { session_id, user_id, message, confirmed },
    });
  }

  async getAssistantSuggestions(userId) {
    return await this.request(`/api/assistant/suggestions?user_id=${encodeURIComponent(userId)}`);
  }

  // ---------- WebSocket /ws/state 实时推送（含指数退避重连） ----------
  connectWebSocket() {
    if (!this.useBackend) return;
    const wsUrl = this.apiBase.replace(/^http/i, "ws") + "/ws/state";
    try {
      this.ws = new WebSocket(wsUrl);
      this.ws.onopen = () => {
        this.wsRetryMs = 1000;
        this.onToast("实时状态通道已连接", "success");
      };
      this.ws.onmessage = (evt) => {
        try {
          const msg = JSON.parse(evt.data);
          this.onStateEvent?.(msg);
        } catch {}
      };
      this.ws.onclose = () => {
        const delay = this.wsRetryMs;
        this.wsRetryMs = Math.min(this.wsRetryMs * 2, 15000);
        setTimeout(() => this.connectWebSocket(), delay);
      };
    } catch (err) {
      console.warn("[SmartHome WS] 连接异常:", err);
    }
  }
}
