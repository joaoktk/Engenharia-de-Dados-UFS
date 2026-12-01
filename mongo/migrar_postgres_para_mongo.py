"""Migra todos os dados de universidade (PostgreSQL ou fallback universidade.sql) para o MongoDB."""

from __future__ import annotations

import argparse
import datetime
import os
import re
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
from typing import Any

from pymongo.errors import PyMongoError

from criar_colecoes import ensure_collections
from mongo_db import REPO_ROOT, configure_console, get_mongo_database, load_env_files

SQL_FILE = REPO_ROOT / "universidade.sql"

PG_REQUIRED_ENV = ("DB_HOST", "DB_PORT", "DB_NAME", "DB_USER", "DB_PASSWORD")


# ===========================================================================
# Conversores de tipos para BSON (MongoDB)
# ===========================================================================


def _to_int(val: Any) -> int | None:
    if val is None:
        return None
    if isinstance(val, Decimal):
        return int(val)
    return int(val)


def _to_float(val: Any) -> float | None:
    if val is None:
        return None
    if isinstance(val, Decimal):
        return float(val)
    return float(val)


def _to_datetime(val: Any) -> datetime.datetime | None:
    if val is None:
        return None
    if isinstance(val, datetime.datetime):
        return val
    if isinstance(val, datetime.date):
        return datetime.datetime(val.year, val.month, val.day)
    if isinstance(val, str):
        cleaned = val.strip()
        parts = re.split(r"[/\-]", cleaned)
        if len(parts) == 3:
            year, month, day = (int(p) for p in parts)
            return datetime.datetime(year, month, day)
        raise ValueError(f"Formato de data não reconhecido: {val!r}")
    raise TypeError(f"Tipo de data não suportado: {type(val).__name__}")


def _parse_pg_array_literal(val: Any) -> list[str] | None:
    if val is None:
        return None
    if isinstance(val, list):
        return [str(item) for item in val]
    text = str(val).strip()
    if text.startswith("{") and text.endswith("}"):
        inner = text[1:-1].strip()
        if not inner:
            return []
        items: list[str] = []
        buf: list[str] = []
        in_quotes = False
        escaped = False
        for ch in inner:
            if escaped:
                buf.append(ch)
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_quotes = not in_quotes
            elif ch == "," and not in_quotes:
                items.append("".join(buf).strip())
                buf = []
            else:
                buf.append(ch)
        items.append("".join(buf).strip())
        return items
    return [text]


# ===========================================================================
# Leitura via PostgreSQL (psycopg2)
# ===========================================================================


def load_from_postgres() -> dict[str, list[dict[str, Any]]]:
    """Lê todas as 16 tabelas do schema universidade no PostgreSQL."""
    import psycopg2

    load_env_files()
    missing = [var for var in PG_REQUIRED_ENV if not os.getenv(var)]
    if missing:
        raise EnvironmentError(
            f"Variáveis do PostgreSQL ausentes no .env: {', '.join(missing)}"
        )

    conn = psycopg2.connect(
        host=os.environ["DB_HOST"],
        port=int(os.getenv("DB_PORT", "5432")),
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        sslmode="require",
        connect_timeout=10,
    )

    table_queries = {
        "usuario": "SELECT cpf, nome, data_nascimento, email, telefone, login, senha FROM universidade.usuario;",
        "professor": "SELECT mat_professor, cpf, departamento, formacao, data_admissao, tipo_jornada_trabalho, salario FROM universidade.professor;",
        "departamento": "SELECT cod_depto, nome, chefe, orcamento, comissal FROM universidade.departamento;",
        "curso": "SELECT idCurso, nome, grau, turno, campus, nivel FROM universidade.curso;",
        "estudante": "SELECT mat_estudante, cpf, MC, ano_ingresso FROM universidade.estudante;",
        "vinculo": "SELECT idVinculo, mat_estudante, curso, data_entrada, status, data_saida FROM universidade.vinculo;",
        "projeto": "SELECT id_projeto, descricao FROM universidade.projeto;",
        "plano": "SELECT id_projeto, mat_professor, mat_estudante, ano FROM universidade.plano;",
        "disciplina": "SELECT cod_disc, nome, pre_req, creditos, depto_responsavel FROM universidade.disciplina;",
        "semestre": "SELECT ano, semestre, data_inicio, data_fom FROM universidade.semestre;",
        "sala": "SELECT id_sala, descricao FROM universidade.sala;",
        "horario": "SELECT id_horario, dia, slot FROM universidade.horario;",
        "turma": "SELECT id_turma, cod_disc, numero, ano, semestre FROM universidade.turma;",
        "leciona": "SELECT id_turma, mat_professor FROM universidade.leciona;",
        "alocacao": "SELECT id_turma, id_horario, id_sala FROM universidade.alocacao;",
        "cursa": "SELECT mat_estudante, id_turma, nota FROM universidade.cursa;",
    }

    data: dict[str, list[dict[str, Any]]] = {}
    try:
        with conn.cursor() as cur:
            for table, query in table_queries.items():
                cur.execute(query)
                cols = [desc[0].lower() for desc in cur.description]
                data[table] = [dict(zip(cols, row)) for row in cur.fetchall()]
    finally:
        conn.close()

    return data


