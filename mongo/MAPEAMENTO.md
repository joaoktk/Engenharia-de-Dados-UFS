# Parte 2 — Mapeamento Relacional (`universidade.sql`) para MongoDB

Este documento descreve o mapeamento completo de **todas as 16 tabelas** do schema relacional `universidade` (PostgreSQL) definido em [universidade.sql](../universidade.sql) para um modelo orientado a documentos no **MongoDB Atlas (AWS)**, resultando em **11 coleções** (10 entidades principais + 6 tabelas embutidas em seus agregados pai).

---

## 1. Visão Geral do Mapeamento (Tabela por Tabela)

A decisão entre **embutir (embedding)** e **referenciar (referencing)** segue a regra de acesso conjunto vs. ciclo de vida independente:

- **Embutir** quando os registros filhos pertencem fortemente ao pai, têm cardinalidade limitada e são sempre lidos juntos (ex.: `vinculo` dentro de `estudantes`; `leciona`, `cursa` e `alocacao` dentro de `turmas`; `plano` dentro de `projetos`), além do padrão **Extended Reference** para dados resumidos frequentemente lidos juntos (resumo da `disciplina` e dos `professores` dentro de `turmas`).
- **Referenciar** quando a entidade é compartilhada por muitos documentos, possui ciclo de vida independente ou participa de relacionamentos cíclicos (ex.: `usuario`, `curso`, `departamento`, `professor`, `disciplina`, `semestre`, `sala`, `horario`).

| # | Tabela PostgreSQL | Destino no MongoDB | Estratégia | Justificativa |
|---|---|---|---|---|
| 1 | `usuario` | Coleção `usuarios` | Coleção própria (referenciada por `cpf`) | Entidade de identidade compartilhada entre `estudantes` e `professores` (e acessível de forma independente). Evita duplicação caso um usuário possua mais de um papel ou seja atualizado. |
| 2 | `estudante` | Coleção `estudantes` | Coleção própria + referência `cpf` -> `usuarios` | Entidade principal com matrícula (`_id`), ciclo de vida próprio e múltiplos relacionamentos (`turmas`, `projetos`). |
| 3 | `vinculo` | **Embutido** em `estudantes.vinculos[]` | Embedding + referência `id_curso` -> `cursos` | Vínculos acadêmicos são sempre lidos no contexto do estudante e cada estudante possui poucos vínculos ao longo do tempo. O `curso` permanece referenciado por `id_curso` por ser compartilhado por centenas de estudantes. |
| 4 | `curso` | Coleção `cursos` | Coleção própria (referenciada por `estudantes.vinculos[].id_curso`) | Catálogo institucional compartilhado por muitos estudantes e gerenciado independentemente. |
| 5 | `departamento` | Coleção `departamentos` | Coleção própria + referência `chefe_mat_professor` -> `professores` | Referenciado por `professores` e `disciplinas`; a referência quebra a dependência circular `departamento.chefe <-> professor.departamento`. |
| 6 | `professor` | Coleção `professores` | Coleção própria + referências `cpf` -> `usuarios` e `cod_depto` -> `departamentos` | Entidade independente referenciada por `departamentos` (chefia) e `projetos.planos`. Um resumo é também embutido em `turmas.professores[]` (*Extended Reference*). |
| 7 | `disciplina` | Coleção `disciplinas` | Coleção própria + autorreferência `pre_req` -> `disciplinas` e `depto_responsavel` -> `departamentos` | Catálogo acadêmico reutilizado em várias turmas e semestres; possui autorreferência de pré-requisito. Um resumo é embutido em `turmas.disciplina`. |
| 8 | `semestre` | Coleção `semestres` | Coleção própria (referenciada por `turmas`) | Calendário letivo compartilhado por todas as turmas do período; possui restrição `ON DELETE NO ACTION` a partir de `turma`. |
| 9 | `sala` | Coleção `salas` | Coleção própria (referenciada por `turmas.alocacoes[]`) | Recurso físico compartilhado por múltiplas turmas em diferentes horários. |
| 10 | `horario` | Coleção `horarios` | Coleção própria (referenciada por `turmas.alocacoes[]`) | Grade fixa de dias/slots compartilhada por todas as alocações. |
| 11 | `turma` | Coleção `turmas` | Coleção própria + **Extended Reference** de `disciplina` e referência `(ano, semestre)` -> `semestres` | Agregado central de oferta acadêmica. Embute resumo da `disciplina` (`cod_disc`, `nome`, `creditos`, `depto_responsavel`), pois toda consulta de turma exige os dados da disciplina. |
| 12 | `leciona` | **Embutido** em `turmas.professores[]` | Embedding com resumo do professor (*Extended Reference*) | Tabela associativa N:N com pouquíssimos docentes por turma (1–2) e `ON DELETE CASCADE` em `turma`; lida sempre junto com a turma. Embute `mat_professor`, `nome`, `departamento` e `formacao`. |
| 13 | `cursa` | **Embutido** em `turmas.matriculas[]` | Embedding + referência `mat_estudante` -> `estudantes` | Diário da turma (`mat_estudante`, `nome_estudante`, `nota`): cardinalidade limitada ao tamanho da turma e `ON DELETE CASCADE` em `turma`. |
| 14 | `alocacao` | **Embutido** em `turmas.alocacoes[]` | Embedding + referências `id_horario` -> `horarios` e `id_sala` -> `salas` | Horários e salas de aula pertencem à oferta da turma (poucos slots por turma) e são sempre exibidos junto dela. |
| 15 | `projeto` | Coleção `projetos` | Coleção própria | Entidade de pesquisa/extensão que agrupa seus planos de trabalho. |
| 16 | `plano` | **Embutido** em `projetos.planos[]` | Embedding + referências `mat_professor` -> `professores` e `mat_estudante` -> `estudantes` | Cada plano de trabalho existe exclusivamente dentro de um projeto (`ON DELETE CASCADE` em `fk_projeto`) e é consultado junto com o projeto. |

