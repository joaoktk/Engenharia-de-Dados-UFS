# Engenharia-de-Dados-UFS
Trabalho Prático de Engenharia de Dados (UFS) - CRUD Relacional (PostgreSQL), NoSQL (MongoDB) e ETL (Apache Hop).

## Sobre o trabalho

Desenvolvimento de aplicações em bancos de dados relacionais e não relacionais e implementação de rotinas de integração dos dados num banco de dados no esquema estrela.

## CRUD Relacional (PostgreSQL / AWS RDS)

Aplicação de terminal em Python (`psycopg2-binary` e `python-dotenv`) que realiza operações CRUD (inserir, listar, atualizar e deletar) nas tabelas `usuario`, `professor`, `turma` e `leciona` do schema `universidade` definido em `universidade.sql`, utilizando conexão segura com `sslmode="require"`.

### Arquivos principais

- `universidade.sql`: script DDL/DML do schema `universidade`.
- `setup_db.py`: executa `universidade.sql` no PostgreSQL para criar e popular as tabelas iniciais.
- `db.py`: conexão com o banco via `.env` (`sslmode="require"`) e formatação de resultados no terminal.
- `crud.py`: operações de inserção, listagem, atualização e exclusão para `usuario`, `professor`, `turma` e `leciona`.
- `main.py`: menu interativo de terminal.
- `.env.example`: modelo de variáveis de ambiente.

### Instalação e execução

1. Crie e ative um ambiente virtual e instale as dependências:

```bash
python -m venv .venv
```

- **Windows (PowerShell):**
```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

- **Linux / macOS:**
```bash
source .venv/bin/activate
pip install -r requirements.txt
```

2. Configure as credenciais do banco copiando `.env.example` para `.env`:

```bash
cp .env.example .env
```

Preencha `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` e `DB_PASSWORD` com os dados da sua instância PostgreSQL (AWS RDS).

3. Crie e popule as tabelas iniciais:

```bash
python setup_db.py
```

4. Execute o menu CRUD no terminal:

```bash
python main.py
```

## Parte 2 — NoSQL (MongoDB Atlas / AWS)

A pasta `parte2_mongo/` mapeia todas as 16 tabelas de `universidade.sql` para **11 coleções** no MongoDB Atlas, com validadores `$jsonSchema`, índices únicos, script de migração (via PostgreSQL ou fallback direto do `universidade.sql`) e aplicação CRUD de terminal para `usuario`, `estudante`, `vinculo` e `curso`.

### Arquivos principais (`parte2_mongo/`)

- `parte2_mongo/MAPEAMENTO.md`: justificativa de embedding vs. referência tabela por tabela, exemplos JSON de cada coleção e estratégia de garantia das restrições.
- `parte2_mongo/mongo_db.py`: conexão PyMongo via `.env` (`MONGO_URI`, `MONGO_DB`) e formatação JSON.
- `parte2_mongo/criar_colecoes.py`: cria as 11 coleções com validadores `$jsonSchema` e índices únicos.
- `parte2_mongo/migrar_postgres_para_mongo.py`: migra os dados do PostgreSQL (via `psycopg2`) para o MongoDB no formato mapeado; aceita fallback direto de `universidade.sql` (`--fonte auto|postgres|sql`).
- `parte2_mongo/crud_mongo.py`: menu interativo de terminal para CRUD de `usuario`, `estudante`, `vinculo` e `curso`, exibindo o documento afetado e a contagem antes/depois.

### Configuração e execução (Parte 2)

1. Instale/atualize as dependências no ambiente virtual:

```bash
pip install -r requirements.txt
```

2. Preencha `MONGO_URI` e `MONGO_DB` no `.env` (na raiz do repositório ou em `parte2_mongo/.env`, usando `.env.example` como modelo).

3. Crie as coleções com `$jsonSchema` e índices únicos:

```bash
python parte2_mongo/criar_colecoes.py
```

4. Migre os dados do PostgreSQL para o MongoDB (ou use `--fonte sql` para carregar direto de `universidade.sql`):

```bash
python parte2_mongo/migrar_postgres_para_mongo.py
# Ou forçando leitura direta de universidade.sql:
python parte2_mongo/migrar_postgres_para_mongo.py --fonte sql
```

5. Execute o menu CRUD no MongoDB:

```bash
python parte2_mongo/crud_mongo.py
```

## Equipe

Trabalho prático desenvolvido sob a orientação do **Prof. Dr. André Britto de Carvalho**.

- Iago Soares de Macedo
- João Paulo Amorim Bastos
- Karol Stheffany da Cruz Menezes

## Informações Acadêmicas

**Universidade Federal de Sergipe (UFS)**  
Centro de Ciências Exatas e Tecnologia (CCET)  
Departamento de Computação (DCOMP)

> **Disciplina:** Engenharia de Dados  
**Período:** 2026.2
