"""Operações CRUD para as tabelas usuario, professor, turma e leciona."""

from __future__ import annotations

import datetime
from typing import Any, Callable, Sequence

import psycopg2

from db import format_value, print_operation_result, print_pg_error, print_table

FORMACOES = ("Graduação", "Especialização", "Mestrado", "Doutorado")
JORNADAS = ("20h", "40h", "DE")


# ---------------------------------------------------------------------------
# Utilitários de leitura e validação de entrada no terminal
# ---------------------------------------------------------------------------


def _prompt_text(label: str, required: bool = False, max_len: int | None = None) -> str | None:
    while True:
        raw = input(f"{label}: ").strip()
        if not raw:
            if required:
                print("  Valor obrigatório. Tente novamente.")
                continue
            return None
        if max_len is not None and len(raw) > max_len:
            print(f"  Máximo de {max_len} caracteres (informado: {len(raw)}).")
            continue
        return raw


def _prompt_cpf(label: str, required: bool = False) -> int | None:
    while True:
        raw = input(f"{label}: ").strip()
        if not raw:
            if required:
                print("  CPF obrigatório (apenas dígitos, até 13 dígitos).")
                continue
            return None
        digits = raw.replace(".", "").replace("-", "")
        if not digits.isdigit() or len(digits) > 13:
            print("  CPF inválido. Informe apenas números (até 13 dígitos).")
            continue
        return int(digits)


def _prompt_date(label: str) -> datetime.date | None:
    while True:
        raw = input(f"{label} (AAAA-MM-DD, Enter para NULL): ").strip()
        if not raw:
            return None
        try:
            return datetime.date.fromisoformat(raw)
        except ValueError:
            print("  Data inválida. Use o formato AAAA-MM-DD (ex.: 1990-05-20).")


def _prompt_array(label: str) -> list[str] | None:
    raw = input(f"{label} (separados por vírgula, Enter para NULL): ").strip()
    if not raw:
        return None
    items = [item.strip() for item in raw.split(",") if item.strip()]
    return items if items else None


def _prompt_int(label: str, required: bool = False) -> int | None:
    while True:
        raw = input(f"{label}: ").strip()
        if not raw:
            if required:
                print("  Número inteiro obrigatório.")
                continue
            return None
        try:
            return int(raw)
        except ValueError:
            print("  Informe um número inteiro válido.")


def _prompt_float(label: str) -> float | None:
    while True:
        raw = input(f"{label} (Enter para NULL): ").strip()
        if not raw:
            return None
        try:
            return float(raw.replace(",", "."))
        except ValueError:
            print("  Informe um número decimal válido (ex.: 4500.50).")


def _prompt_enum(label: str, options: Sequence[str]) -> str | None:
    options_display = ", ".join(f"{idx}={opt}" for idx, opt in enumerate(options, start=1))
    while True:
        raw = input(f"{label} [{options_display}] (Enter para NULL): ").strip()
        if not raw:
            return None
        if raw.isdigit():
            idx = int(raw)
            if 1 <= idx <= len(options):
                return options[idx - 1]
        for opt in options:
            if raw.lower() == opt.lower():
                return opt
        print(f"  Opção inválida. Escolha um número (1-{len(options)}) ou um valor válido.")


def _prompt_update(
    label: str,
    current: Any,
    parser: Callable[[str], Any],
    nullable: bool = True,
    extra_hint: str = "",
) -> Any:
    """Solicita novo valor preservando o atual com Enter e permitindo NULL quando aplicável."""
    hint_parts = ["Enter=manter"]
    if nullable:
        hint_parts.append("NULL=limpar")
    if extra_hint:
        hint_parts.append(extra_hint)
    hint = ", ".join(hint_parts)

    while True:
        raw = input(f"{label} [atual: {format_value(current)}] ({hint}): ").strip()
        if not raw:
            return current
        if nullable and raw.upper() == "NULL":
            return None
        try:
            return parser(raw)
        except ValueError as exc:
            print(f"  {exc}")