---

## 2. Exemplos de Documentos JSON de Cada Coleção

### 2.1 `usuarios` (tabela `usuario`)
```json
{
  "_id": 22222222201,
  "nome": "Steve Jobs",
  "data_nascimento": "1990-03-05T00:00:00Z",
  "email": ["steve@email.com", "steve@apple.com"],
  "telefone": null,
  "login": "steve",
  "senha": "s1"
}
```

### 2.2 `cursos` (tabela `curso`)
```json
{
  "_id": 1,
  "nome": "Ciência da Computação",
  "grau": "Bacharelado",
  "turno": "Vespertino",
  "campus": "São Cristóvão",
  "nivel": "Graduação"
}
```

### 2.3 `estudantes` (tabelas `estudante` + `vinculo` embutido)
```json
{
  "_id": "E101",
  "cpf": 22222222201,
  "mc": 7.0,
  "ano_ingresso": 2021,
  "vinculos": [
    {
      "id_vinculo": 1,
      "id_curso": 3,
      "data_entrada": null,
      "status": "Ativo",
      "data_saida": null
    }
  ]
}
```

### 2.4 `departamentos` (tabela `departamento`)
```json
{
  "_id": "DCOMP",
  "nome": "Departamento de Computação",
  "chefe_mat_professor": "P100",
  "orcamento": 10000.0,
  "comissal": 1000.0
}
```

### 2.5 `professores` (tabela `professor`)
```json
{
  "_id": "P100",
  "cpf": 11111111100,
  "cod_depto": "DCOMP",
  "formacao": "Doutorado",
  "data_admissao": null,
  "tipo_jornada_trabalho": "20h",
  "salario": 2000.0
}
```

### 2.6 `disciplinas` (tabela `disciplina`)
```json
{
  "_id": "COMP0311",
  "nome": "Banco de dados",
  "pre_req": "COMP0213",
  "creditos": 4,
  "depto_responsavel": "DCOMP"
}
```

### 2.7 `semestres` (tabela `semestre`)
```json
{
  "_id": "2017.2",
  "ano": 2017,
  "semestre": 2,
  "data_inicio": null,
  "data_fom": null
}
```

### 2.8 `salas` (tabela `sala`)
```json
{
  "_id": 1,
  "descricao": "Laboratório 01 - DCOMP"
}
```

### 2.9 `horarios` (tabela `horario`)
```json
{
  "_id": 1,
  "dia": "Segunda-feira",
  "slot": 1
}
```

### 2.10 `projetos` (tabelas `projeto` + `plano` embutido)
```json
{
  "_id": 1,
  "descricao": "Projeto 1",
  "planos": [
    {
      "mat_professor": "P100",
      "mat_estudante": "E103",
      "ano": 2018
    },
    {
      "mat_professor": "P100",
      "mat_estudante": "E109",
      "ano": 2018
    }
  ]
}
```

### 2.11 `turmas` (tabelas `turma` + `disciplina` resumida + `leciona` + `cursa` + `alocacao` embutidos)
```json
{
  "_id": 3,
  "cod_disc": "COMP0311",
  "disciplina": {
    "cod_disc": "COMP0311",
    "nome": "Banco de dados",
    "creditos": 4,
    "depto_responsavel": "DCOMP"
  },
  "numero": 1,
  "ano": 2017,
  "semestre": 2,
  "professores": [
    {
      "mat_professor": "P100",
      "nome": "Prof A",
      "departamento": "DCOMP",
      "formacao": "Doutorado"
    }
  ],
  "matriculas": [
    {
      "mat_estudante": "E106",
      "nome_estudante": "Grace Hooper",
      "nota": 9.0
    },
    {
      "mat_estudante": "E110",
      "nome_estudante": "Donald Knuth",
      "nota": null
    }
  ],
  "alocacoes": []
}
```

