/**
 * M1 空间画布组件（归属：组长）
 * - 渲染房间多边形、墙体与家具/智能电器（统一米制坐标）；
 * - 支持点选任意电器高亮，拖拽调整位置并实时同步坐标。
 */
import React, { useRef, useState } from "react";

const CIRCUIT_LABELS = {
  kitchen: "厨房回路",
  ac: "空调回路",
  general: "普通回路",
};

export function FloorplanCanvas({
  floorplan,
  devicesById,
  selectedFurnitureId,
  onSelectFurniture,
  onMoveFurniture,
  onSaveFloorplan,
  saving,
}) {
  const svgRef = useRef(null);
  const [draggingId, setDraggingId] = useState(null);

  const structure = floorplan?.structure || { width: 12, depth: 10, walls: [] };
  const widthM = Number(structure.width || 12);
  const depthM = Number(structure.depth || 10);
  const rooms = floorplan?.rooms || [];
  const furniture = floorplan?.furniture || [];

  const toMeterCoords = (evt) => {
    const svg = svgRef.current;
    if (!svg) return null;
    const rect = svg.getBoundingClientRect();
    const x = ((evt.clientX - rect.left) / rect.width) * widthM;
    const y = ((evt.clientY - rect.top) / rect.height) * depthM;
    return {
      x: Math.max(0.2, Math.min(widthM - 0.2, Number(x.toFixed(2)))),
      y: Math.max(0.2, Math.min(depthM - 0.2, Number(y.toFixed(2)))),
    };
  };

  const handlePointerMove = (evt) => {
    if (!draggingId) return;
    const pos = toMeterCoords(evt);
    if (pos) onMoveFurniture?.(draggingId, pos.x, pos.y, false);
  };

  const handlePointerUp = (evt) => {
    if (!draggingId) return;
    const pos = toMeterCoords(evt);
    if (pos) onMoveFurniture?.(draggingId, pos.x, pos.y, true);
    setDraggingId(null);
  };

  return (
    <section className="glass-card canvas-panel">
      <div className="panel-header">
        <div>
          <h2 className="panel-title">{floorplan?.name || "家庭空间平面图"}（米制坐标）</h2>
        </div>
        <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
          <span className="chip tabular">房间 {rooms.length}</span>
          <span className="chip tabular">家具/电器 {furniture.length}</span>
          <button className="pill-btn active" onClick={onSaveFloorplan} disabled={saving}>
            {saving ? "保存中..." : "保存平面图"}
          </button>
        </div>
      </div>

      <div className="canvas-stage">
        <svg
          ref={svgRef}
          className="floorplan-svg"
          viewBox={`0 0 ${widthM} ${depthM}`}
          onPointerMove={handlePointerMove}
          onPointerUp={handlePointerUp}
          onPointerLeave={handlePointerUp}
        >
          {/* 1m 网格背景 */}
          <defs>
            <pattern id="grid-1m" width="1" height="1" patternUnits="userSpaceOnUse">
              <path d="M 1 0 L 0 0 0 1" fill="none" stroke="rgba(0,0,0,0.06)" strokeWidth="0.03" />
            </pattern>
          </defs>
          <rect x="0" y="0" width={widthM} height={depthM} fill="url(#grid-1m)" />

          {/* 房间多边形与名称 */}
          {rooms.map((room) => {
            const pts = (room.polygon || []).map((p) => p.join(",")).join(" ");
            const cx =
              room.polygon?.length > 0
                ? room.polygon.reduce((s, p) => s + p[0], 0) / room.polygon.length
                : 1;
            const cy =
              room.polygon?.length > 0
                ? room.polygon.reduce((s, p) => s + p[1], 0) / room.polygon.length
                : 1;
            return (
              <g key={room.room_id}>
                {pts && (
                  <polygon
                    points={pts}
                    fill="rgba(255,255,255,0.48)"
                    stroke="rgba(29,29,31,0.18)"
                    strokeWidth="0.06"
                  />
                )}
                <text
                  x={cx}
                  y={cy}
                  textAnchor="middle"
                  fontSize="0.34"
                  fill="#6e6e73"
                  style={{ pointerEvents: "none", userSelect: "none" }}
                >
                  {room.name}
                </text>
              </g>
            );
          })}

          {/* 墙体线段 */}
          {(structure.walls || []).map((w) => (
            <line
              key={w.id}
              x1={w.x1}
              y1={w.y1}
              x2={w.x2}
              y2={w.y2}
              stroke="#1d1d1f"
              strokeWidth="0.14"
              strokeLinecap="round"
            />
          ))}

          {/* 家具与智能电器节点 */}
          {furniture.map((item) => {
            const dev = item.device_id ? devicesById[item.device_id] : null;
            const isSmart = Boolean(item.device_id);
            const powerW = Number(dev?.current_power_w ?? item.current_power_w ?? 0);
            const isRunning = powerW > 0 || dev?.state?.power === true;
            const isSelected = selectedFurnitureId === item.furniture_id;
            const fillColor = !isSmart
              ? "#9ca3af"
              : dev?.online === false
              ? "#d93025"
              : isRunning
              ? "#16a34a"
              : "#3b82f6";

            return (
              <g
                key={item.furniture_id}
                transform={`translate(${item.x}, ${item.y})`}
                style={{ cursor: "pointer" }}
                onPointerDown={(e) => {
                  e.stopPropagation();
                  onSelectFurniture?.(item);
                  setDraggingId(item.furniture_id);
                }}
              >
                {isSelected && (
                  <circle
                    r="0.44"
                    fill="none"
                    stroke="#1d1d1f"
                    strokeWidth="0.06"
                    strokeDasharray="0.12 0.08"
                  />
                )}
                <circle r="0.28" fill={fillColor} stroke="#ffffff" strokeWidth="0.06" />
                <text
                  y="0.56"
                  textAnchor="middle"
                  fontSize="0.26"
                  fontWeight={isSelected ? "700" : "500"}
                  fill="#1d1d1f"
                  style={{ pointerEvents: "none", userSelect: "none" }}
                >
                  {item.name}
                </text>
                {isSmart && (
                  <text
                    y="-0.38"
                    textAnchor="middle"
                    fontSize="0.22"
                    fill={powerW >= 1000 ? "#d97706" : "#5e5e63"}
                    style={{ pointerEvents: "none", userSelect: "none" }}
                  >
                    {powerW > 0 ? `${powerW}W` : CIRCUIT_LABELS[item.circuit] || "待机"}
                  </text>
                )}
              </g>
            );
          })}
        </svg>
      </div>
    </section>
  );
}
