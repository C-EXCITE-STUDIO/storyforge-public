"""Integration checks. Uses the local offline fixture."""

import io
import time
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from offline_fixture import home

from app import create_app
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
