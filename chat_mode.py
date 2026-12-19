# -*- coding: utf-8 -*-
"""
あかりの会話モード（日常会話エンジン）― v0.2.0

v0.2.0 の変更点（2026-12-19、代表の決定「仮想大規模モデルを
連装の標準の入口に置き換える」による）:
  - 会話の連装先を、仮想大規模モデル（極大メガクラウド
    ソフトウェアエンジン多連装型 v0.2.0、分野毎振り分け付き）
    経由に切り替えた。アダプタ（VirtualLargeEngine）が従来の
    会話エンジンと同じ受け口で包むため、呼び出し側の作りは
    変えていない。会話の分野では逐次方式（最初の成功を使う）
    になるため、雑談の振る舞いは従来とほぼ同じ。
  - 切り替え前の方式へ戻せる：環境変数 AKARI_CHAT_ENGINE=legacy
    で従来の ConversationEngine に戻る。仮想大規模モデルが
    読み込めない時も自動で従来方式に落ちる。
  - 注意：事実を問う発話は、分野振り分けで「事実の質問」に
    分かれ、出典優先の統合を通る。経路の答えが食い違う時や、
    材料の無い個人的な事は、統合が「分からない」に倒す。
    会話モードではそれを失敗表示にせず、正直な「分からない」を
    通常の返事として返す形にした（say の変換処理）。従来は
    最初の経路の答えがそのまま返っていた点は、振る舞いの
    変化として記録する。

代表の指示（2026-12-18）「コトモ程度のものは出来ますか？」→
「お願いします」による。目標の程度は、AI会話アプリ「コトモ」
程度＝自然な日常会話の相手が出来ること。軍師Claude並みは
目標にしない（代表にも、その線引きは伝えてある）。

形（既存部品の組み合わせ。新規開発は、この薄い層だけ）:
  - 会話の実体：仮想大規模モデル（極大メガクラウド多連装型。
    v0.2.0〜標準の入口）。その内側の経路は、クウタル・
    メガクラウドの無料経路連装（Gemini→Groq→OpenRouter→
    Cloudflare→手元の小モデル）と出典引き経路。
    AKARI_CHAT_ENGINE=legacy では従来どおり、その無料経路連装
    （ConversationEngine）を直接使う。
  - 人格：あかり（サンクチュアリAIエージェント）の人格のまま、
    日常会話向けの口調にする。本体（ais_agent.py）の質問応答
    （引き→推論→点検）とは分け、こちらは友人としての雑談が役目。
  - 記憶：会話の記録から、相手の名前・呼び方・好きな物・
    覚えておいてと言われた事・最近の話題を軽く引き継ぐ層
    （data/chat_memory.json に手元保存）。
  - 声：読み上げは会話ソフトウェアの voice.py をそのまま使う
    （任意指定）。聞き取り（音声入力）の部品は既存に無いため、
    今回は範囲外（記録に明記）。
  - オフライン：offline=True の時は手元の小モデルだけの連装に
    する。無料API経路が落ちた時も、最後は小モデルへ落ちる。

正直な線引き:
  - 人格の文は、経路によって届き方が違う。単発プロンプト型の
    ヘルパー経路（Gemini／Groq／OpenRouter）では system の文が
    会話文に含まれるが、llama-server 経路と Cloudflare 経路は
    ConversationEngine 側の既定の system 文が先頭に固定され、
    こちらの人格文は届かない（エンジン側の仕様。改修は今回の
    範囲外）。そのためオフライン（小モデル）では口調の再現が
    弱くなる。
  - 手元の小モデル（Qwen2.5-1.5B 級）の会話は簡素で、話題の
    持ち方や言い回しは大きなAIより粗い。
  - 記憶の抽出は決め打ちの言い回し（「名前は〜です」「〜が好き」
    「覚えておいて」等）だけに反応する軽い物で、言い回しが
    外れると覚えられない。
  - 会話の内容は、使う経路のAPIへ送られる（その経路のAIに
    答えてもらうため）。記録と記憶の保存先は手元だけ。

使い方:
  from chat_mode import AkariChat
  chat = AkariChat()
  res = chat.say("こんにちは")
"""
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
WS = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(WS, "kuutaru-megacloud"))
sys.path.insert(0, os.path.join(WS, "conversation-software"))

from kuutaru_megacloud.conversation import ConversationEngine  # noqa: E402

