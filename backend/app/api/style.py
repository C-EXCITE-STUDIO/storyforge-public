"""Style API — 情緒軌跡 + Motif 端點

Endpoints:
  GET  /api/style/trajectory/<project_id>       — 查詢情緒軌跡
  POST /api/style/trajectory/<project_id>/node   — 新增/更新情緒節點
  DELETE /api/style/trajectory/<project_id>/node/<node_id>  — 刪除節點
  GET  /api/style/motif/<project_id>             — 查詢活躍 motifs
  POST /api/style/motif/<project_id>             — 新增 motif
  DELETE /api/style/motif/<motif_id>             — 刪除 motif
"""

import uuid
from flask import request, jsonify
from . import style_bp

from ..models.database import SessionLocal, EmotionNodeDB, MotifDB
from ..services.style.trajectory import solve_trajectory, EmotionNode


def _gen_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


# ================= 情緒軌跡 =================

@style_bp.route('/trajectory/<project_id>', methods=['GET'])
def get_trajectory(project_id):
    """查詢專案的情緒軌跡（含插值結果）"""
    session = SessionLocal()
    try:
        # 查詢用戶設定的節點
        node_rows = (
            session.query(EmotionNodeDB)
            .filter(EmotionNodeDB.project_id == project_id)
            .order_by(EmotionNodeDB.chapter_index)
            .all()
        )

        # 需要知道總章節數，從 motif 和節點推斷
        max_chapter = 0
        for n in node_rows:
            if n.chapter_index > max_chapter:
                max_chapter = n.chapter_index

        # 也查看 motifs 的章節範圍
        motif_rows = (
            session.query(MotifDB)
            .filter(MotifDB.project_id == project_id)
            .all()
        )
        for m in motif_rows:
            if m.chapter_index > max_chapter:
                max_chapter = m.chapter_index

        # 優先從請求參數獲取總章節數，否則從數據推斷
        total_chapters = request.args.get("total_chapters", type=int)
        if not total_chapters:
            total_chapters = max(max_chapter + 1, 10) # 默認至少 10 章
        else:
            total_chapters = max(total_chapters, max_chapter + 1)

        # 轉為 EmotionNode
        nodes = [
            EmotionNode(
                chapter_index=n.chapter_index,
                emotion=n.emotion,
                intensity=n.intensity,
                note=n.note,
            )
            for n in node_rows
        ]

        # 插值求解
        guidance_list = solve_trajectory(nodes, total_chapters)

        return jsonify({
            "success": True,
            "total_chapters": total_chapters,
            "user_nodes": [
                {
                    "id": n.id,
                    "chapter_index": n.chapter_index,
                    "emotion": n.emotion,
                    "intensity": n.intensity,
                    "fugue_stage": n.fugue_stage,
                    "note": n.note,
                }
                for n in node_rows
            ],
            "trajectory": [
                {
                    "chapter_index": g.chapter_index,
                    "emotion": g.emotion,
                    "intensity": round(g.intensity, 3),
                    "fugue_stage": g.fugue_stage,
                    "note": g.note,
                }
                for g in guidance_list
            ],
        })
    finally:
        session.close()


