"""Author-defined continuity rules. Only committed evidence unlocks dependent beats."""

import json

from werkzeug.exceptions import abort

from ..models.database import StorylineRoundDB


def compile_rules(configs, specs):
    registry = {}
    for cfg, lid in zip(configs, specs):
        spec = specs[lid]
        for k in ("facts", "forbidden"):
            items = cfg.get(k, [])
            if (
                not isinstance(items, list)
                or len(items) > 50
                or any(not isinstance(x, str) or not x.strip() or len(x) > 400 for x in items)
            ):
                abort(400, "固定設定與禁用語句必須是文字清單")
            spec[k] = items
        hints = cfg.get("hooks", [])
        if not isinstance(hints, list) or len(hints) > 50:
            abort(400, "伏筆格式錯誤")
        spec["hooks"] = []
        for h in hints:
            if not isinstance(h, dict) or not all(
                isinstance(h.get(k), str) and 0 < len(h[k].strip()) <= 250
                for k in ("id", "seed", "payoff")
            ):
                abort(400, "伏筆需要名稱、埋設句和回收句")
            key = h["id"]
            if (
                key in registry
                or not all(type(h.get(k)) is int for k in ("plant", "due"))
                or not 1 <= h["plant"] < h["due"] <= spec["limit"]
            ):
                abort(400, "伏筆重名或章數無效")
            markers = h.get("early_markers", [])
            if (
                not isinstance(markers, list)
                or len(markers) > 30
                or any(
                    not isinstance(m, str) or not m.strip() or len(m) > 250 or m in h["seed"]
                    for m in markers
                )
            ):
                abort(400, "提前揭露語句無效或與埋設句衝突")
            deps = h.get("requires", [])
            if not isinstance(deps, list) or not all(isinstance(x, str) for x in deps):
                abort(400, "前因格式錯誤")
            if h["payoff"] in h["seed"] or any(
                word in h["payoff"] or word in h["seed"] for word in spec["forbidden"]
            ):
                abort(400, "伏筆與禁用語句衝突")
            registry[key] = (lid, h["due"], deps)
            spec["hooks"].append(
                {k: h[k] for k in ("id", "plant", "due", "seed", "payoff")}
                | dict(requires=deps, early_markers=markers)
            )
    for spec in specs.values():
        hooks = spec["hooks"]
        for h in hooks:
            for other in hooks:
                guarded = [other["payoff"], *other["early_markers"]]
                if h["plant"] < other["due"] and any(x in h["seed"] for x in guarded):
                    abort(400, "埋設句提前揭露另一項伏筆")
                if h["due"] < other["due"] and any(x in h["payoff"] for x in guarded):
                    abort(400, "回收句提前揭露另一項伏筆")
    # Earlier deadlines on a line must be reachable before later ones.
    pending = set(registry)
    while pending:
        ready = set()
        for key in pending:
            lid, due, deps = registry[key]
            if any(
                dep not in registry or (registry[dep][0] == lid and registry[dep][1] >= due)
                for dep in deps
            ):
                abort(400, "前因不存在或同線順序錯誤")
            if not pending.intersection(deps) and not any(
                registry[k][0] == lid and registry[k][1] < due for k in pending
            ):
                ready.add(key)
        if not ready:
            abort(400, "伏筆存在循環依賴")
        pending -= ready


def evidence(db, s):
    ids = [k for k, v in s.structure_state["lines"].items() if "parent" not in v]
    known = {}
    for lid, n, meta in db.query(
        StorylineRoundDB.storyline_id, StorylineRoundDB.round_num, StorylineRoundDB.scene_config
    ).filter(StorylineRoundDB.storyline_id.in_(ids)):
        for item in json.loads(meta or "{}").get("evidence", []):
            known[item["id"], item["kind"]] = dict(**item, line=lid, chapter=n)
    return known


def plan(spec, n, known):
    due = []
    blocked = []
    incoming = []
    status = []
    avoid = list(spec.get("forbidden", []))
    for h in spec.get("hooks", []):
        key = h["id"]
        planted = known.get((key, "seed"))
        paid = known.get((key, "payoff"))
        status.append(
            dict(
                id=key,
                plant=h["plant"],
                due=h["due"],
                state="已回收" if paid else "已埋設" if planted else "待埋設",
                proof=paid or planted,
            )
        )
        if n < h["due"]:
            avoid.append(h["payoff"])
            avoid.extend(h.get("early_markers", []))
        if n == h["plant"]:
            due.append(dict(id=key, kind="seed", quote=h["seed"]))
        if n == h["due"]:
            if not planted:
                blocked.append(key + " 尚未埋設")
            for dep in h["requires"]:
                source = known.get((dep, "payoff"))
                if not source:
                    blocked.append(dep)
                else:
                    incoming.append(source)
            due.append(dict(id=key, kind="payoff", quote=h["payoff"]))
    return dict(
        checklist=status,
        blocked=blocked,
        required=due,
        avoid=avoid,
        causes=incoming,
        facts=spec.get("facts", []),
    )


def failures(plan, prose):
    return ["缺少原句 " + x["quote"] for x in plan["required"] if x["quote"] not in prose] + [
        "禁止或提前出現 " + x for x in plan["avoid"] if x in prose
    ]
