"""Aplicação de terminal com CRUD MongoDB para usuario, estudante, vinculo e curso."""

from __future__ import annotations

import datetime
from typing import Any, Callable, Sequence

from pymongo.database import Database
from pymongo.errors import DuplicateKeyError, PyMongoError, WriteError

from mongo_db import configure_console, format_doc, get_mongo_database

GRAUS = ("Bacharelado", "Licenciatura Plena")
TURNOS = ("Matutino", "Vespertino", "Noturno", "Turno Indefinido")
NIVEIS = ("Graduação", "Mestrado", "Doutorado", "Lato")
STATUS_VINCULO = ("Ativo", "Cancelada", "Formando", "Graduado")


# ===========================================================================
# Exibição padronizada (documento afetado + contagem antes/depois)
# ===========================================================================


def _count_total_vinculos(db: Database) -> int:
    pipeline = [
        {"$project": {"qtd": {"$size": {"$ifNull": ["$vinculos", []]}}}},
        {"$group": {"_id": None, "total": {"$sum": "$qtd"}}},
    ]
    res = list(db["estudantes"].aggregate(pipeline))
    return int(res[0]["total"]) if res else 0


def _next_int_id(db: Database, collection: str) -> int:
    doc = db[collection].find_one(sort=[("_id", -1)], projection={"_id": 1})
    return int(doc["_id"]) + 1 if doc and isinstance(doc["_id"], int) else 1


def _next_vinculo_id(db: Database) -> int:
    pipeline = [
        {"$unwind": "$vinculos"},
        {"$group": {"_id": None, "max_id": {"$max": "$vinculos.id_vinculo"}}},
    ]
    res = list(db["estudantes"].aggregate(pipeline))
    return int(res[0]["max_id"]) + 1 if res and res[0]["max_id"] is not None else 1


def print_crud_summary(
    operacao: str,
    colecao: str,
    count_before: int,
    count_after: int,
    affected: Any,
    extra_lines: Sequence[str] = (),
) -> None:
    """Exibe contagem antes/depois, efeitos referenciais e documento(s) afetado(s)."""
    sep = "=" * 66
    print(f"\n{sep}")
    print(f" OPERAÇÃO: {operacao} | Coleção: {colecao}")
    print("-" * 66)
    print(f" Contagem de documentos ANTES : {count_before}")
    print(f" Contagem de documentos DEPOIS: {count_after}")
    for line in extra_lines:
        print(f" {line}")
    print("-" * 66)
    print(" Documento(s) afetado(s) / retornado(s):")
    if affected is None or affected == []:
        print("  (nenhum documento)")
    else:
        print(format_doc(affected))
    print(sep)


def print_mongo_error(exc: PyMongoError) -> None:
    """Exibe erros de validação ($jsonSchema), chave duplicada ou conexão."""
    print("\n[ERRO NO MONGODB]")
    if isinstance(exc, DuplicateKeyError):
        print("Violação de unicidade (chave primária _id ou índice único):")
        print(f"  {exc.details.get('errmsg', str(exc)) if exc.details else exc}")
    elif isinstance(exc, WriteError):
        print("Violação de validação ($jsonSchema) ou restrição de escrita:")
        print(f"  {exc.details.get('errmsg', str(exc)) if exc.details else exc}")
    else:
        print(f"  {exc}")


# ===========================================================================
# Utilitários de leitura e validação de entrada
# ===========================================================================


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
                print("  CPF obrigatório (apenas números, até 13 dígitos).")
                continue
            return None
        digits = raw.replace(".", "").replace("-", "")
        if not digits.isdigit() or len(digits) > 13:
            print("  CPF inválido. Informe apenas dígitos (até 13 dígitos).")
            continue
        return int(digits)


def _prompt_date(label: str) -> datetime.datetime | None:
    while True:
        raw = input(f"{label} (AAAA-MM-DD, Enter para NULL): ").strip()
        if not raw:
            return None
        try:
            d = datetime.date.fromisoformat(raw)
            return datetime.datetime(d.year, d.month, d.day)
        except ValueError:
            print("  Data inválida. Use AAAA-MM-DD (ex.: 2000-05-15).")


def _prompt_array(label: str) -> list[str] | None:
    raw = input(f"{label} (separados por vírgula, Enter para NULL): ").strip()
    if not raw:
        return None
    items = [item.strip() for item in raw.split(",") if item.strip()]
    return items if items else None


def _prompt_int(label: str, required: bool = False, min_val: int | None = None) -> int | None:
    while True:
        raw = input(f"{label}: ").strip()
        if not raw:
            if required:
                print("  Número inteiro obrigatório.")
                continue
            return None
        try:
            val = int(raw)
        except ValueError:
            print("  Informe um número inteiro válido.")
            continue
        if min_val is not None and val < min_val:
            print(f"  Valor deve ser maior ou igual a {min_val}.")
            continue
        return val


def _prompt_float(
    label: str,
    min_val: float | None = None,
    max_val: float | None = None,
) -> float | None:
    while True:
        raw = input(f"{label} (Enter para NULL): ").strip()
        if not raw:
            return None
        try:
            val = float(raw.replace(",", "."))
        except ValueError:
            print("  Informe um número decimal válido (ex.: 8.5).")
            continue
        if min_val is not None and val < min_val:
            print(f"  Valor deve ser >= {min_val}.")
            continue
        if max_val is not None and val > max_val:
            print(f"  Valor deve ser <= {max_val}.")
            continue
        return val


