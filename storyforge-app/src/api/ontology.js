import service, { requestWithRetry } from './index'

export function generateOntology(formData) {
  return requestWithRetry(() =>
    service({
      url: '/api/ontology/generate',
      method: 'post',
      data: formData,
      headers: { 'Content-Type': 'multipart/form-data' }
    })
  )
}
