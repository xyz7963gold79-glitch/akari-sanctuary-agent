# -*- coding: utf-8 -*-
"""手元の小モデル（llama.cpp の llama-server）の見張りと起動。

AISエージェント（サンクチュアリAIエージェント改良版）のオフライン基盤は、
端末内の llama-server（OpenAI互換受け口、既定 127.0.0.1:8793）を土台にする。
ハルカと同じ仕組みで、このモジュールは「動いていなければ起動する」所だけを
担う。届いた先の端末でも、追加の費用も回線もなしに使える形にするための部品。

環境変数:
  CONV_LLAMA_URL   受け口のURL（既定 http://127.0.0.1:8793）
  AIS_LLAMA_BIN    llama-server の実行ファイル（既定は haruka-local の正本）
  AIS_LLAMA_MODEL  使う GGUF（既定は models 内で 1.5B を優先し、無ければ 0.5B）

モデル枠（2026-12-18 追加）:
  手元のモデルは「モデル枠」で差し替えられる。使う GGUF の決まり方は:
    1. 環境変数 AIS_AGENT_MODEL（GGUF のパス）
    2. 設定ファイル model.json（このフォルダ内、{"model": "パス"}。
       相対パスはこのフォルダからの相対として解釈する）
    3. 従来の既定（AIS_LLAMA_MODEL、または haruka-local/models 内で
       1.5B を優先し、無ければ 0.5B）
  1・2 を指定しなければ、既定は今までどおりのモデルになる。
  ダウンロードした公開モデルは、このフォルダの models/ に置く。
  ensure_model() は、枠の指定と違うモデルでサーバーが動いていれば、
  サーバーを入れ替えて指定のモデルで起動し直す。

使い方:
  python3 local_server.py status       # 状態をJSONで出す
  python3 local_server.py ensure       # 動いていなければ起動して待つ
  python3 local_server.py ensure-model # モデル枠の指定どおりに起動する
                                       # （違うモデルで動いていれば入れ替え）
  python3 local_server.py frame        # モデル枠の指定内容を出す
"""
import glob
import json
import os
import subprocess
import sys
import time
import urllib.request

HOME = os.path.expanduser("~")
HERE = os.path.dirname(os.path.abspath(__file__))
LLAMA_URL = os.environ.get("CONV_LLAMA_URL", "http://127.0.0.1:8793").rstrip("/")
DEFAULT_BIN = os.path.join(
    HOME, "workspace", "haruka-local", "llama.cpp", "build", "bin", "llama-server")
MODELS_DIR = os.path.join(HOME, "workspace", "haruka-local", "models")
LOG_PATH = os.path.join(HERE, "data", "llama-server.log")
FRAME_CONFIG = os.path.join(HERE, "model.json")
FRAME_MODELS_DIR = os.path.join(HERE, "models")


