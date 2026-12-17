# -*- coding: utf-8 -*-
"""AISエージェント（試作）改良第2版の自動テスト。

ネットワークも実サーバーも使わない。芯（思考推論エンジン）・知識の
引き・受け皿の生成・追加連装は、差し替えの見本で置き換える。
教科書群の検索だけは実ファイル（ハルカ教科書群）で確かめる。
"""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from ais_agent import (AisAgent, ReasoningCore, LocalCapsuleSearch,
                       TextbookSearch, heuristic_titles)  # noqa: E402


CAP_FOUND = {
    "status": "found", "kind": "capsule", "window": "local",
    "title": "富士山",
    "excerpt": "富士山は日本の最高峰で、高さは3,776メートルである。",
    "citation": "出典: 記事「富士山」／Zカプセル日本語版（jawiki）"
                "／DOI 10.5281/zenodo.00000000",
}
CAP_NOT_FOUND = {"status": "not_found", "kind": "capsule",
                 "diagnosis": "知識の不足（見本）"}
TB_NOT_FOUND = {"status": "not_found", "kind": "textbook",
                "diagnosis": "知識の不足（見本）"}
TB_FOUND = {
    "status": "found", "kind": "textbook",
    "title": "理科「水の循環」",
    "excerpt": "水の循環とは、海や陸の水が蒸発して雲になり、雨として降るめぐりです。",
    "citation": "出典: 教科書『理科』「水の循環」章／AIS独自編集の教科書群"
                "（ハルカ教科書群）",
}


class FakeSearch:
    def __init__(self, result):
        self.result = result
        self.questions = []

    def search(self, question):
        self.questions.append(question)
        return dict(self.result)


class FakeReasonResult:
    def __init__(self, conclusion=None, unknown=False):
        self._d = {"conclusion": conclusion, "unknown": unknown,
                   "incomplete": False, "steps": [{}], "premises": [{}],
                   "elapsed_ms": 123, "fleet": {"vcpu": {"cores": 6}}}

    def to_dict(self):
        return dict(self._d)


class FakeReasonEngine:
    """reason を持つ見本。渡された前提と出典を覚える。"""

    def __init__(self, conclusion="富士山の高さは3,776メートルです。",
                 unknown=False):
        self.conclusion = conclusion
        self.unknown = unknown
        self.calls = []

    def reason(self, question, premises=None, citation=None,
               stage_providers=None):
        self.calls.append({"question": question, "premises": premises,
                           "citation": citation,
                           "stage_providers": stage_providers})
        return FakeReasonResult(self.conclusion, self.unknown)


class FakeChatEngine:
    """chat の見本（受け皿・追加連装用）。"""

    def __init__(self, ok=True, answer="受け皿の答えです。"):
        self._ok = ok
        self._answer = answer
        self.calls = []

    def chat(self, messages):
        self.calls.append(messages)
        if not self._ok:
            return {"ok": False, "error": "全滅の見本", "attempts": []}
        return {"ok": True, "answer": self._answer, "route": "fake",
                "provider_name": "見本経路", "model": "fake-model",
                "attempts": [{"route": "fake", "status": "ok", "detail": ""}]}


def make_agent(tmp, **kw):
    kw.setdefault("log_path", os.path.join(tmp, "history.jsonl"))
    return AisAgent(**kw)


