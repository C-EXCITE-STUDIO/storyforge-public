import service, { requestWithRetry } from './index'

export function getCharacterProfiles(graphId, projectId) {
  return service({ url: `/api/character/${graphId}?project_id=${projectId || ''}`, method: 'get' })
}

export function generateCharacters(data) {
  return requestWithRetry(() =>
    service({ url: '/api/character/generate', method: 'post', data })
  )
}
