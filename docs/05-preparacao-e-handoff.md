# 05 — Preparação antes de codar (handoff da sessão de 30/09/2026)

Resumo da conversa de planejamento para continuar em outra máquina (notebook **Pop!_OS**).
Leia junto com os documentos 02 e 03.

---

## 1. Onde estamos

- **Planejamento concluído:** pesquisa de mercado (02) e especificação técnica (03).
- **Semana 1 do cronograma:** pesquisa pronta; falta publicar o post #1.
- **Agora:** criando o repositório `ons-energy-lakehouse` no GitHub. Nenhum código escrito ainda.
- **Máquina de desenvolvimento:** notebook com **Pop!_OS (Linux)**. RAM/disco ainda não informados (rodar `free -h` e `df -h ~`).

---

## 2. Decisão: rodar o projeto no Linux

**Por que o Pop!_OS é melhor que o Windows para este projeto:**
- Docker nativo, sem VM do WSL2 (economiza ~1–3 GB de RAM).
- I/O de disco mais rápido (Spark/dbt leem muitos Parquet).
- Sem Docker Desktop nem `.wslconfig`.
- Mesmo ambiente de produção (Airflow/Spark rodam em Linux).

**O Linux não reduz o peso dos serviços em si. Estimativa de RAM:**

| Serviço | RAM aprox. |
|---|---|
| Airflow (webserver + scheduler + Postgres) | 1,5–2 GB |
| Spark (modo local, 1 container) | 1–2 GB |
| MinIO | 0,2 GB |
| Metabase | 0,8–1 GB |
| Sistema + navegador + VS Code | 3–4 GB |
| **Tudo ligado** | **~7–9 GB** |

8 GB → dá, mas sem subir tudo junto · 16 GB → confortável.

**Estratégia para deixar leve (vale sempre):**
1. **Spark em modo local** (`local[*]`), sem cluster master/worker.
2. **Airflow enxuto:** `LocalExecutor` ou `airflow standalone`; sem Redis/Celery/Flower.
3. **Subir serviços por fase** com `profiles` no docker-compose: semanas 3–5 só MinIO + Spark; Airflow na semana 8; Metabase no fechamento.
4. **Backfill mês a mês**, nunca tudo de uma vez.
5. **dbt-duckdb** roda in-process (sem servidor).

**Opção híbrida (se a RAM do notebook for pouca):** notebook Linux como servidor (Docker/Spark/Airflow) e o Windows como estação via **VS Code Remote-SSH**, acessando as UIs pelo IP da rede local.

---

## 3. Checklist antes de codar

### Bloco 1 — Máquina pronta (Pop!_OS)
- [ ] Conferir RAM e disco (`free -h`, `df -h ~`) — ideal 16 GB e 30 GB livres.
- [ ] Instalar Docker Engine + plugin compose; adicionar usuário ao grupo `docker`; testar `docker run hello-world`.
- [ ] Python 3.11 + `uv` (ou `venv`).
- [ ] Java 17 (`openjdk-17-jdk`) — o PySpark precisa; testar `java -version`.
- [ ] AWS CLI (para listar o bucket público do ONS com `--no-sign-request`).
- [ ] Git configurado (nome, e-mail) + chave SSH no GitHub.
- [ ] VS Code com extensões: Python, Docker, Jupyter, dbt Power User.

### Bloco 2 — Repositório vazio no ar
- [ ] Criar `ons-energy-lakehouse` no GitHub (ver seção 4).
- [ ] Estrutura de pastas com `.gitkeep`: `ingestion/`, `spark/jobs/`, `dbt/`, `airflow/dags/`, `notebooks/`, `docs/`.
- [ ] Copiar `README.md` e `docs/`.
- [ ] Criar `.gitignore` (seção 5), `.env.example` e `LICENSE` (MIT).
- [ ] Primeiro commit + push; fixar (Pin) o repositório no perfil.

