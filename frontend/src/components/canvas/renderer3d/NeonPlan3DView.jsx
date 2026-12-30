/**
 * M1.2-5 NeonPlan 3D React 视口容器组件（薄视图壳 · 归属：组长）
 * 职责：
 * - 挂载完整的 <neonplan3d-panel>（含 3D 立体房屋、内置 2D 建筑编辑器、多户型样板切换）；
 * - 当后端 floorplan / devices / envData 变更时，响应式刷新 3D 场景与灯光/空调状态；
 * - 拦截 3D 内的设备详情点击（hass-more-info），自动关联选中家具并滑出右侧控制抽屉；
 * - 支持外部触发 3D 镜头定位（focusEntity）与视觉主题切换。
 */
import React, { forwardRef, useEffect, useImperativeHandle, useRef, useState } from "react";
import {
  createNeonHostController,
  ensureNeonPlanEngineLoaded,
  focusEntityIn3DPanel,
  resolveActivePresetId,
} from "./hassHostAdapter.js";
import { NP3D_THEMES, resolve3DSpec, toEntityId } from "./modelCatalog.js";

function syncStoredPlanId(planId) {
  if (!planId) return;
  try {
    localStorage.setItem("neonplan3d.plan", planId);
  } catch {
    // 忽略隐私模式存储限制
  }
}

