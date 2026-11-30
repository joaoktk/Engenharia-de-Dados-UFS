"""Aplicação de terminal com menu interativo para CRUD no banco Universidade."""

from __future__ import annotations

import sys
from typing import Callable

import psycopg2

import crud
from db import get_connection, print_pg_error

CrudAction = Callable[[psycopg2.extensions.connection], None]

TABLE_MENUS: dict[str, tuple[str, dict[str, tuple[str, CrudAction]]]] = {
    "1": (
        "universidade.usuario",
        {
            "1": ("Inserir usuário", crud.inserir_usuario),
            "2": ("Listar usuários", crud.listar_usuarios),
            "3": ("Atualizar usuário", crud.atualizar_usuario),
            "4": ("Deletar usuário", crud.deletar_usuario),
        },
    ),
    "2": (
        "universidade.professor",
        {
            "1": ("Inserir professor", crud.inserir_professor),
            "2": ("Listar professores", crud.listar_professores),
            "3": ("Atualizar professor", crud.atualizar_professor),
            "4": ("Deletar professor", crud.deletar_professor),
        },
    ),
    "3": (
        "universidade.turma",
        {
            "1": ("Inserir turma", crud.inserir_turma),
            "2": ("Listar turmas", crud.listar_turmas),
            "3": ("Atualizar turma", crud.atualizar_turma),
            "4": ("Deletar turma", crud.deletar_turma),
        },
    ),
    "4": (
        "universidade.leciona",
        {
            "1": ("Inserir vínculo leciona", crud.inserir_leciona),
            "2": ("Listar vínculos leciona", crud.listar_leciona),
            "3": ("Atualizar vínculo leciona", crud.atualizar_leciona),
            "4": ("Deletar vínculo leciona", crud.deletar_leciona),
        },
    ),
}


def configure_console() -> None:
    """Garante saída UTF-8 no terminal (especialmente no Windows)."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def run_table_menu(
    conn: psycopg2.extensions.connection,
    table_name: str,
    actions: dict[str, tuple[str, CrudAction]],
) -> None:
    while True:
        print(f"\n===============================")
        print(f" CRUD - {table_name}")
        print(f"===============================")
        for key, (label, _) in actions.items():
            print(f"  {key}. {label}")
        print("  0. Voltar ao menu principal")

        choice = input("\nEscolha uma operação: ").strip()
        if choice == "0":
            return
        if choice not in actions:
            print("Opção inválida. Tente novamente.")
            continue

        _, action = actions[choice]
        try:
            action(conn)
        except KeyboardInterrupt:
            conn.rollback()
            print("\nOperação cancelada pelo usuário.")


def main() -> int:
    configure_console()
    conn = None
    try:
        print("Conectando ao PostgreSQL (sslmode='require')...")
        conn = get_connection()
        print("Conexão estabelecida com sucesso!")

        while True:
            print("\n===========================================")
            print(" SISTEMA UNIVERSIDADE - CRUD PostgreSQL")
            print("===========================================")
            print("  1. Tabela usuario")
            print("  2. Tabela professor")
            print("  3. Tabela turma")
            print("  4. Tabela leciona")
            print("  0. Sair")

            choice = input("\nEscolha uma tabela: ").strip()
            if choice == "0":
                print("Encerrando programa.")
                return 0
            if choice not in TABLE_MENUS:
                print("Opção inválida. Tente novamente.")
                continue

            table_name, actions = TABLE_MENUS[choice]
            run_table_menu(conn, table_name, actions)

    except EnvironmentError as exc:
        print(f"\n[ERRO DE CONFIGURAÇÃO] {exc}")
        return 1
    except psycopg2.Error as exc:
        print_pg_error(exc)
        return 1
    except (KeyboardInterrupt, EOFError):
        print("\nEncerrando programa.")
        return 0
    finally:
        if conn is not None:
            conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