@style_bp.route('/trajectory/<project_id>/node', methods=['POST'])
def upsert_trajectory_node(project_id):
    """新增或更新情緒節點"""
    data = request.get_json()
    if not data:
        return jsonify({"success": False, "error": "缺少請求體"}), 400

    chapter_index = data.get("chapter_index")
    emotion = data.get("emotion")
    intensity = data.get("intensity", 0.5)

    if chapter_index is None or emotion is None:
        return jsonify({"success": False, "error": "缺少 chapter_index 或 emotion"}), 400

    from ..services.style.trajectory.trajectory_solver import _map_fugue_stage, FUGUE_STAGES
    fugue_stage = _map_fugue_stage(chapter_index, data.get("total_chapters", chapter_index + 1))

    session = SessionLocal()
    try:
        # 檢查是否已有該章節的節點
        existing = (
            session.query(EmotionNodeDB)
            .filter(
                EmotionNodeDB.project_id == project_id,
                EmotionNodeDB.chapter_index == chapter_index,
            )
            .first()
        )

        if existing:
            existing.emotion = emotion
            existing.intensity = intensity
            existing.fugue_stage = fugue_stage
            existing.note = data.get("note")
            session.commit()
            return jsonify({"success": True, "id": existing.id, "action": "updated"})
        else:
            node_id = _gen_id("emot")
            node = EmotionNodeDB(
                id=node_id,
                project_id=project_id,
                chapter_index=chapter_index,
                emotion=emotion,
                intensity=intensity,
                fugue_stage=fugue_stage,
                note=data.get("note"),
            )
            session.add(node)
            session.commit()
            return jsonify({"success": True, "id": node_id, "action": "created"})
    finally:
        session.close()


@style_bp.route('/trajectory/<project_id>/node/<node_id>', methods=['DELETE'])
def delete_trajectory_node(project_id, node_id):
    """刪除情緒節點"""
    session = SessionLocal()
    try:
        node = (
            session.query(EmotionNodeDB)
            .filter(
                EmotionNodeDB.id == node_id,
                EmotionNodeDB.project_id == project_id,
            )
            .first()
        )
        if not node:
            return jsonify({"success": False, "error": "節點不存在"}), 404
        session.delete(node)
        session.commit()
        return jsonify({"success": True})
    finally:
        session.close()


# ================= Motif =================

@style_bp.route('/motif/<project_id>', methods=['GET'])
def get_motifs(project_id):
    """查詢專案活躍 motifs"""
    chapter_index = request.args.get("chapter_index", type=int)
    session = SessionLocal()
    try:
        from ..services.style.memory import MotifMemory
        mem = MotifMemory(session=session)
        if chapter_index is not None:
            motifs = mem.get_active(project_id, chapter_index)
        else:
            motifs = mem.get_by_project(project_id)

        return jsonify({
            "success": True,
            "motifs": [
                {
                    "id": m.id,
                    "chapter_index": m.chapter_index,
                    "motif_type": m.motif_type,
                    "content": m.content,
                    "emotional_tag": m.emotional_tag,
                    "strength": m.strength,
                    "status": m.status,
                    "source_motif_id": m.source_motif_id,
                }
                for m in motifs
            ],
        })
    finally:
        session.close()


@style_bp.route('/motif/<project_id>', methods=['POST'])
def create_motif(project_id):
    """新增 motif"""
    data = request.get_json()
    if not data:
        return jsonify({"success": False, "error": "缺少請求體"}), 400

    session = SessionLocal()
    try:
        from ..services.style.memory import MotifMemory
        mem = MotifMemory(session=session)
        motif = mem.create(
            project_id=project_id,
            chapter_index=data.get("chapter_index", 0),
            motif_type=data.get("motif_type", "image"),
            content=data.get("content", ""),
            emotional_tag=data.get("emotional_tag"),
            strength=data.get("strength", 0.5),
        )
        return jsonify({
            "success": True,
            "motif": {
                "id": motif.id,
                "chapter_index": motif.chapter_index,
                "motif_type": motif.motif_type,
                "content": motif.content,
                "emotional_tag": motif.emotional_tag,
                "strength": motif.strength,
                "status": motif.status,
            },
        })
    finally:
        session.close()


@style_bp.route('/motif/<motif_id>', methods=['DELETE'])
def delete_motif(motif_id):
    """刪除或消解 motif"""
    action = request.args.get("action", "delete")  # delete | dissolve
    session = SessionLocal()
    try:
        from ..services.style.memory import MotifMemory
        mem = MotifMemory(session=session)
        if action == "dissolve":
            ok = mem.dissolve(motif_id)
        else:
            ok = mem.delete(motif_id)

        if not ok:
            return jsonify({"success": False, "error": "motif 不存在"}), 404
        return jsonify({"success": True})
    finally:
        session.close()
