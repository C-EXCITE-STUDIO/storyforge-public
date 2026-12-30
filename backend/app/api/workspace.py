"""Workspace endpoints shared by the browser and the Tauri sidecar."""

import asyncio
import json
import re
import uuid
from dataclasses import asdict
from datetime import datetime
from threading import Lock

from flask import Blueprint, request
from sqlalchemy import Column, ForeignKey, Integer, String, Text
from werkzeug.exceptions import HTTPException, abort

from ..models.database import (
    Base,
    CausalNodeDB,
    CharacterIntentDB,
    ConsciousnessProjectionDB,
    GraphEdgeDB,
    GraphEventDB,
    IterationTraceDB,
    SceneNodeDB,
    SessionLocal,
    SimulationSessionDB,
    engine,
)
from ..models.project import ProjectManager
from ..services import workspace_vault as vault
from ..services.agents.consciousness import ConsciousnessAgent
from ..services.causal_engine import CausalGraphEngine
from ..services.chapter_manager import ChapterManager, LLMNERExtractor
from ..services.consciousness_prism import ConsciousnessPrismFactory
from ..services.novel_graph import NovelGraph
from ..services.style.engine import WoshiStyleEngine
from ..utils.llm_client import LLMClient

workspace = Blueprint("workspace", __name__, url_prefix="/api")
STAGES = ("planted", "partially_revealed", "revealed", "resolved")


class ThreadHint(Base):
    """Author notes are project scoped, separate from simulated round triggers."""

    __tablename__ = "project_hints"
    id = Column(String, primary_key=True)
    project_id = Column(ForeignKey("story_projects.id"), nullable=False, index=True)
    description = Column(Text, nullable=False)
    trigger_condition = Column(Text)
    priority = Column(String)
    state = Column(String)
    plant_chapter = Column(Integer)
    deadline_chapter = Column(Integer)


ThreadHint.__table__.create(engine, checkfirst=True)


def ok(value):
    return {"success": True, "data": value}


@workspace.errorhandler(HTTPException)
def invalid(exc):
    return {"success": False, "error": exc.description}, exc.code


@workspace.errorhandler(Exception)
def unexpected(exc):
    from flask import current_app

    current_app.logger.exception("Workspace operation failed")
    return {"success": False, "error": "操作失敗，請檢查本機服務及模型設定"}, 500


def body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        abort(400, "需要 JSON 物件")
    return data


def required(data, key, limit=128):
    val = data.get(key)
    if not isinstance(val, str) or not val.strip() or len(val) > limit:
        abort(400, f"無效欄位 {key}")
    return val.strip()


def number(val, maximum=100000):
    if not re.fullmatch("[1-9][0-9]{0,6}", str(val)) or int(val) > maximum:
        abort(400, "數值超出範圍")
    return int(val)


def project(data):
    pid = required(data, "project_id")
    if not re.fullmatch("[A-Za-z0-9_-]{1,100}", pid):
        abort(400, "無效專案")
    obj = ProjectManager.get_project(pid)
    if not obj:
        abort(404, "請先建立專案")
    return obj


def record(obj):
    return {
        col.name: (value.isoformat() if isinstance(value, datetime) else value)
        for col in obj.__table__.columns
        if (value := getattr(obj, col.name)) is not None
    }


@workspace.get("/core_engine/scenes")
def scenes():
    pid = project(request.args).project_id
    with SessionLocal() as db:
        rows = (
            db.query(SceneNodeDB).filter_by(project_id=pid).order_by(SceneNodeDB.created_at.desc())
        )
        return ok([record(row) for row in rows])


@workspace.get("/core_engine/scenes/<scene_id>")
def scene(scene_id):
    with SessionLocal() as db:
        row = db.get(SceneNodeDB, scene_id)
        if not row or request.args.get("project_id", row.project_id) != row.project_id:
            abort(404, "場景不存在")
        return ok(
            dict(
                record(row),
                character_intents=[
                    record(x) for x in db.query(CharacterIntentDB).filter_by(scene_id=scene_id)
                ],
                iterations=[
                    record(x)
                    for x in db.query(IterationTraceDB)
                    .filter_by(scene_id=scene_id)
                    .order_by(IterationTraceDB.iteration_round)
                ],
            )
        )


@workspace.post("/foreshadowing/create")
def plant():
    data = body()
    pid = project(data).project_id
    priority = data.get("priority", "minor")
    start, end = [
        number(data[k]) if data.get(k) not in (None, "") else None
        for k in ("plant_chapter", "deadline_chapter")
    ]
    if priority not in ("minor", "major", "background") or (start and end and start > end):
        abort(400, "請檢查優先度及章節範圍")
    hint = ThreadHint(
        id=uuid.uuid4().hex,
        project_id=pid,
        state=STAGES[0],
        description=required(data, "description", 4000),
        trigger_condition=str(data.get("trigger_condition", ""))[:4000],
        priority=priority,
        plant_chapter=start,
        deadline_chapter=end,
    )
    with SessionLocal.begin() as db:
        db.add(hint)
        return ok(record(hint))