### Bloco 3 — Conhecer os dados (o mais importante)
- [ ] Abrir no portal dados.ons.org.br a página de cada um dos 6 conjuntos.
- [ ] Anotar por conjunto: URL, padrão do nome do arquivo, partição (mensal/anual), início da série (cobre 2023?).
- [ ] `aws s3 ls s3://ons-aws-prod-opendata/dataset/ --no-sign-request` para confirmar nomes reais das pastas.
- [ ] Baixar 1 arquivo de cada conjunto (set/2026), anotar tamanho em MB → estimar volume do backfill.
- [ ] Explorar em notebook (pandas/DuckDB) e escrever `docs/06-dicionario-dados.md`: colunas, tipos, exemplos, **fuso horário**, **unidades** (MWmed, MWh, %, R$/MWh), chaves candidatas, nulos, códigos de subsistema.
- [ ] Verificar se as chaves se conectam entre conjuntos (id de usina geração × constrained-off; nomes de subsistema iguais?).
- [ ] Anotar surpresas (material para os posts #3 e #4).

### Bloco 4 — Fechar decisões
- [ ] Definir **MVP** com 2–3 conjuntos (sugestão: geração + curtailment + carga); EAR e CMO depois.
- [ ] Definir recorte do backfill (2023 inteiro ou começar por 2025–2026, conforme volume).
- [ ] Ajustar o modelo gold do `03-projeto.md` ao que os dados realmente têm.
- [ ] Escolher setup do Airflow (compose oficial com LocalExecutor ou standalone).
- [ ] Criar `docs/07-decisoes.md` (log "escolhi X porque Y" — útil em entrevista).

### Bloco 5 — Post #1 (em paralelo)
- [ ] Gráfico de barras com os dados do `02-pesquisa-mercado.md`.
- [ ] Escrever o post (gancho → dados → lição) e anunciar a série.
- [ ] Publicar e registrar métricas.

### Pronto para codar quando
- [ ] Docker, Java e Python funcionando no Pop!_OS.
- [ ] Repositório público com estrutura e docs.
- [ ] Dicionário de dados do MVP escrito.
- [ ] Escopo do MVP e recorte do backfill definidos.
- [ ] Post #1 publicado.

**Primeira tarefa de código:** `docker-compose.yml` com MinIO primeiro; os demais serviços entram um a um.

---

## 4. Criação do repositório no GitHub

| Campo | Valor |
|---|---|
| Owner | Conta pessoal |
| Repository name | `ons-energy-lakehouse` |
| Visibility | **Public** |
| Add a README | Não marcar (já existe localmente) |
| Add .gitignore | Não marcar (usar o da seção 5) |
| License | Nenhuma no formulário; criar `LICENSE` MIT localmente (evita `git pull` antes do primeiro push) |

**Description (EN — recomendada):**
```
End-to-end data lakehouse with Brazilian power grid open data (ONS): PySpark, Delta Lake, dbt, Airflow, MinIO and Metabase on Docker. Medallion architecture (bronze/silver/gold), star schema and data quality tests.
```

**Description (PT — alternativa):**
```
Lakehouse de ponta a ponta com dados abertos do setor elétrico brasileiro (ONS): PySpark, Delta Lake, dbt, Airflow, MinIO e Metabase em Docker. Arquitetura medalhão, star schema e testes de qualidade.
```

**Topics:**
```
data-engineering lakehouse pyspark delta-lake dbt airflow duckdb minio metabase docker medallion-architecture etl energy brazil open-data
```

**Primeiro push:**
```bash
mkdir -p ~/projetos && cd ~/projetos
# copiar a pasta com README.md e docs/ para cá como ons-energy-lakehouse
cd ons-energy-lakehouse

git init -b main
git add .
git commit -m "docs: planejamento inicial do projeto"
git remote add origin git@github.com:SEU_USUARIO/ons-energy-lakehouse.git
git push -u origin main
```

---

## 5. `.gitignore` sugerido

```gitignore
# Python
__pycache__/
*.py[cod]
.venv/
venv/
.ipynb_checkpoints/

# Ambiente / segredos
.env

# Dados (nunca versionar)
data/
*.parquet
*.csv
*.xlsx
*.duckdb
*.duckdb.wal

# Spark / Delta
spark-warehouse/
metastore_db/
derby.log
_delta_log/

# dbt
dbt/target/
dbt/dbt_packages/
dbt/logs/

# Airflow
airflow/logs/
airflow/airflow.db

# IDE / SO
.vscode/
.idea/
.DS_Store
```

---

## 6. Para retomar com o Claude no outro notebook

Abrir o Claude Code na pasta do repositório e pedir:

> Leia `README.md` e os documentos em `docs/`. Estou no notebook Pop!_OS com X GB de RAM. Vamos continuar pelo Bloco [N] do `05-preparacao-e-handoff.md`.

Próximas ofertas em aberto da sessão anterior:
- Criar `.gitignore`, `LICENSE` (MIT) e estrutura de pastas com `.gitkeep`.
- Script que lista o bucket do ONS e baixa 1 amostra de cada conjunto (Bloco 3).
- Decidir se roda tudo no notebook ou no modo híbrido, após informar a RAM.
