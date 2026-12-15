/**
 * M1.2-4 NeonPlan 3D 引擎运行时宿主适配器（防腐层 · 归属：组长）
 * 职责：
 * - 按需动态加载 /neonplan3d/neonplan3d.js 与多户型参考模板，不增加首屏包体积；
 * - 将第三方引擎所需的 Home Assistant 宿主协议（callWS / callService / subscribeMessage）完全隔离在本模块内；
 * - 屏蔽原开源项目的在线商店报价、许可证与遥测提示，保持纯粹的本地课程设计工作台体验；
 * - 提供 focusEntityIn3D 镜头定位能力，供物品清单“3D 定位”直接推近镜头。
 */
import { diffNeonBuildingChanges, floorplanToNeonBuilding } from "./geometryProjector.js";
import { projectBackendToHassModel, translate3DServiceToBackendCommands } from "./stateProjector.js";

let engineLoadPromise = null;
let presetsCache = null;

function importRuntimeModule(urlPath) {
  const fullUrl = new URL(urlPath, window.location.origin).href;
  return import(/* @vite-ignore */ fullUrl);
}

export async function ensureNeonPlanEngineLoaded() {
  if (!engineLoadPromise) {
    // 预设默认风格（若用户尚未选过则使用温馨纸板风）
    try {
      if (!localStorage.getItem("neonplan3d.theme")) {
        localStorage.setItem("neonplan3d.theme", "cardboard");
        localStorage.setItem("neonplan3d.editor_style", "cardboard");
      }
      localStorage.setItem("neonplan3d.flows", "0");
      localStorage.setItem("neonplan3d.floor_stack", "single");
      localStorage.setItem("neonplan3d.markers", "room");
    } catch {
      // 忽略隐私模式存储限制
    }
    engineLoadPromise = importRuntimeModule("/neonplan3d/neonplan3d.js");
  }
  return engineLoadPromise;
}

export async function loadReferencePresets() {
  if (presetsCache) return presetsCache;
  try {
    const [aptMod, sampleMod, packsMod] = await Promise.all([
      importRuntimeModule("/neonplan3d-presets/apartment-140.js"),
      importRuntimeModule("/neonplan3d-presets/sample-homes.js"),
      importRuntimeModule("/neonplan3d-presets/demo-packs.js"),
    ]);
    const presetPlans = [
      {
        id: "preset_apt142",
        name: "142㎡ 精装四室两厅（参考样板）",
        icon: "🏢",
        revision: 1,
        building: structuredClone(aptMod.APT_BUILDING),
      },
      ...(sampleMod.EXTRA_PLANS || []).map((pl) => ({
        id: `preset_${pl.id}`,
        name: `${pl.name}（参考样板）`,
        icon: pl.icon || "🏡",
        revision: 1,
        building: structuredClone(pl.building),
      })),
    ];
    presetsCache = {
      plans: presetPlans,
      areas: { ...(aptMod.APT_AREAS || {}), ...(sampleMod.EXTRA_AREAS || {}) },
      floors: { ...(aptMod.APT_FLOORS || {}), ...(sampleMod.EXTRA_FLOORS || {}) },
      entities: { ...(aptMod.APT_ENTITIES || {}), ...(sampleMod.EXTRA_ENTITIES || {}) },
      states: structuredClone({ ...(aptMod.APT_STATES || {}), ...(sampleMod.EXTRA_STATES || {}) }),
      packs: packsMod.DEMO_SHOP_PACKS || [],
    };
  } catch {
    presetsCache = { plans: [], areas: {}, floors: {}, entities: {}, states: {}, packs: [] };
  }
  return presetsCache;
}

function sizeOfBuilding(b) {
  const floors = b?.floors || [];
  return {
    floors: floors.length,
    rooms: floors.reduce((n, f) => n + (f.rooms?.length || 0), 0),
    furniture: floors.reduce((n, f) => n + (f.furniture?.length || 0), 0),
  };
}

/**
 * 创建绑定真实后端状态的 NeonPlan 宿主控制器。
 */
