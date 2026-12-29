"""
LLM客戶端封裝 (異步版)
統一使用 OpenAI 格式調用，支持模型的異步併發控制
"""

import json
import re
import asyncio
from typing import Optional, Dict, Any, List
from openai import AsyncOpenAI

from ..config import Config
from .llm_utils import async_call_llm


class LLMClient:
    """LLM客戶端 - 異步版本"""
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None
    ):
        self.api_key = api_key or Config.LLM_API_KEY
        self.base_url = base_url or Config.LLM_BASE_URL
        self.model = model or Config.LLM_MODEL_NAME
        
        if not self.api_key:
            # 這裡不報錯，因為 async_call_llm 內部會處理
            pass
    
    async def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 4096,
        response_format: Optional[Dict] = None,
        model_tier: str = "TIER_1_STANDARD"
    ) -> str:
        """
        發送異步聊天請求
        """
        # 優先使用統一的 async_call_llm 以獲得併發控制和分層路由
        result = await async_call_llm(
            messages=messages,
            model_tier=model_tier,
            temperature=temperature,
            max_tokens=max_tokens,
            response_format=response_format,
            expect_json=False
        )
        # async_call_llm 在 expect_json=False 時返回 {"content": text}
        if isinstance(result, dict):
            return result.get("content", "")
        return str(result)
    
    async def chat_json(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.3,
        max_tokens: int = 4096,
        model_tier: str = "TIER_2_JSON"
    ) -> Dict[str, Any]:
        """
        發送異步聊天請求並返回 JSON
        """
        response = await self.chat(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            response_format={"type": "json_object"},
            model_tier=model_tier
        )
        
        # 清理 markdown 代碼塊標記
        cleaned_response = response.strip()
        cleaned_response = re.sub(r'^```(?:json)?\s*\n?', '', cleaned_response, flags=re.IGNORECASE)
        cleaned_response = re.sub(r'\n?```\s*$', '', cleaned_response)
        cleaned_response = cleaned_response.strip()

        try:
            return json.loads(cleaned_response)
        except json.JSONDecodeError:
            # 嘗試提取 JSON 子串
            match = re.search(r'(\{[\s\S]*\})', cleaned_response)
            if match:
                try:
                    return json.loads(match.group(1))
                except:
                    pass
            raise ValueError(f"LLM返回的JSON格式無效: {cleaned_response}")

