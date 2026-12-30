import service, { requestWithRetry } from './index'

// --- Single & Interactive Simulation ---
export function initSimulation(data) {
  return requestWithRetry(() =>
    service({ url: '/api/simulation/interactive/init', method: 'post', data })
  )
}

export function stepSimulation(data) {
  return requestWithRetry(() =>
    service({ url: '/api/simulation/interactive/step', method: 'post', data })
  )
}

export function analyzeNarrative(data) {
  return requestWithRetry(() =>
    service({ url: '/api/simulation/analyze-narrative', method: 'post', data })
  )
}

// --- Multi-Timeline Simulation ---
export function initMultiTimeline(data) {
  return requestWithRetry(() =>
    service({ url: '/api/simulation/multi-timeline/init', method: 'post', data })
  )
}

export function stepMultiTimeline(data) {
  return requestWithRetry(() =>
    service({ url: '/api/simulation/multi-timeline/step', method: 'post', data })
  )
}

export function stepSpecificStoryline(data) {
  return requestWithRetry(() =>
    service({ url: '/api/simulation/multi-timeline/step-storyline', method: 'post', data })
  )
}
export function getCausalGraph(sessionId) {
  return service({
    url: `/api/simulation/causal/${sessionId}`,
    method: 'get'
  })
}

export function createWhatIf(data) {
  return requestWithRetry(() =>
    service({ url: '/api/simulation/multi-timeline/what-if', method: 'post', data })
  )
}

// --- Reader Evaluation ---
export function evaluateByReaders(data) {
  return requestWithRetry(() =>
    service({ url: '/api/simulation/readers/evaluate', method: 'post', data })
  )
}
export function getStorylines(sessionId, params) {
  return service({ url: `/api/simulation/multi-timeline/storylines/${sessionId}`, method: 'get', params })
}

export function runBatchSimulation(data) {
  return requestWithRetry(() =>
    service({ url: '/api/simulation/run', method: 'post', data })
  )
}

// --- Simulation History ---
export function getSimulationSessions(projectId) {
  return service({ url: `/api/simulation/sessions/${projectId}`, method: 'get' })
}

export function getSimulationRounds(sessionId) {
  return service({ url: `/api/simulation/rounds/${sessionId}`, method: 'get' })
}

export function exportToVault(data) {
  return requestWithRetry(() =>
    service({ url: '/api/simulation/export', method: 'post', data })
  )
}
