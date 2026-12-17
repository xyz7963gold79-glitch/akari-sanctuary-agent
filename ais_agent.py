# -*- coding: utf-8 -*-
"""
あかり（サンクチュアリAIエージェント）― 改良版（改良第3版）
  旧称「AISエージェント（試作）」から改名（2026-12-18、軍師が命名）。
  改良第3版の変更点は、モデル枠（土台の手元モデルを、指定で
  差し替えられる仕組み）の追加。それ以外の形は第2版のまま。

位置づけ:
  サンクチュアリAI（~/workspace/shared-llm/shared_llm.py、v0.2.0、
  Zenodo DOI 10.5281/zenodo.25239001）の実働側を強くする改良版。
  代表の指示「適宜サンクチュアリAIエージェントを改造、改良して下さい」
  （2026-12-17）と、「メガクラウドソフトウェアエンジン多連装型を、
  サンクチュアリAIエージェントとして派遣したい。発展途上国向けにでも」
  「思考推論エンジン多連装型に、メガクラウドソフトウェアエンジン
  多連装型を改造して下さい」（2026-12-18）による。
  本家 shared_llm v0.2.0 はそのまま残し、本エージェントは併存する
  改良版として置く。派遣（しおりタイプ派遣の土台）と、発展途上国向け
  配布の、両方に使える一式である。

形＝AIエンジン多連装型（改良第2版の改造点）:
  改良第1版（v0.1.0）では、頭脳は各社無料APIの連装
  （ConversationEngine）が中心で、手元の小モデルは最後の受け皿だった。
  第2版では、連装の芯に思考推論エンジン（jutai-large の
  ReasoningEngine、十諦論・十識、現行版 0.10.0、6コア＝五蘊／蔵／
  三諦／点検／清浄／根本、仮想CPUつき）を置き、多連装その物を
  「思考推論エンジン多連装型」の形に改造し、それを土台に
  「AIエンジン多連装型」として作った。

設計の位置づけ（代表の言葉、2026-12-18）:
  「一念三千法門を具体的にAIエンジン多連装型にメガクラウド
  ソフトウェアエンジン多連装型を改造して、実現化します」
  この改造は、代表の思想（一念三千を土台にした一元論と十諦論）の
  具体化として、思考推論エンジン多連装型をAIエンジン多連装型へ
  作る物である。思考推論エンジンの6コア（五蘊／蔵／三諦／点検／
  清浄／根本）と十識の層の構成は、その思想の設計への写しである。
  ――これは思想・設計の意図としての位置づけである。実証された
  能力の記述とは分けて扱い、本エージェントの能力は、下の
  「正直な線引き」と確認の記録の範囲でのみ述べる。

オフライン基盤（基本形。代表の決定）:
  - 基本はオフライン。対象には回線が無く、回線を契約するお金も無い。
    届いたら完全オフラインで、追加の費用なしに使える事が条件。
  - 働きを落とした「軽い版」は作らない。働きは落とさず、オフラインで
    動く形にする。
  - 端末の能力を高める手段が、ソフトウェアエンジン多連装型である。
  そのため基本形では:
  1. 芯＝思考推論エンジン。全段の土台は手元の小モデル（llama.cpp、
     Qwen2.5級）に振り分け、段を踏んで考える。
  2. 知識の引き＝手元の世界カプセル（jawiki.zdot を capsule_window で
     引く）と、手元の教科書群（ハルカ教科書群）。出典つきで引く。
  3. 出典点検（出典点検係と同じ判定部品）と記録（history.jsonl）は、
     オフラインのまま動く。

オンライン追加連装（付け外し出来る追加分。土台にはしない）:
  - 各社の無料API経路（ConversationEngine の既定連装）と AIS API の
    カプセル引きは、「回線がある所での追加の連装」として分けた。
  - 既定では無効。AIS_AGENT_ONLINE=1、または AisAgent(online=True)
    で有効にすると、オフライン基盤で答えられなかった時だけ使う。
  - 無料枠・各社の利用条件の話は、この追加連装を使う場合にだけ
    当てはまる（基本形には関係しない）。

トレーニングの材料の方針（代表の決定、2026-12-18）:
  「創価学会の思想哲学にします」
  完成後のトレーニング（軍師へ委任済み）で使うテキストの土台は、
  日蓮仏教を土台にした創価学会の思想哲学（価値創造・生命の尊厳の
  思想）とする。系譜は、代表の思想の記録どおり、
  釈迦→龍樹→天台智顗→日蓮とする。これは、先の「日蓮仏教をテキストに
  使用します」の上位の定めである（材料の方針の決定であり、
  トレーニングその物は完成後に行う。本書の時点では未実施）。
  能力の記述とは分けて扱う。

正直な線引き:
  - 手元の小モデル（このVMでは Qwen2.5-0.5B、端末側の想定は 1.5B級）
    の力には限りがあり、答えは大きなAIより簡素になる。Muse並みの
    能力で各家庭で教師・友人として動く事は開発目標（2026-12-18、
    代表の言葉）であって、現状ではない。
  - 各社（Gemini・Groq・OpenRouter・Cloudflare）は、追加連装の
    部品として使うだけで、提携・協力関係ではない。
  - 動くのは文章のやり取りだけである。Claude本体のAPI接続はない。

モデル枠（2026-12-18 追加）:
  土台の手元モデルは差し替えられる。指定の方法は local_server の
  モデル枠（環境変数 AIS_AGENT_MODEL → 設定ファイル model.json →
  従来の既定）で、指定しなければ既定は今までどおり。
  公開モデルの検証として、Qwen2.5-1.5B-Instruct の GGUF
  （Qwen 公式配布、Apache-2.0、29言語以上の多言語対応で日本語を含む）
  を models/ に置き、載せ替えてオフラインで動く事を確認した。
  詳細は「モデル枠記録-2026-12-18.md」。

使い方:
  from ais_agent import AisAgent
  agent = AisAgent()              # 既定はオフライン基盤のみ
  res = agent.ask("富士山の高さは？")
"""
import importlib.util
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone

