/**
 * 主控工作台页面（展示层 · 3D 实景与内置空间布局一体化 + 液态玻璃 Dock + 右侧滑出抽屉 · 归属：组长）
 * - M1.1 & M1.2 空间布局编辑与 3D 实景投影：components/canvas/renderer3d/*
 * - M1.3 持久化同步编排：hooks/useFloorplanEditor.js
 */
import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { apiClient, connectStateWebSocket } from "../../api/client.js";
import { FALLBACK_FURNITURE_TYPES } from "../../api/fallbackTypes.js";
import { NeonPlan3DView } from "../../components/canvas/renderer3d/NeonPlan3DView.jsx";
import { DeviceControlPanel } from "../../components/device-form/DeviceControlPanel.jsx";
import { InventoryModal } from "../../components/inventory/InventoryModal.jsx";
import { DeviceHistoryChart } from "../../components/monitor/DeviceHistoryChart.jsx";
import { AdaptivePanel } from "../../components/strategy-panel/AdaptivePanel.jsx";
import { PowerSafetyBar } from "../../components/strategy-panel/PowerSafetyBar.jsx";
import { useFloorplanEditor } from "../../hooks/useFloorplanEditor.js";
import { LoginModal } from "../login/LoginModal.jsx";
import { SceneAndPowerModal } from "../scene-editor/SceneAndPowerModal.jsx";

