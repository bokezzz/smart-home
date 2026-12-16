/**
 * M3.2 一键场景触发、调节依据卡片与居家用电安全阈值在线配置弹窗（归属：组长）
 * 支持答辩现场即兴修改功率上限或新增场景并立即生效。
 */
import React, { useCallback, useEffect, useRef, useState } from "react";
import { apiClient } from "../../api/client.js";

function GlassSelect({ value, options = [], onChange, minWidth = 104, placeholder = "请选择" }) {
  const [open, setOpen] = useState(false);
  const wrapRef = useRef(null);

  useEffect(() => {
    if (!open) return undefined;
    const onDocDown = (e) => {
      if (wrapRef.current && !wrapRef.current.contains(e.target)) setOpen(false);
    };
    const onKey = (e) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onDocDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDocDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const current = options.find((o) => String(o.value) === String(value));

  return (
    <div className="glass-select" ref={wrapRef}>
      <button
        type="button"
        className={`glass-select-trigger ${open ? "open" : ""}`}
        style={{ minWidth }}
        onClick={() => setOpen((v) => !v)}
      >
        <span>{current ? current.label : placeholder}</span>
        <span className="glass-select-caret">▾</span>
      </button>
      {open && (
        <div className="glass-select-menu" role="listbox">
          {options.map((opt) => {
            const selected = String(opt.value) === String(value);
            return (
              <button
                key={String(opt.value)}
                type="button"
                role="option"
                aria-selected={selected}
                className={`glass-select-option ${selected ? "selected" : ""}`}
                onClick={() => {
                  onChange?.(String(opt.value));
                  setOpen(false);
                }}
              >
                <span>{opt.label}</span>
                {selected && <span style={{ fontSize: 11 }}>✓</span>}
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}

const DEFAULT_POWER_CFG = {
  max_total_power_w: 8000,
  warn_ratio: 0.8,
  high_power_threshold_w: 1000,
  max_concurrent_high_power: 2,
  stagger_interval_ms: 3000,
  unattended_cutoff_minutes: 15,
  circuit_limits: { kitchen: 4000, ac: 5000, general: 3000 },
};

const MODE_LABELS = { cool: "制冷", heat: "制热", dry: "除湿", fan: "送风", ventilate: "自然通风" };
const ENUM_LABELS = {
  ...MODE_LABELS,
  auto: "自动",
  low: "低",
  mid: "中",
  high: "高",
};

function formatActionLabel(capability, value) {
  if (capability === "power") return value ? "开启" : "关闭";
  if (capability === "position") {
    const n = Number(value);
    if (n === 0) return "关闭窗帘";
    if (n === 100) return "拉开窗帘";
    return `开合 ${n}%`;
  }
  if (capability === "target_temp") return `目标温度 ${value}℃`;
  if (capability === "mode") return `${MODE_LABELS[value] || value}模式`;
  if (capability === "fan_speed") return `风速 ${ENUM_LABELS[value] || value}`;
  if (capability === "brightness") return `亮度 ${value}%`;
  if (capability === "color_temp") return `色温 ${value}K`;
  if (capability === "heat_level") return `火力 ${value} 挡`;
  if (capability === "bake_temp") return `烘烤 ${value}℃`;
  if (capability === "water_temp") return `水温 ${value}℃`;
  if (capability === "level") return `${ENUM_LABELS[value] || value}挡`;
  return `${capability} ${value}`;
}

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
              一键场景
            </button>
            <button className={`pill-btn ${tab === "power" ? "active" : ""}`} onClick={() => setTab("power")}>
              用电安全阈值
            </button>
          </div>
          <button className="pill-btn" onClick={onClose}>
            关闭
          </button>
        </div>

        {tab === "scenes" ? (
          <div className="table-wrap" style={{ overflow: "visible" }}>
            <div style={{ display: "flex", flexDirection: "column", gap: 8, padding: "10px 0" }}>
              {loading ? (
                <p className="brand-sub">正在加载场景...</p>
              ) : loadError ? (
                <p className="brand-sub" style={{ color: "var(--glass-status-danger)" }}>{loadError}</p>
              ) : scenes.length === 0 ? (
                <p className="brand-sub">暂无场景，可在下方新建。</p>
              ) : (
                scenes.map((sc) => {
                  const isEditing = editingScene?.scene_id === sc.scene_id;
                  const deviceOptions = smartItems.map((it) => ({ value: it.device_id, label: it.name }));
                  const capOptions =
                    writableCaps.length === 0
                      ? [{ value: "power", label: "开关" }]
                      : writableCaps.map((c) => ({ value: c.key, label: c.label || c.key }));
                  const enumOptions = (activeCapMeta?.options || []).map((opt) => ({
                    value: opt,
                    label: ENUM_LABELS[opt] || opt,
                  }));
                  const boolOptions = [
                    { value: "true", label: "开启" },
                    { value: "false", label: "关闭" },
                  ];

                  return (
                    <div
                      key={sc.scene_id}
                      className={`param-item scene-card-wrap ${isEditing ? "expanded" : ""}`}
                    >
                      <div
                        style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 10, cursor: "pointer" }}
                        onClick={() =>
                          setEditingScene(
                            isEditing ? null : { ...sc, actions: [...(sc.actions || [])] }
                          )
                        }
                      >
                        <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                          <strong style={{ fontSize: 13 }}>{sc.name}</strong>
                          <span className="chip">{(sc.actions || []).length} 项动作</span>
                          {sc.use_dynamic_thermal && <span className="chip ok">动态温控</span>}
                          {sc.auto_stagger_high_power && <span className="chip warn">自动错峰</span>}
                        </div>
                        <div style={{ display: "flex", gap: 6, flexShrink: 0 }} onClick={(e) => e.stopPropagation()}>
                          <button
                            className="pill-btn active"
                            disabled={busy}
                            onClick={() => handleTrigger(sc.scene_id)}
                          >
                            触发
                          </button>
                          <button
                            className={`pill-btn ${isEditing ? "active" : ""}`}
                            onClick={() =>
                              setEditingScene(
                                isEditing ? null : { ...sc, actions: [...(sc.actions || [])] }
                              )
                            }
                          >
                            {isEditing ? "收起" : "编辑"}
                          </button>
                          <button
                            className="pill-btn"
                            onClick={() => handleDeleteScene(sc.scene_id, sc.name)}
                          >
                            删除
                          </button>
                        </div>
                      </div>

                      {isEditing && (
                        <div className="scene-card-body">
                          <div style={{ display: "flex", flexDirection: "column", gap: 2 }}>
                            {(editingScene.actions || []).length === 0 ? (
                              <div className="brand-sub" style={{ padding: "4px 2px" }}>
                                暂无动作，在下方选择电器添加。
                              </div>
                            ) : (
                              (editingScene.actions || []).map((act, idx) => {
                                const devName = smartItems.find((it) => it.device_id === act.deviceId)?.name || act.deviceId;
                                return (
                                  <div key={idx} className="scene-action-row">
                                    <span>
                                      {devName} · {formatActionLabel(act.capability, act.value)}
                                      {act.delay_ms
                                        ? `（+${(act.delay_ms / 1000).toFixed(act.delay_ms % 1000 === 0 ? 0 : 1)}s）`
                                        : ""}
                                    </span>
                                    <button
                                      className="pill-btn"
                                      style={{ padding: "2px 9px", fontSize: 11 }}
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
                                );
                              })
                            )}
                          </div>

                          <div
                            style={{
                              display: "flex",
                              alignItems: "center",
                              justifyContent: "space-between",
                              gap: 8,
                              flexWrap: "wrap",
                              paddingTop: 6,
                              borderTop: "1px solid rgba(0, 0, 0, 0.05)",
                            }}
                          >
                            <div style={{ display: "flex", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
                              <GlassSelect
                                value={newActionDeviceId}
                                options={deviceOptions}
                                onChange={setNewActionDeviceId}
                                minWidth={118}
                                placeholder="选择电器"
                              />
                              <GlassSelect
                                value={activeCapMeta?.key || newActionCap}
                                options={capOptions}
                                minWidth={88}
                                onChange={(nextKey) => {
                                  setNewActionCap(nextKey);
                                  const nextMeta = writableCaps.find((c) => c.key === nextKey);
                                  if (nextMeta?.data_type === "boolean") setNewActionValue("true");
                                  else if (nextMeta?.data_type === "enum") {
                                    setNewActionValue(String(nextMeta.options?.[0] ?? ""));
                                  } else if (nextMeta?.data_type === "number") {
                                    setNewActionValue(String(nextMeta.min ?? 0));
                                  }
                                }}
                              />
                              {activeCapMeta?.data_type === "enum" ? (
                                <GlassSelect
                                  value={newActionValue}
                                  options={enumOptions}
                                  onChange={setNewActionValue}
                                  minWidth={78}
                                />
                              ) : activeCapMeta?.data_type === "number" ? (
                                <div className="glass-unit-input">
                                  <input
                                    type="number"
                                    className="tabular"
                                    min={activeCapMeta.min}
                                    max={activeCapMeta.max}
                                    step={activeCapMeta.step || 1}
                                    value={newActionValue}
                                    onChange={(e) => setNewActionValue(e.target.value)}
                                  />
                                  <span>{activeCapMeta.unit || ""}</span>
                                </div>
                              ) : (
                                <GlassSelect
                                  value={newActionValue}
                                  options={boolOptions}
                                  onChange={setNewActionValue}
                                  minWidth={76}
                                />
                              )}
                              <div className="glass-unit-input" title="启动延时（毫秒）">
                                <input
                                  type="number"
                                  className="tabular"
                                  step={500}
                                  min={0}
                                  value={newActionDelay}
                                  onChange={(e) => setNewActionDelay(e.target.value)}
                                />
                                <span>ms</span>
                              </div>
                              <button type="button" className="pill-btn" onClick={handleAddActionToDraft}>
                                + 添加
                              </button>
                            </div>

                            <div style={{ display: "flex", gap: 6 }}>
                              <button className="pill-btn active" disabled={busy} onClick={handleSaveEditingScene}>
                                保存
                              </button>
                              <button className="pill-btn" onClick={() => setEditingScene(null)}>
                                取消
                              </button>
                            </div>
                          </div>
                        </div>
                      )}
                    </div>
                  );
                })
              )}
            </div>

            {lastResult && (() => {
              const rawReason = String(lastResult.reasoning || "");
              const envMatch = rawReason.match(/当前室温\s*[\d.-]+℃[^，。；]*湿度\s*[\d.-]+%[^，。；]*室外\s*[\d.-]+℃/);
              const envBrief = envMatch ? envMatch[0].replace("当前室温", "室内") : null;
              const thermalMode = lastResult.thermal?.mode
                ? `${MODE_LABELS[lastResult.thermal.mode] || lastResult.thermal.mode}${lastResult.thermal.target_temp != null ? ` ${lastResult.thermal.target_temp}℃` : ""}`
                : null;
              return (
                <div className="param-item" style={{ marginBottom: 12 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
                    <div style={{ display: "flex", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
                      <strong style={{ fontSize: 12.5 }}>{lastResult.scene_name || "执行结果"}</strong>
                      {thermalMode && <span className="chip ok">{thermalMode}</span>}
                      <span className={`chip ${(lastResult.summary?.failed || 0) > 0 ? "danger" : "ok"}`}>
                        {lastResult.summary?.success ?? 0}/{lastResult.summary?.total ?? 0} 成功
                      </span>
                    </div>
                    <button
                      className="pill-btn"
                      style={{ padding: "2px 8px", fontSize: 11 }}
                      onClick={() => setLastResult(null)}
                    >
                      收起
                    </button>
                  </div>
                  {envBrief && (
                    <div className="brand-sub" style={{ marginTop: 4 }}>
                      {envBrief} · 1℃ 滞回
                    </div>
                  )}
                  {(lastResult.actions || []).length > 0 && (
                    <div style={{ marginTop: 8, display: "flex", flexDirection: "column", gap: 5 }}>
                      {lastResult.actions.map((act, idx) => {
                        const devName = smartItems.find((it) => it.device_id === act.deviceId)?.name || act.deviceId;
                        return (
                          <div
                            key={idx}
                            style={{ display: "flex", justifyContent: "space-between", alignItems: "center", fontSize: 12 }}
                          >
                            <div>
                              <span>
                                {devName} · {formatActionLabel(act.capability, act.value)}
                                {act.delay_ms > 0 ? `（+${(act.delay_ms / 1000).toFixed(0)}s）` : ""}
                              </span>
                              {act.status === "power_blocked" && act.error && (
                                <div style={{ fontSize: 11, color: "var(--glass-status-danger)" }}>
                                  {act.suggested_delay_ms
                                    ? `错峰保护：请 ${(act.suggested_delay_ms / 1000).toFixed(1)}s 后重试`
                                    : act.error.replace(/^用电安全拦截：/, "")}
                                </div>
                              )}
                            </div>
                            <span
                              className={`chip ${
                                act.status === "success" ? "ok" : act.status === "skipped" ? "warn" : "danger"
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
                        );
                      })}
                    </div>
                  )}
                </div>
              );
            })()}

            <form className="filter-bar" onSubmit={handleCreateScene}>
              <input
                className="glass-input"
                style={{ flex: 1 }}
                placeholder="输入新场景名称（如：观影模式）"
                value={newSceneName}
                onChange={(e) => setNewSceneName(e.target.value)}
              />
              <button type="submit" className="pill-btn active">
                新建场景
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
                {busy ? "保存中..." : "保存配置"}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
