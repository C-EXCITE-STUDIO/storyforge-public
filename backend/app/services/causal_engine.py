"""
因果圖引擎 (Causal Graph Engine) v2
=====================================
獨立於 LLM 的結構化因果推理層。

職責：
  - LLM 兩段式提取 → 結構化存儲
  - 記憶體內 BFS/DFS 圖遍歷
  - 因果上下文注入（build_causal_context）
  - 跨時間線因果追蹤

v2 新增：
  - DFS 環檢測（LOOP 衝突）
  - LLM 衝突判斷（CONTRADICTION 衝突）
  - 前向傳播（propagate_change）帶強度衰減
  - 邊撤銷鏈（is_revoked / revoked_by_id）
"""
import uuid
import json
from collections import deque
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple
from openai import OpenAI
from sqlalchemy.orm import Session

from ..utils.logger import get_logger
from ..models.database import CausalNodeDB, CausalEdgeDB, CausalConflictDB
from ..utils.llm_utils import async_call_llm, _parse_llm_json

logger = get_logger('storyforge.causal')


# =================== LLM 提取 Prompt ===================

EXTRACT_EVENTS_PROMPT = """你是一個專業的小說因果分析師。

請從以下敘事片段中，提取所有具有因果關係的事件對。

對於每對因果事件，提取：
- cause: 原因事件（簡短描述）
- effect: 結果事件（簡短描述）
- causal_type: 因果類型，必須是以下之一：
  DIRECT（直接因果：A 直接導致 B）
  INDIRECT（間接因果：A 通過中間過程導致 B）
  CONDITIONAL（條件因果：在特定條件下 A 才導致 B）
  CATALYST（催化劑：A 加速了 B 的發生，但不是唯一原因）
  INHIBITING（抑制：A 阻止或減弱了 B）
- strength: 因果強度 0.0-1.0（0.1=微弱暗示, 0.5=明顯, 0.9=確定無疑）
- confidence: 你對此因果判斷的信心 0.0-1.0
- mechanism: 一句話解釋因果機制

規則：
1. 只提取明確的因果，不提取巧合或時間相鄰但無因果的事件
2. 原因事件必須在結果事件之前（或同時）
3. 每對因果只記錄一次
4. 寧可漏掉不明確的因果，也不要強行建立假因果

輸出 JSON：
{
  "causal_pairs": [
    {
      "cause": "事件描述",
      "effect": "事件描述",
      "causal_type": "DIRECT",
      "strength": 0.8,
      "confidence": 0.9,
      "mechanism": "因果機制說明"
    }
  ]
}

如果沒有明確的因果關係，返回空列表：{"causal_pairs": []}"""


# =================== CausalGraphEngine ===================