HOME = os.path.expanduser("~")
WS = os.path.join(HOME, "workspace")
HERE = os.path.dirname(os.path.abspath(__file__))
JST = timezone(timedelta(hours=9))

NAME = "あかり（サンクチュアリAIエージェント）"
LINEAGE = ("サンクチュアリAIエージェント改良版"
           "（本家 shared_llm v0.2.0 の実働側の改良・改良第3版）")
FORM = "AIエンジン多連装型（芯＝思考推論エンジン多連装型）"
VERSION = "0.3.0"

DEFAULT_LOG = os.path.join(HERE, "data", "history.jsonl")

# --- 既存部品の読み込み（新規の大規模開発ではなく、既存部品の束ね） ---
sys.path.insert(0, os.path.join(WS, "kuutaru-megacloud"))
from kuutaru_megacloud.conversation import ConversationEngine  # noqa: E402
from kuutaru_megacloud import VirtualCpu  # noqa: E402

_CAPSULE_API_PATH = os.path.join(
    WS, "your_files", "ソフトウェアパソコン軽い版-2026-12-17",
    "パッケージ", "capsule.py")
_SHUTTEN_PATH = os.path.join(
    WS, "your_files", "AIエージェント商品群-2026-12-17",
    "出典点検係", "shutten_tenken.py")
_CAPSULE_WINDOW_PATH = os.path.join(
    WS, "ai-network-app", "capsule-window", "capsule_window.py")
JUTAI_DIR = os.path.join(WS, "jutai-large")
TEXTBOOK_PATH = os.environ.get(
    "AIS_TEXTBOOK_PATH",
    os.path.join(WS, "capsule-ai", "haruka-textbook.json"))

STAGES = ("goun", "kura", "reason", "check", "purify", "root")


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


capsule_api_mod = _load("ais_agent_capsule_api", _CAPSULE_API_PATH)
shutten_mod = _load("ais_agent_shutten", _SHUTTEN_PATH)

