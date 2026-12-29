import json
from typing import List, Dict, Any
from ...config import Config
from ...utils.llm_utils import async_call_llm

class ValidationError:
    def __init__(self, error_type: str, message: str, suggestion: str = ""):
        self.error_type = error_type
        self.message = message
        self.suggestion = suggestion

    def to_dict(self):
        return {
            "error_type": self.error_type,
            "message": self.message,
            "suggestion": self.suggestion
        }

class ValidationResult:
    def __init__(self, is_valid: bool, errors: List[ValidationError]):
        self.is_valid = is_valid
        self.errors = errors

    def to_dict(self):
        return {
            "is_valid": self.is_valid,
            "errors": [error.to_dict() for error in self.errors]
        }

class LogicValidator:
    def __init__(self):
        pass

    async def validate_outline(self, outline: str, world_laws: List[Dict[str, Any]], characters: List[Dict[str, Any]]) -> ValidationResult:
        law_block = "\n".join([f"- [{l.get('name')}]: {l.get('content')}" for l in world_laws])
        char_block = "\n".join([f"- {c.get('name')}: Core Desire='{c.get('core_desire')}', Archetype='{c.get('archetype')}'" for c in characters])
        
        system_prompt = """你是一位專業的小說編輯和邏輯校驗員。你的任務是檢查作者提供的大綱片段是否違反了既定的「世界公理」或「人物設定」。

請嚴格按照以下 JSON 格式輸出檢查結果：
{
  "is_valid": boolean,
  "errors": [
    {
      "error_type": "WORLD_LAW_VIOLATION" | "CHARACTER_OOC" | "PLOT_HOLE",
      "message": "具體的錯誤描述",
      "suggestion": "修改建議"
    }
  ]
}
如果沒有錯誤，is_valid 為 true，errors 為空列表。"""

        user_prompt = f"""
【世界公理】：
{law_block}

【人物設定】：
{char_block}

【大綱片段】：
{outline}

請進行邏輯校驗。"""

        llm_response = await async_call_llm(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            model_tier="TIER_0_REASONING",
            expect_json=True,
            temperature=0.3,
        )

        is_valid = llm_response.get("is_valid", True)
        errors_data = llm_response.get("errors", [])
        
        errors = [
            ValidationError(
                error_type=err.get("error_type", "PLOT_HOLE"),
                message=err.get("message", "未知錯誤"),
                suggestion=err.get("suggestion", "")
            )
            for err in errors_data
        ]

        return ValidationResult(is_valid=is_valid, errors=errors)
