from __future__ import annotations

import logging
import os
import sys

from src.database import init_db

def main() -> None:
    mode = (sys.argv[1] if len(sys.argv) > 1 else os.environ.get("CURRENCY_API_MODE", "live")).strip().lower()
    if mode not in ("live", "demo", "offline"):
        mode = "live"
    os.environ["CURRENCY_API_MODE"] = mode

    init_db()
    import seed_data
    seed_data.seed()

    import flask.cli
    from src.main import app

    host = os.environ.get("NASTAVNIK_HOST", "127.0.0.1")
    port = int(os.environ.get("NASTAVNIK_PORT", "8000"))
    flask.cli.show_server_banner = lambda *_, **__: None
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    print(f"Запущено: http://{host}:{port}", flush=True)
    app.run(host=host, port=port, debug=False, threaded=True)

if __name__ == "__main__":
    main()