SYSTEM_PROMPT = (
    "あなたはサンクチュアリAIエージェント「あかり」です。簡潔で正確に、日本語で答えてください。"
    "参考資料が渡されたら、その内容に基づいて答え、数値や事実は資料の"
    "範囲で述べてください。分からない事は、正直に分からないと言って"
    "ください。出典のない数値や日付を、あるように言わないでください。"
)


class EngineProvider:
    """provider.generate(prompt) の形への橋渡し（タイトル候補の生成用）。

    実体は ConversationEngine の連装で、どの経路で生成したかを last に残す。
    """

    def __init__(self, engine):
        self.engine = engine
        self.last = None

    def generate(self, prompt, model=None):
        res = self.engine.chat([{"role": "user", "content": prompt}])
        self.last = res
        if not res.get("ok"):
            raise RuntimeError(res.get("error", "経路が全て使えませんでした"))
        return res["answer"]


# ---------------------------------------------------------------------------
# 知識の引き（オフライン）：手元の世界カプセル
# ---------------------------------------------------------------------------
_ENDINGS = (
    "について教えてください", "について教えて", "について知りたい",
    "について", "とは何ですか", "とは何", "とは", "の高さはどのくらいですか",
    "の高さは", "はどこですか", "は誰ですか", "はいつですか",
    "を教えてください", "を教えて", "ですか", "ますか", "でしょうか",
)
_PARTICLES = "はがのをにへともからまでより"


def heuristic_titles(question):
    """モデルが使えない時でも候補を出すための、決め打ちの候補生成。

    質問文から丁寧な言い回しと助詞を落とし、主題らしい文字列を候補にする。
    """
    q = re.sub(r"[\s　？?！!。、]", "", question or "")
    changed = True
    while changed:
        changed = False
        for e in _ENDINGS:
            if q.endswith(e) and len(q) > len(e):
                q = q[: -len(e)]
                changed = True
    cands = []
    if len(q) >= 2:
        cands.append(q)
    segs = [s for s in re.split(f"[{_PARTICLES}]", q) if len(s) >= 2]
    for s in sorted(segs, key=len, reverse=True):
        if s not in cands:
            cands.append(s)
    return cands[:3]


class LocalCapsuleSearch:
    """手元の世界カプセル（jawiki.zdot）を、オフラインで引く。

    窓口は capsule_window.py（しおり・ミネルバと同じ窓口）。
    候補の出し方：手元の小モデルにタイトル候補だけを出させる方法と、
    決め打ちの候補生成（heuristic_titles）の併用。当たった記事は
    出典（記事名／データベース名／DOI）つきで返す。
    """

    def __init__(self, title_provider=None, window=None):
        self.title_provider = title_provider
        self._window = window  # テスト用に差し替え可能

    @property
    def window(self):
        if self._window is None:
            self._window = _load("ais_agent_capsule_window",
                                 _CAPSULE_WINDOW_PATH)
        return self._window

    def _candidates(self, question):
        cands = []
        if self.title_provider is not None:
            try:
                for t in capsule_api_mod.extract_titles(
                        question, self.title_provider):
                    if t not in cands:
                        cands.append(t)
            except Exception:
                pass  # モデルが使えなくても決め打ち候補で続ける
        for t in heuristic_titles(question):
            if t not in cands:
                cands.append(t)
        return cands[:5]

    def search(self, question):
        win = self.window
        candidates = self._candidates(question)
        tried = []
        harvest = []
        for t in candidates:
            try:
                res = win.lookup(t)
            except Exception as e:
                tried.append({"title": t, "status": "error",
                              "reason": str(e)[:200]})
                continue
            tried.append({"title": t, "status": res.get("status", "error")})
            if res.get("status") == "found":
                source = res.get("source") or {}
                return {
                    "status": "found", "kind": "capsule", "window": "local",
                    "candidates": candidates, "tried": tried,
                    "title": source.get("article_title", t),
                    "excerpt": res.get("excerpt", ""),
                    "source": source,
                    "citation": capsule_api_mod.make_citation(source),
                }
            for c in res.get("title_candidates") or []:
                if c not in harvest and c not in candidates:
                    harvest.append(c)
        for t in harvest[:3]:  # 題名の候補（部分一致）も一度だけ試す
            try:
                res = win.lookup(t)
            except Exception:
                continue
            tried.append({"title": t, "status": res.get("status", "error")})
            if res.get("status") == "found":
                source = res.get("source") or {}
                return {
                    "status": "found", "kind": "capsule", "window": "local",
                    "candidates": candidates, "tried": tried,
                    "title": source.get("article_title", t),
                    "excerpt": res.get("excerpt", ""),
                    "source": source,
                    "citation": capsule_api_mod.make_citation(source),
                }
        if tried and all(t["status"] == "not_found" for t in tried):
            diagnosis = ("知識の不足（試した候補は全て、手元のカプセルに"
                         "該当の記事がありませんでした）")
        elif any(t["status"] == "error" for t in tried):
            diagnosis = "取得エラーを含む（カプセルの読み取りの問題の可能性があります）"
        else:
            diagnosis = "切り分け不能（候補が出ませんでした）"
        return {"status": "not_found", "kind": "capsule", "window": "local",
                "candidates": candidates, "tried": tried,
                "diagnosis": diagnosis}


