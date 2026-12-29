from typing import Dict, Any
import contextvars
from .logger import get_logger

logger = get_logger('storyforge.token_tracker')

active_session_id = contextvars.ContextVar('active_session_id', default=None)

class TokenTracker:
    """LLM 調用 Token 使用追蹤器"""
    _instance = None
    MAX_SESSIONS = 100  # 最多保留 100 個 session 的統計

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(TokenTracker, cls).__new__(cls)
            cls._instance._usage = {}
            cls._instance._session_order = []  # 按訪問順序記錄 session_id
        return cls._instance

    def _evict_oldest(self):
        """淘汰最早的 session 統計數據"""
        while len(self._session_order) > self.MAX_SESSIONS:
            oldest = self._session_order.pop(0)
            self._usage.pop(oldest, None)

    def record(self, session_id: str, model: str, prompt_tokens: int, completion_tokens: int):
        """記錄單次調用的 token 消耗"""
        if session_id not in self._usage:
            self._usage[session_id] = {
                "total_prompt_tokens": 0,
                "total_completion_tokens": 0,
                "total_calls": 0,
                "models": {}
            }
            self._session_order.append(session_id)
            self._evict_oldest()
        
        usage = self._usage[session_id]
        usage["total_prompt_tokens"] += prompt_tokens
        usage["total_completion_tokens"] += completion_tokens
        usage["total_calls"] += 1
        
        if model not in usage["models"]:
            usage["models"][model] = {"prompt": 0, "completion": 0}
        
        usage["models"][model]["prompt"] += prompt_tokens
        usage["models"][model]["completion"] += completion_tokens
        
        # 簡單日誌，可選關閉
        logger.debug(f"[TokenTracker] Session {session_id} used {prompt_tokens + completion_tokens} tokens on {model}")

    def get_session_cost(self, session_id: str) -> dict:
        """獲取會話總成本與統計"""
        return self._usage.get(session_id, {
            "total_prompt_tokens": 0,
            "total_completion_tokens": 0,
            "total_calls": 0,
            "models": {}
        })

    def estimate_remaining_rounds(self, session_id: str, budget: float) -> int:
        """根據預算粗略估算剩餘輪數（示範邏輯）"""
        stats = self.get_session_cost(session_id)
        if stats["total_calls"] == 0:
            return 999
        
        # 假設每 token 0.00001
        avg_tokens_per_call = (stats["total_prompt_tokens"] + stats["total_completion_tokens"]) / stats["total_calls"]
        # 每輪可能包含多個 API 呼叫，這裡簡化為以 call 為單位計算
        if avg_tokens_per_call == 0:
            return 999
            
        remaining_calls = budget / (avg_tokens_per_call * 0.00001)
        return int(remaining_calls)

# Singleton 實例
token_tracker = TokenTracker()
