/**
 * M1.2-4 NeonPlan 3D 引擎运行时宿主适配器（防腐层 · 归属：组长）
 * 职责：
 * - 按需动态加载 /neonplan3d/neonplan3d.js，不增加首屏包体积；
 * - 将第三方引擎所需的 Home Assistant 宿主协议（callWS / callService / subscribeMessage）完全隔离在本模块内；
 * - 所有示例房屋均直连后端 SQLite 数据库与独立设备模拟器，不再加载任何仅前端静态样板；
 * - 提供 focusEntityIn3D 镜头定位能力，供物品清单“3D 定位”直接推近镜头。
 */
import { diffNeonBuildingChanges, floorplanToNeonBuilding } from "./geometryProjector.js";
import { projectBackendToHassModel, translate3DServiceToBackendCommands } from "./stateProjector.js";

let engineLoadPromise = null;

const BG_IMAGE_DB_NAME = "smart_home_np3d_images";
const BG_IMAGE_STORE_NAME = "images";
const bgImageMemoryCache = new Map();
let bgImageDbPromise = null;

function openBgImageDb() {
  if (bgImageDbPromise) return bgImageDbPromise;
  if (typeof indexedDB === "undefined") return Promise.resolve(null);
  bgImageDbPromise = new Promise((resolve) => {
    try {
      const req = indexedDB.open(BG_IMAGE_DB_NAME, 1);
      req.onupgradeneeded = () => {
        const db = req.result;
        if (!db.objectStoreNames.contains(BG_IMAGE_STORE_NAME)) {
          db.createObjectStore(BG_IMAGE_STORE_NAME);
        }
      };
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => resolve(null);
    } catch {
      resolve(null);
    }
  });
  return bgImageDbPromise;
}

async function saveBgImage(imageId, dataUrl) {
  if (!imageId) return;
  bgImageMemoryCache.set(imageId, dataUrl);
  const db = await openBgImageDb();
  if (!db) return;
  await new Promise((resolve) => {
    try {
      const tx = db.transaction(BG_IMAGE_STORE_NAME, "readwrite");
      tx.objectStore(BG_IMAGE_STORE_NAME).put(dataUrl, imageId);
      tx.oncomplete = () => resolve();
      tx.onerror = () => resolve();
    } catch {
      resolve();
    }
  });
}

async function loadBgImage(imageId) {
  if (!imageId) return null;
  if (bgImageMemoryCache.has(imageId)) return bgImageMemoryCache.get(imageId);
  const db = await openBgImageDb();
  if (!db) return null;
  return new Promise((resolve) => {
    try {
      const tx = db.transaction(BG_IMAGE_STORE_NAME, "readonly");
      const req = tx.objectStore(BG_IMAGE_STORE_NAME).get(imageId);
      req.onsuccess = () => {
        const val = req.result ?? null;
        if (val) bgImageMemoryCache.set(imageId, val);
        resolve(val);
      };
      req.onerror = () => resolve(null);
    } catch {
      resolve(null);
    }
  });
}

function importRuntimeModule(urlPath) {
  const fullUrl = new URL(urlPath, window.location.origin).href;
  return import(/* @vite-ignore */ fullUrl);
}