def _prompt_enum(label: str, options: Sequence[str], required: bool = False) -> str | None:
    options_display = ", ".join(f"{idx}={opt}" for idx, opt in enumerate(options, start=1))
    suffix = "(obrigatório)" if required else "(Enter para NULL)"
    while True:
        raw = input(f"{label} [{options_display}] {suffix}: ").strip()
        if not raw:
            if required:
                print("  Valor obrigatório.")
                continue
            return None
        if raw.isdigit():
            idx = int(raw)
            if 1 <= idx <= len(options):
                return options[idx - 1]
        for opt in options:
            if raw.lower() == opt.lower():
                return opt
        print(f"  Opção inválida. Escolha 1-{len(options)} ou digite um valor válido.")


def _format_current(val: Any) -> str:
    if val is None:
        return "NULL"
    if isinstance(val, datetime.datetime):
        return val.date().isoformat()
    if isinstance(val, list):
        return ", ".join(str(x) for x in val) if val else "[]"
    return str(val)


def _prompt_update(
    label: str,
    current: Any,
    parser: Callable[[str], Any],
    nullable: bool = True,
    extra_hint: str = "",
) -> Any:
    hints = ["Enter=manter"]
    if nullable:
        hints.append("NULL=limpar")
    if extra_hint:
        hints.append(extra_hint)
    while True:
        raw = input(f"{label} [atual: {_format_current(current)}] ({', '.join(hints)}): ").strip()
        if not raw:
            return current
        if nullable and raw.upper() == "NULL":
            return None
        try:
            return parser(raw)
        except ValueError as exc:
            print(f"  {exc}")


def _parse_text(max_len: int | None = None) -> Callable[[str], str]:
    def _p(raw: str) -> str:
        if max_len is not None and len(raw) > max_len:
            raise ValueError(f"Máximo de {max_len} caracteres.")
        return raw

    return _p


def _parse_cpf(raw: str) -> int:
    digits = raw.replace(".", "").replace("-", "")
    if not digits.isdigit() or len(digits) > 13:
        raise ValueError("CPF inválido (apenas números, até 13 dígitos).")
    return int(digits)


def _parse_date(raw: str) -> datetime.datetime:
    try:
        d = datetime.date.fromisoformat(raw)
        return datetime.datetime(d.year, d.month, d.day)
    except ValueError as exc:
        raise ValueError("Data inválida. Use AAAA-MM-DD.") from exc


def _parse_array(raw: str) -> list[str]:
    items = [item.strip() for item in raw.split(",") if item.strip()]
    if not items:
        raise ValueError("Informe ao menos um valor separado por vírgula ou NULL.")
    return items


def _parse_int(min_val: int | None = None) -> Callable[[str], int]:
    def _p(raw: str) -> int:
        try:
            val = int(raw)
        except ValueError as exc:
            raise ValueError("Informe um número inteiro válido.") from exc
        if min_val is not None and val < min_val:
            raise ValueError(f"Valor mínimo permitido: {min_val}.")
        return val

    return _p


def _parse_float(min_val: float | None = None, max_val: float | None = None) -> Callable[[str], float]:
    def _p(raw: str) -> float:
        try:
            val = float(raw.replace(",", "."))
        except ValueError as exc:
            raise ValueError("Informe um número decimal válido.") from exc
        if min_val is not None and val < min_val:
            raise ValueError(f"Valor mínimo permitido: {min_val}.")
        if max_val is not None and val > max_val:
            raise ValueError(f"Valor máximo permitido: {max_val}.")
        return val

    return _p


def _parse_enum(options: Sequence[str]) -> Callable[[str], str]:
    def _p(raw: str) -> str:
        if raw.isdigit():
            idx = int(raw)
            if 1 <= idx <= len(options):
                return options[idx - 1]
        for opt in options:
            if raw.lower() == opt.lower():
                return opt
        opts = ", ".join(f"{i}={o}" for i, o in enumerate(options, start=1))
        raise ValueError(f"Valor inválido. Opções: {opts}.")

    return _p


def _confirm(msg: str = "Confirma a exclusão? (s/N): ") -> bool:
    return input(msg).strip().lower() in ("s", "sim")


# ===========================================================================
# CRUD 1: usuarios (tabela usuario)
# ===========================================================================


def inserir_usuario(db: Database) -> None:
    print("\n--- Inserir em usuarios ---")
    cpf = _prompt_cpf("CPF (_id, obrigatório, até 13 dígitos)", required=True)
    nome = _prompt_text("Nome (obrigatório, máx. 100)", required=True, max_len=100)
    data_nasc = _prompt_date("Data de nascimento")
    email = _prompt_array("E-mails")
    telefone = _prompt_array("Telefones")
    login = _prompt_text("Login (único, máx. 45, Enter para NULL)", max_len=45)
    senha = _prompt_text("Senha (máx. 32, Enter para NULL)", max_len=32)

    doc = {
        "_id": cpf,
        "nome": nome,
        "data_nascimento": data_nasc,
        "email": email,
        "telefone": telefone,
        "login": login,
        "senha": senha,
    }

    col = db["usuarios"]
    before = col.count_documents({})
    try:
        col.insert_one(doc)
        after = col.count_documents({})
        inserted = col.find_one({"_id": cpf})
        print_crud_summary("INSERT usuario", "usuarios", before, after, inserted)
    except PyMongoError as exc:
        print_mongo_error(exc)


