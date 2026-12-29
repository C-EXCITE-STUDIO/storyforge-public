"""
實體讀取與過濾服務（SQLite 後端）
使用本地 SQLite + NovelGraph 讀取圖譜實體
"""

from typing import Dict, Any, List, Optional, Set
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from ..models.database import SessionLocal
from ..services.novel_graph import NovelGraph
from ..utils.logger import get_logger

logger = get_logger('storyforge.entity_reader')


@dataclass
class EntityNode:
    """實體節點數據結構"""
    uuid: str
    name: str
    labels: List[str]
    summary: str
    attributes: Dict[str, Any]
    related_edges: List[Dict[str, Any]] = field(default_factory=list)
    related_nodes: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "uuid": self.uuid,
            "name": self.name,
            "labels": self.labels,
            "summary": self.summary,
            "attributes": self.attributes,
            "related_edges": self.related_edges,
            "related_nodes": self.related_nodes,
        }

    def get_entity_type(self) -> Optional[str]:
        """獲取實體類型（排除默認標籤）"""
        for label in self.labels:
            if label not in ["Entity", "Node"]:
                return label
        return None


@dataclass
class FilteredEntities:
    """過濾後的實體集合"""
    entities: List[EntityNode]
    entity_types: Set[str]
    total_count: int
    filtered_count: int

    def to_dict(self) -> Dict[str, Any]:
        return {
            "entities": [e.to_dict() for e in self.entities],
            "entity_types": list(self.entity_types),
            "total_count": self.total_count,
            "filtered_count": self.filtered_count,
        }


