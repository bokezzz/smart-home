/**
 * 主控工作台页面（展示层 · 归属：组长）
 * 聚合 M1 空间画布 + M2.1 直接控电器与实时参数面板 + M3.3 全屋用电安全负荷条。
 */
import React, { useCallback, useEffect, useMemo, useState } from "react";
import { apiClient, connectStateWebSocket } from "../../api/client.js";
import { FloorplanCanvas } from "../../components/canvas/FloorplanCanvas.jsx";
import { DeviceControlPanel } from "../../components/device-form/DeviceControlPanel.jsx";
import { InventoryModal } from "../../components/inventory/InventoryModal.jsx";
import { DeviceHistoryChart } from "../../components/monitor/DeviceHistoryChart.jsx";
import { AdaptivePanel } from "../../components/strategy-panel/AdaptivePanel.jsx";
import { PowerSafetyBar } from "../../components/strategy-panel/PowerSafetyBar.jsx";
import { LoginModal } from "../login/LoginModal.jsx";
import { SceneAndPowerModal } from "../scene-editor/SceneAndPowerModal.jsx";

export function WorkspacePage() {
  const [floorplan, setFloorplan] = useState(null);
  const [devices, setDevices] = useState([]);
  const [types, setTypes] = useState([]);
  const [powerSummary, setPowerSummary] = useState(null);
  const [selectedId, setSelectedId] = useState(null);
  const [powerAlert, setPowerAlert] = useState(null);
  const [busyCap, setBusyCap] = useState(null);
  const [saving, setSaving] = useState(false);
  const [wsStatus, setWsStatus] = useState("disconnected");
  const [toast, setToast] = useState(null);
  const [inventoryOpen, setInventoryOpen] = useState(false);
  const [loginOpen, setLoginOpen] = useState(false);
  const [sceneModalOpen, setSceneModalOpen] = useState(false);
  const [currentUser, setCurrentUser] = useState(null);
  const [envData, setEnvData] = useState(null);
  const [adaptiveStatus, setAdaptiveStatus] = useState(null);

  const showToast = useCallback((msg) => {
    setToast(msg);
    setTimeout(() => setToast((cur) => (cur === msg ? null : cur)), 3200);
  }, []);

  const loadAll = useCallback(async () => {
    try {
      const fpRes = await apiClient.getFloorplan();
      if (fpRes.code === 0) setFloorplan(fpRes.data);
    } catch {
      showToast("无法连接后端 /api/floorplan，请先启动后端服务");
    }

    // 组员 1 / 组员 2 负责的接口尚未上线时优雅容错，不阻断画布展示
    apiClient.listDevices().then((r) => r.code === 0 && setDevices(r.data || [])).catch(() => {});
    apiClient.listFurnitureTypes().then((r) => r.code === 0 && setTypes(r.data || [])).catch(() => {});
    apiClient.getPowerSummary().then((r) => r.code === 0 && setPowerSummary(r.data)).catch(() => {});
    apiClient.getEnvLatest().then((r) => r.code === 0 && setEnvData(r.data)).catch(() => {});
    apiClient.getAdaptiveStatus().then((r) => r.code === 0 && setAdaptiveStatus(r.data)).catch(() => {});
  }, [showToast]);

  useEffect(() => {
    loadAll();
    if (localStorage.getItem("smarthome.token")) {
      apiClient
        .getMe()
        .then((r) => {
          if (r.code === 0 && r.data) setCurrentUser(r.data);
        })
        .catch(() => {});
    }
    const disconnect = connectStateWebSocket(
      (msg) => {
        if (
          msg.event === "device_state_updated" ||
          msg.event === "env_updated" ||
          msg.event === "scene_executed" ||
          msg.event === "adaptive_override_changed"
        ) {
          loadAll();
        } else if (msg.event === "power_overload_alert") {
          setPowerAlert(msg.payload?.reason || "检测到用电过载风险，操作已拦截");
        } else if (msg.event === "device_offline_alert") {
          showToast(`设备 ${msg.payload?.deviceId} 已离线`);
          loadAll();
        }
      },
      setWsStatus
    );
    return disconnect;
  }, [loadAll, showToast]);

  const devicesById = useMemo(
    () => Object.fromEntries(devices.map((d) => [d.device_id || d.deviceId, d])),
    [devices]
  );
  const typesById = useMemo(
    () => Object.fromEntries(types.map((t) => [t.type_id, t])),
    [types]
  );

  const selectedItem = useMemo(
    () => (floorplan?.furniture || []).find((f) => f.furniture_id === selectedId) || null,
    [floorplan, selectedId]
  );

  const handleMoveFurniture = useCallback(
    async (furnitureId, x, y, commit) => {
      setFloorplan((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          furniture: prev.furniture.map((f) =>
            f.furniture_id === furnitureId ? { ...f, x, y } : f
          ),
        };
      });
      if (commit) {
        try {
          await apiClient.updateFurniture(furnitureId, { x, y });
          showToast("坐标已同步保存");
        } catch {
          showToast("坐标保存失败");
        }
      }
    },
    [showToast]
  );

  const handleSaveFloorplan = useCallback(async () => {
    if (!floorplan) return;
    setSaving(true);
    try {
      const res = await apiClient.saveFloorplan(floorplan);
      if (res.code === 0) {
        setFloorplan(res.data);
        showToast("平面图已持久化保存");
      }
    } catch {
      showToast("平面图保存失败");
    } finally {
      setSaving(false);
    }
  }, [floorplan, showToast]);

  const handleSendCommand = useCallback(
    async (deviceId, capability, value) => {
      setBusyCap(capability);
      setPowerAlert(null);
      try {
        const res = await apiClient.sendCommand(deviceId, capability, value);
        if (res.code === 5004 || res.data?.status === "power_blocked") {
          const reason = res.data?.error || res.message || "用电安全拦截：功率超限";
          setPowerAlert(reason);
          showToast("已被用电安全守卫拦截");
        } else if (res.code !== 0 || res.data?.status !== "success") {
          showToast(res.data?.error || res.message || "指令执行失败");
        } else {
          showToast("指令执行成功");
        }
        loadAll();
      } catch {
        showToast("后端控制接口 /api/devices/{id}/commands 尚未就绪");
      } finally {
        setBusyCap(null);
      }
    },
    [loadAll, showToast]
  );

  const smartItems = (floorplan?.furniture || []).filter((f) => f.device_id);

  return (
    <div className="workspace-shell">
      <header className="glass-card topbar">
        <div>
          <h1 className="brand-title">智能家居与居家用电安全控制台</h1>
          <p className="brand-sub">点选电器直接控制参数 · 防多台大功率电器并发过载</p>
        </div>
        <PowerSafetyBar summary={powerSummary} wsStatus={wsStatus} />
        <div style={{ display: "flex", gap: 8 }}>
          <button className="pill-btn" onClick={() => setSceneModalOpen(true)}>
            场景 / 用电阈值
          </button>
          <button className="pill-btn" onClick={() => setInventoryOpen(true)}>
            物品清单 / 导入导出
          </button>
          <button className="pill-btn active" onClick={() => setLoginOpen(true)}>
            {currentUser ? currentUser.display_name : "口令登录"}
          </button>
        </div>
      </header>

      <main className="workspace-body">
        <FloorplanCanvas
          floorplan={floorplan}
          devicesById={devicesById}
          selectedFurnitureId={selectedId}
          onSelectFurniture={(item) => {
            setSelectedId(item.furniture_id);
            setPowerAlert(null);
          }}
          onMoveFurniture={handleMoveFurniture}
          onSaveFloorplan={handleSaveFloorplan}
          saving={saving}
        />

        <aside className="glass-card side-panel">
          <DeviceControlPanel
            selectedItem={selectedItem}
            device={selectedItem?.device_id ? devicesById[selectedItem.device_id] : null}
            deviceType={selectedItem ? typesById[selectedItem.type_id] : null}
            powerAlert={powerAlert}
            busyCapability={busyCap}
            onSendCommand={handleSendCommand}
          />

          <DeviceHistoryChart deviceId={selectedItem?.device_id || null} />

          <AdaptivePanel
            envData={envData}
            adaptiveStatus={adaptiveStatus}
            onReleaseOverride={async (roomId) => {
              try {
                await apiClient.releaseAdaptiveOverride(roomId);
                showToast(`已恢复 ${roomId} 自动策略`);
                loadAll();
              } catch {
                showToast("后端 /api/adaptive/override/release 尚未就绪");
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
                    }}
                  >
                    <span>{item.name}</span>
                    <span className="tabular" style={{ color: pw > 0 ? "var(--glass-status-ok)" : "var(--glass-text-muted)" }}>
                      {pw > 0 ? `${pw}W` : "待机"}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>
        </aside>
      </main>

      <SceneAndPowerModal
        open={sceneModalOpen}
        smartItems={smartItems}
        onClose={() => setSceneModalOpen(false)}
        onRefresh={loadAll}
        showToast={showToast}
      />

      <InventoryModal
        open={inventoryOpen}
        rooms={floorplan?.rooms || []}
        types={types}
        onClose={() => setInventoryOpen(false)}
        onChanged={loadAll}
        showToast={showToast}
      />

      <LoginModal
        open={loginOpen}
        onClose={() => setLoginOpen(false)}
        onSuccess={setCurrentUser}
        showToast={showToast}
      />

      {toast && <div className="glass-card toast-banner">{toast}</div>}
    </div>
  );
}
