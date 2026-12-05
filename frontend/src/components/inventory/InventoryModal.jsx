/**
 * M2.2 物品资产管理与 JSON/CSV 批量导入导出弹窗（归属：组长）
 */
import React, { useCallback, useEffect, useState } from "react";
import { apiClient } from "../../api/client.js";

const CATEGORIES = [
  { value: "", label: "全部类别" },
  { value: "kitchen", label: "厨房大功率" },
  { value: "climate", label: "空调/取暖" },
  { value: "appliance", label: "家用电器" },
  { value: "lighting", label: "智能照明" },
  { value: "curtain", label: "窗帘遮阳" },
  { value: "sensor", label: "环境传感" },
  { value: "furniture", label: "普通家具" },
];

export function InventoryModal({ open, rooms, types, onClose, onChanged, showToast }) {
  const [items, setItems] = useState([]);
  const [roomId, setRoomId] = useState("");
  const [category, setCategory] = useState("");
  const [q, setQ] = useState("");
  const [newName, setNewName] = useState("");
  const [newTypeId, setNewTypeId] = useState("");
  const [newRoomId, setNewRoomId] = useState("");
  const [newCircuit, setNewCircuit] = useState("general");
  const [importFormat, setImportFormat] = useState("json");
  const [importText, setImportText] = useState("");
  const [showImport, setShowImport] = useState(false);
  const [editingId, setEditingId] = useState(null);
  const [editDraft, setEditDraft] = useState({ name: "", room_id: "", circuit: "general" });

  const loadList = useCallback(async () => {
    try {
      const res = await apiClient.listFurniture({ room_id: roomId, category, q });
      if (res.code === 0) setItems(res.data || []);
    } catch {
      showToast?.("拉取物品清单失败");
    }
  }, [roomId, category, q, showToast]);

  useEffect(() => {
    if (open) loadList();
  }, [open, loadList]);

  useEffect(() => {
    if (!newTypeId && types.length > 0) setNewTypeId(types[0].type_id);
    if (!newRoomId && rooms.length > 0) setNewRoomId(rooms[0].room_id);
  }, [types, rooms, newTypeId, newRoomId]);

  if (!open) return null;

  const handleCreate = async (e) => {
    e.preventDefault();
    if (!newTypeId) return showToast?.("请先选择类型（等待类型库就绪）");
    try {
      const res = await apiClient.createFurniture({
        type_id: newTypeId,
        room_id: newRoomId || null,
        name: newName.trim() || undefined,
        x: 3.0,
        y: 3.0,
        circuit: newCircuit,
      });
      if (res.code === 0) {
        setNewName("");
        showToast?.("新增物品成功");
        await loadList();
        onChanged?.();
      } else {
        showToast?.(res.message || "新增失败");
      }
    } catch {
      showToast?.("新增请求失败");
    }
  };

  const handleDelete = async (id, name) => {
    try {
      const res = await apiClient.deleteFurniture(id);
      if (res.code === 0) {
        showToast?.(`已删除「${name}」`);
        await loadList();
        onChanged?.();
      }
    } catch {
      showToast?.("删除失败");
    }
  };

  const handleExport = async (format) => {
    try {
      const blob = await apiClient.exportFurniture(format);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `furniture.${format}`;
      a.click();
      URL.revokeObjectURL(url);
      showToast?.(`已导出 furniture.${format}`);
    } catch {
      showToast?.("导出失败，请检查登录状态或后端连接");
    }
  };

  const startEdit = (item) => {
    setEditingId(item.furniture_id);
    setEditDraft({
      name: item.name || "",
      room_id: item.room_id || "",
      circuit: item.circuit || "general",
    });
  };

  const handleSaveEdit = async (furnitureId) => {
    try {
      const res = await apiClient.updateFurniture(furnitureId, {
        name: editDraft.name.trim() || undefined,
        room_id: editDraft.room_id || null,
        circuit: editDraft.circuit || "general",
      });
      if (res.code === 0) {
        setEditingId(null);
        showToast?.("物品属性已更新");
        await loadList();
        onChanged?.();
      } else {
        showToast?.(res.message || "更新失败");
      }
    } catch {
      showToast?.("更新请求失败");
    }
  };

  const handleImport = async () => {
    if (!importText.trim()) return showToast?.("请粘贴 JSON 或 CSV 内容");
    try {
      const res = await apiClient.importFurniture(importFormat, importText);
      if (res.code === 0) {
        showToast?.(`成功导入 ${res.data?.imported ?? 0} 条记录`);
        setImportText("");
        setShowImport(false);
        await loadList();
        onChanged?.();
      } else {
        showToast?.(res.message || "导入格式非法");
      }
    } catch {
      showToast?.("批量导入请求失败");
    }
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="glass-card modal-box" onClick={(e) => e.stopPropagation()}>
        <div className="panel-header">
          <h2 className="panel-title">F1 家居物品与电器资产管理（共 {items.length} 件）</h2>
          <div style={{ display: "flex", gap: 8 }}>
            <button className="pill-btn" onClick={() => handleExport("json")}>
              导出 JSON
            </button>
            <button className="pill-btn" onClick={() => handleExport("csv")}>
              导出 CSV
            </button>
            <button className="pill-btn" onClick={() => setShowImport((v) => !v)}>
              {showImport ? "收起导入" : "批量导入"}
            </button>
            <button className="pill-btn active" onClick={onClose}>
              关闭
            </button>
          </div>
        </div>

        {/* 筛选与搜索栏 */}
        <div className="filter-bar">
          <select className="glass-input" value={roomId} onChange={(e) => setRoomId(e.target.value)}>
            <option value="">全部房间</option>
            {rooms.map((r) => (
              <option key={r.room_id} value={r.room_id}>
                {r.name}
              </option>
            ))}
          </select>
          <select className="glass-input" value={category} onChange={(e) => setCategory(e.target.value)}>
            {CATEGORIES.map((c) => (
              <option key={c.value} value={c.value}>
                {c.label}
              </option>
            ))}
          </select>
          <input
            className="glass-input"
            style={{ flex: 1 }}
            placeholder="输入关键字搜索（如：空调、烤箱、沙发）"
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
        </div>

        {/* 批量导入折叠区 */}
        {showImport && (
          <div className="section-block">
            <div style={{ display: "flex", gap: 8, marginBottom: 8, alignItems: "center" }}>
              <span className="param-label">导入格式：</span>
              <select className="glass-input" value={importFormat} onChange={(e) => setImportFormat(e.target.value)}>
                <option value="json">JSON 数组</option>
                <option value="csv">CSV 表格</option>
              </select>
              <button className="pill-btn active" onClick={handleImport}>
                执行导入
              </button>
            </div>
            <textarea
              className="glass-input"
              rows={4}
              style={{ width: "100%", fontFamily: "monospace", fontSize: 12 }}
              placeholder={
                importFormat === "csv"
                  ? "type_id,room_id,name,x,y,z,rotation,circuit\nlight_ceiling,room-living,落地灯,2.0,2.5,0,0,general"
                  : '[{"type_id":"light_ceiling","room_id":"room-living","name":"落地灯","x":2,"y":2.5,"circuit":"general"}]'
              }
              value={importText}
              onChange={(e) => setImportText(e.target.value)}
            />
          </div>
        )}

        {/* 快速新增一行 */}
        <form className="filter-bar" onSubmit={handleCreate}>
          <select className="glass-input" value={newTypeId} onChange={(e) => setNewTypeId(e.target.value)}>
            {types.length === 0 ? (
              <option value="light_ceiling">智能吸顶灯 (默认)</option>
            ) : (
              types.map((t) => (
                <option key={t.type_id} value={t.type_id}>
                  {t.name} {t.rated_power_w > 0 ? `(${t.rated_power_w}W)` : ""}
                </option>
              ))
            )}
          </select>
          <select className="glass-input" value={newRoomId} onChange={(e) => setNewRoomId(e.target.value)}>
            {rooms.map((r) => (
              <option key={r.room_id} value={r.room_id}>
                {r.name}
              </option>
            ))}
          </select>
          <select className="glass-input" value={newCircuit} onChange={(e) => setNewCircuit(e.target.value)}>
            <option value="general">普通回路</option>
            <option value="kitchen">厨房回路</option>
            <option value="ac">空调回路</option>
          </select>
          <input
            className="glass-input"
            style={{ flex: 1 }}
            placeholder="自定义名称（可选）"
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
          />
          <button type="submit" className="pill-btn active">
            + 新增物品
          </button>
        </form>

        {/* 物品表格 */}
        <div className="table-wrap">
          <table className="glass-table">
            <thead>
              <tr>
                <th>名称</th>
                <th>类型</th>
                <th>房间</th>
                <th>回路</th>
                <th>额定/实时功率</th>
                <th>坐标 (m)</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              {items.map((it) => {
                const isEditing = editingId === it.furniture_id;
                return (
                  <tr key={it.furniture_id}>
                    <td>
                      {isEditing ? (
                        <input
                          className="glass-input"
                          style={{ width: 120 }}
                          value={editDraft.name}
                          onChange={(e) => setEditDraft({ ...editDraft, name: e.target.value })}
                        />
                      ) : (
                        it.name
                      )}
                    </td>
                    <td>{it.type_id}</td>
                    <td>
                      {isEditing ? (
                        <select
                          className="glass-input"
                          value={editDraft.room_id}
                          onChange={(e) => setEditDraft({ ...editDraft, room_id: e.target.value })}
                        >
                          <option value="">未分配</option>
                          {rooms.map((r) => (
                            <option key={r.room_id} value={r.room_id}>
                              {r.name}
                            </option>
                          ))}
                        </select>
                      ) : (
                        rooms.find((r) => r.room_id === it.room_id)?.name || it.room_id || "--"
                      )}
                    </td>
                    <td>
                      {isEditing ? (
                        <select
                          className="glass-input"
                          value={editDraft.circuit}
                          onChange={(e) => setEditDraft({ ...editDraft, circuit: e.target.value })}
                        >
                          <option value="general">general</option>
                          <option value="kitchen">kitchen</option>
                          <option value="ac">ac</option>
                        </select>
                      ) : (
                        it.circuit || "--"
                      )}
                    </td>
                    <td className="tabular">
                      {it.rated_power_w > 0 ? `${it.current_power_w || 0} / ${it.rated_power_w}W` : "静物"}
                    </td>
                    <td className="tabular">
                      ({it.x}, {it.y})
                    </td>
                    <td>
                      <div style={{ display: "flex", gap: 6 }}>
                        {isEditing ? (
                          <>
                            <button className="pill-btn active" onClick={() => handleSaveEdit(it.furniture_id)}>
                              保存
                            </button>
                            <button className="pill-btn" onClick={() => setEditingId(null)}>
                              取消
                            </button>
                          </>
                        ) : (
                          <>
                            <button className="pill-btn" onClick={() => startEdit(it)}>
                              编辑
                            </button>
                            <button className="pill-btn" onClick={() => handleDelete(it.furniture_id, it.name)}>
                              删除
                            </button>
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                );
              })}
              {items.length === 0 && (
                <tr>
                  <td colSpan={7} style={{ textAlign: "center", color: "var(--glass-text-muted)", padding: 20 }}>
                    暂无匹配的家具或电器记录
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
