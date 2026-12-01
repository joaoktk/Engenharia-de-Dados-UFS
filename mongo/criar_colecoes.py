"""Cria todas as coleções do banco Universidade no MongoDB com $jsonSchema e índices únicos."""

from __future__ import annotations

import argparse
from typing import Any

from pymongo import ASCENDING
from pymongo.database import Database
from pymongo.errors import PyMongoError

from mongo_db import configure_console, get_mongo_database

# ===========================================================================
# Validadores $jsonSchema (JSON Schema Draft 4 suportado pelo MongoDB)
# ===========================================================================

COLLECTION_SCHEMAS: dict[str, dict[str, Any]] = {
    "usuarios": {
        "bsonType": "object",
        "required": ["_id", "nome"],
        "additionalProperties": False,
        "properties": {
            "_id": {
                "bsonType": ["int", "long"],
                "minimum": 0,
                "maximum": 9999999999999,
                "description": "CPF (universidade.tipo_cpf: NUMERIC(13)) - chave primária.",
            },
            "nome": {
                "bsonType": "string",
                "minLength": 1,
                "maxLength": 100,
                "description": "Nome do usuário (VARCHAR(100) NOT NULL).",
            },
            "data_nascimento": {
                "bsonType": ["date", "null"],
                "description": "Data de nascimento (DATE).",
            },
            "email": {
                "bsonType": ["array", "null"],
                "items": {"bsonType": "string"},
                "description": "Lista de e-mails (VARCHAR[]).",
            },
            "telefone": {
                "bsonType": ["array", "null"],
                "items": {"bsonType": "string"},
                "description": "Lista de telefones (VARCHAR[]).",
            },
            "login": {
                "bsonType": ["string", "null"],
                "maxLength": 45,
                "description": "Login único (VARCHAR(45) UNIQUE).",
            },
            "senha": {
                "bsonType": ["string", "null"],
                "maxLength": 32,
                "description": "Senha do usuário (VARCHAR(32)).",
            },
        },
    },
    "cursos": {
        "bsonType": "object",
        "required": ["_id", "nome", "turno"],
        "additionalProperties": False,
        "properties": {
            "_id": {
                "bsonType": "int",
                "minimum": 1,
                "description": "idCurso (SERIAL PRIMARY KEY).",
            },
            "nome": {
                "bsonType": "string",
                "minLength": 1,
                "maxLength": 100,
                "description": "Nome do curso (VARCHAR(100) NOT NULL).",
            },
            "grau": {
                "bsonType": ["string", "null"],
                "enum": ["Bacharelado", "Licenciatura Plena", None],
                "description": "Grau (universidade.tipo_grau).",
            },
            "turno": {
                "bsonType": "string",
                "enum": ["Matutino", "Vespertino", "Noturno", "Turno Indefinido"],
                "description": "Turno (universidade.tipo_turno NOT NULL).",
            },
            "campus": {
                "bsonType": ["string", "null"],
                "maxLength": 100,
                "description": "Campus (VARCHAR(100)).",
            },
            "nivel": {
                "bsonType": ["string", "null"],
                "enum": ["Graduação", "Mestrado", "Doutorado", "Lato", None],
                "description": "Nível (universidade.tipo_nivel).",
            },
        },
    },
    "estudantes": {
        "bsonType": "object",
        "required": ["_id", "vinculos"],
        "additionalProperties": False,
        "properties": {
            "_id": {
                "bsonType": "string",
                "minLength": 1,
                "maxLength": 7,
                "description": "mat_estudante (universidade.matricula: VARCHAR(7)).",
            },
            "cpf": {
                "bsonType": ["int", "long", "null"],
                "minimum": 0,
                "maximum": 9999999999999,
                "description": "Referência única para usuarios._id (FK ON DELETE SET NULL).",
            },
            "mc": {
                "bsonType": ["double", "int", "decimal", "null"],
                "minimum": 0,
                "maximum": 99,
                "description": "Média acumulada (MC DECIMAL(2)).",
            },
            "ano_ingresso": {
                "bsonType": ["int", "null"],
                "description": "Ano de ingresso (INT).",
            },
            "vinculos": {
                "bsonType": "array",
                "description": "Vínculos acadêmicos embutidos (tabela universidade.vinculo).",
                "items": {
                    "bsonType": "object",
                    "required": ["id_vinculo"],
                    "additionalProperties": False,
                    "properties": {
                        "id_vinculo": {
                            "bsonType": "int",
                            "minimum": 1,
                            "description": "idVinculo (SERIAL PRIMARY KEY).",
                        },
                        "id_curso": {
                            "bsonType": ["int", "null"],
                            "minimum": 1,
                            "description": "Referência para cursos._id (FK ON DELETE SET NULL).",
                        },
                        "data_entrada": {
                            "bsonType": ["date", "null"],
                            "description": "Data de entrada (DATE).",
                        },
                        "status": {
                            "bsonType": ["string", "null"],
                            "enum": ["Ativo", "Cancelada", "Formando", "Graduado", None],
                            "description": "Status (universidade.status_estudante).",
                        },
                        "data_saida": {
                            "bsonType": ["date", "null"],
                            "description": "Data de saída (DATE).",
                        },
                    },
                },
            },
        },
    },
    "departamentos": {
        "bsonType": "object",
        "required": ["_id", "nome"],
        "additionalProperties": False,
        "properties": {
            "_id": {
                "bsonType": "string",
                "minLength": 1,
                "maxLength": 5,
                "description": "cod_depto (VARCHAR(5) PRIMARY KEY).",
            },
            "nome": {
                "bsonType": "string",
                "minLength": 1,
                "maxLength": 50,
                "description": "Nome do departamento (VARCHAR(50) NOT NULL).",
            },
            "chefe_mat_professor": {
                "bsonType": ["string", "null"],
                "maxLength": 7,
                "description": "Referência para professores._id (FK ON DELETE SET NULL).",
            },
            "orcamento": {
                "bsonType": ["double", "int", "decimal", "null"],
                "minimum": 0,
                "exclusiveMinimum": True,
                "description": "Orçamento (REAL CHECK (orcamento > 0)).",
            },
            "comissal": {
                "bsonType": ["double", "int", "decimal", "null"],
                "description": "Comissão/comissal (FLOAT).",
            },
        },
    },
    "professores": {
        "bsonType": "object",
        "required": ["_id"],
        "additionalProperties": False,
        "properties": {
            "_id": {
                "bsonType": "string",
                "minLength": 1,
                "maxLength": 7,
                "description": "mat_professor (universidade.matricula: VARCHAR(7)).",
            },
            "cpf": {
                "bsonType": ["int", "long", "null"],
                "minimum": 0,
                "maximum": 9999999999999,
                "description": "Referência única para usuarios._id (FK ON DELETE SET NULL).",
            },
            "cod_depto": {
                "bsonType": ["string", "null"],
                "maxLength": 5,
                "description": "Referência para departamentos._id (FK ON DELETE SET NULL).",
            },
            "formacao": {
                "bsonType": ["string", "null"],
                "enum": ["Graduação", "Especialização", "Mestrado", "Doutorado", None],
                "description": "Formação (universidade.tipo_formacao).",
            },
            "data_admissao": {
                "bsonType": ["date", "null"],
                "description": "Data de admissão (DATE).",
            },
            "tipo_jornada_trabalho": {
                "bsonType": ["string", "null"],
                "enum": ["20h", "40h", "DE", None],
                "description": "Jornada (universidade.tipo_jornada).",
            },
            "salario": {
                "bsonType": ["double", "int", "decimal", "null"],
                "description": "Salário (FLOAT).",
            },
        },
    },
    "disciplinas": {
        "bsonType": "object",
        "required": ["_id", "nome"],
        "additionalProperties": False,
        "properties": {
            "_id": {
                "bsonType": "string",
                "minLength": 1,
                "maxLength": 8,
                "description": "cod_disc (VARCHAR(8) PRIMARY KEY).",
            },
            "nome": {
                "bsonType": "string",
                "minLength": 1,
                "maxLength": 40,
                "description": "Nome da disciplina (VARCHAR(40) NOT NULL).",
            },
            "pre_req": {
                "bsonType": ["string", "null"],
                "maxLength": 8,
                "description": "Autorreferência para disciplinas._id (FK ON DELETE SET NULL).",
            },
            "creditos": {
                "bsonType": ["int", "null"],
                "minimum": 1,
                "maximum": 11,
                "description": "Créditos (SMALLINT CHECK (1 <= creditos AND creditos < 12)).",
            },
            "depto_responsavel": {
                "bsonType": ["string", "null"],
                "maxLength": 5,
                "description": "Referência para departamentos._id (FK ON DELETE SET NULL).",
            },
        },
    },
    "semestres": {
        "bsonType": "object",
        "required": ["_id", "ano", "semestre"],
        "additionalProperties": False,
        "properties": {
            "_id": {
                "bsonType": "string",
                "minLength": 1,
                "description": "Identificador textual '<ano>.<semestre>'.",
            },
            "ano": {
                "bsonType": "int",
                "description": "Ano do semestre (SMALLINT, parte da PK).",
            },
            "semestre": {
                "bsonType": "int",
                "description": "Número do semestre (SMALLINT, parte da PK).",
            },
            "data_inicio": {
                "bsonType": ["date", "null"],
                "description": "Data de início (DATE).",
            },
            "data_fom": {
                "bsonType": ["date", "null"],
                "description": "Data de fim conforme coluna original data_fom (DATE).",
            },
        },
    },
    "salas": {
        "bsonType": "object",
        "required": ["_id"],
        "additionalProperties": False,
        "properties": {
            "_id": {
                "bsonType": "int",
                "minimum": 1,
                "description": "id_sala (SERIAL PRIMARY KEY).",
            },
            "descricao": {
                "bsonType": ["string", "null"],
                "description": "Descrição da sala (VARCHAR).",
            },
        },
    },
    "horarios": {
        "bsonType": "object",
        "required": ["_id", "dia", "slot"],
        "additionalProperties": False,
        "properties": {
            "_id": {
                "bsonType": "int",
                "minimum": 1,
                "description": "id_horario (SERIAL PRIMARY KEY).",
            },
            "dia": {
                "bsonType": "string",
                "minLength": 1,
                "maxLength": 15,
                "description": "Dia da semana (VARCHAR(15) NOT NULL).",
            },
            "slot": {
                "bsonType": "int",
                "description": "Faixa de horário (SMALLINT NOT NULL).",
            },
        },
    },
    "projetos": {
        "bsonType": "object",
        "required": ["_id", "planos"],
        "additionalProperties": False,
        "properties": {
            "_id": {
                "bsonType": "int",
                "description": "id_projeto (INT PRIMARY KEY).",
            },
            "descricao": {
                "bsonType": ["string", "null"],
                "description": "Descrição do projeto (VARCHAR).",
            },
            "planos": {
                "bsonType": "array",
                "description": "Planos de trabalho embutidos (tabela universidade.plano).",
                "items": {
                    "bsonType": "object",
                    "required": ["mat_estudante", "ano"],
                    "additionalProperties": False,
                    "properties": {
                        "mat_professor": {
                            "bsonType": ["string", "null"],
                            "maxLength": 7,
                            "description": "Referência para professores._id.",
                        },
                        "mat_estudante": {
                            "bsonType": "string",
                            "minLength": 1,
                            "maxLength": 7,
                            "description": "Referência para estudantes._id (parte da PK).",
                        },
                        "ano": {
                            "bsonType": "int",
                            "description": "Ano do plano (parte da PK).",
                        },
                    },
                },
            },
        },
    },
    "turmas": {
        "bsonType": "object",
        "required": ["_id", "cod_disc", "disciplina", "professores", "matriculas", "alocacoes"],
        "additionalProperties": False,
        "properties": {
            "_id": {
                "bsonType": "int",
                "minimum": 1,
                "description": "id_turma (INT PRIMARY KEY).",
            },
            "cod_disc": {
                "bsonType": "string",
                "minLength": 1,
                "maxLength": 8,
                "description": "Código da disciplina (VARCHAR(8) NOT NULL, FK -> disciplinas._id).",
            },
            "disciplina": {
                "bsonType": "object",
                "required": ["cod_disc", "nome"],
                "additionalProperties": False,
                "description": "Dados resumidos da disciplina embutidos (Extended Reference).",
                "properties": {
                    "cod_disc": {"bsonType": "string", "minLength": 1, "maxLength": 8},
                    "nome": {"bsonType": "string", "minLength": 1, "maxLength": 40},
                    "creditos": {"bsonType": ["int", "null"], "minimum": 1, "maximum": 11},
                    "depto_responsavel": {"bsonType": ["string", "null"], "maxLength": 5},
                },
            },
            "numero": {
                "bsonType": ["int", "null"],
                "description": "Número da turma (INT).",
            },
            "ano": {
                "bsonType": ["int", "null"],
                "description": "Ano do semestre (SMALLINT, FK composta -> semestres).",
            },
            "semestre": {
                "bsonType": ["int", "null"],
                "description": "Período do semestre (SMALLINT, FK composta -> semestres).",
            },
            "professores": {
                "bsonType": "array",
                "description": "Tabela leciona embutida com resumo do professor.",
                "items": {
                    "bsonType": "object",
                    "required": ["mat_professor"],
                    "additionalProperties": False,
                    "properties": {
                        "mat_professor": {"bsonType": "string", "minLength": 1, "maxLength": 7},
                        "nome": {"bsonType": ["string", "null"], "maxLength": 100},
                        "departamento": {"bsonType": ["string", "null"], "maxLength": 5},
                        "formacao": {
                            "bsonType": ["string", "null"],
                            "enum": ["Graduação", "Especialização", "Mestrado", "Doutorado", None],
                        },
                    },
                },
            },
            "matriculas": {
                "bsonType": "array",
                "description": "Tabela cursa embutida com notas dos estudantes.",
                "items": {
                    "bsonType": "object",
                    "required": ["mat_estudante"],
                    "additionalProperties": False,
                    "properties": {
                        "mat_estudante": {"bsonType": "string", "minLength": 1, "maxLength": 7},
                        "nome_estudante": {"bsonType": ["string", "null"], "maxLength": 100},
                        "nota": {"bsonType": ["double", "int", "decimal", "null"]},
                    },
                },
            },
            "alocacoes": {
                "bsonType": "array",
                "description": "Tabela alocacao embutida (horário e sala da turma).",
                "items": {
                    "bsonType": "object",
                    "required": ["id_horario", "id_sala"],
                    "additionalProperties": False,
                    "properties": {
                        "id_horario": {"bsonType": "int"},
                        "dia": {"bsonType": ["string", "null"], "maxLength": 15},
                        "slot": {"bsonType": ["int", "null"]},
                        "id_sala": {"bsonType": "int"},
                        "descricao_sala": {"bsonType": ["string", "null"]},
                    },
                },
            },
        },
    },
}