def _parse_text(max_len: int | None = None) -> Callable[[str], str]:
    def _parser(raw: str) -> str:
        if max_len is not None and len(raw) > max_len:
            raise ValueError(f"Máximo de {max_len} caracteres (informado: {len(raw)}).")
        return raw

    return _parser


def _parse_cpf(raw: str) -> int:
    digits = raw.replace(".", "").replace("-", "")
    if not digits.isdigit() or len(digits) > 13:
        raise ValueError("CPF inválido. Informe apenas números (até 13 dígitos).")
    return int(digits)


def _parse_date(raw: str) -> datetime.date:
    try:
        return datetime.date.fromisoformat(raw)
    except ValueError as exc:
        raise ValueError("Data inválida. Use o formato AAAA-MM-DD.") from exc


def _parse_array(raw: str) -> list[str]:
    items = [item.strip() for item in raw.split(",") if item.strip()]
    if not items:
        raise ValueError("Informe ao menos um item separado por vírgula ou digite NULL.")
    return items


def _parse_int(raw: str) -> int:
    try:
        return int(raw)
    except ValueError as exc:
        raise ValueError("Informe um número inteiro válido.") from exc


def _parse_float(raw: str) -> float:
    try:
        return float(raw.replace(",", "."))
    except ValueError as exc:
        raise ValueError("Informe um número decimal válido.") from exc


def _parse_enum(options: Sequence[str]) -> Callable[[str], str]:
    def _parser(raw: str) -> str:
        if raw.isdigit():
            idx = int(raw)
            if 1 <= idx <= len(options):
                return options[idx - 1]
        for opt in options:
            if raw.lower() == opt.lower():
                return opt
        valid = ", ".join(f"{i}={o}" for i, o in enumerate(options, start=1))
        raise ValueError(f"Valor inválido. Opções: {valid}.")

    return _parser


def _confirm_delete() -> bool:
    ans = input("Confirma a exclusão deste registro? (s/N): ").strip().lower()
    return ans in ("s", "sim")


def _print_reference_hint(conn: psycopg2.extensions.connection, title: str, query: str) -> None:
    """Imprime dicas rápidas de chaves estrangeiras existentes para facilitar o preenchimento."""
    try:
        with conn.cursor() as cur:
            cur.execute(query)
            rows = cur.fetchall()
            if rows:
                formatted = ", ".join(
                    str(r[0]) if len(r) == 1 else f"({', '.join(str(x) for x in r)})"
                    for r in rows
                )
                print(f"  [Referência - {title}]: {formatted}")
    except psycopg2.Error:
        conn.rollback()


# ===========================================================================
# CRUD: universidade.usuario
# ===========================================================================


def inserir_usuario(conn: psycopg2.extensions.connection) -> None:
    print("\n--- Inserir em universidade.usuario ---")
    cpf = _prompt_cpf("CPF (obrigatório, até 13 dígitos)", required=True)
    nome = _prompt_text("Nome (obrigatório, máx. 100)", required=True, max_len=100)
    data_nascimento = _prompt_date("Data de nascimento")
    email = _prompt_array("E-mails")
    telefone = _prompt_array("Telefones")
    login = _prompt_text("Login (único, máx. 45, Enter para NULL)", max_len=45)
    senha = _prompt_text("Senha (máx. 32, Enter para NULL)", max_len=32)

    sql = """
        INSERT INTO universidade.usuario
            (cpf, nome, data_nascimento, email, telefone, login, senha)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        RETURNING cpf, nome, data_nascimento, email, telefone, login, senha;
    """
    try:
        with conn.cursor() as cur:
            cur.execute(sql, (cpf, nome, data_nascimento, email, telefone, login, senha))
            rows = cur.fetchall()
            columns = [desc[0] for desc in cur.description]
            rowcount = cur.rowcount
        conn.commit()
        print_operation_result("INSERT universidade.usuario", columns, rows, rowcount)
    except psycopg2.Error as exc:
        conn.rollback()
        print_pg_error(exc)


