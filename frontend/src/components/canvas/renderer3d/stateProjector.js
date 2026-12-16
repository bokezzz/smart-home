/**
 * M1.2-3 设备与环境状态双向投影器（纯函数 · 归属：组长）
 * 职责：
 * 1. 正向：把真实后端 /api/devices、/api/floorplan、/api/env/latest 投影成 NeonPlan 3D 所需的 areas / entities / states；
 * 2. 反向：把用户在 3D 场景中点击设备产生的服务调用 (domain, service, data) 翻译回标准四元组指令。
 */
import { resolve3DSpec, toEntityId } from "./modelCatalog.js";

export function projectBackendToHassModel({ floorplan, devicesById = {}, typesById = {}, envData = null }) {
  const rooms = floorplan?.rooms || [];
  const furniture = floorplan?.furniture || [];

  const areas = {};
  for (const r of rooms) {
    areas[r.room_id] = {
      area_id: r.room_id,
      name: r.name,
      floor_id: r.floor_id || "floor-1",
    };
  }
  if (Object.keys(areas).length === 0) {
    areas["room-canvas-base"] = { area_id: "room-canvas-base", name: "默认空间", floor_id: "floor-1" };
  }

  const entities = {};
  const states = {};

  for (const item of furniture) {
    if (!item.device_id) continue;
    const typeMeta = typesById[item.type_id] || null;
    const spec = resolve3DSpec(item.type_id, typeMeta);
    const entityId = toEntityId(spec.domain, item.device_id);
    if (!entityId) continue;

    const dev = devicesById[item.device_id] || null;
    const st = dev?.state || {};
    const powerW = Number(dev?.current_power_w ?? item.current_power_w ?? 0);
    const online = dev?.online !== false && item.online !== false;
    const areaId = item.room_id || Object.keys(areas)[0];

    entities[entityId] = {
      entity_id: entityId,
      area_id: areaId,
      name: item.name,
    };

    const attrs = {
      friendly_name: item.name,
      power_w: powerW,
      circuit: item.circuit || "general",
    };

    let mainState = "off";
    if (!online) {
      mainState = "unavailable";
    } else if (spec.domain === "light") {
      const isOn = Boolean(st.power ?? powerW > 0);
      mainState = isOn ? "on" : "off";
      attrs.brightness = Math.round(((Number(st.brightness ?? 85) || 85) / 100) * 255);
      attrs.color_temp_kelvin = Number(st.color_temp || 4000);
      attrs.min_color_temp_kelvin = 2700;
      attrs.max_color_temp_kelvin = 6500;
      attrs.supported_color_modes = ["color_temp"];
    } else if (spec.domain === "climate") {
      const isOn = Boolean(st.power ?? powerW > 0);
      mainState = isOn ? st.mode || "cool" : "off";
      attrs.temperature = Number(st.target_temp ?? 26);
      attrs.current_temperature = Number(st.temp ?? 26);
      attrs.min_temp = 16;
      attrs.max_temp = 30;
      attrs.hvac_modes = ["off", "cool", "heat", "dry", "fan"];
      attrs.fan_mode = st.fan_speed || "auto";
      attrs.fan_modes = ["auto", "low", "mid", "high"];
    } else if (spec.domain === "cover") {
      const pos = Number(st.position ?? 0);
      mainState = pos > 0 ? "open" : "closed";
      attrs.current_position = pos;
      attrs.supported_features = 15;
    } else if (spec.domain === "sensor") {
      mainState = String(st.temp ?? 25.0);
      attrs.unit_of_measurement = "℃";
      attrs.device_class = "temperature";
    } else {
      mainState = Boolean(st.power ?? powerW > 0) ? "on" : "off";
    }

    states[entityId] = {
      entity_id: entityId,
      state: mainState,
      attributes: attrs,
      last_updated: dev?.updated_at || new Date().toISOString(),
    };
  }

  // 投影各房间环境温度传感器（来自 /api/env/latest 或温和默认值）
  const envRooms = Array.isArray(envData?.rooms) ? envData.rooms : [];
  for (const r of rooms) {
    const tempEntity = `sensor.${String(r.room_id).replace(/[^a-zA-Z0-9_]/g, "_")}_temp`;
    const matchedEnv = envRooms.find((er) => er.room_id === r.room_id);
    const tempVal = matchedEnv?.temp ?? 25.5;
    entities[tempEntity] = {
      entity_id: tempEntity,
      area_id: r.room_id,
      name: `${r.name}室温`,
    };
    states[tempEntity] = {
      entity_id: tempEntity,
      state: String(Number(tempVal).toFixed(1)),
      attributes: {
        friendly_name: `${r.name}温度`,
        unit_of_measurement: "℃",
        device_class: "temperature",
      },
      last_updated: new Date().toISOString(),
    };
  }

  return { areas, entities, states };
}

/**
 * 将 3D 视口内触发的服务调用反向转换为标准后端控制命令列表：[{ deviceId, capability, value }]
 */
export function translate3DServiceToBackendCommands(domain, service, data = {}, entityToDeviceMap = {}, currentDevicesById = {}) {
  const entityIds = [].concat(data?.entity_id ?? []);
  const commands = [];

  for (const entityId of entityIds) {
    const deviceId = entityToDeviceMap[entityId];
    if (!deviceId) continue;

    const curDev = currentDevicesById[deviceId];
    const curPower = Boolean(curDev?.state?.power ?? (curDev?.current_power_w || 0) > 0);

    if (service === "turn_on") {
      commands.push({ deviceId, capability: "power", value: true });
      if (domain === "light") {
        if (data.brightness_pct !== undefined) {
          commands.push({ deviceId, capability: "brightness", value: Number(data.brightness_pct) });
        } else if (data.brightness !== undefined) {
          commands.push({ deviceId, capability: "brightness", value: Math.round((Number(data.brightness) / 255) * 100) });
        }
        if (data.color_temp_kelvin !== undefined) {
          commands.push({ deviceId, capability: "color_temp", value: Number(data.color_temp_kelvin) });
        }
      }
    } else if (service === "turn_off") {
      commands.push({ deviceId, capability: "power", value: false });
    } else if (service === "toggle") {
      commands.push({ deviceId, capability: "power", value: !curPower });
    } else if (service === "open_cover") {
      commands.push({ deviceId, capability: "position", value: 100 });
    } else if (service === "close_cover") {
      commands.push({ deviceId, capability: "position", value: 0 });
    } else if (service === "set_cover_position" && data.position !== undefined) {
      commands.push({ deviceId, capability: "position", value: Number(data.position) });
    } else if (service === "set_temperature" && data.temperature !== undefined) {
      commands.push({ deviceId, capability: "target_temp", value: Number(data.temperature) });
    } else if (service === "set_hvac_mode" && data.hvac_mode !== undefined) {
      if (data.hvac_mode === "off") {
        commands.push({ deviceId, capability: "power", value: false });
      } else {
        commands.push({ deviceId, capability: "power", value: true });
        commands.push({ deviceId, capability: "mode", value: data.hvac_mode });
      }
    }
  }

  return commands;
}
