import service, { requestWithRetry } from './index'

export function getProject(projectId) {
  return service({ url: `/api/project/${projectId}`, method: 'get' })
}

export function getProjects() {
  return service({ url: '/api/project/list', method: 'get' })
}

export function deleteProject(projectId) {
  return service({ url: `/api/project/${projectId}`, method: 'delete' })
}

export function resetProject(projectId) {
  return service({ url: `/api/project/${projectId}/reset`, method: 'post' })
}

export function getFactions(projectId) {
  return service({ url: `/api/project/factions/${projectId}`, method: 'get' })
}

export function getEvents(projectId) {
  return service({ url: `/api/project/events/${projectId}`, method: 'get' })
}