def listar_usuarios(conn: psycopg2.extensions.connection) -> None:
    print("\n--- Listar universidade.usuario ---")
    cpf = _prompt_cpf("Filtrar por CPF (Enter para listar todos)", required=False)

    try:
        with conn.cursor() as cur:
            if cpf is not None:
                cur.execute(
                    """
                    SELECT cpf, nome, data_nascimento, email, telefone, login, senha
                    FROM universidade.usuario
                    WHERE cpf = %s
                    ORDER BY cpf;
                    """,
                    (cpf,),
                )
            else:
                cur.execute(
                    """
                    SELECT cpf, nome, data_nascimento, email, telefone, login, senha
                    FROM universidade.usuario
                    ORDER BY cpf;
                    """
                )
            rows = cur.fetchall()
            columns = [desc[0] for desc in cur.description]
            rowcount = cur.rowcount
        print_operation_result("SELECT universidade.usuario", columns, rows, rowcount)
    except psycopg2.Error as exc:
        conn.rollback()
        print_pg_error(exc)


def atualizar_usuario(conn: psycopg2.extensions.connection) -> None:
    print("\n--- Atualizar universidade.usuario ---")
    cpf = _prompt_cpf("CPF do usuário a atualizar", required=True)

    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT cpf, nome, data_nascimento, email, telefone, login, senha
                FROM universidade.usuario
                WHERE cpf = %s;
                """,
                (cpf,),
            )
            current = cur.fetchone()
            columns = [desc[0] for desc in cur.description]

        if current is None:
            print_operation_result("UPDATE universidade.usuario (registro não encontrado)", columns, [], 0)
            return

        print("\nRegistro atual:")
        print_table(columns, [current])

        _, cur_nome, cur_nasc, cur_email, cur_tel, cur_login, cur_senha = current
        nome = _prompt_update("Nome", cur_nome, _parse_text(100), nullable=False)
        data_nascimento = _prompt_update("Data de nascimento", cur_nasc, _parse_date, extra_hint="AAAA-MM-DD")
        email = _prompt_update("E-mails", cur_email, _parse_array, extra_hint="separados por vírgula")
        telefone = _prompt_update("Telefones", cur_tel, _parse_array, extra_hint="separados por vírgula")
        login = _prompt_update("Login", cur_login, _parse_text(45))
        senha = _prompt_update("Senha", cur_senha, _parse_text(32))

        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE universidade.usuario
                SET nome = %s,
                    data_nascimento = %s,
                    email = %s,
                    telefone = %s,
                    login = %s,
                    senha = %s
                WHERE cpf = %s
                RETURNING cpf, nome, data_nascimento, email, telefone, login, senha;
                """,
                (nome, data_nascimento, email, telefone, login, senha, cpf),
            )
            rows = cur.fetchall()
            columns = [desc[0] for desc in cur.description]
            rowcount = cur.rowcount
        conn.commit()
        print_operation_result("UPDATE universidade.usuario", columns, rows, rowcount)
    except psycopg2.Error as exc:
        conn.rollback()
        print_pg_error(exc)


