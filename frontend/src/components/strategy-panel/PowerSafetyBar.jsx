/**
 * M3.3 全屋用电安全负荷条（归属：组长）
 * 数据完全来自服务端 /api/power/summary，前端不做过载阈值业务计算。
 */
import React from "react";

const CIRCUIT_LABEL = {
  kitchen: "厨房",
  ac: "空调",
  general: "普通",
};

export function PowerSafetyBar({ summary, wsStatus }) {
  if (!summary) {
    return (
      <div className="power-bar-wrap">
        <span className="chip">用电安全负荷：等待后端 /api/power/summary 接口接入</span>
        <span className={`chip ${wsStatus === "connected" ? "ok" : "warn"}`}>
          WS {wsStatus === "connected" ? "实时同步" : "重连中"}
        </span>
      </div>
    );
  }

  const pct = Math.min(100, Math.round((summary.load_ratio || 0) * 100));
  const barColor =
    summary.status === "overload"
      ? "var(--glass-status-danger)"
      : summary.status === "warning"
      ? "var(--glass-status-warn)"
      : "var(--glass-status-ok)";

  return (
    <div className="power-bar-wrap">
      <div className="power-meter">
        <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12 }}>
          <span>
            全屋负荷{" "}
            <strong className="tabular">
              {summary.total_power_w}W / {summary.max_total_power_w}W
            </strong>
          </span>
          <span className="tabular" style={{ color: barColor, fontWeight: 600 }}>
            {pct}% · 大功率 {summary.active_high_power_count}/{summary.max_concurrent_high_power} 台
          </span>
        </div>
        <div className="power-meter-track">
          <div className="power-meter-fill" style={{ width: `${pct}%`, background: barColor }} />
        </div>
      </div>

      <div className="circuit-chips">
        {(summary.circuits || []).map((c) => {
          const cls = c.status === "overload" ? "danger" : c.status === "warning" ? "warn" : "ok";
          return (
            <span key={c.circuit} className={`chip tabular ${cls}`}>
              {CIRCUIT_LABEL[c.circuit] || c.circuit} {c.current_power_w}/{c.limit_power_w}W
            </span>
          );
        })}
        <span className={`chip ${wsStatus === "connected" ? "ok" : "warn"}`}>
          WS {wsStatus === "connected" ? "在线" : "断开"}
        </span>
      </div>
    </div>
  );
}
