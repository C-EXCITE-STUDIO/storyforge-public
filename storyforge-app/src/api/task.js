import service from './index'

export function getTaskStatus(taskId) {
  return service({ url: `/api/task/${taskId}`, method: 'get' })
}

export function getTasks() {
  return service({ url: '/api/task', method: 'get' })
}
