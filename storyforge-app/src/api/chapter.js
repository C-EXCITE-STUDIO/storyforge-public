import service from './index'

export function uploadChapter(projectId, data) {
  return service({ url: `/api/chapter/${projectId}/chapter`, method: 'post', data })
}

export function getChapters(projectId) {
  return service({ url: `/api/chapter/${projectId}/chapters`, method: 'get' })
}

export function deleteChapter(projectId, chapterNum) {
  return service({ url: `/api/chapter/${projectId}/chapter/${chapterNum}`, method: 'delete' })
}

export function getGraphDiff(projectId, fromIdx, toIdx) {
  return service({ url: `/api/chapter/${projectId}/graph/diff?from=${fromIdx}&to=${toIdx}`, method: 'get' })
}
