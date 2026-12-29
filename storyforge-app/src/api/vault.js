import service from './index'

export function linkVault(data) {
  return service({ url: '/api/vault/link', method: 'post', data })
}

export function scanVault(data) {
  return service({ url: '/api/vault/scan', method: 'post', data })
}

export function getVaultStatus(projectId) {
  return service({ url: `/api/vault/status/${projectId}`, method: 'get' })
}

export function getVaultFiles(projectId) {
  return service({ url: `/api/vault/files/${projectId}`, method: 'get' })
}

export function generateVaultOntology(data) {
  return service({ url: '/api/vault/ontology/generate', method: 'post', data })
}

export function getVaultContext(data) {
  return service({ url: '/api/vault/context', method: 'post', data })
}