def listar_usuarios(db: Database) -> None:
    print("\n--- Listar / Buscar em usuarios ---")
    print("  1. Listar todos")
    print("  2. Buscar por CPF (_id)")
    print("  3. Buscar por nome (contém)")
    print("  4. Buscar por login")
    modo = input("Escolha o filtro [1]: ").strip() or "1"

    query: dict[str, Any] = {}
    if modo == "2":
        cpf = _prompt_cpf("CPF", required=True)
        query = {"_id": cpf}
    elif modo == "3":
        termo = _prompt_text("Parte do nome", required=True)
        query = {"nome": {"$regex": termo, "$options": "i"}}
    elif modo == "4":
        login = _prompt_text("Login exato", required=True)
        query = {"login": login}

    col = db["usuarios"]
    total = col.count_documents({})
    docs = list(col.find(query).sort("_id", 1))
    print_crud_summary(
        "FIND usuario",
        "usuarios",
        total,
        total,
        docs,
        extra_lines=[f"Documentos encontrados na busca: {len(docs)}"],
    )


def atualizar_usuario(db: Database) -> None:
    print("\n--- Atualizar em usuarios ---")
    cpf = _prompt_cpf("CPF (_id) do usuário a atualizar", required=True)
    col = db["usuarios"]
    before = col.count_documents({})
    current = col.find_one({"_id": cpf})

    if current is None:
        print_crud_summary("UPDATE usuario (não encontrado)", "usuarios", before, before, None)
        return

    print("\nDocumento atual:")
    print(format_doc(current))

    nome = _prompt_update("Nome", current.get("nome"), _parse_text(100), nullable=False)
    data_nasc = _prompt_update("Data de nascimento", current.get("data_nascimento"), _parse_date, extra_hint="AAAA-MM-DD")
    email = _prompt_update("E-mails", current.get("email"), _parse_array, extra_hint="vírgula")
    telefone = _prompt_update("Telefones", current.get("telefone"), _parse_array, extra_hint="vírgula")
    login = _prompt_update("Login", current.get("login"), _parse_text(45))
    senha = _prompt_update("Senha", current.get("senha"), _parse_text(32))

    update_fields = {
        "nome": nome,
        "data_nascimento": data_nasc,
        "email": email,
        "telefone": telefone,
        "login": login,
        "senha": senha,
    }

    try:
        col.update_one({"_id": cpf}, {"$set": update_fields})
        extra: list[str] = []

        # Mantém nomes embutidos em turmas sincronizados (Extended Reference)
        if nome != current.get("nome"):
            est = db["estudantes"].find_one({"cpf": cpf}, {"_id": 1})
            if est:
                res_m = db["turmas"].update_many(
                    {"matriculas.mat_estudante": est["_id"]},
                    {"$set": {"matriculas.$[m].nome_estudante": nome}},
                    array_filters=[{"m.mat_estudante": est["_id"]}],
                )
                if res_m.modified_count:
                    extra.append(
                        f"Sincronizado nome_estudante em {res_m.modified_count} turma(s) (Extended Reference)."
                    )
            prof = db["professores"].find_one({"cpf": cpf}, {"_id": 1})
            if prof:
                res_p = db["turmas"].update_many(
                    {"professores.mat_professor": prof["_id"]},
                    {"$set": {"professores.$[p].nome": nome}},
                    array_filters=[{"p.mat_professor": prof["_id"]}],
                )
                if res_p.modified_count:
                    extra.append(
                        f"Sincronizado nome do professor em {res_p.modified_count} turma(s) (Extended Reference)."
                    )

        after = col.count_documents({})
        updated = col.find_one({"_id": cpf})
        print_crud_summary("UPDATE usuario", "usuarios", before, after, updated, extra_lines=extra)
    except PyMongoError as exc:
        print_mongo_error(exc)


def deletar_usuario(db: Database) -> None:
    print("\n--- Deletar em usuarios ---")
    cpf = _prompt_cpf("CPF (_id) do usuário a deletar", required=True)
    col = db["usuarios"]
    before = col.count_documents({})
    current = col.find_one({"_id": cpf})

    if current is None:
        print_crud_summary("DELETE usuario (não encontrado)", "usuarios", before, before, None)
        return

    print("\nDocumento selecionado:")
    print(format_doc(current))

    dep_est = db["estudantes"].count_documents({"cpf": cpf})
    dep_prof = db["professores"].count_documents({"cpf": cpf})
    if dep_est or dep_prof:
        print(
            f"\n[INTEGRIDADE REFERENCIAL - ON DELETE SET NULL] "
            f"Este CPF é referenciado por {dep_est} estudante(s) e {dep_prof} professor(es). "
            "Ao deletar, o campo 'cpf' desses documentos será definido como NULL."
        )

    if not _confirm():
        print("Operação cancelada.")
        return

    try:
        extra: list[str] = []
        if dep_est:
            res_e = db["estudantes"].update_many({"cpf": cpf}, {"$set": {"cpf": None}})
            extra.append(f"ON DELETE SET NULL -> estudantes.cpf zerado em {res_e.modified_count} documento(s).")
        if dep_prof:
            res_p = db["professores"].update_many({"cpf": cpf}, {"$set": {"cpf": None}})
            extra.append(f"ON DELETE SET NULL -> professores.cpf zerado em {res_p.modified_count} documento(s).")

        col.delete_one({"_id": cpf})
        after = col.count_documents({})
        print_crud_summary("DELETE usuario", "usuarios", before, after, current, extra_lines=extra)
    except PyMongoError as exc:
        print_mongo_error(exc)


