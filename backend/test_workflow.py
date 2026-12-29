import os, tempfile, unittest, time, io
from pathlib import Path
from unittest.mock import patch, AsyncMock

tmp = tempfile.TemporaryDirectory()
os.environ.update(STORYFORGE_HOME=tmp.name, DB_PATH=str(Path(tmp.name) / "fixture.db"),
                  LLM_API_KEY="offline", LLM_BASE_URL="http://127.0.0.1:1/v1")
from app import create_app
from app.models.database import SessionLocal, GraphNodeDB, engine
from app.models.project import ProjectManager

class Workflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = create_app().test_client()

    @classmethod
    def tearDownClass(cls):
        engine.dispose()
        import logging
        logging.shutdown()
        tmp.cleanup()

    def test_manuscript_windows(self):
        from app.services.text_processor import TextProcessor
        raw = "  第一幕。\r\n\r\n\r\n第二幕。最後一幕。"
        text = TextProcessor.preprocess_text(raw)
        self.assertEqual(text, "第一幕。\n\n第二幕。最後一幕。")
        chunks = TextProcessor.split_text(text, 7, 2)
        self.assertEqual(chunks[0] + "".join(c[2:] for c in chunks[1:]), text)
        with self.assertRaises(ValueError):
            TextProcessor.split_text(text, 2, 2)

    def test_health(self):
        self.assertEqual(self.client.get("/health").json["status"], "ok")

    def test_local_only(self):
        self.assertEqual(self.client.get("/api/project/list", headers={"Origin": "https://example.org"}).status_code, 403)

    def test_missing_file(self):
        self.assertEqual(self.client.post("/api/ontology/generate", data={"simulation_requirement":"test"}).status_code, 400)

    def test_project_chapter_graph(self):
        schema = {"entity_types":[{"name":"Person","description":"actor"}], "edge_types":[]}
        with patch("app.utils.llm_client.LLMClient.chat_json", new=AsyncMock(return_value=schema)):
            r = self.client.post("/api/ontology/generate", data={"simulation_requirement":"test",
                "files":(io.BytesIO(b"Ada enters the station."),"story.txt"), "project_name":"Station"})
        self.assertEqual(r.status_code, 200, r.json)
        pid = r.json["data"]["project_id"]
        self.assertIn(pid, [x["project_id"] for x in self.client.get("/api/project/list").json["data"]])
        self.assertEqual(self.client.get("/api/project/"+pid).status_code, 200)
        self.assertTrue(ProjectManager.get_project(pid).ontology)
        url = "/api/chapter/"+pid+"/chapter"
        body = {"chapter_text":"Ada enters the station.", "chapter_num":1}
        ner = {"new_entities":[{"name":"Ada","type":"Person"}],"new_relationships":[],"updated_entities":[]}
        with patch("app.services.chapter_manager.async_call_llm", new=AsyncMock(return_value=ner)):
            r = self.client.post(url, json=body)
            self.assertEqual(r.status_code, 200, r.json)
            for _ in range(100):
                ch = self.client.get(url+"s").json["data"][0]
                if ch["status"] in ("graph_updated","failed"): break
                time.sleep(.1)
            self.assertEqual(ch["status"], "graph_updated", ch)
        with SessionLocal() as db:
            self.assertEqual(db.query(GraphNodeDB).filter_by(project_id=pid,name="Ada").count(),1)
        self.assertEqual(self.client.post(url,json=body).status_code,400)

if __name__ == "__main__":
    unittest.main(verbosity=2)