# ---------------------------------------------------------------------------
# 知識の引き（オフライン）：手元の教科書群
# ---------------------------------------------------------------------------
def _grams(text):
    t = re.sub(r"[\s　]", "", text or "")
    return {t[i:i + 2] for i in range(max(0, len(t) - 1))}


class TextbookSearch:
    """手元の教科書群（ハルカ教科書群、375章）をキーワードで引く。"""

    def __init__(self, path=TEXTBOOK_PATH):
        self.path = path
        self._chapters = None

    def _load_chapters(self):
        if self._chapters is None:
            with open(self.path, encoding="utf-8") as f:
                self._chapters = json.load(f)
        return self._chapters

    def search(self, question, min_shared=4):
        try:
            chapters = self._load_chapters()
        except Exception as e:
            return {"status": "error", "kind": "textbook",
                    "reason": str(e)[:200]}
        qg = _grams(question)
        best, best_score = None, 0
        for ch in chapters:
            head = (ch.get("bookTitle", "") + ch.get("chapterTitle", "")
                    + ch.get("chapterTitle", ""))
            score = (len(qg & _grams(head)) * 3
                     + len(qg & _grams(ch.get("text", ""))))
            if score > best_score:
                best, best_score = ch, score
        if best is None or best_score < min_shared:
            return {"status": "not_found", "kind": "textbook",
                    "diagnosis": "知識の不足（教科書群に近い章がありませんでした）"}
        book = best.get("bookTitle", "")
        chapter = best.get("chapterTitle", "")
        citation = (f"出典: 教科書『{book}』「{chapter}」章"
                    "／AIS独自編集の教科書群（ハルカ教科書群）")
        return {"status": "found", "kind": "textbook",
                "title": f"{book}「{chapter}」",
                "excerpt": (best.get("text", "") or "")[:800],
                "citation": citation,
                "score": best_score}


# ---------------------------------------------------------------------------
# 芯：思考推論エンジン（多連装型の芯）
# ---------------------------------------------------------------------------
def build_reasoning_engine(use_vcpu=True):
    """思考推論エンジン（jutai-large 現行版）を、全段＝手元の小モデルで組む。

    土台の工場は jutai-large の providers（土台「local」＝端末内の
    llama-server）。仮想CPU（クウタル・メガクラウド）を渡し、6コアの
    仕事が仮想コアの列を通る形にする。
    """
    if JUTAI_DIR not in sys.path:
        sys.path.insert(0, JUTAI_DIR)
    import providers
    from jutai_engine import JutaiEngine, ReasoningEngine, REASONING_VERSION
    engine = JutaiEngine(config={"default_provider": "local"},
                         provider_factory=providers.get_provider)
    vcpu = VirtualCpu() if use_vcpu else None
    stage_providers = {s: "local" for s in STAGES}
    re_engine = ReasoningEngine(
        engine=engine, stage_providers=stage_providers, vcpu=vcpu)
    return re_engine, REASONING_VERSION


