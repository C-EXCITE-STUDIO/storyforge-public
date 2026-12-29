import uuid
import json
from typing import List, Dict, Any
from enum import Enum
from sqlalchemy.orm import Session

from ..config import Config
from ..utils.logger import get_logger
from ..models.database import SimulationEventDB
from ..utils.llm_utils import async_call_llm

logger = get_logger('storyforge.memory')

class EventTier(str, Enum):
    DELTA = "DELTA"
    SHORT = "SHORT"
    MEDIUM = "MEDIUM"
    LONG = "LONG"
    MEMORY = "MEMORY"

class MemoryEngine:
    """記憶金字塔引擎：處理 Event 的寫入、多級壓縮與上下文構建"""

    def __init__(self):
        self.compression_ratios = {
            EventTier.DELTA: 5,   # 每 5 個 Delta 壓成 1 個 Short
            EventTier.SHORT: 4,   # 每 4 個 Short 壓成 1 個 Medium
            EventTier.MEDIUM: 4,  # 每 4 個 Medium 壓成 1 個 Long
            EventTier.LONG: 4     # 每 4 個 Long 壓成 1 個 Memory
        }
    
    def log_event(self, db: Session, session_id: str, event_type: str, content: str, details: dict = None, delta_time: int = 0) -> SimulationEventDB:
        event = SimulationEventDB(
            id=f"evt_{uuid.uuid4().hex[:8]}",
            session_id=session_id,
            event_type=event_type,
            narrative_time_delta=delta_time,
            content=content,
            details=details or {"compressed": False},
            tier=EventTier.DELTA.value
        )
        db.add(event)
        # 注意：此處不自動 commit，讓呼叫方 (Engine) 控制事物
        return event

    async def process_compression(self, db: Session, session_id: str):
        """檢查所有層級並執行必要的壓縮 (Cascade Compression)"""
        for tier, target_tier in [
            (EventTier.DELTA, EventTier.SHORT),
            (EventTier.SHORT, EventTier.MEDIUM),
            (EventTier.MEDIUM, EventTier.LONG),
            (EventTier.LONG, EventTier.MEMORY)
        ]:
            uncompressed = db.query(SimulationEventDB).filter(
                SimulationEventDB.session_id == session_id,
                SimulationEventDB.tier == tier.value
            ).order_by(SimulationEventDB.created_at.asc()).all()

            pending = [e for e in uncompressed if not e.details.get("compressed", False)]

            ratio = self.compression_ratios[tier]
            while len(pending) >= ratio:
                batch = pending[:ratio]
                pending = pending[ratio:]

                summary = await self._compress_with_llm(batch, tier)

                # 標記為已壓縮 - 注意 SQLAlchemy 中 mutable JSON 的處理
                for e in batch:
                    # 使用深拷貝觸發 SQLAlchemy JSON 更新
                    d = dict(e.details or {})
                    d["compressed"] = True
                    e.details = d

                new_event = SimulationEventDB(
                    id=f"evt_{uuid.uuid4().hex[:8]}",
                    session_id=session_id,
                    event_type=f"COMPRESSION_{target_tier.value}",
                    content=summary,
                    details={"source_ids": [e.id for e in batch], "compressed": False},
                    tier=target_tier.value
                )
                db.add(new_event)
                logger.info(f"Memory Engine 執行了壓縮：{tier.value} -> {target_tier.value}")

        db.commit()

    async def _compress_with_llm(self, events: List[SimulationEventDB], tier: EventTier) -> str:
        texts = [f"- {e.event_type}: {e.content}" for e in events]
        text_block = "\n".join(texts)
        prompt = f"你是一個專業的小說編輯。請將以下故事進展壓縮為一段精簡但保留關鍵信息的摘要。\n" \
                 f"要求：\n1. 必須保留重要角色的心境轉折、關鍵對話核心、以及實質性的世界狀態改變。\n" \
                 f"2. 去除無意義的寒暄和過渡細節。\n3. 以客觀第三人稱敘述。\n\n" \
                 f"【原始事件】:\n{text_block}"

        try:
            res = await async_call_llm(
                system_prompt="你是一個專業的小說編輯。",
                user_prompt=prompt,
                expect_json=False,
                temperature=0.3,
                max_tokens=2048
            )
            content = res.get("content", "").strip()
            return content if content else "（摘要生成失敗，系統保留事件標記）"
        except Exception as e:
            logger.error(f"Compression failed: {e}")
            return "（摘要生成失敗，系統保留事件標記）"

    def build_context_window(self, db: Session, session_id: str) -> str:
        """構建金字塔結構的上下文（單次查詢 + Python 側分桶）"""
        all_events = db.query(SimulationEventDB).filter_by(session_id=session_id).order_by(SimulationEventDB.created_at.asc()).all()

        buckets = {"MEMORY": [], "LONG": [], "MEDIUM": [], "SHORT": [], "DELTA": []}
        for e in all_events:
            t = e.tier or "DELTA"
            if t in buckets and not (e.details or {}).get("compressed", False):
                buckets[t].append(e)

        # MEMORY: 只取最近 3 條（已按 asc 排列，取最後 3 條）
        memories = buckets["MEMORY"][-3:]
        longs = buckets["LONG"][-5:]
        mediums = buckets["MEDIUM"][-5:]
        shorts = buckets["SHORT"][-5:]
        deltas = buckets["DELTA"][-10:]
        
        def _format_event(e: SimulationEventDB) -> str:
            prefix = ""
            if e.narrative_time_delta > 0:
                hours = e.narrative_time_delta // 3600
                prefix = f"[經過了 {hours} 小時] " if hours > 0 else "[經過了片刻] "
            return f"- {prefix}{e.content}"
            
        ctx = []
        if memories:
            ctx.append("【世界核心記憶 (永久)】：\n" + "\n".join([_format_event(m) for m in memories]))
        if longs:
            ctx.append("【長期劇情弧度】：\n" + "\n".join([_format_event(m) for m in longs]))
        if mediums:
            ctx.append("【場景摘要】：\n" + "\n".join([_format_event(m) for m in mediums]))
        if shorts:
            ctx.append("【近期回顧】：\n" + "\n".join([_format_event(m) for m in shorts]))
        if deltas:
            ctx.append("【當前發生的事件】：\n" + "\n".join([_format_event(m) for m in deltas]))
        
        return "\n\n".join(ctx)

    def build_cross_storyline_context(self, db: Session, session_id: str,
                                       current_storyline_id: str) -> str:
        """
        構建跨時間線的「回憶片段」：
        從其它時間線的 NARRATIVE_TICK 事件中提取最近的摘要，
        作為當前時間線推演的補充上下文。
        """
        from ..models.database import StorylineInterlinkDB

        # 查找與當前線相關的已激活跨線鏈結
        activated_links = db.query(StorylineInterlinkDB).filter(
            StorylineInterlinkDB.session_id == session_id,
            StorylineInterlinkDB.is_activated == True,
            (StorylineInterlinkDB.target_storyline_id == current_storyline_id) |
            (StorylineInterlinkDB.source_storyline_id == current_storyline_id)
        ).all()

        if not activated_links:
            # 即使沒鏈結，也提供來自其他線的 薄弱 上下文
            other_events = db.query(SimulationEventDB).filter(
                SimulationEventDB.session_id == session_id,
                SimulationEventDB.storyline_id != current_storyline_id,
                SimulationEventDB.storyline_id != None,
                SimulationEventDB.event_type == "NARRATIVE_TICK"
            ).order_by(SimulationEventDB.created_at.desc()).limit(2).all()

            if not other_events:
                return ""

            parts = []
            for e in reversed(other_events):
                details = e.details or {}
                sl_name = details.get("storyline", "其他時間線")
                parts.append(f"[{sl_name}] {e.content[:300]}")
            return "\n".join(parts)

        # 有鏈結：按鏈結類型提取更精確的跨線記憶
        related_storyline_ids = set()
        link_descriptions = []
        for link in activated_links:
            other_id = link.source_storyline_id if link.target_storyline_id == current_storyline_id else link.target_storyline_id
            related_storyline_ids.add(other_id)
            link_descriptions.append(f"【{link.link_type}】{link.description}")

        parts = []
        if link_descriptions:
            parts.append("【已觸發的跨線因果】：\n" + "\n".join(link_descriptions))

        for sl_id in related_storyline_ids:
            events = db.query(SimulationEventDB).filter(
                SimulationEventDB.session_id == session_id,
                SimulationEventDB.storyline_id == sl_id,
                SimulationEventDB.event_type == "NARRATIVE_TICK"
            ).order_by(SimulationEventDB.created_at.desc()).limit(2).all()

            for e in reversed(events):
                details = e.details or {}
                sl_name = details.get("storyline", "關聯時間線")
                parts.append(f"[{sl_name}] {e.content[:400]}")

        return "\n".join(parts) if parts else ""