# ===========================================================================
# Índices únicos e auxiliares por coleção
# ===========================================================================

COLLECTION_INDEXES: dict[str, list[dict[str, Any]]] = {
    "usuarios": [
        {
            "keys": [("login", ASCENDING)],
            "name": "uq_usuario_login",
            "unique": True,
            "partialFilterExpression": {"login": {"$type": "string"}},
        },
    ],
    "cursos": [
        {
            "keys": [
                ("nome", ASCENDING),
                ("turno", ASCENDING),
                ("campus", ASCENDING),
                ("nivel", ASCENDING),
            ],
            "name": "uq_curso",
            "unique": True,
        },
    ],
    "estudantes": [
        {
            "keys": [("cpf", ASCENDING)],
            "name": "uq_estudante_cpf",
            "unique": True,
            "partialFilterExpression": {"cpf": {"$gte": 0}},
        },
        {
            "keys": [("vinculos.id_vinculo", ASCENDING)],
            "name": "uq_vinculo_id",
            "unique": True,
            "partialFilterExpression": {"vinculos.id_vinculo": {"$exists": True}},
        },
        {
            "keys": [("vinculos.id_curso", ASCENDING)],
            "name": "idx_vinculo_id_curso",
            "unique": False,
        },
    ],
    "professores": [
        {
            "keys": [("cpf", ASCENDING)],
            "name": "uq_professor_cpf",
            "unique": True,
            "partialFilterExpression": {"cpf": {"$gte": 0}},
        },
    ],
    "semestres": [
        {
            "keys": [("ano", ASCENDING), ("semestre", ASCENDING)],
            "name": "uq_semestre_ano_periodo",
            "unique": True,
        },
    ],
    "projetos": [
        {
            "keys": [("planos.mat_estudante", ASCENDING), ("planos.ano", ASCENDING)],
            "name": "uq_plano_estudante_ano",
            "unique": True,
            "partialFilterExpression": {
                "planos.mat_estudante": {"$exists": True},
                "planos.ano": {"$exists": True},
            },
        },
    ],
    "turmas": [
        {
            "keys": [
                ("cod_disc", ASCENDING),
                ("numero", ASCENDING),
                ("semestre", ASCENDING),
                ("ano", ASCENDING),
            ],
            "name": "uq_turma",
            "unique": True,
        },
        {
            "keys": [("alocacoes.id_horario", ASCENDING), ("alocacoes.id_sala", ASCENDING)],
            "name": "uq_alocacao_horario_sala",
            "unique": True,
            "partialFilterExpression": {
                "alocacoes.id_horario": {"$exists": True},
                "alocacoes.id_sala": {"$exists": True},
            },
        },
    ],
}


