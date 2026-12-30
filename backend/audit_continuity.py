"""Read-only consistency check for a completed StoryForge multi-timeline session."""

import argparse
import json
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path


def valid_review(review, prose, actors, pending, chapter):
    """Check evidence and links without trusting a generated interpretation."""
    if not isinstance(review, dict) or review.get("conflicts"):
        return False
    added, closed = {}, set()
    for group in ("states", "seeds", "resolved"):
        items = review.get(group)
        if not isinstance(items, list):
            return False
        used = set()
        for item in items:
            if not isinstance(item, dict):
                return False
            key = item.get("name" if group == "states" else "label")
            quote = item.get("quote")
            if not all(isinstance(x, str) and x.strip() for x in (quote, key)):
                return False
            if quote not in prose or key in used:
                return False
            used.add(key)
            if group == "states":
                if key not in actors or not isinstance(item.get("state"), str) or not item["state"].strip():
                    return False
            elif group == "seeds":
                if key in pending:
                    return False
                added[key] = chapter
            elif key not in pending or item.get("planted") != pending[key]:
                return False
            else:
                closed.add(key)
    pending.update(added)
    for key in closed:
        del pending[key]
    return True


def audit(db, session):
    row = db.execute(
        "SELECT structure_state, status, total_rounds FROM simulation_sessions WHERE id=?",
        (session,),
    ).fetchone()
    if not row or row[1] != "COMPLETED":
        raise ValueError("請指定已完成的多時間線會話")
    specs = {
        key: value for key, value in json.loads(row[0])["lines"].items() if "parent" not in value
    }
    actors = {lid: json.loads(raw or "[]") for lid, raw in db.execute(
        "SELECT id, active_characters FROM storylines WHERE session_id=?", (session,)
    )}
    pending = {lid: {} for lid in specs}
    counts = Counter()
    seen = {}
    errors = []
    rows = db.execute(
        "SELECT round_num, scene_config, narrative_summary FROM simulation_rounds "
        "WHERE session_id=? ORDER BY round_num", (session,)
    )
    for index, (num, raw, prose) in enumerate(rows, 1):
        meta = json.loads(raw)
        lid = meta["storyline_id"]
        spec = specs[lid]
        counts[lid] += 1
        n = counts[lid]
        prefix = f"第 {index} 輪（線內第 {n} 章）"
        saved = db.execute(
            "SELECT narrative_summary, scene_config FROM storyline_rounds "
            "WHERE storyline_id=? AND round_num=?", (lid, n)
        ).fetchall()
        if num != index or meta["line_round"] != n or saved != [(prose, raw)]:
            errors.append(prefix + " 章序或雙份存檔不一致")
        if spec.get("semantic_review") and not valid_review(
            meta.get("review"), prose, actors.get(lid) or [], pending[lid], n
        ):
            errors.append(prefix + " 審稿引文、人物或回收章序不符")
        avoid = list(spec.get("forbidden", []))
        expected, causes = [], []
        for h in spec.get("hooks", []):
            key = h["id"]
            if n < h["due"]:
                avoid.extend([h["payoff"], *h.get("early_markers", [])])
            if n == h["due"]:
                for dep in h["requires"]:
                    if (dep, "payoff") not in seen:
                        errors.append(prefix + " 缺少前因 " + dep)
                    else:
                        causes.append(seen[dep, "payoff"])
            for when, kind in [("plant", "seed"), ("due", "payoff")]:
                if n == h[when]:
                    expected.append(dict(id=key, kind=kind, quote=h[kind]))
        if meta.get("causes", []) != causes or meta.get("evidence", []) != expected:
            errors.append(prefix + " 因果或伏筆證據不符")
        for item in expected:
            if item["quote"] not in prose:
                errors.append(prefix + " 未找到原句 " + item["id"])
            else:
                seen[item["id"], item["kind"]] = dict(**item, chapter=n, line=lid)
        if any(x in prose for x in avoid):
            errors.append(prefix + " 觸發禁用或提前揭露語句")
    if sum(counts.values()) != row[2] or any(counts[k] != s["limit"] for k, s in specs.items()):
        errors.append("總輪數或時間線章數不符")
    return errors


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("session")
    args = parser.parse_args()
    with closing(sqlite3.connect(args.database.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        issues = audit(db, args.session)
    for issue in issues:
        print(issue)
    print(f"檢查完成，共 {len(issues)} 項待核對")
    raise SystemExit(int(bool(issues)))
