# -*- coding: utf-8 -*-
"""
あかり（サンクチュアリAIエージェント）― 改良版（改良第10版）
  旧称「AISエージェント（試作）」から改名（2026-12-18、軍師が命名）。
  改良第10版の変更点（2026-12-19、代表の承認による）:
  1. 点検層に「数値の守り」を追加した。融合実験の記録で、土台
     モデルも学習後のモデルも、資料が無いのに人物の生没年などの
     数字を作って答えた事が確定したため、学習だけに賭けず、
     プログラム側でも止める二重の守りにする物。
  2. 仕組み：質問が数値・年月日・数量などを求める型
     （looks_numeric／numeric_reason、規則ベースで根拠つき）で、
     出典引きで材料が取れていない場合は、生成の前に止めて
     「資料がないので分かりません」に倒す。従来の事実判定
     （looks_factual）をすり抜ける聞き方（「生没年」「何ページ」
     等）が対象。材料が取れている質問は従来どおり答え、答えの
     数値は従来の数値照合で確かめる。止めた理由は記録
     （guard.numeric_reason）に残る。
  改良第9版の変更点（2026-12-19、代表の指示「Qwen他もクウタル
  Pythonコードに再解釈して下さい」による）:
  1. 経路の再解釈：Qwen以外の他の経路（無料API経路＝Gemini／
     Groq／OpenRouter／Cloudflare、手元の出典引き＝Zカプセル
     引き・要点層・教科書群）の呼び出しと受け渡しを、クウタル
     Pythonライブラリ（kuutaru 0.4.0）の経路カプセル（要求・
     材料・応答）として扱う形に再解釈した。設計は kuutaru-python
     の docs/経路の再解釈.md。
  2. 本体側の接続：置き場（capsule_dir／環境変数
     AIS_AGENT_CAPSULE_DIR）が決まっている時だけ、1回の受け渡し
     を経路カプセルとして記録し、記録（rec）に参照を残す。追加
     連装（仮想大規模モデル）へも同じ置き場を渡す。置き場が
     無ければ従来どおり（既定の動きは変えない）。カプセル化の
     失敗で本体は止めない。
  3. 線引き：再解釈は呼び出し方の統一であり、各経路の先の
     モデルの中身を作り替える事ではない。
  改良第8版の変更点（2026-12-19、代表の指示「あかりには、配布品を、
  勧めて下さい。強制はしません。成立点認証システムを勧めて下さい」
  による）:
  1. 「勧める」働きを入れた。部品は recommend.py。勧める対象は
     配布品（世界カプセル＝ウィキペディア全世界版の配布品）と
     成立点認証システムの2つ。会話や質問の流れで関係がある時に
     だけ、提案として一度だけ、目印つきで答えに添える。関係の
     ない場面では出さず、断られたら繰り返さない（強制はしない）。
  2. ネットワークの助け合いの答えに勧めが混ざる場合も、同じ
     目印つきの形でのみ混ざる（本文に溶かさない）。
  改良第7版の変更点（2026-12-19、代表の指示「彼らをネットワーク
  化して下さい」「組み込んで下さい」による）:
  1. 配布したあかり達のネットワーク化を本体へ組み込んだ。部品は
     akari_net.py（プロトコル）と net_client.py（本体側の窓口）。
     軍師側の受け口（ハブ）を中心に、回線がある時だけ同期する。
     手元で答えられなかった質問（守りの unknown）は、利用者が
     設定で有効にしている時だけ助け合いに回り、送り物に溜める
     （外へ出るのは同期の時だけ）。仲間の質問へは本体の ask で
     答える。働きの記録の要約は回数だけ。危険な個体は失効できる
     （同期だけが止まり、家庭内の働きは止まらない）。
  2. 対象の条件（代表の決め）：参加と支えの対象は、あかりを
     採用した場合のみ。採用の確認は接続登録をもって行う。
     既定は全て無効で、外へ送る内容は利用者が決める形。
  改良第6版の変更点（2026-12-19、代表の決定「仮想大規模モデルを
  連装の標準の入口に置き換える」による）:
  1. オンライン追加連装の連装先を、仮想大規模モデル（極大
     メガクラウドソフトウェアエンジン多連装型 v0.2.0、分野毎
     振り分け付き）経由に切り替えた。アダプタ
     （virtual_large.engine_adapter.VirtualLargeEngine）が
     ConversationEngine と同じ受け口で包むため、守り（数値照合・
     内容照合・「分からない」の扱い）と出典点検の流れは従来
     どおりに働く。カプセル引きのタイトル候補生成だけは、従来
     どおり「最初の成功を使う」形が要るため、逐次方式の
     アダプタを別に使う。
  2. 切り替え前の方式へ戻せる：環境変数 AIS_AGENT_ENGINE=legacy
     で、従来の ConversationEngine（無料経路連装）に即座に戻る。
     仮想大規模モデルの読み込みに失敗した時も、自動で従来方式に
     落ちる。
  対象外（従来どおり）：オフライン基盤の芯（思考推論エンジン）と、
  手元の小モデルの素の生成・タイトル候補生成（_local_engine）は
  変えていない。手元経路は出典引きと守りの土台であり、仮想
  大規模モデルの local-grounded 経路と二重になるためである。
  改良第5版の変更点（2026-12-19、代表の指示による対策の実施）:
  1. 出典引きの強化：材料がある時は、数値照合に加えて「内容照合」
     （答えの内容語が材料と重なるか）も点検し、材料と全く重ならない
     答えは出さず材料を示す形に替える。生成が全て止まった時も、
     材料が引けていれば、答えの代わりに材料を出典つきで示す
     （material_only）。芯の結論に混ざる段の内部名の見出しは、
     出す前に取り除く。
  2. 「分からない」の答えに、次の一手の一言を添える。
  改良第4版の変更点（2026-12-18、代表の指示「完成に向けて、
  お願いします」と「無料の大規模モデルと組み合わせる形でも良い。
  選択は軍師に任せる」による）:
  1. 答えの誤りへの備え（守り）：材料が引けない事実の質問には
     生成で埋めず「分からない」と返す。材料がある時は、答えに
     含まれる数値が材料に在るかを照合し、確認できない数値が
     混ざった答えは出さず、材料をそのまま示す形に替える。
  2. 背景への段階的接続の第1段：知識の引きに「要点層」
     （日本語版カプセルの要点層、700記事）を加え、点検の層に
     出典点検係に加えて上の数値照合を置いた。
  3. 無料の大規模モデルとの組み合わせを正式な形にした：回線が
     ある所では、既存の無料経路連装（会話ソフトウェアと共通の
     ConversationEngine。Gemini／Groq／OpenRouter／Cloudflare の
     無料の大規模モデル）を追加連装として使う。重ねては作らない。
     ただし材料の無い事実の質問は、大規模モデルでも出典を
     示せないため、追加連装でも答えず「分からない」に寄せる。
  改良第3版の変更点は、モデル枠（土台の手元モデルを、指定で
  差し替えられる仕組み）の追加。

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
  - 各社の無料API経路と AIS API のカプセル引きは、「回線がある
    所での追加の連装」として分けた。連装の入口は、改良第6版から
    仮想大規模モデル（極大メガクラウド多連装型）を標準とし、
    AIS_AGENT_ENGINE=legacy で従来の ConversationEngine
    （無料経路連装）に戻せる。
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
           "（本家 shared_llm v0.2.0 の実働側の改良・改良第11版）")
FORM = "AIエンジン多連装型（芯＝思考推論エンジン多連装型）"
VERSION = "0.12.0"

# 共通の骨格（2026-12-20、代表の補足）：改造の形は
# 「思考推論エンジン多連装モジュール型」。材料引き・生成・点検の
# 各段をモジュールとして連装し、中心核の思考推論エンジン
# （十諦論エンジン）が統合と点検を担う。しおり（capsule-ai の
# shiori_vlm 接続）と共通の骨格として、段の対応をここに明示する。
PIPELINE = {
    "skeleton": "思考推論エンジン多連装モジュール型",
    "stages": [
        "材料引きモジュール（手元のカプセル・要点層・教科書群／基盤DB）",
        "生成モジュール（手元の小モデル／追加連装）",
        "中心核（思考推論エンジン ReasoningCore：統合と点検）",
        "点検モジュール（数値の守り・内容照合・出典点検）",
        "記録",
    ],
    "core": "思考推論エンジン（十諦論エンジン）",
}

DEFAULT_LOG = os.path.join(HERE, "data", "history.jsonl")

# --- 既存部品の読み込み（新規の大規模開発ではなく、既存部品の束ね） ---
sys.path.insert(0, os.path.join(WS, "kuutaru-megacloud"))
from kuutaru_megacloud.conversation import ConversationEngine  # noqa: E402
from kuutaru_megacloud import VirtualCpu  # noqa: E402

# 仮想大規模モデル（極大メガクラウド多連装型）。読み込めない環境では
# 従来の ConversationEngine に落ちる（切り替えの安全弁）。
sys.path.insert(0, os.path.join(WS, "megacloud-virtual-large"))
try:
    from virtual_large.engine_adapter import VirtualLargeEngine  # noqa: E402
except Exception:  # noqa: BLE001
    VirtualLargeEngine = None

# 主題の歯止め（言い換え吸収つき）。仮想大規模モデル側の部品を
# 共用する。読み込めない環境では歯止めを掛けない（従来どおり）。
try:
    from virtual_large.topic_expand import (  # noqa: E402
        source_on_topic_wide as _vlm_on_topic)
except Exception:  # noqa: BLE001
    _vlm_on_topic = None

# 主題の語（言い換え吸収つき）。芯の材料への厳しい確認用。
try:
    from virtual_large.topic_expand import (  # noqa: E402
        focus_terms_wide as _vlm_focus_wide)
except Exception:  # noqa: BLE001
    _vlm_focus_wide = None


def _knowledge_on_topic(question, knowledge, opinion=False):
    """引けた材料が質問の主題に合っているか（言い換え吸収つき）。

    材料の題名か抜粋の冒頭に、質問の主題の語（またはその言い換え）
    が無ければ、主題を取り違えた材料として扱うための判定。
    歯止めの部品が読み込めない環境では True（従来どおり）。

    予備の判定（意見の質問の時だけ）：VLM 側の主題抽出は事実の
    質問の形に寄せてあるため、意見の質問（「〜について、あなたの
    意見を…」）では主題でない語（「あなた」「意見」等）を拾う
    事がある。その場合は、あかり自身の語の取り出し
    （_question_terms の断片）で、質問の断片のどれかが材料に
    含まれているかでも確かめる。事実の質問では予備判定を使わない
    （歯止めが緩んで、主題違いの材料を通す事故を防ぐため）。
    """
    src = {"title": knowledge.get("title", ""),
           "text": knowledge.get("excerpt", "")}
    if _vlm_on_topic is not None:
        try:
            if _vlm_on_topic(question, src):
                return True
        except Exception:  # noqa: BLE001
            return True
    if not opinion:
        return _vlm_on_topic is None
    hay = "%s\n%s" % (src["title"], src["text"][:800])
    try:
        segs, _, terms = _question_terms(question)
    except Exception:  # noqa: BLE001
        return False
    words = [w for w in list(segs) + list(terms) if len(w) >= 2]
    return any(w in hay for w in words)


def _knowledge_on_topic_strict(question, knowledge):
    """芯（思考推論エンジン）が前提に使う材料への、一段厳しい
    主題の確認（2026-12-21、仮想大規模モデル v0.9.3 と同時）。

    通常の歯止め（_knowledge_on_topic）は抜粋の冒頭800字を
    見るため、汎用記事の本文のどこかに主題の語が偶然ある
    だけでも通してしまう事がある。芯が前提として使う材料には、
    題名か抜粋の冒頭（400字）に、主題の語（言い換え吸収つき）
    がある事を求める。改良第11版の点検で残った改善点
    （「日本で一番大きい湖」で、芯が主題違いの記事「日本」を
    材料に誤答した件）への対策で、判定は芯の内部
    （ReasoningCore.answer）でも掛ける。

    主題が定まらない質問と、判定の部品が読み込めない環境では
    True（従来どおり、厳しい確認は掛けない）。数値の守りには
    触れない。
    """
    if _vlm_focus_wide is None:
        return True
    try:
        terms = _vlm_focus_wide(question)
    except Exception:  # noqa: BLE001
        return True
    if not terms:
        return True
    title = knowledge.get("title", "") or ""
    excerpt = (knowledge.get("excerpt", "") or "")[:400]
    return any(t in title or t in excerpt for t in terms)


def default_engine_kind():
    """追加連装の連装先の切り替え（改良第6版）。

    既定は "vlm"（仮想大規模モデル経由）。環境変数
    AIS_AGENT_ENGINE=legacy で切り替え前の方式
    （ConversationEngine の無料経路連装）に戻せる。
    """
    k = os.environ.get("AIS_AGENT_ENGINE", "vlm").strip().lower()
    return k if k in ("vlm", "legacy") else "vlm"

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
        # 「何キロ」「何人」などの疑問の量り言葉は主題ではないので候補にしない
        if re.match(r"^何(キロ|メートル|センチ|ミリ|グラム|人|個|枚|本|匹|"
                    r"歳|年|月|日|時|分|秒|円|度|回|番|位|％|パーセント)", s):
            continue
        if s not in cands:
            cands.append(s)
    return cands[:3]


_MEASURE_SEG_RE = re.compile(
    r"^何(キロ|メートル|センチ|ミリ|グラム|人|個|枚|本|匹|"
    r"歳|年|月|日|時|分|秒|円|度|回|番|位|％|パーセント)")

# 分類名の言い換え（候補生成の補助）。カプセルの記事名では、
# 質問に出る分類名と別の表記が正題になる事がある（湖→湖沼）。
# 答えを導く物ではなく、引く先の候補を増やすだけの対応表。
# v0.9.3（仮想大規模モデル v0.9.3 と同時）で、仮想大規模モデル側の
# topic_expand の分類名の組に合わせて拡充した。
_CATEGORY_SYNONYMS = {
    "湖": ("湖沼",),
    "沼": ("湖沼",),
    "池": ("湖沼",),
    "川": ("河川",),
    "島": ("島嶼",),
    "海": ("海洋",),
    "砂漠": ("沙漠",),
    "橋": ("橋梁",),
    "山": ("山岳",),
}


def _question_terms(question):
    """質問の断片と主題の名詞を取り出す。

    戻り値: (断片の列, 主題の名詞, 言い換えを含む主題の語の列)。
    主題の名詞は、量り言葉でない最後の断片の、末尾の漢字の
    連なり（例: 「一番大きい湖」→「湖」、「首都」→「首都」）。
    定まらなければ主題の名詞は空文字。
    """
    q = re.sub(r"[\s　？?！!。、]", "", question or "")
    changed = True
    while changed:
        changed = False
        for e in _ENDINGS:
            if q.endswith(e) and len(q) > len(e):
                q = q[: -len(e)]
                changed = True
    segs = [s for s in re.split(f"[{_PARTICLES}]", q) if len(s) >= 2]
    head = ""
    for s in reversed(segs):
        if _MEASURE_SEG_RE.match(s):
            continue
        m = re.search(r"[一-龥]+$", s)
        if m:
            head = m.group(0)
            break
    terms = []
    if head:
        terms.append(head)
        terms.extend(_CATEGORY_SYNONYMS.get(head, ()))
    return segs, head, terms


def derived_candidates(question):
    """質問の構造から導く、追加のタイトル候補（v0.8.0）。

    決め打ち候補（heuristic_titles）だけでは、主題の名詞その物
    （「湖」「首都」）や分類の言い換え（湖沼）、「〜の一覧」の
    形が候補に入らず、正しい記事に届かない事があった。ここで
    足すのは、質問に出ている言葉から機械的に導ける形だけで、
    答えの記事名を当てる物ではない。
    """
    _, head, terms = _question_terms(question)
    out = []
    for t in terms:
        if t not in out:
            out.append(t)
    for t in terms:
        lst = t + "の一覧"
        if lst not in out:
            out.append(lst)
    return out


class LocalCapsuleSearch:
    """手元の世界カプセル（jawiki.zdot）を、オフラインで引く。

    窓口は capsule_window.py（しおり・ミネルバと同じ窓口）。
    候補の出し方：手元の小モデルにタイトル候補だけを出させる方法と、
    決め打ちの候補生成（heuristic_titles）の併用。当たった記事は
    出典（記事名／データベース名／DOI）つきで返す。

    v0.8.0（仮想大規模モデル側の版に合わせた呼び名）で、候補に
    質問の構造から導く形（derived_candidates：主題の名詞・分類の
    言い換え・「〜の一覧」）を足し、引けた記事は最初の一つで
    打ち切らず、主題との関係で順位を付けて一番良い物を返す
    形にした（_rank_found）。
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
        # 質問の構造から導く候補（主題の名詞・分類の言い換え・
        # 「〜の一覧」）も足す（v0.8.0）。
        for t in derived_candidates(question):
            if t not in cands:
                cands.append(t)
        return cands[:9]

    @staticmethod
    def _rank_found(question, hit):
        """引けた記事の優先順位（小さいほど優先、v0.8.0）。

        従来は最初に当たった記事で打ち切っていたため、質問の
        主体その物の汎用記事（「日本」「世界」）が先に当たると、
        主題に合う記事が候補にあっても届かなかった。引けた記事
        を全て集め、主題の名詞との関係で順位を付けてから1つ
        返す。
          0: 複合題（題名に主題の語と別の断片を含む。「日本の
             首都」等。「〜の一覧」は除く）
          1: 主体の記事で、抜粋に主題の語がある（「フランス」
             の抜粋に「首都」等）
          2: 題名に主題の語を含む（「首都」「湖」「湖沼の一覧」）
          3: 抜粋に主題の語がある
          4: その他（従来どおりの先着）
        """
        segs, head, _ = _question_terms(question)
        title = hit.get("title", "") or ""
        excerpt = hit.get("excerpt", "") or ""
        if not head:
            return 4
        if head in title and title != head \
                and not title.endswith("の一覧") \
                and any(s in title for s in segs):
            return 0
        if head in excerpt and any(
                s in title or title in s for s in segs):
            return 1
        if head in title:
            return 2
        if head in excerpt:
            return 3
        return 4

    @staticmethod
    def _strength_found(question, hit):
        """主題への合致の強さ（大きいほど強い、v0.9.3）。

        当初は _rank_found の段の中の細かい順位づけに使う案
        だったが、物差し（ともしび bench_v080）で、順位の
        入れ替わりが汎用記事（「首都」）を主体の記事
        （「フランス」）より先に返す方向に働き、誤った答えの
        採用が増えたため、並び替えには使っていない。
        強さの算出自体は切り分けの材料として残す。
        """
        segs, head, terms = _question_terms(question)
        title = hit.get("title", "") or ""
        excerpt = hit.get("excerpt", "") or ""
        score = 0
        if head:
            if head in title:
                score += 4
            if head in excerpt[:200]:
                score += 2
        for t in terms:
            if t and t != head and t in title:
                score += 2
            if t and t in excerpt:
                score += 1
        for s in segs:
            if len(s) >= 2 and s != head and s in title:
                score += 1
        return score

    def search(self, question):
        win = self.window
        candidates = self._candidates(question)
        tried = []
        harvest = []
        # 引けた記事は打ち切らず全て集め、主題との関係で順位を
        # 付けてから一番良い物を返す（v0.8.0）。
        found = []
        order = 0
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
                found.append((order, {
                    "status": "found", "kind": "capsule", "window": "local",
                    "title": source.get("article_title", t),
                    "excerpt": res.get("excerpt", ""),
                    "source": source,
                    "citation": capsule_api_mod.make_citation(source),
                }))
            order += 1
            for c in res.get("title_candidates") or []:
                if c not in harvest and c not in candidates:
                    harvest.append(c)
        for t in harvest[:3]:  # 題名の候補（部分一致）も一度だけ試す
            try:
                res = win.lookup(t)
            except Exception:
                continue
            if res.get("status") == "found":
                source = res.get("source") or {}
                title = source.get("article_title", t)
                # 関係の薄い記事の掴み損ないを防ぐ：引けた題名が、質問の
                # 主題（候補）と重なる時だけ材料にする。重ならない物は
                # 「引けた」と扱わない（例：「何キロ」の問いに漫画の
                # 題名が部分一致で当たる事故への備え）。
                relevant = (title in question
                            or any(len(c) >= 2 and (c in title or title in c)
                                   for c in candidates))
                if not relevant:
                    tried.append({"title": t, "status": "skipped_irrelevant"})
                    continue
                tried.append({"title": t, "status": "found"})
                found.append((order, {
                    "status": "found", "kind": "capsule", "window": "local",
                    "title": title,
                    "excerpt": res.get("excerpt", ""),
                    "source": source,
                    "citation": capsule_api_mod.make_citation(source),
                }))
                order += 1
                continue
            tried.append({"title": t, "status": res.get("status", "error")})
        if found:
            found.sort(key=lambda p: (self._rank_found(question, p[1]),
                                      p[0]))
            best = found[0][1]
            best["candidates"] = candidates
            best["tried"] = tried
            return best
        if tried and all(t["status"] in ("not_found", "skipped_irrelevant")
                         for t in tried):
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

    def search(self, question, min_shared=4, min_head=2):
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
            head_score = len(qg & _grams(head))
            # 題との重なりが無い章は、本文の共通語だけで当たっても
            # 材料にしない（第5版：当たり外れへの備え。要点層と同じ考え方）
            if head_score < min_head:
                continue
            score = (head_score * 3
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
# 知識の引き（オフライン）：日本語版カプセルの要点層（第4版で追加）
# ---------------------------------------------------------------------------
POINTS_PATH = os.environ.get(
    "AIS_POINTS_PATH",
    os.path.join(WS, "haruka-server", "jawiki_points.json"))


class PointsSearch:
    """日本語版カプセルの要点層（教育向け700記事の要点＋冒頭）を引く。

    ハルカの増幅ブースターで作られた要点層（jawiki_points.json）を、
    あかり側でも引けるようにした物（背景接続の第1段）。各記事には
    出典（記事名／Zカプセル日本語版／DOI）が付いている。まずタイトル
    候補の一致を試し、次にタイトル・要点・冒頭とのグラム照合で引く。
    関係の薄い記事を掴まないよう、タイトルとの重なりが無い物は
    当たりにしない。
    """

    def __init__(self, path=POINTS_PATH):
        self.path = path
        self._entries = None
        self._by_title = None

    def _load(self):
        if self._entries is None:
            with open(self.path, encoding="utf-8") as f:
                self._entries = json.load(f)
            self._by_title = {e.get("title", ""): e for e in self._entries}
        return self._entries

    def _hit(self, entry, via, score=None):
        points = "、".join(entry.get("points") or [])
        excerpt = (entry.get("lead", "") or "")[:700]
        if points:
            excerpt = (excerpt + "\n要点: " + points)[:900]
        return {"status": "found", "kind": "points", "window": "local",
                "title": entry.get("title", ""), "excerpt": excerpt,
                "citation": entry.get("source", ""),
                "via": via, "score": score}

    def search(self, question):
        try:
            entries = self._load()
        except Exception as e:
            return {"status": "error", "kind": "points",
                    "reason": str(e)[:200]}
        for t in heuristic_titles(question):
            e = self._by_title.get(t)
            if e is not None:
                return self._hit(e, via="title")
        qg = _grams(question)
        best, best_score, best_title = None, 0, 0
        for e in entries:
            tg = _grams(e.get("title", ""))
            title_score = len(qg & tg)
            score = (title_score * 4
                     + len(qg & _grams(" ".join(e.get("points") or [])))
                     + min(len(qg & _grams(e.get("lead", ""))), 20))
            if score > best_score:
                best, best_score, best_title = e, score, title_score
        if best is None or best_score < 8 or best_title < 2:
            return {"status": "not_found", "kind": "points",
                    "diagnosis": "知識の不足（要点層に近い記事がありませんでした）"}
        return self._hit(best, via="grams", score=best_score)


# ---------------------------------------------------------------------------
# 守り：答えの誤りへの備え（第4版で追加）
# ---------------------------------------------------------------------------
# 線引き：
# - 出典つきで返せる範囲＝手元の材料（カプセル／要点層／教科書、または
#   追加連装のカプセル引き）が引けていて、答えの数値が材料で照合できる時。
# - 返せない範囲＝材料が引けていないのに、数値・日付・固有名詞などの
#   事実を問う質問。生成で埋めず「分からない」と返す（追加連装の
#   大規模モデルでも、出典を示せない事実は同じ扱いにする）。
# - 事実を問わない相談・雑談は、材料が無くても答えてよいが、
#   出典の無い一般的な答えである事を記録に残す。
_FACTUAL_PATTERNS = (
    r"高さ|標高|全長|長さ|幅|深さ|重さ|面積|体積|距離|速さ|温度|人口|値段|価格|料金|年代|世紀",
    r"いくつ|何人|何個|何枚|何本|何匹|何歳|何年|何月|何日|何時|何分|何秒|何メートル|何キロ|何センチ|何ミリ|何グラム|何円|何度|何％|何パーセント|何回|何番|何位",
    r"誰|どこ|いつ|どの国|何という|名前は|首都|作者|作曲者|発明|発見者|設立|創立|生まれ|亡くな",
)


def looks_factual(question):
    """数値・日付・固有名詞などの事実を問う質問かどうか（守りの線引き）。"""
    q = question or ""
    return any(re.search(p, q) for p in _FACTUAL_PATTERNS)


_PRIVATE_FACT_RE = re.compile(
    r"(私|うち|僕|俺)の(飼い|ペット|猫|犬|家族|母|父|兄|弟|姉|妹|子供|家|"
    r"住所|電話|車|体重|身長)")


def is_private_fact(question):
    """本人・家庭だけの事実（飼い猫の体重など）を問う質問かどうか。

    公開の材料（百科事典・教科書）では原理的に答えられないため、
    一般論の記事が引けても材料として扱わないための線引き。
    """
    return bool(_PRIVATE_FACT_RE.search(question or ""))


# ---------------------------------------------------------------------------
# 質問の種類の判定（改良第11版）：事実／意見／個人的な事で答え方を分ける
# ---------------------------------------------------------------------------
# 2026-12-20 の実測で、意見を聞かれた質問（基盤DBの設計への意見）
# に対して、生成が止まった受け皿が関係の薄い記事の材料提示に
# 倒れ、意見への答えになっていない事が確認された。質問の種類を
# 先に判定し、意見の質問では「意見として答える／材料は考える
# 材料として示す／材料が無ければ意見を述べない」を分ける。
# 判定は規則ベースで、当たった型と理由を記録に残す（数値の守りと
# 同じ考え方）。
_OPINION_PATTERNS = (
    (r"意見を(聞|教え|述べ|言っ|もら)", "意見を直接求める形"),
    (r"あなたの(意見|考え)", "相手の意見・考えを求める形"),
    (r"どう思(い|う|われ)", "どう思うかを求める形"),
    (r"どう考え(ます|てい)", "どう考えるかを求める形"),
    (r"考えを(聞|教え)", "考えを聞く形"),
    (r"と思いますか", "〜と思いますか（意見を求める形）"),
    (r"賛成ですか|反対ですか|賛成か反対", "賛否を求める形"),
    (r"べきだと思|べきでしょ", "べき論を求める形"),
    (r"(方|ほう)が(いい|良い)と思", "良し悪しを求める形"),
    (r"感想を(聞|教え)", "感想を求める形"),
)


def classify_question_type(question):
    """質問の種類（fact／opinion／personal／other）を判定する。

    戻り値: {"type": 種類, "reasons": [当たった規則の説明]}
    順序は personal → opinion → fact → other。意見の聞き方には
    事実の語が混ざる事があるため、意見を事実より先に見る。
    """
    q = question or ""
    if is_private_fact(q):
        return {"type": "personal",
                "reasons": ["personal: 本人・家庭だけの事実"]}
    for pat, why in _OPINION_PATTERNS:
        if re.search(pat, q):
            return {"type": "opinion", "reasons": ["opinion: " + why]}
    if looks_factual(q) or looks_numeric(q):
        return {"type": "fact",
                "reasons": ["fact: 事実・数値を問う形"]}
    return {"type": "other",
            "reasons": ["other: 事実・意見・個人的な事のどれにも"
                        "当たらない"]}


# ---------------------------------------------------------------------------
# 数値の守り（第10版で追加）：数値を求める型の質問は、材料が無ければ止める
# ---------------------------------------------------------------------------
# 融合実験の記録（2026-12-19）で、土台モデルも学習後のモデルも、
# 資料が無いのに人物の生没年などの数字を作って答えた事が確定した。
# 学習（学習ペア第2版）だけに賭けず、プログラム側でも止める二重の
# 守りにするための判定。規則ベースで、当たった型と理由を記録に残す。
# 従来の事実判定（looks_factual）は「高さ・人口」のような語の有無で
# 線を引くため、「生没年」「何ページ」のような聞き方をすり抜ける。
# ここは「答えに数字が要るかどうか」で線を引き直す物。
# 考え方は仮想大規模モデルの分野振り分け（fields.py）の規則＋根拠の
# 形に倣う。
_NUMERIC_PATTERNS = (
    (r"生没年|生年|没年|享年", "人物の生没年など、年を数字で問う形"),
    (r"何年|何月|何日|何時|何分|何秒|何年度", "年月日・時刻を数字で問う形"),
    (r"何人|何名|何個|何枚|何本|何冊|何ページ|何話|何回|何軒|何社|"
     r"何両|何階|何位|何番|何代", "数量を数字で問う形"),
    (r"何歳|何メートル|何キロ|何センチ|何ミリ|何グラム|何トン|"
     r"何円|何度|何％|何パーセント|何割|何倍", "数値・単位を問う形"),
    (r"いくつ|いくら", "数量・金額を問う形"),
    (r"高さ|標高|全長|長さ|幅|深さ|重さ|身長|体重|面積|体積|距離|"
     r"速さ|温度|人口|値段|価格|料金|ページ数|字数",
     "量・寸法を問う形（答えに数字が要る）"),
    (r"年代|世紀", "年代を問う形（答えに数字が要る）"),
    (r"いつ", "時期を問う形（答えに年月日が要る）"),
)


def numeric_reason(question):
    """数値を求める型の質問なら、当たった型の理由を返す（無ければ None）。

    判定は規則ベース。理由は記録（guard.numeric_reason）に残し、
    なぜ止めたかを後から確かめられる形にする。
    """
    q = question or ""
    for pat, why in _NUMERIC_PATTERNS:
        if re.search(pat, q):
            return why
    return None


def looks_numeric(question):
    """答えに数値・年月日・数量が要る型の質問かどうか（数値の守り）。"""
    return numeric_reason(question) is not None


_NUM_RE = re.compile(r"[0-9０-９]+(?:[.,][0-9０-９]+)?")
_ZEN_NUM = str.maketrans("０１２３４５６７８９．，", "0123456789.,")


def extract_numbers(text):
    """文面から数値を取り出し、float の集合で返す（桁区切り・全角を正す）。"""
    out = set()
    for m in _NUM_RE.finditer(text or ""):
        s = m.group(0).translate(_ZEN_NUM).replace(",", "")
        try:
            out.add(float(s))
        except ValueError:
            pass
    return out


def _num_grounded(n, pool):
    for m in pool:
        if n == m:
            return True
        # 材料の小数（例 3775.56）を四捨五入した整数で答えるのは許す
        if m != int(m) and round(m) == n:
            return True
        if n != int(n) and round(n) == m:
            return True
    return False


def ungrounded_numbers(answer, material_text, question=""):
    """答えに含まれ、材料にも質問にも無い数値を挙げる（数値照合）。

    照合は数字の一致と四捨五入までで、漢数字（例：三千）や単位換算
    （メートル⇔キロメートル）は対象外（限界として記録に残す）。
    """
    pool = extract_numbers(material_text) | extract_numbers(question)
    return sorted(a for a in extract_numbers(answer)
                  if not _num_grounded(a, pool))


# ---------------------------------------------------------------------------
# 守り（第5版で追加）：内容照合と、段の内部名の除去
# ---------------------------------------------------------------------------
_CONTENT_TOKEN_RE = re.compile(r"[一-龯ァ-ヶーA-Za-z]{2,}")


def content_tokens(text):
    """文面から内容語（漢字・カタカナ・英字の2文字以上の連なり）を取る。

    助詞などの文法の語は含めないため、「です／ます」の一致では
    重なりにならない。数値は数値照合の側で扱うので、ここでは扱わない。
    """
    return set(_CONTENT_TOKEN_RE.findall(text or ""))


def material_overlap(answer, material_text):
    """答えの内容語のうち、材料と重なる物の数を返す（内容照合）。

    材料があるのに、答えの内容語が材料と1つも重ならない時は、
    材料に基づいて答えたとは言えない（的外れな生成の疑い）。
    言い換えの幅を考え、判定は「重なりゼロ」の時だけに使う。
    """
    at = content_tokens(answer)
    if not at:
        return 0
    return len(at & content_tokens(material_text))


_STAGE_LABELS = ("五蘊", "蔵", "三諦", "点検", "清浄", "根本")
_STAGE_LEAK_RES = (
    # 行頭の【五蘊】／［蔵の段］のような見出し
    re.compile(r"(?m)^[ \t]*(?:【|［|\[)(?:" + "|".join(_STAGE_LABELS) +
               r")(?:の段|の層)?(?:】|］|\])[ \t]*[:：]?[ \t]*"),
    # 行頭の「五蘊：」「蔵の段：」のような見出し
    re.compile(r"(?m)^[ \t]*(?:" + "|".join(_STAGE_LABELS) +
               r")(?:の段|の層)[ \t]*[:：][ \t]*"),
)


def clean_stage_leaks(text):
    """芯の結論に混ざる段の内部名の見出しを取り除く。

    対象は行頭の見出し形だけ。本文の途中で思想の語として出る
    五蘊・三諦などは、材料の内容であり得るため触らない。
    戻り値は (整えた文, 取り除いた数)。
    """
    out = text or ""
    removed = 0
    for rx in _STAGE_LEAK_RES:
        out, n = rx.subn("", out)
        removed += n
    return out.strip(), removed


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
            # 芯の内部の材料への主題の確認（v0.9.3）: 呼び出し側の
            # 歯止めをすり抜けた材料でも、芯が前提として使う前に
            # 一段厳しい確認（題名か抜粋の冒頭に主題の語）を
            # 掛ける。合わなければ、材料なし（エンジン自身の
            # 蔵で回し、引けなければ「分からない」）として扱う。
            if not _knowledge_on_topic_strict(question, knowledge):
                knowledge = {"status": "not_found",
                             "diagnosis": "芯の主題の確認で、材料と"
                                          "して扱いませんでした"}
            else:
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
                 capsule_search=None, textbook_search=None, points_search=None,
                 online=None, log_path=DEFAULT_LOG, engine_kind=None,
                 net_client=None, recommender=None, capsule_dir=None):
        if online is None:
            online = os.environ.get("AIS_AGENT_ONLINE") == "1"
        self.online = online
        # 連装先の切り替え（改良第6版）: "vlm"（既定）／"legacy"
        self.engine_kind = engine_kind or default_engine_kind()
        self._title_engine = None
        # online_engine が外から渡された時は、その指定を最優先する
        # （テストの差し替えや、呼び出し側の明示指定を壊さないため）
        self._online_engine_injected = online_engine is not None
        self.core = core or ReasoningCore()
        self.fallback_engine = fallback_engine  # ConversationEngine(routes=["local"])
        self.online_engine = online_engine      # 追加連装（既定連装）
        self._capsule_search = capsule_search
        self._textbook_search = textbook_search
        self._points_search = points_search
        # 検索器が外から差し替えられているか（テスト等）。差し替え
        # られている時は、基盤DB経由の引き（実物の検索器を使う）
        # は使わない（見本の振る舞いを壊さないため）。
        self._searchers_injected = any(
            x is not None for x in (capsule_search, textbook_search,
                                   points_search))
        self.log_path = log_path
        # ネットワーク窓口（改良第7版）。None は未注入で、使う時に
        # 既定の置き場（data/net）から組み立てる。False で恒常無効。
        # 注入された時も、仲間の質問への答え方として本体の ask を結ぶ。
        self._net_client = net_client
        if net_client is not None and net_client is not False:
            bind = getattr(net_client, "bind_agent", None)
            if bind is not None:
                bind(self.ask)
        # 勧める働き（改良第8版）。recommender は注入された部品
        # （False で恒常無効）。未注入の時は、使う時に既定の置き場
        # （data/recommend_state.json）から組み立てる。
        self._recommender_injected = recommender
        self._recommender_cache = None
        # 経路の再解釈（2026-12-19、代表の指示）：経路カプセルの
        # 置き場。None の時は環境変数 AIS_AGENT_CAPSULE_DIR を見る。
        # どちらも無ければカプセル化はしない（従来どおりの動き）。
        # 置き場が決まっている時は、知識の引き（材料）と答えの
        # 受け渡しを、クウタルの経路カプセルとして記録し、追加
        # 連装（仮想大規模モデル）側にも同じ置き場を渡す。
        if capsule_dir is None:
            capsule_dir = os.environ.get("AIS_AGENT_CAPSULE_DIR") or None
        self.capsule_dir = capsule_dir
        self._capsule_store_cache = None

    # -- 部品の遅延組み立て ----------------------------------------------
    def _local_engine(self):
        if self.fallback_engine is None:
            self.fallback_engine = ConversationEngine(routes=["local"])
        return self.fallback_engine

    def _api_engine(self):
        """オンライン追加連装の本体（改良第6版で仮想大規模モデルへ）。

        既定は仮想大規模モデル経由（分野毎の振り分け＋出典優先の
        統合）。engine_kind="legacy" の時と、仮想大規模モデルが
        読み込めない時は、従来の ConversationEngine を使う。
        """
        if self.online_engine is None:
            if self.engine_kind == "vlm" and VirtualLargeEngine is not None:
                # 経路の再解釈：置き場が決まっている時は、追加連装
                # 側の経路の受け渡しも同じ置き場の経路カプセルで
                # 包む（包まない時は従来どおり）。
                if self.capsule_dir:
                    self.online_engine = VirtualLargeEngine(
                        capsule_dir=self.capsule_dir)
                else:
                    self.online_engine = VirtualLargeEngine()
            else:
                self.online_engine = ConversationEngine()
        return self.online_engine

    def _api_title_engine(self):
        """追加連装側のカプセル引きで、タイトル候補を出すための受け口。

        タイトル候補の生成は「最初の成功を使う」従来の形が要る
        （並列＋統合では、経路ごとの候補の違いが「食い違い」に
        なって候補が定まらないため）。また分野毎の振り分けを
        効かせると、候補生成の指示文その物が分野判定に掛かり、
        経路が質問へ直接答えて候補にならない事が実走で分かった。
        そのため仮想大規模モデル経由の時は、逐次方式＋分野
        振り分けなしのアダプタを使い、従来方式の時は
        _api_engine と同じ物を使う。online_engine が外から
        渡されている時は、そのエンジンをそのまま使う（従来の
        振る舞いの維持と、テストの差し替えを壊さないため）。
        """
        if self._title_engine is None:
            if self._online_engine_injected:
                self._title_engine = self.online_engine
            elif self.engine_kind == "vlm" and VirtualLargeEngine is not None:
                self._title_engine = VirtualLargeEngine(
                    mode="sequential", field_routing=False,
                    capsule_dir=self.capsule_dir)
            else:
                self._title_engine = self._api_engine()
        return self._title_engine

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

    def _points(self):
        if self._points_search is None:
            self._points_search = PointsSearch()
        return self._points_search

    # -- 知識の引き --------------------------------------------------------
    def _lookup_knowledge(self, question):
        # v0.9.3: 事実の質問では、最初に引けた材料が主題違いなら
        # それで打ち切らず、次の検索器も試す（主題違いの汎用記事が
        # 先に当たると、主題に合う要点層・教科書群の材料に届かない
        # ため）。事実以外の質問では従来どおり最初の引けた物を使う
        # （ask 側の歯止めと芯の厳しい確認が後段で守る）。
        factual_q = looks_factual(question) \
            or numeric_reason(question) is not None
        skipped = []
        results = {}
        for name, searcher in (("capsule", self._capsule),
                               ("points", self._points),
                               ("textbook", self._textbook)):
            hit = searcher().search(question)
            results[name] = hit
            if hit.get("status") != "found":
                continue
            if factual_q and not _knowledge_on_topic(question, hit):
                skipped.append({"title": hit.get("title"),
                                "kind": hit.get("kind")})
                continue
            if skipped:
                hit = dict(hit)
                hit["skipped_off_topic"] = skipped
            return hit
        cap, pts, tb = (results["capsule"], results["points"],
                        results["textbook"])
        # どれも引けなかった：切り分けはカプセル側の診断を主に残す
        return {"status": "not_found", "kind": None,
                "diagnosis": cap.get("diagnosis", ""),
                "capsule_diagnosis": cap.get("diagnosis", ""),
                "points_diagnosis": pts.get("diagnosis", ""),
                "textbook_diagnosis": tb.get("diagnosis", ""),
                "skipped_off_topic": skipped}

    def _lookup_knowledge_basedb(self, question):
        """基盤DB（basedb）経由の引き（改良第11版）。

        材料標準化の集約先である基盤DB（世界カプセル→要点層→
        教科書群。主題の歯止めは言い換え吸収つき）から引く。
        検索器が差し替えられている時と、環境変数
        AIS_AGENT_BASEDB=0 の時は使わない。引けなければ None。
        """
        if self._searchers_injected:
            return None
        if os.environ.get("AIS_AGENT_BASEDB", "1") == "0":
            return None
        try:
            from virtual_large import basedb
            res = basedb.search(question)
        except Exception:  # noqa: BLE001
            return None
        if res.get("status") != "found" or not res.get("sources"):
            return None
        s = res["sources"][0]
        kind = {"capsule": "capsule", "points": "points",
                "textbook": "textbook"}.get(s.get("layer"), "capsule")
        return {"status": "found", "kind": kind, "window": "basedb",
                "title": s.get("title", ""), "excerpt": s.get("text", ""),
                "citation": s.get("citation", ""),
                "diagnosis": "基盤DB経由で引きました",
                "basedb_tried": res.get("tried")}

    def _lookup_knowledge_online(self, question):
        """追加連装：AIS API のカプセル引き（回線がある所だけ）。"""
        provider = EngineProvider(self._api_title_engine())
        try:
            cap = capsule_api_mod.search_capsule(question, provider)
        except Exception as e:
            return {"status": "error", "kind": "capsule", "window": "api",
                    "reason": str(e)[:200]}
        cap = dict(cap)
        cap["kind"] = "capsule"
        cap["window"] = "api"
        return cap

    # -- ネットワーク（改良第7版） -----------------------------------------
    def _net(self):
        """ネットワーク窓口。組み立てに失敗したら None（本体は止めない）。

        既定は全て無効で、利用者が data/net/net_config.json で有効に
        した種類だけが動く。外へ送る内容は利用者が決める形。
        """
        if self._net_client is None:
            try:
                from net_client import NetClient
                self._net_client = NetClient(log_path=self.log_path)
                self._net_client.bind_agent(self.ask)
            except Exception:  # noqa: BLE001
                self._net_client = False
        return self._net_client or None

    def net_status(self):
        net = self._net()
        if net is None:
            return {"enabled": False, "available": False}
        st = net.status()
        st["available"] = True
        return st

    def net_sync(self, hub=None):
        """回線がある時に、溜めた物を送り、更新・質問・答えを受ける。"""
        net = self._net()
        if net is None:
            raise RuntimeError("ネットワーク窓口が使えません")
        return net.sync(hub)

    def net_answer_pending(self):
        """同期で引き受けた仲間の質問に答えて、送り物に溜める。"""
        net = self._net()
        if net is None:
            raise RuntimeError("ネットワーク窓口が使えません")
        return net.answer_pending()

    def net_answers(self):
        """仲間から届いた答え（自分の質問と組）の一覧。"""
        net = self._net()
        return net.answers() if net is not None else []

    def net_queue_work_summary(self, period=None):
        """働きの記録の要約（回数だけ）を送り物に溜める。"""
        net = self._net()
        return net.queue_work_summary(period) if net is not None else None

    # -- 勧める働き（改良第8版） -------------------------------------------
    def _recommender(self):
        """勧めの部品。組み立てに失敗したら None（本体は止めない）。"""
        if self._recommender_injected is not None:
            return self._recommender_injected or None
        if self._recommender_cache is None:
            try:
                from recommend import Recommender
                self._recommender_cache = Recommender()
            except Exception:  # noqa: BLE001
                self._recommender_cache = False
        return self._recommender_cache or None

    def _note_user_message(self, text):
        """直前の勧めへの反応（断り等）を、勧めの部品へ記録する。"""
        rec = self._recommender()
        if rec is not None:
            try:
                rec.note_user_message(text)
            except Exception:  # noqa: BLE001
                pass

    def _suggest(self, question):
        """質問に関係する勧めがあれば、その塊を返す（無ければ None）。

        勧めは強制しない：関係がある時に一度だけ、目印つきで
        添えるだけ。部品側の都合で本体は止めない。
        """
        rec = self._recommender()
        if rec is None:
            return None
        try:
            return rec.suggest(question)
        except Exception:  # noqa: BLE001
            return None

    def recommend_status(self):
        rec = self._recommender()
        if rec is None:
            return {"available": False, "items": {}, "pending": None}
        st = rec.status()
        st["available"] = True
        return st

    # -- 経路カプセル（経路の再解釈、2026-12-19） -------------------------
    def _capsule_store(self):
        """経路カプセルの置き場。使わない設定なら None。

        置き場（capsule_dir／環境変数 AIS_AGENT_CAPSULE_DIR）が
        決まっている時だけ組み立てる。組み立てに失敗しても本体は
        止めない（ネットワーク窓口・勧めの部品と同じ扱い）。
        """
        if not self.capsule_dir:
            return None
        if self._capsule_store_cache is None:
            try:
                sys.path.insert(
                    0, os.path.join(WS, "kuutaru-python", "src"))
                from kuutaru import RouteCapsuleStore
                self._capsule_store_cache = RouteCapsuleStore(
                    self.capsule_dir)
            except Exception:  # noqa: BLE001
                self._capsule_store_cache = False
        return self._capsule_store_cache or None

    def _store_exchange_capsules(self, question, knowledge, answer,
                                 route, model=None):
        """1回の受け渡しを経路カプセルとして記録し、参照を返す。

        要求（質問）・材料（引けた時だけ）・応答（答え）を、
        クウタルの経路カプセルとして格納する。記録の都合で本体は
        止めない。戻り値は記録（rec）へ添える参照の辞書で、
        使わない設定・失敗の時は None。
        """
        store = self._capsule_store()
        if store is None:
            return None
        try:
            refs = {"request": store.put_request(
                route or "akari",
                [{"role": "user", "content": question}],
                source="あかり（ais-agent）")}
            if knowledge and knowledge.get("status") == "found":
                refs["material"] = store.put_material(
                    knowledge.get("kind") or "local",
                    {"title": knowledge.get("title", ""),
                     "citation": knowledge.get("citation", ""),
                     "text": knowledge.get("excerpt", "")})
            refs["response"] = store.put_response(
                route or "akari",
                {"text": answer or "", "model": model, "status": "ok"},
                source="あかり（ais-agent）／%s" % (route or ""),
                material_names=([refs["material"]]
                                if refs.get("material") else []),
                request_name=refs["request"])
            return refs
        except Exception:  # noqa: BLE001
            return None

    # -- 記録 --------------------------------------------------------------
    def _record(self, rec):
        os.makedirs(os.path.dirname(self.log_path), exist_ok=True)
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    # -- 本体 --------------------------------------------------------------
    def ask(self, question):
        """質問を受け、引き→推論（芯）→点検（守り含む）→記録を通して答える。"""
        started = datetime.now(JST)

        # 改良第8版：直前に勧めを出していたら、この発話はその反応
        # として記録する（断られたら、その対象は二度と出さない）。
        self._note_user_message(question)

        # 1. 知識の引き（オフライン：手元のカプセル→要点層→教科書群）
        knowledge = self._lookup_knowledge(question)
        # v0.9.3: 引きの段階で主題違いとして見送った材料は、
        # 記録の off_topic に引き継ぐ（ask 側の歯止めで弾いた
        # 場合と同じ形で、記録から理由が追えるように）。
        lookup_skipped = knowledge.get("skipped_off_topic") or []
        mode = "offline"
        factual = looks_factual(question)
        # 数値の守り（第10版）：数値を求める型の質問も、事実の質問と
        # 同じく、材料が無ければ生成で埋めない。事実判定をすり抜ける
        # 聞き方（生没年・何ページ等）を、ここで一緒に止める。
        nreason = numeric_reason(question)
        numeric = nreason is not None
        needs_material = factual or numeric
        attempts = []

        # 改良第11版：質問の種類（事実／意見／個人的な事）で
        # 答え方を分けるための判定。当たった規則は記録に残す。
        qtype_info = classify_question_type(question)
        qtype = qtype_info["type"]

        # 守り：本人・家庭だけの事実は、公開の材料では答えられない。
        # 一般論の記事が引けていても、材料として扱わない。
        if factual and is_private_fact(question):
            knowledge = {"status": "not_found", "kind": None,
                         "diagnosis": "個人的な事実のため、手元の公開資料"
                                      "では分かりません"}

        # 改良第11版：主題の歯止め（言い換え吸収つき）。引けた
        # 材料が質問の主題と合っていなければ、材料として扱わない
        # （関係の薄い記事が、答えの根拠や材料提示に化ける事故の
        # 対策。2026-12-20 の意見の質問での実測を受けた物）。
        # v0.9.3: 対象を「その他（other）」にも広げた。種類判定が
        # 事実に当たらない聞き方（例：「日本で一番大きい湖は
        # 何ですか？」は other になる）では歯止め自体が掛からず、
        # 主題違いの材料が芯へ渡る隙間があったため。other では
        # 材料が無くても生成は続く（「分からない」には倒さない）
        # ため、歯止めを広げても答え方の線は変わらない。
        off_topic = lookup_skipped[0] if lookup_skipped else None
        if knowledge.get("status") == "found" \
                and qtype in ("fact", "opinion", "other"):
            if not _knowledge_on_topic(question, knowledge,
                                       opinion=(qtype == "opinion")):
                off_topic = {"title": knowledge.get("title"),
                             "kind": knowledge.get("kind")}
                knowledge = {"status": "not_found", "kind": None,
                             "diagnosis": "引けた材料が質問の主題と"
                                          "合わなかったため、材料として"
                                          "扱いませんでした"}

        # 改良第11版：基盤DB経由の引き（材料標準化の集約先）。
        # 手元の引きで引けなかった時に、基盤DBからも引く
        # （主題の歯止め・層の順は基盤DB側に揃える）。
        # v0.9.3: 基盤DB側の歯止め（言い換え吸収・800字）を通った
        # 材料でも、事実・その他の質問では芯の厳しい確認
        # （題名か冒頭400字）を通らなければ採用しない。
        if knowledge.get("status") != "found" \
                and (needs_material or qtype == "opinion"):
            kb = self._lookup_knowledge_basedb(question)
            if kb is not None:
                if qtype in ("fact", "other") \
                        and not _knowledge_on_topic_strict(question, kb):
                    kb = None
                else:
                    knowledge = kb

        # 守り：材料が引けていない事実の質問は、生成で埋めない。
        # 追加連装が有効な時だけ、先に追加連装側の引きを試す。
        # v0.9.3: 追加連装側の材料にも主題の歯止めを掛ける
        # （従来は無条件に採用しており、芯へ渡る材料の確認に
        # 隙間があった）。
        if knowledge.get("status") != "found" and needs_material \
                and self.online:
            cap2 = self._lookup_knowledge_online(question)
            if cap2.get("status") == "found" \
                    and _knowledge_on_topic(
                        question, cap2,
                        opinion=(qtype == "opinion")):
                knowledge = cap2

        res = {"ok": False}
        if knowledge.get("status") == "found" or not needs_material:
            # 2. 芯＝思考推論エンジンで考える
            res = self.core.answer(question, knowledge)

        # 3. 芯で完結しなければ、手元の小モデルの素の生成へ（オフライン内）
        if not res.get("ok") and (knowledge.get("status") == "found"
                                  or not needs_material):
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
            if qtype == "opinion":
                # 改良第11版：意見の質問は、意見として答える形に寄せる
                user = ("意見を求められている質問です。事実の回答では"
                        "なく、あなたの意見として、意見である事が"
                        "分かる言い方で答えてください。\n\n" + user)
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
        #    無料の大規模モデル（無料経路連装）も、材料の無い事実の質問には
        #    使わない（出典を示せないため。守りの線引きは連装でも同じ）。
        if not res.get("ok") and self.online and (
                knowledge.get("status") == "found" or not needs_material):
            if knowledge.get("status") != "found":
                cap2 = self._lookup_knowledge_online(question)
                if cap2.get("status") == "found" \
                        and _knowledge_on_topic(
                            question, cap2,
                            opinion=(qtype == "opinion")):
                    knowledge = cap2
            user = question
            if knowledge.get("status") == "found":
                user = (
                    f"質問: {question}\n\n参考資料:\n"
                    f"{capsule_api_mod.format_hit(knowledge) if knowledge.get('window') == 'api' else knowledge.get('excerpt', '')}\n\n"
                    "上の参考資料に基づいて答えてください。")
            if qtype == "opinion":
                user = ("意見を求められている質問です。事実の回答では"
                        "なく、あなたの意見として、意見である事が"
                        "分かる言い方で答えてください。\n\n" + user)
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

        # 強化（第5版）：生成が全て止まっても、材料が引けていれば、
        # 失敗で終わらせず、材料その物を示す（出典は後段で添える）。
        # 材料に基づいて答える流れを、最後まで材料側に寄せるための受け皿。
        # 改良第11版：意見の質問では、材料の丸出しを答えにしない。
        # 「意見としてまとめられなかった」事を明示し、材料は
        # 考える材料として示す形に分ける。
        material_only = False
        opinion_material = False
        if not res.get("ok") and knowledge.get("status") == "found":
            if qtype == "opinion":
                opinion_material = True
                res = {"ok": True,
                       "answer": ("意見としてまとめる事ができません"
                                  "でした。考える材料として、引いた"
                                  "資料を示します。\n\n"
                                  + knowledge.get("excerpt", "")),
                       "route": "opinion-material",
                       "provider_name": "（生成なし・意見の材料提示）",
                       "model": None,
                       "reasoning": res.get("reasoning")}
            else:
                material_only = True
                res = {"ok": True,
                       "answer": ("引いた材料を、そのまま示します。\n\n"
                                  + knowledge.get("excerpt", "")),
                       "route": "material-only",
                       "provider_name": "（生成なし・材料提示）",
                       "model": None,
                       "reasoning": res.get("reasoning")}

        # 改良第11版：意見の質問で、生成も材料も無い時は、失敗では
        # なく「意見を形にする材料が無い」事を、正直な答えとして
        # 返す（材料の無い事に意見は述べない）。
        if not res.get("ok") and qtype == "opinion" \
                and knowledge.get("status") != "found":
            answer = ("この件については、意見を形にするための材料が"
                      "手元にありません。材料の無い事には、意見も"
                      "述べない形にしています。関連する本や資料が"
                      "手元にあれば、それを材料にできます。")
            rec = {
                "ts": started.isoformat(timespec="seconds"),
                "agent": NAME, "version": VERSION, "lineage": LINEAGE,
                "form": FORM, "mode": mode,
                "question": question,
                "question_type": qtype_info,
                "ok": True, "outcome": "opinion_no_material",
                "route": "opinion-guard",
                "provider_name": "（生成なし・守り）",
                "model": None, "attempts": attempts,
                "reasoning": res.get("reasoning"),
                "knowledge": {"status": knowledge.get("status"),
                              "kind": knowledge.get("kind"),
                              "diagnosis": knowledge.get("diagnosis"),
                              "off_topic": off_topic},
                "guard": {"factual": factual, "numeric": numeric,
                          "numeric_reason": nreason,
                          "grounded": False,
                          "ungrounded_numbers": []},
                "check": {"claims": 0, "with_source": 0,
                          "missing_count": 0, "missing": []},
                "answer": answer,
            }
            self._record(rec)
            return rec

        # 守り：材料が無く事実を問われた時は、失敗ではなく「分からない」
        # を答えとして返す（誤った答えを出すより、正直な側に寄せる）。
        # 数値の守り（第10版）：数値を求める型の質問も、同じくここへ倒す。
        if not res.get("ok") and knowledge.get("status") != "found" \
                and needs_material:
            if self.online:
                hint = ("追加連装（オンライン）でも、出典を示せる材料は"
                        "引けませんでした。関連する本や資料が手元にあれば、"
                        "それを材料にできます。")
            else:
                hint = ("回線のある場所では、追加連装（オンライン）で"
                        "調べられる場合があります。関連する本や資料が"
                        "手元にあれば、それを材料にできます。")
            answer = (
                "分かりません。手元の資料（世界カプセル・要点層・教科書群）"
                "では、この質問に答える材料が引けませんでした。"
                "材料の無い事実は、確かめずに答えない形にしています。"
                + hint)
            # 改良第8版：関係がある時だけ、勧めを一度だけ添える
            sug_u = self._suggest(question)
            if sug_u:
                answer = answer + sug_u["text"]
            rec = {
                "ts": started.isoformat(timespec="seconds"),
                "agent": NAME, "version": VERSION, "lineage": LINEAGE,
                "form": FORM, "mode": mode,
                "question": question, "question_type": qtype_info,
                "ok": True, "outcome": "unknown",
                "route": "unknown", "provider_name": "（生成なし・守り）",
                "model": None, "attempts": attempts,
                "reasoning": res.get("reasoning"),
                "knowledge": {"status": knowledge.get("status"),
                              "kind": knowledge.get("kind"),
                              "diagnosis": knowledge.get("diagnosis"),
                              "off_topic": off_topic},
                "guard": {"factual": factual, "numeric": numeric,
                          "numeric_reason": nreason,
                          "grounded": False,
                          "ungrounded_numbers": []},
                "check": {"claims": 0, "with_source": 0,
                          "missing_count": 0, "missing": []},
                "answer": answer,
            }
            if sug_u:
                rec["recommend"] = {"item": sug_u["item"],
                                     "name": sug_u["name"]}
            # 経路の再解釈（2026-12-19）：受け渡しを経路カプセル
            # としても記録する（置き場が決まっている時だけ）。
            caps_u = self._store_exchange_capsules(
                question, knowledge, answer, "unknown")
            if caps_u:
                rec["capsules"] = caps_u
            # 改良第7版：手元で答えられなかった質問は、利用者が
            # 有効にしている時だけ、仲間への助け合いに回す。
            # ここでは送り物に溜めるだけで、外へは出ない（実際に
            # 出るのは同期の時）。網の都合で本体は止めない。
            try:
                net = self._net()
                if net is not None:
                    rid = net.queue_help(question)
                    if rid:
                        rec["net"] = {"queued_help": True,
                                      "request_id": rid}
            except Exception:  # noqa: BLE001
                pass
            self._record(rec)
            return rec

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
                              "kind": knowledge.get("kind"),
                              "off_topic": off_topic},
            }
            self._record(rec)
            return rec

        answer = res["answer"].strip()

        # 強化（第5版）：芯の結論などに段の内部名の見出しが混ざって
        # いたら、出る前に取り除く（本文中の思想の語には触らない）。
        answer, leaks_removed = clean_stage_leaks(answer)

        # 守り（数値照合＋内容照合）：材料がある時、答えの数値が材料で
        # 確認できるかと、答えの内容が材料に基づいているかを照らす。
        # 確認できない数値が混ざっていた時と、材料と内容が全く重ならない
        # 時は、その答えは出さず、材料をそのまま示す形に替える。
        outcome = "general"
        grounded = False
        ung = []
        overlap = None
        if knowledge.get("status") == "found":
            material_text = "\n".join([
                knowledge.get("title", ""), knowledge.get("excerpt", ""),
                knowledge.get("citation", "")])
            ung = ungrounded_numbers(answer, material_text, question)
            overlap = material_overlap(answer, material_text)
            if ung:
                outcome = "unverified"
                answer = (
                    "引いた材料では、その答えの数値を確認できませんでした。"
                    "確かめの取れていない数値は出しません。"
                    "材料の内容を、そのまま示します。\n\n"
                    + knowledge.get("excerpt", ""))
            elif overlap == 0 and len(content_tokens(answer)) >= 4:
                outcome = "unverified"
                answer = (
                    "引いた材料では、その答えの内容を確認できませんでした。"
                    "材料に基づかない内容は出しません。"
                    "材料の内容を、そのまま示します。\n\n"
                    + knowledge.get("excerpt", ""))
            else:
                outcome = "answered"
                grounded = True
            if material_only:
                outcome = "material_only"
            if opinion_material:
                outcome = "opinion_material"

        # 5. 出典を示せる所は示す（引きの引用を末尾に添える）
        citation = (knowledge.get("citation")
                    if knowledge.get("status") == "found" else None)
        if citation and citation not in answer:
            answer = answer + "\n\n" + citation
        if outcome == "general":
            # 材料に基づかない一般的な答えは、その旨を明示する。
            # 意見の質問では、意見である事の明示に替える（改良第11版）。
            if qtype == "opinion":
                answer = (answer + "\n\n"
                          "（この答えは、事実の回答ではなく、"
                          "あかりの意見です）")
            else:
                answer = (answer + "\n\n"
                          "（この答えは、手元の資料に基づかない"
                          "一般的な答えです）")
        elif outcome == "answered" and qtype == "opinion":
            # 材料を踏まえた意見は、意見である事を明示する
            answer = (answer + "\n\n"
                      "（この答えは、引いた資料を踏まえた、"
                      "あかりの意見です）")

        # 改良第8版：質問の流れで関係がある時だけ、勧めを提案として
        # 一度だけ添える（目印つき。関係のない場面では出ない）。
        sug = self._suggest(question)
        if sug:
            answer = answer + sug["text"]

        # 6. 出す前に出典点検を通す
        check = shutten_mod.check(answer)

        # 7. 記録を残してから返す
        rec = {
            "ts": started.isoformat(timespec="seconds"),
            "agent": NAME, "version": VERSION, "lineage": LINEAGE,
            "form": FORM, "mode": mode, "pipeline": PIPELINE,
            "question": question, "question_type": qtype_info,
            "ok": True, "outcome": outcome,
            "route": res.get("route"),
            "provider_name": res.get("provider_name"),
            "model": res.get("model"),
            "attempts": attempts,
            "reasoning": res.get("reasoning"),
            "guard": {"factual": factual, "numeric": numeric,
                      "numeric_reason": nreason,
                      "grounded": grounded,
                      "ungrounded_numbers": ung,
                      "content_overlap": overlap,
                      "stage_leaks_removed": leaks_removed},
            "knowledge": {
                "status": knowledge.get("status"),
                "kind": knowledge.get("kind"),
                "window": knowledge.get("window"),
                "title": knowledge.get("title"),
                "citation": citation,
                "diagnosis": knowledge.get("diagnosis"),
                "off_topic": off_topic,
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
        if sug:
            rec["recommend"] = {"item": sug["item"], "name": sug["name"]}
        # 経路の再解釈（2026-12-19）：受け渡しを経路カプセルとして
        # も記録する（置き場が決まっている時だけ）。
        caps = self._store_exchange_capsules(
            question, knowledge, answer, res.get("route"),
            model=res.get("model"))
        if caps:
            rec["capsules"] = caps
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
        src = {"capsule": "世界カプセル", "points": "要点層",
               "textbook": "教科書群"}.get(kn.get("kind"), "資料")
        lines.append(f"（知識の引き: {src}「{kn.get('title')}」を引きました）")
    else:
        lines.append(f"（知識の引き: 引けませんでした ― {kn.get('diagnosis', '')}）")
    outcome = rec.get("outcome")
    if outcome == "unknown":
        lines.append("（守り: 材料の無い事実の質問のため「分からない」と答えました）")
    elif outcome == "unverified":
        ung = (rec.get("guard") or {}).get("ungrounded_numbers") or []
        if ung:
            lines.append(f"（守り・数値照合: 材料で確認できない数値{ung}があったため、"
                         "生成の答えを出さず材料を示しました）")
        else:
            lines.append("（守り・内容照合: 答えの内容が材料と重ならなかったため、"
                         "生成の答えを出さず材料を示しました）")
    elif outcome == "material_only":
        lines.append("（材料提示: 生成が止まったため、引いた材料をそのまま示しました）")
    elif outcome == "opinion_material":
        lines.append("（意見: まとめる事ができなかったため、考える材料として資料を示しました）")
    elif outcome == "opinion_no_material":
        lines.append("（意見: 材料が無いため、意見は述べませんでした）")
    elif outcome == "general":
        lines.append("（守り: 出典の無い一般的な答えです）")
    chk = rec.get("check", {})
    lines.append(
        f"（出典点検: 主張{chk.get('claims')}件／出典あり{chk.get('with_source')}件"
        f"／出典なし{chk.get('missing_count')}件）")
    return "\n".join(lines)


__all__ = ["PIPELINE", "AisAgent", "ReasoningCore", "LocalCapsuleSearch",
           "TextbookSearch", "PointsSearch", "EngineProvider",
           "build_reasoning_engine", "heuristic_titles", "format_result",
           "looks_factual", "looks_numeric", "numeric_reason",
           "is_private_fact", "classify_question_type", "extract_numbers",
           "ungrounded_numbers", "content_tokens", "material_overlap",
           "clean_stage_leaks",
           "NAME", "LINEAGE", "FORM", "VERSION"]
