"""Editing and export regression tests, with no network access."""
import io
import unittest
import zipfile
from xml.etree import ElementTree as ET
from unittest.mock import patch

import offline_fixture
from app import create_app
from app.services import editorial as ed


class EditorialTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.api = create_app().test_client()

    def post(self, action, body, status=200):
        r = self.api.post("/api/editor/" + action, json=body)
        self.assertEqual(r.status_code, status, r.json if r.is_json else r.status)
        return r

    def test_adapt(self):
        plan = [dict(n=i, lane=1, cast=[1], cause=i-1, turn=False,
                     tension=2, plant=[], resolve=[]) for i in range(1, 8)]
        data = dict(plan=plan, previous=["前情"] * 6, brief="描寫人造衛星")
        row = dict(n=7, title="天線", text="新。" * 60, beat="轉向")
        plan[0]["text"] = "不應傳送"
        with patch.object(ed.engine, "request_json", return_value={"chapters": [row]}) as call:
            self.assertEqual(self.post("adapt", data).json["data"], [row])
            self.assertNotIn("不應傳送", str(call.call_args))
            self.assertEqual(call.call_args.args[1]["start"], 7)
        with patch.object(ed.engine, "request_json", return_value={"chapters": []}) as call:
            self.post("adapt", data, 502)
            self.assertEqual(call.call_count, 2)
        plan[0]["cause"] = 1
        self.post("adapt", data, 400)

    def test_formats(self):
        chapters = [dict(text="一 < 二 & 三\n\n保留空行", title="章一 & 渡口"),
                    dict(text="下一章", title="章二")]
        for fmt in ["epub", "docx"]:
            r = self.post("export", dict(format=fmt, title="書名", chapters=chapters))
            with zipfile.ZipFile(io.BytesIO(r.data)) as f:
                self.assertIsNone(f.testzip())
                for item in f.namelist():
                    if item.endswith(("xml", "opf", "rels")):
                        ET.fromstring(f.read(item))
                if fmt == "epub":
                    first = f.infolist()[0]
                    self.assertEqual((first.filename, first.compress_type), ("mimetype", 0))
                    self.assertEqual(f.read("mimetype"), b"application/epub+zip")
                    nav = ET.fromstring(f.read("book/nav.xhtml"))
                    self.assertEqual(len(nav.findall(".//{*}a")), 2)
                    doc = ET.fromstring(f.read("book/c1.xhtml"))
                    self.assertEqual([p.text for p in doc.findall(".//{*}p")], ["一 < 二 & 三", None, "保留空行"])
                else:
                    doc = ET.fromstring(f.read("word/document.xml"))
                    self.assertEqual(len(doc.findall(".//{*}pStyle")), 2)
                    self.assertIn("一 < 二 & 三", "".join(doc.itertext()))

    def test_unknown_formats_and_bad_xml(self):
        for fmt, text in [("pdf", "文"), ("epub", "\x01"), ("docx", " ")]:
            self.post("export", dict(format=fmt, title="書", chapters=[dict(text=text, title="一")]), 400)

    def test_paragraph_repetition(self):
        a = "那個失去名字的孩子仍在我的懷裡，手指扣住我襯衣的領口。"
        found = ed.repetition([dict(text=a), dict(text=a.replace("孩子", "小孩")), dict(text="沒有重複")])
        self.assertEqual([(x["chapter"], x["related"]) for x in found], [(2, 1)])

    @patch.object(ed.engine.Config, "LLM_API_KEY", "offline")
    def test_grounded_payoffs(self):
        data = dict(chapters=[dict(text="有人拾起了斷繩。", candidates=[
            dict(label="繩子", seed="誰剪斷的？", quote="斷繩")])])
        row = dict(beat="找到繩子", pace="停滯", reason="未知何人剪斷", tension=2, arcs=[],
                   payoffs=[dict(label="繩子", verdict="未成立", why="未說明原因")])
        with patch.object(ed.engine, "request_json", side_effect=[
            dict(chapters=[dict(row, payoffs=[])]), dict(chapters=[row])
        ]) as model:
            self.assertEqual(self.post("read", data).json["data"], [row])
            self.assertEqual(model.call_count, 2)
            data["chapters"][0]["text"] = "無證據"
            self.post("read", data, 400)

    @patch.object(ed.engine.Config, "LLM_API_KEY", "offline")
    def test_protected_spans(self):
        data = dict(text="保留原句\n\n雨勢很大", instruction="縮句", anchors=["保留原句"])
        with patch.object(ed.engine, "request_json", return_value=dict(
            changes=[dict(index=0, after="不能替換", why="誤改")])):
            self.post("revise", data, 502)
        with patch.object(ed.engine, "request_json", return_value=dict(
            changes=[dict(index=2, after="雨急。", why="縮句")])):
            r = self.post("revise", data).json["data"]
            self.assertEqual(r["draft"], "保留原句\n\n雨急。")
            self.assertEqual(r["changes"][0]["before"], "雨勢很大")

    @patch.object(ed.engine.Config, "LLM_API_KEY", "offline")
    def test_structure_chapter_bounds(self):
        row = dict(beat="船離岸", tension=3, pace="推進", arcs=[])
        data = dict(chapters=[dict(title="一", text="船離岸", report=row)])
        with patch.object(ed.engine, "request_json", return_value=dict(
            summary="離岸", turns=[dict(chapter=2, why="錯誤章號")], issues=[], characters=[])):
            self.post("structure", data, 502)
