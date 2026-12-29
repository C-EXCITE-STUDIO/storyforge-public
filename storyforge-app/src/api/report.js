import service, { requestWithRetry } from './index'

// ===== Report Generation =====

export function generateReport(data) {
  return requestWithRetry(() =>
    service({ url: '/api/report/generate', method: 'post', data })
  )
}

export function getReportStatus(params) {
  return service({ url: '/api/report/generate/status', method: 'get', params })
}

// ===== Report Data =====

export function getReport(reportId) {
  return service({ url: `/api/report/${reportId}`, method: 'get' })
}

// ===== Logs (incremental) =====

export function getAgentLog(reportId, fromLine = 0) {
  return service({
    url: `/api/report/${reportId}/agent-log`,
    method: 'get',
    params: { from_line: fromLine }
  })
}

// NOTE: getConsoleLog removed — backend only exposes /agent-log, not /console-log

// ===== Chat =====

export function chatWithReport(data) {
  return requestWithRetry(() =>
    service({ url: '/api/report/chat', method: 'post', data })
  )
}