def deletar_usuario(conn: psycopg2.extensions.connection) -> None:
    print("\n--- Deletar de universidade.usuario ---")
    cpf = _prompt_cpf("CPF do usuário a deletar", required=True)

    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT cpf, nome, data_nascimento, email, telefone, login, senha
                FROM universidade.usuario
                WHERE cpf = %s;
                """,
                (cpf,),
            )
            current = cur.fetchone()
            columns = [desc[0] for desc in cur.description]

        if current is None:
            print_operation_result("DELETE universidade.usuario (registro não encontrado)", columns, [], 0)
            return

        print("\nRegistro selecionado para exclusão:")
        print_table(columns, [current])
        if not _confirm_delete():
            print("Operação cancelada. Linhas afetadas: 0")
            return

        with conn.cursor() as cur:
            cur.execute(
                """
                DELETE FROM universidade.usuario
                WHERE cpf = %s
                RETURNING cpf, nome, data_nascimento, email, telefone, login, senha;
                """,
                (cpf,),
            )
            rows = cur.fetchall()
            columns = [desc[0] for desc in cur.description]
            rowcount = cur.rowcount
        conn.commit()
        print_operation_result("DELETE universidade.usuario", columns, rows, rowcount)
    except psycopg2.Error as exc:
        conn.rollback()
        print_pg_error(exc)


# ===========================================================================
# CRUD: universidade.professor
# ===========================================================================


def inserir_professor(conn: psycopg2.extensions.connection) -> None:
    print("\n--- Inserir em universidade.professor ---")
    _print_reference_hint(
        conn,
        "Departamentos existentes",
        "SELECT cod_depto FROM universidade.departamento ORDER BY cod_depto;",
    )
    mat_professor = _prompt_text("Matrícula do professor (obrigatório, máx. 7, ex.: P1600)", required=True, max_len=7)
    cpf = _prompt_cpf("CPF de usuário existente (único, Enter para NULL)", required=False)
    departamento = _prompt_text("Código do departamento (máx. 5, Enter para NULL)", max_len=5)
    formacao = _prompt_enum("Formação", FORMACOES)
    data_admissao = _prompt_date("Data de admissão")
    tipo_jornada = _prompt_enum("Tipo de jornada de trabalho", JORNADAS)
    salario = _prompt_float("Salário")

    sql = """
        INSERT INTO universidade.professor
            (mat_professor, cpf, departamento, formacao, data_admissao, tipo_jornada_trabalho, salario)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        RETURNING mat_professor, cpf, departamento, formacao, data_admissao, tipo_jornada_trabalho, salario;
    """
    try:
        with conn.cursor() as cur:
            cur.execute(
                sql,
                (mat_professor, cpf, departamento, formacao, data_admissao, tipo_jornada, salario),
            )
            rows = cur.fetchall()
            columns = [desc[0] for desc in cur.description]
            rowcount = cur.rowcount
        conn.commit()
        print_operation_result("INSERT universidade.professor", columns, rows, rowcount)
    except psycopg2.Error as exc:
        conn.rollback()
        print_pg_error(exc)


def listar_professores(conn: psycopg2.extensions.connection) -> None:
    print("\n--- Listar universidade.professor ---")
    mat = _prompt_text("Filtrar por mat_professor (Enter para listar todos)", max_len=7)

    try:
        with conn.cursor() as cur:
            if mat is not None:
                cur.execute(
                    """
                    SELECT mat_professor, cpf, departamento, formacao,
                           data_admissao, tipo_jornada_trabalho, salario
                    FROM universidade.professor
                    WHERE mat_professor = %s
                    ORDER BY mat_professor;
                    """,
                    (mat,),
                )
            else:
                cur.execute(
                    """
                    SELECT mat_professor, cpf, departamento, formacao,
                           data_admissao, tipo_jornada_trabalho, salario
                    FROM universidade.professor
                    ORDER BY mat_professor;
                    """
                )
            rows = cur.fetchall()
            columns = [desc[0] for desc in cur.description]
            rowcount = cur.rowcount
        print_operation_result("SELECT universidade.professor", columns, rows, rowcount)
    except psycopg2.Error as exc:
        conn.rollback()
        print_pg_error(exc)


def atualizar_professor(conn: psycopg2.extensions.connection) -> None:
    print("\n--- Atualizar universidade.professor ---")
    mat = _prompt_text("Matrícula do professor a atualizar", required=True, max_len=7)

    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT mat_professor, cpf, departamento, formacao,
                       data_admissao, tipo_jornada_trabalho, salario
                FROM universidade.professor
                WHERE mat_professor = %s;
                """,
                (mat,),
            )
            current = cur.fetchone()
            columns = [desc[0] for desc in cur.description]

        if current is None:
            print_operation_result("UPDATE universidade.professor (registro não encontrado)", columns, [], 0)
            return

        print("\nRegistro atual:")
        print_table(columns, [current])
        _print_reference_hint(
            conn,
            "Departamentos existentes",
            "SELECT cod_depto FROM universidade.departamento ORDER BY cod_depto;",
        )

        _, cur_cpf, cur_depto, cur_form, cur_adm, cur_jornada, cur_sal = current
        form_hint = ", ".join(f"{i}={v}" for i, v in enumerate(FORMACOES, start=1))
        jornada_hint = ", ".join(f"{i}={v}" for i, v in enumerate(JORNADAS, start=1))

        cpf = _prompt_update("CPF", cur_cpf, _parse_cpf)
        departamento = _prompt_update("Departamento", cur_depto, _parse_text(5))
        formacao = _prompt_update("Formação", cur_form, _parse_enum(FORMACOES), extra_hint=form_hint)
        data_admissao = _prompt_update("Data de admissão", cur_adm, _parse_date, extra_hint="AAAA-MM-DD")
        tipo_jornada = _prompt_update(
            "Tipo de jornada de trabalho",
            cur_jornada,
            _parse_enum(JORNADAS),
            extra_hint=jornada_hint,
        )
        salario = _prompt_update("Salário", cur_sal, _parse_float)

        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE universidade.professor
                SET cpf = %s,
                    departamento = %s,
                    formacao = %s,
                    data_admissao = %s,
                    tipo_jornada_trabalho = %s,
                    salario = %s
                WHERE mat_professor = %s
                RETURNING mat_professor, cpf, departamento, formacao,
                          data_admissao, tipo_jornada_trabalho, salario;
                """,
                (cpf, departamento, formacao, data_admissao, tipo_jornada, salario, mat),
            )
            rows = cur.fetchall()
            columns = [desc[0] for desc in cur.description]
            rowcount = cur.rowcount
        conn.commit()
        print_operation_result("UPDATE universidade.professor", columns, rows, rowcount)
    except psycopg2.Error as exc:
        conn.rollback()
        print_pg_error(exc)


def deletar_professor(conn: psycopg2.extensions.connection) -> None:
    print("\n--- Deletar de universidade.professor ---")
    mat = _prompt_text("Matrícula do professor a deletar", required=True, max_len=7)

    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT mat_professor, cpf, departamento, formacao,
                       data_admissao, tipo_jornada_trabalho, salario
                FROM universidade.professor
                WHERE mat_professor = %s;
                """,
                (mat,),
            )
            current = cur.fetchone()
            columns = [desc[0] for desc in cur.description]

        if current is None:
            print_operation_result("DELETE universidade.professor (registro não encontrado)", columns, [], 0)
            return

        print("\nRegistro selecionado para exclusão:")
        print_table(columns, [current])
        if not _confirm_delete():
            print("Operação cancelada. Linhas afetadas: 0")
            return

        with conn.cursor() as cur:
            cur.execute(
                """
                DELETE FROM universidade.professor
                WHERE mat_professor = %s
                RETURNING mat_professor, cpf, departamento, formacao,
                          data_admissao, tipo_jornada_trabalho, salario;
                """,
                (mat,),
            )
            rows = cur.fetchall()
            columns = [desc[0] for desc in cur.description]
            rowcount = cur.rowcount
        conn.commit()
        print_operation_result("DELETE universidade.professor", columns, rows, rowcount)
    except psycopg2.Error as exc:
        conn.rollback()
        print_pg_error(exc)