class TestAgentFlow(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def _lines(self, agent):
        with open(agent.log_path, encoding="utf-8") as f:
            return f.read().strip().splitlines()

    def test_capsule_found_via_reasoning_core(self):
        core_engine = FakeReasonEngine()
        agent = make_agent(
            self.tmp.name,
            core=ReasoningCore(engine=core_engine),
            capsule_search=FakeSearch(CAP_FOUND),
            textbook_search=FakeSearch(TB_NOT_FOUND),
            fallback_engine=FakeChatEngine())
        rec = agent.ask("富士山の高さは？")
        self.assertTrue(rec["ok"])
        self.assertEqual(rec["mode"], "offline")
        self.assertEqual(rec["route"], "reasoning-local")
        # 芯へ前提（材料）と出典が渡っている
        call = core_engine.calls[0]
        self.assertEqual(len(call["premises"]), 1)
        self.assertIn("富士山", call["premises"][0])
        self.assertEqual(call["citation"], CAP_FOUND["citation"])
        # 全段が手元の土台に振り分けられている
        self.assertTrue(
            all(v == "local" for v in call["stage_providers"].values()))
        # 引用が答えに添い、点検を通っている
        self.assertIn("出典:", rec["answer"])
        self.assertGreaterEqual(rec["check"]["with_source"], 1)
        self.assertEqual(rec["knowledge"]["kind"], "capsule")
        self.assertEqual(rec["reasoning"]["vcpu"], True)
        lines = self._lines(agent)
        self.assertEqual(len(lines), 1)
        self.assertEqual(json.loads(lines[0])["form"], rec["form"])

    def test_textbook_found_when_capsule_missed(self):
        core_engine = FakeReasonEngine(
            conclusion="水の循環は、蒸発と降水のめぐりです。")
        agent = make_agent(
            self.tmp.name,
            core=ReasoningCore(engine=core_engine),
            capsule_search=FakeSearch(CAP_NOT_FOUND),
            textbook_search=FakeSearch(TB_FOUND),
            fallback_engine=FakeChatEngine())
        rec = agent.ask("水の循環について教えて")
        self.assertTrue(rec["ok"])
        self.assertEqual(rec["knowledge"]["kind"], "textbook")
        self.assertIn("教科書", core_engine.calls[0]["citation"])

    def test_core_unknown_falls_back_to_local_chat(self):
        core_engine = FakeReasonEngine(unknown=True)
        fallback = FakeChatEngine(answer="富士山は日本で一番高い山です。")
        agent = make_agent(
            self.tmp.name,
            core=ReasoningCore(engine=core_engine),
            capsule_search=FakeSearch(CAP_FOUND),
            textbook_search=FakeSearch(TB_NOT_FOUND),
            fallback_engine=fallback)
        rec = agent.ask("富士山の高さは？")
        self.assertTrue(rec["ok"])
        self.assertEqual(rec["route"], "local")
        self.assertEqual(rec["mode"], "offline")
        # 受け皿にも材料が渡っている
        self.assertIn("参考資料", fallback.calls[0][-1]["content"])

    def test_all_down_offline_records_failure(self):
        agent = make_agent(
            self.tmp.name,
            core=ReasoningCore(engine=FakeReasonEngine(unknown=True)),
            capsule_search=FakeSearch(CAP_NOT_FOUND),
            textbook_search=FakeSearch(TB_NOT_FOUND),
            fallback_engine=FakeChatEngine(ok=False))
        rec = agent.ask("何も引けない問い")
        self.assertFalse(rec["ok"])
        lines = self._lines(agent)
        self.assertEqual(len(lines), 1)
        self.assertFalse(json.loads(lines[0])["ok"])

    def test_online_addon_only_when_enabled(self):
        online_engine = FakeChatEngine(answer="追加連装の答えです。")
        agent = make_agent(
            self.tmp.name,
            core=ReasoningCore(engine=FakeReasonEngine(unknown=True)),
            capsule_search=FakeSearch(CAP_NOT_FOUND),
            textbook_search=FakeSearch(TB_NOT_FOUND),
            fallback_engine=FakeChatEngine(ok=False),
            online_engine=online_engine, online=True)
        rec = agent.ask("富士山の高さは？")
        self.assertTrue(rec["ok"])
        self.assertEqual(rec["mode"], "online_addon")


class TestKnowledgeSearch(unittest.TestCase):
    def test_heuristic_titles(self):
        cands = heuristic_titles("富士山の高さは？")
        self.assertIn("富士山", cands)
        cands2 = heuristic_titles("水の循環について教えてください")
        self.assertIn("水の循環", cands2)

    def test_local_capsule_search_with_fake_window(self):
        class FakeWindow:
            def lookup(self, title):
                if title == "富士山":
                    return {"status": "found",
                            "source": {"article_title": "富士山",
                                       "database": "Zカプセル日本語版（jawiki）",
                                       "doi": "10.5281/zenodo.00000000"},
                            "excerpt": "富士山は日本の最高峰である。"}
                return {"status": "not_found", "title_candidates": []}

        search = LocalCapsuleSearch(title_provider=None, window=FakeWindow())
        res = search.search("富士山の高さは？")
        self.assertEqual(res["status"], "found")
        self.assertEqual(res["window"], "local")
        self.assertIn("出典:", res["citation"])
        res2 = search.search("存在しない題名XYZについて")
        self.assertEqual(res2["status"], "not_found")
        self.assertIn("知識の不足", res2["diagnosis"])

    def test_textbook_search_real_file(self):
        search = TextbookSearch()
        res = search.search("水の循環について教えてください")
        self.assertEqual(res["status"], "found")
        self.assertEqual(res["kind"], "textbook")
        self.assertIn("水の循環", res["title"])
        self.assertIn("出典:", res["citation"])


if __name__ == "__main__":
    unittest.main()
