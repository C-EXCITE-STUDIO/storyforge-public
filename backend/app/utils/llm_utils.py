import json
import re
import asyncio
import time
from typing import Dict, Any, Optional, List
from openai import AsyncOpenAI
from ..config import Config
from ..utils.logger import get_logger
from .token_tracker import token_tracker, active_session_id

logger = get_logger('storyforge.llm_utils')

# 全局併發信號量（延遲初始化，避免在模組加載時創建 Semaphore 因無事件循環而出錯）
_semaphore = None

def _get_semaphore():
    global _semaphore
    if _semaphore is None and Config.ENABLE_CONCURRENCY_LIMIT:
        _semaphore = asyncio.Semaphore(Config.MAX_CONCURRENT_REQUESTS)
    return _semaphore

# 異步客戶端（懶加載）
_async_client = None
_local_async_client = None
_json_async_client = None

def get_async_client():
    global _async_client
    if _async_client is None:
        _async_client = AsyncOpenAI(api_key=Config.LLM_API_KEY, base_url=Config.LLM_BASE_URL)
    return _async_client

def _get_json_async_client():
    """JSON 模型客戶端（用於 expect_json=True 的調用）"""
    global _json_async_client
    if _json_async_client is None:
        _json_async_client = AsyncOpenAI(
            api_key=Config.LLM_JSON_API_KEY,
            base_url=Config.LLM_JSON_BASE_URL
        )
    return _json_async_client

def _get_local_async_client():
    global _local_async_client
    if _local_async_client is None:
        # 本地模型通常不需要 API Key，或者使用 dummy
        _local_async_client = AsyncOpenAI(api_key="local-no-key", base_url=Config.LOCAL_MODEL_URL)
    return _local_async_client

async def async_call_llm(
    system_prompt: str = None,
    user_prompt: str = None,
    messages: List[Dict[str, str]] = None,
    model_tier: str = None,
    model_name: str = None,
    max_retries: int = 3,
    temperature: float = 0.7,
    max_tokens: int = 4096,
    expect_json: bool = True,
    response_format: Dict = None,
    client: AsyncOpenAI = None
) -> Dict[str, Any]:
    """
    異步 LLM 調用核心方法。
    支持：併發控制、模型分層路由、本地模型接口預留、JSON 自動修復。
    """
    # 1. 模型選取邏輯
    model = model_name
    if not model:
        if model_tier and model_tier in Config.MODEL_TIERS:
            model = Config.MODEL_TIERS[model_tier]
        else:
            model = Config.LLM_MODEL_NAME

    # 2. 客戶端選擇：JSON 調用 → JSON 模型，本地 TIER_3 → 本地模型，其他 → 主模型
    use_json_model = (expect_json or response_format) and Config.LLM_JSON_API_KEY
    active_client = client
    if not active_client:
        if use_json_model:
            active_client = _get_json_async_client()
            if not model_name:
                model = Config.LLM_JSON_MODEL_NAME
                logger.debug(f"Routing JSON call to {model}")
        elif Config.LOCAL_MODEL_ENABLED and model_tier == "TIER_3":
            logger.info(f"Routing to local model for tier {model_tier}")
            active_client = _get_local_async_client()
        else:
            active_client = get_async_client()

    # 3. 併發限流包裝
    sem = _get_semaphore()
    if sem:
        async with sem:
            return await _do_call_with_retry(active_client, model, system_prompt, user_prompt, messages, max_retries, temperature, max_tokens, expect_json, response_format)
    else:
        return await _do_call_with_retry(active_client, model, system_prompt, user_prompt, messages, max_retries, temperature, max_tokens, expect_json, response_format)

async def _do_call_with_retry(client, model, system_prompt, user_prompt, messages, max_retries, temperature, max_tokens, expect_json, response_format):
    content = ""
    target_messages = messages
    if not target_messages:
        target_messages = [
            {"role": "system", "content": system_prompt or ""},
            {"role": "user", "content": user_prompt or ""},
        ]

    call_start = time.monotonic()
    call_success = False
    usage_data = None

    for attempt in range(max_retries):
        try:
            kwargs = dict(
                model=model,
                messages=target_messages,
                temperature=max(0.0, temperature - attempt * 0.1),
                max_tokens=max_tokens,
            )
            if response_format:
                kwargs["response_format"] = response_format
            elif expect_json:
                kwargs["response_format"] = {"type": "json_object"}

            response = await client.chat.completions.create(**kwargs)
            content = response.choices[0].message.content or ""

            # Token usage extraction
            if hasattr(response, 'usage') and response.usage:
                usage_data = {
                    'prompt_tokens': response.usage.prompt_tokens or 0,
                    'completion_tokens': response.usage.completion_tokens or 0,
                    'total_tokens': response.usage.total_tokens or 0,
                }
                session_id = active_session_id.get(None)
                if session_id:
                    token_tracker.record(
                        session_id=session_id,
                        model=model,
                        prompt_tokens=response.usage.prompt_tokens,
                        completion_tokens=response.usage.completion_tokens
                    )

            call_success = True

            if response.choices[0].finish_reason == "length":
                content = _fix_truncated_json(content)

            if expect_json:
                return json.loads(content)
            else:
                return {"content": content}

        except json.JSONDecodeError as e:
            logger.warning(f"LLM JSON 解析失敗 (嘗試 {attempt+1}): {str(e)[:80]}")
            fixed = _try_fix_json(content)
            if fixed:
                call_success = True
                return fixed
        except Exception as e:
            logger.warning(f"LLM 調用失敗 (嘗試 {attempt+1}): {str(e)[:80]}")
            if attempt < max_retries - 1:
                await asyncio.sleep(2 * (attempt + 1))

    # Record LLM call log
    latency_ms = int((time.monotonic() - call_start) * 1000)
    _record_llm_call(model, usage_data, latency_ms, call_success)

    return {}


