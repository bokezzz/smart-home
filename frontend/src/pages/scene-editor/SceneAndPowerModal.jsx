/**
 * M3.2 一键场景触发、调节依据卡片与居家用电安全阈值在线配置弹窗（归属：组长）
 * 支持答辩现场即兴修改功率上限或新增场景并立即生效。
 */
import React, { useCallback, useEffect, useState } from "react";
import { apiClient } from "../../api/client.js";

const DEFAULT_POWER_CFG = {
  max_total_power_w: 8000,
  warn_ratio: 0.8,
  high_power_threshold_w: 1000,
  max_concurrent_high_power: 2,
  stagger_interval_ms: 3000,
  unattended_cutoff_minutes: 15,
  circuit_limits: { kitchen: 4000, ac: 5000, general: 3000 },
};

export function SceneAndPowerModal({ open, smartItems = [], typesById = {}, onClose, onRefresh, showToast }) {
  const [tab, setTab] = useState("scenes");
  const [scenes, setScenes] = useState([]);
  const [loading, setLoading] = useState(false);
  const [loadError, setLoadError] = useState(null);
  const [lastResult, setLastResult] = useState(null);
  const [newSceneName, setNewSceneName] = useState("");
  const [editingScene, setEditingScene] = useState(null);
  const [newActionDeviceId, setNewActionDeviceId] = useState("");
  const [newActionCap, setNewActionCap] = useState("power");
  const [newActionValue, setNewActionValue] = useState("true");
  const [newActionDelay, setNewActionDelay] = useState(0);
  const [powerCfg, setPowerCfg] = useState(DEFAULT_POWER_CFG);
  const [busy, setBusy] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const [scRes, pwRes] = await Promise.all([apiClient.listScenes(), apiClient.getPowerConfig()]);
      if (scRes.code === 0) setScenes(scRes.data || []);
      else setLoadError(scRes.message || "加载场景列表失败");
      if (pwRes.code === 0 && pwRes.data) setPowerCfg({ ...DEFAULT_POWER_CFG, ...pwRes.data });
    } catch (err) {
      setLoadError(err?.message || "加载场景与阈值失败，请检查网络连接");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (open) loadData();
  }, [open, loadData]);

  useEffect(() => {
    if (!newActionDeviceId && smartItems.length > 0) {
      setNewActionDeviceId(smartItems[0].device_id);
    }
  }, [smartItems, newActionDeviceId]);

  const selectedSmartItem = smartItems.find((it) => it.device_id === newActionDeviceId) || null;
  const writableCaps = (typesById[selectedSmartItem?.type_id]?.capabilities || []).filter(
    (c) => c.writable !== false
  );
  const activeCapMeta = writableCaps.find((c) => c.key === newActionCap) || writableCaps[0] || null;

  useEffect(() => {
    if (writableCaps.length > 0 && !writableCaps.some((c) => c.key === newActionCap)) {
      const first = writableCaps[0];
      setNewActionCap(first.key);
      if (first.data_type === "boolean") setNewActionValue("true");
      else if (first.data_type === "enum") setNewActionValue(String(first.options?.[0] ?? ""));
      else setNewActionValue(String(first.min ?? 0));
    }
  }, [newActionDeviceId, writableCaps, newActionCap]);

  if (!open) return null;

  const handleTrigger = async (sceneId) => {
    setBusy(true);
    try {
      const res = await apiClient.triggerScene(sceneId);
      if (res.code === 0) {
        setLastResult(res.data);
        showToast?.(`已触发场景「${res.data?.scene_name || sceneId}」`);
        onRefresh?.();
      } else {
        showToast?.(res.message || "场景触发失败");
      }
    } catch (err) {
      showToast?.(err?.message || "场景触发请求失败");
    } finally {
      setBusy(false);
    }
  };

  const handleCreateScene = async (e) => {
    e.preventDefault();
    if (!newSceneName.trim()) return;
    try {
      const res = await apiClient.createScene({
        name: newSceneName.trim(),
        use_dynamic_thermal: true,
        auto_stagger_high_power: true,
        actions: [],
      });
      if (res.code === 0) {
        setNewSceneName("");
        showToast?.("自定义场景已保存");
        loadData();
        onRefresh?.();
      } else {
        showToast?.(res.message || "新建场景失败");
      }
    } catch (err) {
      showToast?.(err?.message || "新建场景请求失败");
    }
  };

  const handleDeleteScene = async (sceneId, name) => {
    try {
      const res = await apiClient.deleteScene(sceneId);
      if (res.code === 0) {
        if (editingScene?.scene_id === sceneId) setEditingScene(null);
        showToast?.(`已删除场景「${name}」`);
        loadData();
        onRefresh?.();
      } else {
        showToast?.(res.message || "删除场景失败");
      }
    } catch (err) {
      showToast?.(err?.message || "删除场景请求失败");
    }
  };

  const handleAddActionToDraft = () => {
    if (!editingScene || !newActionDeviceId) return;
    const capKey = activeCapMeta?.key || newActionCap || "power";
    let parsedValue = newActionValue === "true";
    if (activeCapMeta?.data_type === "number") {
      parsedValue = Number(newActionValue);
    } else if (activeCapMeta?.data_type === "enum") {
      parsedValue = String(newActionValue);
    }
    const action = {
      deviceId: newActionDeviceId,
      capability: capKey,
      value: parsedValue,
      delay_ms: Number(newActionDelay) || 0,
    };
    setEditingScene({
      ...editingScene,
      actions: [...(editingScene.actions || []), action],
    });
  };

  const handleSaveEditingScene = async () => {
    if (!editingScene) return;
    setBusy(true);
    try {
      const res = await apiClient.updateScene(editingScene.scene_id, {
        name: editingScene.name,
        use_dynamic_thermal: editingScene.use_dynamic_thermal ?? true,
        auto_stagger_high_power: editingScene.auto_stagger_high_power ?? true,
        condition: editingScene.condition || null,
        actions: editingScene.actions || [],
      });
      if (res.code === 0) {
        showToast?.(`场景「${editingScene.name}」动作配置已保存`);
        setEditingScene(null);
        loadData();
        onRefresh?.();
      } else {
        showToast?.(res.message || "保存场景失败");
      }
    } catch (err) {
      showToast?.(err?.message || "保存场景请求失败");
    } finally {
      setBusy(false);
    }
  };

  const handleSavePowerCfg = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await apiClient.updatePowerConfig(powerCfg);
      if (res.code === 0) {
        showToast?.("用电安全阈值已更新并立即生效");
        onRefresh?.();
      } else {
        showToast?.(res.message || "保存失败");
      }
    } catch (err) {
      showToast?.(err?.message || "保存用电安全阈值请求失败");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="glass-card modal-box" style={{ maxWidth: 740 }} onClick={(e) => e.stopPropagation()}>
        <div className="panel-header">
          <div style={{ display: "flex", gap: 8 }}>
            <button className={`pill-btn ${tab === "scenes" ? "active" : ""}`} onClick={() => setTab("scenes")}>
              F5 一键场景与错峰策略
            </button>
            <button className={`pill-btn ${tab === "power" ? "active" : ""}`} onClick={() => setTab("power")}>
              用电安全阈值在线配置
            </button>
          </div>
          <button className="pill-btn" onClick={onClose}>
            关闭
          </button>
        </div>

        {tab === "scenes" ? (
          <div className="table-wrap">
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap", padding: "10px 0" }}>
              {loading ? (
                <p className="brand-sub">正在加载场景列表...</p>
              ) : loadError ? (
                <p className="brand-sub" style={{ color: "var(--glass-status-danger)" }}>{loadError}</p>
              ) : scenes.length === 0 ? (
                <p className="brand-sub">当前暂无场景，请在下方输入名称新建自定义场景。</p>
              ) : (
                scenes.map((sc) => (
                  <div key={sc.scene_id} style={{ display: "inline-flex", gap: 4, alignItems: "center" }}>
                    <button
                      className="pill-btn active"
                      disabled={busy}
                      onClick={() => handleTrigger(sc.scene_id)}
                    >
                      ▶ 触发「{sc.name}」
                    </button>
                    <button
                      className="pill-btn"
                      onClick={() => setEditingScene({ ...sc, actions: [...(sc.actions || [])] })}
                    >
                      编辑动作
                    </button>
                    <button
                      className="pill-btn"
                      onClick={() => handleDeleteScene(sc.scene_id, sc.name)}
                    >
                      删
                    </button>
                  </div>
                ))
              )}
            </div>

            {editingScene && (
              <div className="param-item" style={{ marginBottom: 12 }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <div className="param-label">编辑场景「{editingScene.name}」动作集（共 {(editingScene.actions || []).length} 条）</div>
                  <div style={{ display: "flex", gap: 6 }}>
                    <button className="pill-btn active" disabled={busy} onClick={handleSaveEditingScene}>
                      保存动作配置
                    </button>
                    <button className="pill-btn" onClick={() => setEditingScene(null)}>
                      取消
                    </button>
                  </div>
                </div>
                <div style={{ marginTop: 8, display: "flex", flexDirection: "column", gap: 4 }}>
                  {(editingScene.actions || []).map((act, idx) => (
                    <div key={idx} style={{ display: "flex", justifyContent: "space-between", fontSize: 12 }}>
                      <span>
                        · {act.deviceId} ({act.capability}={String(act.value)}) · 延时 {act.delay_ms || 0}ms
                      </span>
                      <button
                        className="pill-btn"
                        onClick={() =>
                          setEditingScene({
                            ...editingScene,
                            actions: editingScene.actions.filter((_, i) => i !== idx),
                          })
                        }
                      >
                        移除
                      </button>
                    </div>
                  ))}
                </div>
                <div className="filter-bar" style={{ marginTop: 8, paddingBottom: 0 }}>
                  <select
                    className="glass-input"
                    value={newActionDeviceId}
                    onChange={(e) => setNewActionDeviceId(e.target.value)}
                  >
                    {smartItems.map((it) => (
                      <option key={it.device_id} value={it.device_id}>
                        {it.name} ({it.device_id})
                      </option>
                    ))}
                  </select>
                  <select
                    className="glass-input"
                    value={activeCapMeta?.key || newActionCap}
                    onChange={(e) => {
                      const nextKey = e.target.value;
                      setNewActionCap(nextKey);
                      const nextMeta = writableCaps.find((c) => c.key === nextKey);
                      if (nextMeta?.data_type === "boolean") setNewActionValue("true");
                      else if (nextMeta?.data_type === "enum") setNewActionValue(String(nextMeta.options?.[0] ?? ""));
                      else if (nextMeta?.data_type === "number") setNewActionValue(String(nextMeta.min ?? 0));
                    }}
                  >
                    {writableCaps.length === 0 ? (
                      <option value="power">开关 (power)</option>
                    ) : (
                      writableCaps.map((c) => (
                        <option key={c.key} value={c.key}>
                          {c.label || c.key} ({c.key})
                        </option>
                      ))
                    )}
                  </select>
                  {activeCapMeta?.data_type === "enum" ? (
                    <select
                      className="glass-input"
                      value={newActionValue}
                      onChange={(e) => setNewActionValue(e.target.value)}
                    >
                      {(activeCapMeta.options || []).map((opt) => (
                        <option key={opt} value={opt}>
                          {opt}
                        </option>
                      ))}
                    </select>
                  ) : activeCapMeta?.data_type === "number" ? (
                    <input
                      className="glass-input"
                      type="number"
                      style={{ width: 92 }}
                      min={activeCapMeta.min}
                      max={activeCapMeta.max}
                      step={activeCapMeta.step || 1}
                      value={newActionValue}
                      onChange={(e) => setNewActionValue(e.target.value)}
                      placeholder={`${activeCapMeta.min ?? 0}~${activeCapMeta.max ?? 100}`}
                    />
                  ) : (
                    <select
                      className="glass-input"
                      value={newActionValue}
                      onChange={(e) => setNewActionValue(e.target.value)}
                    >
                      <option value="true">开启 (true)</option>
                      <option value="false">关闭 (false)</option>
                    </select>
                  )}
                  <input
                    type="number"
                    className="glass-input tabular"
                    style={{ width: 90 }}
                    step={500}
                    min={0}
                    value={newActionDelay}
                    onChange={(e) => setNewActionDelay(e.target.value)}
                    placeholder="延时ms"
                  />
                  <button type="button" className="pill-btn" onClick={handleAddActionToDraft}>
                    + 添加动作
                  </button>
                </div>
              </div>
            )}

            {lastResult && (
              <div className="param-item" style={{ marginBottom: 12 }}>
                <div className="param-label">动态温控与大功率错峰调节依据</div>
                <div style={{ fontSize: 13, marginTop: 4, lineHeight: 1.5 }}>{lastResult.reasoning}</div>
                {(lastResult.actions || []).length > 0 && (
                  <div style={{ marginTop: 8, display: "flex", flexDirection: "column", gap: 4 }}>
                    {lastResult.actions.map((act, idx) => (
                      <div key={idx} style={{ fontSize: 12, color: "var(--glass-text-secondary)" }}>
                        · {act.deviceId} ({act.capability}={String(act.value)}) · 延时 {act.delay_ms || 0}ms ·{" "}
                        <strong>{act.status}</strong>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            <form className="filter-bar" onSubmit={handleCreateScene}>
              <input
                className="glass-input"
                style={{ flex: 1 }}
                placeholder="现场即兴新增场景名称（如：节能观影模式）"
                value={newSceneName}
                onChange={(e) => setNewSceneName(e.target.value)}
              />
              <button type="submit" className="pill-btn active">
                + 新增可配置场景
              </button>
            </form>
          </div>
        ) : (
          <form onSubmit={handleSavePowerCfg} className="table-wrap" style={{ paddingTop: 12 }}>
            <div className="param-grid">
              <div className="param-item">
                <div className="param-label">全屋总闸功率上限 (W)</div>
                <input
                  type="number"
                  className="glass-input tabular"
                  style={{ width: "100%", marginTop: 4 }}
                  value={powerCfg.max_total_power_w}
                  onChange={(e) => setPowerCfg({ ...powerCfg, max_total_power_w: Number(e.target.value) })}
                />
              </div>
              <div className="param-item">
                <div className="param-label">最大并发大功率电器台数</div>
                <input
                  type="number"
                  min={1}
                  max={10}
                  className="glass-input tabular"
                  style={{ width: "100%", marginTop: 4 }}
                  value={powerCfg.max_concurrent_high_power}
                  onChange={(e) => setPowerCfg({ ...powerCfg, max_concurrent_high_power: Number(e.target.value) })}
                />
              </div>
              <div className="param-item">
                <div className="param-label">厨房回路上限 (W)</div>
                <input
                  type="number"
                  className="glass-input tabular"
                  style={{ width: "100%", marginTop: 4 }}
                  value={powerCfg.circuit_limits?.kitchen ?? 4000}
                  onChange={(e) =>
                    setPowerCfg({
                      ...powerCfg,
                      circuit_limits: { ...powerCfg.circuit_limits, kitchen: Number(e.target.value) },
                    })
                  }
                />
              </div>
              <div className="param-item">
                <div className="param-label">空调回路上限 (W)</div>
                <input
                  type="number"
                  className="glass-input tabular"
                  style={{ width: "100%", marginTop: 4 }}
                  value={powerCfg.circuit_limits?.ac ?? 5000}
                  onChange={(e) =>
                    setPowerCfg({
                      ...powerCfg,
                      circuit_limits: { ...powerCfg.circuit_limits, ac: Number(e.target.value) },
                    })
                  }
                />
              </div>
              <div className="param-item">
                <div className="param-label">普通回路上限 (W)</div>
                <input
                  type="number"
                  className="glass-input tabular"
                  style={{ width: "100%", marginTop: 4 }}
                  value={powerCfg.circuit_limits?.general ?? 3000}
                  onChange={(e) =>
                    setPowerCfg({
                      ...powerCfg,
                      circuit_limits: { ...powerCfg.circuit_limits, general: Number(e.target.value) },
                    })
                  }
                />
              </div>
              <div className="param-item">
                <div className="param-label">大功率错峰启动间隔 (ms)</div>
                <input
                  type="number"
                  step={500}
                  className="glass-input tabular"
                  style={{ width: "100%", marginTop: 4 }}
                  value={powerCfg.stagger_interval_ms}
                  onChange={(e) => setPowerCfg({ ...powerCfg, stagger_interval_ms: Number(e.target.value) })}
                />
              </div>
            </div>

            <div style={{ marginTop: 14, display: "flex", justifyContent: "flex-end" }}>
              <button type="submit" className="pill-btn active" disabled={busy}>
                {busy ? "保存中..." : "保存阈值并立即生效"}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