@workspace.post("/foreshadowing/advance")
def advance():
    data = body()
    key, stage = required(data, "id"), required(data, "state")
    if stage not in STAGES[1:]:
        abort(400, "無效進度")
    with SessionLocal.begin() as db:
        row = db.get(ThreadHint, key)
        if not row or data.get("project_id", row.project_id) != row.project_id:
            abort(404, "找不到伏筆")
        if (
            not db.query(ThreadHint)
            .filter_by(id=key, state=STAGES[STAGES.index(stage) - 1])
            .update({"state": stage})
        ):
            abort(409, "伏筆只能逐階推進")
        db.refresh(row)
        return ok(record(row))


@workspace.get("/foreshadowing/list")
def hints():
    pid = project(request.args).project_id
    grouped = {s: [] for s in STAGES}
    with SessionLocal() as db:
        for row in db.query(ThreadHint).filter_by(project_id=pid):
            grouped[row.state].append(record(row))
    return ok(grouped)


@workspace.get("/foreshadowing/density")
def density():
    pid = project(request.args).project_id
    with SessionLocal() as db:
        from ..models.database import ChapterDB

        n = number(
            request.args.get("total_chapters")
            or max(
                1,
                db.query(ChapterDB)
                .filter_by(project_id=pid)
                .filter(ChapterDB.status != "deleted")
                .count(),
            )
        )
        active = (
            db.query(ThreadHint)
            .filter_by(project_id=pid)
            .filter(ThreadHint.state != "resolved")
            .count()
        )
    ratio = active / n
    return ok(
        dict(
            active=active,
            total_chapters=n,
            density=ratio,
            status="too_dense" if ratio > 2 else "too_sparse" if ratio < 0.2 else "ok",
        )
    )


@workspace.post("/style/check")
@workspace.post("/style/polish")
def style():
    data = body()
    required(data, "text", 100000)
    text = data["text"]
    lang = data.get("language", "zh-TW")
    if lang not in ("zh-TW", "zh-CN", "en", "ja"):
        abort(400, "不支援此語言")
    editor = WoshiStyleEngine(lang=lang, llm_client=LLMClient())
    if request.path.endswith("check"):
        return ok(asdict(editor.check(text)))
    clean = re.sub(r"[ \t]+(?=\r?\n|$)", "", text)
    clean = re.sub(r"([，。；、])\1+", r"\1", clean)
    result = asyncio.run(editor.polish(clean))
    return ok(
        dict(
            original=text,
            polished=result,
            changed=result != text,
            report=asdict(editor.check(result)),
        )
    )


@workspace.get("/graph/events")
def events():
    pid = project(request.args).project_id
    limit = number(request.args.get("limit", 30), 500)
    with SessionLocal() as db:
        query = (
            db.query(GraphEventDB)
            .filter_by(project_id=pid)
            .order_by(GraphEventDB.created_at.desc())
        )
        return ok(
            [dict(record(x), delta=json.loads(x.delta_json or "{}")) for x in query.limit(limit)]
        )


@workspace.post("/causal/traverse")
@workspace.get("/causal/paths")
def causal():
    trace = request.method == "POST"
    data = body() if trace else request.args
    source = required(data, "node_id" if trace else "source")
    hops = number(data.get("max_hops", 5), 8)
    with SessionLocal() as db:
        node = db.get(CausalNodeDB, source)
        if not node:
            abort(404, "找不到因果節點")
        sid = node.session_id
        session = db.get(SimulationSessionDB, sid)
        if (
            not session
            or data.get("session_id", sid) != sid
            or data.get("project_id", session.project_id) != session.project_id
        ):
            abort(404, "節點不屬於此會話")
        graph = CausalGraphEngine(db, None)
        if trace:
            direction = data.get("direction", "forward")
            if direction not in ("forward", "backward"):
                abort(400, "無效方向")
            fn = graph.forward_trace if direction == "forward" else graph.backward_trace
            return ok(fn(source, sid, max_hops=hops))
        target = required(data, "target")
        if not db.query(CausalNodeDB).filter_by(id=target, session_id=sid).first():
            abort(404, "找不到目的節點")
        return ok(dict(paths=graph.find_paths(source, target, sid, max_hops=hops + 1)))


vault_lock = Lock()