# ===========================================================================
# Fallback: leitura direta de universidade.sql
# ===========================================================================

TABLE_COLUMNS: dict[str, tuple[str, ...]] = {
    "usuario": ("cpf", "nome", "data_nascimento", "email", "telefone", "login", "senha"),
    "professor": ("mat_professor", "cpf", "departamento", "formacao", "data_admissao", "tipo_jornada_trabalho", "salario"),
    "departamento": ("cod_depto", "nome", "chefe", "orcamento", "comissal"),
    "curso": ("idcurso", "nome", "grau", "turno", "campus", "nivel"),
    "estudante": ("mat_estudante", "cpf", "mc", "ano_ingresso"),
    "vinculo": ("idvinculo", "mat_estudante", "curso", "data_entrada", "status", "data_saida"),
    "projeto": ("id_projeto", "descricao"),
    "plano": ("id_projeto", "mat_professor", "mat_estudante", "ano"),
    "disciplina": ("cod_disc", "nome", "pre_req", "creditos", "depto_responsavel"),
    "semestre": ("ano", "semestre", "data_inicio", "data_fom"),
    "sala": ("id_sala", "descricao"),
    "horario": ("id_horario", "dia", "slot"),
    "turma": ("id_turma", "cod_disc", "numero", "ano", "semestre"),
    "leciona": ("id_turma", "mat_professor"),
    "alocacao": ("id_turma", "id_horario", "id_sala"),
    "cursa": ("mat_estudante", "id_turma", "nota"),
}


def _split_sql_values(values_str: str) -> list[Any]:
    """Divide e converte os valores de uma cláusula VALUES (...) do PostgreSQL."""
    tokens: list[Any] = []
    i = 0
    n = len(values_str)

    while i < n:
        while i < n and values_str[i].isspace():
            i += 1
        if i >= n:
            break

        if values_str[i] == "'":
            i += 1
            chars: list[str] = []
            while i < n:
                if values_str[i] == "'":
                    if i + 1 < n and values_str[i + 1] == "'":
                        chars.append("'")
                        i += 2
                    else:
                        i += 1
                        break
                else:
                    chars.append(values_str[i])
                    i += 1
            tokens.append("".join(chars))
            while i < n and values_str[i] != ",":
                i += 1
            if i < n and values_str[i] == ",":
                i += 1
        else:
            start = i
            while i < n and values_str[i] != ",":
                i += 1
            raw = values_str[start:i].strip()
            if raw.upper() == "NULL":
                tokens.append(None)
            else:
                try:
                    tokens.append(int(raw))
                except ValueError:
                    try:
                        tokens.append(float(raw))
                    except ValueError:
                        tokens.append(raw)
            if i < n and values_str[i] == ",":
                i += 1

    return tokens


def load_from_sql(sql_path: Path = SQL_FILE) -> dict[str, list[dict[str, Any]]]:
    """Carrega todas as linhas diretamente dos comandos INSERT/UPDATE de universidade.sql."""
    if not sql_path.exists():
        raise FileNotFoundError(f"Arquivo SQL não encontrado: {sql_path}")

    content = sql_path.read_text(encoding="utf-8")
    data: dict[str, list[dict[str, Any]]] = {table: [] for table in TABLE_COLUMNS}

    insert_pattern = re.compile(
        r"INSERT\s+INTO\s+universidade\.(\w+)\s+VALUES\s*\((.*?)\)\s*;",
        flags=re.IGNORECASE | re.DOTALL,
    )
    for match in insert_pattern.finditer(content):
        table = match.group(1).lower()
        if table not in TABLE_COLUMNS:
            continue
        values = _split_sql_values(match.group(2))
        cols = TABLE_COLUMNS[table]
        if len(values) != len(cols):
            raise ValueError(
                f"Número inesperado de colunas ao ler INSERT em {table}: "
                f"esperado {len(cols)}, obtido {len(values)}"
            )
        data[table].append(dict(zip(cols, values)))

    # Aplica os UPDATEs de chefia de departamento presentes no universidade.sql
    update_chefe_pattern = re.compile(
        r"UPDATE\s+universidade\.departamento\s+SET\s+chefe\s*=\s*'([^']+)'\s+"
        r"WHERE\s+cod_depto\s*=\s*'([^']+)'\s*;",
        flags=re.IGNORECASE,
    )
    for match in update_chefe_pattern.finditer(content):
        chefe, cod_depto = match.group(1), match.group(2)
        for dep in data["departamento"]:
            if dep["cod_depto"] == cod_depto:
                dep["chefe"] = chefe

    return data