def ensure_collections(db: Database, recreate: bool = False) -> None:
    """Cria (ou atualiza) todas as coleções com validadores $jsonSchema e índices únicos."""
    existing = set(db.list_collection_names())

    for name, schema in COLLECTION_SCHEMAS.items():
        validator = {"$jsonSchema": schema}

        if recreate and name in existing:
            db.drop_collection(name)
            existing.remove(name)

        if name not in existing:
            db.create_collection(
                name,
                validator=validator,
                validationLevel="strict",
                validationAction="error",
            )
            status = "criada"
        else:
            db.command(
                "collMod",
                name,
                validator=validator,
                validationLevel="strict",
                validationAction="error",
            )
            status = "validador atualizado"

        indexes = COLLECTION_INDEXES.get(name, [])
        created_idx_names: list[str] = []
        for idx_spec in indexes:
            kwargs = {k: v for k, v in idx_spec.items() if k != "keys"}
            idx_name = db[name].create_index(idx_spec["keys"], **kwargs)
            created_idx_names.append(idx_name)

        idx_info = ", ".join(created_idx_names) if created_idx_names else "apenas _id"
        print(f"  [OK] {name:<15} -> {status} | índices: {idx_info}")


def main() -> int:
    configure_console()
    parser = argparse.ArgumentParser(
        description="Cria as coleções MongoDB com validadores $jsonSchema e índices únicos."
    )
    parser.add_argument(
        "--recriar",
        action="store_true",
        help="Remove e recria as coleções existentes antes de aplicar os validadores.",
    )
    args = parser.parse_args()

    client = None
    try:
        print("Conectando ao MongoDB Atlas...")
        client, db = get_mongo_database()
        print(f"Conectado ao banco '{db.name}'. Configurando {len(COLLECTION_SCHEMAS)} coleções:\n")
        ensure_collections(db, recreate=args.recriar)
        print("\nTodas as coleções, validadores $jsonSchema e índices foram configurados com sucesso!")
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
