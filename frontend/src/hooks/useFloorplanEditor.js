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
      showToast?.(fpRes.message || "加载平面图失败");
    } catch (err) {
      if (err?.status !== 401) {
        showToast?.(err?.message || "无法连接后端 /api/floorplan，请检查后端服务状态");
      }
    }
    return null;
  }, [showToast]);

  /**
   * 同步保存来自“空间布局”编辑器的变更差异：{ floorplanPayload, toCreate, toDeleteIds, toDeleteRoomIds }
   * 打包为单次 PUT /api/floorplan 后端原子事务，任何一项失败整笔回滚并向编辑器抛错以保留未保存草稿。
   */
  const syncEditorChanges = useCallback(
    async (diffOrPayload) => {
      if (!diffOrPayload) return null;
      setSaving(true);
      try {
        const isDiff = "floorplanPayload" in diffOrPayload;
        const fpPayload = isDiff ? { ...diffOrPayload.floorplanPayload } : { ...diffOrPayload };
        const toCreate = isDiff ? diffOrPayload.toCreate || [] : [];
        const toDeleteIds = isDiff ? diffOrPayload.toDeleteIds || [] : [];
        const toDeleteRoomIds = isDiff ? diffOrPayload.toDeleteRoomIds || [] : [];

        if (toCreate.length > 0) fpPayload.create_furniture = toCreate;
        if (toDeleteIds.length > 0) fpPayload.delete_furniture_ids = toDeleteIds;
        if (toDeleteRoomIds.length > 0) fpPayload.delete_room_ids = toDeleteRoomIds;

        const res = await apiClient.saveFloorplan(fpPayload);
        if (!res || res.code !== 0) {
          const msg = res?.message || "空间布局保存失败（后端校验未通过）";
          showToast?.(msg);
          throw new Error(msg);
        }

        const latest = await reloadFloorplan();
        await onAfterMutate?.();
        showToast?.(res.data?.sync_warning || "空间布局与家具已持久化保存");
        return latest || res.data;
      } catch (err) {
        const msg = err?.message || "空间布局保存失败，请重试";
        showToast?.(msg);
        throw err;
      } finally {
        setSaving(false);
      }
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