---

## 3. Garantia das Restrições do Esquema Relacional

### 3.1 Chaves Primárias e Unicidade (`_id` e `create_index(..., unique=True)`)

Todas as chaves primárias simples foram mapeadas diretamente para o campo `_id` (que possui índice único obrigatório no MongoDB). Chaves compostas, chaves candidatas (`UNIQUE`) e chaves de subdocumentos embutidos são garantidas com `create_index(..., unique=True)` em [criar_colecoes.py](criar_colecoes.py):

| Coleção | Restrição SQL Original | Implementação no MongoDB |
|---|---|---|
| `usuarios` | `pk_usuario (cpf)` | `_id` (numérico até 13 dígitos) |
| `usuarios` | `UNIQUE (login)` | `create_index("login", unique=True, partialFilterExpression={"login": {"$type": "string"}})` (permite múltiplos `null`, como no PostgreSQL) |
| `estudantes` | `pk_estudante (mat_estudante)` | `_id` (`string`, máx. 7) |
| `estudantes` | `uq_cpf (cpf)` | `create_index("cpf", unique=True, partialFilterExpression={"cpf": {"$gte": 0}})` |
| `estudantes` | `pk_vinculo (idVinculo)` | `create_index("vinculos.id_vinculo", unique=True, partialFilterExpression={"vinculos.id_vinculo": {"$exists": True}})` + checagem na aplicação para unicidade dentro do mesmo array |
| `cursos` | `PRIMARY KEY (idCurso)` | `_id` (`int`) |
| `cursos` | `uq_curso (nome, turno, campus, nivel)` | `create_index([("nome", 1), ("turno", 1), ("campus", 1), ("nivel", 1)], unique=True)` |
| `departamentos` | `pk_departamento (cod_depto)` | `_id` (`string`, máx. 5) |
| `professores` | `pk_professor (mat_professor)` | `_id` (`string`, máx. 7) |
| `professores` | `UNIQUE (cpf)` | `create_index("cpf", unique=True, partialFilterExpression={"cpf": {"$gte": 0}})` |
| `disciplinas` | `pk_disciplina (cod_disc)` | `_id` (`string`, máx. 8) |
| `semestres` | `pk_semestre (ano, semestre)` | `_id` (`"<ano>.<semestre>"`) + `create_index([("ano", 1), ("semestre", 1)], unique=True)` |
| `salas` | `pk_sala (id_sala)` | `_id` (`int`) |
| `horarios` | `pk_horario (id_horario)` | `_id` (`int`) |
| `projetos` | `pk_projeto (id_projeto)` | `_id` (`int`) |
| `projetos` | `pk_plano (mat_estudante, ano)` | `create_index([("planos.mat_estudante", 1), ("planos.ano", 1)], unique=True, partialFilterExpression={"planos.mat_estudante": {"$exists": True}, "planos.ano": {"$exists": True}})` |
| `turmas` | `pk_turma (id_turma)` | `_id` (`int`) |
| `turmas` | `uq_turma (cod_disc, numero, semestre, ano)` | `create_index([("cod_disc", 1), ("numero", 1), ("semestre", 1), ("ano", 1)], unique=True)` |
| `turmas` | `uq_alocacao (id_horario, id_sala)` | `create_index([("alocacoes.id_horario", 1), ("alocacoes.id_sala", 1)], unique=True, partialFilterExpression={"alocacoes.id_horario": {"$exists": True}, "alocacoes.id_sala": {"$exists": True}})` |

---

### 3.2 `NOT NULL`, Domínios, ENUMs e `CHECK` (Validador `$jsonSchema`)

Cada coleção é criada em [criar_colecoes.py](criar_colecoes.py) com `validator={"$jsonSchema": ...}`, `validationLevel="strict"` e `validationAction="error"`, garantindo validação no próprio servidor MongoDB em qualquer operação de escrita:

