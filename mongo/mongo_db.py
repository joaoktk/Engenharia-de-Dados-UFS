"""Conexão com MongoDB Atlas e utilitários de exibição JSON no terminal."""

from __future__ import annotations

import datetime
import json
import os
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from pymongo import MongoClient
from pymongo.database import Database

PARTE2_DIR = Path(__file__).resolve().parent
REPO_ROOT = PARTE2_DIR.parent

REQUIRED_MONGO_ENV = ("MONGO_URI", "MONGO_DB")


def configure_console() -> None:
    """Garante saída UTF-8 no terminal (especialmente no Windows)."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def load_env_files() -> None:
    """Carrega variáveis de ambiente de parte2_mongo/.env e da raiz do repositório."""
    local_env = PARTE2_DIR / ".env"
    root_env = REPO_ROOT / ".env"
    if local_env.exists():
        load_dotenv(local_env, override=False)
    if root_env.exists():
        load_dotenv(root_env, override=False)


def get_mongo_database() -> tuple[MongoClient, Database]:
    """Cria conexão PyMongo com o MongoDB Atlas usando MONGO_URI e MONGO_DB do .env."""
    load_env_files()

    missing = [var for var in REQUIRED_MONGO_ENV if not os.getenv(var)]
    if missing:
        vars_str = ", ".join(missing)
        raise EnvironmentError(
            f"Variáveis de ambiente obrigatórias não definidas no .env: {vars_str}. "
            "Copie .env.example para .env e preencha MONGO_URI e MONGO_DB."
        )

    uri = os.environ["MONGO_URI"]
    db_name = os.environ["MONGO_DB"]

    client = MongoClient(uri, serverSelectionTimeoutMS=10000)
    client.admin.command("ping")
    return client, client[db_name]


def _json_default(obj: Any) -> Any:
    if isinstance(obj, datetime.datetime):
        if obj.hour == 0 and obj.minute == 0 and obj.second == 0 and obj.microsecond == 0:
            return obj.date().isoformat()
        return obj.isoformat()
    if isinstance(obj, datetime.date):
        return obj.isoformat()
    return str(obj)


def format_doc(doc: Any) -> str:
    """Serializa um documento (ou lista de documentos) em JSON legível."""
    return json.dumps(doc, indent=2, ensure_ascii=False, default=_json_default)


def print_doc(title: str, doc: Any) -> None:
    """Imprime um documento JSON formatado com título."""
    print(f"\n--- {title} ---")
    if doc is None:
        print("  (nenhum documento)")
    else:
        print(format_doc(doc))