# ===========================================================================
# CRUD: universidade.turma
# ===========================================================================


def _sync_turma_seq_if_needed(cur: psycopg2.extensions.cursor) -> None:
    """Garante que seq_turma não colida com IDs já inseridos manualmente."""
    cur.execute(
        """
        SELECT setval(
            'universidade.seq_turma',
            GREATEST(
                COALESCE((SELECT MAX(id_turma) FROM universidade.turma), 1),
                (SELECT last_value FROM universidade.seq_turma)
            ),
            EXISTS (SELECT 1 FROM universidade.turma)
        );
        """
    )


def inserir_turma(conn: psycopg2.extensions.connection) -> None:
    print("\n--- Inserir em universidade.turma ---")
    _print_reference_hint(
        conn,
        "Disciplinas existentes",
        "SELECT cod_disc FROM universidade.disciplina ORDER BY cod_disc;",
    )
    _print_reference_hint(
        conn,
        "Semestres existentes (ano, semestre)",
        "SELECT ano, semestre FROM universidade.semestre ORDER BY ano, semestre;",
    )

    id_turma = _prompt_int("ID da turma (Enter para gerar automaticamente via seq_turma)", required=False)
    cod_disc = _prompt_text("Código da disciplina (obrigatório, máx. 8)", required=True, max_len=8)
    numero = _prompt_int("Número da turma (Enter para NULL)", required=False)
    ano = _prompt_int("Ano do semestre (Enter para NULL)", required=False)
    semestre = _prompt_int("Semestre (Enter para NULL)", required=False)

    try:
        with conn.cursor() as cur:
            if id_turma is None:
                _sync_turma_seq_if_needed(cur)
                cur.execute(
                    """
                    INSERT INTO universidade.turma (cod_disc, numero, ano, semestre)
                    VALUES (%s, %s, %s, %s)
                    RETURNING id_turma, cod_disc, numero, ano, semestre;
                    """,
                    (cod_disc, numero, ano, semestre),
                )
            else:
                cur.execute(
                    """
                    INSERT INTO universidade.turma (id_turma, cod_disc, numero, ano, semestre)
                    VALUES (%s, %s, %s, %s, %s)
                    RETURNING id_turma, cod_disc, numero, ano, semestre;
                    """,
                    (id_turma, cod_disc, numero, ano, semestre),
                )
            rows = cur.fetchall()
            columns = [desc[0] for desc in cur.description]
            rowcount = cur.rowcount
        conn.commit()
        print_operation_result("INSERT universidade.turma", columns, rows, rowcount)
    except psycopg2.Error as exc:
        conn.rollback()
        print_pg_error(exc)


