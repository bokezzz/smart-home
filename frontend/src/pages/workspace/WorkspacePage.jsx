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

const MODE_LABELS = { cool: "制冷", heat: "制热", dry: "除湿", fan: "送风", ventilate: "自然通风" };
const FAN_LABELS = { auto: "自动风", low: "低风", mid: "中风", high: "高风" };
const LEVEL_LABELS = { low: "低挡", high: "高挡" };

function formatSceneActionText(capability, value) {
  if (capability === "power") return value ? "开启" : "关闭";
  if (capability === "position") {
    const n = Number(value);
    if (n === 0) return "关闭窗帘";
    if (n === 100) return "拉开窗帘";
    return `窗帘开合 ${n}%`;
  }
  if (capability === "target_temp") return `目标温度 ${value}℃`;
  if (capability === "mode") return `${MODE_LABELS[value] || value}模式`;
  if (capability === "fan_speed") return FAN_LABELS[value] || `风速 ${value}`;
  if (capability === "brightness") return `亮度 ${value}%`;
  if (capability === "color_temp") return `色温 ${value}K`;
  if (capability === "heat_level") return `火力 ${value} 挡`;
  if (capability === "bake_temp") return `烘烤 ${value}℃`;
  if (capability === "water_temp") return `水温 ${value}℃`;
  if (capability === "level") return LEVEL_LABELS[value] || `${value} 挡`;
  return `${capability} ${value}`;
}