export async function ensureNeonPlanEngineLoaded() {
  if (!engineLoadPromise) {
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

function sizeOfBuilding(b) {
  const floors = b?.floors || [];
  return {
    floors: floors.length,
    rooms: floors.reduce((n, f) => n + (f.rooms?.length || 0), 0),
    furniture: floors.reduce((n, f) => n + (f.furniture?.length || 0), 0),
  };
}

const EMPTY_STANDBY_BUILDING = {
  version: 1,
  settings: {
    wall_exterior: 0.22,
    wall_interior: 0.12,
    grid: 0.05,
    sky: false,
    sun_shadow: false,
    roof: { type: "none" },
  },
  floors: [],
};

export function resolveActivePresetId(floorplan, housePresets) {
  const byFloorplan = (housePresets || []).find((p) => p.floorplan_id && p.floorplan_id === floorplan?.floorplan_id);
  if (byFloorplan?.preset_id) return byFloorplan.preset_id;
  const byActiveFlag = (housePresets || []).find((p) => p.active);
  if (byActiveFlag?.preset_id) return byActiveFlag.preset_id;
  if (floorplan?.floorplan_id === "fp-flat-240") return "demo-240";
  if (floorplan?.floorplan_id === "fp-villa-320") return "demo-320";
  return "demo-120";
}

/**
 * 创建绑定真实后端状态的 NeonPlan 宿主控制器（全部户型均直连后端数据库与模拟器）。
 */
export function createNeonHostController({
  getSnapshot,
  onSaveFloorplan,
  onDispatchCommand,
  onSelectFurnitureById,
}) {
  const listeners = new Map();
  let revision = 1;
  const snapshots = [];

  const getActivePresetId = () => {
    const { floorplan, housePresets } = getSnapshot();
    return resolveActivePresetId(floorplan, housePresets);
  };

  const notifyBuilding = (planId) => {
    const targetPlan = planId || getActivePresetId();
    for (const [cb, msg] of listeners.entries()) {
      if (msg?.type === "neonplan3d/building/subscribe") {
        // 仅通知匹配当前 plan 的订阅者，避免触发后台 watch 遍历其他户型
        if (!msg.plan || msg.plan === targetPlan || msg.plan === "main") {
          cb({ type: "updated", revision, plan: targetPlan });
        }
      }
    }
  };

  const notifyPlans = (plansPayload) => {
    for (const [cb, msg] of listeners.entries()) {
      if (msg?.type === "neonplan3d/plans/subscribe") {
        cb(plansPayload);
      }
    }
  };

  const buildMainModel = () => {
    const { floorplan, devicesById, typesById, envData } = getSnapshot();
    const { building, entityToDeviceMap, entityToFurnitureMap } = floorplanToNeonBuilding(floorplan, typesById);
    const hassProj = projectBackendToHassModel({ floorplan, devicesById, typesById, envData });
    return { building, entityToDeviceMap, entityToFurnitureMap, hassProj, devicesById };
  };

  const getPlanListPayload = (mainBuilding) => {
    const { housePresets } = getSnapshot();
    const activeId = getActivePresetId();
    const fallbackPlans = [
      { preset_id: "demo-120", name: "120㎡ 现代三室两厅", icon: "house", floors: 1, rooms: 5 },
      { preset_id: "demo-240", name: "240㎡ 云端大平层", icon: "flat", floors: 1, rooms: 10 },
      { preset_id: "demo-320", name: "320㎡ 双层独栋别墅", icon: "villa", floors: 2, rooms: 10 },
    ];
    const sourceList = housePresets && housePresets.length > 0 ? housePresets : fallbackPlans;
    return {
      plans: sourceList.map((p) => {
        const isActive = p.preset_id === activeId;
        const sizeInfo = isActive && mainBuilding
          ? sizeOfBuilding(mainBuilding)
          : { floors: p.floors ?? 1, rooms: p.rooms ?? 0, furniture: p.device_count ?? 0 };
        return {
          id: p.preset_id,
          name: p.name,
          icon: p.icon || "house",
          active: isActive,
          created: null,
          ...sizeInfo,
        };
      }),
      trash: [],
      locate_plan: activeId,
    };
  };

  async function buildHassObject() {
    const { building: mainBuilding, entityToFurnitureMap, hassProj } = buildMainModel();

    const floorsDict = Object.fromEntries(
      (mainBuilding.floors || []).map((fl, idx) => [
        fl.id,
        { floor_id: fl.id, name: fl.name || `${idx + 1}层`, level: idx },
      ])
    );

    const hass = {
      language: "zh",
      user: { is_admin: true, name: "家庭主控账户" },
      areas: hassProj.areas,
      floors: floorsDict,
      entities: hassProj.entities,
      devices: {},
      config: { latitude: 31.23, longitude: 121.47 },
      states: hassProj.states,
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
          const firstEntity = [].concat(data?.entity_id ?? [])[0];
          if (firstEntity && curFurnMap[firstEntity]) {
            onSelectFurnitureById?.(curFurnMap[firstEntity]);
          }
          for (const cmd of backendCommands) {
            await onDispatchCommand?.(cmd.deviceId, cmd.capability, cmd.value);
          }
        }
      },
      async callWS(msg) {
        switch (msg.type) {
          case "neonplan3d/building/get": {
            // 纯只读查询：严禁在此触发后端切换，防止引擎后台 watch 遍历非活跃户型时误覆写数据库
            const currentId = getActivePresetId();
            const requested = msg.plan;
            if (requested && requested !== "main" && requested !== currentId) {
              return { building: structuredClone(EMPTY_STANDBY_BUILDING), revision, plan: requested };
            }
            const { building } = buildMainModel();
            return { building: structuredClone(building), revision, plan: currentId };
          }
          case "neonplan3d/building/save": {
            const { floorplan, typesById } = getSnapshot();
            const diff = diffNeonBuildingChanges(msg.building, floorplan, typesById);
            const saved = await onSaveFloorplan?.(diff);
            if (!saved) {
              throw { code: "save_failed", message: "空间布局保存未成功，已保留当前编辑内容" };
            }
            revision += 1;
            notifyBuilding(getActivePresetId());
            return { revision };
          }
          case "neonplan3d/plans/list": {
            const { building } = buildMainModel();
            return getPlanListPayload(building);
          }
          case "neonplan3d/plans/locate": {
            const { building } = buildMainModel();
            notifyPlans(getPlanListPayload(building));
            return null;
          }
          case "neonplan3d/plans/update":
          case "neonplan3d/plans/order":
            return null;
          case "neonplan3d/image/set":
            await saveBgImage(msg.image_id, msg.data);
            return { ok: true };
          case "neonplan3d/image/get": {
            const data = await loadBgImage(msg.image_id);
            if (!data) {
              throw { code: "not_found", message: "image not found" };
            }
            return { data };
          }
          case "neonplan3d/history/list":
            return { snapshots: snapshots.slice().reverse() };
          case "neonplan3d/history/snapshot":
            snapshots.push({
              id: `snap_${snapshots.length + 1}`,
              revision,
              saved_at: Date.now() / 1000,
              ...sizeOfBuilding(buildMainModel().building),
            });
            return null;
          case "neonplan3d/packs/list":
            return { packs: [] };
          case "neonplan3d/previews/get":
            return { base: null, packs: [], items: [], bundle: null };
          case "neonplan3d/license/get":
          case "neonplan3d/license/refresh":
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
    getActivePresetId,
    bumpRevision: () => {
      revision += 1;
      return revision;
    },
    notifyBuilding,
    notifyPlans: () => {
      const { building } = buildMainModel();
      notifyPlans(getPlanListPayload(building));
    },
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
