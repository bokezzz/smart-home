/**
 * M2.3 设备状态与实时功率历史趋势曲线（归属：组长）
 * 对接 GET /api/devices/{id}/state-logs，纯 SVG 绘制轻量趋势折线。
 */
import React, { useEffect, useState } from "react";
import { apiClient } from "../../api/client.js";

export function DeviceHistoryChart({ deviceId, refreshKey = null }) {
  const [logs, setLogs] = useState([]);
  const [status, setStatus] = useState("idle");

  useEffect(() => {
    if (!deviceId) {
      setLogs([]);
      setStatus("idle");
      return;
    }
    let cancelled = false;
    setStatus((prev) => (prev === "ready" ? "ready" : "loading"));
    apiClient
      .getDeviceLogs(deviceId, 30)
      .then((res) => {
        if (!cancelled && res.code === 0) {
          setLogs(res.data || []);
          setStatus("ready");
        }
      })
      .catch(() => {
        if (!cancelled) {
          setStatus((prev) => (prev === "ready" ? "ready" : "unavailable"));
        }
      });
    return () => {
      cancelled = true;
    };
  }, [deviceId, refreshKey]);

  if (!deviceId) return null;

  // 后端 /state-logs 已按时间升序返回（旧 -> 新），折线图直接按升序从左向右绘制
  const points = logs;
  const recentLogs = [...logs].reverse().slice(0, 4);
  const maxW = Math.max(100, ...points.map((p) => Number(p.power_w ?? p.state?.power_w ?? 0)));
  const svgW = 300;
  const svgH = 92;
  const pad = 12;

  const polylinePts =
    points.length > 1
      ? points
          .map((p, idx) => {
            const x = pad + (idx / (points.length - 1)) * (svgW - pad * 2);
            const pw = Number(p.power_w ?? p.state?.power_w ?? 0);
            const y = svgH - pad - (pw / maxW) * (svgH - pad * 2);
            return `${x.toFixed(1)},${y.toFixed(1)}`;
          })
          .join(" ")
      : "";

  return (
    <div className="section-block">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <h3 className="panel-title">历史功率与状态趋势</h3>
        <span className="param-label tabular">峰值 {maxW.toFixed(0)}W</span>
      </div>

      {status === "unavailable" ? (
        <p className="brand-sub" style={{ marginTop: 6 }}>
          历史功率记录加载失败，请检查登录状态或后端连接。
        </p>
      ) : points.length === 0 ? (
        <p className="brand-sub" style={{ marginTop: 6 }}>
          暂无该电器的历史状态记录。
        </p>
      ) : (
        <>
          <svg
            viewBox={`0 0 ${svgW} ${svgH}`}
            style={{
              width: "100%",
              height: 96,
              marginTop: 8,
              borderRadius: 10,
              background: "rgba(255,255,255,0.5)",
              border: "1px solid var(--glass-divider)",
            }}
          >
            <line x1={pad} y1={svgH - pad} x2={svgW - pad} y2={svgH - pad} stroke="rgba(0,0,0,0.08)" />
            {polylinePts && (
              <polyline
                fill="none"
                stroke="#16a34a"
                strokeWidth="2"
                strokeLinejoin="round"
                points={polylinePts}
              />
            )}
            {points.map((p, idx) => {
              const x = points.length === 1 ? svgW / 2 : pad + (idx / (points.length - 1)) * (svgW - pad * 2);
              const pw = Number(p.power_w ?? p.state?.power_w ?? 0);
              const y = svgH - pad - (pw / maxW) * (svgH - pad * 2);
              return <circle key={p.id || idx} cx={x} cy={y} r="2.5" fill="#1d1d1f" />;
            })}
          </svg>

          <div style={{ marginTop: 8, display: "flex", flexDirection: "column", gap: 4 }}>
            {recentLogs.map((l, idx) => (
              <div
                key={l.id || idx}
                style={{ display: "flex", justifyContent: "space-between", fontSize: 11, color: "var(--glass-text-secondary)" }}
              >
                <span className="tabular">{String(l.created_at || "").slice(11, 19) || "--"}</span>
                <span>{l.source || "manual"}</span>
                <strong className="tabular">{Number(l.power_w ?? l.state?.power_w ?? 0)}W</strong>
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
