"""Durable, independent storylines. No model call holds a database transaction."""

import json
import time
from contextlib import contextmanager
from uuid import uuid4

from openai import OpenAI, RateLimitError
from sqlalchemy import Column, Float, ForeignKey, String, Text, text
from werkzeug.exceptions import abort

from ..config import Config
from ..models.database import (
    Base,
    SessionLocal,
    SimulationRoundDB,
    SimulationSessionDB,
    StorylineDB,
    StorylineRoundDB,
    StoryProjectDB,
    engine,
)
from . import continuity, story_review


class StepJob(Base):
    """One recoverable draft per line. The token fences late responses."""

    __tablename__ = "timeline_step_jobs"
    storyline_id = Column(ForeignKey("storylines.id"), primary_key=True)
    token = Column(String, nullable=False)
    deadline = Column(Float, nullable=False)
    draft = Column(Text)


StepJob.__table__.create(engine, checkfirst=True)


def dump(data):
    return json.dumps(data, ensure_ascii=False)


@contextmanager
def writer():
    with SessionLocal.begin() as db:
        db.execute(text("BEGIN IMMEDIATE"))
        yield db


def integer(value, low=1, high=500):
    if type(value) is not int or not low <= value <= high:
        abort(400, "輪次超出範圍")
    return value


def session_for(db, data):
    sid = data.get("session_id")
    if not isinstance(sid, str) or not (s := db.get(SimulationSessionDB, sid)):
        abort(404, "推演不存在")
    if (
        data.get("project_id", s.project_id) != s.project_id
        or (s.structure_state or {}).get("engine") != "timeline-v1"
    ):
        abort(404, "此專案沒有這個多線會話")
    return s


def lines(db, s):
    return db.query(StorylineDB).filter_by(session_id=s.id).order_by(StorylineDB.sort_order).all()


def history(db, line):
    return (
        db.query(StorylineRoundDB)
        .filter_by(storyline_id=line.id)
        .order_by(StorylineRoundDB.round_num)
        .all()
    )


def describe(db, line):
    job = db.get(StepJob, line.id)
    state = (
        "ready"
        if job and job.draft
        else "running"
        if job and job.deadline > time.time()
        else "interrupted"
        if job
        else "idle"
    )
    return dict(
        id=line.id,
        title=line.title,
        era=line.era,
        current_round=line.current_round_index,
        status=line.status,
        step_state=state,
        created_at=line.created_at.isoformat(),
    )


def recover_desktop():
    """Only run in the exclusive desktop sidecar after reserving its port."""
    import re

    from ..models.database import ChapterDB
    from ..models.project import ProjectManager

    root = ProjectManager.PROJECTS_DIR
    with SessionLocal() as db:
        for folder in root.glob(".pending-*"):
            record = folder / "project.json"
            if not record.is_file() or record.resolve() != record:
                continue
            try:
                pid = json.loads(record.read_text("utf8")).get("project_id", "")
            except (OSError, ValueError, AttributeError):
                continue
            if (
                isinstance(pid, str)
                and re.fullmatch(r"proj_[a-zA-Z0-9_-]+", pid)
                and db.get(StoryProjectDB, pid)
                and not (root / pid).exists()
            ):
                folder.rename(root / pid)
    with writer() as db:
        db.query(StepJob).filter(StepJob.draft.is_(None)).delete()
        db.query(ChapterDB).filter(
            ChapterDB.status.in_(["uploaded", "extracting", "ner_done"])
        ).update(
            {"status": "failed", "error_message": "上次分析中斷，原文已保存，請重新建立此章圖譜。"}
        )


