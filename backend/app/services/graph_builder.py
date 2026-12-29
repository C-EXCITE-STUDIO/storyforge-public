"""
圖譜構建服務（SQLite 後端）
使用本地 SQLite + LLM NER 構建知識圖譜
"""

import uuid
import traceback
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass

from sqlalchemy.orm import Session

from ..models.database import SessionLocal
from ..services.novel_graph import NovelGraph
from ..services.chapter_manager import LLMNERExtractor
from ..services.text_processor import TextProcessor
from ..utils.logger import get_logger

logger = get_logger('storyforge.graph_builder')


@dataclass
class GraphInfo:
    """圖譜信息"""
    graph_id: str
    node_count: int
    edge_count: int
    entity_types: List[str]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "graph_id": self.graph_id,
            "node_count": self.node_count,
            "edge_count": self.edge_count,
            "entity_types": list(self.entity_types),
        }


class GraphBuilderService:
    """
    圖譜構建服務（SQLite 後端）

    使用本地 SQLite + LLM NER 構建知識圖譜。
    保留 GraphBuilderService 類名和公共方法簽名，消費者無需修改。
    """

    def __init__(self, api_key: Optional[str] = None):
        # api_key 參數保留向後兼容，實際不再需要
        self.novel_graph = NovelGraph()

    def create_graph(self, name: str) -> str:
        """創建本地圖譜，返回 graph_id"""
        graph_id = f"sfgraph_{uuid.uuid4().hex[:16]}"
        logger.info(f"創建本地圖譜: {graph_id} ({name})")
        return graph_id

    def set_ontology(self, graph_id: str, ontology: Dict[str, Any]):
        """本體已由上游 /ontology/generate 存儲在 project.json，此處為 no-op"""
        pass

    def add_text_batches(
        self,
        graph_id: str,
        chunks: List[str],
        ontology: Dict[str, Any],
        project_id: Optional[str] = None,
        batch_size: int = 3,
        progress_callback: Optional[Callable] = None,
    ) -> Dict[str, int]:
        """
        逐塊調用 LLM NER 提取實體，然後批量寫入 SQLite 圖譜。

        Args:
            graph_id: 圖譜 ID
            chunks: 文本塊列表
            ontology: 本體定義 {"entity_types": [...], "edge_types": [...]}
            project_id: 項目 ID（SQLite 查詢需要）
            batch_size: 每批處理的塊數（預設 3）
            progress_callback: 進度回調 (message, progress_ratio)

        Returns:
            {"nodes_added": int, "nodes_updated": int, "edges_added": int}
        """
        if not project_id:
            logger.warning("add_text_batches 缺少 project_id，無法寫入圖譜")
            return {"nodes_added": 0, "nodes_updated": 0, "edges_added": 0}

        total_chunks = len(chunks)
        total_stats = {"nodes_added": 0, "nodes_updated": 0, "edges_added": 0}

        with SessionLocal() as db:
            # 獲取已有實體（幫助 LLM 做增量更新）
            existing_nodes = self.novel_graph.list_nodes(db, project_id)
            existing_dicts = [
                {"name": n.name, "type": n.type} for n in existing_nodes
            ]

            for chunk_idx, chunk in enumerate(chunks):
                chunk_text = TextProcessor.preprocess_text(chunk)
                if not chunk_text.strip():
                    continue

                # 調用 LLM NER
                logger.debug(f"Chunk {chunk_idx + 1}/{total_chunks}: 調用 LLM NER...")
                try:
                    ner_result = LLMNERExtractor.extract(
                        text=chunk_text,
                        ontology=ontology,
                        existing_entities=existing_dicts,
                        chapter_num=chunk_idx + 1,
                    )
                except Exception as e:
                    logger.warning(f"Chunk {chunk_idx + 1} NER 失敗: {e}")
                    ner_result = {
                        "new_entities": [],
                        "updated_entities": [],
                        "new_relationships": [],
                    }

                # 寫入 SQLite 圖譜
                try:
                    stats = self.novel_graph.apply_ner_result(
                        db, project_id, chunk_idx + 1, ner_result,
                    )
                    total_stats["nodes_added"] += stats.get("nodes_added", 0)
                    total_stats["nodes_updated"] += stats.get("nodes_updated", 0)
                    total_stats["edges_added"] += stats.get("edges_added", 0)
                    db.commit()

                    # 更新已有實體列表
                    updated_nodes = self.novel_graph.list_nodes(db, project_id)
                    existing_dicts = [
                        {"name": n.name, "type": n.type} for n in updated_nodes
                    ]
                except Exception as e:
                    logger.error(f"Chunk {chunk_idx + 1} 圖譜寫入失敗: {e}")
                    db.rollback()

                # 進度回調
                if progress_callback:
                    progress_ratio = (chunk_idx + 1) / total_chunks
                    msg = f"處理文本塊 {chunk_idx + 1}/{total_chunks}"
                    progress_callback(msg, progress_ratio)

                logger.debug(
                    f"Chunk {chunk_idx + 1}/{total_chunks} done, "
                    f"+{total_stats['nodes_added']} nodes, "
                    f"+{total_stats['edges_added']} edges"
                )

        logger.info(
            f"Build done: graph_id={graph_id}, "
            f"+{total_stats['nodes_added']} nodes, "
            f"~{total_stats['nodes_updated']} nodes updated, "
            f"+{total_stats['edges_added']} edges"
        )
        return total_stats

    def get_graph_data(
        self, graph_id: str, project_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """獲取完整圖譜數據（節點和邊）"""
        if not project_id:
            logger.warning("get_graph_data 缺少 project_id")
            return {"nodes": [], "edges": [], "node_count": 0, "edge_count": 0}

        with SessionLocal() as db:
            snapshot = self.novel_graph.get_graph_snapshot(db, project_id)

        nodes_data = []
        entity_types = set()
        for n in snapshot.get("nodes", []):
            etype = n.get("type", "")
            if etype:
                entity_types.add(etype)
            labels = n.get("labels", [])
            filtered_labels = [l for l in labels if l not in ("Entity", "Node")] if labels else []
            nodes_data.append({
                "uuid": n["id"],
                "name": n.get("name", ""),
                "labels": filtered_labels,
                "type": etype,
                "description": n.get("description", ""),
                "first_seen_chapter": n.get("first_seen_chapter"),
                "last_seen_chapter": n.get("last_seen_chapter"),
                "confidence": n.get("confidence", 1.0),
            })

        # Build node ID → name lookup for edge enrichment
        node_id_to_name = {n["uuid"]: n["name"] for n in nodes_data}

        edges_data = []
        for e in snapshot.get("edges", []):
            rel_type = e.get("relationship_type", "")
            edges_data.append({
                "uuid": e["id"],
                "name": rel_type,
                "source_node_uuid": e.get("source_node_id", ""),
                "target_node_uuid": e.get("target_node_id", ""),
                "source_node_name": node_id_to_name.get(e.get("source_node_id", ""), ""),
                "target_node_name": node_id_to_name.get(e.get("target_node_id", ""), ""),
                "relationship_type": rel_type,
                "relationship": rel_type,
                "description": e.get("description", ""),
                "first_seen_chapter": e.get("first_seen_chapter"),
                "last_seen_chapter": e.get("last_seen_chapter"),
                "confidence": e.get("confidence", 1.0),
            })

        return {
            "graph_id": graph_id,
            "nodes": nodes_data,
            "edges": edges_data,
            "node_count": snapshot.get("node_count", len(nodes_data)),
            "edge_count": snapshot.get("edge_count", len(edges_data)),
            "entity_types": list(entity_types),
        }

    def delete_graph(
        self, graph_id: str, project_id: Optional[str] = None,
    ):
        """軟刪除圖譜中的所有節點和邊"""
        if not project_id:
            logger.warning(f"delete_graph 缺少 project_id, graph_id={graph_id}")
            return

        with SessionLocal() as db:
            nodes = self.novel_graph.list_nodes(db, project_id)
            edges = self.novel_graph.list_edges(db, project_id)

            for node in nodes:
                self.novel_graph.update_node(db, node.id, is_deleted=True)
            for edge in edges:
                self.novel_graph.update_edge(db, edge.id, is_deleted=True)

            db.commit()

        logger.info(f"已軟刪除圖譜: graph_id={graph_id}, project_id={project_id}")

    def _get_graph_info(
        self, graph_id: str, project_id: Optional[str] = None,
    ) -> GraphInfo:
        """獲取圖譜摘要信息"""
        if not project_id:
            return GraphInfo(
                graph_id=graph_id,
                node_count=0,
                edge_count=0,
                entity_types=[],
            )

        with SessionLocal() as db:
            snapshot = self.novel_graph.get_graph_snapshot(db, project_id)

        entity_types = set()
        for n in snapshot.get("nodes", []):
            etype = n.get("type", "")
            if etype:
                entity_types.add(etype)

        return GraphInfo(
            graph_id=graph_id,
            node_count=snapshot.get("node_count", 0),
            edge_count=snapshot.get("edge_count", 0),
            entity_types=list(entity_types),
        )
