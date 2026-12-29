import service from './index'

/**
 * 提交正文並進行邏輯驗證
 * @param {Object} data - { storyline_id, outline_text, world_laws, characters }
 */
export function commitCanon(data) {
  return service({
    url: '/api/cockpit/commit',
    method: 'post',
    data
  })
}

/**
 * 觸發沙盒模擬
 * @param {Object} data - { text }
 */
export function triggerSandbox(data) {
  return service({
    url: '/api/simulation/cockpit/sandbox',
    method: 'post',
    data
  })
}
