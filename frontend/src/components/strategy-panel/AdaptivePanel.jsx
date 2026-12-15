/**
 * M3.3 E1 房间环境感知与手动接管恢复面板（归属：组长）
 */
import React from "react";

export function AdaptivePanel({ envData, adaptiveStatus, onReleaseOverride }) {
  const roomsEnv = envData?.rooms || [];
  const overrides = adaptiveStatus?.manual_overrides || {};
  const overrideEntries = Object.entries(overrides);

  return (
    <div className="section-block">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <h3 className="panel-title">E1 环境感知与手动接管</h3>
        <span className="chip">{envData?.season || "等待环境上报"}</span>
      </div>

      {roomsEnv.length === 0 ? (
        <p className="brand-sub" style={{ marginTop: 6 }}>
          等待后端 /api/env/latest 与模拟器上报环境温湿度与光照。
        </p>
      ) : (
        <div style={{ marginTop: 8, display: "flex", flexDirection: "column", gap: 6 }}>
          {roomsEnv.map((r) => (
            <div key={r.room_id} className="param-item" style={{ display: "flex", justifyContent: "space-between", fontSize: 12 }}>
              <span>{r.room_name || r.room_id}</span>
              <span className="tabular">
                {r.temp ?? "--"}℃ · {r.humidity ?? "--"}% · {r.occupancy ? "有人" : "无人"}
              </span>
            </div>
          ))}
        </div>
      )}

      {overrideEntries.length > 0 && (
        <div style={{ marginTop: 8, display: "flex", flexDirection: "column", gap: 6 }}>
          {overrideEntries.map(([roomId, info]) => {
            const untilRaw = typeof info === "object" && info !== null ? info.until : info;
            const untilText = untilRaw ? String(untilRaw).slice(11, 16) : "--:--";
            return (
              <div
                key={roomId}
                className="param-item"
                style={{ display: "flex", justifyContent: "space-between", alignItems: "center", fontSize: 12 }}
              >
                <span>
                  {roomId} 手动接管至 <strong className="tabular">{untilText}</strong>
                </span>
                <button className="pill-btn" onClick={() => onReleaseOverride?.(roomId)}>
                  恢复自动
                </button>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