export const NeonPlan3DView = forwardRef(function NeonPlan3DView(
  {
    floorplan,
    housePresets = [],
    devicesById,
    typesById,
    envData,
    onSaveFloorplan,
    onSendCommand,
    onSelectFurnitureById,
    onSwitchPreset,
    onModeChange,
    showToast,
  },
  ref
) {
  const hostWrapRef = useRef(null);
  const panelElRef = useRef(null);
  const controllerRef = useRef(null);
  const entityToFurnRef = useRef({});
  const snapshotRef = useRef({ floorplan, housePresets, devicesById, typesById, envData });
  const callbacksRef = useRef({ onSaveFloorplan, onSendCommand, onSelectFurnitureById, onSwitchPreset, onModeChange, showToast });
  const prevFpKeyRef = useRef("");
  const prevPresetsKeyRef = useRef("");
  const switchingRef = useRef(false);
  const mountedOnceRef = useRef(false);

  const [ready, setReady] = useState(false);
  const [switching, setSwitching] = useState(false);
  const [viewMode, setViewMode] = useState("view");
  const [themeMenuOpen, setThemeMenuOpen] = useState(false);
  const themeWrapRef = useRef(null);
  const [theme, setTheme] = useState(() => {
    try {
      return localStorage.getItem("neonplan3d.theme") || "cardboard";
    } catch {
      return "cardboard";
    }
  });

  useEffect(() => {
    if (!themeMenuOpen) return undefined;
    const onDocDown = (e) => {
      if (themeWrapRef.current && !themeWrapRef.current.contains(e.target)) {
        setThemeMenuOpen(false);
      }
    };
    const onKeyDown = (e) => {
      if (e.key === "Escape") setThemeMenuOpen(false);
    };
    document.addEventListener("mousedown", onDocDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onDocDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [themeMenuOpen]);

  snapshotRef.current = { floorplan, housePresets, devicesById, typesById, envData };
  callbacksRef.current = { onSaveFloorplan, onSendCommand, onSelectFurnitureById, onSwitchPreset, onModeChange, showToast };

  const hasInitialData = Boolean(floorplan?.floorplan_id);

  // 向父组件暴露 3D 镜头推近定位方法（供物品清单“3D 定位”按钮调用）
  useImperativeHandle(
    ref,
    () => ({
      focusFurniture(item) {
        if (!item?.device_id || !panelElRef.current) return false;
        const spec = resolve3DSpec(item.type_id, typesById?.[item.type_id]);
        const entityId = toEntityId(spec.domain, item.device_id);
        return focusEntityIn3DPanel(panelElRef.current, entityId);
      },
    }),
    [typesById]
  );

  // 监听真实用户点击左上角户型菜单（捕获阶段截获 plan-pick，先切后端数据再切 3D 场景）
  const attachPlanPickInterceptor = (panel) => {
    if (!panel || panel.__shPlanPickBound) return;
    panel.__shPlanPickBound = true;
    panel.addEventListener(
      "plan-pick",
      async (evt) => {
        const targetPlan = evt?.detail?.plan;
        if (!targetPlan) return;
        // 截断事件，禁止引擎抢跑在旧数据上发 building/get
        evt.stopImmediatePropagation();
        evt.stopPropagation();

        const currentActive = resolveActivePresetId(snapshotRef.current.floorplan, snapshotRef.current.housePresets);
        if (switchingRef.current) return;
        if (targetPlan === currentActive) {
          if (panel.data?.planId !== currentActive) {
            syncStoredPlanId(currentActive);
            panel.pickPlan?.(currentActive);
          }
          return;
        }

        switchingRef.current = true;
        setSwitching(true);
        try {
          const nextSnap = await callbacksRef.current.onSwitchPreset?.(targetPlan);
          if (!nextSnap || !panelElRef.current || !controllerRef.current) return;

          // 立即同步最新快照，消除 React 异步状态延迟
          snapshotRef.current = {
            ...snapshotRef.current,
            floorplan: nextSnap.floorplan ?? snapshotRef.current.floorplan,
            housePresets: nextSnap.housePresets ?? snapshotRef.current.housePresets,
            devicesById: nextSnap.devicesById ?? snapshotRef.current.devicesById,
            envData: nextSnap.envData ?? snapshotRef.current.envData,
          };

          const activeId = resolveActivePresetId(snapshotRef.current.floorplan, snapshotRef.current.housePresets);
          syncStoredPlanId(activeId);
          controllerRef.current.bumpRevision?.();

          // 同步刷新去重 key，防止随后 React 重渲染重复触发 notifyBuilding
          const nextFp = snapshotRef.current.floorplan;
          prevFpKeyRef.current = JSON.stringify({
            id: nextFp?.floorplan_id,
            rooms: nextFp?.rooms?.length,
            furn: (nextFp?.furniture || []).map((f) => `${f.furniture_id}:${f.x}:${f.y}:${f.rotation}`),
          });
          prevPresetsKeyRef.current = JSON.stringify(
            (snapshotRef.current.housePresets || []).map((p) => `${p.preset_id}:${p.active}:${p.rooms}`)
          );

          const { hass, entityToFurnitureMap } = await controllerRef.current.buildHassObject();
          entityToFurnRef.current = entityToFurnitureMap;
          panelElRef.current.hass = hass;
          if ("_overview" in panelElRef.current) {
            panelElRef.current._overview = false;
          }
          controllerRef.current.notifyPlans?.();

          if (typeof panelElRef.current.pickPlan === "function") {
            panelElRef.current.pickPlan(activeId);
          } else {
            controllerRef.current.notifyBuilding?.(activeId);
          }
        } catch (err) {
          console.error("Failed to switch house preset:", err);
          callbacksRef.current.showToast?.("切换示例房屋失败，请重试");
        } finally {
          switchingRef.current = false;
          setSwitching(false);
        }
      },
      true
    );
  };

  // 等后端首屏 floorplan 就绪后再挂载 Web Component，保证 neonplan3d.plan 与数据库当前活跃户型完全对齐
  useEffect(() => {
    if (!hasInitialData || mountedOnceRef.current) return;
    mountedOnceRef.current = true;
    let cancelled = false;

    const controller = createNeonHostController({
      getSnapshot: () => snapshotRef.current,
      onSaveFloorplan: (...args) => callbacksRef.current.onSaveFloorplan?.(...args),
      onDispatchCommand: (...args) => callbacksRef.current.onSendCommand?.(...args),
      onSelectFurnitureById: (...args) => callbacksRef.current.onSelectFurnitureById?.(...args),
    });
    controllerRef.current = controller;

    async function mount() {
      try {
        const activeId = resolveActivePresetId(snapshotRef.current.floorplan, snapshotRef.current.housePresets);
        syncStoredPlanId(activeId);
        await ensureNeonPlanEngineLoaded();
        if (cancelled || !hostWrapRef.current) return;

        let panel = panelElRef.current;
        if (!panel) {
          panel = document.createElement("neonplan3d-panel");
          panel.style.display = "block";
          panel.style.width = "100%";
          panel.style.height = "100%";
          attachPlanPickInterceptor(panel);
          hostWrapRef.current.innerHTML = "";
          hostWrapRef.current.appendChild(panel);
          panelElRef.current = panel;
        }

        const { hass, entityToFurnitureMap } = await controller.buildHassObject();
        entityToFurnRef.current = entityToFurnitureMap;
        panel.hass = hass;
        panel.narrow = window.innerWidth < 870;
        setReady(true);
      } catch (err) {
        console.error("Failed to mount NeonPlan 3D:", err);
        callbacksRef.current.showToast?.("3D 渲染引擎初始化异常，请刷新页面重试");
      }
    }

    mount();

    const onMoreInfo = (evt) => {
      const entityId = evt?.detail?.entityId;
      const furnId = entityId ? entityToFurnRef.current[entityId] : null;
      if (furnId) {
        callbacksRef.current.onSelectFurnitureById?.(furnId);
      }
    };
    const onResize = () => {
      if (panelElRef.current) panelElRef.current.narrow = window.innerWidth < 870;
    };
    const onMode = (evt) => {
      const m = evt?.detail?.mode || "view";
      setViewMode(m);
      callbacksRef.current.onModeChange?.(m);
    };

    window.addEventListener("hass-more-info", onMoreInfo);
    window.addEventListener("resize", onResize);
    window.addEventListener("neonplan3d-mode-change", onMode);
    return () => {
      cancelled = true;
      window.removeEventListener("hass-more-info", onMoreInfo);
      window.removeEventListener("resize", onResize);
      window.removeEventListener("neonplan3d-mode-change", onMode);
    };
  }, [hasInitialData]);

  // 当后端平面图、预设列表、设备状态或环境数据变化时，同步投影至 3D 场景
  useEffect(() => {
    if (!ready || !controllerRef.current || !panelElRef.current || switchingRef.current) return;
    let active = true;

    controllerRef.current.buildHassObject().then(({ hass, entityToFurnitureMap }) => {
      if (!active || !panelElRef.current || switchingRef.current) return;
      entityToFurnRef.current = entityToFurnitureMap;
      panelElRef.current.hass = hass;

      const activeId = resolveActivePresetId(floorplan, housePresets);
      const presetsKey = JSON.stringify((housePresets || []).map((p) => `${p.preset_id}:${p.active}:${p.rooms}`));
      if (prevPresetsKeyRef.current !== presetsKey) {
        controllerRef.current.notifyPlans?.();
        prevPresetsKeyRef.current = presetsKey;
      }

      const fpKey = JSON.stringify({
        id: floorplan?.floorplan_id,
        rooms: floorplan?.rooms?.length,
        furn: (floorplan?.furniture || []).map((f) => `${f.furniture_id}:${f.x}:${f.y}:${f.rotation}`),
      });
      if (prevFpKeyRef.current && prevFpKeyRef.current !== fpKey) {
        syncStoredPlanId(activeId);
        controllerRef.current.bumpRevision?.();
        controllerRef.current.notifyPlans?.();
        if (panelElRef.current.data?.planId && panelElRef.current.data.planId !== activeId) {
          panelElRef.current.pickPlan?.(activeId);
        } else {
          controllerRef.current.notifyBuilding?.(activeId);
        }
      }
      prevFpKeyRef.current = fpKey;
    });

    return () => {
      active = false;
    };
  }, [ready, floorplan, housePresets, devicesById, typesById, envData]);

  const handleSwitchTheme = (nextTheme) => {
    setTheme(nextTheme);
    setThemeMenuOpen(false);
    try {
      localStorage.setItem("neonplan3d.theme", nextTheme);
      localStorage.setItem("neonplan3d.editor_style", nextTheme);
    } catch {
      // ignore
    }
    // 重新挂载面板使主题即时生效，同时保持当前活跃户型与拦截器
    if (hostWrapRef.current && panelElRef.current) {
      const activeId = resolveActivePresetId(snapshotRef.current.floorplan, snapshotRef.current.housePresets);
      syncStoredPlanId(activeId);
      const parent = hostWrapRef.current;
      const nextPanel = document.createElement("neonplan3d-panel");
      nextPanel.style.display = "block";
      nextPanel.style.width = "100%";
      nextPanel.style.height = "100%";
      attachPlanPickInterceptor(nextPanel);
      nextPanel.hass = panelElRef.current.hass;
      nextPanel.narrow = window.innerWidth < 870;
      parent.innerHTML = "";
      parent.appendChild(nextPanel);
      panelElRef.current = nextPanel;
    }
  };

  return (
    <div className="np3d-stage-wrap">
      {(!ready || switching) && (
        <div className="np3d-loading glass-card">
          <span>{switching ? "正在切换示例房屋并同步设备..." : "正在加载 3D 空间渲染引擎..."}</span>
        </div>
      )}
      <div ref={hostWrapRef} className="np3d-mount" />

      {/* 左下悬浮：仅在全屋控家模式显示紧凑 3D 风格弹出菜单，避免窄屏与底部 Dock 重叠 */}
      {viewMode === "view" && (
        <div className="np3d-theme-wrap" ref={themeWrapRef}>
          {themeMenuOpen && (
            <div className="np3d-theme-menu" role="listbox" aria-label="选择 3D 视觉风格">
              {NP3D_THEMES.map((t) => {
                const selected = theme === t.id;
                return (
                  <button
                    key={t.id}
                    type="button"
                    role="option"
                    aria-selected={selected}
                    className={`np3d-theme-option ${selected ? "selected" : ""}`}
                    onClick={() => handleSwitchTheme(t.id)}
                  >
                    <span>{t.label}</span>
                    {selected && <span style={{ fontSize: 11 }}>✓</span>}
                  </button>
                );
              })}
            </div>
          )}
          <button
            type="button"
            className="sh-float-pill np3d-theme-trigger"
            aria-expanded={themeMenuOpen}
            aria-haspopup="listbox"
            onClick={() => setThemeMenuOpen((v) => !v)}
          >
            <span className="param-label" style={{ fontSize: 11 }}>
              风格
            </span>
            <strong style={{ fontSize: 12, fontWeight: 600 }}>
              {NP3D_THEMES.find((t) => t.id === theme)?.label || theme}
            </strong>
            <span className={`np3d-theme-caret ${themeMenuOpen ? "open" : ""}`}>▴</span>
          </button>
        </div>
      )}
    </div>
  );
});