@workspace.get("/vault/backlinks")
@workspace.get("/vault/sync-status")
@workspace.post("/vault/sync-graph")
def vault_files():
    data = request.args if request.method == "GET" else body()
    obj = project(data)
    direction = data.get("direction") if request.method == "POST" else "status"
    if direction not in ("to_graph", "to_vault", "bidirectional", "status"):
        abort(400, "無效方向")
    try:
        with vault_lock, SessionLocal.begin() as db:
            if request.path.endswith("backlinks"):
                return ok(vault.backlinks(obj))
            return ok(vault.sync(db, obj, direction))
    except (ValueError, OSError):
        abort(409, "Vault 未連接、路徑不可用或檔案有衝突")


@workspace.post("/graph/rebuild-chapter")
def rebuild():
    data = body()
    obj = project(data)
    pid, num = obj.project_id, number(data.get("chapter_num"))
    graph = NovelGraph()
    with SessionLocal() as db:
        ch = ChapterManager.get_chapter(db, pid, num)
        if not ch or ch.status == "deleted":
            abort(404, "章節不存在")
        if ch.status not in ("graph_updated", "failed"):
            abort(409, "章節仍在處理中")
        text, before = ch.raw_text, ch.ner_result_json
        others = [
            json.loads(x.ner_result_json or "{}")
            for x in ChapterManager.list_chapters(db, pid)
            if x.chapter_num != num and x.status != "deleted"
        ]
        existing = [
            {"name": n.name, "type": n.type}
            for n in graph.list_nodes(db, pid)
            if n.first_seen_chapter != num
        ]
    result = LLMNERExtractor.extract(text, obj.ontology, existing, num)
    if not isinstance(result, dict) or not isinstance(result.get("new_entities"), list):
        abort(502, "無效的模型結果")

    def names(r):
        return {
            x["name"]
            for key in ("new_entities", "updated_entities")
            for x in r.get(key, [])
            if x.get("name")
        }

    def links(r):
        return {(x["source"], x["target"], x["type"]) for x in r.get("new_relationships", [])}

    prior = json.loads(before or "{}")
    keep = names(result).union(*(names(x) for x in others))
    keep_links = links(result).union(*(links(x) for x in others))
    for a, b, _ in keep_links:
        keep.update((a, b))
    with SessionLocal.begin() as db:
        ch = ChapterManager.get_chapter(db, pid, num)
        if not ch or ch.raw_text != text or ch.ner_result_json != before or ch.status == "deleted":
            abort(409, "章節已變更")
        nodes = {n.id: n for n in graph.list_nodes(db, pid)}
        protected = set()
        removed = updated = 0
        for edge in db.query(GraphEdgeDB).filter_by(project_id=pid, is_deleted=False):
            a, b = edge.source_node_id, edge.target_node_id
            if a in nodes and b in nodes:
                key = (nodes[a].name, nodes[b].name, edge.relationship_type)
                if edge.first_seen_chapter == num and key in links(prior) - keep_links:
                    edge.is_deleted = True
                    graph.log_event(db, pid, num, "DELETE", "edge", edge.id)
                    continue
            protected.update((a, b))
        descriptions = {
            (e.get("name"), e.get("type")): e.get("description") for e in result["new_entities"]
        }
        for n in nodes.values():
            if n.first_seen_chapter != num:
                continue
            if n.name in names(prior) - keep and n.id not in protected:
                n.is_deleted = True
                removed += 1
                graph.log_event(db, pid, num, "DELETE", "node", n.id, {"name": n.name})
            desc = descriptions.get((n.name, n.type))
            if desc and desc != n.description:
                n.description = desc
                updated += 1
                graph.log_event(db, pid, num, "UPDATE", "node", n.id, {"name": n.name})
        delta = dict(result)
        delta["updated_entities"] = [
            e
            for e in result.get("updated_entities", [])
            if e not in prior.get("updated_entities", [])
        ]
        delta["new_relationships"] = [
            e
            for e in result.get("new_relationships", [])
            if e not in prior.get("new_relationships", [])
        ]
        db.flush()
        stats = graph.apply_ner_result(db, pid, num, delta)
        ch.ner_result_json = json.dumps(result, ensure_ascii=False)
        ch.status, ch.error_message = "graph_updated", None
        return ok(
            dict(
                added=stats["nodes_added"],
                removed=removed,
                updated=updated + stats["nodes_updated"],
                edges_added=stats["edges_added"],
            )
        )


@workspace.post("/consciousness/init")
def start_projection():
    data = body()
    obj = project(data)
    profile, hosts = data.get("consciousness_profile"), data.get("host_profiles")
    if (
        not isinstance(profile, dict)
        or not isinstance(hosts, list)
        or not hosts
        or len(hosts) > 100
    ):
        abort(400, "請提供意識源及宿主")
    required(profile, "name")
    for h in hosts:
        if not isinstance(h, dict):
            abort(400, "宿主資料不正確")
        required(h, "name")
    factory = ConsciousnessPrismFactory(None)
    sid = asyncio.run(
        factory.init_session(
            profile,
            hosts,
            str(data.get("world_context", "")),
            str(data.get("story_premise", "")),
            rounds_per_projection=1,
            project_id=obj.project_id,
            graph_id=obj.graph_id or "",
        )
    )
    with SessionLocal.begin() as db:
        session = db.get(SimulationSessionDB, sid)
        session.structure_state = {"profile": profile, "history": []}
        session.narrative_structure = "PRISM"
    return ok({"session_id": sid})


