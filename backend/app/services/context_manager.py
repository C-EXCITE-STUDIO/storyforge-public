"""
上下文預算管理器 (Context Budget Manager)
=====================================
動態分配 LLM Context Window，取代原本危險的切片截斷 ([-2000:])。
根據各區塊的權重比例，智慧地分配可用 Token (字數)。
"""
from typing import Dict
from ..utils.logger import get_logger

logger = get_logger('storyforge.context_manager')

class ContextBudgetManager:
    """動態上下文預算分配器，支持 200K 長文本級別"""

    def __init__(self, max_context_chars: int = 150000):
        # 為了安全，將 Token 換算為約略字數限制 (保守估計，通常中文約 1.5 chars/token)
        # 用戶指定 200K Token = 約 300K 字，但保險起見預設 150K，可由外部傳入。
        self.max_chars = max_context_chars
        
        # 預算分配比例（不包含不可壓縮區塊）
        self.budget_ratios = {
            "world_context": 0.15,    # 時代、世界觀設定 (歷史厚度)
            "causal_context": 0.15,   # 因果脈絡 (情節發展)
            "memory_pyramid": 0.30,   # 長期記憶/金字塔匯總
            "character_state": 0.10,  # 角色當前心理/動機
            "previous_context": 0.30, # 短期連續前情
        }
        
    def allocate(self, sections: Dict[str, str]) -> Dict[str, str]:
        """
        接收各 section 的原始文本，按預算分配並智能截斷。
        
        Args:
            sections: 包含各類文本的字典。支持預設分類，和特殊的 "world_laws"（不壓縮）
        Returns:
            分配調整後的 sections
        """
        result = {}
        remaining_budget = self.max_chars
        
        # 1. 處理不可壓縮區塊（最高優先級）
        # 法則和風格指令這類絕對不能被破壞的文本
        incompressible_keys = ["world_laws", "style_directives", "echo_directive", "focus_block", "foreshadow_block", "consequence_block", "correction_block"]
        for key in incompressible_keys:
            text = sections.get(key, "")
            result[key] = text
            remaining_budget -= len(text)
            
        if remaining_budget <= 0:
            logger.warning(f"不可壓縮文本已超出上下文上限！限制: {self.max_chars}")
            remaining_budget = 1000 # 給其他部分一點苟延殘喘的空間
            
        # 2. 計算剩餘可分配區塊的預算
        allocations = {}
        for key, ratio in self.budget_ratios.items():
            if key in sections:
                allocations[key] = int(remaining_budget * ratio)
                
        # 3. 處理剩餘區塊（動態調劑：未用完的預算可分給其他人）
        unallocated_keys = [k for k in sections.keys() if k not in incompressible_keys and k not in allocations]
        for key in unallocated_keys:
             allocations[key] = int(remaining_budget * 0.05) # 預設給個 5% 
             
        # 收集每個區塊需要截斷多少
        for key, budget in allocations.items():
            text = sections.get(key, "")
            if len(text) > budget:
                # 截斷策略：前情/對話保留最新的（從尾部截），世界觀保留核心的（從頭部截）
                if key in ["previous_context", "memory_pyramid", "causal_context"]:
                    result[key] = "..." + text[-(budget - 3):]
                    logger.debug(f"已截斷 {key}: {len(text)} -> {budget} (尾部保留)")
                else:
                    result[key] = text[:(budget - 3)] + "..."
                    logger.debug(f"已截斷 {key}: {len(text)} -> {budget} (頭部保留)")
            else:
                result[key] = text
                
        return result

    @staticmethod
    def estimate_tokens(text: str) -> int:
        """粗略估算 token 數（中文約 1.5 char/token，英文約 4 char/token）"""
        if not text:
            return 0
        chinese_chars = sum(1 for c in text if '\u4e00' <= c <= '\u9fff')
        other_chars = len(text) - chinese_chars
        return int(chinese_chars / 1.5 + other_chars / 4)