# ===========================================================================
# CRUD 2: cursos (tabela curso)
# ===========================================================================


def inserir_curso(db: Database) -> None:
    print("\n--- Inserir em cursos ---")
    id_curso = _prompt_int("idCurso (_id, Enter para gerar automaticamente)", required=False, min_val=1)
    if id_curso is None:
        id_curso = _next_int_id(db, "cursos")
        print(f"  -> idCurso gerado: {id_curso}")

    nome = _prompt_text("Nome do curso (obrigatório, máx. 100)", required=True, max_len=100)
    grau = _prompt_enum("Grau", GRAUS, required=False)
    turno = _prompt_enum("Turno", TURNOS, required=True)
    campus = _prompt_text("Campus (máx. 100, Enter para NULL)", max_len=100)
    nivel = _prompt_enum("Nível", NIVEIS, required=False)

    doc = {
        "_id": id_curso,
        "nome": nome,
        "grau": grau,
        "turno": turno,
        "campus": campus,
        "nivel": nivel,
    }

    col = db["cursos"]
    before = col.count_documents({})
    try:
        col.insert_one(doc)
        after = col.count_documents({})
        inserted = col.find_one({"_id": id_curso})
        print_crud_summary("INSERT curso", "cursos", before, after, inserted)
    except PyMongoError as exc:
        print_mongo_error(exc)


def listar_cursos(db: Database) -> None:
    print("\n--- Listar / Buscar em cursos ---")
    print("  1. Listar todos")
    print("  2. Buscar por idCurso (_id)")
    print("  3. Buscar por nome (contém)")
    print("  4. Buscar por campus (contém)")
    modo = input("Escolha o filtro [1]: ").strip() or "1"

    query: dict[str, Any] = {}
    if modo == "2":
        id_curso = _prompt_int("idCurso", required=True, min_val=1)
        query = {"_id": id_curso}
    elif modo == "3":
        termo = _prompt_text("Parte do nome", required=True)
        query = {"nome": {"$regex": termo, "$options": "i"}}
    elif modo == "4":
        termo = _prompt_text("Parte do campus", required=True)
        query = {"campus": {"$regex": termo, "$options": "i"}}

    col = db["cursos"]
    total = col.count_documents({})
    docs = list(col.find(query).sort("_id", 1))
    print_crud_summary(
        "FIND curso",
        "cursos",
        total,
        total,
        docs,
        extra_lines=[f"Documentos encontrados na busca: {len(docs)}"],
    )


def atualizar_curso(db: Database) -> None:
    print("\n--- Atualizar em cursos ---")
    id_curso = _prompt_int("idCurso (_id) do curso a atualizar", required=True, min_val=1)
    col = db["cursos"]
    before = col.count_documents({})
    current = col.find_one({"_id": id_curso})

    if current is None:
        print_crud_summary("UPDATE curso (não encontrado)", "cursos", before, before, None)
        return

    print("\nDocumento atual:")
    print(format_doc(current))

    grau_hint = ", ".join(f"{i}={v}" for i, v in enumerate(GRAUS, start=1))
    turno_hint = ", ".join(f"{i}={v}" for i, v in enumerate(TURNOS, start=1))
    nivel_hint = ", ".join(f"{i}={v}" for i, v in enumerate(NIVEIS, start=1))

    nome = _prompt_update("Nome", current.get("nome"), _parse_text(100), nullable=False)
    grau = _prompt_update("Grau", current.get("grau"), _parse_enum(GRAUS), extra_hint=grau_hint)
    turno = _prompt_update("Turno", current.get("turno"), _parse_enum(TURNOS), nullable=False, extra_hint=turno_hint)
    campus = _prompt_update("Campus", current.get("campus"), _parse_text(100))
    nivel = _prompt_update("Nível", current.get("nivel"), _parse_enum(NIVEIS), extra_hint=nivel_hint)

    try:
        col.update_one(
            {"_id": id_curso},
            {"$set": {"nome": nome, "grau": grau, "turno": turno, "campus": campus, "nivel": nivel}},
        )
        after = col.count_documents({})
        updated = col.find_one({"_id": id_curso})
        print_crud_summary("UPDATE curso", "cursos", before, after, updated)
    except PyMongoError as exc:
        print_mongo_error(exc)


