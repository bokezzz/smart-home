/**
 * M1.3 平面图持久化与空间布局同步编排 Hook（归属：组长）
 * 职责：负责平面图拉取，以及将“空间布局（2D 编辑器）”保存时的房间、门窗、新增家具/智能设备、
 *      移动旋转坐标与删除项完整同步至后端 SQLite 单一数据源。
 */
import { useCallback, useState } from "react";
import { apiClient } from "../api/client.js";

export function useFloorplanEditor({ showToast, onAfterMutate }) {
  const [floorplan, setFloorplan] = useState(null);
  const [saving, setSaving] = useState(false);

  const reloadFloorplan = useCallback(async () => {
    try {
      const fpRes = await apiClient.getFloorplan();
      if (fpRes.code === 0) {
        setFloorplan(fpRes.data);
        return fpRes.data;
      }
    } catch {
      showToast?.("无法连接后端 /api/floorplan，请先启动后端服务");
    }
    return null;
  }, [showToast]);

  /**
   * 同步保存来自“空间布局”编辑器的变更差异：{ floorplanPayload, toCreate, toDeleteIds }
   */
  const syncEditorChanges = useCallback(
    async (diffOrPayload) => {
      if (!diffOrPayload) return null;
      setSaving(true);
      try {
        const isDiff = "floorplanPayload" in diffOrPayload;
        const fpPayload = isDiff ? diffOrPayload.floorplanPayload : diffOrPayload;
        const toCreate = isDiff ? diffOrPayload.toCreate || [] : [];
        const toDeleteIds = isDiff ? diffOrPayload.toDeleteIds || [] : [];

        // 1. 先保存房间多边形、门窗与已有家具的新坐标/旋转角（确保新房间外键已落库）
        const res = await apiClient.saveFloorplan(fpPayload);

        // 2. 删除在空间布局中被移除的家具及关联设备
        for (const delId of toDeleteIds) {
          await apiClient.deleteFurniture(delId).catch(() => {});
        }

        // 3. 创建在空间布局中新拖入的家具（若为灯具/灶具等智能设备，后端自动生成 devices 记录）
        for (const item of toCreate) {
          await apiClient.createFurniture(item).catch(() => {});
        }

        const latest = await reloadFloorplan();
        await onAfterMutate?.();
        showToast?.("空间布局与家具已持久化保存");
        return latest || res?.data || null;
      } catch {
        showToast?.("空间布局保存失败");
      } finally {
        setSaving(false);
      }
      return null;
    },
    [onAfterMutate, reloadFloorplan, showToast]
  );

  return {
    floorplan,
    setFloorplan,
    saving,
    reloadFloorplan,
    syncEditorChanges,
  };
}
