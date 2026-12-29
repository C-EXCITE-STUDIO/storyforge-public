/**
 * Style API — 情緒軌跡 + Motif
 */
import service from './index'

// ================= 情緒軌跡 =================

/** 查詢情緒軌跡（含插值結果） */
export function getTrajectory(projectId) {
  return service.get(`/api/style/trajectory/${projectId}`)
}

/** 新增或更新情緒節點 */
export function upsertTrajectoryNode(projectId, data) {
  return service.post(`/api/style/trajectory/${projectId}/node`, data)
}

/** 刪除情緒節點 */
export function deleteTrajectoryNode(projectId, nodeId) {
  return service.delete(`/api/style/trajectory/${projectId}/node/${nodeId}`)
}

// ================= Motif =================

/** 查詢活躍 motifs */
export function getMotifs(projectId, chapterIndex) {
  const params = {}
  if (chapterIndex !== undefined) params.chapter_index = chapterIndex
  return service.get(`/api/style/motif/${projectId}`, { params })
}

/** 新增 motif */
export function createMotif(projectId, data) {
  return service.post(`/api/style/motif/${projectId}`, data)
}

/** 刪除/消解 motif */
export function deleteMotif(motifId, action = 'delete') {
  return service.delete(`/api/style/motif/${motifId}`, { params: { action } })
}