def listar_turmas(conn: psycopg2.extensions.connection) -> None:
    print("\n--- Listar universidade.turma ---")
    id_turma = _prompt_int("Filtrar por id_turma (Enter para listar todas)", required=False)

    try:
        with conn.cursor() as cur:
            if id_turma is not None:
                cur.execute(
                    """
                    SELECT id_turma, cod_disc, numero, ano, semestre
                    FROM universidade.turma
                    WHERE id_turma = %s
                    ORDER BY id_turma;
                    """,
                    (id_turma,),
                )
            else:
                cur.execute(
                    """
                    SELECT id_turma, cod_disc, numero, ano, semestre
                    FROM universidade.turma
                    ORDER BY id_turma;
                    """
                )
            rows = cur.fetchall()
            columns = [desc[0] for desc in cur.description]
            rowcount = cur.rowcount
        print_operation_result("SELECT universidade.turma", columns, rows, rowcount)
    except psycopg2.Error as exc:
        conn.rollback()
        print_pg_error(exc)


def atualizar_turma(conn: psycopg2.extensions.connection) -> None:
    print("\n--- Atualizar universidade.turma ---")
    id_turma = _prompt_int("ID da turma a atualizar", required=True)

    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id_turma, cod_disc, numero, ano, semestre
                FROM universidade.turma
                WHERE id_turma = %s;
                """,
                (id_turma,),
            )
            current = cur.fetchone()
            columns = [desc[0] for desc in cur.description]

        if current is None:
            print_operation_result("UPDATE universidade.turma (registro não encontrado)", columns, [], 0)
            return

        print("\nRegistro atual:")
        print_table(columns, [current])
        _print_reference_hint(
            conn,
            "Disciplinas existentes",
            "SELECT cod_disc FROM universidade.disciplina ORDER BY cod_disc;",
        )
        _print_reference_hint(
            conn,
            "Semestres existentes (ano, semestre)",
            "SELECT ano, semestre FROM universidade.semestre ORDER BY ano, semestre;",
        )

        _, cur_disc, cur_num, cur_ano, cur_sem = current
        cod_disc = _prompt_update("Código da disciplina", cur_disc, _parse_text(8), nullable=False)
        numero = _prompt_update("Número da turma", cur_num, _parse_int)
        ano = _prompt_update("Ano", cur_ano, _parse_int)
        semestre = _prompt_update("Semestre", cur_sem, _parse_int)

        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE universidade.turma
                SET cod_disc = %s,
                    numero = %s,
                    ano = %s,
                    semestre = %s
                WHERE id_turma = %s
                RETURNING id_turma, cod_disc, numero, ano, semestre;
                """,
                (cod_disc, numero, ano, semestre, id_turma),
            )
            rows = cur.fetchall()
            columns = [desc[0] for desc in cur.description]
            rowcount = cur.rowcount
        conn.commit()
        print_operation_result("UPDATE universidade.turma", columns, rows, rowcount)
    except psycopg2.Error as exc:
        conn.rollback()
        print_pg_error(exc)


