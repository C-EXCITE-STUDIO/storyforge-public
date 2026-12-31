import json
import unittest

from audit_transfer import audit
from compare_drafts import evaluate, summarize


class ComparisonTest(unittest.TestCase):
    def test_custom_order(self):
        book = [dict(title="01 開場", line="乙", text="阿青"),
                dict(title="02 開場", line="甲", text="結果")]
        result = audit(book, {"lanes": {"甲": ["大熊"], "乙": ["阿青"]}, "first": {"結果": 1}})
        self.assertEqual(result["missing"], [2])
        self.assertEqual(result["repeated"], [[1, 2]])
        self.assertEqual(result["timing"][0]["observed"], 2)

    def test_order_and_evidence(self):
        chapters = [dict(text="不需送出"), dict(original="五個字原稿", text="五個字試修")]
        calls = []

        def ask(prompt, body):
            values = json.loads(body)
            calls.append(values)
            return json.dumps(dict(A=[4] * 4, B=[3] * 4, qa=values["A"], qb=values["B"],
                                   pick="A", why="第一段"))

        rows = evaluate(ask, chapters)
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0]["A"], calls[1]["B"])
        self.assertEqual(summarize(rows)["stable"], 0)
        self.assertEqual(summarize(rows)["original"], [3.5] * 4)
        with self.assertRaises(ValueError):
            summarize(rows[:1])

    def test_missing_quote(self):
        row = dict(A=[4] * 4, B=[4] * 4, qa="這句不存在", qb="五個字試修", pick="平", why="一致")
        with self.assertRaises(ValueError):
            evaluate(lambda *_: json.dumps(row), [dict(original="五個字原稿", text="五個字試修")])