def health(url=LLAMA_URL, timeout=3):
    """llama-server の /health が ok を返すか。"""
    try:
        with urllib.request.urlopen(url + "/health", timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
        return data.get("status") == "ok"
    except Exception:
        return False


def find_binary():
    b = os.environ.get("AIS_LLAMA_BIN", DEFAULT_BIN)
    return b if os.path.isfile(b) and os.access(b, os.X_OK) else None


def _default_model():
    """従来の既定の決まり方（haruka-local の models から選ぶ）。"""
    m = os.environ.get("AIS_LLAMA_MODEL", "")
    if m and os.path.isfile(m):
        return m
    ggs = sorted(glob.glob(os.path.join(MODELS_DIR, "*.gguf")))
    if not ggs:
        return None
    for g in ggs:  # 大きい方（1.5B級）を優先する
        if "1.5b" in os.path.basename(g).lower():
            return g
    return ggs[0]


def resolve_model():
    """モデル枠：使う GGUF と、その出所を (パス, 出所) で返す。

    優先順位は、環境変数 AIS_AGENT_MODEL → 設定ファイル model.json →
    従来の既定。1・2 の指定が無ければ、既定は今までどおりのモデル。
    """
    m = os.environ.get("AIS_AGENT_MODEL", "")
    if m and os.path.isfile(m):
        return os.path.abspath(m), "env:AIS_AGENT_MODEL"
    try:
        with open(FRAME_CONFIG, encoding="utf-8") as f:
            cfg = json.load(f)
        m = (cfg or {}).get("model", "")
        if m:
            p = m if os.path.isabs(m) else os.path.join(HERE, m)
            if os.path.isfile(p):
                return os.path.abspath(p), "config:model.json"
    except Exception:
        pass
    d = _default_model()
    return (os.path.abspath(d) if d else None), "default"


def find_model():
    return resolve_model()[0]


def server_model(url=LLAMA_URL, timeout=3):
    """いま llama-server に載っているモデルのパス（/v1/models から）。"""
    try:
        with urllib.request.urlopen(url + "/v1/models", timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
        models = data.get("data") or data.get("models") or []
        if models:
            return models[0].get("id") or models[0].get("name")
    except Exception:
        pass
    return None


def stop_server(wait_seconds=20):
    """この受け口の llama-server を止める。止められたら True。"""
    port = LLAMA_URL.rsplit(":", 1)[-1].split("/")[0] or "8793"
    try:
        out = subprocess.run(
            ["pgrep", "-f", f"llama-server.*--port {port}"],
            capture_output=True, text=True, timeout=10)
        pids = [int(x) for x in out.stdout.split() if x.strip().isdigit()]
    except Exception:
        pids = []
    if not pids:
        return not health()
    for pid in pids:
        try:
            os.kill(pid, 15)
        except Exception:
            pass
    deadline = time.time() + wait_seconds
    while time.time() < deadline:
        if not health():
            return True
        time.sleep(1)
    for pid in pids:  # 止まらなければ強制終了
        try:
            os.kill(pid, 9)
        except Exception:
            pass
    time.sleep(1)
    return not health()


def ensure_model(wait_seconds=180):
    """モデル枠の指定どおりのモデルでサーバーを動かす。

    違うモデルで動いていれば、サーバーを入れ替える。結果を dict で返す。
    """
    desired, source = resolve_model()
    if not desired:
        return {"running": False, "started": False, "url": LLAMA_URL,
                "error": "モデル枠で指定された GGUF が見つかりません",
                "source": source}
    loaded = server_model() if health() else None
    if loaded and os.path.abspath(loaded) == desired:
        return {"running": True, "started": False, "switched": False,
                "url": LLAMA_URL, "model": desired, "source": source}
    switched = False
    if health():
        if not stop_server():
            return {"running": False, "started": False, "url": LLAMA_URL,
                    "error": "動いているサーバーを止められませんでした",
                    "model": desired, "source": source, "previous": loaded}
        switched = True
    res = ensure_running(wait_seconds=wait_seconds)
    res.update({"switched": switched, "source": source, "previous": loaded})
    return res


def frame():
    """モデル枠の指定内容（指定・既定・載っているモデル）を出す。"""
    desired, source = resolve_model()
    return {"desired": desired, "source": source,
            "loaded": server_model() if health() else None,
            "config": FRAME_CONFIG, "models_dir": FRAME_MODELS_DIR}


def ensure_running(wait_seconds=120):
    """動いていなければ起動し、応答できるまで待つ。結果を dict で返す。"""
    if health():
        return {"running": True, "started": False, "url": LLAMA_URL,
                "model": None}
    binary, model = find_binary(), find_model()
    if not binary:
        return {"running": False, "started": False, "url": LLAMA_URL,
                "error": "llama-server の実行ファイルが見つかりません"}
    if not model:
        return {"running": False, "started": False, "url": LLAMA_URL,
                "error": "GGUFモデルが見つかりません"}
    os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
    port = LLAMA_URL.rsplit(":", 1)[-1].split("/")[0] or "8793"
    with open(LOG_PATH, "ab") as log:
        subprocess.Popen(
            [binary, "-m", model, "--host", "127.0.0.1",
             "--port", str(port), "-c", "4096"],
            stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    deadline = time.time() + wait_seconds
    while time.time() < deadline:
        if health():
            return {"running": True, "started": True, "url": LLAMA_URL,
                    "model": model}
        time.sleep(2)
    return {"running": False, "started": True, "url": LLAMA_URL,
            "model": model,
            "error": f"{wait_seconds}秒待っても応答しませんでした"}


def status():
    return {"url": LLAMA_URL, "running": health(),
            "binary": find_binary(), "model": find_model(),
            "frame": frame()}


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "ensure":
        print(json.dumps(ensure_running(), ensure_ascii=False, indent=2))
    elif cmd == "ensure-model":
        print(json.dumps(ensure_model(), ensure_ascii=False, indent=2))
    elif cmd == "frame":
        print(json.dumps(frame(), ensure_ascii=False, indent=2))
    else:
        print(json.dumps(status(), ensure_ascii=False, indent=2))
