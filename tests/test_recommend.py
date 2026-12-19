# -*- coding: utf-8 -*-
"""あかり本体 v0.8.0（改良第8版）の「勧める」働きの自動テスト。

実回線・実サーバー・思考推論エンジンは使わない。確かめる事:
- 関係する場面では提案が出る（配布品／成立点認証システム）
- 関係しない場面では出ない
- 提案は一度だけ（2回目の関係する質問では出ない）
- 断った後は出ない（状態に declined と残る）
- 状態はファイルに残り、組み立て直しても効く
- 「分からない」の道でも、関係がある時だけ添えられる
- ネットワークの助け合いの答えに混ざる時は、目印つきの形である
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import akari_net  # noqa: E402
from ais_agent import AisAgent  # noqa: E402
from net_client import NetClient  # noqa: E402
from recommend import Recommender  # noqa: E402

NOT_FOUND = {"status": "not_found", "kind": "capsule",
             "diagnosis": "知識の不足（見本）"}
CAP_FOUND = {
    "status": "found", "kind": "capsule", "window": "local",
    "title": "富士山",
    "excerpt": "富士山は日本の最高峰で、高さは3,776メートルである。",
    "citation": "出典: 記事「富士山」／Zカプセル日本語版（jawiki）",
}
AUTH_FOUND = {
    "status": "found", "kind": "capsule", "window": "local",
    "title": "認証",
    "excerpt": "認証とは、利用者が本人である事を確認する手続きである。",
    "citation": "出典: 記事「認証」／Zカプセル日本語版（jawiki）",
}


class FakeSearch:
    def __init__(self, result):
        self.result = result

    def search(self, question):
        return dict(self.result)


class EchoCore:
    """材料があれば、その抜粋を答えにする見本の芯。"""

    def answer(self, question, knowledge):
        if knowledge.get("status") == "found":
            return {"ok": True, "answer": knowledge.get("excerpt", ""),
                    "route": "fake-core", "provider_name": "見本",
                    "model": "fake", "reasoning": None}
        return {"ok": False, "error": "見本は答えません"}


class FakeChatEngine:
    def __init__(self, answer="まず手元のノートを見てみましょう。"):
        self._answer = answer

    def chat(self, messages):
        return {"ok": True, "answer": self._answer, "route": "fake",
                "provider_name": "見本経路", "model": "fake-model",
                "attempts": []}


def make_agent(tmp, recommender, found=None, net_client=None):
    res = found if found is not None else NOT_FOUND
    return AisAgent(
        core=EchoCore(),
        capsule_search=FakeSearch(res),
        points_search=FakeSearch(NOT_FOUND),
        textbook_search=FakeSearch(NOT_FOUND),
        fallback_engine=FakeChatEngine(),
        online=False,
        log_path=os.path.join(tmp, "history.jsonl"),
        net_client=net_client,
        recommender=recommender,
    )


class TestRecommenderUnit(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "recommend_state.json")

    def tearDown(self):
        self.tmp.cleanup()

    def test_irrelevant_question_no_suggestion(self):
        rec = Recommender(state_path=self.path)
        self.assertIsNone(rec.suggest("富士山の高さは？"))
        self.assertIsNone(rec.suggest("作文の書き方を教えてください"))

    def test_capsule_suggestion_once_only(self):
        rec = Recommender(state_path=self.path)
        got = rec.suggest("本がなくて調べ物ができません")
        self.assertIsNotNone(got)
        self.assertEqual(got["item"], "world_capsule")
        self.assertIn("【ご提案】", got["text"])
        self.assertIn("世界カプセル", got["text"])
        self.assertIn("10.5281/zenodo.24911509", got["text"])
        # 一度だけ：同じ対象は二度と出ない
        self.assertIsNone(rec.suggest("辞書がなくて困っています"))

    def test_auth_suggestion(self):
        rec = Recommender(state_path=self.path)
        got = rec.suggest("本人確認の仕組みを教えてください")
        self.assertIsNotNone(got)
        self.assertEqual(got["item"], "seiritsu_auth")
        self.assertIn("成立点認証システム", got["text"])
        self.assertIn("10.5281/zenodo.24738673", got["text"])

    def test_decline_is_recorded_and_never_repeated(self):
        rec = Recommender(state_path=self.path)
        self.assertIsNotNone(rec.suggest("本がなくて調べ物ができません"))
        self.assertEqual(rec.note_user_message("いらない"), "declined")
        st = rec.status()
        self.assertEqual(st["items"]["world_capsule"]["status"], "declined")
        self.assertIsNone(st["pending"])
        self.assertIsNone(rec.suggest("辞書がなくて困っています"))

    def test_accept_is_recorded(self):
        rec = Recommender(state_path=self.path)
        self.assertIsNotNone(rec.suggest("本がなくて調べ物ができません"))
        self.assertEqual(
            rec.note_user_message("世界カプセルについて教えてください"),
            "accepted")
        self.assertIsNone(rec.suggest("百科事典が欲しいです"))

    def test_note_without_pending_does_nothing(self):
        rec = Recommender(state_path=self.path)
        self.assertIsNone(rec.note_user_message("いらない"))
        self.assertEqual(rec.status()["items"], {})

    def test_state_persists_across_instances(self):
        rec = Recommender(state_path=self.path)
        self.assertIsNotNone(rec.suggest("本人確認の仕組みを教えてください"))
        rec2 = Recommender(state_path=self.path)
        self.assertIsNone(rec2.suggest("認証について教えてください"))
        self.assertEqual(
            rec2.status()["items"]["seiritsu_auth"]["status"], "shown")


class TestRecommendInAgent(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.rec_path = os.path.join(self.root, "recommend_state.json")

    def tearDown(self):
        self.tmp.cleanup()

    def _recommender(self):
        return Recommender(state_path=self.rec_path)

    def test_relevant_scene_gets_suggestion(self):
        agent = make_agent(self.root, self._recommender())
        rec = agent.ask("本がなくて調べ物ができません")
        self.assertTrue(rec["ok"])
        self.assertEqual(rec["recommend"]["item"], "world_capsule")
        self.assertIn("【ご提案】", rec["answer"])
        self.assertIn("世界カプセル", rec["answer"])

    def test_unrelated_scene_no_suggestion(self):
        agent = make_agent(self.root, self._recommender(), found=CAP_FOUND)
        rec = agent.ask("富士山の高さは？")
        self.assertTrue(rec["ok"])
        self.assertEqual(rec["outcome"], "answered")
        self.assertNotIn("recommend", rec)
        self.assertNotIn("【ご提案】", rec["answer"])

    def test_suggestion_only_once_via_agent(self):
        agent = make_agent(self.root, self._recommender())
        rec1 = agent.ask("本がなくて調べ物ができません")
        self.assertIn("recommend", rec1)
        rec2 = agent.ask("辞書がなくて困っています")
        self.assertNotIn("recommend", rec2)
        self.assertNotIn("【ご提案】", rec2["answer"])

    def test_decline_via_agent_stops_suggestion(self):
        agent = make_agent(self.root, self._recommender())
        rec1 = agent.ask("本がなくて調べ物ができません")
        self.assertIn("recommend", rec1)
        agent.ask("いらない")
        st = self._recommender().status()
        self.assertEqual(st["items"]["world_capsule"]["status"], "declined")
        rec3 = agent.ask("辞書がなくて困っています")
        self.assertNotIn("recommend", rec3)

    def test_auth_suggestion_via_agent(self):
        agent = make_agent(self.root, self._recommender(), found=AUTH_FOUND)
        rec = agent.ask("認証について教えてください")
        self.assertTrue(rec["ok"])
        self.assertEqual(rec["recommend"]["item"], "seiritsu_auth")
        self.assertIn("成立点認証システム", rec["answer"])

    def test_unknown_path_also_suggests_when_relevant(self):
        agent = make_agent(self.root, self._recommender())
        rec = agent.ask("回線がない地域で使える百科事典の名前は"
                        "何というのですか？")
        self.assertEqual(rec["outcome"], "unknown")
        self.assertIn("分かりません", rec["answer"])
        self.assertEqual(rec["recommend"]["item"], "world_capsule")
        self.assertIn("【ご提案】", rec["answer"])

    def test_disabled_recommender_never_suggests(self):
        agent = make_agent(self.root, False)
        rec = agent.ask("本がなくて調べ物ができません")
        self.assertTrue(rec["ok"])
        self.assertNotIn("recommend", rec)


class TestRecommendOverNetwork(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.hub = akari_net.Hub(os.path.join(self.root, "hub.json"))

    def tearDown(self):
        self.tmp.cleanup()

    def _client(self, name, node_id):
        config = {"enabled": True, "share_questions": True,
                  "share_work_summary": True, "hub_state_path": None}
        client = NetClient(net_home=os.path.join(self.root, name),
                           config=config,
                           log_path=os.path.join(self.root, "history.jsonl"))
        client.register(self.hub, node_id)
        return client

    def test_network_answer_marks_suggestion(self):
        client_a = self._client("net-a", "akari-home-001")
        client_b = self._client("net-b", "akari-home-002")
        agent_b = make_agent(
            self.root,
            Recommender(state_path=os.path.join(self.root, "rec-b.json")),
            found=AUTH_FOUND, net_client=client_b)
        # A が助け合いへ回し、B が本体の ask で答える
        rid = client_a.queue_help("認証について教えてください")
        self.assertIsNotNone(rid)
        client_a.sync(self.hub)
        client_b.sync(self.hub)
        self.assertEqual(agent_b.net_answer_pending(), 1)
        client_b.sync(self.hub)
        client_a.sync(self.hub)
        answers = client_a.answers()
        self.assertEqual(len(answers), 1)
        # 勧めが混ざる時は、目印つきの形でのみ混ざる
        self.assertIn("【ご提案】", answers[0]["answer"])
        self.assertIn("成立点認証システム", answers[0]["answer"])
        self.assertEqual(answers[0]["from"], "akari-home-002")


if __name__ == "__main__":
    unittest.main(verbosity=2)
