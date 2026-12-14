"""Точка запуска веб-сервера информационной системы «НаставникПро»."""
from __future__ import annotations

import os
import uvicorn

from src.database import init_db


def main() -> None:
    init_db()
    host = os.environ.get("NASTAVNIK_HOST", "127.0.0.1")
    port = int(os.environ.get("NASTAVNIK_PORT", "8000"))
    print(f"Сервис «НаставникПро» запущен: http://{host}:{port}")
    print(f"Интерактивная документация REST API: http://{host}:{port}/api/docs")
    uvicorn.run("src.main:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    main()