def deletar_curso(db: Database) -> None:
    print("\n--- Deletar em cursos ---")
    id_curso = _prompt_int("idCurso (_id) do curso a deletar", required=True, min_val=1)
    col = db["cursos"]
    before = col.count_documents({})
    current = col.find_one({"_id": id_curso})

    if current is None:
        print_crud_summary("DELETE curso (não encontrado)", "cursos", before, before, None)
        return

    print("\nDocumento selecionado:")
    print(format_doc(current))

    dep_estudantes = db["estudantes"].count_documents({"vinculos.id_curso": id_curso})
    if dep_estudantes:
        print(
            f"\n[INTEGRIDADE REFERENCIAL - ON DELETE SET NULL] "
            f"Este curso é referenciado em vínculos de {dep_estudantes} estudante(s). "
            "Ao deletar, o campo 'id_curso' desses vínculos será definido como NULL."
        )

    if not _confirm():
        print("Operação cancelada.")
        return

    try:
        extra: list[str] = []
        if dep_estudantes:
            res = db["estudantes"].update_many(
                {"vinculos.id_curso": id_curso},
                {"$set": {"vinculos.$[v].id_curso": None}},
                array_filters=[{"v.id_curso": id_curso}],
            )
            extra.append(
                f"ON DELETE SET NULL -> vinculos[].id_curso zerado em {res.modified_count} estudante(s)."
            )

        col.delete_one({"_id": id_curso})
        after = col.count_documents({})
        print_crud_summary("DELETE curso", "cursos", before, after, current, extra_lines=extra)
    except PyMongoError as exc:
        print_mongo_error(exc)


# ===========================================================================
# CRUD 3: estudantes (tabela estudante + array vinculos embutido)
# ===========================================================================


def inserir_estudante(db: Database) -> None:
    print("\n--- Inserir em estudantes ---")
    mat = _prompt_text("mat_estudante (_id, obrigatório, máx. 7, ex.: E114)", required=True, max_len=7)
    cpf = _prompt_cpf("CPF de usuário existente (único, Enter para NULL)", required=False)

    # Integridade referencial: fk_usuario (cpf -> usuarios._id)
    if cpf is not None and db["usuarios"].find_one({"_id": cpf}, {"_id": 1}) is None:
        print(f"\n[INTEGRIDADE REFERENCIAL BLOQUEADA] Não existe usuário com CPF {cpf} em 'usuarios'.")
        return

    mc = _prompt_float("MC (0 a 99)", min_val=0, max_val=99)
    ano_ingresso = _prompt_int("Ano de ingresso (Enter para NULL)", required=False)

    doc = {
        "_id": mat,
        "cpf": cpf,
        "mc": mc,
        "ano_ingresso": ano_ingresso,
        "vinculos": [],
    }

    col = db["estudantes"]
    before = col.count_documents({})
    try:
        col.insert_one(doc)
        after = col.count_documents({})
        inserted = col.find_one({"_id": mat})
        print_crud_summary("INSERT estudante", "estudantes", before, after, inserted)
    except PyMongoError as exc:
        print_mongo_error(exc)


def listar_estudantes(db: Database) -> None:
    print("\n--- Listar / Buscar em estudantes ---")
    print("  1. Listar todos")
    print("  2. Buscar por mat_estudante (_id)")
    print("  3. Buscar por CPF")
    print("  4. Buscar por ano de ingresso")
    modo = input("Escolha o filtro [1]: ").strip() or "1"

    query: dict[str, Any] = {}
    if modo == "2":
        mat = _prompt_text("mat_estudante", required=True, max_len=7)
        query = {"_id": mat}
    elif modo == "3":
        cpf = _prompt_cpf("CPF", required=True)
        query = {"cpf": cpf}
    elif modo == "4":
        ano = _prompt_int("Ano de ingresso", required=True)
        query = {"ano_ingresso": ano}

    col = db["estudantes"]
    total = col.count_documents({})
    docs = list(col.find(query).sort("_id", 1))
    print_crud_summary(
        "FIND estudante",
        "estudantes",
        total,
        total,
        docs,
        extra_lines=[f"Documentos encontrados na busca: {len(docs)}"],
    )


def atualizar_estudante(db: Database) -> None:
    print("\n--- Atualizar em estudantes ---")
    mat = _prompt_text("mat_estudante (_id) do estudante a atualizar", required=True, max_len=7)
    col = db["estudantes"]
    before = col.count_documents({})
    current = col.find_one({"_id": mat})

    if current is None:
        print_crud_summary("UPDATE estudante (não encontrado)", "estudantes", before, before, None)
        return

    print("\nDocumento atual:")
    print(format_doc(current))

    cpf = _prompt_update("CPF (referência a usuarios._id)", current.get("cpf"), _parse_cpf)
    if cpf is not None and db["usuarios"].find_one({"_id": cpf}, {"_id": 1}) is None:
        print(f"\n[INTEGRIDADE REFERENCIAL BLOQUEADA] Não existe usuário com CPF {cpf} em 'usuarios'.")
        return

    mc = _prompt_update("MC (0 a 99)", current.get("mc"), _parse_float(0, 99))
    ano_ingresso = _prompt_update("Ano de ingresso", current.get("ano_ingresso"), _parse_int())

    try:
        col.update_one(
            {"_id": mat},
            {"$set": {"cpf": cpf, "mc": mc, "ano_ingresso": ano_ingresso}},
        )
        after = col.count_documents({})
        updated = col.find_one({"_id": mat})
        print_crud_summary("UPDATE estudante", "estudantes", before, after, updated)
    except PyMongoError as exc:
        print_mongo_error(exc)


