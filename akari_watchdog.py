# -*- coding: utf-8 -*-
"""あかりの手元モデル（llama-server, ポート8793）の見張り役。

2026-12-20 の接続強化で新設。サーバーは従来、agent_cli の --ensure-model
等で「使う時に起動する」形だったため、VM入れ替えやプロセス終了で
落ちると、次に誰かが ensure を実行するまで止まったままだった。
この見張りは常駐し、/health を定期確認して、落ちていれば
local_server.ensure_model()（モデル枠 model.json の指定どおり）で
立て直す。立て直しの記録は data/akari-watchdog.log に残す。

systemd ユニット正本: systemd/akari-watchdog.service
（VM入れ替えでユニットが消えたら、正本から再設置する。手順は
接続強化の記録を参照）
"""
import os
import sys
import time
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import local_server  # noqa: E402

LOG_PATH = os.path.join(HERE, "data", "akari-watchdog.log")
INTERVAL = 20  # 秒


def log(msg):
    line = f"{datetime.now(timezone.utc).isoformat()} {msg}"
    try:
        os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass
    print(line, flush=True)


def main():
    log("watchdog started")
    down_since = None
    while True:
        try:
            if local_server.health(timeout=3):
                if down_since is not None:
                    log("server recovered")
                    down_since = None
            else:
                if down_since is None:
                    down_since = time.time()
                    log("server down detected; restoring via ensure_model")
                res = local_server.ensure_model()
                log(f"ensure_model result: running={res.get('running')} "
                    f"started={res.get('started')} error={res.get('error')}")
                if res.get("running"):
                    down_since = None
        except Exception as e:  # 見張り自体は落ちない
            log(f"watchdog error: {e!r}")
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
