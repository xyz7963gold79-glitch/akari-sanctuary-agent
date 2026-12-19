# -*- coding: utf-8 -*-
"""あかり本体 v0.7.0（改良第7版）のネットワーク組み込みの自動テスト。

実回線・実サーバー・思考推論エンジンは使わない。受け口（ハブ）は
akari_net.Hub を同じ機械内のファイルで作り、本体の部品（知識の引き）
は差し替えの見本にする。確かめる事:
- 既定は無効で、何も外へ出ない
- 採用していない（未登録の）端末は対象外で、同期できない
- 接続登録が採用の確認になる
- 手元で答えられない質問が、利用者の設定でのみ outbox に溜まり、
  同期するまで外へ出ない
- あかり2体の間で、助け合いの往復が本体の ask を通して1巡する
- 働きの記録の要約は回数だけ
- 失効した個体は同期が止まる
"""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import akari_net  # noqa: E402
from ais_agent import AisAgent  # noqa: E402
from net_client import NetClient, NetNotConfigured  # noqa: E402

NOT_FOUND = {"status": "not_found", "kind": "capsule",
             "diagnosis": "知識の不足（見本）"}
FOUND_B = {
    "status": "found", "kind": "capsule", "window": "local",
    "title": "富士山",
    "excerpt": "富士山は日本の最高峰で、高さは3,776メートルである。",
    "citation": "出典: 記事「富士山」／Zカプセル日本語版（jawiki）",
}


class FakeSearch:
    def __init__(self, result):
        self.result = result

    def search(self, question):
        return dict(self.result)


class DummyCore:
    """unknown の道では呼ばれない。found の道では材料から答える見本。"""

    def answer(self, question, knowledge):
        if knowledge.get("status") == "found":
            return {"ok": True, "answer": "富士山の高さは3,776メートルです。",
                    "route": "fake-core", "provider_name": "見本",
                    "model": "fake", "reasoning": None}
        return {"ok": False, "error": "見本は答えません"}


def make_agent(tmp, net_client=None, found=False):
    res = FOUND_B if found else NOT_FOUND
    return AisAgent(
        core=DummyCore(),
        capsule_search=FakeSearch(res),
        points_search=FakeSearch(NOT_FOUND),
        textbook_search=FakeSearch(NOT_FOUND),
        online=False,
        log_path=os.path.join(tmp, "history.jsonl"),
        net_client=net_client,
    )


def make_client(tmp, name, hub=None, node_id=None, **cfg):
    home = os.path.join(tmp, name)
    config = {"enabled": True, "share_questions": True,
              "share_work_summary": True, "hub_state_path": None}
    config.update(cfg)
    client = NetClient(net_home=home, config=config,
                       log_path=os.path.join(tmp, "history.jsonl"))
    if hub is not None and node_id is not None:
        client.register(hub, node_id)
    return client