def deletar_turma(conn: psycopg2.extensions.connection) -> None:
    print("\n--- Deletar de universidade.turma ---")
    id_turma = _prompt_int("ID da turma a deletar", required=True)

    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id_turma, cod_disc, numero, ano, semestre
                FROM universidade.turma
                WHERE id_turma = %s;
                """,
                (id_turma,),
            )
            current = cur.fetchone()
            columns = [desc[0] for desc in cur.description]

        if current is None:
            print_operation_result("DELETE universidade.turma (registro não encontrado)", columns, [], 0)
            return

        print("\nRegistro selecionado para exclusão:")
        print_table(columns, [current])
        if not _confirm_delete():
            print("Operação cancelada. Linhas afetadas: 0")
            return

        with conn.cursor() as cur:
            cur.execute(
                """
                DELETE FROM universidade.turma
                WHERE id_turma = %s
                RETURNING id_turma, cod_disc, numero, ano, semestre;
                """,
                (id_turma,),
            )
            rows = cur.fetchall()
            columns = [desc[0] for desc in cur.description]
            rowcount = cur.rowcount
        conn.commit()
        print_operation_result("DELETE universidade.turma", columns, rows, rowcount)
    except psycopg2.Error as exc:
        conn.rollback()
        print_pg_error(exc)


# ===========================================================================
# CRUD: universidade.leciona
# ===========================================================================


def inserir_leciona(conn: psycopg2.extensions.connection) -> None:
    print("\n--- Inserir em universidade.leciona ---")
    id_turma = _prompt_int("ID da turma (obrigatório)", required=True)
    mat_professor = _prompt_text("Matrícula do professor (obrigatório, máx. 7)", required=True, max_len=7)

    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO universidade.leciona (id_turma, mat_professor)
                VALUES (%s, %s)
                RETURNING id_turma, mat_professor;
                """,
                (id_turma, mat_professor),
            )
            rows = cur.fetchall()
            columns = [desc[0] for desc in cur.description]
            rowcount = cur.rowcount
        conn.commit()
        print_operation_result("INSERT universidade.leciona", columns, rows, rowcount)
    except psycopg2.Error as exc:
        conn.rollback()
        print_pg_error(exc)