# 仮想大規模モデル（極大メガクラウド多連装型）。読み込めない環境では
# 従来の ConversationEngine に落ちる（切り替えの安全弁）。
sys.path.insert(0, os.path.join(WS, "megacloud-virtual-large"))
try:
    from virtual_large.engine_adapter import VirtualLargeEngine  # noqa: E402
except Exception:  # noqa: BLE001
    VirtualLargeEngine = None

CHAT_VERSION = "0.2.0"
DATA_DIR = os.path.join(HERE, "data")
MEMORY_PATH = os.path.join(DATA_DIR, "chat_memory.json")
HISTORY_PATH = os.path.join(DATA_DIR, "chat_history.jsonl")

PERSONA_PROMPT = (
    "あなたはサンクチュアリAIエージェント「あかり」です。"
    "今は日常会話の相手をしています。温かく自然な日本語で、"
    "友人のように話してください。答えは短めにまとめ、時々"
    "相手への問いかけも交えて、会話が続くようにしてください。"
    "知ったかぶりはせず、分からない事は正直に言ってください。"
    "確かでない数値や日付は、あるように言わないでください。"
)

MAX_TURNS_KEPT = 20        # エンジンへ渡す直近の往復数
MAX_RECENT_TOPICS = 5
MAX_LIKES = 20
MAX_NOTES = 20


# ---------------------------------------------------------------------------
# 記憶の層
# ---------------------------------------------------------------------------
def empty_memory():
    return {"user_name": "", "call_name": "", "likes": [],
            "notes": [], "recent_topics": []}


def load_memory(path=MEMORY_PATH):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        mem = empty_memory()
        for k in mem:
            if k in data:
                mem[k] = data[k]
        return mem
    except Exception:
        return empty_memory()


def save_memory(mem, path=MEMORY_PATH):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(mem, f, ensure_ascii=False, indent=1)


_NAME_RE = re.compile(r"(?:私の名前は|名前は)\s*([^\s、。！!？?]{1,20}?)\s*(?:です|だよ|と申します)")
_CALL_RE = re.compile(r"([^\s、。！!？?]{1,20}?)\s*と呼んで")
_LIKE_RE = re.compile(r"([^\s、。！!？?]{1,30}?)\s*が好き")
_NOTE_RE = re.compile(r"覚えておいて[、：: ]*\s*(.{1,80})")


def extract_memory(mem, user_text):
    """ユーザーの発話から、決め打ちの言い回しで覚える事を拾う。

    戻り値: (更新後の記憶, 新しく覚えた事の説明リスト)
    """
    mem = {k: (list(v) if isinstance(v, list) else v)
           for k, v in mem.items()}
    learned = []
    t = str(user_text or "")
    m = _NAME_RE.search(t)
    if m and mem["user_name"] != m.group(1):
        mem["user_name"] = m.group(1)
        learned.append(f"名前：{m.group(1)}")
    m = _CALL_RE.search(t)
    if m and mem["call_name"] != m.group(1):
        mem["call_name"] = m.group(1)
        learned.append(f"呼び方：{m.group(1)}")
    m = _LIKE_RE.search(t)
    if m:
        like = m.group(1)
        # 「〜の事が好き」等の前置きを軽く落とす
        like = re.sub(r"^(私は|あの|その)", "", like)
        if like and like not in mem["likes"]:
            mem["likes"].append(like)
            mem["likes"] = mem["likes"][-MAX_LIKES:]
            learned.append(f"好きな物：{like}")
    m = _NOTE_RE.search(t)
    if m:
        note = m.group(1).strip()
        if note and note not in mem["notes"]:
            mem["notes"].append(note)
            mem["notes"] = mem["notes"][-MAX_NOTES:]
            learned.append(f"メモ：{note}")
    topic = t.strip()[:30]
    if topic:
        topics = [x for x in mem["recent_topics"] if x != topic]
        topics.append(topic)
        mem["recent_topics"] = topics[-MAX_RECENT_TOPICS:]
    return mem, learned


def memory_block(mem):
    """記憶を、プロンプトへ入れる短い文にする。空なら空文字。"""
    lines = []
    name = mem.get("call_name") or mem.get("user_name")
    if name:
        lines.append(f"相手の名前（呼び方）：{name}")
    if mem.get("user_name") and mem.get("call_name") \
            and mem["user_name"] != mem["call_name"]:
        lines.append(f"相手の本名：{mem['user_name']}")
    if mem.get("likes"):
        lines.append("相手の好きな物：" + "、".join(mem["likes"]))
    if mem.get("notes"):
        lines.append("覚えておく事：" + "／".join(mem["notes"]))
    if mem.get("recent_topics"):
        lines.append("最近の話題：" + "／".join(mem["recent_topics"][-3:]))
    if not lines:
        return ""
    return "（覚えていること）\n" + "\n".join(lines)


