# -*- coding: utf-8 -*-
"""
あかりネットワーク・プロトコル部品 v0.1.0（2026-12-19）

配布したあかり同士を、軍師側の受け口（ハブ）を中心につなぐ仕組み。
あかり本体 v0.7.0（改良第7版）で本体へ組み込んだ物で、本体側の
窓口は net_client.py。もとは同日の試作（あかりネットワーク-2026-12-19）
で作り、あかり2体（模擬）の同期1巡を確かめた。
基本はオフライン完結で、回線がある時にだけ同期する（機会的同期）。

設計の要点:
- 星型。各あかりはハブとだけ話し、あかり同士の直接接続はしない。
- オフライン時は送り物を手元の outbox に溜め、つながった時に送る。
- 外へ出せるのは、決められた型（スキーマ）の物だけ。型に無い項目や、
  私的な項目を含む物は、端末側で弾く（enqueue の時点で例外）。
- ハブは個人データを持たない。持つのは個体番号・状態・版・集計だけ。
- 危険な個体はハブ側で失効できる。失効しても家庭内の働きは止めない
  （同期だけが止まる）。
- 署名は試作では個体ごとの共有鍵による HMAC。本番では購入証明と同じ
  公開鍵方式（RSA）に替える前提（設計.md 参照）。

このファイル自体は脳を持ちません。質問への答えは、呼び出し側が
注入する answerer が返します（本体では net_client が AisAgent.ask
をつなぎます）。
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
import uuid

PROTO_VERSION = "0.1.0"

# 送ってよい物の型。payload のキーはこの範囲だけ。
MESSAGE_TYPES = {
    "help_request": {"question"},
    "help_answer": {"request_id", "answer", "sources"},
    "work_summary": {"period", "counts"},
    "update_ack": {"package", "version"},
    "pull": set(),
}

# 私的な項目。これらが payload に混ざったら端末側で送らない。
PRIVATE_KEYS = {
    "name", "address", "phone", "email", "family", "diary",
    "health", "income", "location_detail", "chat_history",
}


class HubError(Exception):
    pass


class NodeRevoked(Exception):
    pass


def _canonical(env_without_sig: dict) -> bytes:
    return json.dumps(env_without_sig, sort_keys=True, ensure_ascii=False).encode("utf-8")


def _sign(key_hex: str, env_without_sig: dict) -> str:
    return hmac.new(bytes.fromhex(key_hex), _canonical(env_without_sig), hashlib.sha256).hexdigest()


def _check_payload(msg_type: str, payload: dict) -> None:
    if msg_type not in MESSAGE_TYPES:
        raise ValueError(f"unknown message type: {msg_type}")
    keys = set(payload.keys())
    bad_private = keys & PRIVATE_KEYS
    if bad_private:
        raise ValueError(f"private keys must not leave the device: {sorted(bad_private)}")
    extra = keys - MESSAGE_TYPES[msg_type]
    if extra:
        raise ValueError(f"payload keys outside schema for {msg_type}: {sorted(extra)}")


class Hub:
    """軍師側の受け口。状態は1つの JSON ファイルに持つ（試作）。"""

    def __init__(self, state_path: str):
        self.state_path = state_path
        if os.path.exists(state_path):
            with open(state_path, encoding="utf-8") as f:
                self.state = json.load(f)
        else:
            self.state = {
                "nodes": {},      # node_id -> {key, status, joined_at, acks}
                "requests": [],   # help_request envelopes (+status)
                "answers": [],    # help_answer envelopes (+delivered)
                "updates": [],    # {name, version, sha256, content_b64}
                "summaries": [],  # work_summary envelopes
            }

    def _save(self) -> None:
        os.makedirs(os.path.dirname(self.state_path) or ".", exist_ok=True)
        tmp = self.state_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.state, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.state_path)

    # --- 個体の管理 -------------------------------------------------
    def register(self, node_id: str) -> str:
        """配布時に個体番号と鍵を発行する。鍵はこの時だけ返す。

        この接続登録が、あかりを採用した事の確認になる（2026-12-19、
        代表の決め）。ネットワークへの参加と支えの対象は、登録した
        個体（＝採用した場合）のみで、未登録の所は対象外。
        """
        if node_id in self.state["nodes"]:
            raise HubError(f"node already registered: {node_id}")
        key = uuid.uuid4().hex + uuid.uuid4().hex
        self.state["nodes"][node_id] = {
            "key": key, "status": "active", "joined_at": time.time(), "acks": {},
        }
        self._save()
        return key

    def revoke(self, node_id: str) -> None:
        node = self.state["nodes"].get(node_id)
        if node is None:
            raise HubError(f"unknown node: {node_id}")
        node["status"] = "revoked"
        self._save()

    def node_status(self, node_id: str) -> str:
        node = self.state["nodes"].get(node_id)
        return node["status"] if node else "unknown"

    # --- 更新の配布 -------------------------------------------------
    def publish_update(self, name: str, version: int, content: bytes) -> dict:
        rec = {
            "name": name,
            "version": version,
            "sha256": hashlib.sha256(content).hexdigest(),
            "content_b64": base64.b64encode(content).decode("ascii"),
        }
        self.state["updates"] = [u for u in self.state["updates"]
                                 if not (u["name"] == name and u["version"] == version)]
        self.state["updates"].append(rec)
        self._save()
        return {"name": name, "version": version, "sha256": rec["sha256"]}

    # --- 受け取りと配り ---------------------------------------------
    def _verify(self, env: dict) -> dict:
        node = self.state["nodes"].get(env.get("from", ""))
        if node is None:
            raise HubError("unknown node")
        if node["status"] == "revoked":
            raise HubError("revoked")
        body = {k: v for k, v in env.items() if k != "sig"}
        if not hmac.compare_digest(_sign(node["key"], body), env.get("sig", "")):
            raise HubError("bad signature")
        _check_payload(env["type"], env.get("payload", {}))
        return node

    def push(self, env: dict) -> None:
        node = self._verify(env)
        t = env["type"]
        if t == "help_request":
            rec = dict(env)
            rec["status"] = "open"
            self.state["requests"].append(rec)
        elif t == "help_answer":
            rec = dict(env)
            rec["delivered"] = False
            self.state["answers"].append(rec)
            for r in self.state["requests"]:
                if r["id"] == env["payload"].get("request_id"):
                    r["status"] = "answered"
        elif t == "work_summary":
            self.state["summaries"].append(env)
        elif t == "update_ack":
            node["acks"][env["payload"]["package"]] = env["payload"]["version"]
        self._save()

    def pull(self, env: dict) -> dict:
        """署名つき pull への応答。更新・助け合いの質問・自分宛の答えを返す。"""
        self._verify(env)
        me = env["from"]
        open_requests = [
            {"id": r["id"], "from": r["from"], "question": r["payload"]["question"]}
            for r in self.state["requests"]
            if r["status"] == "open" and r["from"] != me
        ]
        my_answers = []
        for a in self.state["answers"]:
            if a.get("to") == me and not a.get("delivered"):
                my_answers.append({
                    "request_id": a["payload"]["request_id"],
                    "answer": a["payload"]["answer"],
                    "sources": a["payload"]["sources"],
                    "from": a["from"],
                })
                a["delivered"] = True
        self._save()
        return {
            "updates": list(self.state["updates"]),
            "open_requests": open_requests,
            "answers": my_answers,
        }

    # --- 集計（個人データは持たない） ---------------------------------
    def summary_totals(self) -> dict:
        totals: dict = {}
        for s in self.state["summaries"]:
            for k, v in s["payload"].get("counts", {}).items():
                if isinstance(v, (int, float)):
                    totals[k] = totals.get(k, 0) + v
        return totals


class Node:
    """配布先のあかり1体（試作では、このVMの中のフォルダ1つが端末の代わり）。"""

    def __init__(self, home_dir: str, answerer=None):
        self.home = home_dir
        os.makedirs(home_dir, exist_ok=True)
        os.makedirs(os.path.join(home_dir, "updates"), exist_ok=True)
        with open(os.path.join(home_dir, "identity.json"), encoding="utf-8") as f:
            ident = json.load(f)
        self.node_id = ident["node_id"]
        self.key = ident["key"]
        self.answerer = answerer  # callable(question) -> (answer, sources) | None
        self.state = self._load_state()

    # --- 準備 --------------------------------------------------------
    @classmethod
    def register(cls, hub: Hub, home_dir: str, node_id: str, answerer=None) -> "Node":
        key = hub.register(node_id)
        os.makedirs(home_dir, exist_ok=True)
        with open(os.path.join(home_dir, "identity.json"), "w", encoding="utf-8") as f:
            json.dump({"node_id": node_id, "key": key}, f, ensure_ascii=False)
        return cls(home_dir, answerer=answerer)

    def _state_path(self) -> str:
        return os.path.join(self.home, "net_state.json")

    def _load_state(self) -> dict:
        p = self._state_path()
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                return json.load(f)
        return {"applied_updates": {}, "pending_requests": [], "revoked": False,
                "rejected_updates": []}

    def _save_state(self) -> None:
        with open(self._state_path(), "w", encoding="utf-8") as f:
            json.dump(self.state, f, ensure_ascii=False, indent=1)

    # --- 送り物の用意（オフライン時はここに溜まる） ---------------------
    def _envelope(self, msg_type: str, payload: dict, to: str = "hub") -> dict:
        _check_payload(msg_type, payload)
        env = {
            "proto": PROTO_VERSION,
            "id": uuid.uuid4().hex,
            "from": self.node_id,
            "to": to,
            "type": msg_type,
            "payload": payload,
            "ts": time.time(),
        }
        env["sig"] = _sign(self.key, env)
        return env

    def _outbox_path(self) -> str:
        return os.path.join(self.home, "outbox.jsonl")

    def _enqueue(self, env: dict) -> None:
        with open(self._outbox_path(), "a", encoding="utf-8") as f:
            f.write(json.dumps(env, ensure_ascii=False) + "\n")

    def outbox_count(self) -> int:
        p = self._outbox_path()
        if not os.path.exists(p):
            return 0
        with open(p, encoding="utf-8") as f:
            return sum(1 for line in f if line.strip())

    def ask_network(self, question: str) -> str:
        """手元で答えられない質問を、網への助け合いに回す（まだ送らない）。"""
        env = self._envelope("help_request", {"question": question})
        self._enqueue(env)
        return env["id"]

    def send_work_summary(self, period: str, counts: dict) -> None:
        """働きの記録の要約。回数などの集計だけ（中身は送らない）。"""
        env = self._envelope("work_summary", {"period": period, "counts": counts})
        self._enqueue(env)

    def answer_pending(self) -> int:
        """引き受けた質問に、手元の答え方（スタブ）で答えて outbox に入れる。"""
        n = 0
        remain = []
        for req in self.state["pending_requests"]:
            got = self.answerer(req["question"]) if self.answerer else None
            if got is None:
                remain.append(req)
                continue
            answer, sources = got
            env = self._envelope(
                "help_answer",
                {"request_id": req["id"], "answer": answer, "sources": sources},
                to=req["from"],
            )
            self._enqueue(env)
            n += 1
        self.state["pending_requests"] = remain
        self._save_state()
        return n

    # --- 同期（回線がある時だけ呼ぶ） ---------------------------------
    def sync(self, hub: Hub) -> dict:
        if self.state.get("revoked"):
            raise NodeRevoked(f"{self.node_id} is revoked")
        result = {"pushed": 0, "answers_received": [], "requests_received": 0,
                  "updates_applied": [], "updates_rejected": []}
        # 1) 溜めた物を送る
        p = self._outbox_path()
        lines = []
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                lines = [json.loads(line) for line in f if line.strip()]
        try:
            for env in lines:
                hub.push(env)
                result["pushed"] += 1
        except HubError as e:
            if str(e) == "revoked":
                self.state["revoked"] = True
                self._save_state()
                raise NodeRevoked(f"{self.node_id} was revoked by hub") from e
            raise
        if os.path.exists(p):
            os.remove(p)
        # 2) 受け取る
        res = hub.pull(self._envelope("pull", {}))
        # 3) 更新を確かめて当てる（ハッシュが合わなければ当てない）
        acks = []
        for upd in res["updates"]:
            name, version = upd["name"], upd["version"]
            if version <= self.state["applied_updates"].get(name, 0):
                continue
            content = base64.b64decode(upd["content_b64"])
            if hashlib.sha256(content).hexdigest() != upd["sha256"]:
                self.state["rejected_updates"].append(
                    {"name": name, "version": version, "reason": "hash mismatch"})
                result["updates_rejected"].append(name)
                continue
            with open(os.path.join(self.home, "updates", name), "wb") as f:
                f.write(content)
            self.state["applied_updates"][name] = version
            result["updates_applied"].append(f"{name}@{version}")
            acks.append(self._envelope("update_ack", {"package": name, "version": version}))
        for ack in acks:
            hub.push(ack)
        # 4) 自分宛の答えは inbox へ
        if res["answers"]:
            with open(os.path.join(self.home, "inbox.jsonl"), "a", encoding="utf-8") as f:
                for a in res["answers"]:
                    f.write(json.dumps(a, ensure_ascii=False) + "\n")
            result["answers_received"] = res["answers"]
        # 5) 助け合いの質問を引き受ける
        known = {r["id"] for r in self.state["pending_requests"]}
        for r in res["open_requests"]:
            if r["id"] not in known:
                self.state["pending_requests"].append(r)
                result["requests_received"] += 1
        self._save_state()
        return result

    def inbox(self) -> list:
        p = os.path.join(self.home, "inbox.jsonl")
        if not os.path.exists(p):
            return []
        with open(p, encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]
