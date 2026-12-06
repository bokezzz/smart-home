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
} from "./hassHostAdapter.js";
import { NP3D_THEMES, resolve3DSpec, toEntityId } from "./modelCatalog.js";

export const NeonPlan3DView = forwardRef(function NeonPlan3DView(
  {
    floorplan,
    devicesById,
    typesById,
    envData,
    onSaveFloorplan,
    onSendCommand,
    onSelectFurnitureById,
    showToast,
  },
  ref
) {
  const hostWrapRef = useRef(null);
  const panelElRef = useRef(null);
  const controllerRef = useRef(null);
  const entityToFurnRef = useRef({});
  const snapshotRef = useRef({ floorplan, devicesById, typesById, envData });
  const prevFpKeyRef = useRef("");

  const [ready, setReady] = useState(false);
  const [theme, setTheme] = useState(() => {
    try {
      return localStorage.getItem("neonplan3d.theme") || "cardboard";
    } catch {
      return "cardboard";
    }
  });

  snapshotRef.current = { floorplan, devicesById, typesById, envData };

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

  // 初始化挂载 Web Component 与防腐宿主控制器
  useEffect(() => {
    let cancelled = false;
    const controller = createNeonHostController({
      getSnapshot: () => snapshotRef.current,
      onSaveFloorplan,
      onDispatchCommand: onSendCommand,
      onSelectFurnitureById,
      showToast,
    });
    controllerRef.current = controller;

    async function mount() {
      try {
        await ensureNeonPlanEngineLoaded();
        if (cancelled || !hostWrapRef.current) return;

        let panel = panelElRef.current;
        if (!panel) {
          panel = document.createElement("neonplan3d-panel");
          panel.style.display = "block";
          panel.style.width = "100%";
          panel.style.height = "100%";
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
        showToast?.("加载 3D 渲染引擎失败，请切换至 2D 画布");
      }
    }

    mount();

    const onMoreInfo = (evt) => {
      const entityId = evt?.detail?.entityId;
      const furnId = entityId ? entityToFurnRef.current[entityId] : null;
      if (furnId) {
        onSelectFurnitureById?.(furnId);
      }
    };
    const onResize = () => {
      if (panelElRef.current) panelElRef.current.narrow = window.innerWidth < 870;
    };

    window.addEventListener("hass-more-info", onMoreInfo);
    window.addEventListener("resize", onResize);
    return () => {
      cancelled = true;
      window.removeEventListener("hass-more-info", onMoreInfo);
      window.removeEventListener("resize", onResize);
    };
  }, [onSaveFloorplan, onSelectFurnitureById, onSendCommand, showToast]);

  // 当后端平面图、设备状态或环境数据变化时，同步投影至 3D 场景
  useEffect(() => {
    if (!ready || !controllerRef.current || !panelElRef.current) return;
    let active = true;

    controllerRef.current.buildHassObject().then(({ hass, entityToFurnitureMap }) => {
      if (!active || !panelElRef.current) return;
      entityToFurnRef.current = entityToFurnitureMap;
      panelElRef.current.hass = hass;

      const fpKey = JSON.stringify({
        id: floorplan?.floorplan_id,
        rooms: floorplan?.rooms?.length,
        furn: (floorplan?.furniture || []).map((f) => `${f.furniture_id}:${f.x}:${f.y}:${f.rotation}`),
      });
      if (prevFpKeyRef.current && prevFpKeyRef.current !== fpKey) {
        controllerRef.current.notifyBuilding("main");
      }
      prevFpKeyRef.current = fpKey;
    });

    return () => {
      active = false;
    };
  }, [ready, floorplan, devicesById, typesById, envData]);

  const handleSwitchTheme = (nextTheme) => {
    setTheme(nextTheme);
    try {
      localStorage.setItem("neonplan3d.theme", nextTheme);
      localStorage.setItem("neonplan3d.editor_style", nextTheme);
    } catch {
      // ignore
    }
    // 重新挂载面板使主题即时生效
    if (hostWrapRef.current && panelElRef.current) {
      const parent = hostWrapRef.current;
      const nextPanel = document.createElement("neonplan3d-panel");
      nextPanel.style.display = "block";
      nextPanel.style.width = "100%";
      nextPanel.style.height = "100%";
      nextPanel.hass = panelElRef.current.hass;
      nextPanel.narrow = window.innerWidth < 870;
      parent.innerHTML = "";
      parent.appendChild(nextPanel);
      panelElRef.current = nextPanel;
    }
  };

  return (
    <div className="np3d-stage-wrap">
      {!ready && (
        <div className="np3d-loading glass-card">
          <span>正在加载 3D 空间渲染引擎...</span>
        </div>
      )}
      <div ref={hostWrapRef} className="np3d-mount" />

      {/* 左下悬浮：3D 视觉主题切换胶囊 */}
      <div className="np3d-theme-pill sh-float-pill">
        <span className="param-label" style={{ fontSize: 11 }}>
          风格
        </span>
        {NP3D_THEMES.map((t) => (
          <button
            key={t.id}
            type="button"
            className={`pill-btn ${theme === t.id ? "active" : ""}`}
            style={{ padding: "3px 9px", fontSize: 11 }}
            onClick={() => handleSwitchTheme(t.id)}
          >
            {t.label}
          </button>
        ))}
      </div>
    </div>
  );
});
