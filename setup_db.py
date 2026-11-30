"""Script para inicializar e popular o banco PostgreSQL a partir de universidade.sql."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import psycopg2

from db import get_connection, print_pg_error, print_table

SQL_FILE = Path(__file__).resolve().parent / "universidade.sql"

SUMMARY_TABLES = (
    "usuario",
    "professor",
    "turma",
    "leciona",
    "departamento",
    "disciplina",
    "semestre",
    "estudante",
    "curso",
    "cursa",
)


def configure_console() -> None:
    """Garante saída UTF-8 no terminal (especialmente no Windows)."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def load_sql_script(path: Path) -> str:
    """Lê o arquivo SQL e torna o DROP SCHEMA inicial seguro para bancos vazios."""
    if not path.exists():
        raise FileNotFoundError(f"Arquivo SQL não encontrado: {path}")

    sql_content = path.read_text(encoding="utf-8")

    # Evita erro na primeira execução quando o schema ainda não existe no banco
    sql_content = re.sub(
        r"DROP\s+SCHEMA\s+universidade\s+CASCADE\s*;",
        "DROP SCHEMA IF EXISTS universidade CASCADE;",
        sql_content,
        count=1,
        flags=re.IGNORECASE,
    )
    return sql_content


def sync_turma_sequence(cur: psycopg2.extensions.cursor) -> None:
    """Sincroniza universidade.seq_turma com o maior id_turma inserido pelo script."""
    cur.execute(
        """
        SELECT setval(
            'universidade.seq_turma',
            COALESCE((SELECT MAX(id_turma) FROM universidade.turma), 1),
            EXISTS (SELECT 1 FROM universidade.turma)
        );
        """
    )


def main() -> int:
    configure_console()
    print(f"Lendo script SQL: {SQL_FILE.name}")

    try:
        sql_script = load_sql_script(SQL_FILE)
    except OSError as exc:
        print(f"[ERRO] Falha ao ler {SQL_FILE}: {exc}")
        return 1

    conn = None
    try:
        print("Conectando ao PostgreSQL (sslmode='require')...")
        conn = get_connection()
        with conn.cursor() as cur:
            print("Executando universidade.sql (criando schema, tabelas e registros iniciais)...")
            cur.execute(sql_script)
            sync_turma_sequence(cur)

            counts = []
            for table in SUMMARY_TABLES:
                cur.execute(f"SELECT COUNT(*) FROM universidade.{table};")
                total = cur.fetchone()[0]
                counts.append((f"universidade.{table}", total))

        conn.commit()
        print("\nBanco inicializado e populado com sucesso!")
        print_table(["Tabela", "Registros"], counts)
        return 0

    except EnvironmentError as exc:
        print(f"\n[ERRO DE CONFIGURAÇÃO] {exc}")
        return 1
    except psycopg2.Error as exc:
        if conn is not None:
            conn.rollback()
        print_pg_error(exc)
        return 1
    finally:
        if conn is not None:
            conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