def deletar_estudante(db: Database) -> None:
    print("\n--- Deletar em estudantes ---")
    mat = _prompt_text("mat_estudante (_id) do estudante a deletar", required=True, max_len=7)
    col = db["estudantes"]
    before = col.count_documents({})
    vinculos_before = _count_total_vinculos(db)
    current = col.find_one({"_id": mat})

    if current is None:
        print_crud_summary("DELETE estudante (não encontrado)", "estudantes", before, before, None)
        return

    print("\nDocumento selecionado:")
    print(format_doc(current))

    # Integridade referencial: projetos.planos (pk_plano exige mat_estudante NOT NULL)
    projetos_dep = list(
        db["projetos"].find({"planos.mat_estudante": mat}, {"_id": 1, "descricao": 1})
    )
    if projetos_dep:
        ids_proj = ", ".join(f"{p['_id']} ({p.get('descricao')})" for p in projetos_dep)
        print(
            "\n[INTEGRIDADE REFERENCIAL BLOQUEADA] "
            f"O estudante '{mat}' possui plano(s) de trabalho nos projeto(s): {ids_proj}. "
            "No schema original, mat_estudante faz parte de pk_plano (mat_estudante, ano) e "
            "não pode ser definido como NULL. Remova o(s) plano(s) antes de deletar o estudante."
        )
        return

    turmas_dep = db["turmas"].count_documents({"matriculas.mat_estudante": mat})
    qtd_vinculos = len(current.get("vinculos", []))
    if turmas_dep or qtd_vinculos:
        print(
            f"\n[INTEGRIDADE REFERENCIAL] "
            f"Matrículas em {turmas_dep} turma(s) serão removidas em cascata (ON DELETE CASCADE em cursa) "
            f"e {qtd_vinculos} vínculo(s) embutido(s) serão removidos junto com o documento."
        )

    if not _confirm():
        print("Operação cancelada.")
        return

    try:
        extra: list[str] = []
        if turmas_dep:
            res_t = db["turmas"].update_many(
                {"matriculas.mat_estudante": mat},
                {"$pull": {"matriculas": {"mat_estudante": mat}}},
            )
            extra.append(
                f"ON DELETE CASCADE -> matrícula removida de {res_t.modified_count} turma(s) em 'turmas'."
            )

        col.delete_one({"_id": mat})
        after = col.count_documents({})
        vinculos_after = _count_total_vinculos(db)
        extra.append(f"Total de vínculos embutidos ANTES : {vinculos_before}")
        extra.append(f"Total de vínculos embutidos DEPOIS: {vinculos_after}")
        print_crud_summary("DELETE estudante", "estudantes", before, after, current, extra_lines=extra)
    except PyMongoError as exc:
        print_mongo_error(exc)


# ===========================================================================
# CRUD 4: vinculos (subdocumentos embutidos em estudantes.vinculos[])
# ===========================================================================


def _show_available_cursos(db: Database) -> None:
    cursos = list(db["cursos"].find({}, {"_id": 1, "nome": 1, "turno": 1}).sort("_id", 1))
    if cursos:
        resumo = ", ".join(f"{c['_id']}={c['nome']} ({c['turno']})" for c in cursos)
        print(f"  [Referência - cursos disponíveis]: {resumo}")


def inserir_vinculo(db: Database) -> None:
    print("\n--- Inserir vínculo (embutido em estudantes.vinculos) ---")
    mat = _prompt_text("mat_estudante existente (obrigatório, máx. 7)", required=True, max_len=7)
    est = db["estudantes"].find_one({"_id": mat})
    if est is None:
        print(f"\n[INTEGRIDADE REFERENCIAL BLOQUEADA] Estudante '{mat}' não encontrado em 'estudantes'.")
        return

    id_vinculo = _prompt_int("id_vinculo (Enter para gerar automaticamente)", required=False, min_val=1)
    if id_vinculo is None:
        id_vinculo = _next_vinculo_id(db)
        print(f"  -> id_vinculo gerado: {id_vinculo}")
    elif db["estudantes"].find_one({"vinculos.id_vinculo": id_vinculo}, {"_id": 1}) is not None:
        print(f"\n[ERRO DE UNICIDADE] Já existe um vínculo com id_vinculo={id_vinculo}.")
        return

    _show_available_cursos(db)
    id_curso = _prompt_int("id_curso (referência a cursos._id, Enter para NULL)", required=False, min_val=1)
    if id_curso is not None and db["cursos"].find_one({"_id": id_curso}, {"_id": 1}) is None:
        print(f"\n[INTEGRIDADE REFERENCIAL BLOQUEADA] Não existe curso com _id={id_curso} em 'cursos'.")
        return

    data_entrada = _prompt_date("Data de entrada")
    status = _prompt_enum("Status", STATUS_VINCULO, required=False)
    data_saida = _prompt_date("Data de saída")

    novo_vinculo = {
        "id_vinculo": id_vinculo,
        "id_curso": id_curso,
        "data_entrada": data_entrada,
        "status": status,
        "data_saida": data_saida,
    }

    col = db["estudantes"]
    docs_before = col.count_documents({})
    vinc_before = _count_total_vinculos(db)
    try:
        col.update_one({"_id": mat}, {"$push": {"vinculos": novo_vinculo}})
        docs_after = col.count_documents({})
        vinc_after = _count_total_vinculos(db)
        updated_est = col.find_one({"_id": mat})
        print_crud_summary(
            "INSERT vinculo (embutido)",
            "estudantes.vinculos",
            docs_before,
            docs_after,
            updated_est,
            extra_lines=[
                f"Total de vínculos embutidos ANTES : {vinc_before}",
                f"Total de vínculos embutidos DEPOIS: {vinc_after}",
            ],
        )
    except PyMongoError as exc:
        print_mongo_error(exc)