def _loaded_model_label():
    """いま llama-server に載っているモデルの表示名。

    モデル枠で差し替えた時に、記録へ実際のモデル名が残るようにする。
    取得できなければ、従来の総称に落とす。
    """
    try:
        import local_server
        loaded = local_server.server_model(timeout=1)
        if loaded:
            return f"手元の小モデル（llama.cpp／{os.path.basename(loaded)}）"
    except Exception:
        pass
    return "手元の小モデル（llama.cpp／Qwen2.5級）"


class ReasoningCore:
    """連装の芯。思考推論エンジンに、段を踏んで考えさせる。

    材料（カプセル・教科書の引き結果）があれば前提として渡し、出典を
    添えさせる。材料が無ければ、エンジン自身の蔵（内の蔵）で回し、
    引けなければ「分からない」が返る（推論エンジンの既定の正直さ）。
    engine はテスト用に差し替え可能（reason を持つ物）。
    """

    def __init__(self, engine=None, use_vcpu=True):
        self._engine = engine
        self._use_vcpu = use_vcpu
        self.version = None

    @property
    def engine(self):
        if self._engine is None:
            self._engine, self.version = build_reasoning_engine(
                use_vcpu=self._use_vcpu)
        return self._engine

    def answer(self, question, knowledge):
        """knowledge は知識の引き結果（dict）。芯の結果を共通の形で返す。"""
        eng = self.engine
        premises, citation = [], None
        if knowledge and knowledge.get("status") == "found":
            material = (
                f"{knowledge.get('title', '')}の材料:\n"
                f"{knowledge.get('excerpt', '')}\n"
                f"{knowledge.get('citation', '')}")
            premises = [material]
            citation = knowledge.get("citation")
        try:
            result = eng.reason(question, premises=premises,
                                citation=citation,
                                stage_providers={s: "local" for s in STAGES})
        except Exception as e:
            return {"ok": False, "error": f"思考推論エンジンが止まりました: {e}"[:300]}
        d = result.to_dict() if hasattr(result, "to_dict") else dict(result)
        info = {
            "version": self.version,
            "unknown": bool(d.get("unknown")),
            "incomplete": bool(d.get("incomplete")),
            "steps": len(d.get("steps") or []),
            "premises": len(d.get("premises") or []),
            "elapsed_ms": d.get("elapsed_ms"),
            "vcpu": bool((d.get("fleet") or {}).get("vcpu")),
        }
        conclusion = (d.get("conclusion") or "").strip()
        if d.get("unknown") or not conclusion:
            return {"ok": False, "reasoning": info,
                    "error": "思考推論エンジンは「分からない」と返しました"}
        return {"ok": True, "answer": conclusion,
                "route": "reasoning-local",
                "provider_name": "思考推論エンジン（十諦論・十識）＋手元の小モデル",
                "model": _loaded_model_label(),
                "reasoning": info}