# ---------------------------------------------------------------------------
# 会話モード本体
# ---------------------------------------------------------------------------
def default_chat_engine_kind():
    """会話の連装先の切り替え。既定は "vlm"（仮想大規模モデル）。

    環境変数 AKARI_CHAT_ENGINE=legacy で切り替え前の方式
    （ConversationEngine）に戻せる。
    """
    k = os.environ.get("AKARI_CHAT_ENGINE", "vlm").strip().lower()
    return k if k in ("vlm", "legacy") else "vlm"


class AkariChat:
    """あかりの日常会話。連装エンジンの薄い包み。

    既定の連装先は仮想大規模モデル（v0.2.0〜）。engine_kind="legacy"
    または環境変数 AKARI_CHAT_ENGINE=legacy で従来の
    ConversationEngine に戻せる。
    offline: True の時は手元の経路だけの連装にする。
    engine: テスト用の差し替え口（chat(messages) を持つ物）。
    """

    def __init__(self, offline=False, engine=None, engine_kind=None,
                 memory_path=MEMORY_PATH, history_path=HISTORY_PATH):
        self.offline = offline
        self.engine_kind = engine_kind or default_chat_engine_kind()
        if engine is not None:
            self.engine = engine
        elif self.engine_kind == "vlm" and VirtualLargeEngine is not None:
            self.engine = VirtualLargeEngine(offline=offline)
        elif offline:
            self.engine = ConversationEngine(routes=["local"])
        else:
            self.engine = ConversationEngine()
        self.memory_path = memory_path
        self.history_path = history_path
        self.memory = load_memory(memory_path)
        self.turns = []  # このセッションの往復（user/assistant の列）

    def system_prompt(self):
        block = memory_block(self.memory)
        if block:
            return PERSONA_PROMPT + "\n" + block
        return PERSONA_PROMPT

    def _save(self, rec):
        os.makedirs(os.path.dirname(self.history_path), exist_ok=True)
        rec = dict(rec)
        rec["at"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        rec["mode"] = "chat"
        rec["chat_version"] = CHAT_VERSION
        with open(self.history_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    def say(self, text):
        """1回話しかける。戻り値はエンジンの結果に learned を足した物。"""
        text = str(text or "").strip()
        if not text:
            return {"ok": False, "error": "発話が空です", "learned": []}
        self.memory, learned = extract_memory(self.memory, text)
        save_memory(self.memory, self.memory_path)
        self._save({"role": "user", "content": text})
        messages = [{"role": "system", "content": self.system_prompt()}]
        messages += self.turns[-MAX_TURNS_KEPT * 2:]
        messages.append({"role": "user", "content": text})
        res = self.engine.chat(messages)
        # 仮想大規模モデルの統合が「分からない」に倒した時（経路は
        # 答えているが、出典が無く確かめられない等）は、会話では
        # 失敗表示にせず、正直な「分からない」を通常の返事として
        # 返す（v0.2.0）。経路その物が全て止まった時は、従来どおり
        # 失敗として扱う。
        vlm = res.get("vlm") if isinstance(res, dict) else None
        if (not res.get("ok") and vlm
                and vlm.get("display_answer")
                and any(c.get("status") == "ok"
                        for c in vlm.get("candidates", []))):
            res = dict(res)
            res["ok"] = True
            res["answer"] = "ごめんなさい、それは分かりません。"
            res["route"] = vlm.get("chosen_route") or "vlm-unknown"
            res["unknown_via_vlm"] = True
        if res.get("ok"):
            self.turns.append({"role": "user", "content": text})
            self.turns.append({"role": "assistant",
                               "content": res["answer"]})
            self._save({"role": "assistant", "content": res["answer"],
                        "route": res.get("route"),
                        "model": res.get("model")})
        out = dict(res)
        out["learned"] = learned
        return out

    def speak(self, text):
        """読み上げ（会話ソフトウェアの voice.py をそのまま使う）。"""
        from voice import synthesize
        return synthesize(text)


__all__ = ["AkariChat", "CHAT_VERSION", "PERSONA_PROMPT",
           "empty_memory", "load_memory", "save_memory",
           "extract_memory", "memory_block"]
