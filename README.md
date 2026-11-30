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
