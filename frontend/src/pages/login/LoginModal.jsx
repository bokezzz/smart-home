/**
 * M3.1 简洁单家庭口令登录弹窗（v3.0 精简版，归属：组长）
 */
import React, { useState } from "react";
import { apiClient } from "../../api/client.js";

export function LoginModal({ open, onClose, onSuccess, showToast }) {
  const [username, setUsername] = useState("home");
  const [password, setPassword] = useState("home123");
  const [loading, setLoading] = useState(false);

  if (!open) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      const res = await apiClient.login(username.trim(), password);
      if (res.code === 0 && res.data?.token) {
        localStorage.setItem("smarthome.token", res.data.token);
        onSuccess?.(res.data.user);
        showToast?.("家庭主控登录成功");
        onClose?.();
      } else {
        showToast?.(res.message || "账号或口令错误");
      }
    } catch (err) {
      showToast?.(err?.message || "登录请求失败，请检查后端服务是否已启动");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="glass-card modal-box" style={{ maxWidth: 380 }} onClick={(e) => e.stopPropagation()}>
        <div className="panel-header">
          <h2 className="panel-title">家庭主控口令登录</h2>
          <button className="pill-btn" onClick={onClose}>
            关闭
          </button>
        </div>
        <form onSubmit={handleSubmit} style={{ display: "flex", flexDirection: "column", gap: 12, marginTop: 14 }}>
          <div>
            <div className="param-label" style={{ marginBottom: 4 }}>
              家庭账号
            </div>
            <input
              className="glass-input"
              style={{ width: "100%" }}
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              required
            />
          </div>
          <div>
            <div className="param-label" style={{ marginBottom: 4 }}>
              访问口令
            </div>
            <input
              type="password"
              className="glass-input"
              style={{ width: "100%" }}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </div>
          <button type="submit" className="pill-btn active" disabled={loading} style={{ padding: "9px 14px" }}>
            {loading ? "登录中..." : "登录系统"}
          </button>
        </form>
      </div>
    </div>
  );
}