class GraphEntityReader:
    """
    實體讀取與過濾服務（SQLite 後端）

    從 SQLite 圖譜讀取節點和邊，篩選符合預定義類型的實體。

    注意：graph_id 參數保留但不使用，實際查詢基於 project_id。
    """

    def __init__(self, api_key: Optional[str] = None):
        # api_key 已廢棄，保留參數僅為向後兼容
        self.novel_graph = NovelGraph()

    def get_all_nodes(self, graph_id: str, project_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """獲取圖譜的所有節點"""
        pid = project_id or graph_id
        with SessionLocal() as db:
            nodes = self.novel_graph.list_nodes(db, pid, include_deleted=False)

        nodes_data = []
        for node in nodes:
            labels = [node.type] if node.type else []
            attrs = {}
            if node.attributes_json:
                import json
                try:
                    attrs = json.loads(node.attributes_json)
                except (json.JSONDecodeError, TypeError):
                    pass
            nodes_data.append({
                "uuid": node.id,
                "name": node.name,
                "labels": labels,
                "summary": node.description or "",
                "attributes": attrs,
            })

        logger.info(f"共獲取 {len(nodes_data)} 個節點 (project_id={pid})")
        return nodes_data

    def get_all_edges(self, graph_id: str, project_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """獲取圖譜的所有邊"""
        pid = project_id or graph_id
        with SessionLocal() as db:
            edges = self.novel_graph.list_edges(db, pid, include_deleted=False)

        edges_data = []
        for edge in edges:
            edges_data.append({
                "uuid": edge.id,
                "name": edge.relationship or "",
                "fact": edge.description or "",
                "source_node_uuid": edge.source_node_id,
                "target_node_uuid": edge.target_node_id,
                "source_node_name": edge.source_node_name or "",
                "target_node_name": edge.target_node_name or "",
                "attributes": {},
            })

        logger.info(f"共獲取 {len(edges_data)} 條邊 (project_id={pid})")
        return edges_data

    def filter_defined_entities(
        self,
        graph_id: str,
        defined_entity_types: Optional[List[str]] = None,
        enrich_with_edges: bool = True,
        project_id: Optional[str] = None,
    ) -> FilteredEntities:
        """
        篩選出符合預定義實體類型的節點

        Args:
            graph_id: 圖譜 ID（保留，實際用 project_id）
            defined_entity_types: 預定義的實體類型列表
            enrich_with_edges: 是否獲取每個實體的相關邊信息
            project_id: 項目 ID（SQLite 查詢需要）

        Returns:
            FilteredEntities
        """
        pid = project_id or graph_id
        logger.info(f"開始篩選圖譜實體 (project_id={pid})...")

        all_nodes = self.get_all_nodes(graph_id, project_id=pid)
        all_edges = self.get_all_edges(graph_id, project_id=pid) if enrich_with_edges else []

        total_count = len(all_nodes)
        node_map = {n["uuid"]: n for n in all_nodes}

        filtered_entities = []
        entity_types_found = set()

        for node in all_nodes:
            labels = node.get("labels", [])
            custom_labels = [l for l in labels if l not in ["Entity", "Node"]]

            if not custom_labels:
                continue

            if defined_entity_types:
                matching = [l for l in custom_labels if l.lower() in [t.lower() for t in defined_entity_types]]
                if not matching:
                    continue
                entity_type = matching[0]
            else:
                entity_type = custom_labels[0]

            entity_types_found.add(entity_type)

            entity = EntityNode(
                uuid=node["uuid"],
                name=node["name"],
                labels=labels,
                summary=node["summary"],
                attributes=node["attributes"],
            )

            if enrich_with_edges:
                related_edges = []
                related_node_uuids = set()

                for edge in all_edges:
                    if edge["source_node_uuid"] == node["uuid"]:
                        related_edges.append({
                            "direction": "outgoing",
                            "edge_name": edge.get("name", ""),
                            "fact": edge.get("fact", ""),
                            "target_node_uuid": edge["target_node_uuid"],
                        })
                        related_node_uuids.add(edge["target_node_uuid"])
                    elif edge["target_node_uuid"] == node["uuid"]:
                        related_edges.append({
                            "direction": "incoming",
                            "edge_name": edge.get("name", ""),
                            "fact": edge.get("fact", ""),
                            "source_node_uuid": edge["source_node_uuid"],
                        })
                        related_node_uuids.add(edge["source_node_uuid"])

                entity.related_edges = related_edges

                related_nodes = []
                for ruuid in related_node_uuids:
                    if ruuid in node_map:
                        rn = node_map[ruuid]
                        related_nodes.append({
                            "uuid": rn["uuid"],
                            "name": rn["name"],
                            "labels": rn["labels"],
                            "summary": rn.get("summary", ""),
                        })
                entity.related_nodes = related_nodes

            filtered_entities.append(entity)

        logger.info(
            f"篩選完成: 總節點 {total_count}, 符合條件 {len(filtered_entities)}, "
            f"實體類型: {entity_types_found}"
        )

        return FilteredEntities(
            entities=filtered_entities,
            entity_types=entity_types_found,
            total_count=total_count,
            filtered_count=len(filtered_entities),
        )

    def get_entities_by_type(
        self,
        graph_id: str,
        entity_type: str,
        enrich_with_edges: bool = True,
        project_id: Optional[str] = None,
    ) -> List[EntityNode]:
        """獲取指定類型的所有實體"""
        result = self.filter_defined_entities(
            graph_id=graph_id,
            defined_entity_types=[entity_type],
            enrich_with_edges=enrich_with_edges,
            project_id=project_id,
        )
        return result.entities

    def get_entity_with_context(
        self,
        graph_id: str,
        entity_uuid: str,
        project_id: Optional[str] = None,
    ) -> Optional[EntityNode]:
        """獲取單個實體及其完整上下文"""
        pid = project_id or graph_id
        with SessionLocal() as db:
            node = self.novel_graph.get_node(db, entity_uuid)
            if not node:
                return None

            labels = [node.type] if node.type else []
            attrs = {}
            if node.attributes_json:
                import json
                try:
                    attrs = json.loads(node.attributes_json)
                except (json.JSONDecodeError, TypeError):
                    pass

            entity = EntityNode(
                uuid=node.id,
                name=node.name,
                labels=labels,
                summary=node.description or "",
                attributes=attrs,
            )

            # 獲取相關邊
            edges = self.novel_graph.list_edges(db, pid, include_deleted=False)
            related_edges = []
            related_node_uuids = set()

            for edge in edges:
                if edge.source_node_id == entity_uuid:
                    related_edges.append({
                        "direction": "outgoing",
                        "edge_name": edge.relationship or "",
                        "fact": edge.description or "",
                        "target_node_uuid": edge.target_node_id,
                    })
                    related_node_uuids.add(edge.target_node_id)
                elif edge.target_node_id == entity_uuid:
                    related_edges.append({
                        "direction": "incoming",
                        "edge_name": edge.relationship or "",
                        "fact": edge.description or "",
                        "source_node_uuid": edge.source_node_id,
                    })
                    related_node_uuids.add(edge.source_node_id)

            entity.related_edges = related_edges

            # 獲取關聯節點信息
            related_nodes = []
            for ruuid in related_node_uuids:
                rn = self.novel_graph.get_node(db, ruuid)
                if rn:
                    related_nodes.append({
                        "uuid": rn.id,
                        "name": rn.name,
                        "labels": [rn.type] if rn.type else [],
                        "summary": rn.description or "",
                    })
            entity.related_nodes = related_nodes

            return entity


# 向後兼容別名

