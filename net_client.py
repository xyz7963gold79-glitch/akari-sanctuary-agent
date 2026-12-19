# -*- coding: utf-8 -*-
"""あかり本体のネットワーク窓口（改良第7版で追加）。

配布したあかり達のネットワーク（設計は
~/workspace/your_files/あかりネットワーク-2026-12-19/設計.md、
プロトコル部品は akari_net.py）へ、本体（ais_agent.AisAgent）を
つなぐ層です。

対象の条件（2026-12-19、代表の決め）:
- ネットワークへの参加と支えの対象は、あかりを採用した場合のみです。
  採用していない所は対象外です。
- 採用の確認は、ネットワークへの接続登録（register）をもって
  行います。登録の無い端末は、同期も助け合いも使えません。

利用者が決められる形（既存の設計原則）:
- 既定は全て無効です。何も設定しなければ、端末の外へは何も出ません。
- 設定ファイル data/net/net_config.json で、利用者が種類ごとに
  有効・無効を選べます。
    enabled            … ネットワーク全体の主スイッチ
    share_questions    … 手元で答えられなかった質問を、助け合いに回す
    share_work_summary … 働きの記録の要約（回数だけ）を送る
- 回しても、送り物は手元の outbox に溜まるだけです。実際に外へ出る
  のは、同期（sync）が行われた時だけです（オフライン時は溜める形）。

勧めの扱い（改良第8版）:
- 本体の答えには、質問の流れで関係がある時にだけ、勧め
  （配布品・成立点認証システム）が「ご提案」の目印つきで
  添えられる事があります（recommend.py。一度だけ・強制なし）。
- 助け合いの答えとして仲間へ渡る場合も、勧めは目印つきの
  塊の形でのみ混ざります。本文に溶かして分からなくする
  形にはしません。

受け口（ハブ）について:
- 同期の相手は akari_net.Hub です。試作と当面の運用では、同じ機械内
  の状態ファイル（hub_state_path、または環境変数 AKARI_NET_HUB）で
  指定します。離れた機械の受け口へ HTTP でつなぐ運び手は、まだ
  実装していません（受け口の常時稼働と合わせて、後の段です）。
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
JST = timezone(timedelta(hours=9))
DEFAULT_NET_HOME = os.path.join(HERE, "data", "net")

import akari_net  # noqa: E402


class NetNotConfigured(Exception):
    """受け口が指定されていない等、同期できない理由を示す。"""


DEFAULT_CONFIG = {
    "enabled": False,
    "share_questions": False,
    "share_work_summary": False,
    "hub_state_path": None,
}


def load_config(net_home: str) -> dict:
    cfg = dict(DEFAULT_CONFIG)
    path = os.path.join(net_home, "net_config.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            cfg.update(json.load(f))
    return cfg


def save_config(net_home: str, cfg: dict) -> None:
    os.makedirs(net_home, exist_ok=True)
    with open(os.path.join(net_home, "net_config.json"), "w",
              encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


class NetClient:
    """本体1体分のネットワーク窓口。identity が無ければ未登録。"""

    def __init__(self, net_home: str = DEFAULT_NET_HOME, config: dict = None,
                 log_path: str = None):
        self.home = net_home
        os.makedirs(net_home, exist_ok=True)
        self.config = config if config is not None else load_config(net_home)
        self.log_path = log_path or os.path.join(HERE, "data", "history.jsonl")
        self._node = None
        self._ask_cache = {}

    # -- 設定と登録 -----------------------------------------------------
    def enabled(self) -> bool:
        return bool(self.config.get("enabled"))

    def _identity_path(self) -> str:
        return os.path.join(self.home, "identity.json")

    def has_identity(self) -> bool:
        return os.path.exists(self._identity_path())

    def register(self, hub: akari_net.Hub, node_id: str) -> str:
        """配布時に1回だけ行う接続登録。個体番号と鍵を受け口からもらう。

        この登録が、あかりを採用した事の確認になります（2026-12-19、
        代表の決め）。登録の無い端末は、ネットワークの対象外です。
        """
        if self.has_identity():
            raise NetNotConfigured("この端末は登録済みです")
        key = hub.register(node_id)
        with open(self._identity_path(), "w", encoding="utf-8") as f:
            json.dump({"node_id": node_id, "key": key}, f, ensure_ascii=False)
        self._node = None
        return node_id

    def _require_node(self) -> akari_net.Node:
        if not self.enabled():
            raise NetNotConfigured("ネットワークは無効です"
                                   "（net_config.json の enabled が false）")
        if not self.has_identity():
            raise NetNotConfigured("この端末は未登録です（配布時の登録が要ります）")
        if self._node is None:
            self._node = akari_net.Node(self.home, answerer=self._answerer)
        return self._node

    def node_or_none(self):
        """本体の ask から使う用。無効・未登録なら None（何もしない）。"""
        if not self.enabled() or not self.has_identity():
            return None
        return self._require_node()

    # -- 受け口の解決 -----------------------------------------------------
    def resolve_hub(self, hub: akari_net.Hub = None) -> akari_net.Hub:
        if hub is not None:
            return hub
        path = (self.config.get("hub_state_path")
                or os.environ.get("AKARI_NET_HUB"))
        if not path:
            raise NetNotConfigured(
                "受け口（ハブ）が指定されていません"
                "（net_config.json の hub_state_path、または環境変数 "
                "AKARI_NET_HUB で指定してください）")
        return akari_net.Hub(path)

    # -- 助け合い：質問を溜める -------------------------------------------
    def _sent_path(self) -> str:
        return os.path.join(self.home, "sent_requests.json")

    def _sent_map(self) -> dict:
        p = self._sent_path()
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                return json.load(f)
        return {}

    def queue_help(self, question: str):
        """手元で答えられなかった質問を助け合いに回す（まだ送らない）。

        有効化と share_questions の両方が利用者の設定でオンの時だけ。
        戻り値は request_id、回さない時は None。
        """
        if not self.enabled() or not self.config.get("share_questions"):
            return None
        node = self.node_or_none()
        if node is None:
            return None
        rid = node.ask_network(question)
        sent = self._sent_map()
        sent[rid] = {"question": question,
                     "queued_at": datetime.now(JST).isoformat(timespec="seconds")}
        with open(self._sent_path(), "w", encoding="utf-8") as f:
            json.dump(sent, f, ensure_ascii=False, indent=1)
        return rid

    # -- 助け合い：仲間の質問に答える --------------------------------------
    def bind_agent(self, ask_func) -> None:
        """答え方を本体へつなぐ。ask_func は AisAgent.ask の形。"""
        self._ask_func = ask_func

    def _answerer(self, question: str):
        ask = getattr(self, "_ask_func", None)
        if ask is None:
            return None
        if question in self._ask_cache:
            return self._ask_cache[question]
        rec = ask(question)
        got = None
        if rec.get("ok") and rec.get("outcome") in ("answered", "material_only"):
            citation = (rec.get("knowledge") or {}).get("citation")
            sources = [citation] if citation else []
            got = (rec.get("answer", ""), sources)
        self._ask_cache[question] = got
        return got

    def answer_pending(self) -> int:
        """同期で引き受けた質問に、本体の答え方で答えて outbox に入れる。"""
        node = self._require_node()
        return node.answer_pending()

    # -- 働きの記録の要約 ---------------------------------------------------
    def queue_work_summary(self, period: str = None):
        """手元の記録から回数だけを数えて要約を溜める（まだ送らない）。

        中身（質問文や答え）は数えません。share_work_summary が
        利用者の設定でオンの時だけ。戻り値は要約、回さない時は None。
        """
        if not self.enabled() or not self.config.get("share_work_summary"):
            return None
        node = self.node_or_none()
        if node is None:
            return None
        counts = {"questions": 0, "answered": 0, "unknown": 0}
        if os.path.exists(self.log_path):
            with open(self.log_path, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        rec = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    counts["questions"] += 1
                    if rec.get("outcome") in ("answered", "material_only",
                                              "general"):
                        counts["answered"] += 1
                    elif rec.get("outcome") == "unknown":
                        counts["unknown"] += 1
        period = period or datetime.now(JST).strftime("%Y-%m")
        node.send_work_summary(period, counts)
        return {"period": period, "counts": counts}

    # -- 同期 ----------------------------------------------------------------
    def sync(self, hub: akari_net.Hub = None) -> dict:
        """回線がある時に呼ぶ。溜めた物を送り、更新・質問・答えを受ける。"""
        node = self._require_node()
        hub = self.resolve_hub(hub)
        return node.sync(hub)

    # -- 受け取った答え -------------------------------------------------------
    def answers(self) -> list:
        """自分が出した質問への答えを、質問文と組にして返す。"""
        node = self.node_or_none()
        if node is None:
            return []
        sent = self._sent_map()
        out = []
        for a in node.inbox():
            meta = sent.get(a.get("request_id"), {})
            out.append({
                "question": meta.get("question"),
                "answer": a.get("answer"),
                "sources": a.get("sources", []),
                "from": a.get("from"),
            })
        return out

    # -- 状態 -------------------------------------------------------------------
    def status(self) -> dict:
        st = {
            "enabled": self.enabled(),
            "share_questions": bool(self.config.get("share_questions")),
            "share_work_summary": bool(self.config.get("share_work_summary")),
            "registered": self.has_identity(),
            # 採用の確認は接続登録をもって行う（登録＝採用として扱う）
            "adopted": self.has_identity(),
            "node_id": None,
            "outbox": 0,
            "pending_requests": 0,
            "inbox_answers": 0,
            "applied_updates": {},
            "revoked": False,
            "hub_configured": bool(self.config.get("hub_state_path")
                                   or os.environ.get("AKARI_NET_HUB")),
        }
        if self.has_identity():
            with open(self._identity_path(), encoding="utf-8") as f:
                st["node_id"] = json.load(f).get("node_id")
            node = akari_net.Node(self.home)
            st["outbox"] = node.outbox_count()
            st["pending_requests"] = len(node.state["pending_requests"])
            st["inbox_answers"] = len(node.inbox())
            st["applied_updates"] = node.state["applied_updates"]
            st["revoked"] = bool(node.state.get("revoked"))
        return st
