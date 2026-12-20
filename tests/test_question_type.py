# -*- coding: utf-8 -*-
"""質問の種類の判定と意見の答え方（改良第11版）の自動テスト。

ネットワークも実サーバーも使わない。芯・知識の引き・受け皿を
見本で置き換え、次を確かめる:

  - classify_question_type が 事実／意見／個人的な事／その他 を
    規則どおりに分ける（根拠つき）。
  - 意見の質問で生成が止まっても、関係の薄い記事の材料提示
    （material_only）にはならない。
  - 意見の質問で、引けた材料が主題違いなら材料として扱わず、
    意見を述べない（opinion_no_material）。
  - 意見の質問で、主題に合う材料があり生成が止まった時は、
    考える材料として示す（opinion_material）。
  - 意見の質問に生成で答えられた時は、意見である事が明示される。
  - 事実の質問で、主題違いの材料は材料として扱わない
    （主題の歯止め。事実の守りは従来どおり）。
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from ais_agent import (AisAgent, ReasoningCore,  # noqa: E402
                       classify_question_type)
from test_ais_agent import (CAP_FOUND, CAP_NOT_FOUND, TB_NOT_FOUND,  # noqa: E402
                            POINTS_NOT_FOUND, FakeSearch,
                            FakeReasonEngine, FakeChatEngine)

# 主題違いの材料（富士山の質問に対して関係の薄い記事）
OFF_TOPIC_FOUND = {
    "status": "found", "kind": "capsule", "window": "local",
    "title": "Goo Wikipedia記事検索",
    "excerpt": "Goo Wikipedia記事検索は、かつて存在した検索サービスで"
               "ある。2021年9月30日にサービスを終了した。",
    "citation": "出典: 記事「Goo Wikipedia記事検索」"
                "／Zカプセル日本語版（jawiki）",
}

OPINION_Q = ("世界カプセルを基盤DBにする設計について、"
             "あなたの意見を聞かせてください。")


def make_agent(tmp, **kw):
    kw.setdefault("log_path", os.path.join(tmp, "history.jsonl"))
    kw.setdefault("points_search", FakeSearch(POINTS_NOT_FOUND))
    kw.setdefault("textbook_search", FakeSearch(TB_NOT_FOUND))
    return AisAgent(**kw)


class TestClassify(unittest.TestCase):
    def test_opinion(self):
        self.assertEqual(
            classify_question_type(OPINION_Q)["type"], "opinion")
        self.assertEqual(
            classify_question_type("朝と夜ではどちらが良いと思いますか？")
            ["type"], "opinion")

    def test_fact(self):
        self.assertEqual(
            classify_question_type("富士山の標高は何メートルですか？")
            ["type"], "fact")

    def test_personal(self):
        self.assertEqual(
            classify_question_type("私の飼い猫の体重は何キロですか？")
            ["type"], "personal")

    def test_other(self):
        self.assertEqual(
            classify_question_type("作文の書き方を教えてください")
            ["type"], "other")
        # 「考えてください」は意見ではない
        self.assertEqual(
            classify_question_type("あいさつの文を考えてください")
            ["type"], "other")


class TestOpinionFlow(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_opinion_off_topic_material_not_presented(self):
        # 生成が全滅し、主題違いの材料だけが引けた意見の質問。
        # 従来は material_only でその記事が丸出しになっていた。
        agent = make_agent(
            self.tmp.name,
            core=ReasoningCore(engine=FakeReasonEngine(unknown=True)),
            capsule_search=FakeSearch(OFF_TOPIC_FOUND),
            fallback_engine=FakeChatEngine(ok=False))
        rec = agent.ask(OPINION_Q)
        self.assertTrue(rec["ok"])
        self.assertEqual(rec["outcome"], "opinion_no_material")
        self.assertNotIn("Goo", rec["answer"])
        self.assertEqual(rec["question_type"]["type"], "opinion")
        self.assertIsNotNone(rec["knowledge"]["off_topic"])

    def test_opinion_on_topic_material_shown_as_material(self):
        agent = make_agent(
            self.tmp.name,
            core=ReasoningCore(engine=FakeReasonEngine(unknown=True)),
            capsule_search=FakeSearch(CAP_FOUND),
            fallback_engine=FakeChatEngine(ok=False))
        rec = agent.ask("富士山について、あなたの意見を聞かせてください。")
        self.assertTrue(rec["ok"])
        self.assertEqual(rec["outcome"], "opinion_material")
        self.assertIn("考える材料として", rec["answer"])
        self.assertIn("出典:", rec["answer"])

    def test_opinion_generated_answer_labeled(self):
        agent = make_agent(
            self.tmp.name,
            core=ReasoningCore(engine=FakeReasonEngine(unknown=True)),
            capsule_search=FakeSearch(CAP_NOT_FOUND),
            fallback_engine=FakeChatEngine(
                ok=True, answer="静かな朝の散歩が良いと思います。"))
        rec = agent.ask("朝の散歩と夜の散歩では、どちらが体に良い"
                        "と思いますか？")
        self.assertTrue(rec["ok"])
        self.assertEqual(rec["outcome"], "general")
        self.assertIn("あかりの意見です", rec["answer"])

    def test_fact_off_topic_material_not_used(self):
        # 事実の質問でも、主題違いの材料は根拠にしない
        agent = make_agent(
            self.tmp.name,
            core=ReasoningCore(engine=FakeReasonEngine()),
            capsule_search=FakeSearch(OFF_TOPIC_FOUND),
            fallback_engine=FakeChatEngine())
        rec = agent.ask("富士山の標高は何メートルですか？")
        self.assertEqual(rec["outcome"], "unknown")
        self.assertIsNotNone(rec["knowledge"]["off_topic"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