def _record_llm_call(model, usage_data, latency_ms, success):
    """Write an LLM call record to the llm_call_logs table."""
    try:
        from ..models.llm_call_log import LLMCallLogDB
        from ..models.database import SessionLocal
        import uuid

        db = SessionLocal()
        try:
            log = LLMCallLogDB(
                id=f"llm_{uuid.uuid4().hex[:12]}",
                feature="",
                model=model or "",
                model_tier="",
                prompt_tokens=usage_data.get('prompt_tokens', 0) if usage_data else 0,
                completion_tokens=usage_data.get('completion_tokens', 0) if usage_data else 0,
                total_tokens=usage_data.get('total_tokens', 0) if usage_data else 0,
                latency_ms=latency_ms,
                estimated_cost_usd=0.0,
                session_id=active_session_id.get(None),
                project_id=None,
                success=1 if success else 0,
            )
            db.add(log)
            db.commit()
        except Exception as e:
            logger.debug(f"LLM call log write failed: {e}")
            db.rollback()
        finally:
            db.close()
    except Exception:
        pass  # Never let logging break the main flow

async def async_stream_llm(
    system_prompt: str,
    user_prompt: str,
    model_tier: str = None,
    model_name: str = None,
    max_retries: int = 3,
    temperature: float = 0.7,
    max_tokens: int = 4096,
    client: AsyncOpenAI = None
):
    """
    異步流式 LLM 調用。
    """
    model = model_name
    if not model:
        if model_tier and model_tier in Config.MODEL_TIERS:
            model = Config.MODEL_TIERS[model_tier]
        else:
            model = Config.LLM_MODEL_NAME

    active_client = client
    if not active_client:
        if Config.LOCAL_MODEL_ENABLED and model_tier == "TIER_3":
            active_client = _get_local_async_client()
        else:
            active_client = get_async_client()

    if _semaphore:
        async with _semaphore:
            async for chunk in _do_stream_with_retry(active_client, model, system_prompt, user_prompt, max_retries, temperature, max_tokens):
                yield chunk
    else:
        async for chunk in _do_stream_with_retry(active_client, model, system_prompt, user_prompt, max_retries, temperature, max_tokens):
            yield chunk

async def _do_stream_with_retry(client, model, system_prompt, user_prompt, max_retries, temperature, max_tokens):
    for attempt in range(max_retries):
        try:
            response = await client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=max(0.0, temperature - attempt * 0.1),
                max_tokens=max_tokens,
                stream=True
            )
            async for chunk in response:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
            return

        except Exception as e:
            logger.warning(f"LLM 流式調用失敗 (嘗試 {attempt+1}): {str(e)[:80]}")
            if attempt < max_retries - 1:
                await asyncio.sleep(2 * (attempt + 1))

def _parse_llm_json(content: str, context: str = "", fallback=None):
    """提取 JSON (用於非 JSON 模式回退)"""
    import re as _re
    content = _re.sub(r'<think[^>]*>.*?</think\s*>', '', content, flags=_re.DOTALL).strip()
    json_match = _re.search(r'```json\n(.*?)\n```', content, _re.DOTALL)
    content = json_match.group(1) if json_match else content.strip('`').replace('json', '').strip()
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        return fallback

def _fix_truncated_json(content: str) -> str:
    content = content.strip()
    if content and content[-1] not in '\",}]': content += '"'
    content += ']' * (content.count('[') - content.count(']'))
    content += '}' * (content.count('{') - content.count('}'))
    return content

def _try_fix_json(content: str) -> Optional[Dict[str, Any]]:
    if not content: return None
    content = _fix_truncated_json(content)
    match = re.search(r'\{[\s\S]*\}', content)
    if match:
        try: return json.loads(match.group())
        except json.JSONDecodeError: pass
    return None

# 向後兼容（暫時保留，標注廢棄）
def _call_llm_with_retry(*args, **kwargs):
    logger.warning("使用同步 _call_llm_with_retry 已被廢棄，請切換至 async_call_llm。")
    # 如果有同步調用需求，可以使用 asyncio.run 但不推薦
    return {}