def start(data):
    configs = data.get("storyline_configs")
    if not isinstance(configs, list) or not 1 <= len(configs) <= 12:
        abort(400, "請設定 1 至 12 條時間線")
    count = integer(data.get("total_rounds", 5))
    structure = data.get("narrative_structure", "PARALLEL")
    profiles = data.get("profiles", [])
    if not all(
        isinstance(data.get(field, ""), str) for field in ("story_premise", "world_context")
    ):
        abort(400, "故事前提和背景須為文字")
    if not isinstance(profiles, list) or structure not in (
        "LINEAR",
        "PARALLEL",
        "NESTED",
        "BRAIDED",
    ):
        abort(400, "時間線設定無效")
    with writer() as db:
        pid = data.get("project_id")
        if not isinstance(pid, str) or not db.get(StoryProjectDB, pid):
            abort(404, "專案不存在")
        specs = {}
        sid = "sim_" + uuid4().hex
        s = SimulationSessionDB(
            id=sid,
            project_id=pid,
            story_premise=data.get("story_premise", ""),
            world_context=data.get("world_context", ""),
            profiles=dump(profiles),
            thematic_spine=data.get("thematic_spine"),
            narrative_structure=structure,
            narrative_style=data.get("narrative_style"),
            total_rounds=count * len(configs),
            status="RUNNING",
            scenario_config=dump({"story_premise": data.get("story_premise", "")}),
        )
        db.add(s)
        db.flush()
        for i, cfg in enumerate(configs):
            if (
                not isinstance(cfg, dict)
                or not isinstance(cfg.get("title"), str)
                or not cfg["title"].strip()
            ):
                abort(400, "時間線需要標題")
            if not all(
                isinstance(cfg.get(field, ""), str) for field in ("era", "world_context_override")
            ):
                abort(400, "時代和背景須為文字")
            beats = cfg.get("beats", [])
            actors = cfg.get("active_characters", [])
            if not all(
                isinstance(a, list) and all(isinstance(x, str) for x in a) for a in (beats, actors)
            ):
                abort(400, "角色與章節提要須為文字清單")
            line = StorylineDB(
                id="sl_" + uuid4().hex,
                session_id=sid,
                title=cfg["title"].strip(),
                era=cfg.get("era", ""),
                sort_order=i,
                active_characters=actors,
                narrative_style=cfg.get("narrative_style") or s.narrative_style,
                world_context_override=cfg.get("world_context_override", ""),
            )
            db.add(line)
            review = cfg.get("semantic_review", False)
            if type(review) is not bool or (review and not actors):
                abort(400, "啟用語義審稿需要指定角色")
            specs[line.id] = {"beats": beats, "limit": count, "semantic_review": review}
        continuity.compile_rules(configs, specs)
        s.structure_state = {"engine": "timeline-v1", "lines": specs}
        db.flush()
        return dict(
            session_id=sid,
            narrative_structure=structure,
            total_rounds=s.total_rounds,
            storylines=[describe(db, l) for l in lines(db, s)],
        )


