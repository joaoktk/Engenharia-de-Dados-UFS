"""Conexão com PostgreSQL (AWS RDS) e utilitários de exibição no terminal."""

from __future__ import annotations

import datetime
import os
from decimal import Decimal
from typing import Any, Sequence

import psycopg2
from dotenv import load_dotenv

REQUIRED_ENV_VARS = ("DB_HOST", "DB_PORT", "DB_NAME", "DB_USER", "DB_PASSWORD")


def get_connection() -> psycopg2.extensions.connection:
    """Cria e retorna uma conexão PostgreSQL usando credenciais do arquivo .env."""
    load_dotenv()

    missing = [var for var in REQUIRED_ENV_VARS if not os.getenv(var)]
    if missing:
        vars_str = ", ".join(missing)
        raise EnvironmentError(
            f"Variáveis de ambiente obrigatórias não definidas no .env: {vars_str}. "
            "Copie .env.example para .env e preencha os dados de acesso."
        )

    return psycopg2.connect(
        host=os.getenv("DB_HOST"),
        port=int(os.getenv("DB_PORT", "5432")),
        dbname=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        sslmode="require",
    )


def format_value(value: Any) -> str:
    """Formata um valor retornado pelo PostgreSQL para exibição legível no terminal."""
    if value is None:
        return "NULL"
    if isinstance(value, list):
        return ", ".join(str(item) for item in value) if value else "[]"
    if isinstance(value, Decimal):
        return str(int(value)) if value == value.to_integral_value() else str(value)
    if isinstance(value, float):
        return f"{value:.2f}"
    if isinstance(value, (datetime.date, datetime.datetime)):
        return value.isoformat()
    return str(value)


def print_table(columns: Sequence[str], rows: Sequence[Sequence[Any]]) -> None:
    """Imprime uma tabela formatada em texto no terminal."""
    if not rows:
        print("  (nenhum registro retornado)")
        return

    str_rows = [[format_value(cell) for cell in row] for row in rows]
    widths = [
        max(len(str(col)), *(len(row[i]) for row in str_rows))
        for i, col in enumerate(columns)
    ]

    border = "+-" + "-+-".join("-" * w for w in widths) + "-+"
    header = "| " + " | ".join(str(col).ljust(widths[i]) for i, col in enumerate(columns)) + " |"

    print(border)
    print(header)
    print(border)
    for row in str_rows:
        line = "| " + " | ".join(row[i].ljust(widths[i]) for i, _ in enumerate(columns)) + " |"
        print(line)
    print(border)


def print_operation_result(
    operation: str,
    columns: Sequence[str],
    rows: Sequence[Sequence[Any]],
    rowcount: int,
) -> None:
    """Exibe de forma clara os registros retornados e a quantidade de linhas afetadas."""
    print(f"\n=== Resultado: {operation} ===")
    print_table(columns, rows)
    print(f"Linhas afetadas: {rowcount} | Registros retornados: {len(rows)}")
    print("=" * (18 + len(operation)))


def print_pg_error(exc: psycopg2.Error) -> None:
    """Exibe erro detalhado retornado pelo PostgreSQL."""
    code = getattr(exc, "pgcode", None)
    detail = (exc.pgerror or str(exc)).strip()
    print("\n[ERRO NO BANCO DE DADOS]")
    if code:
        print(f"Código PostgreSQL: {code}")
    print(detail)
