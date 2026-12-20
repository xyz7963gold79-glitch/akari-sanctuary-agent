# -*- coding: utf-8 -*-
"""芯の内部の材料への主題の確認（v0.9.3）の自動テスト。

ネットワークも実サーバーも使わない。見本の検索器・エンジンで:

  - _knowledge_on_topic_strict: 題名か抜粋の冒頭に主題の語が
    ある材料だけを通す（汎用記事「日本」は湖の質問で落ち、
    記事「湖」は通る）。主題が定まらない質問では掛けない。
  - 芯（ReasoningCore）: 主題違いの材料は前提として渡らない。
  - ask の流れ: 種類が「その他（other）」になる聞き方でも、
    主題違いの材料は off_topic として記録され、芯へ渡らない
    （改良第11版の点検で残った湖の質問の誤答への対策）。
  - 引きの段階（_lookup_knowledge）: 事実の質問では、主題
    違いの材料で打ち切らず次の検索器を試す。
  - 分類名の言い換え（_CATEGORY_SYNONYMS）の拡充と、順位の
    強さ（_strength_found）が段の中で効く事。
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from ais_agent import (AisAgent, LocalCapsuleSearch, ReasoningCore,  # noqa: E402
                       _knowledge_on_topic_strict)
from test_ais_agent import (CAP_NOT_FOUND, TB_NOT_FOUND,  # noqa: E402
                            POINTS_NOT_FOUND, FakeSearch,
                            FakeReasonEngine, FakeChatEngine)

JAPAN = {
    "status": "found", "kind": "capsule", "window": "local",
    "title": "日本",
    "excerpt": "日本国（にほんこく）。東アジアの島国であり、北海道・"
               "本州・四国・九州の主要4島をはじめとする島嶼群から"
               "構成される。最高峰の富士山（3776メートル）をはじめ、"
               "3000メートルを超える高山は中部地方に集中する。",
    "citation": "出典: 記事「日本」／Zカプセル日本語版（jawiki）",
}

LAKE = {
    "status": "found", "kind": "capsule", "window": "local",
    "title": "湖",
    "excerpt": "湖（みずうみ）は、湖沼のうち比較的大きなもの。"
               "日本最大の湖は琵琶湖である。",
    "citation": "出典: 記事「湖」／Zカプセル日本語版（jawiki）",
}

LAKE_Q = "日本で一番大きい湖は何ですか？"


def make_agent(tmp, **kw):
    kw.setdefault("log_path", os.path.join(tmp, "history.jsonl"))
    kw.setdefault("points_search", FakeSearch(POINTS_NOT_FOUND))
    kw.setdefault("textbook_search", FakeSearch(TB_NOT_FOUND))
    return AisAgent(**kw)


class TestStrict(unittest.TestCase):
    def test_off_topic_generic_article_rejected(self):
        self.assertFalse(_knowledge_on_topic_strict(LAKE_Q, JAPAN))

    def test_on_topic_article_accepted(self):
        self.assertTrue(_knowledge_on_topic_strict(LAKE_Q, LAKE))

    def test_no_focus_no_gate(self):
        # 主題が定まらない質問では厳しい確認を掛けない
        self.assertTrue(_knowledge_on_topic_strict("はい", JAPAN))


class TestCorePremises(unittest.TestCase):
    def test_core_gets_no_premises_from_off_topic(self):
        eng = FakeReasonEngine()
        core = ReasoningCore(engine=eng)
        core.answer(LAKE_Q, JAPAN)
        self.assertEqual(len(eng.calls[0]["premises"]), 0)

    def test_core_gets_premises_from_on_topic(self):
        eng = FakeReasonEngine()
        core = ReasoningCore(engine=eng)
        core.answer(LAKE_Q, LAKE)
        self.assertEqual(len(eng.calls[0]["premises"]), 1)


class TestAskFlow(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_other_type_off_topic_not_fed_to_core(self):
        eng = FakeReasonEngine(unknown=True)
        agent = make_agent(
            self.tmp.name,
            core=ReasoningCore(engine=eng),
            capsule_search=FakeSearch(JAPAN),
            fallback_engine=FakeChatEngine(ok=False))
        rec = agent.ask(LAKE_Q)
        self.assertIsNotNone(rec["knowledge"]["off_topic"])
        self.assertEqual(rec["knowledge"]["off_topic"]["title"],
                         "日本")
        for call in eng.calls:
            self.assertEqual(len(call["premises"] or []), 0)

    def test_lookup_skips_off_topic_and_tries_next(self):
        # 事実の質問で、カプセルが主題違い・要点層が主題に合う
        # 場合、要点層の材料が採用される
        pts_found = {
            "status": "found", "kind": "points", "window": "local",
            "title": "富士山",
            "excerpt": "富士山は日本の最高峰で、標高は3,776"
                       "メートルである。",
            "citation": "出典: 記事「富士山」／要点層",
        }
        agent = make_agent(
            self.tmp.name,
            core=ReasoningCore(engine=FakeReasonEngine(unknown=True)),
            capsule_search=FakeSearch(JAPAN),
            points_search=FakeSearch(pts_found),
            fallback_engine=FakeChatEngine(ok=False))
        knowledge = agent._lookup_knowledge(
            "富士山の標高は何メートルですか？")
        # 「日本」は富士山の質問でも主題の確認（標高が冒頭に
        # 無い）で見送られ、要点層の富士山が返る
        self.assertEqual(knowledge.get("title"), "富士山")
        self.assertTrue(knowledge.get("skipped_off_topic"))


class TestCandidatesAndRank(unittest.TestCase):
    def test_category_synonyms_expanded(self):
        from ais_agent import _question_terms
        _, head, terms = _question_terms("日本で一番大きい川は？")
        self.assertEqual(head, "川")
        self.assertIn("河川", terms)

    def test_strength_prefers_title_match(self):
        s = LocalCapsuleSearch()
        strong = {"title": "湖", "excerpt": "湖は湖沼のうち大きなもの。"}
        weak = {"title": "日本の地理",
                "excerpt": "日本には多くの湖がある。地形の説明が続く。"}
        self.assertGreater(s._strength_found(LAKE_Q, strong),
                           s._strength_found(LAKE_Q, weak))


if __name__ == "__main__":
    unittest.main(verbosity=2)