export function WorkspacePage() {
  const view3dRef = useRef(null);
  const hadWsDisconnectRef = useRef(false);

  const [devices, setDevices] = useState([]);
  const [types, setTypes] = useState([]);
  const [scenes, setScenes] = useState([]);
  const [powerSummary, setPowerSummary] = useState(null);
  const [selectedId, setSelectedId] = useState(null);
  const [powerAlert, setPowerAlert] = useState(null);
  const [busyCap, setBusyCap] = useState(null);
  const [wsStatus, setWsStatus] = useState("disconnected");
  const [toast, setToast] = useState(null);
  const [inventoryOpen, setInventoryOpen] = useState(false);
  const [loginOpen, setLoginOpen] = useState(false);
  const [sceneModalOpen, setSceneModalOpen] = useState(false);
  const [currentUser, setCurrentUser] = useState(null);
  const [authVersion, setAuthVersion] = useState(0);
  const [envData, setEnvData] = useState(null);
  const [adaptiveStatus, setAdaptiveStatus] = useState(null);

  const [drawerOpen, setDrawerOpen] = useState(false);
  const [sceneReasonCard, setSceneReasonCard] = useState(null);

  const showToast = useCallback((msg) => {
    setToast(msg);
    setTimeout(() => setToast((cur) => (cur === msg ? null : cur)), 2800);
  }, []);

  const refreshPowerSummary = useCallback(() => {
    apiClient.getPowerSummary().then((r) => r.code === 0 && setPowerSummary(r.data)).catch(() => {});
  }, []);

  const refreshDevicesAndPower = useCallback(() => {
    apiClient.listDevices().then((r) => r.code === 0 && setDevices(r.data || [])).catch(() => {});
    apiClient.getPowerSummary().then((r) => r.code === 0 && setPowerSummary(r.data)).catch(() => {});
  }, []);

  const refreshAdaptiveStatus = useCallback(() => {
    apiClient.getAdaptiveStatus().then((r) => r.code === 0 && setAdaptiveStatus(r.data)).catch(() => {});
  }, []);

  const loadAuxData = useCallback(() => {
    apiClient.listDevices().then((r) => r.code === 0 && setDevices(r.data || [])).catch(() => {});
    apiClient.listFurnitureTypes().then((r) => r.code === 0 && setTypes(r.data || [])).catch(() => {});
    apiClient.listScenes().then((r) => r.code === 0 && setScenes(r.data || [])).catch(() => {});
    apiClient.getPowerSummary().then((r) => r.code === 0 && setPowerSummary(r.data)).catch(() => {});
    apiClient.getEnvLatest().then((r) => r.code === 0 && setEnvData(r.data)).catch(() => {});
    apiClient.getAdaptiveStatus().then((r) => r.code === 0 && setAdaptiveStatus(r.data)).catch(() => {});
  }, []);

  const editor = useFloorplanEditor({
    showToast,
    onAfterMutate: loadAuxData,
  });

  const { floorplan, reloadFloorplan, syncEditorChanges } = editor;

  const loadAll = useCallback(async () => {
    await reloadFloorplan();
    loadAuxData();
  }, [reloadFloorplan, loadAuxData]);

  useEffect(() => {
    const onUnauth = () => {
      setCurrentUser(null);
      setLoginOpen(true);
    };
    window.addEventListener("smarthome:unauthorized", onUnauth);
    return () => window.removeEventListener("smarthome:unauthorized", onUnauth);
  }, []);

  useEffect(() => {
    const token = localStorage.getItem("smarthome.token");
    if (token) {
      apiClient
        .getMe()
        .then((r) => {
          if (r.code === 0 && r.data) {
            setCurrentUser(r.data);
            loadAll();
          } else {
            localStorage.removeItem("smarthome.token");
            setCurrentUser(null);
            setLoginOpen(true);
          }
        })
        .catch(() => {
          setLoginOpen(true);
        });
    } else {
      loadAll();
    }

    const disconnect = connectStateWebSocket(
      (msg) => {
        if (msg.event === "device_state_updated") {
          const p = msg.payload || {};
          const devId = p.deviceId || p.device_id;
          if (devId) {
            setDevices((prev) =>
              prev.map((d) =>
                (d.device_id || d.deviceId) === devId
                  ? {
                      ...d,
                      online: p.online ?? d.online,
                      current_power_w: p.current_power_w ?? d.current_power_w,
                      state: p.state ? { ...(d.state || {}), ...p.state } : d.state,
                      updated_at: p.updated_at || d.updated_at,
                    }
                  : d
              )
            );
          }
          refreshPowerSummary();
        } else if (msg.event === "env_updated") {
          if (msg.payload) setEnvData(msg.payload);
        } else if (msg.event === "scene_executed") {
          refreshDevicesAndPower();
        } else if (msg.event === "power_config_changed") {
          refreshPowerSummary();
        } else if (msg.event === "adaptive_config_changed" || msg.event === "adaptive_override_changed") {
          refreshAdaptiveStatus();
        } else if (msg.event === "power_overload_alert") {
          setPowerAlert(msg.payload?.reason || "检测到用电过载风险，操作已拦截");
          setDrawerOpen(true);
        } else if (msg.event === "device_offline_alert") {
          showToast(`设备 ${msg.payload?.deviceId} 已离线`);
          refreshDevicesAndPower();
        }
      },
      (status) => {
        setWsStatus(status);
        if (status === "disconnected") {
          hadWsDisconnectRef.current = true;
        } else if (status === "connected" && hadWsDisconnectRef.current) {
          hadWsDisconnectRef.current = false;
          loadAll();
        }
      }
    );
    return disconnect;
  }, [authVersion, loadAll, refreshAdaptiveStatus, refreshDevicesAndPower, refreshPowerSummary, showToast]);

  const effectiveTypes = useMemo(
    () => (types.length > 0 ? types : FALLBACK_FURNITURE_TYPES),
    [types]
  );
  const devicesById = useMemo(
    () => Object.fromEntries(devices.map((d) => [d.device_id || d.deviceId, d])),
    [devices]
  );
  const typesById = useMemo(
    () => Object.fromEntries(effectiveTypes.map((t) => [t.type_id, t])),
    [effectiveTypes]
  );

  const selectedItem = useMemo(
    () => (floorplan?.furniture || []).find((f) => f.furniture_id === selectedId) || null,
    [floorplan, selectedId]
  );

  const handleSendCommand = useCallback(
    async (deviceId, capability, value) => {
      setBusyCap(capability);
      setPowerAlert(null);
      try {
        const res = await apiClient.sendCommand(deviceId, capability, value);
        if (res.code === 5004 || res.data?.status === "power_blocked") {
          const reason = res.data?.error || res.message || "用电安全拦截：功率超限";
          setPowerAlert(reason);
          setDrawerOpen(true);
          showToast("已被用电安全守卫拦截");
        } else if (res.code !== 0 || res.data?.status !== "success") {
          showToast(res.data?.error || res.message || "指令执行失败");
        } else {
          showToast("指令执行成功");
        }
        refreshDevicesAndPower();
        refreshAdaptiveStatus();
      } catch (err) {
        if (err?.status !== 401) {
          showToast(err?.message || "控制指令下发失败，请检查设备与后端连接");
        }
      } finally {
        setBusyCap(null);
      }
    },
    [refreshAdaptiveStatus, refreshDevicesAndPower, showToast]
  );

  const handleQuickTriggerScene = useCallback(
    async (scene) => {
      try {
        const res = await apiClient.triggerScene(scene.scene_id);
        if (res.code === 0 && res.data) {
          setSceneReasonCard({
            title: `${res.data.scene_name || scene.name} · 动态温控与错峰依据`,
            text: res.data.reasoning || "已按当前季节、温湿度与分回路功率上限自动编排并错峰下发动作。",
          });
          refreshDevicesAndPower();
        } else {
          showToast(res.message || "场景触发失败");
        }
      } catch (err) {
        if (err?.status !== 401) {
          showToast(err?.message || "场景触发请求失败，请检查后端连接");
        }
      }
    },
    [refreshDevicesAndPower, showToast]
  );

  const handleLocateIn3D = useCallback((item) => {
    setInventoryOpen(false);
    setSelectedId(item.furniture_id);
    setDrawerOpen(true);
    setTimeout(() => {
      view3dRef.current?.focusFurniture(item);
    }, 150);
  }, []);

  const smartItems = (floorplan?.furniture || []).filter((f) => f.device_id);
  const dockScenes = scenes.slice(0, 3);

  return (
    <div className="sh-viewport">
      {/* 一体化 3D 实景房屋与内置“空间布局” 2D 编辑器 */}
      <NeonPlan3DView
        ref={view3dRef}
        floorplan={floorplan}
        devicesById={devicesById}
        typesById={typesById}
        envData={envData}
        onSaveFloorplan={syncEditorChanges}
        onSendCommand={handleSendCommand}
        onSelectFurnitureById={(furnId) => {
          setSelectedId(furnId);
          setPowerAlert(null);
          setDrawerOpen(true);
        }}
        showToast={showToast}
      />

      {/* 底部居中：F5 调节依据浮窗 + 用电负荷状态胶囊 + 控家液态玻璃 Dock（顶部完全留给 3D/空间布局原生工具栏，零遮挡） */}
      <div className="sh-dock-wrap">
        {sceneReasonCard && (
          <div className="sh-reason-card">
            <div style={{ flex: 1 }}>
              <b>{sceneReasonCard.title}</b>
              <div>{sceneReasonCard.text}</div>
            </div>
            <button
              className="sh-reason-close"
              onClick={() => setSceneReasonCard(null)}
              title="关闭"
            >
              ✕
            </button>
          </div>
        )}

        <div className="sh-float-pill" style={{ padding: "5px 12px" }}>
          <PowerSafetyBar summary={powerSummary} wsStatus={wsStatus} />
        </div>

        <nav className="sh-dock" aria-label="智能家居核心控制栏">
          {dockScenes.map((sc) => (
            <button
              key={sc.scene_id}
              className="sh-dock-btn"
              onClick={() => handleQuickTriggerScene(sc)}
            >
              {sc.name}
            </button>
          ))}

          <span className="sh-dock-sep" />

          <button className="sh-dock-btn" onClick={() => setSceneModalOpen(true)}>
            场景 / 用电阈值
          </button>
          <button className="sh-dock-btn" onClick={() => setInventoryOpen(true)}>
            设备清单
          </button>
          <button
            className={`sh-dock-btn ${drawerOpen ? "active" : ""}`}
            onClick={() => setDrawerOpen((v) => !v)}
          >
            {drawerOpen ? "收起控制" : `电器控制 (${smartItems.length})`}
          </button>

          <span className="sh-dock-sep" />

          <button className="sh-dock-btn active" onClick={() => setLoginOpen(true)}>
            {currentUser ? currentUser.display_name : "口令登录"}
          </button>
        </nav>
      </div>

      {/* 右侧平滑滑出液态玻璃抽屉（v3.0 直接控电器 + 历史功率曲线 + E1 环境接管） */}
      <aside className={`sh-drawer ${drawerOpen ? "sh-open" : ""}`}>
        <div className="sh-head">
          <h3>{selectedItem ? selectedItem.name : "电器控制与环境看板"}</h3>
          <button className="sh-close" onClick={() => setDrawerOpen(false)} title="收起抽屉">
            ✕
          </button>
        </div>

        <div className="sh-drawer-body">
          <DeviceControlPanel
            selectedItem={selectedItem}
            device={selectedItem?.device_id ? devicesById[selectedItem.device_id] : null}
            deviceType={selectedItem ? typesById[selectedItem.type_id] : null}
            powerAlert={powerAlert}
            busyCapability={busyCap}
            onSendCommand={handleSendCommand}
          />

          <DeviceHistoryChart
            deviceId={selectedItem?.device_id || null}
            refreshKey={selectedItem?.device_id ? devicesById[selectedItem.device_id]?.updated_at : null}
          />

          <AdaptivePanel
            envData={envData}
            adaptiveStatus={adaptiveStatus}
            onReleaseOverride={async (roomId) => {
              try {
                await apiClient.releaseAdaptiveOverride(roomId);
                showToast(`已恢复 ${roomId} 自动策略`);
                refreshAdaptiveStatus();
              } catch (err) {
                if (err?.status !== 401) {
                  showToast(err?.message || "恢复自动策略失败，请重试");
                }
              }
            }}
          />

          <div className="section-block">
            <h3 className="panel-title">全屋电器直达（{smartItems.length} 台）</h3>
            <div style={{ display: "flex", flexDirection: "column", gap: 6, marginTop: 8 }}>
              {smartItems.map((item) => {
                const dev = devicesById[item.device_id];
                const pw = Number(dev?.current_power_w ?? item.current_power_w ?? 0);
                const active = selectedId === item.furniture_id;
                return (
                  <button
                    key={item.furniture_id}
                    className={`pill-btn ${active ? "active" : ""}`}
                    style={{ display: "flex", justifyContent: "space-between", width: "100%" }}
                    onClick={() => {
                      setSelectedId(item.furniture_id);
                      setPowerAlert(null);
                      view3dRef.current?.focusFurniture(item);
                    }}
                  >
                    <span>{item.name}</span>
                    <span
                      className="tabular"
                      style={{ color: pw > 0 ? "var(--glass-status-ok)" : "var(--glass-text-muted)" }}
                    >
                      {pw > 0 ? `${pw}W` : "待机"}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>
        </div>
      </aside>

      <SceneAndPowerModal
        open={sceneModalOpen}
        smartItems={smartItems}
        typesById={typesById}
        onClose={() => setSceneModalOpen(false)}
        onRefresh={loadAll}
        showToast={showToast}
      />

      <InventoryModal
        open={inventoryOpen}
        rooms={floorplan?.rooms || []}
        types={types}
        devicesById={devicesById}
        onSendCommand={handleSendCommand}
        onLocateIn3D={handleLocateIn3D}
        onClose={() => setInventoryOpen(false)}
        onChanged={loadAll}
        showToast={showToast}
      />

      <LoginModal
        open={loginOpen}
        onClose={() => setLoginOpen(false)}
        onSuccess={(user) => {
          setCurrentUser(user);
          setAuthVersion((v) => v + 1);
        }}
        showToast={showToast}
      />

      {toast && <div className="glass-card toast-banner">{toast}</div>}
    </div>
  );
}
