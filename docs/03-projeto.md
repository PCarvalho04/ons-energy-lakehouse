# 03 — Especificação do projeto: ONS Energy Lakehouse

---

## 1. Objetivo

Construir um **lakehouse de ponta a ponta** com dados públicos do **Operador Nacional do Sistema Elétrico (ONS)**, usando as tecnologias mais pedidas em vagas de Engenharia de Dados Pleno, rodando **localmente a custo zero** (Docker) e com opção de usar **AWS S3** de verdade.

### Perguntas de negócio que o projeto responde
1. **Matriz energética:** quanto da energia do Brasil vem de hidro, eólica, solar e térmica — e como isso mudou desde abr/2024?
2. **Energia renovável desperdiçada (constrained-off / curtailment):** quanta geração eólica e solar foi cortada, onde (subsistema/UF/usina) e quando?
3. **Reservatórios × térmicas × custo:** quando o nível dos reservatórios (EAR) cai, a geração térmica sobe e o custo marginal (CMO) aumenta?
4. **Demanda:** picos de carga, sazonalidade, padrão por dia da semana.

Temas técnicos, neutros e de interesse público — bons para os posts.

---

## 2. Fonte de dados (verificada em 27/09/2026)

- **Portal:** [dados.ons.org.br](https://dados.ons.org.br) — 85 conjuntos de dados, API CKAN (`/api/3/action/package_search`).
- **Armazenamento:** bucket S3 público `ons-aws-prod-opendata` (AWS), arquivos em **Parquet**, CSV, XLSX e JSON.
- **Padrão de URL:** `https://ons-aws-prod-opendata.s3.amazonaws.com/dataset/<pasta>/<ARQUIVO>_<ANO>[_<MES>].parquet`
- **Atualização:** dados até **set/2026**; alguns conjuntos atualizam várias vezes ao dia.

### Conjuntos escolhidos

| Conjunto (id CKAN) | Arquivo exemplo | Granularidade | Partição | Uso |
|---|---|---|---|---|
| `geracao-usina-2` — Geração por Usina em Base Horária | `geracao_usina_2_ho/GERACAO_USINA-2_2026_09.parquet` | Horária, por usina | Mensal | Matriz energética |
| `restricao_coff_eolica_detail` — Constrained-off Eólicas (por usina) | `restricao_coff_eolica_detail_tm/...` | Semi-horária | Mensal | Curtailment eólico |
| `restricao_coff_fotovoltaica_detail` — Constrained-off Solar (por usina) | `restricao_coff_fotovoltaica_detail_tm/RESTRICAO_COFF_FOTOVOLTAICA_DETAIL_2026_09.parquet` | Semi-horária | Mensal | Curtailment solar |
| `ear-diario-por-subsistema` — Energia Armazenada | `EAR_DIARIO_SUBSISTEMA_2026.parquet` | Diária | Anual | Reservatórios |
| `carga-energia` — Carga de Energia Diária | `CARGA_ENERGIA_2026.parquet` | Diária | Anual | Demanda |
| `cmo-semi-horario` — Custo Marginal de Operação | `CMO_SEMIHORARIO_2026.parquet` | Semi-horária | Anual | Custo |

Complementares (opcionais): `geracao-termica-despacho-2`, `intercambio-nacional`, `ena-diario-por-ree...`, `reservatorios` (cadastro), `fator de capacidade eólica/solar`.

**Recorte histórico:** abr/2024 → presente (backfill), depois incremental. Ver D2 em [07-decisoes.md](07-decisoes.md).

> ⚠️ Antes de codar a silver: abrir 1 arquivo de cada conjunto e documentar colunas, tipos, fuso e unidades (MWmed, MWh, %) — portais públicos mudam estrutura.

---

## 3. Arquitetura

```
┌───────────────────────────────┐
│ S3 público ONS (Parquet)      │
└──────────────┬────────────────┘
               │ Python (boto3 unsigned / HTTPS) — ingestão incremental via manifesto
               ▼
┌───────────────────────────────┐
│ BRONZE — MinIO (S3 local)     │  dado bruto, imutável
│ bronze/<dataset>/ano=/mes=/   │  + metadados (_ingested_at, _source_file)
└──────────────┬────────────────┘
               │ PySpark
               ▼
┌───────────────────────────────┐
│ SILVER — Delta Lake           │  tipos, fuso horário, dedupe, nomes padronizados
│ silver/<entidade>/            │  (subsistema, fonte, usina), unidades
└──────────────┬────────────────┘
               │ dbt (dbt-duckdb) + testes
               ▼
┌───────────────────────────────┐
│ GOLD — star schema            │  fatos + dimensões
└──────────────┬────────────────┘
               ▼
          Evidence (site estático no GitHub Pages)

Ambiente: Docker Compose · Infra: Terraform · CI: GitHub Actions · Orquestração: Airflow (próxima etapa)
```

### Decisões técnicas
| Decisão | Escolha | Motivo | Alternativa de mercado |
|---|---|---|---|
| Storage local | **MinIO** (S3-compatível) | Custo zero; mesma API do S3 | AWS S3 (opcional, mantém gancho do post de baixo custo) |
| Processamento | **PySpark** | 49% das vagas | Databricks (fase 2) |
| Formato silver | **Delta Lake** | Padrão lakehouse; ACID, time travel | Iceberg |
| Transformação gold | **dbt-duckdb** | Leve, local, lê Delta/Parquet | dbt-databricks / dbt-snowflake (troca de adapter = post bônus) |
| Orquestração | **Airflow** (próxima etapa; hoje as etapas rodam pela linha de comando) | 40% das vagas | MWAA / Databricks Workflows |
| BI | **Evidence** (substituiu o Metabase, D18) | Painel em SQL + Markdown, versionado; site público no GitHub Pages | Metabase / Power BI / Superset |
| Infraestrutura | **Terraform** (D15) | IaC; buckets e usuários do MinIO | CloudFormation / CDK |
| CI | **GitHub Actions** | Já conheço; 44% pedem CI/CD | — |

---

## 4. Modelo de dados (gold — star schema, rascunho)

> **Implementado no MVP** (D19 e D20 em `07`, código em `dbt/`): `dim_data`, `dim_subsistema`, `dim_fonte`, `dim_usina`, `dim_razao_restricao`, `fct_geracao_horaria`, `fct_coff_eolica_semihoraria`, `fct_curtailment_semihorario`, `fct_carga_diaria` e os marts `mart_matriz_mensal`, `mart_curtailment_mensal` (energia cortada pela GNRa oficial do ONS, por motivo) e `mart_demanda_diaria`. Reservatório e CMO entram na fase 2. O rascunho abaixo fica como referência do plano original.

### Dimensões
- `dim_tempo` — data, hora, dia da semana, mês, ano, feriado, estação.
- `dim_usina` — id usina, nome, **tipo/fonte** (hidro, eólica, solar, térmica, nuclear), UF, subsistema, modalidade (Tipo I, II-B, II-C...).
- `dim_subsistema` — SE/CO, S, NE, N.
- `dim_fonte` — fonte, renovável (sim/não).

### Fatos
- `fct_geracao_horaria` — usina × hora → geração (MWh).
- `fct_curtailment` — usina × meia-hora → geração verificada, geração limitada, energia cortada, motivo.
- `fct_reservatorio_diario` — subsistema × dia → EAR (%), EAR (MWmês).
- `fct_carga_diaria` — subsistema × dia → carga (MWmed).
- `fct_cmo` — subsistema × meia-hora → CMO (R$/MWh).

### Marts (respostas diretas às perguntas)
- `mart_matriz_energetica_mensal` — % por fonte, % renovável.
- `mart_curtailment_mensal` — energia cortada por fonte/UF/usina.
- `mart_reservatorio_termica_cmo` — EAR × geração térmica × CMO por semana.
- `mart_demanda_perfil` — carga por hora/dia da semana/mês.

---

## 5. Qualidade de dados

**Testes genéricos dbt:** `not_null`, `unique`, `relationships` (fato → dimensão), `accepted_values` (fonte, subsistema).

**Regras de negócio (testes customizados):**
- Geração ≥ 0.
- EAR entre 0% e 100%.
- CMO dentro de faixa plausível (limites a definir após explorar os dados).
- Energia cortada ≤ geração disponível.
- Sem lacuna de horas por usina ativa (completude).
- Frescor: dado mais recente ≤ N dias (`dbt source freshness`).

---

## 6. Orquestração (Airflow) — próxima etapa

> Ainda não implementada: hoje as etapas rodam em sequência pela linha de comando (ver README). O incremental por manifesto e o backfill mês a mês já existem na ingestão e nos jobs Spark; falta a DAG que os encadeia.

DAG planejada `ons_lakehouse_daily`:
```
check_new_files → ingest_bronze → spark_silver → dbt_run_gold → dbt_test → (notify)
```
- **Incremental:** manifesto com arquivos já ingeridos (nome + ETag/Last-Modified do S3).
- **Backfill:** parâmetro de período (abr/2024 → hoje) rodando mês a mês.
- **Retries** e alertas simples em falha.

---

## 7. Estrutura do repositório

```
ons-energy-lakehouse/
├── README.md
├── docs/                      # estes documentos
├── docker-compose.yml         # MinIO
├── infra/                     # Terraform: buckets e usuários do MinIO
├── .env.example
├── ingestion/                 # Python: ONS S3 → bronze
│   ├── datasets.yml           # lista de conjuntos, pastas, partição
│   └── ingest.py
├── spark/jobs/                # PySpark: bronze → silver (Delta)
├── tests/                     # pytest das transformações (Spark local)
├── dbt/                       # dbt-duckdb: silver → gold
│   ├── models/{staging,core,marts}/
│   ├── seeds/
│   └── tests/
├── evidence/                  # site: páginas em SQL + Markdown → GitHub Pages
├── airflow/dags/              # próxima etapa
├── notebooks/                 # exploração dos dados
└── .github/workflows/
    ├── ci.yml                 # ruff + pytest + dbt parse
    └── site.yml               # build e deploy do site
```

---

## 8. Cronograma (plano original)

| Semana | Entrega técnica | Post |
|---|---|---|
| 1 | — (pesquisa pronta) | #1 Pesquisa das 45 vagas |
| 2 | Repo + Docker Compose (MinIO, Spark, Airflow, Metabase) + exploração dos dados | #2 Arquitetura |
| 3 | Ingestão incremental S3 ONS → bronze + backfill | #3 Ingestão |
| 4–5 | PySpark → silver em Delta | #4 Do SQL ao Spark |
| 6 | dbt → gold (star schema + marts) | #5 Modelagem dimensional |
| 7 | Testes de qualidade | #6 Qualidade de dados |
| 8 | DAG Airflow completa | #7 Orquestração |
| 9 | CI + site no Evidence (GitHub Pages) + README final + repositório público | #8 Fechamento + insights do setor |
| Bônus | Pipeline no Databricks · custo na AWS | Bônus A e B |

---

## 9. Definição de pronto (para o currículo)

- [ ] Repositório público com README claro e diagrama.
- [ ] `docker compose up` sobe tudo e o pipeline roda de ponta a ponta.
- [ ] Backfill abr/2024 → hoje concluído; incremental diário funcionando.
- [ ] Testes de qualidade passando no CI (pytest e validação do dbt já rodam; o `dbt build` depende do MinIO e roda localmente).
- [x] Site público no Evidence (GitHub Pages), com uma página por pergunta de negócio.
- [ ] Seção **Projects** adicionada nos currículos PT/EN e no LinkedIn.

## 10. Próximos passos

1. Orquestração com Airflow: DAG `ons_lakehouse_daily` (seção 6).
2. Constrained-off solar pelo mesmo caminho do eólico (D20).
3. Reservatórios (EAR) e custo marginal (CMO) para a pergunta 3.
4. Fase 2: o mesmo pipeline no Databricks.
