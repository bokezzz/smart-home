/**
 * M3.3 E1 房间环境感知与手动接管恢复面板（归属：组长）
 */
import React from "react";

const SEASON_LABELS = {
  summer: "夏季",
  winter: "冬季",
  spring: "春季",
  autumn: "秋季",
};

function formatLocalTime(isoRaw) {
  if (!isoRaw) return "--:--";
  const dt = new Date(isoRaw);
  if (Number.isNaN(dt.getTime())) return String(isoRaw).slice(11, 16) || "--:--";
  return dt.toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit", hour12: false });
}

export function AdaptivePanel({
  envData,
  adaptiveStatus,
  roomsById = {},
  onReleaseOverride,
  onToggleOccupancy,
  busyOccupancyRoomId = null,
}) {
  const roomsEnv = envData?.rooms || [];
  const overrides = adaptiveStatus?.manual_overrides || {};
  const overrideEntries = Object.entries(overrides);
  const seasonLabel = SEASON_LABELS[envData?.season] || envData?.season || "等待同步";

  return (
    <div className="section-block">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <h3 className="panel-title">环境与自动调节</h3>
        <span className="chip">{seasonLabel}</span>
      </div>

      {overrideEntries.length > 0 && (
        <div style={{ marginTop: 8, display: "flex", flexDirection: "column", gap: 6 }}>
          {overrideEntries.map(([roomId, info]) => {
            const untilRaw = typeof info === "object" && info !== null ? info.until : info;
            const untilText = formatLocalTime(untilRaw);
            const roomName = roomsById[roomId]?.name || roomId;
            return (
              <div
                key={roomId}
                className="override-alert-row"
              >
                <span>
                  {roomName} 手动接管至 <strong className="tabular">{untilText}</strong>
                </span>
                <button className="pill-btn" onClick={() => onReleaseOverride?.(roomId)}>
                  恢复自动
                </button>
              </div>
            );
          })}
        </div>
      )}

      {roomsEnv.length === 0 ? (
        <p className="brand-sub" style={{ marginTop: 6 }}>
          暂无房间环境数据
        </p>
      ) : (
        <div style={{ marginTop: 8, display: "flex", flexDirection: "column", gap: 6 }}>
          {roomsEnv.map((r) => {
            const roomName = r.room_name || roomsById[r.room_id]?.name || r.room_id;
            const occupied = Boolean(r.occupancy);
            return (
              <div
                key={r.room_id}
                className="param-item"
                style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8, fontSize: 12 }}
              >
                <span>{roomName}</span>
                <span className="tabular" style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
                  <span>
                    {r.temp ?? "--"}℃ · {r.humidity ?? "--"}%
                  </span>
                  <button
                    type="button"
                    className={occupied ? "chip ok" : "chip"}
                    disabled={busyOccupancyRoomId === r.room_id}
                    aria-label={`切换${roomName}人体感应状态，当前${occupied ? "有人" : "无人"}`}
                    title="点击切换房间人体存在感应状态"
                    onClick={() => onToggleOccupancy?.(r.room_id, !occupied)}
                    style={{
                      cursor: busyOccupancyRoomId === r.room_id ? "wait" : "pointer",
                      fontWeight: occupied ? 600 : 400,
                      background: occupied ? "rgba(52, 199, 89, 0.14)" : undefined,
                      borderColor: occupied ? "rgba(52, 199, 89, 0.42)" : undefined,
                      padding: "2px 8px",
                    }}
                  >
                    {occupied ? "有人" : "无人"}
                  </button>
                </span>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