def listar_vinculos(db: Database) -> None:
    print("\n--- Listar / Buscar vínculos (estudantes.vinculos) ---")
    print("  1. Listar todos os vínculos")
    print("  2. Buscar por id_vinculo")
    print("  3. Buscar por mat_estudante")
    print("  4. Buscar por id_curso")
    print("  5. Buscar por status")
    modo = input("Escolha o filtro [1]: ").strip() or "1"

    match_stage: dict[str, Any] = {}
    if modo == "2":
        id_v = _prompt_int("id_vinculo", required=True, min_val=1)
        match_stage = {"vinculos.id_vinculo": id_v}
    elif modo == "3":
        mat = _prompt_text("mat_estudante", required=True, max_len=7)
        match_stage = {"_id": mat}
    elif modo == "4":
        id_c = _prompt_int("id_curso", required=True, min_val=1)
        match_stage = {"vinculos.id_curso": id_c}
    elif modo == "5":
        status = _prompt_enum("Status", STATUS_VINCULO, required=True)
        match_stage = {"vinculos.status": status}

    pipeline: list[dict[str, Any]] = [{"$unwind": "$vinculos"}]
    if match_stage:
        pipeline.append({"$match": match_stage})
    pipeline.extend(
        [
            {
                "$lookup": {
                    "from": "cursos",
                    "localField": "vinculos.id_curso",
                    "foreignField": "_id",
                    "as": "curso_info",
                }
            },
            {
                "$project": {
                    "_id": 0,
                    "mat_estudante": "$_id",
                    "id_vinculo": "$vinculos.id_vinculo",
                    "id_curso": "$vinculos.id_curso",
                    "curso_nome": {"$arrayElemAt": ["$curso_info.nome", 0]},
                    "data_entrada": "$vinculos.data_entrada",
                    "status": "$vinculos.status",
                    "data_saida": "$vinculos.data_saida",
                }
            },
            {"$sort": {"id_vinculo": 1}},
        ]
    )

    col = db["estudantes"]
    total_docs = col.count_documents({})
    total_vinc = _count_total_vinculos(db)
    results = list(col.aggregate(pipeline))
    print_crud_summary(
        "FIND vinculo",
        "estudantes.vinculos",
        total_docs,
        total_docs,
        results,
        extra_lines=[
            f"Total de vínculos na base: {total_vinc}",
            f"Vínculos encontrados na busca: {len(results)}",
        ],
    )


def atualizar_vinculo(db: Database) -> None:
    print("\n--- Atualizar vínculo (embutido em estudantes.vinculos) ---")
    id_v = _prompt_int("id_vinculo a atualizar", required=True, min_val=1)

    col = db["estudantes"]
    docs_before = col.count_documents({})
    vinc_before = _count_total_vinculos(db)
    est = col.find_one({"vinculos.id_vinculo": id_v})

    if est is None:
        print_crud_summary(
            "UPDATE vinculo (não encontrado)",
            "estudantes.vinculos",
            docs_before,
            docs_before,
            None,
            extra_lines=[f"Total de vínculos ANTES/DEPOIS: {vinc_before}"],
        )
        return

    current_v = next(v for v in est["vinculos"] if v["id_vinculo"] == id_v)
    print(f"\nVínculo atual (estudante {est['_id']}):")
    print(format_doc(current_v))
    _show_available_cursos(db)

    status_hint = ", ".join(f"{i}={s}" for i, s in enumerate(STATUS_VINCULO, start=1))
    id_curso = _prompt_update("id_curso", current_v.get("id_curso"), _parse_int(1))
    if id_curso is not None and db["cursos"].find_one({"_id": id_curso}, {"_id": 1}) is None:
        print(f"\n[INTEGRIDADE REFERENCIAL BLOQUEADA] Não existe curso com _id={id_curso} em 'cursos'.")
        return

    data_entrada = _prompt_update(
        "Data de entrada", current_v.get("data_entrada"), _parse_date, extra_hint="AAAA-MM-DD"
    )
    status = _prompt_update(
        "Status", current_v.get("status"), _parse_enum(STATUS_VINCULO), extra_hint=status_hint
    )
    data_saida = _prompt_update(
        "Data de saída", current_v.get("data_saida"), _parse_date, extra_hint="AAAA-MM-DD"
    )

    updated_v = {
        "id_vinculo": id_v,
        "id_curso": id_curso,
        "data_entrada": data_entrada,
        "status": status,
        "data_saida": data_saida,
    }

    try:
        col.update_one(
            {"_id": est["_id"], "vinculos.id_vinculo": id_v},
            {"$set": {"vinculos.$": updated_v}},
        )
        docs_after = col.count_documents({})
        vinc_after = _count_total_vinculos(db)
        updated_est = col.find_one({"_id": est["_id"]})
        print_crud_summary(
            "UPDATE vinculo (embutido)",
            "estudantes.vinculos",
            docs_before,
            docs_after,
            updated_est,
            extra_lines=[
                f"Total de vínculos embutidos ANTES : {vinc_before}",
                f"Total de vínculos embutidos DEPOIS: {vinc_after}",
            ],
        )
    except PyMongoError as exc:
        print_mongo_error(exc)


