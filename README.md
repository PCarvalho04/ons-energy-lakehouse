# ONS Energy Lakehouse

Lakehouse de dados do **setor elétrico brasileiro** construído com as tecnologias mais pedidas em vagas de **Engenharia de Dados Pleno** — e documentado publicamente numa série de posts no LinkedIn.

> **Status:** ingestão incremental → bronze · silver em Delta (incremental por mês) · gold com dbt + DuckDB (star schema e 4 marts, 77 testes; energia cortada validada contra o ONS) · infraestrutura em Terraform · site no Evidence publicado no GitHub Pages pelo GitHub Actions: **[pcarvalho04.github.io/ons-energy-lakehouse](https://pcarvalho04.github.io/ons-energy-lakehouse/)**
> **Autor:** Pedro Carvalho — [linkedin.com/in/pedro-carvalho-429945257](https://www.linkedin.com/in/pedro-carvalho-429945257)

## Por que este projeto existe

1. **Carreira:** fechar as lacunas técnicas entre o meu currículo atual e o que o mercado pede para Engenheiro de Dados Pleno (pesquisa com 45 vagas reais).
2. **Portfólio:** ter um projeto público, completo e de ponta a ponta no GitHub para mostrar em processos seletivos.
3. **Conteúdo:** transformar cada etapa do projeto num post do LinkedIn, mantendo presença constante enquanto aprendo.

O tema (energia) foi escolhido por ser **atual, técnico e neutro** — sem conflito político — e porque a fonte (ONS) já publica os dados em **Parquet num bucket S3 público da AWS**, que conversa direto com a minha experiência.

## Documentos

| Arquivo | Conteúdo |
|---|---|
| [docs/02-pesquisa-mercado.md](docs/02-pesquisa-mercado.md) | Pesquisa das 45 vagas pleno: metodologia, tecnologias mais pedidas e lacunas |
| [docs/03-projeto.md](docs/03-projeto.md) | Especificação técnica: fonte de dados, arquitetura, modelo, qualidade, orquestração, estrutura do repo |
| [docs/05-preparacao-e-handoff.md](docs/05-preparacao-e-handoff.md) | Checklist antes de codar, ambiente Linux, criação do repositório e pendências |
| [docs/06-dicionario-dados.md](docs/06-dicionario-dados.md) | Dicionário dos 6 conjuntos do ONS: pastas, grão, chaves, colunas, unidades e ligações entre conjuntos |
| [docs/07-decisoes.md](docs/07-decisoes.md) | Registro de decisões: MVP, backfill, grão do curtailment, chaves, padronização, ingestão, silver incremental, duplicidade, infraestrutura como código, permissões, energia cortada oficial e o site no Evidence |

## Como rodar

```bash
cp .env.example .env          # troque as senhas (MinIO e usuários do pipeline)
docker compose up -d          # sobe o MinIO
./infra/terraform.sh init     # Terraform pela imagem Docker oficial (nada a instalar)
./infra/terraform.sh apply    # buckets bronze (versionado) e silver + usuários do pipeline com permissão mínima
uv run python infra/testar_permissoes.py    # confere, no MinIO real, o que cada usuário pode fazer
uv sync                       # dependências Python (precisa de Java 17 para o Spark)

uv run python ingestion/ingest.py           # ONS → bronze (só o que é novo ou mudou)
uv run python spark/jobs/silver_carga.py    # bronze → silver (Delta); arquivo anual pequeno, reescreve inteiro
uv run python spark/jobs/silver_geracao.py       # incremental: só os meses novos ou alterados (D13, D17)
uv run python spark/jobs/silver_coff_eolica.py   # idem; --dry-run lista o que faria, --full recria a tabela
uv run python spark/jobs/silver_coff_eolica_agregado.py   # apuração oficial: energia cortada e motivo (D20)

cd dbt && uv run --env-file ../.env dbt build && cd ..   # silver → gold (DuckDB) + 77 testes
uv run python evidence/exportar_marts.py   # marts da gold → evidence/dados/*.parquet (D21)

cd evidence && npm ci && npm run sources && npm run dev   # site local (Node 18+); npm run build gera o estático
# publicação: push em main com mudanças em evidence/ → .github/workflows/site.yml faz o build e publica no GitHub Pages
cd ..

uv run pytest                               # testes das transformações (Spark local, sem MinIO)
```

Console do MinIO: http://localhost:9001 (usuário e senha do `.env`).

## Visão rápida da arquitetura

```
S3 público do ONS (Parquet)
   │  Python — ingestão incremental
   ▼
BRONZE  (MinIO/S3 — dado bruto)
   │  PySpark
   ▼
SILVER  (Delta Lake — limpo e padronizado)
   │  dbt + testes de qualidade
   ▼
GOLD    (star schema) ──► Evidence (site público no GitHub Pages)

Airflow orquestra · Docker Compose sobe tudo · GitHub Actions faz CI
```

## Stack

Python · SQL · PySpark · Delta Lake · dbt (DuckDB) · Airflow · MinIO/AWS S3 · Terraform · Docker Compose · GitHub Actions · Evidence

Fase 2 (bônus): mesmo pipeline no **Databricks**.
