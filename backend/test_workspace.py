"""Integration checks. Uses the local offline fixture."""

import io
import json
import time
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from offline_fixture import home
from audit_continuity import audit

from app import create_app
from app.services import timeline_engine as timelines
from app.models.database import GraphNodeDB, SessionLocal, StoryProjectDB, engine
from app.services.agents.narrative import NarrativeAgent
from app.services.agents.world import WorldAgent
from app.utils.llm_client import LLMClient


async def draft(*args, **kwargs):
    yield "雨停了。"
    yield "他收起車票。"


class WorkspaceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = create_app().test_client()

    def call(self, url, data=None, status=200):
        r = self.client.open("/api/" + url, method="GET" if data is None else "POST", json=data)
        self.assertEqual(r.status_code, status, (url, r.json))
        if status == 200:
            self.assertTrue(r.json["success"], r.json)
            return r.json["data"]

    def make_project(self):
        with patch.object(
            LLMClient,
            "chat_json",
            new=AsyncMock(return_value={"entity_types": [{"name": "Person"}], "edge_types": []}),
        ):
            return self.client.post(
                "/api/ontology/generate",
                data={
                    "project_name": "Station",
                    "simulation_requirement": "Find people",
                    "files": (io.BytesIO(b"Ada leaves the station."), "demo.txt"),
                },
            ).json["data"]["project_id"]

    def start_lines(self, structure="PARALLEL", limit=3):
        pid = self.make_project()
        result = self.call(
            "simulation/multi-timeline/init",
            dict(
                project_id=pid,
                total_rounds=limit,
                narrative_structure=structure,
                profiles=[{"name": "North"}, {"name": "South"}],
                storyline_configs=[
                    dict(title=name, active_characters=[name]) for name in ("North", "South")
                ],
            ),
        )
        return pid, result["session_id"], [line["id"] for line in result["storylines"]]

    def rules_session(self, configs, count=2):
        return self.call(
            "simulation/multi-timeline/init",
            dict(project_id=self.make_project(), total_rounds=count, storyline_configs=configs),
        )["session_id"]

    def test_review_priority_and_blank_lines(self):
        sr = timelines.story_review
        pending = dict(open=[dict(label=x, chapter=i+1) for i, x in enumerate("abcd")])
        self.assertEqual(sr.priorities(pending, 6, 12), ["a", "b"])
        self.assertEqual(sr.priorities(pending, 12, 12), list("abcd"))
        result = dict(states=[], seeds=[dict(label="紙", quote="水\n紙")], resolved=[], conflicts=[])
        checked = sr.check(result, dict(ledger=dict(open=[], people=[]), facts=[], text="水\n\n紙"))
        self.assertEqual(checked["seeds"][0]["quote"], "水\n\n紙")

    def test_model_rate_limit(self):
        import httpx
        sid = self.rules_session([dict(title="港口")])
        request = httpx.Request("POST", "https://example.invalid")
        error = timelines.RateLimitError("limited", response=httpx.Response(429, request=request), body=None)
        with patch.object(timelines, "generate", side_effect=error) as model:
            self.call("simulation/multi-timeline/step", dict(session_id=sid), 429)
            model.assert_called_once()
        self.assertEqual(timelines.inspect_lines(sid)[0]["current_round"], 0)

    def test_semantic_branch_and_rewrite(self):
        cfg = dict(title="港口", semantic_review=True, active_characters=["季容"],
                   facts=["季容失語"])
        sid = self.rules_session([cfg])
        bad = dict(narrative="季容唱起童謠。", memory="唱歌")
        seed = dict(narrative="季容寫字。筆管裡藏著紙。", memory="紙")
        end = dict(narrative="紙上是欠條。", memory="欠條")
        empty = dict(states=[], seeds=[], resolved=[], conflicts=[])
        conflict = dict(empty, conflicts=[dict(prior="季容失語", quote="唱起童謠", reason="失語")])
        planted = dict(empty, states=[dict(name="季容", state="持筆", quote="季容寫字")],
                       seeds=[dict(label="紙", quote="筆管裡藏著紙")])
        paid = dict(empty, resolved=[dict(label="紙", quote="紙上是欠條")])
        with patch.object(timelines, "generate", side_effect=[bad, seed, end]), patch.object(
            timelines, "request_json", side_effect=[conflict, planted, paid]
        ) as model:
            first = timelines.step(dict(session_id=sid))
            self.assertIn("唱起童謠", first["review"]["revisions"][0])
            second = timelines.step(dict(session_id=sid))
            self.assertEqual(second["review"]["resolved"][0]["planted"], 1)
            self.assertEqual(model.call_args.args[1]["ledger"]["people"][0]["state"], "持筆")
        engine.dispose()
        child = timelines.branch(dict(session_id=sid, parent_round=1, branch_premise="紙不見了"))
        with engine.connect() as conn:
            self.assertEqual(audit(conn.connection.driver_connection, sid), [])
        main, branch = timelines.inspect_lines(sid)
        self.assertEqual(main["ledger"]["open"], [])
        self.assertEqual(branch["ledger"]["open"][0]["label"], "紙")
        saved = timelines.inspect_lines(sid, lid=child["storyline_id"])
        self.assertEqual(saved[0]["review"], first["review"])

    def test_semantic_bad_evidence_never_commits(self):
        sid = self.rules_session([dict(title="港口", semantic_review=True, active_characters=["甲"])])
        empty = dict(states=[], seeds=[], resolved=[], conflicts=[])
        for invalid in [
            dict(empty, states=[dict(name="乙", state="在船上", quote="船")]),
            dict(empty, seeds=[dict(label="紙", quote="不存在")]),
            dict(empty, resolved=[dict(label="紙", quote="船")]),
            dict(empty, conflicts=[dict(prior="假設定", quote="船", reason="錯")]),
            {},
        ]:
            with patch.object(timelines, "generate", return_value=dict(narrative="船", memory="港口")), patch.object(
                timelines, "request_json", return_value=invalid
            ) as model:
                self.call("simulation/multi-timeline/step", dict(session_id=sid), 502)
                self.assertEqual(model.call_count, 2)
            self.assertEqual(timelines.inspect_lines(sid)[0]["current_round"], 0)

    def test_semantic_conflict_twice(self):
        sid = self.rules_session([dict(title="港口", semantic_review=True,
                                       active_characters=["甲"], facts=["甲失明"])])
        bad = dict(states=[], seeds=[], resolved=[],
                   conflicts=[dict(prior="甲失明", quote="甲看見船", reason="視力")])
        with patch.object(timelines, "generate", return_value=dict(narrative="甲看見船", memory="船")), patch.object(
            timelines, "request_json", return_value=bad
        ):
            self.call("simulation/multi-timeline/step", dict(session_id=sid), 422)
        self.assertEqual(timelines.inspect_lines(sid)[0]["ledger"]["people"], [])

    def test_causal_order_and_persistent_evidence(self):
        cfg = json.loads(
            (Path(__file__).resolve().parents[1] / "examples/tide.json").read_text("utf8")
        )
        sid = self.rules_session(cfg["storyline_configs"], 12)
        ids = [l["id"] for l in timelines.inspect_lines(sid)]

        def author(ctx):
            c = ctx["continuity"]
            assert c["facts"]
            return dict(
                narrative="海風" + "".join(r["quote"] for r in c["required"]), memory="退潮"
            )

        with patch.object(timelines, "generate", side_effect=author) as model:
            for _ in range(33):
                timelines.step(dict(session_id=sid))
            self.call("simulation/multi-timeline/step-storyline", dict(storyline_id=ids[0]), 409)
            self.assertEqual(model.call_count, 33)
            for i in [2, 1, 0]:
                res = timelines.step(dict(session_id=sid))
                self.assertEqual(res["storyline_id"], ids[i])
                if i < 2:
                    self.assertEqual(res["causes"][0]["quote"], previous)
                    self.assertEqual(res["causes"][0]["line"], ids[i + 1])
                previous = res["evidence"][0]["quote"]
        engine.dispose()
        for l in timelines.inspect_lines(sid):
            self.assertEqual(l["continuity"]["checklist"][0]["state"], "已回收")
        self.assertEqual(len(self.call("simulation/rounds/" + sid)), 36)
        with engine.connect() as conn:
            raw = conn.connection.driver_connection
            self.assertEqual(audit(raw, sid), [])
            try:
                raw.execute(
                    "UPDATE simulation_rounds SET narrative_summary='' "
                    "WHERE session_id=? AND round_num=36", (sid,)
                )
                self.assertTrue(any("未找到原句" in x for x in audit(raw, sid)))
            finally:
                raw.rollback()

    def test_rewrite_once_and_fail_closed(self):
        hook = dict(id="letter", seed="信封", payoff="寄出", plant=1, due=2, early_markers=["已送達"])
        sid = self.rules_session([dict(title="port", hooks=[hook], forbidden=["沉船"])])
        bad = dict(narrative="信封已送達", memory="雨")
        good = dict(narrative="信封", memory="雨")
        with patch.object(timelines, "generate", side_effect=[bad, good]) as model:
            out = timelines.step(dict(session_id=sid))
            self.assertEqual(model.call_count, 2)
            self.assertEqual(out["narrative"], "信封")
        with patch.object(
            timelines, "generate", return_value=dict(narrative="沉船寄出", memory="雨")
        ) as model:
            self.call("simulation/multi-timeline/step", dict(session_id=sid), 422)
            self.assertEqual(model.call_count, 2)
        self.assertEqual(len(self.call("simulation/rounds/" + sid)), 1)
        child = timelines.branch(dict(session_id=sid, branch_premise="退信", parent_round=1))
        with patch.object(timelines, "generate", return_value=dict(narrative="寄出", memory="雨")):
            timelines.step(dict(storyline_id=child["storyline_id"]))
        self.assertEqual(
            timelines.inspect_lines(sid)[0]["continuity"]["checklist"][0]["state"], "已埋設"
        )

    def test_invalid_dependencies(self):
        a = dict(id="a", seed="票", payoff="開門", plant=1, due=2, requires=["b"])
        b = dict(id="b", seed="燈", payoff="亮起", plant=1, due=2, requires=["a"])
        pid = self.make_project()
        for hooks in ([a], [a, b], [b, b], [dict(a, due=1)]):
            self.call(
                "simulation/multi-timeline/init",
                dict(
                    project_id=pid,
                    storyline_configs=[dict(title=str(i), hooks=[h]) for i, h in enumerate(hooks)],
                ),
                400,
            )
        self.assertEqual(self.call("simulation/sessions/" + pid), [])

    def test_long_chronology_and_scope(self):
        pid, sid, (north, south) = self.start_lines(limit=50)

        def generate(ctx):
            title = ctx["title"]
            self.assertEqual(ctx["profiles"], [dict(name=title)])
            self.assertLessEqual(len(ctx["prior_facts"]), 36)
            self.assertTrue(all(m.startswith(title) for m in ctx["prior_facts"]))
            return dict(narrative=f"{title} {ctx['round']}", memory=title + " remembers")

        with patch.object(timelines, "generate", side_effect=generate):
            for i in range(100):
                result = self.call(
                    "simulation/multi-timeline/step", dict(session_id=sid, expected_total=i)
                )
                self.assertEqual(result["storyline_id"], (north, south)[i % 2])
                self.assertEqual(result["is_completed"], i == 99)
            self.call("simulation/multi-timeline/step", dict(session_id=sid), 409)
        self.assertEqual(len(self.call("simulation/rounds/" + sid)), 100)
        self.call("simulation/multi-timeline/storylines/" + sid + "?project_id=other", status=404)
        self.call("simulation/interactive/step", dict(session_id=sid), 409)
        self.call("project/" + pid + "/reset", {})
        self.assertEqual(self.call("simulation/rounds/" + sid), [])
        self.call("simulation/multi-timeline/storylines/" + sid, status=404)

    def test_branch_inherits_only_prefix(self):
        pid, sid, (north, south) = self.start_lines()
        with patch.object(
            timelines,
            "generate",
            side_effect=lambda ctx: dict(narrative=ctx["title"], memory=str(ctx["round"])),
        ) as gen:
            for i in range(2):
                timelines.step(dict(session_id=sid, storyline_id=north))
            child = self.call(
                "simulation/multi-timeline/what-if",
                dict(
                    session_id=sid,
                    storyline_id=north,
                    parent_round=1,
                    branch_premise="alternate",
                    total_rounds=1,
                ),
            )["storyline_id"]
            result = self.call("simulation/multi-timeline/step-storyline", dict(storyline_id=child))
            self.assertEqual(gen.call_args.args[0]["prior_facts"], ["1"])
            self.assertTrue(result["line_completed"])
            self.assertEqual(result["round_num"], 2)
            self.assertEqual(len(self.call("simulation/rounds/" + sid)), 2)
            self.assertEqual([l["current_round"] for l in timelines.inspect_lines(sid)], [2, 0, 2])
            self.assertEqual(len(timelines.inspect_lines(sid, pid, child)), 2)
            self.call(
                "simulation/multi-timeline/step-storyline",
                dict(session_id=sid, storyline_id=north, expected_round=1),
                409,
            )

    def test_schedule(self):
        for structure, order in (
            ("NESTED", [0, 0, 1, 1, 1, 1, 0, 0]),
            ("BRAIDED", [0, 1, 1, 0, 0, 1, 1, 0]),
        ):
            _, sid, ids = self.start_lines(structure, 4)
            with patch.object(timelines, "generate", return_value=dict(narrative="x", memory="y")):
                self.assertEqual(
                    [timelines.step(dict(session_id=sid))["storyline_id"] for _ in order],
                    [ids[i] for i in order],
                )

    def test_failure_and_draft_replay(self):
        pid, sid, (line, other) = self.start_lines()
        data = dict(session_id=sid, storyline_id=line, expected_round=0)
        endpoint = "simulation/multi-timeline/step-storyline"
        for failure in (TimeoutError(), {"narrative": ""}):
            with patch.object(timelines, "generate", side_effect=[failure]):
                self.call(endpoint, data, 502)
            self.assertEqual(timelines.inspect_lines(sid)[0]["current_round"], 0)

        def generate(ctx):
            self.call(endpoint, data, 409)
            return dict(narrative="preserved", memory="ok")

        with (
            patch.object(timelines, "generate", side_effect=generate),
            patch.object(timelines, "commit_step", side_effect=OSError("power loss")),
        ):
            with self.assertRaises(OSError):
                timelines.step(data)
        engine.dispose()
        timelines.recover_desktop()
        self.assertEqual(timelines.inspect_lines(sid)[0]["step_state"], "ready")
        with patch.object(timelines, "generate") as model:
            self.assertEqual(self.call(endpoint, data)["narrative"], "preserved")
            model.assert_not_called()
        self.call(endpoint, data, 409)
        self.assertEqual(len(self.call("simulation/rounds/" + sid)), 1)

    def test_stray_brace(self):
        good = timelines.parse_draft('{"narrative":"文"},"memory":"記"}')
        self.assertEqual(good, dict(narrative="文", memory="記"))
        self.assertEqual(timelines.parse_draft('{"narrative":"文","memory":"記",""}'), good)
        with self.assertRaises(ValueError):
            timelines.parse_draft('{"narrative":"文"} trailing data')

    def test_linear_round_rollback(self):
        pid = self.make_project()
        with (
            patch(
                "app.services.agents.director.DirectorAgent.pitch_scenario",
                new=AsyncMock(return_value={"scenes": [{}]}),
            ),
            patch(
                "app.services.narrative_coordinator.NarrativeCoordinator.draft_narrative",
                new=AsyncMock(return_value={"narrative": "下雨了。"}),
            ),
            patch(
                "app.services.agents.mutation.MutationAgent.apply_mutations",
                new=AsyncMock(return_value={}),
            ),
        ):
            sid = self.call(
                "simulation/interactive/init", dict(project_id=pid, total_rounds=1, profiles=[])
            )["session_id"]
            data = dict(session_id=sid, expected_round=0)
            with patch(
                "app.repositories.simulation_repository.SimulationRepository.create_scene_node",
                side_effect=OSError("test interruption"),
            ):
                self.call("simulation/interactive/step", data, 500)
            engine.dispose()
            self.assertEqual(self.call("simulation/rounds/" + sid), [])
            self.assertTrue(self.call("simulation/interactive/step", data)["is_completed"])
            self.call("simulation/interactive/step", data, 409)

    def test_interactive_round_export_and_cleanup(self):
        pid = self.make_project()
        other = self.make_project()
        root = home / "export"
        root.mkdir(exist_ok=True)
        self.call("vault/link", dict(project_id=pid, vault_path=str(root)))
        with (
            patch(
                "app.services.agents.director.DirectorAgent.pitch_scenario",
                new=AsyncMock(return_value={"scenes": [{}]}),
            ),
            patch(
                "app.services.narrative_coordinator.NarrativeCoordinator.draft_narrative",
                new=AsyncMock(return_value={"narrative": "車站亮起燈。"}),
            ),
            patch(
                "app.services.agents.mutation.MutationAgent.apply_mutations",
                new=AsyncMock(return_value={}),
            ),
        ):
            sid = self.call(
                "simulation/interactive/init",
                dict(project_id=pid, profiles=[], total_rounds=1, story_premise="車站"),
            )["session_id"]
            result = self.call("simulation/interactive/step", dict(session_id=sid))
        self.assertTrue(result["is_completed"])
        self.assertEqual(self.call("project/" + pid)["timeline"][0]["content"], result["narrative"])
        self.assertEqual(self.call("simulation/rounds/" + sid)[0]["narrative"], result["narrative"])
        self.call("simulation/export", dict(project_id=pid, session_id="unknown"), 404)
        path = Path(
            self.call("simulation/export", dict(project_id=pid, session_id=sid))["filepath"]
        )
        self.assertIn(result["narrative"], path.read_text("utf8"))
        self.call("project/" + pid + "/reset", {})
        self.assertEqual(self.call("simulation/rounds/" + sid), [])
        self.assertEqual(self.call("simulation/sessions/" + pid), [])
        self.assertEqual(self.client.delete("/api/project/" + pid).status_code, 200)
        self.call("project/" + pid, status=404)
        self.call("project/" + other)
        with SessionLocal() as db:
            self.assertIsNone(db.get(StoryProjectDB, pid))
            self.assertIsNotNone(db.get(StoryProjectDB, other))
        self.assertTrue(path.is_file())

    def test_empty_upload_rolls_back(self):
        before = self.call("project/list")
        response = self.client.post(
            "/api/ontology/generate",
            data={
                "project_name": "Empty",
                "simulation_requirement": "Check",
                "files": (io.BytesIO(b"  "), "empty.txt"),
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.call("project/list"), before)

    def test_hints(self):
        pid = self.make_project()
        q = "?project_id=" + pid
        data = dict(
            project_id=pid, description="車票背後的暗號", plant_chapter=1, deadline_chapter=3
        )
        self.call("foreshadowing/create", dict(data, plant_chapter=5), 400)
        hint = self.call("foreshadowing/create", data)
        self.assertEqual(len(self.call("foreshadowing/list" + q)["planted"]), 1)
        self.assertEqual(self.call("foreshadowing/density" + q)["active"], 1)
        self.call("foreshadowing/advance", dict(id=hint["id"], state="resolved"), 409)
        self.call(
            "foreshadowing/advance", dict(id=hint["id"], state="revealed", project_id="other"), 404
        )
        for state in ("partially_revealed", "revealed", "resolved"):
            self.assertEqual(
                self.call("foreshadowing/advance", dict(id=hint["id"], state=state))["state"], state
            )
        self.assertEqual(self.call("foreshadowing/density" + q)["active"], 0)

    def test_style(self):
        for lang in ("zh-TW", "zh-CN", "en", "ja"):
            data = dict(text="她回來了。。  ", language=lang)
            self.assertIn("score", self.call("style/check", data))
            p = self.call("style/polish", data)
            self.assertEqual(p["polished"], "她回來了。")
            self.assertEqual(p["original"], data["text"])
        self.call("style/check", {}, 400)

    def test_prism_and_causality(self):
        pid = self.make_project()
        sid = self.call(
            "consciousness/init",
            dict(
                project_id=pid,
                consciousness_profile={"name": "Ada"},
                host_profiles=[{"name": "Jo"}],
                world_context="station",
            ),
        )["session_id"]
        path = "consciousness/session/" + sid
        self.assertEqual(self.call(path)["lucidity"], 0)
        with patch.object(
            LLMClient,
            "chat_json",
            new=AsyncMock(
                return_value=dict(
                    narrative="燈亮了", memory="綠燈", cause="雨停", effect="開車", event="發出信號"
                )
            ),
        ):
            for i in range(4):
                step = self.call("consciousness/step", dict(session_id=sid))
                self.assertEqual(step["layer"], i)
            self.call("consciousness/step", dict(session_id=sid), 409)
        engine.dispose()
        self.assertTrue(self.call(path)["is_completed"])
        a, b, c = step["causal_nodes"]
        self.assertEqual(
            [s["node_id"] for s in self.call("causal/traverse", dict(node_id=a, session_id=sid))],
            [b, c],
        )
        self.assertEqual(
            self.call("causal/traverse", dict(node_id=c, direction="backward"))[-1]["node_id"], a
        )
        self.call("causal/traverse", dict(node_id=a, project_id="other"), 404)
        self.assertEqual(
            self.call(f"causal/paths?source={a}&target={c}&project_id={pid}")["paths"], [[a, b, c]]
        )

    def test_scenes(self):
        pid = self.make_project()
        with (
            patch.object(WorldAgent, "resolve_intents", new=AsyncMock(return_value="rain")),
            patch.object(NarrativeAgent, "draft_stream", new=draft),
            patch.object(NarrativeAgent, "critique", new=AsyncMock(return_value=("OK", 8))),
        ):
            r = self.client.post(
                "/api/core_engine/scene/start",
                json=dict(
                    project_id=pid,
                    base_context="station",
                    characters=[],
                    author_intent=dict(theme="rain", tone="quiet"),
                ),
            )
            self.assertIn("draft_chunk", r.text)
            sid = self.call("core_engine/scenes?project_id=" + pid)[0]["id"]
            detail = self.call("core_engine/scenes/" + sid)
            self.assertEqual(len(detail["iterations"]), 1)
            self.client.post(
                "/api/core_engine/scene/iterate", json=dict(scene_id=sid, force_complete=True)
            ).get_data()
            self.assertEqual(
                self.call("core_engine/scenes/" + sid)["final_content"], "雨停了。他收起車票。"
            )
            self.call("core_engine/scenes/" + sid + "?project_id=other", status=404)

    def test_chapters_and_vault(self):
        pid = self.make_project()
        q = "?project_id=" + pid
        ner = dict(
            new_entities=[dict(name="Ada", type="Person", description="traveler")],
            updated_entities=[],
            new_relationships=[],
        )
        with patch("app.services.chapter_manager.async_call_llm", new=AsyncMock(return_value=ner)):
            for i in range(1, 4):
                self.call(
                    f"chapter/{pid}/chapter", dict(chapter_num=i, chapter_text=f"Chapter {i}. Ada.")
                )
                for _ in range(100):
                    ch = self.call(f"chapter/{pid}/chapters")[-1]
                    if ch["status"] == "graph_updated":
                        break
                    time.sleep(0.05)
                self.assertEqual(ch["status"], "graph_updated")
            for _ in range(2):
                r = self.call("graph/rebuild-chapter", dict(project_id=pid, chapter_num=1))
                self.assertEqual(r["added"], 0)
        self.assertEqual(len(self.call("graph/events" + q)), 1)
        self.call("graph/rebuild-chapter", dict(project_id=pid, chapter_num=4), 404)
        root = home / "notes"
        root.mkdir(exist_ok=True)
        sample = root / "A.md"
        sample.write_text("[[B|name]] [[B#part]]", encoding="utf8")
        self.call("vault/link", dict(project_id=pid, vault_path=str(root)))
        self.assertEqual(self.call("vault/backlinks" + q), [dict(source="A", targets=["B"])])
        push = dict(project_id=pid, direction="to_vault")
        self.assertEqual(self.call("vault/sync-graph", push)["to_vault"]["synced"], 1)
        self.assertEqual(self.call("vault/sync-status" + q)["synced_count"], 1)
        note = next((root / "StoryForge" / pid).glob("*.md"))
        note.write_text(note.read_text("utf8").replace("traveler", "clerk"), encoding="utf8")
        self.assertEqual(
            self.call("vault/sync-graph", dict(push, direction="bidirectional"))["to_graph"][
                "updated"
            ],
            1,
        )
        with SessionLocal.begin() as db:
            node = db.query(GraphNodeDB).filter_by(project_id=pid).one()
            self.assertEqual(node.description, "clerk")
            node.description = "driver"
        note.write_text(note.read_text("utf8") + "!", encoding="utf8")
        self.assertTrue(
            self.call("vault/sync-graph", dict(push, direction="bidirectional"))["conflicts"]
        )
        self.assertTrue(note.read_text("utf8").endswith("!"))
        self.assertEqual(sample.read_text("utf8"), "[[B|name]] [[B#part]]")


if __name__ == "__main__":
    unittest.main(verbosity=2)