def projection(db, sid, data):
    cp = db.query(ConsciousnessProjectionDB).filter_by(session_id=sid).first()
    session = db.get(SimulationSessionDB, sid)
    if not cp or not session or data.get("project_id", session.project_id) != session.project_id:
        abort(404, "投影會話不存在")
    return cp, session


@workspace.get("/consciousness/session/<sid>")
def projection_status(sid):
    with SessionLocal() as db:
        cp, s = projection(db, sid, request.args)
        history = (s.structure_state or {}).get("history", [])
        return ok(
            dict(
                session_id=sid,
                consciousness_name=cp.consciousness_name,
                current_layer=cp.current_layer,
                lucidity=cp.lucidity,
                layer_name=ConsciousnessPrismFactory.LAYER_NAMES[cp.current_layer],
                spectrum=json.loads(cp.spectrum),
                history=history,
                total_projections_completed=cp.total_projections_completed,
                total_fragments=len(json.loads(cp.accumulated_fragments)),
                is_completed=s.status == "COMPLETED",
            )
        )


@workspace.post("/consciousness/step")
def step_projection():
    data = body()
    sid = required(data, "session_id")
    with SessionLocal() as db:
        cp, s = projection(db, sid, data)
        if s.status == "COMPLETED":
            abort(409, "投影已完成")
        idx = cp.total_projections_completed
        hosts = json.loads(cp.host_profiles)
        host = hosts[idx % len(hosts)]
        state = s.structure_state or {}
        history = state.get("history", [])
        actor = ConsciousnessAgent(cp.consciousness_name, state.get("profile", {}))
        actor.spectrum = json.loads(cp.spectrum)
        actor.accumulated_fragments = json.loads(cp.accumulated_fragments)
        layer = cp.current_layer
        axis = ConsciousnessPrismFactory.LAYER_AXES[layer][0]
        context = dict(
            source=state.get("profile"),
            host=host,
            axis=axis,
            world=s.world_context,
            premise=s.story_premise,
            previous=history[-1:] if history else [],
        )
    result = asyncio.run(
        LLMClient().chat_json(
            messages=[
                {
                    "role": "system",
                    "content": "用繁體中文寫一段意識投射至宿主的第一人稱敘事，回傳 JSON 物件。narrative 為正文、memory 為記憶、event 為事件摘要、cause 為前因、effect 為後果，五項都是非空字串。",
                },
                {"role": "user", "content": json.dumps(context, ensure_ascii=False)},
            ]
        )
    )
    if not isinstance(result, dict) or not all(
        isinstance(result.get(k), str) and result[k].strip()
        for k in ("narrative", "memory", "event", "cause", "effect")
    ):
        abort(502, "投影資料不完整")
    fragment = {"memory": result["memory"], "refraction_axis": axis, "depth": 1.0}
    actor.absorb_fragment(fragment)
    final = layer == 3
    with SessionLocal.begin() as db:
        cp, s = projection(db, sid, data)
        changed = (
            db.query(ConsciousnessProjectionDB)
            .filter_by(session_id=sid, total_projections_completed=idx)
            .update({"total_projections_completed": idx + 1})
        )
        if not changed:
            abort(409, "會話已推進，請更新")
        cp.spectrum = json.dumps(actor.spectrum)
        cp.accumulated_fragments = json.dumps(actor.accumulated_fragments, ensure_ascii=False)
        cp.lucidity, cp.current_layer = (layer + 1) / 4, min(3, layer + 1)
        graph = CausalGraphEngine(db, None)
        points = [
            graph.add_causal_node(sid, result[k], "prism", str(idx), idx + 1)
            for k in ("cause", "event", "effect")
        ]
        db.flush()
        for a, b in zip(points, points[1:]):
            graph.add_causal_edge(sid, a.id, b.id, "causes", 1.0, 1.0, b.event_summary)
        s.status = "COMPLETED" if final else "RUNNING"
        s.current_round_index = idx + 1
        item = dict(
            status=s.status,
            narrative=result["narrative"],
            fragment=fragment,
            layer=layer,
            layer_name=ConsciousnessPrismFactory.LAYER_NAMES[layer],
            refraction_axis=axis,
            host_name=host["name"],
            spectrum=actor.spectrum,
            lucidity=cp.lucidity,
            is_final=final,
            causal_nodes=[n.id for n in points],
        )
        s.structure_state = {**state, "history": [*history, item]}
        return ok(item)
