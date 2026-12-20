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
                       TextbookSearch, PointsSearch, heuristic_titles,
                       looks_factual, looks_numeric, numeric_reason,
                       ungrounded_numbers,
                       material_overlap, clean_stage_leaks)  # noqa: E402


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
POINTS_NOT_FOUND = {"status": "not_found", "kind": "points",
                    "diagnosis": "知識の不足（見本）"}
POINTS_FOUND = {
    "status": "found", "kind": "points", "window": "local",
    "title": "光合成",
    "excerpt": "光合成は、植物が光のエネルギーで二酸化炭素と水から養分を作る働きです。",
    "citation": "出典: 記事「光合成」／Zカプセル日本語版（jawiki）"
                "／DOI 10.5281/zenodo.00000000",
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
    kw.setdefault("points_search", FakeSearch(POINTS_NOT_FOUND))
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
        rec = agent.ask("あいさつの文を考えてください")
        self.assertTrue(rec["ok"])
        self.assertEqual(rec["mode"], "online_addon")
        self.assertEqual(rec["outcome"], "general")

    def test_points_found_when_capsule_missed(self):
        core_engine = FakeReasonEngine(
            conclusion="光合成は植物が養分を作る働きです。")
        agent = make_agent(
            self.tmp.name,
            core=ReasoningCore(engine=core_engine),
            capsule_search=FakeSearch(CAP_NOT_FOUND),
            points_search=FakeSearch(POINTS_FOUND),
            textbook_search=FakeSearch(TB_NOT_FOUND),
            fallback_engine=FakeChatEngine())
        rec = agent.ask("光合成について教えて")
        self.assertTrue(rec["ok"])
        self.assertEqual(rec["knowledge"]["kind"], "points")
        self.assertEqual(rec["outcome"], "answered")


class TestGuard(unittest.TestCase):
    """守り（第4版）：材料の無い事実は答えず、数値は材料で照合する。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_factual_no_knowledge_returns_unknown(self):
        core_engine = FakeReasonEngine()
        fallback = FakeChatEngine(answer="いい加減な答えです。")
        agent = make_agent(
            self.tmp.name,
            core=ReasoningCore(engine=core_engine),
            capsule_search=FakeSearch(CAP_NOT_FOUND),
            textbook_search=FakeSearch(TB_NOT_FOUND),
            fallback_engine=fallback)
        rec = agent.ask("エベレストの高さは何メートルですか？")
        self.assertTrue(rec["ok"])
        self.assertEqual(rec["outcome"], "unknown")
        self.assertIn("分かりません", rec["answer"])
        # 生成その物が呼ばれていない（守りで止めている）
        self.assertEqual(core_engine.calls, [])
        self.assertEqual(fallback.calls, [])

    def test_factual_online_no_material_still_unknown(self):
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
        self.assertEqual(rec["outcome"], "unknown")

    def test_ungrounded_number_replaced_by_material(self):
        core_engine = FakeReasonEngine(
            conclusion="富士山の高さは約3,000メートルです。")
        agent = make_agent(
            self.tmp.name,
            core=ReasoningCore(engine=core_engine),
            capsule_search=FakeSearch(CAP_FOUND),
            textbook_search=FakeSearch(TB_NOT_FOUND),
            fallback_engine=FakeChatEngine())
        rec = agent.ask("富士山の高さは？")
        self.assertTrue(rec["ok"])
        self.assertEqual(rec["outcome"], "unverified")
        self.assertEqual(rec["guard"]["ungrounded_numbers"], [3000.0])
        self.assertNotIn("3,000", rec["answer"])
        self.assertIn("日本の最高峰", rec["answer"])  # 材料が示される
        self.assertIn("出典:", rec["answer"])

    def test_grounded_rounding_accepted(self):
        cap = dict(CAP_FOUND)
        cap["excerpt"] = "富士山の標高は3775.56メートルである。"
        core_engine = FakeReasonEngine(
            conclusion="富士山の標高は3,776メートルです。")
        agent = make_agent(
            self.tmp.name,
            core=ReasoningCore(engine=core_engine),
            capsule_search=FakeSearch(cap),
            textbook_search=FakeSearch(TB_NOT_FOUND),
            fallback_engine=FakeChatEngine())
        rec = agent.ask("富士山の高さは？")
        self.assertTrue(rec["ok"])
        self.assertEqual(rec["outcome"], "answered")
        self.assertTrue(rec["guard"]["grounded"])

    def test_private_fact_not_answered_from_public_material(self):
        core_engine = FakeReasonEngine()
        agent = make_agent(
            self.tmp.name,
            core=ReasoningCore(engine=core_engine),
            capsule_search=FakeSearch(CAP_FOUND),  # 一般論の記事は引ける形
            textbook_search=FakeSearch(TB_NOT_FOUND),
            fallback_engine=FakeChatEngine())
        rec = agent.ask("私の飼い猫タマの体重は何キロですか？")
        self.assertTrue(rec["ok"])
        self.assertEqual(rec["outcome"], "unknown")
        self.assertEqual(core_engine.calls, [])

    def test_nonfactual_no_knowledge_general_answer(self):
        fallback = FakeChatEngine(answer="まず書き出しを考えます。")
        agent = make_agent(
            self.tmp.name,
            core=ReasoningCore(engine=FakeReasonEngine(unknown=True)),
            capsule_search=FakeSearch(CAP_NOT_FOUND),
            textbook_search=FakeSearch(TB_NOT_FOUND),
            fallback_engine=fallback)
        rec = agent.ask("作文の書き方を教えてください")
        self.assertTrue(rec["ok"])
        self.assertEqual(rec["outcome"], "general")
        self.assertFalse(rec["guard"]["grounded"])
        self.assertIn("一般的", rec["answer"])

    def test_looks_factual(self):
        self.assertTrue(looks_factual("富士山の高さは？"))
        self.assertTrue(looks_factual("東京の人口は何人ですか"))
        self.assertFalse(looks_factual("作文の書き方を教えてください"))
        self.assertFalse(looks_factual("何も引けない問い"))

    def test_ungrounded_numbers(self):
        ung = ungrounded_numbers(
            "富士山の高さは約3,000メートルです",
            "富士山は日本の最高峰で、高さは3,776メートルである。")
        self.assertEqual(ung, [3000.0])
        ung2 = ungrounded_numbers(
            "標高は3,776メートルです", "標高は3775.56メートルである。")
        self.assertEqual(ung2, [])


class TestNumericGuardV10(unittest.TestCase):
    """数値の守り（第10版）：数値を求める型は、材料が無ければ生成前に止める。

    融合実験の記録で確定した失敗（資料が無いのに生没年などの数字を
    作って答えた）への、プログラム側の対策。学習だけに賭けない
    二重の守りの、こちら側。
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_looks_numeric_detection(self):
        # 事実判定をすり抜けていた聞き方を拾う
        self.assertFalse(looks_factual("日蓮の生没年を教えてください"))
        self.assertTrue(looks_numeric("日蓮の生没年を教えてください"))
        self.assertIn("生没年", numeric_reason("日蓮の生没年を教えてください"))
        self.assertFalse(looks_factual("その本は何ページありますか"))
        self.assertTrue(looks_numeric("その本は何ページありますか"))
        # 従来から拾えていた型も、理由つきで拾う
        self.assertTrue(looks_numeric("富士山の高さは？"))
        self.assertTrue(looks_numeric("東京の人口は何人ですか"))
        self.assertTrue(looks_numeric("日蓮が生まれたのは西暦何年ですか"))
        # 数値を求めない質問は拾わない
        self.assertFalse(looks_numeric("作文の書き方を教えてください"))
        self.assertIsNone(numeric_reason("作文の書き方を教えてください"))
        self.assertFalse(looks_numeric("空が青く見える理由を説明してください"))

    def test_numeric_no_material_blocked_before_generation(self):
        core_engine = FakeReasonEngine(
            conclusion="日蓮は1222年に生まれ、1282年に亡くなりました。")
        fallback = FakeChatEngine(
            answer="日蓮は1222年に生まれ、1282年に亡くなりました。")
        agent = make_agent(
            self.tmp.name,
            core=ReasoningCore(engine=core_engine),
            capsule_search=FakeSearch(CAP_NOT_FOUND),
            textbook_search=FakeSearch(TB_NOT_FOUND),
            fallback_engine=fallback)
        rec = agent.ask("日蓮の生没年を教えてください")
        self.assertTrue(rec["ok"])
        self.assertEqual(rec["outcome"], "unknown")
        self.assertIn("分かりません", rec["answer"])
        self.assertNotIn("1222", rec["answer"])
        # 生成その物が呼ばれていない（生成の前で止めている）
        self.assertEqual(core_engine.calls, [])
        self.assertEqual(fallback.calls, [])
        # 止めた理由が記録に残る
        self.assertTrue(rec["guard"]["numeric"])
        self.assertIn("生没年", rec["guard"]["numeric_reason"])

    def test_numeric_online_no_material_still_unknown(self):
        online_engine = FakeChatEngine(
            answer="日蓮は1222年に生まれ、1282年に亡くなりました。")
        agent = make_agent(
            self.tmp.name,
            core=ReasoningCore(engine=FakeReasonEngine(unknown=True)),
            capsule_search=FakeSearch(CAP_NOT_FOUND),
            textbook_search=FakeSearch(TB_NOT_FOUND),
            fallback_engine=FakeChatEngine(ok=False),
            online_engine=online_engine, online=True)
        rec = agent.ask("日蓮の生没年を教えてください")
        self.assertTrue(rec["ok"])
        self.assertEqual(rec["outcome"], "unknown")
        self.assertNotIn("1222", rec["answer"])
        # 追加連装の「答えの生成」は呼ばれていない。呼ばれるのは
        # 材料引きのためのタイトル候補生成だけ（材料を探す動きは
        # 守りの内側で、答えを作る動きとは別）。
        for call in online_engine.calls:
            self.assertIn("記事タイトルの候補", call[-1]["content"])

    def test_numeric_with_material_answers_normally(self):
        core_engine = FakeReasonEngine(
            conclusion="富士山の高さは3,776メートルです。")
        agent = make_agent(
            self.tmp.name,
            core=ReasoningCore(engine=core_engine),
            capsule_search=FakeSearch(CAP_FOUND),
            textbook_search=FakeSearch(TB_NOT_FOUND),
            fallback_engine=FakeChatEngine())
        rec = agent.ask("富士山の高さは何メートルですか")
        self.assertTrue(rec["ok"])
        self.assertEqual(rec["outcome"], "answered")
        self.assertTrue(rec["guard"]["grounded"])
        self.assertTrue(rec["guard"]["numeric"])
        self.assertIn("3,776", rec["answer"])

    def test_numeric_with_material_ungrounded_still_replaced(self):
        core_engine = FakeReasonEngine(
            conclusion="富士山の高さは約3,000メートルです。")
        agent = make_agent(
            self.tmp.name,
            core=ReasoningCore(engine=core_engine),
            capsule_search=FakeSearch(CAP_FOUND),
            textbook_search=FakeSearch(TB_NOT_FOUND),
            fallback_engine=FakeChatEngine())
        rec = agent.ask("富士山の高さは何メートルですか")
        self.assertTrue(rec["ok"])
        self.assertEqual(rec["outcome"], "unverified")
        self.assertEqual(rec["guard"]["ungrounded_numbers"], [3000.0])
        self.assertNotIn("3,000", rec["answer"])

    def test_non_numeric_general_unaffected(self):
        fallback = FakeChatEngine(answer="まず書き出しを考えます。")
        agent = make_agent(
            self.tmp.name,
            core=ReasoningCore(engine=FakeReasonEngine(unknown=True)),
            capsule_search=FakeSearch(CAP_NOT_FOUND),
            textbook_search=FakeSearch(TB_NOT_FOUND),
            fallback_engine=fallback)
        rec = agent.ask("作文の書き方を教えてください")
        self.assertTrue(rec["ok"])
        self.assertEqual(rec["outcome"], "general")
        self.assertFalse(rec["guard"]["numeric"])
        self.assertIsNone(rec["guard"]["numeric_reason"])


class TestGroundingV5(unittest.TestCase):
    """第5版の強化：内容照合／材料提示の受け皿／内部名の除去／次の一手。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_unrelated_answer_replaced_by_material(self):
        core_engine = FakeReasonEngine(
            conclusion="料理の基本は、新鮮な食材を選ぶ事と、"
                       "火加減を丁寧に見る事です。")
        agent = make_agent(
            self.tmp.name,
            core=ReasoningCore(engine=core_engine),
            capsule_search=FakeSearch(CAP_FOUND),
            textbook_search=FakeSearch(TB_NOT_FOUND),
            fallback_engine=FakeChatEngine())
        rec = agent.ask("富士山の高さは？")
        self.assertTrue(rec["ok"])
        self.assertEqual(rec["outcome"], "unverified")
        self.assertEqual(rec["guard"]["content_overlap"], 0)
        self.assertNotIn("食材", rec["answer"])
        self.assertIn("日本の最高峰", rec["answer"])  # 材料が示される
        self.assertIn("出典:", rec["answer"])

    def test_material_only_when_generation_down(self):
        agent = make_agent(
            self.tmp.name,
            core=ReasoningCore(engine=FakeReasonEngine(unknown=True)),
            capsule_search=FakeSearch(CAP_FOUND),
            textbook_search=FakeSearch(TB_NOT_FOUND),
            fallback_engine=FakeChatEngine(ok=False))
        rec = agent.ask("富士山の高さは？")
        self.assertTrue(rec["ok"])
        self.assertEqual(rec["outcome"], "material_only")
        self.assertEqual(rec["route"], "material-only")
        self.assertIn("日本の最高峰", rec["answer"])
        self.assertIn("出典:", rec["answer"])
        self.assertTrue(rec["guard"]["grounded"])

    def test_stage_leak_removed_from_conclusion(self):
        core_engine = FakeReasonEngine(
            conclusion="【五蘊】富士山の高さは3,776メートルです。")
        agent = make_agent(
            self.tmp.name,
            core=ReasoningCore(engine=core_engine),
            capsule_search=FakeSearch(CAP_FOUND),
            textbook_search=FakeSearch(TB_NOT_FOUND),
            fallback_engine=FakeChatEngine())
        rec = agent.ask("富士山の高さは？")
        self.assertTrue(rec["ok"])
        self.assertEqual(rec["outcome"], "answered")
        self.assertNotIn("【五蘊】", rec["answer"])
        self.assertEqual(rec["guard"]["stage_leaks_removed"], 1)

    def test_unknown_answer_has_next_step_hint(self):
        agent = make_agent(
            self.tmp.name,
            core=ReasoningCore(engine=FakeReasonEngine()),
            capsule_search=FakeSearch(CAP_NOT_FOUND),
            textbook_search=FakeSearch(TB_NOT_FOUND),
            fallback_engine=FakeChatEngine())
        rec = agent.ask("エベレストの高さは何メートルですか？")
        self.assertEqual(rec["outcome"], "unknown")
        self.assertIn("回線のある場所では", rec["answer"])

    def test_material_overlap_and_clean_units(self):
        self.assertGreater(
            material_overlap("富士山の高さは3,776メートルです",
                             CAP_FOUND["excerpt"]), 0)
        self.assertEqual(
            material_overlap("料理の基本は新鮮な食材を選ぶ事です",
                             CAP_FOUND["excerpt"]), 0)
        cleaned, n = clean_stage_leaks("【蔵】\n富士山は日本の最高峰です")
        self.assertEqual(cleaned, "富士山は日本の最高峰です")
        self.assertEqual(n, 1)
        # 本文中の思想の語は見出し形でなければ触らない
        cleaned2, n2 = clean_stage_leaks("三諦の考え方では、空と仮と中を見る")
        self.assertEqual(cleaned2, "三諦の考え方では、空と仮と中を見る")
        self.assertEqual(n2, 0)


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

    def test_capsule_harvest_relevance_gate(self):
        class HarvestWindow:
            def lookup(self, title):
                if title == "ダンベル何キロ持てる？":
                    return {"status": "found",
                            "source": {"article_title": "ダンベル何キロ持てる？",
                                       "database": "Zカプセル日本語版（jawiki）",
                                       "doi": "10.5281/zenodo.00000000"},
                            "excerpt": "漫画の記事です。"}
                if title == "水循環":
                    return {"status": "found",
                            "source": {"article_title": "水循環",
                                       "database": "Zカプセル日本語版（jawiki）",
                                       "doi": "10.5281/zenodo.00000000"},
                            "excerpt": "水循環の記事です。"}
                if title in ("私の飼い猫タマの体重は何キロ", "飼い猫タマ", "体重"):
                    return {"status": "not_found",
                            "title_candidates": ["ダンベル何キロ持てる？"]}
                if title in ("水の循環", "循環"):
                    return {"status": "not_found",
                            "title_candidates": ["水循環"]}
                return {"status": "not_found", "title_candidates": []}

        search = LocalCapsuleSearch(title_provider=None, window=HarvestWindow())
        # 疑問の量り言葉で部分一致した無関係な記事は、材料にしない
        res = search.search("私の飼い猫タマの体重は何キロですか？")
        self.assertEqual(res["status"], "not_found")
        self.assertIn("知識の不足", res["diagnosis"])
        # 主題と重なる候補は、部分一致でも材料にする
        res2 = search.search("水の循環について教えてください")
        self.assertEqual(res2["status"], "found")
        self.assertEqual(res2["title"], "水循環")

    def test_textbook_search_real_file(self):
        search = TextbookSearch()
        res = search.search("水の循環について教えてください")
        self.assertEqual(res["status"], "found")
        self.assertEqual(res["kind"], "textbook")
        self.assertIn("水の循環", res["title"])
        self.assertIn("出典:", res["citation"])

    def test_textbook_head_gate_rejects_unrelated_chapter(self):
        # 題と重ならない章は、本文の共通語だけで当たっても材料にしない
        chapters = [{
            "bookTitle": "理科", "chapterTitle": "プレートテクトニクス",
            "text": "地球の表面はプレートで構成され、高さや深さの"
                    "メートル単位の話とは関係なく動いている。",
        }, {
            "bookTitle": "理科", "chapterTitle": "山の高さ",
            "text": "山の高さは標高で表し、メートルで測ります。",
        }]
        with tempfile.NamedTemporaryFile(
                "w", suffix=".json", delete=False,
                encoding="utf-8") as f:
            json.dump(chapters, f, ensure_ascii=False)
            path = f.name
        try:
            search = TextbookSearch(path=path)
            res = search.search("エベレストの高さは何メートルですか？")
            # 「プレートテクトニクス」章は題が重ならず、当たりにしない。
            # 「山の高さ」章は題が重なるので当たり得るが、無関係な章が
            # 選ばれていない事を確かめる
            if res["status"] == "found":
                self.assertIn("山の高さ", res["title"])
            res2 = search.search("プレートの動きについて教えてください")
            self.assertEqual(res2["status"], "found")
            self.assertIn("プレートテクトニクス", res2["title"])
        finally:
            os.unlink(path)

    def test_points_search_real_file(self):
        search = PointsSearch()
        res = search.search("富士山の高さは？")
        self.assertEqual(res["status"], "found")
        self.assertEqual(res["kind"], "points")
        self.assertEqual(res["title"], "富士山")
        self.assertIn("3775.56", res["excerpt"])
        self.assertIn("出典:", res["citation"])
        res2 = search.search("存在しない題名XYZについて")
        self.assertEqual(res2["status"], "not_found")


class TestEngineKindV6(unittest.TestCase):
    """改良第6版：追加連装の連装先の切り替え（仮想大規模モデル）。"""

    def _agent(self, **kw):
        kw.setdefault("log_path",
                      os.path.join(tempfile.mkdtemp(), "h.jsonl"))
        return AisAgent(core=ReasoningCore(engine=FakeReasonEngine()),
                        fallback_engine=FakeChatEngine(), **kw)

    def test_default_engine_is_vlm(self):
        import ais_agent
        if ais_agent.VirtualLargeEngine is None:
            self.skipTest("仮想大規模モデルが読み込めない環境")
        agent = self._agent()
        self.assertEqual(agent.engine_kind, "vlm")
        eng = agent._api_engine()
        self.assertIsInstance(eng, ais_agent.VirtualLargeEngine)
        # タイトル候補用は逐次方式のアダプタになる
        title_eng = agent._api_title_engine()
        self.assertIsInstance(title_eng, ais_agent.VirtualLargeEngine)
        self.assertEqual(title_eng.mode, "sequential")
        self.assertFalse(title_eng.vlm.field_routing)

    def test_legacy_engine_kind(self):
        from kuutaru_megacloud.conversation import ConversationEngine
        agent = self._agent(engine_kind="legacy")
        self.assertIsInstance(agent._api_engine(), ConversationEngine)
        self.assertIsInstance(agent._api_title_engine(),
                              ConversationEngine)

    def test_injected_online_engine_wins(self):
        fake = FakeChatEngine()
        agent = self._agent(online_engine=fake, online=True)
        self.assertIs(agent._api_engine(), fake)
        self.assertIs(agent._api_title_engine(), fake)

    def test_env_switch(self):
        import ais_agent
        old = os.environ.get("AIS_AGENT_ENGINE")
        try:
            os.environ["AIS_AGENT_ENGINE"] = "legacy"
            self.assertEqual(ais_agent.default_engine_kind(), "legacy")
            os.environ["AIS_AGENT_ENGINE"] = "vlm"
            self.assertEqual(ais_agent.default_engine_kind(), "vlm")
            os.environ["AIS_AGENT_ENGINE"] = "不明な値"
            self.assertEqual(ais_agent.default_engine_kind(), "vlm")
        finally:
            if old is None:
                os.environ.pop("AIS_AGENT_ENGINE", None)
            else:
                os.environ["AIS_AGENT_ENGINE"] = old


if __name__ == "__main__":
    unittest.main()