def listar_leciona(conn: psycopg2.extensions.connection) -> None:
    print("\n--- Listar universidade.leciona ---")
    id_turma = _prompt_int("Filtrar por id_turma (Enter para ignorar)", required=False)
    mat_professor = _prompt_text("Filtrar por mat_professor (Enter para ignorar)", max_len=7)

    conditions = []
    params: list[Any] = []
    if id_turma is not None:
        conditions.append("id_turma = %s")
        params.append(id_turma)
    if mat_professor is not None:
        conditions.append("mat_professor = %s")
        params.append(mat_professor)

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    sql = f"""
        SELECT id_turma, mat_professor
        FROM universidade.leciona
        {where_clause}
        ORDER BY id_turma, mat_professor;
    """

    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()
            columns = [desc[0] for desc in cur.description]
            rowcount = cur.rowcount
        print_operation_result("SELECT universidade.leciona", columns, rows, rowcount)
    except psycopg2.Error as exc:
        conn.rollback()
        print_pg_error(exc)


def atualizar_leciona(conn: psycopg2.extensions.connection) -> None:
    print("\n--- Atualizar universidade.leciona ---")
    id_turma_atual = _prompt_int("ID da turma atual", required=True)
    mat_prof_atual = _prompt_text("Matrícula do professor atual", required=True, max_len=7)

    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id_turma, mat_professor
                FROM universidade.leciona
                WHERE id_turma = %s AND mat_professor = %s;
                """,
                (id_turma_atual, mat_prof_atual),
            )
            current = cur.fetchone()
            columns = [desc[0] for desc in cur.description]

        if current is None:
            print_operation_result("UPDATE universidade.leciona (registro não encontrado)", columns, [], 0)
            return

        print("\nRegistro atual:")
        print_table(columns, [current])

        novo_id_turma = _prompt_update("Novo ID da turma", current[0], _parse_int, nullable=False)
        nova_mat_prof = _prompt_update("Nova matrícula do professor", current[1], _parse_text(7), nullable=False)

        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE universidade.leciona
                SET id_turma = %s,
                    mat_professor = %s
                WHERE id_turma = %s AND mat_professor = %s
                RETURNING id_turma, mat_professor;
                """,
                (novo_id_turma, nova_mat_prof, id_turma_atual, mat_prof_atual),
            )
            rows = cur.fetchall()
            columns = [desc[0] for desc in cur.description]
            rowcount = cur.rowcount
        conn.commit()
        print_operation_result("UPDATE universidade.leciona", columns, rows, rowcount)
    except psycopg2.Error as exc:
        conn.rollback()
        print_pg_error(exc)


def deletar_leciona(conn: psycopg2.extensions.connection) -> None:
    print("\n--- Deletar de universidade.leciona ---")
    id_turma = _prompt_int("ID da turma do vínculo a deletar", required=True)
    mat_professor = _prompt_text("Matrícula do professor do vínculo a deletar", required=True, max_len=7)

    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id_turma, mat_professor
                FROM universidade.leciona
                WHERE id_turma = %s AND mat_professor = %s;
                """,
                (id_turma, mat_professor),
            )
            current = cur.fetchone()
            columns = [desc[0] for desc in cur.description]

        if current is None:
            print_operation_result("DELETE universidade.leciona (registro não encontrado)", columns, [], 0)
            return

        print("\nRegistro selecionado para exclusão:")
        print_table(columns, [current])
        if not _confirm_delete():
            print("Operação cancelada. Linhas afetadas: 0")
            return

        with conn.cursor() as cur:
            cur.execute(
                """
                DELETE FROM universidade.leciona
                WHERE id_turma = %s AND mat_professor = %s
                RETURNING id_turma, mat_professor;
                """,
                (id_turma, mat_professor),
            )
            rows = cur.fetchall()
            columns = [desc[0] for desc in cur.description]
            rowcount = cur.rowcount
        conn.commit()
        print_operation_result("DELETE universidade.leciona", columns, rows, rowcount)
    except psycopg2.Error as exc:
        conn.rollback()
        print_pg_error(exc)
