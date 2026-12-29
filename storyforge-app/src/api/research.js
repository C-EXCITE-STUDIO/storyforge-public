import service from './index'

export function analyzeResearch(data) {
  return service({
    url: '/api/research/analyze',
    method: 'post',
    data
  })
}

export function getResearchTaskStatus(taskId) {
  return service({
    url: `/api/research/task/${taskId}`,
    method: 'get'
  })
}

export function getResearchNodes(projectId) {
  return service({
    url: `/api/research/nodes/${projectId}`,
    method: 'get'
  })
}

export function getResearchNodeDetail(nodeId) {
  return service({
    url: `/api/research/node/${nodeId}`,
    method: 'get'
  })
}

export function getResearchEdges(projectId) {
  return service({
    url: `/api/research/edges/${projectId}`,
    method: 'get'
  })
}