# ===========================================================================
# Transformação Relacional -> Documentos MongoDB
# ===========================================================================


def build_mongo_documents(rel: dict[str, list[dict[str, Any]]]) -> dict[str, list[dict[str, Any]]]:
    """Converte as 16 tabelas relacionais nas 11 coleções mapeadas do MongoDB."""
    # 1. usuarios
    usuarios_docs: list[dict[str, Any]] = []
    usuario_nome_by_cpf: dict[int, str] = {}
    for row in rel["usuario"]:
        cpf = _to_int(row["cpf"])
        assert cpf is not None
        usuario_nome_by_cpf[cpf] = str(row["nome"])
        usuarios_docs.append(
            {
                "_id": cpf,
                "nome": str(row["nome"]),
                "data_nascimento": _to_datetime(row["data_nascimento"]),
                "email": _parse_pg_array_literal(row["email"]),
                "telefone": _parse_pg_array_literal(row["telefone"]),
                "login": row["login"],
                "senha": row["senha"],
            }
        )

    # 2. cursos
    cursos_docs: list[dict[str, Any]] = []
    for row in rel["curso"]:
        cursos_docs.append(
            {
                "_id": _to_int(row["idcurso"]),
                "nome": str(row["nome"]),
                "grau": row["grau"],
                "turno": str(row["turno"]),
                "campus": row["campus"],
                "nivel": row["nivel"],
            }
        )

    # 3. estudantes (com vinculos embutidos)
    vinculos_by_est: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rel["vinculo"]:
        mat_est = row["mat_estudante"]
        if mat_est is None:
            continue
        vinculos_by_est[str(mat_est)].append(
            {
                "id_vinculo": _to_int(row["idvinculo"]),
                "id_curso": _to_int(row["curso"]),
                "data_entrada": _to_datetime(row["data_entrada"]),
                "status": row["status"],
                "data_saida": _to_datetime(row["data_saida"]),
            }
        )

    estudantes_docs: list[dict[str, Any]] = []
    estudante_nome_by_mat: dict[str, str | None] = {}
    for row in rel["estudante"]:
        mat = str(row["mat_estudante"])
        cpf = _to_int(row["cpf"])
        estudante_nome_by_mat[mat] = usuario_nome_by_cpf.get(cpf) if cpf is not None else None
        vinculos = sorted(vinculos_by_est.get(mat, []), key=lambda v: v["id_vinculo"] or 0)
        estudantes_docs.append(
            {
                "_id": mat,
                "cpf": cpf,
                "mc": _to_float(row["mc"]),
                "ano_ingresso": _to_int(row["ano_ingresso"]),
                "vinculos": vinculos,
            }
        )

    # 4. departamentos
    departamentos_docs: list[dict[str, Any]] = []
    for row in rel["departamento"]:
        departamentos_docs.append(
            {
                "_id": str(row["cod_depto"]),
                "nome": str(row["nome"]),
                "chefe_mat_professor": row["chefe"],
                "orcamento": _to_float(row["orcamento"]),
                "comissal": _to_float(row["comissal"]),
            }
        )

    # 5. professores
    professores_docs: list[dict[str, Any]] = []
    prof_summary_by_mat: dict[str, dict[str, Any]] = {}
    for row in rel["professor"]:
        mat = str(row["mat_professor"])
        cpf = _to_int(row["cpf"])
        professores_docs.append(
            {
                "_id": mat,
                "cpf": cpf,
                "cod_depto": row["departamento"],
                "formacao": row["formacao"],
                "data_admissao": _to_datetime(row["data_admissao"]),
                "tipo_jornada_trabalho": row["tipo_jornada_trabalho"],
                "salario": _to_float(row["salario"]),
            }
        )
        prof_summary_by_mat[mat] = {
            "mat_professor": mat,
            "nome": usuario_nome_by_cpf.get(cpf) if cpf is not None else None,
            "departamento": row["departamento"],
            "formacao": row["formacao"],
        }

    # 6. disciplinas
    disciplinas_docs: list[dict[str, Any]] = []
    disc_summary_by_cod: dict[str, dict[str, Any]] = {}
    for row in rel["disciplina"]:
        cod = str(row["cod_disc"])
        creditos = _to_int(row["creditos"])
        disciplinas_docs.append(
            {
                "_id": cod,
                "nome": str(row["nome"]),
                "pre_req": row["pre_req"],
                "creditos": creditos,
                "depto_responsavel": row["depto_responsavel"],
            }
        )
        disc_summary_by_cod[cod] = {
            "cod_disc": cod,
            "nome": str(row["nome"]),
            "creditos": creditos,
            "depto_responsavel": row["depto_responsavel"],
        }

    # 7. semestres
    semestres_docs: list[dict[str, Any]] = []
    for row in rel["semestre"]:
        ano = _to_int(row["ano"])
        sem = _to_int(row["semestre"])
        semestres_docs.append(
            {
                "_id": f"{ano}.{sem}",
                "ano": ano,
                "semestre": sem,
                "data_inicio": _to_datetime(row["data_inicio"]),
                "data_fom": _to_datetime(row["data_fom"]),
            }
        )

    # 8. salas
    salas_docs: list[dict[str, Any]] = []
    sala_desc_by_id: dict[int, str | None] = {}
    for row in rel["sala"]:
        id_sala = _to_int(row["id_sala"])
        assert id_sala is not None
        sala_desc_by_id[id_sala] = row["descricao"]
        salas_docs.append({"_id": id_sala, "descricao": row["descricao"]})

    # 9. horarios
    horarios_docs: list[dict[str, Any]] = []
    horario_by_id: dict[int, dict[str, Any]] = {}
    for row in rel["horario"]:
        id_h = _to_int(row["id_horario"])
        assert id_h is not None
        horario_by_id[id_h] = {"dia": str(row["dia"]), "slot": _to_int(row["slot"])}
        horarios_docs.append({"_id": id_h, "dia": str(row["dia"]), "slot": _to_int(row["slot"])})

    # 10. projetos (com planos embutidos)
    planos_by_proj: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for row in rel["plano"]:
        id_proj = _to_int(row["id_projeto"])
        if id_proj is None:
            continue
        planos_by_proj[id_proj].append(
            {
                "mat_professor": row["mat_professor"],
                "mat_estudante": str(row["mat_estudante"]),
                "ano": _to_int(row["ano"]),
            }
        )

    projetos_docs: list[dict[str, Any]] = []
    for row in rel["projeto"]:
        id_proj = _to_int(row["id_projeto"])
        assert id_proj is not None
        projetos_docs.append(
            {
                "_id": id_proj,
                "descricao": row["descricao"],
                "planos": planos_by_proj.get(id_proj, []),
            }
        )

    # 11. turmas (com disciplina resumida, leciona, cursa e alocacao embutidos)
    profs_by_turma: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for row in rel["leciona"]:
        id_t = _to_int(row["id_turma"])
        mat_p = str(row["mat_professor"])
        if id_t is None:
            continue
        summary = prof_summary_by_mat.get(
            mat_p,
            {"mat_professor": mat_p, "nome": None, "departamento": None, "formacao": None},
        )
        profs_by_turma[id_t].append(dict(summary))

    matriculas_by_turma: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for row in rel["cursa"]:
        id_t = _to_int(row["id_turma"])
        mat_e = str(row["mat_estudante"])
        if id_t is None:
            continue
        matriculas_by_turma[id_t].append(
            {
                "mat_estudante": mat_e,
                "nome_estudante": estudante_nome_by_mat.get(mat_e),
                "nota": _to_float(row["nota"]),
            }
        )

    alocacoes_by_turma: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for row in rel["alocacao"]:
        id_t = _to_int(row["id_turma"])
        id_h = _to_int(row["id_horario"])
        id_s = _to_int(row["id_sala"])
        if id_t is None or id_h is None or id_s is None:
            continue
        h_info = horario_by_id.get(id_h, {"dia": None, "slot": None})
        alocacoes_by_turma[id_t].append(
            {
                "id_horario": id_h,
                "dia": h_info["dia"],
                "slot": h_info["slot"],
                "id_sala": id_s,
                "descricao_sala": sala_desc_by_id.get(id_s),
            }
        )

    turmas_docs: list[dict[str, Any]] = []
    for row in rel["turma"]:
        id_t = _to_int(row["id_turma"])
        assert id_t is not None
        cod_disc = str(row["cod_disc"])
        disc_summary = disc_summary_by_cod.get(
            cod_disc,
            {"cod_disc": cod_disc, "nome": cod_disc, "creditos": None, "depto_responsavel": None},
        )
        turmas_docs.append(
            {
                "_id": id_t,
                "cod_disc": cod_disc,
                "disciplina": dict(disc_summary),
                "numero": _to_int(row["numero"]),
                "ano": _to_int(row["ano"]),
                "semestre": _to_int(row["semestre"]),
                "professores": profs_by_turma.get(id_t, []),
                "matriculas": matriculas_by_turma.get(id_t, []),
                "alocacoes": alocacoes_by_turma.get(id_t, []),
            }
        )

    return {
        "usuarios": usuarios_docs,
        "cursos": cursos_docs,
        "estudantes": estudantes_docs,
        "departamentos": departamentos_docs,
        "professores": professores_docs,
        "disciplinas": disciplinas_docs,
        "semestres": semestres_docs,
        "salas": salas_docs,
        "horarios": horarios_docs,
        "projetos": projetos_docs,
        "turmas": turmas_docs,
    }