export function createNeonHostController({
  getSnapshot,
  onSaveFloorplan,
  onDispatchCommand,
  onSelectFurnitureById,
  showToast,
}) {
  const listeners = new Map();
  let revision = 1;
  let activePlanId = "main";
  const snapshots = [];
  let localPresetStates = {};

  function buildMainModel() {
    const { floorplan, devicesById, typesById, envData } = getSnapshot();
    const { building, entityToDeviceMap, entityToFurnitureMap } = floorplanToNeonBuilding(floorplan, typesById);
    const hassProj = projectBackendToHassModel({ floorplan, devicesById, typesById, envData });
    return { building, entityToDeviceMap, entityToFurnitureMap, hassProj, floorplan, devicesById };
  }

  function notifyBuilding(plan = "main") {
    revision += 1;
    for (const [cb, msg] of listeners) {
      if (msg?.type !== "neonplan3d/plans/subscribe" && ((msg?.plan ?? "main") === plan || msg?.plan === "*")) {
        cb({ revision, plan });
      }
    }
  }

  function notifyPlans(planListPayload) {
    for (const [cb, msg] of listeners) {
      if (msg?.type === "neonplan3d/plans/subscribe") {
        cb(planListPayload);
      }
    }
  }

  async function buildHassObject() {
    const presets = await loadReferencePresets();
    if (Object.keys(localPresetStates).length === 0) {
      localPresetStates = structuredClone(presets.states);
    }
    const { building: mainBuilding, entityToDeviceMap, entityToFurnitureMap, hassProj, devicesById } = buildMainModel();

    const getPlanListPayload = () => {
      const { floorplan } = getSnapshot();
      const currentMain = floorplanToNeonBuilding(floorplan, getSnapshot().typesById).building;
      return {
        plans: [
          {
            id: "main",
            name: floorplan?.name || "当前家庭户型（后端数据库）",
            icon: "🏠",
            site: null,
            created: null,
            revision,
            ...sizeOfBuilding(currentMain),
          },
          ...presets.plans.map(({ building: b, ...rest }) => ({
            ...rest,
            site: null,
            created: null,
            ...sizeOfBuilding(b),
          })),
        ],
        trash: [],
        locate_plan: activePlanId,
      };
    };

    const hass = {
      language: "zh",
      user: { is_admin: true, name: "家庭主控账户" },
      areas: { ...presets.areas, ...hassProj.areas },
      floors: {
        ...presets.floors,
        "floor-1": { floor_id: "floor-1", name: getSnapshot().floorplan?.name || "主楼层", level: 0 },
      },
      entities: { ...presets.entities, ...hassProj.entities },
      devices: {},
      config: { latitude: 31.23, longitude: 121.47 },
      states: { ...localPresetStates, ...hassProj.states },
      connection: {
        async subscribeMessage(cb, msg) {
          listeners.set(cb, msg);
          return async () => listeners.delete(cb);
        },
      },
      async callApi() {
        return [];
      },
      async callService(domain, service, data) {
        const { entityToDeviceMap: curDevMap, entityToFurnitureMap: curFurnMap, devicesById: curDevs } = buildMainModel();
        const backendCommands = translate3DServiceToBackendCommands(domain, service, data, curDevMap, curDevs);

        if (backendCommands.length > 0) {
          // 真实后端绑定的电器：走标准五层控制链路与用电安全校验
          const firstEntity = [].concat(data?.entity_id ?? [])[0];
          if (firstEntity && curFurnMap[firstEntity]) {
            onSelectFurnitureById?.(curFurnMap[firstEntity]);
          }
          for (const cmd of backendCommands) {
            await onDispatchCommand?.(cmd.deviceId, cmd.capability, cmd.value);
          }
          return;
        }

        // 参考样板例房内的演示实体：在本地状态字典中即时响应光效与开合反馈
        const nextPreset = { ...localPresetStates };
        for (const id of [].concat(data?.entity_id ?? [])) {
          const st = nextPreset[id];
          if (!st) continue;
          const next = { ...st, attributes: { ...st.attributes } };
          if (service === "toggle") next.state = st.state === "on" ? "off" : "on";
          else if (service === "turn_on") next.state = "on";
          else if (service === "turn_off") next.state = "off";
          else if (service === "open_cover") {
            next.state = "open";
            next.attributes.current_position = 100;
          } else if (service === "close_cover") {
            next.state = "closed";
            next.attributes.current_position = 0;
          } else if (service === "set_temperature" && data?.temperature !== undefined) {
            next.attributes.temperature = data.temperature;
          } else if (service === "set_hvac_mode" && data?.hvac_mode !== undefined) {
            next.state = data.hvac_mode;
          }
          nextPreset[id] = next;
        }
        localPresetStates = nextPreset;
        showToast?.("已切换样板房演示设备状态");
      },
      async callWS(msg) {
        switch (msg.type) {
          case "neonplan3d/building/get": {
            const targetPlan = msg.plan || "main";
            activePlanId = targetPlan;
            if (targetPlan !== "main") {
              const found = presets.plans.find((p) => p.id === targetPlan);
              if (!found) throw { code: "not_found", message: "未找到对应户型" };
              return { building: structuredClone(found.building), revision: found.revision, plan: found.id };
            }
            const { building } = buildMainModel();
            return { building: structuredClone(building), revision, plan: "main" };
          }
          case "neonplan3d/building/save": {
            const targetPlan = msg.plan || "main";
            if (targetPlan !== "main") {
              const found = presets.plans.find((p) => p.id === targetPlan);
              if (found) {
                found.building = structuredClone(msg.building);
                found.revision += 1;
                return { revision: found.revision };
              }
            }
            const { floorplan, typesById } = getSnapshot();
            const diff = diffNeonBuildingChanges(msg.building, floorplan, typesById);
            const saved = await onSaveFloorplan?.(diff);
            if (!saved) {
              throw { code: "save_failed", message: "空间布局保存未成功，已保留当前编辑内容" };
            }
            revision += 1;
            notifyBuilding("main");
            return { revision };
          }
          case "neonplan3d/plans/list":
            return getPlanListPayload();
          case "neonplan3d/plans/locate":
            activePlanId = msg.plan || "main";
            notifyPlans(getPlanListPayload());
            return null;
          case "neonplan3d/plans/update":
          case "neonplan3d/plans/order":
            return null;
          case "neonplan3d/history/list":
            return { snapshots: snapshots.slice().reverse() };
          case "neonplan3d/history/snapshot":
            snapshots.push({
              id: `snap_${snapshots.length + 1}`,
              revision,
              saved_at: Date.now() / 1000,
              ...sizeOfBuilding(mainBuilding),
            });
            return null;
          case "neonplan3d/packs/list":
            return { packs: presets.packs || [] };
          case "neonplan3d/previews/get":
            return { base: null, packs: [], items: [], bundle: null };
          case "neonplan3d/license/get":
          case "neonplan3d/license/refresh":
            // 屏蔽所有商业商店与付费推荐卡片
            return {
              instance: "local-course-design",
              active: false,
              key_hint: null,
              licensee: null,
              checked_at: null,
              error: null,
              shop_url: "",
              packs: [],
              offers: [],
              loyalty: null,
              supporter: null,
              newsletter: null,
              updates: [],
            };
          case "neonplan3d/screens/list":
            return { screens: [] };
          case "neonplan3d/diagnostics/client":
          case "neonplan3d/diagnostics/get":
            return { enabled: false, can_delete: false, clients: [], errors: [] };
          default:
            return null;
        }
      },
    };

    return { hass, entityToFurnitureMap };
  }

  return {
    buildHassObject,
    notifyBuilding,
  };
}

/**
 * 在已挂载的 <neonplan3d-panel> Shadow DOM 中查找 3D 视口并推近镜头至目标实体。
 */
export function focusEntityIn3DPanel(panelEl, entityId) {
  if (!panelEl || !entityId) return false;
  const findViewport = (root) => {
    if (!root) return null;
    for (const el of root.querySelectorAll("*")) {
      if (typeof el.focusEntity === "function") return el;
      if (el.shadowRoot) {
        const inner = findViewport(el.shadowRoot);
        if (inner) return inner;
      }
    }
    return null;
  };
  const viewport = findViewport(panelEl.shadowRoot);
  if (viewport) {
    viewport.focusEntity(entityId);
    return true;
  }
  return false;
}
