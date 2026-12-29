import service, { requestWithRetry } from './index'

/**
 * 接口：根據 project_id 構建圖譜
 */
export function buildGraph(data) {
  return requestWithRetry(() =>
    service({ url: '/api/graph/build', method: 'post', data })
  )
}

/**
 * 獲取圖譜數據（節點和邊）
 */
export function getGraphData(graphId, projectId) {
  return service({ 
    url: `/api/graph/data/${graphId}?project_id=${projectId || ''}`, 
    method: 'get' 
  })
}

/**
 * 刪除圖譜
 */
export function deleteGraph(graphId, projectId) {
  return service({ 
    url: `/api/graph/delete/${graphId}?project_id=${projectId || ''}`, 
    method: 'delete' 
  })
}