def load_source_data(source: str) -> tuple[str, dict[str, list[dict[str, Any]]]]:
    """Carrega dados do PostgreSQL ou do fallback universidade.sql conforme --fonte."""
    if source == "sql":
        print(f"Carregando dados diretamente de {SQL_FILE.name}...")
        return "universidade.sql", load_from_sql(SQL_FILE)

    if source == "postgres":
        print("Conectando ao PostgreSQL (sslmode='require') para extrair dados...")
        return "PostgreSQL", load_from_postgres()

    # Modo automático: tenta PostgreSQL primeiro e usa universidade.sql se indisponível
    try:
        print("Tentando extrair dados do PostgreSQL (via .env)...")
        return "PostgreSQL", load_from_postgres()
    except Exception as exc:
        print(f"[AVISO] PostgreSQL inacessível ({exc}).")
        print(f"Usando fallback: carregando dados diretamente de {SQL_FILE.name}...")
        return "universidade.sql (fallback)", load_from_sql(SQL_FILE)


def main() -> int:
    configure_console()
    parser = argparse.ArgumentParser(
        description="Migra dados do banco Universidade (PostgreSQL ou universidade.sql) para MongoDB Atlas."
    )
    parser.add_argument(
        "--fonte",
        choices=("auto", "postgres", "sql"),
        default="auto",
        help="Fonte de dados: 'auto' (tenta Postgres e cai para universidade.sql), 'postgres' ou 'sql'.",
    )
    args = parser.parse_args()

    try:
        origem, rel_data = load_source_data(args.fonte)
    except Exception as exc:
        print(f"\n[ERRO AO CARREGAR DADOS DE ORIGEM] {exc}")
        return 1

    print(f"Dados de origem carregados com sucesso via: {origem}")
    docs_by_collection = build_mongo_documents(rel_data)

    client = None
    try:
        print("\nConectando ao MongoDB Atlas...")
        client, db = get_mongo_database()
        print(f"Conectado ao banco '{db.name}'. Recriando coleções com $jsonSchema e índices:\n")
        ensure_collections(db, recreate=True)

        print("\nInserindo documentos mapeados:")
        for col_name, docs in docs_by_collection.items():
            if docs:
                res = db[col_name].insert_many(docs)
                inserted = len(res.inserted_ids)
            else:
                inserted = 0
            print(f"  -> {col_name:<15}: {inserted} documento(s) inserido(s)")

        total_vinculos = sum(len(d["vinculos"]) for d in docs_by_collection["estudantes"])
        total_planos = sum(len(d["planos"]) for d in docs_by_collection["projetos"])
        total_leciona = sum(len(d["professores"]) for d in docs_by_collection["turmas"])
        total_cursa = sum(len(d["matriculas"]) for d in docs_by_collection["turmas"])
        total_aloc = sum(len(d["alocacoes"]) for d in docs_by_collection["turmas"])

        print("\nSubdocumentos embutidos migrados:")
        print(f"  -> vinculo  (em estudantes.vinculos) : {total_vinculos}")
        print(f"  -> plano    (em projetos.planos)     : {total_planos}")
        print(f"  -> leciona  (em turmas.professores)  : {total_leciona}")
        print(f"  -> cursa    (em turmas.matriculas)   : {total_cursa}")
        print(f"  -> alocacao (em turmas.alocacoes)    : {total_aloc}")
        print("\nMigração concluída com sucesso!")
        return 0

    except EnvironmentError as exc:
        print(f"\n[ERRO DE CONFIGURAÇÃO] {exc}")
        return 1
    except PyMongoError as exc:
        print(f"\n[ERRO NO MONGODB] {exc}")
        return 1
    finally:
        if client is not None:
            client.close()


if __name__ == "__main__":
    raise SystemExit(main())