# ---------------------------------------------------------------------------
# 本体
# ---------------------------------------------------------------------------
class AisAgent:
    """サンクチュアリAIエージェント改良版（思考推論エンジン多連装型）。

    既定はオフライン基盤のみ。online=True（または環境変数
    AIS_AGENT_ONLINE=1）で、オンライン追加連装を有効にする。
    各部品はテスト用に差し替え可能。
    """

    def __init__(self, core=None, fallback_engine=None, online_engine=None,
                 capsule_search=None, textbook_search=None,
                 online=None, log_path=DEFAULT_LOG):
        if online is None:
            online = os.environ.get("AIS_AGENT_ONLINE") == "1"
        self.online = online
        self.core = core or ReasoningCore()
        self.fallback_engine = fallback_engine  # ConversationEngine(routes=["local"])
        self.online_engine = online_engine      # 追加連装（既定連装）
        self._capsule_search = capsule_search
        self._textbook_search = textbook_search
        self.log_path = log_path

    # -- 部品の遅延組み立て ----------------------------------------------
    def _local_engine(self):
        if self.fallback_engine is None:
            self.fallback_engine = ConversationEngine(routes=["local"])
        return self.fallback_engine

    def _api_engine(self):
        if self.online_engine is None:
            self.online_engine = ConversationEngine()
        return self.online_engine

    def _capsule(self):
        if self._capsule_search is None:
            provider = EngineProvider(self._local_engine())
            self._capsule_search = LocalCapsuleSearch(
                title_provider=provider)
        return self._capsule_search

    def _textbook(self):
        if self._textbook_search is None:
            self._textbook_search = TextbookSearch()
        return self._textbook_search

    # -- 知識の引き --------------------------------------------------------
    def _lookup_knowledge(self, question):
        cap = self._capsule().search(question)
        if cap.get("status") == "found":
            return cap
        tb = self._textbook().search(question)
        if tb.get("status") == "found":
            return tb
        # どちらも引けなかった：切り分けはカプセル側の診断を主に残す
        return {"status": "not_found", "kind": None,
                "diagnosis": cap.get("diagnosis", ""),
                "capsule_diagnosis": cap.get("diagnosis", ""),
                "textbook_diagnosis": tb.get("diagnosis", "")}

    def _lookup_knowledge_online(self, question):
        """追加連装：AIS API のカプセル引き（回線がある所だけ）。"""
        provider = EngineProvider(self._api_engine())
        try:
            cap = capsule_api_mod.search_capsule(question, provider)
        except Exception as e:
            return {"status": "error", "kind": "capsule", "window": "api",
                    "reason": str(e)[:200]}
        cap = dict(cap)
        cap["kind"] = "capsule"
        cap["window"] = "api"
        return cap

    # -- 記録 --------------------------------------------------------------
    def _record(self, rec):
        os.makedirs(os.path.dirname(self.log_path), exist_ok=True)
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    # -- 本体 --------------------------------------------------------------
    def ask(self, question):
        """質問を受け、引き→推論（芯）→点検→記録を通して答えを返す。"""
        started = datetime.now(JST)

        # 1. 知識の引き（オフライン：手元のカプセル→教科書群）
        knowledge = self._lookup_knowledge(question)
        mode = "offline"

        # 2. 芯＝思考推論エンジンで考える
        res = self.core.answer(question, knowledge)

        # 3. 芯で完結しなければ、手元の小モデルの素の生成へ（オフライン内）
        attempts = []
        if not res.get("ok"):
            attempts.append({"route": "reasoning-local", "status": "error",
                             "detail": res.get("error", "")[:200]})
            user = question
            if knowledge.get("status") == "found":
                user = (
                    f"質問: {question}\n\n参考資料:\n"
                    f"{knowledge.get('title', '')}の材料:\n"
                    f"{knowledge.get('excerpt', '')}\n"
                    f"{knowledge.get('citation', '')}\n\n"
                    "上の参考資料に基づいて答えてください。")
            res2 = self._local_engine().chat([
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user}])
            attempts.extend(res2.get("attempts", []))
            if res2.get("ok"):
                res = {"ok": True, "answer": res2["answer"],
                       "route": "local",
                       "provider_name": res2.get("provider_name"),
                       "model": res2.get("model"),
                       "reasoning": res.get("reasoning")}
            else:
                attempts.append({"route": "local", "status": "error",
                                 "detail": res2.get("error", "")[:200]})

        # 4. 追加連装（有効な時だけ。オフラインで答えられなかった時の追加分）
        if not res.get("ok") and self.online:
            if knowledge.get("status") != "found":
                cap2 = self._lookup_knowledge_online(question)
                if cap2.get("status") == "found":
                    knowledge = cap2
            user = question
            if knowledge.get("status") == "found":
                user = (
                    f"質問: {question}\n\n参考資料:\n"
                    f"{capsule_api_mod.format_hit(knowledge) if knowledge.get('window') == 'api' else knowledge.get('excerpt', '')}\n\n"
                    "上の参考資料に基づいて答えてください。")
            res3 = self._api_engine().chat([
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user}])
            attempts.extend(res3.get("attempts", []))
            if res3.get("ok"):
                mode = "online_addon"
                res = {"ok": True, "answer": res3["answer"],
                       "route": res3.get("route"),
                       "provider_name": res3.get("provider_name"),
                       "model": res3.get("model"),
                       "reasoning": res.get("reasoning")}

        if not res.get("ok"):
            rec = {
                "ts": started.isoformat(timespec="seconds"),
                "agent": NAME, "version": VERSION, "lineage": LINEAGE,
                "form": FORM, "mode": mode,
                "question": question, "ok": False,
                "error": res.get("error", "答えられませんでした"),
                "attempts": attempts,
                "reasoning": res.get("reasoning"),
                "knowledge": {"status": knowledge.get("status"),
                              "kind": knowledge.get("kind")},
            }
            self._record(rec)
            return rec

        answer = res["answer"].strip()

        # 5. 出典を示せる所は示す（引きの引用を末尾に添える）
        citation = (knowledge.get("citation")
                    if knowledge.get("status") == "found" else None)
        if citation and citation not in answer:
            answer = answer + "\n\n" + citation

        # 6. 出す前に出典点検を通す
        check = shutten_mod.check(answer)

        # 7. 記録を残してから返す
        rec = {
            "ts": started.isoformat(timespec="seconds"),
            "agent": NAME, "version": VERSION, "lineage": LINEAGE,
            "form": FORM, "mode": mode,
            "question": question, "ok": True,
            "route": res.get("route"),
            "provider_name": res.get("provider_name"),
            "model": res.get("model"),
            "attempts": attempts,
            "reasoning": res.get("reasoning"),
            "knowledge": {
                "status": knowledge.get("status"),
                "kind": knowledge.get("kind"),
                "window": knowledge.get("window"),
                "title": knowledge.get("title"),
                "citation": citation,
                "diagnosis": knowledge.get("diagnosis"),
            },
            # 第1版との互換のため、カプセルの時は capsule の節も残す
            "capsule": {
                "status": (knowledge.get("status")
                           if knowledge.get("kind") == "capsule" else None),
                "title": (knowledge.get("title")
                          if knowledge.get("kind") == "capsule" else None),
                "citation": (citation
                             if knowledge.get("kind") == "capsule" else None),
                "diagnosis": knowledge.get("diagnosis"),
            },
            "check": {
                "claims": check["claims"],
                "with_source": check["with_source"],
                "missing_count": check["missing_count"],
                "missing": check["missing"],
            },
            "answer": answer,
        }
        self._record(rec)
        return rec


