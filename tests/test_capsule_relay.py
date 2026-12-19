# -*- coding: utf-8 -*-
"""経路の再解釈（経路カプセル）の自動テスト。

ネットワークも実サーバーも使わない。芯・知識の引き・受け皿は
差し替えの見本で置き換え、経路カプセルの置き場（capsule_dir）を
与えた時に、受け渡し（要求・材料・応答）がクウタルの経路
カプセルとして記録され、記録（rec）に参照が残る事を確かめる。
置き場が無い時は従来どおり（参照なし）である事も確かめる。
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.expanduser("~"),
                                "workspace", "kuutaru-python", "src"))

from ais_agent import AisAgent, ReasoningCore  # noqa: E402
from test_ais_agent import (  # noqa: E402
    CAP_FOUND, CAP_NOT_FOUND, TB_NOT_FOUND, FakeChatEngine,
    FakeReasonEngine, FakeSearch, POINTS_NOT_FOUND)

from kuutaru import RouteCapsuleStore  # noqa: E402


def _agent(tmp, capsule_dir=None, **kw):
    kw.setdefault("log_path", os.path.join(tmp, "history.jsonl"))
    kw.setdefault("points_search", FakeSearch(POINTS_NOT_FOUND))
    kw.setdefault("capsule_search", FakeSearch(CAP_FOUND))
    kw.setdefault("textbook_search", FakeSearch(TB_NOT_FOUND))
    kw.setdefault("core", ReasoningCore(engine=FakeReasonEngine()))
    kw.setdefault("fallback_engine", FakeChatEngine())
    if capsule_dir is not None:
        kw["capsule_dir"] = capsule_dir
    return AisAgent(**kw)


class TestCapsuleRelay(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_exchange_recorded_as_capsules(self):
        capdir = os.path.join(self.tmp.name, "capsules")
        agent = _agent(self.tmp.name, capsule_dir=capdir)
        rec = agent.ask("富士山の高さは？")
        self.assertTrue(rec["ok"])
        self.assertIn("capsules", rec)
        refs = rec["capsules"]
        self.assertTrue(refs["request"])
        self.assertTrue(refs["material"])   # 材料が引けたので材料もある
        self.assertTrue(refs["response"])
        store = RouteCapsuleStore(capdir)
        # 応答カプセルから要求・材料へ辿れる
        resp = store.get_response(refs["response"])
        self.assertEqual(resp["payload"]["request"], refs["request"])
        self.assertEqual(resp["payload"]["materials"], [refs["material"]])
        mat = store.get_material(refs["material"])
        self.assertEqual(mat["payload"]["title"], "富士山")
        self.assertIn("3,776", mat["payload"]["text"])
        req = store.get_request(refs["request"])
        self.assertEqual(req["payload"]["messages"][0]["content"],
                         "富士山の高さは？")
        # 照合が通る
        self.assertTrue(store.verify(refs["response"])["all_replicas_ok"])
        cert = store.prove(refs["material"])
        self.assertEqual(cert["source"], CAP_FOUND["citation"])

    def test_no_capsule_dir_means_no_capsules(self):
        agent = _agent(self.tmp.name)
        rec = agent.ask("富士山の高さは？")
        self.assertTrue(rec["ok"])
        self.assertNotIn("capsules", rec)

    def test_unknown_path_also_recorded(self):
        capdir = os.path.join(self.tmp.name, "capsules2")
        agent = _agent(
            self.tmp.name, capsule_dir=capdir,
            capsule_search=FakeSearch(CAP_NOT_FOUND),
            core=ReasoningCore(engine=FakeReasonEngine(unknown=True)),
            fallback_engine=FakeChatEngine(ok=False))
        rec = agent.ask("バイカル湖の深さは何メートルですか？")
        # 材料が引けない事実の質問は「分からない」の道に入り、
        # その道でも置き場に要求と応答が残る事を見る。
        self.assertEqual(rec["outcome"], "unknown")
        store = RouteCapsuleStore(capdir)
        self.assertGreaterEqual(len(store.list("request")), 1)
        self.assertGreaterEqual(len(store.list("response")), 1)
        self.assertEqual(len(store.list("material")), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