def deletar_vinculo(db: Database) -> None:
    print("\n--- Deletar vínculo (embutido em estudantes.vinculos) ---")
    id_v = _prompt_int("id_vinculo a deletar", required=True, min_val=1)

    col = db["estudantes"]
    docs_before = col.count_documents({})
    vinc_before = _count_total_vinculos(db)
    est = col.find_one({"vinculos.id_vinculo": id_v})

    if est is None:
        print_crud_summary(
            "DELETE vinculo (não encontrado)",
            "estudantes.vinculos",
            docs_before,
            docs_before,
            None,
            extra_lines=[f"Total de vínculos ANTES/DEPOIS: {vinc_before}"],
        )
        return

    target_v = next(v for v in est["vinculos"] if v["id_vinculo"] == id_v)
    print(f"\nVínculo selecionado (estudante {est['_id']}):")
    print(format_doc(target_v))

    if not _confirm():
        print("Operação cancelada.")
        return

    try:
        col.update_one({"_id": est["_id"]}, {"$pull": {"vinculos": {"id_vinculo": id_v}}})
        docs_after = col.count_documents({})
        vinc_after = _count_total_vinculos(db)
        updated_est = col.find_one({"_id": est["_id"]})
        print_crud_summary(
            "DELETE vinculo (embutido)",
            "estudantes.vinculos",
            docs_before,
            docs_after,
            {"vinculo_removido": target_v, "estudante_apos_remocao": updated_est},
            extra_lines=[
                f"Total de vínculos embutidos ANTES : {vinc_before}",
                f"Total de vínculos embutidos DEPOIS: {vinc_after}",
            ],
        )
    except PyMongoError as exc:
        print_mongo_error(exc)


# ===========================================================================
# Menu interativo
# ===========================================================================

CrudAction = Callable[[Database], None]

ENTITY_MENUS: dict[str, tuple[str, dict[str, tuple[str, CrudAction]]]] = {
    "1": (
        "usuarios (tabela usuario)",
        {
            "1": ("Inserir usuário", inserir_usuario),
            "2": ("Listar / Buscar usuários", listar_usuarios),
            "3": ("Atualizar usuário", atualizar_usuario),
            "4": ("Deletar usuário", deletar_usuario),
        },
    ),
    "2": (
        "estudantes (tabela estudante)",
        {
            "1": ("Inserir estudante", inserir_estudante),
            "2": ("Listar / Buscar estudantes", listar_estudantes),
            "3": ("Atualizar estudante", atualizar_estudante),
            "4": ("Deletar estudante", deletar_estudante),
        },
    ),
    "3": (
        "estudantes.vinculos (tabela vinculo embutida)",
        {
            "1": ("Inserir vínculo em estudante", inserir_vinculo),
            "2": ("Listar / Buscar vínculos", listar_vinculos),
            "3": ("Atualizar vínculo", atualizar_vinculo),
            "4": ("Deletar vínculo", deletar_vinculo),
        },
    ),
    "4": (
        "cursos (tabela curso)",
        {
            "1": ("Inserir curso", inserir_curso),
            "2": ("Listar / Buscar cursos", listar_cursos),
            "3": ("Atualizar curso", atualizar_curso),
            "4": ("Deletar curso", deletar_curso),
        },
    ),
}


def run_entity_menu(
    db: Database,
    title: str,
    actions: dict[str, tuple[str, CrudAction]],
) -> None:
    while True:
        print("\n" + "=" * 50)
        print(f" CRUD MongoDB - {title}")
        print("=" * 50)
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
            action(db)
        except KeyboardInterrupt:
            print("\nOperação cancelada pelo usuário.")


def main() -> int:
    configure_console()
    client = None
    try:
        print("Conectando ao MongoDB Atlas...")
        client, db = get_mongo_database()
        print(f"Conectado com sucesso ao banco '{db.name}'!")

        while True:
            print("\n" + "=" * 52)
            print(" SISTEMA UNIVERSIDADE - CRUD MongoDB (Parte 2)")
            print("=" * 52)
            print("  1. Usuários (usuarios)")
            print("  2. Estudantes (estudantes)")
            print("  3. Vínculos (estudantes.vinculos)")
            print("  4. Cursos (cursos)")
            print("  0. Sair")

            choice = input("\nEscolha uma estrutura: ").strip()
            if choice == "0":
                print("Encerrando programa.")
                return 0
            if choice not in ENTITY_MENUS:
                print("Opção inválida. Tente novamente.")
                continue

            title, actions = ENTITY_MENUS[choice]
            run_entity_menu(db, title, actions)

    except EnvironmentError as exc:
        print(f"\n[ERRO DE CONFIGURAÇÃO] {exc}")
        return 1
    except PyMongoError as exc:
        print_mongo_error(exc)
        return 1
    except (KeyboardInterrupt, EOFError):
        print("\nEncerrando programa.")
        return 0
    finally:
        if client is not None:
            client.close()


if __name__ == "__main__":
    raise SystemExit(main())
