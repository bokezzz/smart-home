/**
 * M2.1 直接控电器与实时参数面板（配置驱动，严禁按设备类型写死表单分支）
 * 归属：组长
 */
import React, { useEffect, useState } from "react";

const CIRCUIT_NAMES = {
  kitchen: "厨房回路",
  ac: "空调回路",
  general: "普通回路",
};

export function DeviceControlPanel({
  selectedItem,
  device,
  deviceType,
  powerAlert,
  busyCapability,
  onSendCommand,
}) {
  const [draftNumbers, setDraftNumbers] = useState({});

  useEffect(() => {
    setDraftNumbers({});
  }, [selectedItem?.furniture_id]);

  if (!selectedItem) {
    return (
      <div className="section-block">
        <h3 className="panel-title">电器控制</h3>
        <p className="brand-sub" style={{ marginTop: 8 }}>
          点选平面图或下方列表中的电器即可控制。
        </p>
      </div>
    );
  }

  const isSmart = Boolean(selectedItem.device_id);
  const state = device?.state || {};
  const powerW = Number(device?.current_power_w ?? selectedItem.current_power_w ?? 0);
  const ratedW = Number(deviceType?.rated_power_w ?? device?.rated_power_w ?? 0);
  const online = device ? device.online !== false : selectedItem.online !== false;
  const capabilities = deviceType?.capabilities || [];

  return (
    <div className="section-block">
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
        <div>
          <h3 className="panel-title">{selectedItem.name}</h3>
          <div className="brand-sub">
            坐标 ({selectedItem.x}m, {selectedItem.y}m) · {CIRCUIT_NAMES[selectedItem.circuit] || "普通静物"}
          </div>
        </div>
        {isSmart && (
          <span className={`chip ${online ? "ok" : "danger"}`}>{online ? "在线" : "离线"}</span>
        )}
      </div>

      {!isSmart ? (
        <p className="brand-sub" style={{ marginTop: 10 }}>
          该物品为普通家具陈设，支持在平面图拖拽调整位置。
        </p>
      ) : (
        <>
          {/* 实时参数速览 */}
          <div className="param-grid">
            <div className="param-item">
              <div className="param-label">实时功率</div>
              <div className="param-value tabular">{powerW.toFixed(0)} W</div>
            </div>
            <div className="param-item">
              <div className="param-label">额定功率</div>
              <div className="param-value tabular">{ratedW > 0 ? `${ratedW.toFixed(0)} W` : "--"}</div>
            </div>
            <div className="param-item">
              <div className="param-label">运行状态</div>
              <div className="param-value">{state.power ? "运行中" : "待机/关闭"}</div>
            </div>
            <div className="param-item">
              <div className="param-label">最近更新</div>
              <div className="param-value tabular" style={{ fontSize: 12 }}>
                {device?.updated_at ? String(device.updated_at).slice(11, 19) : "已同步"}
              </div>
            </div>
          </div>

          {/* 过载拦截或异常告警条 */}
          {powerAlert && <div className="alert-banner">{powerAlert}</div>}

          {/* 配置驱动动态能力控制区 */}
          <div style={{ marginTop: 12 }}>
            <div className="param-label" style={{ marginBottom: 4 }}>
              控制与调节
            </div>
            {capabilities.length === 0 ? (
              <div className="control-row">
                <label>电源开关</label>
                <button
                  className={`pill-btn ${state.power ? "active" : ""}`}
                  disabled={!online || busyCapability === "power"}
                  onClick={() => onSendCommand(selectedItem.device_id, "power", !state.power)}
                >
                  {state.power ? "点击关闭" : "点击开启"}
                </button>
              </div>
            ) : (
              capabilities.map((cap) => {
                const curVal = state[cap.key];
                const isBusy = busyCapability === cap.key;

                if (!cap.writable) {
                  return (
                    <div className="control-row" key={cap.key}>
                      <label>{cap.label}</label>
                      <span className="tabular" style={{ fontSize: 13, fontWeight: 600 }}>
                        {curVal !== undefined ? `${curVal}${cap.unit || ""}` : "--"}
                      </span>
                    </div>
                  );
                }

                if (cap.data_type === "boolean") {
                  return (
                    <div className="control-row" key={cap.key}>
                      <label>{cap.label}</label>
                      <button
                        className={`pill-btn ${curVal ? "active" : ""}`}
                        style={{ minWidth: 74, textAlign: "center" }}
                        disabled={!online || isBusy}
                        onClick={() => onSendCommand(selectedItem.device_id, cap.key, !curVal)}
                      >
                        {isBusy ? "执行中..." : curVal ? "已开启" : "已关闭"}
                      </button>
                    </div>
                  );
                }

                if (cap.data_type === "number") {
                  const committedVal = Number(curVal ?? cap.min ?? 0);
                  const numVal = draftNumbers[cap.key] ?? committedVal;
                  const commitNumber = (val) => {
                    setDraftNumbers((prev) => {
                      const next = { ...prev };
                      delete next[cap.key];
                      return next;
                    });
                    if (val !== committedVal) {
                      onSendCommand(selectedItem.device_id, cap.key, val);
                    }
                  };
                  return (
                    <div className="control-row" key={cap.key}>
                      <label>
                        {cap.label}{" "}
                        <strong className="tabular">
                          {numVal}
                          {cap.unit || ""}
                        </strong>
                      </label>
                      <input
                        type="range"
                        min={cap.min ?? 0}
                        max={cap.max ?? 100}
                        step={cap.step ?? 1}
                        value={numVal}
                        disabled={!online || isBusy}
                        onChange={(e) =>
                          setDraftNumbers((prev) => ({ ...prev, [cap.key]: Number(e.target.value) }))
                        }
                        onPointerUp={(e) => commitNumber(Number(e.currentTarget.value))}
                        onKeyUp={(e) => commitNumber(Number(e.currentTarget.value))}
                      />
                    </div>
                  );
                }

                if (cap.data_type === "enum") {
                  return (
                    <div className="control-row" key={cap.key}>
                      <label>{cap.label}</label>
                      <select
                        value={curVal ?? (cap.options?.[0] || "")}
                        disabled={!online || isBusy}
                        onChange={(e) => onSendCommand(selectedItem.device_id, cap.key, e.target.value)}
                      >
                        {(cap.options || []).map((opt) => (
                          <option key={opt} value={opt}>
                            {opt}
                          </option>
                        ))}
                      </select>
                    </div>
                  );
                }

                return null;
              })
            )}
          </div>
        </>
      )}
    </div>
  );
}