class TestNetIntegration(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.hub = akari_net.Hub(os.path.join(self.root, "hub.json"))

    def tearDown(self):
        self.tmp.cleanup()

    def test_default_disabled_queues_nothing(self):
        # 設定ファイルが無い既定の窓口は無効。ask の unknown でも溜めない
        home = os.path.join(self.root, "net-default")
        client = NetClient(net_home=home,
                           log_path=os.path.join(self.root, "history.jsonl"))
        self.assertFalse(client.enabled())
        agent = make_agent(self.root, net_client=client)
        rec = agent.ask("未知の星の名前は？")
        self.assertEqual(rec["outcome"], "unknown")
        self.assertNotIn("net", rec)
        self.assertIsNone(client.queue_help("未知の星の名前は？"))

    def test_unregistered_is_out_of_scope(self):
        # 有効化しても、接続登録が無ければ対象外（同期できない）
        client = make_client(self.root, "net-a")
        self.assertIsNone(client.queue_help("質問"))
        with self.assertRaises(NetNotConfigured):
            client.sync(self.hub)
        self.assertFalse(client.status()["adopted"])

    def test_registration_is_adoption(self):
        client = make_client(self.root, "net-a", hub=self.hub,
                             node_id="akari-home-001")
        st = client.status()
        self.assertTrue(st["registered"])
        self.assertTrue(st["adopted"])
        self.assertEqual(st["node_id"], "akari-home-001")

    def test_unknown_question_queued_not_sent_until_sync(self):
        client = make_client(self.root, "net-a", hub=self.hub,
                             node_id="akari-home-001")
        agent = make_agent(self.root, net_client=client)
        rec = agent.ask("未知の星の名前は？")
        self.assertEqual(rec["outcome"], "unknown")
        self.assertTrue(rec["net"]["queued_help"])
        # まだ外へ出ていない（ハブは空）
        self.assertEqual(len(self.hub.state["requests"]), 0)
        # 同期で初めて出る
        agent.net_sync(self.hub)
        self.assertEqual(len(self.hub.state["requests"]), 1)

    def test_share_questions_off_queues_nothing(self):
        client = make_client(self.root, "net-a", hub=self.hub,
                             node_id="akari-home-001", share_questions=False)
        agent = make_agent(self.root, net_client=client)
        rec = agent.ask("未知の星の名前は？")
        self.assertNotIn("net", rec)

    def test_help_roundtrip_through_agents(self):
        client_a = make_client(self.root, "net-a", hub=self.hub,
                               node_id="akari-home-001")
        client_b = make_client(self.root, "net-b", hub=self.hub,
                               node_id="akari-home-002")
        agent_a = make_agent(self.root, net_client=client_a)
        agent_b = make_agent(self.root, net_client=client_b, found=True)
        # A は答えられず、助け合いに回して同期
        agent_a.ask("富士山の高さは？")
        agent_a.net_sync(self.hub)
        # B が同期して引き受け、本体の ask で答えて溜め、同期
        agent_b.net_sync(self.hub)
        self.assertEqual(agent_b.net_answer_pending(), 1)
        agent_b.net_sync(self.hub)
        # A が同期すると答えが届く
        agent_a.net_sync(self.hub)
        answers = agent_a.net_answers()
        self.assertEqual(len(answers), 1)
        self.assertEqual(answers[0]["question"], "富士山の高さは？")
        self.assertIn("3,776", answers[0]["answer"])
        self.assertEqual(answers[0]["from"], "akari-home-002")
        self.assertTrue(answers[0]["sources"])

    def test_work_summary_counts_only(self):
        client = make_client(self.root, "net-a", hub=self.hub,
                             node_id="akari-home-001")
        agent = make_agent(self.root, net_client=client)
        agent.ask("未知の星の名前は？")
        agent.ask("未知の海の名前は？")
        got = agent.net_queue_work_summary("2026-12")
        self.assertEqual(got["counts"]["questions"], 2)
        self.assertEqual(got["counts"]["unknown"], 2)
        agent.net_sync(self.hub)
        totals = self.hub.summary_totals()
        self.assertEqual(totals["questions"], 2)
        # 要約その物には、回数と期間しか入っていない（質問文は入らない）
        summaries = self.hub.state["summaries"]
        self.assertEqual(len(summaries), 1)
        self.assertEqual(set(summaries[0]["payload"].keys()),
                         {"period", "counts"})
        self.assertNotIn("未知の星",
                         json.dumps(summaries, ensure_ascii=False))

    def test_revoked_agent_cannot_sync(self):
        client = make_client(self.root, "net-a", hub=self.hub,
                             node_id="akari-home-001")
        agent = make_agent(self.root, net_client=client)
        agent.ask("未知の星の名前は？")
        self.hub.revoke("akari-home-001")
        with self.assertRaises(akari_net.NodeRevoked):
            agent.net_sync(self.hub)


if __name__ == "__main__":
    unittest.main(verbosity=2)