def context(db, s, line, direction):
    rows = history(db, line)
    spec = s.structure_state["lines"][line.id]
    actors = line.active_characters or []
    profiles = [
        p
        for p in json.loads(s.profiles)
        if not actors or (p.get("name") if isinstance(p, dict) else p) in actors
    ]
    # Keep the opening contract, milestones and recent prose within a fixed memory budget.
    memories = [json.loads(r.key_developments)[0][:240] for r in rows]
    if len(memories) > 36:
        memories = (
            memories[:2]
            + memories[2 : -24 : max(1, (len(memories) - 26 + 9) // 10)]
            + memories[-24:]
        )
    return dict(
        title=line.title,
        era=line.era,
        characters=actors,
        profiles=profiles,
        premise=s.story_premise,
        world=s.world_context,
        theme=s.thematic_spine,
        style=line.narrative_style,
        rules=line.world_context_override,
        round=len(rows) + 1,
        limit=spec["limit"],
        plan=spec["beats"][len(rows) : len(rows) + 3],
        prior_facts=memories,
        last_text=rows[-1].narrative_summary[-1800:] if rows else "",
        direction=direction,
        **({"ledger": story_review.replay(rows)} if spec.get("semantic_review") else {}),
    )


def generate(ctx):
    if not Config.LLM_API_KEY:
        abort(503, "尚未配置模型")
    instructions = """你是繁體中文長篇小說家。只寫本時間線當前一章。遵守年代、人物視角、物證歸屬和既成事實。
plan 第一項是本章要發生的事件，後兩項僅供鋪墊，勿提前兌現。直接承接上章，不複述。最後一章完成本線結局。
continuity.facts 是不可改寫的設定。causes 是已發生的前因，需寫出影響。required 中每個 quote 必須逐字出現在本章正文並真正發生，不能作為猜測或否定。avoid 中的語句不得出現。所有回收都以正文為準。
若有 ledger，延續人物狀態，讓變化有過程。逐步處理 open 線索，末章收束。若 priorities 非空，本章以具體行動查明其中每條線索，逐項在正文交代答案與代價。不要再增加謎團或以等待核實拖延。保持時間線設定與強制章序優先，不能提前揭露受保護事件。
只輸出 JSON 物件，narrative 是分段小說正文，不加章名，memory 是 180 字內的本章事件、人物變化與待解伏筆摘要。"""
    return request_json(instructions, ctx)


def request_json(instructions, ctx):
    with OpenAI(
        api_key=Config.LLM_API_KEY,
        base_url=Config.LLM_BASE_URL,
        timeout=Config.LLM_TIMEOUT,
        max_retries=0,
    ) as client:
        resp = client.chat.completions.create(
            model=Config.LLM_MODEL_NAME,
            messages=[
                {"role": "system", "content": instructions},
                {"role": "user", "content": dump(ctx)},
            ],
            response_format={"type": "json_object"},
            max_tokens=6000,
        )
        if resp.choices[0].finish_reason == "length":
            raise ValueError("truncated")
        content = resp.choices[0].message.content.strip()
        if content.startswith("```"):
            content = content.partition("\n")[2].removesuffix("```").strip()
        return parse_draft(content)


def parse_draft(content):
    try:
        return json.loads(content)
    except json.JSONDecodeError as exc:
        # Reject truncated strings. A dangling empty key after both complete
        # fields can be removed without modifying either field.
        if content.endswith(',""}') and exc.pos == len(content) - 1:
            parsed = json.loads(content[:-4] + "}")
            if set(parsed) == {"narrative", "memory"}:
                return parsed
            raise
        # Some providers close the object after narrative, before the memory field.
        # Accept only that exact boundary, never manufacture missing prose.
        if exc.msg != "Extra data" or not content[exc.pos :].startswith(',"memory":'):
            raise
        prefix = content[: exc.pos].rstrip()
        if set(json.loads(prefix)) != {"narrative"}:
            raise
        return json.loads(prefix[:-1] + content[exc.pos :])


def select_line(db, s, lid):
    if lid:
        if not isinstance(lid, str):
            abort(400, "無效時間線")
        line = db.get(StorylineDB, lid)
        if not line or line.session_id != s.id:
            abort(404, "時間線不存在")
        return line
    active = [
        l
        for l in lines(db, s)
        if l.status == "ACTIVE" and "parent" not in s.structure_state["lines"][l.id]
    ]
    if not active:
        abort(409, "主線已完成")
    known = continuity.evidence(db, s)
    active = [l for l in active if describe(db, l)["step_state"] != "running"]
    active = [
        l
        for l in active
        if not continuity.plan(s.structure_state["lines"][l.id], l.current_round_index + 1, known)[
            "blocked"
        ]
    ]
    if not active:
        abort(409, "其餘時間線正在生成或等待前因")
    if s.narrative_structure == "NESTED":

        def nested(l):
            n = l.current_round_index
            limit = s.structure_state["lines"][l.id]["limit"]
            return (0, l.sort_order) if n < (limit + 1) // 2 else (1, -l.sort_order)

        return min(active, key=nested)
    if s.narrative_structure == "BRAIDED":
        return min(
            active,
            key=lambda l: (
                l.current_round_index,
                -l.sort_order if l.current_round_index % 2 else l.sort_order,
            ),
        )
    return min(active, key=lambda l: (l.current_round_index, l.sort_order))


def review_draft(ctx, draft):
    if "ledger" not in ctx:
        return None
    payload = dict(ledger=ctx["ledger"], characters=ctx["characters"],
                   facts=ctx["continuity"]["facts"], text=draft["narrative"])
    for attempt in range(2):
        try:
            result = request_json(story_review.PROMPT, payload)
            return story_review.check(result, payload)
        except (KeyError, TypeError, ValueError):
            if attempt:
                raise InvalidReview("審稿證據無效")
            payload["correction"] = "上一份格式或證據無效。請只選本章逐字存在的 6 至 15 字連續短語，不跨行，不換人稱，核對姓名和舊標題。"


class InvalidReview(ValueError):
    pass


class RuleViolation(ValueError):
    pass


def step(data):
    lid = data.get("storyline_id")
    if lid is not None and not isinstance(lid, str):
        abort(400, "無效時間線")
    direction = data.get("director_interventions", {})
    if not isinstance(direction, dict):
        abort(400, "本章指示格式錯誤")
    with writer() as db:
        if lid and not data.get("session_id"):
            line = db.get(StorylineDB, lid)
            if not line:
                abort(404, "時間線不存在")
            data = dict(data, session_id=line.session_id)
        s = session_for(db, data)
        line = select_line(db, s, lid)
        lid = line.id
        if (
            line.status != "ACTIVE"
            or data.get("expected_round", line.current_round_index) != line.current_round_index
        ):
            abort(409, "此線已推進或結束，請重新整理")
        if data.get("expected_total", s.current_round_index) != s.current_round_index:
            abort(409, "會話已推進，請重新整理")
        job = db.get(StepJob, lid)
        if job and job.deadline > time.time() and not job.draft:
            abort(409, "此線仍在生成中")
        if not job:
            job = StepJob(storyline_id=lid)
            db.add(job)
        token = job.token = uuid4().hex
        job.deadline = time.time() + Config.LLM_TIMEOUT * (6 if s.structure_state["lines"][lid].get("semantic_review") else 2) + 20
        ready = bool(job.draft)
        ctx = context(db, s, line, direction)
        rules = continuity.plan(
            s.structure_state["lines"][lid], ctx["round"], continuity.evidence(db, s)
        )
        if rules["blocked"]:
            abort(409, "等待前因：" + "、".join(rules["blocked"]))
        ctx["continuity"] = rules
        if "ledger" in ctx:
            ctx["priorities"] = story_review.priorities(ctx["ledger"], ctx["round"], ctx["limit"])
    if not ready:
        try:
            revisions = []
            for attempt in range(2):
                draft = generate(dict(ctx))
                if not isinstance(draft, dict) or not all(
                    isinstance(draft.get(k), str) and draft[k].strip()
                    for k in ("narrative", "memory")
                ):
                    raise ValueError("empty output")
                draft = {k: draft[k] for k in ("narrative", "memory")}
                issues = continuity.failures(rules, draft["narrative"])
                if not issues:
                    review = review_draft(ctx, draft)
                    if review is not None:
                        issues = [
                            f"{x['prior']} ↔ {x['quote']}（{x['reason']}）"
                            for x in review.pop("conflicts")
                        ]
                        draft["review"] = dict(review, revisions=revisions)
                if not issues:
                    break
                if attempt:
                    raise RuleViolation("；".join(issues))
                revisions = issues
                ctx.update(revision=issues, previous_draft=draft["narrative"][:6000],
                           revision_instruction="上一版已拒收。修正矛盾與違規，將 required.quote 含標點逐字複製為獨立段落。保留其他情節，返回完整 JSON。")
        except Exception as exc:
            with writer() as db:
                db.query(StepJob).filter_by(storyline_id=lid, token=token).update({"deadline": 0})
            if isinstance(exc, InvalidReview):
                abort(502, "模型審稿格式或引文兩次無效，本章未寫入，請重試。")
            if isinstance(exc, RateLimitError):
                abort(429, "模型服務限制了請求，已保留上一章。請待額度恢復後再試。")
            if isinstance(exc, RuleViolation):
                abort(422, str(exc))
            abort(502, "生成失敗，已保留上一輪，可重試")
        with writer() as db:
            if (
                not db.query(StepJob)
                .filter_by(storyline_id=lid, token=token)
                .update({"draft": dump(draft)})
            ):
                abort(409, "本次請求已失效")
    return commit_step(lid, token)


def commit_step(lid, token):
    with writer() as db:
        job = db.get(StepJob, lid)
        if not job or job.token != token:
            abort(409, "本次請求已失效")
        draft = json.loads(job.draft)
        line = db.get(StorylineDB, lid)
        s = line.session
        spec = s.structure_state["lines"][lid]
        checks = continuity.plan(spec, line.current_round_index + 1, continuity.evidence(db, s))
        if checks["blocked"] or continuity.failures(checks, draft["narrative"]):
            abort(409, "草稿與本章約束不符，未寫入")
        if spec.get("semantic_review"):
            review = draft.get("review")
            try:
                verified = story_review.check(
                    dict(review, conflicts=review.get("conflicts", [])),
                    dict(ledger=story_review.replay(history(db, line)), characters=line.active_characters,
                         facts=checks["facts"], text=draft["narrative"]),
                )
                if verified.pop("conflicts") or any(review[k] != v for k, v in verified.items()):
                    raise ValueError("inconsistent review")
            except (KeyError, TypeError, ValueError, AttributeError):
                abort(409, "草稿缺少有效審稿證據，未寫入")
        draft["evidence"] = checks["required"]
        draft["causes"] = checks["causes"]
        line.current_round_index += 1
        n = line.current_round_index
        if n >= spec["limit"]:
            line.status = "COMPLETED"
        info = dict(
            storyline_id=lid,
            title=line.title,
            era=line.era,
            line_round=n,
            evidence=draft.get("evidence", []),
            causes=draft.get("causes", []),
            review=draft.get("review"),
            scene=f"{line.title} · {n}",
        )
        values = dict(
            narrative_summary=draft["narrative"],
            key_developments=dump([draft["memory"]]),
            scene_config=dump(info),
            actions="[]",
        )
        db.add(StorylineRoundDB(id=uuid4().hex, storyline_id=lid, round_num=n, **values))
        if "parent" not in spec:
            s.current_round_index += 1
            db.add(
                SimulationRoundDB(
                    id=uuid4().hex, session_id=s.id, round_num=s.current_round_index, **values
                )
            )
            if s.current_round_index >= s.total_rounds:
                s.status = "COMPLETED"
        db.delete(job)
        return dict(
            **info,
            round_num=s.current_round_index,
            narrative=draft["narrative"],
            key_developments=[draft["memory"]],
            is_completed=s.status == "COMPLETED",
            line_completed=line.status == "COMPLETED",
        )


def branch(data):
    premise = data.get("branch_premise")
    if not isinstance(premise, str) or not premise.strip():
        abort(400, "缺少分歧條件")
    with writer() as db:
        s = session_for(db, data)
        parent = select_line(db, s, data.get("storyline_id") or lines(db, s)[0].id)
        pivot = integer(
            data.get("parent_round", parent.current_round_index), 0, parent.current_round_index
        )
        length = integer(data.get("total_rounds", 3))
        child = StorylineDB(
            id="sl_" + uuid4().hex,
            session_id=s.id,
            title="假如 · " + premise[:50],
            sort_order=len(lines(db, s)),
            era=parent.era,
            active_characters=parent.active_characters,
            narrative_style=parent.narrative_style,
            current_round_index=pivot,
            world_context_override=f"原時間線：{parent.title}。從第{pivot}輪分歧，新的前提：{premise}",
        )
        db.add(child)
        db.flush()
        for r in history(db, parent)[:pivot]:
            db.add(
                StorylineRoundDB(
                    id=uuid4().hex,
                    storyline_id=child.id,
                    round_num=r.round_num,
                    narrative_summary=r.narrative_summary,
                    key_developments=r.key_developments,
                    actions=r.actions,
                    scene_config=r.scene_config,
                )
            )
        specs = dict(s.structure_state["lines"])
        specs[child.id] = dict(
            parent=parent.id,
            pivot=pivot,
            limit=pivot + length,
            beats=[],
            semantic_review=specs[parent.id].get("semantic_review", False),
            facts=specs[parent.id].get("facts", []),
            forbidden=specs[parent.id].get("forbidden", []),
        )
        s.structure_state = {**s.structure_state, "lines": specs}
        return dict(storyline_id=child.id, parent_round=pivot)


def inspect_lines(sid, pid=None, lid=None):
    with SessionLocal() as db:
        s = session_for(db, dict(session_id=sid, **({"project_id": pid} if pid else {})))
        if lid:
            line = select_line(db, s, lid)
            return [
                dict(
                    round_num=r.round_num,
                    narrative=r.narrative_summary,
                    review=json.loads(r.scene_config or "{}").get("review"),
                    evidence=json.loads(r.scene_config or "{}").get("evidence", []),
                    causes=json.loads(r.scene_config or "{}").get("causes", []),
                    key_developments=json.loads(r.key_developments),
                )
                for r in history(db, line)
            ]
        known = continuity.evidence(db, s)
        return [
            dict(
                ledger=story_review.replay(history(db, l)) if s.structure_state["lines"][l.id].get("semantic_review") else None,
                continuity=continuity.plan(
                    s.structure_state["lines"][l.id], l.current_round_index + 1, known
                ),
                **describe(db, l),
                **{k: v for k, v in s.structure_state["lines"][l.id].items() if k != "beats"},
            )
            for l in lines(db, s)
        ]