class CausalGraphEngine:
    """因果圖引擎 v1 — 提取 + 存儲 + 遍歷 + 上下文注入"""

    def __init__(self, db: Session, client: OpenAI):
        self.db = db
        self.client = client
        self._edge_cache: Dict[str, List[CausalEdgeDB]] = {}

    # =================== 寫入 ===================

    def add_causal_node(self, session_id: str, event_summary: str,
                        source_type: str, source_id: str, round_num: int,
                        storyline_id: str = None,
                        characters_involved: list = None,
                        chapter_ref: str = "",
                        causal_weight: float = 1.0) -> CausalNodeDB:
        """新增因果節點"""
        node = CausalNodeDB(
            id=f"cn_{uuid.uuid4().hex[:8]}",
            session_id=session_id,
            storyline_id=storyline_id,
            source_type=source_type,
            source_id=source_id,
            event_summary=event_summary,
            chapter_ref=chapter_ref,
            round_num=round_num,
            causal_weight=causal_weight,
            characters_involved=characters_involved or [],
        )
        self.db.add(node)
        self._invalidate_cache(session_id)
        return node

    def add_causal_edge(self, session_id: str, source_node_id: str,
                        target_node_id: str, causal_type: str,
                        strength: float, confidence: float,
                        description: str, mechanism: str = "",
                        crosses_storyline: bool = False) -> CausalEdgeDB:
        """新增因果邊"""
        edge = CausalEdgeDB(
            id=f"ce_{uuid.uuid4().hex[:8]}",
            session_id=session_id,
            source_node_id=source_node_id,
            target_node_id=target_node_id,
            causal_type=causal_type,
            strength=strength,
            confidence=confidence,
            description=description,
            mechanism=mechanism,
            crosses_storyline=crosses_storyline,
        )
        self.db.add(edge)
        self._invalidate_cache(session_id)
        return edge

    async def extract_and_store(self, session_id: str, narrative: str,
                          round_num: int, source_type: str = "ROUND",
                          source_id: str = None,
                          storyline_id: str = None) -> List[CausalEdgeDB]:
        """
        從敘事文本提取因果並存儲。
        兩段式：LLM 提取 → 結構化存儲。
        失敗不拋異常，返回空列表。
        """
        if not narrative or len(narrative.strip()) < 50:
            return []

        try:
            result = await async_call_llm(
                system_prompt=EXTRACT_EVENTS_PROMPT,
                user_prompt=f"## 敘事內容（第 {round_num} 輪）\n\n{narrative[:4000]}",
                expect_json=False,
                response_format=None,
                temperature=0.3,
                max_tokens=2048,
            )
            # 從 LLM 回應中解析 JSON（不依賴 JSON mode）
            pairs = []
            raw_content = result.get("content", "") if isinstance(result, dict) else str(result)
            parsed = _parse_llm_json(raw_content, "causal_extract")
            if parsed and isinstance(parsed, dict):
                pairs = parsed.get("causal_pairs", [])
            if not pairs:
                return []

            # 為每對因果建立節點和邊
            new_edges = []
            for pair in pairs:
                cause_text = pair.get("cause", "").strip()
                effect_text = pair.get("effect", "").strip()
                if not cause_text or not effect_text:
                    continue

                # 建立原因節點
                cause_node = self.add_causal_node(
                    session_id=session_id,
                    event_summary=cause_text,
                    source_type=source_type,
                    source_id=source_id or f"auto_{round_num}",
                    round_num=round_num,
                    storyline_id=storyline_id,
                )

                # 建立結果節點
                effect_node = self.add_causal_node(
                    session_id=session_id,
                    event_summary=effect_text,
                    source_type=source_type,
                    source_id=source_id or f"auto_{round_num}",
                    round_num=round_num,
                    storyline_id=storyline_id,
                )

                # 判斷是否跨線
                crosses = pair.get("crosses_storyline", False)

                # 建立因果邊
                edge = self.add_causal_edge(
                    session_id=session_id,
                    source_node_id=cause_node.id,
                    target_node_id=effect_node.id,
                    causal_type=pair.get("causal_type", "DIRECT"),
                    strength=float(pair.get("strength", 0.7)),
                    confidence=float(pair.get("confidence", 0.8)),
                    description=f"{cause_text} → {effect_text}",
                    mechanism=pair.get("mechanism", ""),
                    crosses_storyline=crosses,
                )
                new_edges.append(edge)

            if new_edges:
                self.db.flush()
                logger.info(f"CausalEngine: 從第 {round_num} 輪提取了 {len(new_edges)} 條因果邊")

            return new_edges

        except Exception as e:
            logger.warning(f"CausalEngine extract_and_store 失敗 (non-blocking): {e}")
            return []

    # =================== 查詢（記憶體內 BFS/DFS）===================

    def _invalidate_cache(self, session_id: str):
        self._edge_cache.pop(session_id, None)

    def _load_edges(self, session_id: str, include_revoked: bool = False) -> List[CausalEdgeDB]:
        """載入 session 所有邊（帶快取）。預設排除已撤銷邊。"""
        if session_id not in self._edge_cache:
            q = self.db.query(CausalEdgeDB).filter_by(session_id=session_id)
            if not include_revoked:
                q = q.filter(CausalEdgeDB.is_revoked == False)  # noqa: E712
            self._edge_cache[session_id] = q.all()
        return self._edge_cache[session_id]

    def _build_adjacency(self, session_id: str) -> Tuple[Dict[str, list], Dict[str, list]]:
        """建立前向和反向鄰接表。返回 (forward_adj, backward_adj)"""
        edges = self._load_edges(session_id)
        forward = {}   # source_id → [(target_id, edge)]
        backward = {}  # target_id → [(source_id, edge)]
        for e in edges:
            forward.setdefault(e.source_node_id, []).append((e.target_node_id, e))
            backward.setdefault(e.target_node_id, []).append((e.source_node_id, e))
        return forward, backward

    def forward_trace(self, node_id: str, session_id: str,
                      max_hops: int = 5, min_strength: float = 0.3) -> List[dict]:
        """前向追蹤：此事件影響了什麼？返回因果樹。"""
        forward_adj, _ = self._build_adjacency(session_id)
        visited = set()
        result = []
        queue = deque([(node_id, 0, 1.0)])  # (node_id, hop, cumulative_strength)

        while queue:
            current_id, hop, cum_strength = queue.popleft()
            if current_id in visited or hop >= max_hops:
                continue
            visited.add(current_id)

            for target_id, edge in forward_adj.get(current_id, []):
                new_strength = cum_strength * edge.strength
                if new_strength < min_strength:
                    continue
                node = self.db.query(CausalNodeDB).filter_by(id=target_id).first()
                if node:
                    result.append({
                        "node_id": target_id,
                        "event_summary": node.event_summary,
                        "round_num": node.round_num,
                        "storyline_id": node.storyline_id,
                        "causal_type": edge.causal_type,
                        "strength": edge.strength,
                        "cumulative_strength": new_strength,
                        "hops": hop + 1,
                        "description": edge.description,
                    })
                    queue.append((target_id, hop + 1, new_strength))

        return result

    def backward_trace(self, node_id: str, session_id: str,
                       max_hops: int = 5, min_strength: float = 0.3) -> List[dict]:
        """反向溯源：此事件的根因是什麼？返回因果路徑。"""
        _, backward_adj = self._build_adjacency(session_id)
        visited = set()
        result = []
        queue = deque([(node_id, 0, 1.0)])

        while queue:
            current_id, hop, cum_strength = queue.popleft()
            if current_id in visited or hop >= max_hops:
                continue
            visited.add(current_id)

            for source_id, edge in backward_adj.get(current_id, []):
                new_strength = cum_strength * edge.strength
                if new_strength < min_strength:
                    continue
                node = self.db.query(CausalNodeDB).filter_by(id=source_id).first()
                if node:
                    result.append({
                        "node_id": source_id,
                        "event_summary": node.event_summary,
                        "round_num": node.round_num,
                        "storyline_id": node.storyline_id,
                        "causal_type": edge.causal_type,
                        "strength": edge.strength,
                        "cumulative_strength": new_strength,
                        "hops": hop + 1,
                        "description": edge.description,
                    })
                    queue.append((source_id, hop + 1, new_strength))

        return result

    def find_paths(self, source_id: str, target_id: str, session_id: str,
                   max_hops: int = 8) -> List[List[str]]:
        """尋找兩個事件之間的所有因果路徑（BFS + 路徑記錄）"""
        forward_adj, _ = self._build_adjacency(session_id)
        all_paths = []
        queue = deque([(source_id, [source_id])])

        visits = 0
        while queue:
            visits += 1
            if visits > 10000 or len(queue) > 10000 or len(all_paths) >= 500:
                raise ValueError("Path search limit reached")
            current_id, path = queue.popleft()
            if len(path) > max_hops:
                continue
            if current_id == target_id and len(path) > 1:
                all_paths.append(path)
                continue

            for next_id, edge in forward_adj.get(current_id, []):
                if next_id not in path:  # 避免環
                    queue.append((next_id, path + [next_id]))

        return all_paths

    # =================== 上下文注入 ===================

    def build_causal_context(self, session_id: str, storyline_id: str = None,
                             current_round: int = None, max_events: int = 15) -> str:
        """
        構建因果上下文，注入到每輪推演的 scene 中。
        返回人類可讀的因果鏈描述。
        """
        try:
            # 查詢最近的因果節點
            query = self.db.query(CausalNodeDB).filter_by(session_id=session_id)
            if storyline_id:
                query = query.filter(
                    (CausalNodeDB.storyline_id == storyline_id) |
                    (CausalNodeDB.storyline_id.is_(None))
                )
            if current_round:
                query = query.filter(CausalNodeDB.round_num <= current_round)

            recent_nodes = query.order_by(
                CausalNodeDB.round_num.desc(),
                CausalNodeDB.created_at.desc()
            ).limit(max_events).all()

            # 對每個節點，獲取其直接因果關係
            node_ids = [n.id for n in recent_nodes]
            edges = self.db.query(CausalEdgeDB).filter(
                CausalEdgeDB.session_id == session_id,
                CausalEdgeDB.source_node_id.in_(node_ids)
            ).all()

            # 構建節點 ID → 摘要 的映射
            node_map = {n.id: n for n in recent_nodes}

            # 按輪次排序
            sorted_nodes = sorted(recent_nodes, key=lambda n: n.round_num)

            parts = []
            parts.append("【因果鏈追蹤（結構化）】")

            for node in sorted_nodes:
                # 找此節點的出邊
                outgoing = [e for e in edges if e.source_node_id == node.id]
                for edge in outgoing:
                    target = self.db.query(CausalNodeDB).filter_by(id=edge.target_node_id).first()
                    if target:
                        cross_marker = " [跨線]" if edge.crosses_storyline else ""
                        parts.append(
                            f"- [R{node.round_num}] {node.event_summary} "
                            f"─({edge.causal_type}, {edge.strength:.1f})→ "
                            f"[R{target.round_num}] {target.event_summary}{cross_marker}"
                        )

            # 如果有跨線因果，額外標注
            cross_edges = [e for e in edges if e.crosses_storyline]
            if cross_edges:
                parts.append(f"\n跨時間線因果鏈結: {len(cross_edges)} 條")

            return "\n".join(parts)

        except Exception as e:
            logger.warning(f"CausalEngine build_causal_context 失敗: {e}")
            return ""

    def get_recent_root_causes(self, session_id: str, limit: int = 5) -> List[CausalNodeDB]:
        """獲取最近的根因節點（無入邊的節點）"""
        all_nodes = self.db.query(CausalNodeDB).filter_by(
            session_id=session_id
        ).order_by(CausalNodeDB.round_num.desc()).limit(limit * 3).all()

        if not all_nodes:
            return []

        all_node_ids = {n.id for n in all_nodes}
        edges = self._load_edges(session_id)
        target_ids = {e.target_node_id for e in edges}

        roots = [n for n in all_nodes if n.id not in target_ids]
        return roots[:limit]

    # =================== v2: 衝突檢測 ===================

    def detect_cycles(self, session_id: str) -> List[List[str]]:
        """
        DFS 環檢測：在因果圖中尋找所有迴路。
        返回每個環的節點 ID 路徑列表。
        因果圖中的環代表時序悖論（A→B→C→A）。
        """
        forward_adj, _ = self._build_adjacency(session_id)
        cycles = []
        visited_global = set()

        def _dfs(node_id: str, path: List[str], visited: set):
            if node_id in visited:
                # 找到環，提取環路部分
                cycle_start = path.index(node_id)
                cycle = path[cycle_start:] + [node_id]
                cycles.append(cycle)
                return
            if node_id in visited_global:
                return

            visited.add(node_id)
            path.append(node_id)

            for target_id, edge in forward_adj.get(node_id, []):
                if not getattr(edge, 'is_revoked', False):
                    _dfs(target_id, path, visited)

            path.pop()
            visited.remove(node_id)
            visited_global.add(node_id)

        for start_node in forward_adj:
            if start_node not in visited_global:
                _dfs(start_node, [], set())

        return cycles

    async def detect_conflicts(self, session_id: str, current_round: int = None) -> List[CausalConflictDB]:
        """
        綜合衝突檢測：
        1. DFS 環檢測 → LOOP 衝突
        2. 同一節點的兩條入邊如果互相矛盾 → CONTRADICTION 衝突（需 LLM 判斷）
        """
        conflicts = []

        # 1. 環檢測
        cycles = self.detect_cycles(session_id)
        for cycle_path in cycles:
            node_ids = cycle_path[:-1]  # 去掉末尾重複
            involved_edges = []
            for i in range(len(node_ids)):
                src = node_ids[i]
                tgt = node_ids[(i + 1) % len(node_ids)]
                edge = self.db.query(CausalEdgeDB).filter_by(
                    session_id=session_id,
                    source_node_id=src,
                    target_node_id=tgt
                ).first()
                if edge:
                    involved_edges.append(edge.id)

            descriptions = []
            for nid in node_ids:
                node = self.db.query(CausalNodeDB).filter_by(id=nid).first()
                if node:
                    descriptions.append(f"[R{node.round_num}] {node.event_summary}")

            conflict = CausalConflictDB(
                id=f"cc_{uuid.uuid4().hex[:8]}",
                session_id=session_id,
                conflict_type="LOOP",
                involved_node_ids=node_ids,
                involved_edge_ids=involved_edges,
                description=f"因果環路: {' → '.join(descriptions)} → (回到起點)",
                detected_at_round=current_round,
                status="DETECTED",
            )
            self.db.add(conflict)
            conflicts.append(conflict)

        # 2. 矛盾檢測：同一目標節點有多條不同類型的入邊
        _, backward_adj = self._build_adjacency(session_id)
        for target_id, sources in backward_adj.items():
            if len(sources) < 2:
                continue
            # 檢查是否有 INHIBITING + 非 INHIBITING 指向同一目標
            inhibiting = [(sid, e) for sid, e in sources if e.causal_type == "INHIBITING"]
            promoting = [(sid, e) for sid, e in sources if e.causal_type != "INHIBITING"]
            if inhibiting and promoting:
                node = self.db.query(CausalNodeDB).filter_by(id=target_id).first()
                if not node:
                    continue
                involved_edges = [e.id for _, e in inhibiting + promoting]
                inv_nodes = [target_id] + [sid for sid, _ in inhibiting + promoting]

                conflict = CausalConflictDB(
                    id=f"cc_{uuid.uuid4().hex[:8]}",
                    session_id=session_id,
                    conflict_type="CONTRADICTION",
                    involved_node_ids=list(set(inv_nodes)),
                    involved_edge_ids=involved_edges,
                    description=f"矛盾因果：節點「{node.event_summary}」同時被促進和抑制",
                    detected_at_round=current_round,
                    status="DETECTED",
                )
                self.db.add(conflict)
                conflicts.append(conflict)

        if conflicts:
            self.db.flush()
            logger.info(f"CausalEngine v2: 檢測到 {len(conflicts)} 個衝突")

        return conflicts

    async def judge_conflict(self, conflict_id: str) -> CausalConflictDB:
        """
        使用 LLM 判斷衝突是否為真衝突。
        如果是真衝突，返回解決方案（撤銷哪條邊）。
        """
        conflict = self.db.query(CausalConflictDB).filter_by(id=conflict_id).first()
        if not conflict or conflict.status != "DETECTED":
            return conflict

        # 收集衝突上下文
        node_summaries = []
        for nid in (conflict.involved_node_ids or []):
            node = self.db.query(CausalNodeDB).filter_by(id=nid).first()
            if node:
                node_summaries.append(f"- [R{node.round_num}] {node.event_summary}")

        edge_details = []
        for eid in (conflict.involved_edge_ids or []):
            edge = self.db.query(CausalEdgeDB).filter_by(id=eid).first()
            if edge:
                src = self.db.query(CausalNodeDB).filter_by(id=edge.source_node_id).first()
                tgt = self.db.query(CausalNodeDB).filter_by(id=edge.target_node_id).first()
                edge_details.append(
                    f"- 邊 {edge.id}: [{src.event_summary if src else '?'}] "
                    f"─({edge.causal_type}, 強度={edge.strength})→ "
                    f"[{tgt.event_summary if tgt else '?'}]"
                )

        prompt = f"""你是小說因果邏輯審查員。請判斷以下因果衝突是否為真正的邏輯矛盾。

## 衝突類型
{conflict.conflict_type}

## 衝突描述
{conflict.description}

## 涉及的事件節點
{chr(10).join(node_summaries)}

## 涉及的因果邊
{chr(10).join(edge_details)}

請回答：
1. 這是否為真正的因果矛盾？（有些「環」在小說中是合理的伏筆迴響）
2. 如果是，建議撤銷哪條邊？（提供邊 ID）
3. 一句話解釯原因

輸出 JSON：
{{
  "is_real_conflict": true/false,
  "edge_to_revoke": "ce_xxx" 或 null,
  "reason": "一句話解釋"
}}"""

        try:
            result = await async_call_llm(
                system_prompt="你是小說因果邏輯審查員，擅長判斷敘事中的因果矛盾。",
                user_prompt=prompt,
                expect_json=False,
                response_format=None,
                temperature=0.2,
                max_tokens=512,
            )
            raw = result.get("content", "") if isinstance(result, dict) else str(result)
            parsed = _parse_llm_json(raw, "conflict_judge")

            if parsed and isinstance(parsed, dict):
                conflict.is_real_conflict = parsed.get("is_real_conflict", False)
                conflict.llm_verdict = parsed.get("reason", "")
                conflict.status = "JUDGED"

                if conflict.is_real_conflict:
                    edge_to_revoke = parsed.get("edge_to_revoke")
                    if edge_to_revoke:
                        await self.revoke_edge(edge_to_revoke, conflict.id)
                        conflict.resolution = f"撤銷邊 {edge_to_revoke}: {parsed.get('reason', '')}"
                        conflict.resolved_edge_id = edge_to_revoke
                        conflict.status = "RESOLVED"
                else:
                    conflict.status = "FALSE_POSITIVE"
            else:
                conflict.llm_verdict = "LLM 判斷解析失敗"
                conflict.status = "JUDGED"
                conflict.is_real_conflict = None

            self.db.flush()
            logger.info(f"CausalEngine v2: 衝突 {conflict_id} 判斷完成 → {conflict.status}")

        except Exception as e:
            logger.warning(f"CausalEngine judge_conflict 失敗: {e}")
            conflict.llm_verdict = f"判斷失敗: {e}"
            conflict.status = "JUDGED"

        return conflict

    # =================== v2: 邊撤銷 ===================

    async def revoke_edge(self, edge_id: str, revoked_by_conflict_id: str = None) -> CausalEdgeDB:
        """撤銷一條因果邊，並級聯處理下游影響"""
        edge = self.db.query(CausalEdgeDB).filter_by(id=edge_id).first()
        if not edge or edge.is_revoked:
            return edge

        edge.is_revoked = True
        if revoked_by_conflict_id:
            edge.revoked_by_id = revoked_by_conflict_id

        self._invalidate_cache(edge.session_id)

        # 級聯：檢查被撤銷邊的目標節點是否還有其他入邊
        # 如果沒有，該節點成為孤立節點（不主動刪除，但標記）
        target = self.db.query(CausalNodeDB).filter_by(id=edge.target_node_id).first()
        if target:
            remaining_edges = self.db.query(CausalEdgeDB).filter_by(
                session_id=edge.session_id,
                target_node_id=target.id,
                is_revoked=False,
            ).count()
            if remaining_edges == 0:
                logger.info(f"CausalEngine v2: 節點 {target.id}（{target.event_summary[:30]}）因邊撤銷成為孤立節點")

        self.db.flush()
        logger.info(f"CausalEngine v2: 撤銷邊 {edge_id}")
        return edge

    def get_revocation_chain(self, edge_id: str) -> List[dict]:
        """追溯一條邊的撤銷鏈：誰撤銷了它，為什麼"""
        chain = []
        current_id = edge_id
        visited = set()

        while current_id and current_id not in visited:
            visited.add(current_id)
            edge = self.db.query(CausalEdgeDB).filter_by(id=current_id).first()
            if not edge:
                break

            entry = {
                "edge_id": edge.id,
                "description": edge.description,
                "is_revoked": edge.is_revoked,
                "revoked_by": None,
                "conflict_reason": None,
            }

            if edge.revoked_by_id:
                # 檢查是否是衝突引起的
                conflict = self.db.query(CausalConflictDB).filter_by(
                    resolved_edge_id=edge.id
                ).first()
                if conflict:
                    entry["revoked_by"] = f"衝突 {conflict.id}"
                    entry["conflict_reason"] = conflict.llm_verdict
                else:
                    entry["revoked_by"] = edge.revoked_by_id

                current_id = edge.revoked_by_id
            else:
                current_id = None

            chain.append(entry)

        return chain

    # =================== v2: 前向傳播 ===================

    def propagate_change(self, session_id: str, source_node_id: str,
                         delta: float = 1.0, decay: float = 0.8,
                         max_hops: int = 5, min_strength: float = 0.1) -> List[dict]:
        """
        前向傳播：從指定節點開始，沿因果鏈向下傳播變化。
        每跳 strength 乘以衰減係數。

        用於模擬「如果這件事沒發生，後續會受什麼影響」。

        delta: 初始變化量（1.0 = 完全發生，0.0 = 完全沒發生）
        decay: 每跳衰減係數（0.8 = 每跳衰減 20%）
        """
        forward_adj, _ = self._build_adjacency(session_id)
        propagated = []
        visited = set()
        queue = deque([(source_node_id, 0, delta)])

        while queue:
            current_id, hop, current_delta = queue.popleft()
            if current_id in visited or hop >= max_hops:
                continue
            visited.add(current_id)

            for target_id, edge in forward_adj.get(current_id, []):
                if getattr(edge, 'is_revoked', False):
                    continue
                # 傳播量 = 當前 delta × 邊強度 × 衰減
                propagated_delta = current_delta * edge.strength * decay
                if abs(propagated_delta) < min_strength:
                    continue

                node = self.db.query(CausalNodeDB).filter_by(id=target_id).first()
                if node:
                    propagated.append({
                        "node_id": target_id,
                        "event_summary": node.event_summary,
                        "round_num": node.round_num,
                        "storyline_id": node.storyline_id,
                        "causal_type": edge.causal_type,
                        "propagated_delta": round(propagated_delta, 4),
                        "original_delta": delta,
                        "hops": hop + 1,
                        "edge_id": edge.id,
                        "edge_strength": edge.strength,
                    })
                    queue.append((target_id, hop + 1, propagated_delta))

        return propagated

    # =================== v2: 衝突摘要上下文 ===================

    def build_conflict_context(self, session_id: str, max_conflicts: int = 5) -> str:
        """構建衝突上下文，注入到推演 scene 中"""
        try:
            conflicts = self.db.query(CausalConflictDB).filter_by(
                session_id=session_id
            ).order_by(CausalConflictDB.created_at.desc()).limit(max_conflicts).all()

            if not conflicts:
                return ""

            parts = ["【因果衝突追蹤】"]
            for c in conflicts:
                status_icon = {
                    "DETECTED": "⚠",
                    "JUDGED": "🔍",
                    "RESOLVED": "✓",
                    "FALSE_POSITIVE": "○",
                }.get(c.status, "?")
                parts.append(
                    f"- {status_icon} [{c.conflict_type}] {c.description}"
                    f"（{c.status}）"
                )
                if c.llm_verdict:
                    parts.append(f"  判斷: {c.llm_verdict}")

            return "\n".join(parts)
        except Exception as e:
            logger.warning(f"CausalEngine build_conflict_context 失敗: {e}")
            return ""