- **`NOT NULL`**: campo incluído em `required` e sem `"null"` em `bsonType` (ex.: `usuarios.nome`, `cursos.nome`, `cursos.turno`, `departamentos.nome`, `disciplinas.nome`, `horarios.dia`, `horarios.slot`, `turmas.cod_disc`).
- **Domínios**:
  - `universidade.matricula` (`VARCHAR(7)`): `bsonType: "string"`, `minLength: 1`, `maxLength: 7`.
  - `universidade.tipo_cpf` (`NUMERIC(13)`): `bsonType: ["int", "long"]` (ou com `"null"` quando opcional), `minimum: 0`, `maximum: 9999999999999`.
  - `VARCHAR(N)`: `maxLength: N` em todos os campos de texto com limite (`nome`, `login`, `senha`, `cod_depto`, `cod_disc`, `campus`, `dia`).
  - `VARCHAR[]` (`email`, `telefone`): `bsonType: ["array", "null"]`, `items: {"bsonType": "string"}`.
  - `DATE`: `bsonType: ["date", "null"]` (armazenado como BSON Date UTC).
- **ENUMs** (incluindo `null` no `enum` quando a coluna permite nulos):
  - `tipo_formacao`: `["Graduação", "Especialização", "Mestrado", "Doutorado", null]`
  - `tipo_jornada`: `["20h", "40h", "DE", null]`
  - `tipo_grau`: `["Bacharelado", "Licenciatura Plena", null]`
  - `tipo_nivel`: `["Graduação", "Mestrado", "Doutorado", "Lato", null]`
  - `tipo_turno` (`NOT NULL`): `["Matutino", "Vespertino", "Noturno", "Turno Indefinido"]`
  - `status_estudante`: `["Ativo", "Cancelada", "Formando", "Graduado", null]`
- **`CHECK`**:
  - `departamento.orcamento > 0`: `"minimum": 0, "exclusiveMinimum": true` (JSON Schema Draft 4 usado pelo MongoDB), permitindo `null` via `oneOf`/`bsonType`.
  - `disciplina.creditos`: `1 <= creditos < 12` -> `"minimum": 1, "maximum": 11`.
  - `estudante.MC`: `DECIMAL(2)` -> `"minimum": 0, "maximum": 99`.

---

### 3.3 Integridade Referencial (Validação na Camada de Aplicação)

Como o MongoDB não possui `FOREIGN KEY` nativa entre coleções, [crud_mongo.py](crud_mongo.py) aplica todas as regras de integridade referencial antes de gravar ou remover documentos, reproduzindo fielmente as cláusulas `ON DELETE` e `ON UPDATE` de [universidade.sql](../universidade.sql):

1. **Antes de inserir ou atualizar referências**:
   - `estudantes.cpf`: se informado (não nulo), verifica se existe em `usuarios._id`; caso contrário, bloqueia a operação.
   - `estudantes.vinculos[].id_curso`: se informado (não nulo), verifica se existe em `cursos._id`; caso contrário, bloqueia a operação.
   - `estudantes.vinculos[].id_vinculo`: verifica se o estudante existe em `estudantes._id` e se `id_vinculo` ainda não existe em nenhum documento de `estudantes`.

2. **Antes de deletar (reproduzindo `ON DELETE` do script SQL)**:
   - **Deletar `usuario` (`usuarios._id`)**:
     - `estudante.cpf` (`ON DELETE SET NULL`): atualiza `estudantes` com `cpf == _id` definindo `cpf = null`.
     - `professor.cpf` (`ON DELETE SET NULL`): atualiza `professores` com `cpf == _id` definindo `cpf = null`.
   - **Deletar `curso` (`cursos._id`)**:
     - `vinculo.curso` (`ON DELETE SET NULL`): atualiza todos os subdocumentos em `estudantes.vinculos[]` onde `id_curso == _id` definindo `id_curso = null` (via `array_filters`).
   - **Deletar `estudante` (`estudantes._id`)**:
     - `plano.mat_estudante` (`PK(mat_estudante, ano)` + `ON DELETE SET NULL`): no PostgreSQL, embora a FK declare `ON DELETE SET NULL`, `mat_estudante` compõe a chave primária de `plano` (logo não aceita `NULL`), o que impede a exclusão se houver plano associado. Em `crud_mongo.py`, conferimos `projetos.planos` e **bloqueamos** a exclusão se existir plano vinculado ao estudante (informando os projetos dependentes).
     - `cursa.mat_estudante` (`ON DELETE CASCADE`): remove automaticamente todas as matrículas do estudante em `turmas.matriculas[]` via `$pull`.
     - `vinculo` (embutido): por estar embutido no documento do estudante, seus vínculos são removidos junto com o documento (trade-off explícito do embedding, pois vínculos não têm sentido sem seu estudante).
   - **Deletar `vinculo` (`estudantes.vinculos[].id_vinculo`)**:
     - Nenhuma tabela referencia `vinculo`, portanto a remoção via `$pull` em `estudantes.vinculos` é segura e direta.
