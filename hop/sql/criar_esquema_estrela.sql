-- =====================================================================
-- Parte 3 - Esquema estrela (Data Warehouse)
-- Passo 1: conectado no banco "postgres" (ou "universidade") do RDS, rode SOZINHA a linha:
--     CREATE DATABASE dw_universidade;
-- Passo 2: crie uma conexao no DBeaver apontando para o banco dw_universidade
--          e rode TODO o restante deste arquivo nela.
-- =====================================================================

-- ---------- DIMENSOES ----------
CREATE TABLE IF NOT EXISTS dim_departamento (
  sk_departamento SERIAL PRIMARY KEY,
  codigo VARCHAR(50) NOT NULL UNIQUE,
  nome   VARCHAR(255)
);

CREATE TABLE IF NOT EXISTS dim_disciplina (
  sk_disciplina SERIAL PRIMARY KEY,
  codigo   VARCHAR(50) NOT NULL UNIQUE,
  nome     VARCHAR(255),
  cr_total INT,
  sk_departamento INT REFERENCES dim_departamento(sk_departamento)
);

CREATE TABLE IF NOT EXISTS dim_professor (
  sk_professor SERIAL PRIMARY KEY,
  nome VARCHAR(255) NOT NULL UNIQUE,
  jornada_trabalho VARCHAR(100),
  formacao VARCHAR(100),
  sk_departamento_lotacao INT REFERENCES dim_departamento(sk_departamento)
);

CREATE TABLE IF NOT EXISTS dim_semestre (
  sk_semestre SERIAL PRIMARY KEY,
  ano INT NOT NULL,
  periodo INT NOT NULL,
  UNIQUE (ano, periodo)
);

-- ---------- FATO ----------
CREATE TABLE IF NOT EXISTS fato_turma (
  sk_fato SERIAL PRIMARY KEY,
  codigo_turma     VARCHAR(50),
  sk_professor     INT REFERENCES dim_professor(sk_professor),
  sk_disciplina    INT REFERENCES dim_disciplina(sk_disciplina),
  sk_departamento  INT REFERENCES dim_departamento(sk_departamento),
  sk_semestre      INT REFERENCES dim_semestre(sk_semestre),
  qtd_matriculados INT,
  media_notas      NUMERIC(5,2),
  qtd_aprovados    INT,
  qtd_reprovados   INT
);

-- ---------- USUARIO DO ETL ----------
-- TROQUE a senha (so letras e numeros) e NAO suba a senha real pro GitHub.
CREATE USER etl_user WITH PASSWORD 'TroqueEstaSenha123';
GRANT CONNECT ON DATABASE dw_universidade TO etl_user;
GRANT USAGE ON SCHEMA public TO etl_user;
GRANT SELECT, INSERT, UPDATE, DELETE, TRUNCATE ON ALL TABLES IN SCHEMA public TO etl_user;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO etl_user;

-- ---------- UTIL: conferir contagens ----------
-- SELECT 'dim_departamento', COUNT(*) FROM dim_departamento
-- UNION ALL SELECT 'dim_disciplina', COUNT(*) FROM dim_disciplina
-- UNION ALL SELECT 'dim_professor', COUNT(*) FROM dim_professor
-- UNION ALL SELECT 'dim_semestre', COUNT(*) FROM dim_semestre
-- UNION ALL SELECT 'fato_turma', COUNT(*) FROM fato_turma;

-- ---------- UTIL: esvaziar antes da apresentacao ----------
-- TRUNCATE fato_turma, dim_professor, dim_disciplina, dim_semestre, dim_departamento RESTART IDENTITY CASCADE;