def format_result(rec):
    """人間向けの整形表示。"""
    lines = []
    if not rec.get("ok"):
        lines.append(f"答えられませんでした: {rec.get('error', '')}")
        return "\n".join(lines)
    lines.append(rec["answer"])
    lines.append("")
    lines.append(f"（回答経路: {rec.get('provider_name')}／{rec.get('model')}）")
    mode = "オフライン基盤" if rec.get("mode") == "offline" else "オンライン追加連装"
    lines.append(f"（形: {rec.get('form')}／{mode}）")
    kn = rec.get("knowledge", {})
    if kn.get("status") == "found":
        src = "世界カプセル" if kn.get("kind") == "capsule" else "教科書群"
        lines.append(f"（知識の引き: {src}「{kn.get('title')}」を引きました）")
    else:
        lines.append(f"（知識の引き: 引けませんでした ― {kn.get('diagnosis', '')}）")
    chk = rec.get("check", {})
    lines.append(
        f"（出典点検: 主張{chk.get('claims')}件／出典あり{chk.get('with_source')}件"
        f"／出典なし{chk.get('missing_count')}件）")
    return "\n".join(lines)


__all__ = ["AisAgent", "ReasoningCore", "LocalCapsuleSearch",
           "TextbookSearch", "EngineProvider", "build_reasoning_engine",
           "heuristic_titles", "format_result",
           "NAME", "LINEAGE", "FORM", "VERSION"]
