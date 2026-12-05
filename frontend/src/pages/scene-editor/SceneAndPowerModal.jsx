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

export function SceneAndPowerModal({ open, onClose, onRefresh, showToast }) {
  const [tab, setTab] = useState("scenes");
  const [scenes, setScenes] = useState([]);
  const [lastResult, setLastResult] = useState(null);
  const [newSceneName, setNewSceneName] = useState("");
  const [powerCfg, setPowerCfg] = useState(DEFAULT_POWER_CFG);
  const [busy, setBusy] = useState(false);

  const loadData = useCallback(async () => {
    apiClient.listScenes().then((r) => r.code === 0 && setScenes(r.data || [])).catch(() => {});
    apiClient
      .getPowerConfig()
      .then((r) => {
        if (r.code === 0 && r.data) setPowerCfg({ ...DEFAULT_POWER_CFG, ...r.data });
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (open) loadData();
  }, [open, loadData]);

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
    } catch {
      showToast?.("后端 /api/scenes/{id}/trigger 尚未就绪");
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
      } else {
        showToast?.(res.message || "新建场景失败");
      }
    } catch {
      showToast?.("后端 /api/scenes 尚未就绪");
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
    } catch {
      showToast?.("后端 /api/power/config 尚未就绪");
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
              {scenes.length === 0 ? (
                <p className="brand-sub">等待后端 /api/scenes 接口就绪后自动加载回家/离家/睡眠场景。</p>
              ) : (
                scenes.map((sc) => (
                  <button
                    key={sc.scene_id}
                    className="pill-btn active"
                    disabled={busy}
                    onClick={() => handleTrigger(sc.scene_id)}
                  >
                    ▶ 触发「{sc.name}」
                  </button>
                ))
              )}
            </div>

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
