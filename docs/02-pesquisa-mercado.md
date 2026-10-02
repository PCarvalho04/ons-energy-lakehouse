# 02 — Pesquisa de mercado: Engenharia de Dados Pleno

Base do **post #1** da série e da escolha das tecnologias do projeto.

---

## Metodologia

- **Fonte:** LinkedIn Vagas, Brasil, publicadas nos **últimos 30 dias** (coleta em 27/09/2026).
- **Buscas:** "engenheiro de dados pleno" (2 páginas), "data engineer pleno", "engenheiro de dados" com filtro Pleno-sênior (2 páginas).
- **Coletadas:** 78 vagas → removidas Sênior, Júnior, Lead, Staff, Especialista, Arquiteto, Estágio, Cientista/Analista e duplicadas → **45 vagas únicas pleno (ou sem nível definido)**.
- **Análise:** leitura das 45 descrições completas e contagem por palavra-chave.
- **Limitações:** contagem por palavra-chave ("citado" ≠ "obrigatório"); amostra de uma única plataforma. Serve para mostrar **tendência**, não verdade absoluta.

---

## Resultado: tecnologias mais citadas (n = 45)

| # | Tecnologia / conceito | Vagas | % |
|---|---|---|---|
| 1 | SQL | 39 | **87%** |
| 2 | Python | 36 | **80%** |
| 3 | Qualidade / governança de dados | 27 | **60%** |
| 4 | Modelagem de dados (dimensional, DW) | 25 | **56%** |
| 5 | Spark / PySpark | 22 | **49%** |
| 5 | AWS | 22 | **49%** |
| 7 | CI/CD | 20 | 44% |
| 8 | Git | 19 | 42% |
| 9 | Databricks | 18 | **40%** |
| 9 | Airflow | 18 | **40%** |
| 11 | Azure | 17 | 38% |
| 12 | GCP | 15 | 33% |
| 13 | dbt | 14 | **31%** |
| 13 | IA / LLM / ML | 14 | 31% |
| 13 | Inglês | 14 | 31% |
| 13 | APIs | 14 | 31% |
| 17 | BigQuery | 12 | 27% |
| 18 | Data Warehouse | 11 | 24% |
| 19 | Snowflake | 9 | 20% |
| 19 | Streaming / tempo real | 9 | 20% |
| 21 | S3 · Lakehouse/Medalhão · Data Lake · Docker | 8 | 18% |
| 25 | Redshift · Delta/Iceberg · Testes | 7 | 16% |
| 28 | Terraform/IaC · NoSQL | 6 | 13% |
| 30 | Scala · Kafka · PostgreSQL · Power BI · Pandas | 5 | 11% |
| — | Data Factory, SQL Server | 4 | 9% |
| — | Glue, Lambda, Kubernetes | 3 | 7% |
| — | EMR, Step Functions | 2 | 4% |

### Indicadores agregados
- **73%** citam alguma cloud (AWS, Azure ou GCP) — AWS lidera, mas não domina sozinha.
- **60%** pedem Spark **ou** Databricks.
- **51%** pedem Airflow **ou** dbt.
- Quando citam experiência, a maioria pede **2 a 4 anos**.
- Serviços AWS específicos aparecem pouco (S3 18%, Glue/Lambda 7%): **o mercado cobra mais conceitos e ferramentas (Spark, Airflow, dbt) do que serviços de nuvem específicos.**

---

## Minhas lacunas × mercado

| Prioridade | Lacuna | % vagas | Como o projeto resolve |
|---|---|---|---|
| 1 | **Spark / Databricks** | 49% / 40% | PySpark na camada silver; Databricks na fase 2 |
| 2 | **Airflow** | 40% | DAG orquestrando o pipeline inteiro |
| 3 | **dbt + modelagem dimensional** | 31% + 56% | Camada gold em star schema |
| 4 | **Qualidade de dados formal** | 60% | Testes do dbt + regras de negócio |
| 5 | **Lakehouse / medalhão / Delta** | ~18% | Arquitetura bronze/silver/gold em Delta |
| 6 | CI/CD, Docker | 44% / 18% | GitHub Actions + Docker Compose |

**O que eu já tenho:** SQL, Python, AWS, Git, APIs, inglês e **IA/LLM em produção** (31% das vagas — diferencial).

---

## Achados de vagas específicas (referência)

- **FullStack (LatAm):** Python, PostgreSQL, dbt, Airbyte, S3/Lambda/Step Functions, Docker, GitHub Actions, 4+ anos, inglês avançado.
- **CI&T Data Developer:** Python, APIs REST, SQL, AWS, microsserviços; diferencial IA generativa, RAG, LangChain.
- **Serasa Analytics Engineer:** SQL/Python, Spark/Databricks, Airflow, modelagem bronze/silver/gold, testes de qualidade, CI/CD.
- **Stefanini:** Airflow (MWAA), Spark, Glue, Redshift, arquitetura medalhão.
- **Escale:** esteira S3 → Databricks/Airflow → dbt.

### Sobre ferramentas de nicho
- **dbt:** muito pedido (31%) e padrão de mercado para transformação ELT; curva curta para quem domina SQL.
- **Airbyte:** nicho (apareceu em 1 vaga); aprender o conceito de ingestão com conectores, não a ferramenta.
