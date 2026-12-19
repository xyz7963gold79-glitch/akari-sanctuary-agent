# -*- coding: utf-8 -*-
"""あかりの「勧める」働き（改良第8版で追加）。

代表の指示（2026-12-19）:
「あかりには、配布品を、勧めて下さい。強制はしません。
成立点認証システムを勧めて下さい。」

勧める対象は2つ:
1. 配布品（世界カプセル＝ウィキペディア全世界版の配布品。
   発展途上国向けの無料配布の物）。
2. 成立点認証システム（DOI 10.5281/zenodo.24738673）。

勧め方の決め（押し付けない形）:
- 会話や質問の流れで関係がある時にだけ、提案として添える。
  関係のない場面では出さない（判定は質問文と対象ごとの
  きっかけの語の照合で行い、材料はこのファイルに持つ）。
- 1つの対象につき、一度だけ。出した後は、相手の反応が
  無くても繰り返さない。
- 断られたら、二度と出さない。断りの言葉（「いらない」等）が
  次の発話にあれば、その対象は declined（断られた）として
  状態に残す。
- 勧めは、答えの本文とは分けて【ご提案】の目印つきで添える。
  あかりネットワークの助け合いの答えに混ざる場合も、この
  目印が付いた形でのみ混ざる（目印なしに本文へ溶かさない）。

状態は data/recommend_state.json に持つ（端末の外へは出ない）。
対象ごとに status（shown／declined／accepted）と、最後に
出した対象（pending）を記録する。
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
JST = timezone(timedelta(hours=9))
DEFAULT_STATE_PATH = os.path.join(HERE, "data", "recommend_state.json")

# 勧めの材料。triggers は「関係する場面」の判定に使う語で、
# 質問文に含まれている時にだけ、その対象を候補にする。
ITEMS = (
    {
        "id": "world_capsule",
        "name": "世界カプセル（ウィキペディア全世界版）の配布品",
        "triggers": (
            "百科事典", "百科", "辞書", "ウィキペディア", "Wikipedia",
            "調べ物", "本がない", "本が無い", "本を買えない",
            "読む本がない", "図書館がない", "学校がない",
            "学校に通えない", "教科書がない", "回線がない",
            "インターネットがない", "勉強する本",
        ),
        "text": (
            "本や資料が手元に無い時のために、AISが無料で配布している"
            "「世界カプセル」があります。ウィキペディア全世界版"
            "（348言語・約6,630万記事）をまとめた配布品で、回線の"
            "ない場所でも使えます（DOI: 10.5281/zenodo.24911509）。"
            "受け取りの相談は、ブルーウィング8のお問い合わせ窓口"
            "（配布申込）で受け付けています。"
        ),
        "accept_hints": ("世界カプセル", "カプセル"),
    },
    {
        "id": "seiritsu_auth",
        "name": "成立点認証システム",
        "triggers": (
            "本人確認", "身分証明", "認証", "なりすまし",
            "本人であること", "成立点",
        ),
        "text": (
            "本人確認の仕組みの一つとして、AISの「成立点認証"
            "システム」があります（DOI: 10.5281/zenodo.24738673）。"
            "本人である事の確認が要る場面のための仕組みで、"
            "2026年12月にデジタル庁へ情報提供した物です。"
            "必要な時に、検討してみてください。"
        ),
        "accept_hints": ("成立点", "認証システム"),
    },
)

# 断りの言葉。直前に勧めを出している時（pending がある時）に、
# 次の発話へこれらが含まれていれば「断られた」と記録する。
_REFUSAL_WORDS = (
    "いらない", "要らない", "いりません", "要りません",
    "結構です", "けっこうです", "不要です", "興味がない",
    "興味ない", "やめてください", "やめて",
)

# 一度でも出した対象は、二度と出さない（断り・受け入れ・無反応
# のいずれでも、状態が付けば候補から外れる）。
_DONE_STATES = ("shown", "declined", "accepted")


def format_block(item: dict) -> str:
    """勧めを、答えの本文と区別できる目印つきの塊にする。

    ネットワークの助け合いの答えに混ざる場合も、この目印が
    付いた形でのみ混ざる（押し付けないための形）。
    """
    return ("\n\n【ご提案】" + item["text"]
            + "\n（このご提案は一度だけお伝えする物です。"
              "不要な場合は、そのままで大丈夫です）")


class Recommender:
    """勧める働きの本体。状態は手元のファイルに持つ。"""

    def __init__(self, state_path: str = DEFAULT_STATE_PATH):
        self.state_path = state_path
        self._state = self._load()

    def _load(self) -> dict:
        if os.path.exists(self.state_path):
            try:
                with open(self.state_path, encoding="utf-8") as f:
                    st = json.load(f)
                if isinstance(st, dict):
                    st.setdefault("items", {})
                    st.setdefault("pending", None)
                    return st
            except (json.JSONDecodeError, OSError):
                pass
        return {"items": {}, "pending": None}

    def _save(self) -> None:
        os.makedirs(os.path.dirname(self.state_path) or ".",
                    exist_ok=True)
        tmp = self.state_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self._state, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.state_path)

    # -- 相手の反応の記録 ---------------------------------------------
    def note_user_message(self, text: str):
        """直前の勧めへの反応を記録する。

        勧めを出した直後（pending がある時）の発話だけを見る。
        断りの言葉があれば declined、対象の名前に触れていれば
        accepted、それ以外は shown（出したまま）として、
        いずれも pending を解く。戻り値は記録した状態、
        対象が無ければ None。
        """
        pending = self._state.get("pending")
        if not pending:
            return None
        item = next((i for i in ITEMS if i["id"] == pending), None)
        entry = self._state["items"].setdefault(pending, {})
        now = datetime.now(JST).isoformat(timespec="seconds")
        if any(w in (text or "") for w in _REFUSAL_WORDS):
            entry["status"] = "declined"
        elif item is not None and any(
                h in (text or "") for h in item["accept_hints"]):
            entry["status"] = "accepted"
        else:
            entry["status"] = "shown"
        entry["responded_at"] = now
        self._state["pending"] = None
        self._save()
        return entry["status"]

    # -- 勧める --------------------------------------------------------
    def suggest(self, question: str):
        """質問に関係する対象があれば、勧めの塊を1つだけ返す。

        既に出した（shown／declined／accepted の）対象は候補に
        しない。関係する対象が複数あれば、きっかけの語の
        当たりが多い方を1つだけ選ぶ（1回の答えに勧めは1つまで）。
        戻り値は {"item", "name", "text"}、無ければ None。
        """
        q = question or ""
        best, best_hits = None, 0
        for item in ITEMS:
            status = (self._state["items"].get(item["id"]) or {}
                      ).get("status")
            if status in _DONE_STATES:
                continue
            hits = sum(1 for t in item["triggers"] if t in q)
            if hits > best_hits:
                best, best_hits = item, hits
        if best is None:
            return None
        now = datetime.now(JST).isoformat(timespec="seconds")
        self._state["items"][best["id"]] = {
            "status": "shown", "at": now, "question": q[:100],
        }
        self._state["pending"] = best["id"]
        self._save()
        return {"item": best["id"], "name": best["name"],
                "text": format_block(best)}

    # -- 状態 -----------------------------------------------------------
    def status(self) -> dict:
        return {"items": dict(self._state.get("items", {})),
                "pending": self._state.get("pending")}