export function WorkspacePage() {
  const view3dRef = useRef(null);
  const drawerRef = useRef(null);
  const hadWsDisconnectRef = useRef(false);
  const switchingPresetRef = useRef(false);
  const lastSelfSwitchRef = useRef({ presetId: null, at: 0 });

  const [devices, setDevices] = useState([]);
  const [types, setTypes] = useState([]);
  const [scenes, setScenes] = useState([]);
  const [housePresets, setHousePresets] = useState([]);
  const [powerSummary, setPowerSummary] = useState(null);
  const [selectedId, setSelectedId] = useState(null);
  const [powerAlert, setPowerAlert] = useState(null);
  const [busyCap, setBusyCap] = useState(null);
  const [busyOccupancyRoomId, setBusyOccupancyRoomId] = useState(null);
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
  const [editorMode, setEditorMode] = useState("view");
  const [sceneReasonCard, setSceneReasonCard] = useState(null);
  const [sceneDetailOpen, setSceneDetailOpen] = useState(false);

  useEffect(() => {
    if (!sceneReasonCard || sceneDetailOpen) return undefined;
    const timer = setTimeout(() => setSceneReasonCard(null), 6500);
    return () => clearTimeout(timer);
  }, [sceneReasonCard, sceneDetailOpen]);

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

  const loadAuxData = useCallback(async () => {
    const [devRes, typeRes, sceneRes, presetRes, powerRes, envRes, adaptRes] = await Promise.all([
      apiClient.listDevices().catch(() => null),
      apiClient.listFurnitureTypes().catch(() => null),
      apiClient.listScenes().catch(() => null),
      apiClient.listFloorplanPresets().catch(() => null),
      apiClient.getPowerSummary().catch(() => null),
      apiClient.getEnvLatest().catch(() => null),
      apiClient.getAdaptiveStatus().catch(() => null),
    ]);
    const nextDevices = devRes?.code === 0 ? devRes.data || [] : null;
    const nextPresets = presetRes?.code === 0 ? presetRes.data || [] : null;
    const nextEnv = envRes?.code === 0 ? envRes.data : null;

    if (nextDevices !== null) setDevices(nextDevices);
    if (typeRes?.code === 0) setTypes(typeRes.data || []);
    if (sceneRes?.code === 0) setScenes(sceneRes.data || []);
    if (nextPresets !== null) setHousePresets(nextPresets);
    if (powerRes?.code === 0) setPowerSummary(powerRes.data);
    if (nextEnv !== null) setEnvData(nextEnv);
    if (adaptRes?.code === 0) setAdaptiveStatus(adaptRes.data);

    return {
      devices: nextDevices,
      devicesById: nextDevices ? Object.fromEntries(nextDevices.map((d) => [d.device_id || d.deviceId, d])) : null,
      housePresets: nextPresets,
      envData: nextEnv,
    };
  }, []);

  const editor = useFloorplanEditor({
    showToast,
    onAfterMutate: loadAuxData,
  });

  const { floorplan, reloadFloorplan, syncEditorChanges } = editor;

  const loadAll = useCallback(async () => {
    const [fp, aux] = await Promise.all([reloadFloorplan(), loadAuxData()]);
    return { floorplan: fp, ...(aux || {}) };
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
        } else if (msg.event === "floorplan_preset_switched") {
          const incomingId = msg.payload?.preset_id;
          const isSelfRecent =
            switchingPresetRef.current ||
            (incomingId &&
              lastSelfSwitchRef.current.presetId === incomingId &&
              Date.now() - lastSelfSwitchRef.current.at < 3000);
          if (!isSelfRecent) {
            setSelectedId(null);
            setPowerAlert(null);
            setSceneReasonCard(null);
            loadAll();
          }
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
  const roomsById = useMemo(
    () => Object.fromEntries((floorplan?.rooms || []).map((r) => [r.room_id, r])),
    [floorplan]
  );
  const deviceNameMap = useMemo(() => {
    const map = {};
    for (const d of devices) map[d.device_id || d.deviceId] = d.name;
    for (const f of floorplan?.furniture || []) {
      if (f.device_id) map[f.device_id] = f.name;
    }
    return map;
  }, [devices, floorplan]);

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
          const data = res.data;
          const actions = Array.isArray(data.actions) ? data.actions : [];
          const maxDelayMs = actions.reduce((m, a) => Math.max(m, Number(a.delay_ms || 0)), 0);
          let thermalText = null;
          if (data.thermal) {
            if (data.thermal.should_run_ac === false) thermalText = "舒适保持";
            else if (data.thermal.mode) {
              const m = MODE_LABELS[data.thermal.mode] || data.thermal.mode;
              thermalText = data.thermal.target_temp != null ? `${m} ${data.thermal.target_temp}℃` : m;
            }
          }
          // 从 reasoning 中只提炼简洁环境指标（去掉大段解释与重复统计）
          const rawReason = String(data.reasoning || "");
          const envMatch = rawReason.match(/当前室温\s*[\d.-]+℃[^，。；]*湿度\s*[\d.-]+%[^，。；]*室外\s*[\d.-]+℃/);
          const envBrief = envMatch ? envMatch[0].replace("当前室温", "室内") : null;
          setSceneDetailOpen(false);
          setSceneReasonCard({
            name: data.scene_name || scene.name,
            thermalText,
            envBrief,
            staggerText: maxDelayMs > 0 ? `错峰 +${(maxDelayMs / 1000).toFixed(maxDelayMs % 1000 === 0 ? 0 : 1)}s` : null,
            summary: data.summary || { total: actions.length, success: actions.length, failed: 0, skipped: 0 },
            actions: actions.map((a) => ({
              ...a,
              deviceName: deviceNameMap[a.deviceId] || a.deviceId,
              actionText: formatSceneActionText(a.capability, a.value),
            })),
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
    [deviceNameMap, refreshDevicesAndPower, showToast]
  );

  const handleSwitchPreset = useCallback(
    async (presetId) => {
      if (switchingPresetRef.current) return null;
      switchingPresetRef.current = true;
      lastSelfSwitchRef.current = { presetId, at: Date.now() };
      try {
        const res = await apiClient.activateFloorplanPreset(presetId);
        if (res.code === 0 && res.data) {
          setSelectedId(null);
          setPowerAlert(null);
          setSceneReasonCard(null);
          const snap = await loadAll();
          lastSelfSwitchRef.current = { presetId, at: Date.now() };
          showToast(`已切换至「${res.data.preset?.name || presetId}」`);
          return {
            floorplan: snap.floorplan || res.data.floorplan,
            housePresets: snap.housePresets,
            devicesById: snap.devicesById,
            envData: snap.envData,
          };
        }
        showToast(res.message || "切换示例房屋失败");
        return null;
      } catch (err) {
        if (err?.status !== 401) {
          showToast(err?.message || "切换示例房屋失败");
        }
        return null;
      } finally {
        switchingPresetRef.current = false;
      }
    },
    [loadAll, showToast]
  );

  const handleLocateIn3D = useCallback((item) => {
    setInventoryOpen(false);
    setSelectedId(item.furniture_id);
    setDrawerOpen(true);
    setTimeout(() => {
      view3dRef.current?.focusFurniture(item);
    }, 150);
  }, []);

  const handleViewportPointerDownCapture = (event) => {
    if (!drawerOpen || event.button !== 0) return;
    if (drawerRef.current?.contains(event.target)) return;
    if (event.target?.closest?.("[data-drawer-toggle]")) return;
    setDrawerOpen(false);
  };

  const smartItems = (floorplan?.furniture || []).filter((f) => f.device_id);
  const dockScenes = scenes.slice(0, 3);

  return (
    <div className="sh-viewport" onPointerDownCapture={handleViewportPointerDownCapture}>
      {/* 一体化 3D 实景房屋与内置“空间布局” 2D 编辑器 */}
      <NeonPlan3DView
        ref={view3dRef}
        floorplan={floorplan}
        housePresets={housePresets}
        devicesById={devicesById}
        typesById={typesById}
        envData={envData}
        onSaveFloorplan={syncEditorChanges}
        onSendCommand={handleSendCommand}
        onSwitchPreset={handleSwitchPreset}
        onModeChange={setEditorMode}
        onSelectFurnitureById={(furnId) => {
          setSelectedId(furnId);
          setPowerAlert(null);
          setDrawerOpen(true);
        }}
        showToast={showToast}
      />

      {/* 底部居中：仅在全屋控家模式显示，避免在“空间布局”编辑模式下遮挡编辑器底部工具栏 */}
      {editorMode === "view" && (
      <div className="sh-dock-wrap">
        {sceneReasonCard && (
          <div className="sh-scene-pill">
            <div className="sh-scene-pill-row">
              <strong style={{ fontSize: 13 }}>{sceneReasonCard.name}</strong>
              {sceneReasonCard.thermalText && (
                <span className="chip ok">{sceneReasonCard.thermalText}</span>
              )}
              {sceneReasonCard.staggerText && (
                <span className="chip warn">{sceneReasonCard.staggerText}</span>
              )}
              <span
                className={`chip ${
                  (sceneReasonCard.summary?.failed || 0) > 0 ? "danger" : "ok"
                }`}
              >
                {sceneReasonCard.summary?.success ?? 0}/{sceneReasonCard.summary?.total ?? 0} 成功
                {(sceneReasonCard.summary?.failed || 0) > 0
                  ? ` · ${sceneReasonCard.summary.failed} 拦截`
                  : ""}
              </span>
              <button
                className="pill-btn"
                style={{ padding: "2px 8px", fontSize: 11 }}
                onClick={() => setSceneDetailOpen((v) => !v)}
              >
                {sceneDetailOpen ? "收起 ▴" : "详情 ▾"}
              </button>
              <button
                className="sh-reason-close"
                onClick={() => {
                  setSceneDetailOpen(false);
                  setSceneReasonCard(null);
                }}
                title="关闭"
              >
                ✕
              </button>
            </div>
            {sceneDetailOpen && (
              <div className="sh-scene-detail">
                {sceneReasonCard.envBrief && (
                  <div className="sh-scene-detail-note">
                    {sceneReasonCard.envBrief}
                    {sceneReasonCard.thermalText ? ` · 1℃ 滞回 → ${sceneReasonCard.thermalText}` : ""}
                  </div>
                )}
                {sceneReasonCard.actions?.length > 0 && (
                  <div className="sh-scene-detail-list">
                    {sceneReasonCard.actions.map((act, idx) => (
                      <div key={idx} className="sh-scene-detail-item">
                        <div>
                          <span>
                            {act.deviceName} · {act.actionText}
                            {act.delay_ms > 0 ? `（+${(act.delay_ms / 1000).toFixed(0)}s）` : ""}
                          </span>
                          {act.status === "power_blocked" && act.error && (
                            <div style={{ fontSize: 11, color: "var(--glass-status-danger)", marginTop: 2 }}>
                              {act.suggested_delay_ms
                                ? `错峰保护：请 ${(act.suggested_delay_ms / 1000).toFixed(1)}s 后重试`
                                : act.error.replace(/^用电安全拦截：/, "")}
                            </div>
                          )}
                        </div>
                        <span
                          className={`chip ${
                            act.status === "success"
                              ? "ok"
                              : act.status === "skipped"
                              ? "warn"
                              : "danger"
                          }`}
                        >
                          {act.status === "success"
                            ? "已执行"
                            : act.status === "power_blocked"
                            ? "过载拦截"
                            : act.status === "skipped"
                            ? "已跳过"
                            : "失败"}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        )}

        <div className="sh-float-pill sh-power-pill">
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
            data-drawer-toggle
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
      )}

      {/* 右侧平滑滑出液态玻璃抽屉（v3.0 直接控电器 + 历史功率曲线 + E1 环境接管） */}
      <aside ref={drawerRef} className={`sh-drawer ${drawerOpen ? "sh-open" : ""}`}>
        <div className="sh-head">
          <h3>{selectedItem ? selectedItem.name : "电器控制与环境看板"}</h3>
          <button className="sh-close" onClick={() => setDrawerOpen(false)} title="收起抽屉">
            ✕
          </button>
        </div>

        <div className="sh-drawer-body">
          <DeviceControlPanel
            selectedItem={selectedItem}
            roomName={selectedItem?.room_id ? (roomsById[selectedItem.room_id]?.name || selectedItem.room_id) : "未分配房间"}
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
            roomsById={roomsById}
            busyOccupancyRoomId={busyOccupancyRoomId}
            onToggleOccupancy={async (roomId, occupied) => {
              setBusyOccupancyRoomId(roomId);
              try {
                const res = await apiClient.setRoomOccupancy(roomId, occupied);
                if (res?.code === 0) {
                  if (res.data?.env) setEnvData(res.data.env);
                  refreshAdaptiveStatus();
                  refreshDevicesAndPower();
                  const rName = roomsById[roomId]?.name || roomId;
                  showToast(`${rName}已检测为${occupied ? "有人" : "无人"}`);
                } else {
                  showToast(res?.message || "切换人体感应状态失败");
                }
              } catch (err) {
                if (err?.status !== 401) {
                  showToast(err?.message || "切换人体感应状态失败，请重试");
                }
              } finally {
                setBusyOccupancyRoomId(null);
              }
            }}
            onReleaseOverride={async (roomId) => {
              try {
                await apiClient.releaseAdaptiveOverride(roomId);
                const rName = roomsById[roomId]?.name || roomId;
                showToast(`已恢复${rName}自动调节`);
                refreshAdaptiveStatus();
              } catch (err) {
                if (err?.status !== 401) {
                  showToast(err?.message || "恢复自动调节失败，请重试");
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
        initialItems={floorplan?.furniture || []}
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
