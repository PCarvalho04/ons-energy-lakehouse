# 07 — Registro de decisões

Formato: **o que foi decidido, o que mais foi considerado e por quê.** Decisões novas entram no fim; decisões revistas são marcadas como substituídas, não apagadas.

As decisões de stack (MinIO, PySpark, Delta, dbt-duckdb, Airflow; o Metabase foi substituído pelo Evidence no D18) estão na seção 3 do [`03-projeto.md`](03-projeto.md). Este registro começa nas decisões tomadas depois de conhecer os dados ([`06-dicionario-dados.md`](06-dicionario-dados.md)).

---

## D1 — Escopo do MVP: geração, constrained-off eólico e carga

**Data:** 06/10/2026

**Decisão:** a primeira versão do pipeline de ponta a ponta (bronze → silver → gold → dashboard) cobre três conjuntos: geração por usina, constrained-off eólico e carga diária. Constrained-off solar, EAR e CMO entram numa segunda fase.

**Alternativas consideradas**
- Geração + constrained-off eólico + solar: foco total em renováveis, sem demanda.
- Os 6 conjuntos de uma vez: cobre todas as perguntas, mas atrasa o primeiro resultado.

**Por quê**
- Os três respondem a três das quatro perguntas de negócio: matriz energética, curtailment e demanda.
- Cobrem os três grãos de tempo do projeto (hora, meia-hora e dia) e o caso mais difícil de ligação (usina × conjunto). Se o pipeline funcionar para eles, os outros três reaproveitam o mesmo código.
- O constrained-off solar tem o mesmo layout do eólico: entra quase de graça depois.

---

## D2 — Recorte do backfill: abril de 2024 em diante

**Data:** 06/10/2026

**Decisão:** o histórico começa em **abr/2024** para todos os conjuntos, seguido de carga incremental.

**Alternativas consideradas**
- 2023 em diante (~808 MiB): mais histórico, mas o constrained-off solar só existe a partir de abr/2024.
- Só 2025–2026: mais leve, mas descarta histórico que cabe sem problema.

**Por quê**
- Todos os conjuntos ficam com a **mesma janela**, então as comparações entre fontes (ex.: curtailment eólico × solar) são justas desde o primeiro dia.
- Volume menor: ~485 MiB para o MVP (geração ~131 MiB, constrained-off eólico ~353 MiB, carga < 1 MiB); ~617 MiB com os 6 conjuntos.

**Consequências**
- A pergunta de negócio 1 passa a ser "como a matriz mudou **desde abr/2024**" (atualizado no `03-projeto.md`).
- Conjuntos anuais (carga, EAR, CMO): o arquivo de 2024 é ingerido inteiro na bronze e filtrado a partir de 01/04/2024 na silver.
- `BACKFILL_START=2024-04` no `.env.example`.

---

## D3 — Grão do curtailment: usina × meia-hora no fato, conjunto × hora no mart

**Data:** 06/10/2026

**Decisão:** `fct_curtailment` fica no grão da fonte (**usina × meia-hora**). A agregação para **conjunto × hora** acontece só no mart que cruza curtailment com geração.

**Alternativa considerada:** gravar o fato já em conjunto × hora. É mais simples e já no grão da geração, mas perde o detalhe por usina.

**Por quê**
- Agregar depois é sempre possível; desagregar não.
- Mantém a regra "o fato guarda o grão mais fino disponível" da modelagem dimensional.

**Consequências**
- `dim_usina` precisa da hierarquia **usina → conjunto**.
- A regra de agregação fica num lugar só (o mart): energia (MWh) = soma de MWmed × 0,5 por meia-hora; potência média (MWmed) por hora = média das duas meias-horas.

---

## D4 — Chave de ligação entre geração e constrained-off

**Data:** 06/10/2026

**Decisão:** ligar por `coalesce(id_ons_conjuntousina, id_ons)` do constrained-off com `id_ons` da geração.

**Alternativas testadas:** `id_ons` direto (~1% de match), `ceg` (~1%), `id_ons_conjuntousina` sozinho (98–99%, perde as usinas fora de conjunto).

**Por quê:** a geração publica eólicas e solares Tipo II-C por conjunto, enquanto o constrained-off detalha cada usina. Usinas Tipo I e II-B não estão em conjunto e ligam pelo próprio id. Com o `coalesce`: 152 de 154 na eólica e 84 de 84 na solar.

---

## D5 — Padronização de códigos e tipos na silver

**Data:** 06/10/2026

**Decisão**
- `trim` em todos os códigos (`id_subsistema`, `id_estado`, ids de usina).
- Cast: `ear_data` → DATE, `val_cmo` → DOUBLE, `din_instante` da carga → DATE.
- Nomes de subsistema e de modalidade vêm de dimensões próprias, não das fontes.

**Por quê:** no EAR, `N` e `S` vêm com espaço no fim, o que faria Norte e Sul sumirem de qualquer join sem erro. Os nomes variam entre fontes (`NORTE` × `Norte`, `TIPO I` × `Tipo I`). Números como texto ordenam errado (`max(val_cmo)` em texto devolve `999.81`; o real é 7.854,60).

---

## D6 — Nulos com significado continuam nulos

**Data:** 06/10/2026

**Decisão:** a silver **não** converte nulos para zero em `val_geracao` (sem medição) nem em `val_geracaoreferenciafinal` (só existe em restrição externa).

**Por quê:** nos dois casos, nulo significa algo diferente de zero ("sem medição" e "não se aplica"). Trocar por zero distorceria médias e a energia cortada. Quem precisar de zero aplica `coalesce` explicitamente no mart, com o motivo documentado.

---

## D7 — Premissa de fuso horário: horário de Brasília

**Data:** 06/10/2026

**Decisão:** tratar todos os instantes como horário de Brasília (UTC−3), sem conversão, e gravar na silver como `TIMESTAMP` sem fuso.

**Por quê:** nenhum dicionário oficial informa o fuso, e o Brasil não tem horário de verão desde 2019, então não há horas duplicadas ou faltando no período do projeto (confirmado: 24 horas ou 48 meias-horas por dia em todos os conjuntos).

**Status:** premissa. Revisar se o ONS documentar outro fuso (pendência no `06`).

---

## D8 — Ingestão incremental por ETag, não só por nome

**Data:** 06/10/2026

**Decisão:** o manifesto da ingestão guarda nome do arquivo + ETag (e Last-Modified). Um arquivo é baixado de novo quando a ETag muda.

**Por quê:** os arquivos do período corrente (o anual de 2026, o mensal do mês aberto) são reescritos todo dia com o mesmo nome. Comparar só o nome perderia as atualizações.

---

## D9 — Imagem do MinIO: `pgsty/minio` (comunidade)

**Data:** 26/10/2026

**Decisão:** o storage local continua sendo o MinIO, mas com a imagem da comunidade `pgsty/minio` (e `pgsty/mc` para criar os buckets), com a versão fixada no `docker-compose.yml`.

**Contexto:** o MinIO parou de publicar imagens em out/2025, e `minio/minio` e `minio/mc` saíram do Docker Hub em set/2026. A cópia no quay.io está congelada e exige login.

**Alternativas consideradas**
- SeaweedFS ou Garage: projetos ativos e compatíveis com S3, mas exigiriam revisar a arquitetura e os docs.
- AWS S3 direto: real, mas quebra a premissa de custo zero e de rodar tudo localmente.

**Por quê:** é só trocar o nome da imagem, então o resto da arquitetura (API S3, console, `mc`) não muda e o cronograma não atrasa. O código só conversa com a API S3 (boto3, s3a, DuckDB), então trocar de storage depois custa pouco.

**Plano B:** se a `pgsty/minio` parar de ser mantida, migrar para o SeaweedFS.

---

## D10 — Spark com sessão em UTC para ler os instantes do ONS

**Data:** 26/10/2026

**Decisão:** os jobs Spark rodam com `spark.sql.session.timeZone = UTC`. Os instantes continuam sendo tratados como horário de Brasília (D7). Esta decisão só garante que o Spark não converta o valor gravado.

**Contexto:** o ONS grava `din_instante` como **INT96**, um tipo legado do Parquet que o Spark interpreta como um instante em UTC. Na primeira versão da silver da carga, a sessão estava em `America/Sao_Paulo`: `2026-01-01 00:00` virou `2025-12-31 21:00`, e `to_date` devolveu o dia anterior. **Todas as datas ficaram deslocadas em −1 dia, sem erro.** A única pista foi a silver terminar em 22/10 enquanto a bronze ia até 23/10. O DuckDB, usado na exploração, lê INT96 sem aplicar fuso, por isso o problema não apareceu no notebook.

**Alternativa considerada:** `spark.sql.parquet.int96TimestampConversion`. Foi descartada porque serve para arquivos escritos pelo Impala e esconderia a regra numa opção pouco conhecida.

**Consequência:** teste na silver comparando a última data da silver com a da bronze. Quando chegar o dbt, entra um teste de frescor por fonte.

---

## D11 — Geração: dois layouts na fonte, e o zero antigo pode ser "sem medição"

**Data:** 26/10/2026

**Contexto:** o arquivo de geração mudou de layout em mai/2026, e a amostra de set/2026 usada no `06` não mostrava isso.

| | até abr/2026 (`texto`) | desde mai/2026 (`double`) |
|---|---|---|
| Tipo de `val_geracao` | texto: `'52.92000000'`, `'0E-8'`, `''` | DOUBLE |
| "Sem medição" | **zero** (`'0E-8'`) | **nulo** (11,8% das linhas) |
| Valores negativos | nenhum | 33 |

A comparação abr × mai/2026 por modalidade confirma: TIPO III tinha 100% de zeros em abril e tem 94% de nulos em maio; TIPO II-C, 65% de zeros contra 88% de nulos.

**Decisão**
- A silver lê cada layout à parte (o tipo vem do rodapé do Parquet) e converte o texto para DOUBLE, com `''` virando nulo.
- O histórico **não** é corrigido: não há como separar um zero real de um "sem medição" antigo.
- A coluna `_layout_fonte` (`texto` ou `double`) acompanha cada linha. Marts que dependem de "sem medição" (completude, médias por usina Tipo II-B, II-C e III) precisam filtrar ou avisar.

**Alternativa considerada:** transformar em nulo os zeros antigos das modalidades II-B, II-C e III. Descartada porque também apagaria zeros reais, como os de uma solar à noite.

---

## D12 — Chave da geração com `id_ons`, e chave repetida falha em vez de deduplicar

**Data:** 26/10/2026

**Contexto:** a chave `(din_instante, id_estado, nom_usina)` do `06` veio da amostra de set/2026. No histórico, 24 usinas dividem o nome com outra no mesmo estado: complexos híbridos eólica + solar (Serra do Mato/CE, São Basílio/PI, Babilônia/BA, Tacaratu/PE…), hidrelétrica e térmica (Paranapanema/SP, Rondon II/RO) e conjuntos que apareceram com dois `id_ons` em 03/01/2025. A primeira versão da silver usava `dropDuplicates` nessa chave e **apagou 63.264 linhas de usinas reais sem nenhum erro**, escolhendo ao acaso qual das duas ficava.

**Decisão**
- Chave da geração: `(din_instante, id_estado, nom_usina, id_ons)`. Com ela, não há nenhuma repetição em 15,6 milhões de linhas.
- Os jobs da silver **não** usam `dropDuplicates(chave)`. A função `garantir_chave_unica` faz o job falhar se a chave se repetir, mostrando exemplos. Se um dia vierem cópias idênticas, a remoção é decidida e documentada nesse momento.

**Por quê:** deduplicar é escolher uma linha e descartar a outra. Se as linhas não são iguais, essa escolha precisa ser de quem conhece o dado, e não de uma função que decide em silêncio.

**Consequência:** a silver da geração bate linha a linha com a bronze (15.602.483).

---

## D13 — Silver incremental por mês, com `replaceWhere` e a ETag na própria tabela

**Data:** 05/12/2026

**Contexto:** a silver da carga e da geração é reescrita inteira a cada execução. Com o constrained-off eólico (46 milhões de linhas, 31 arquivos mensais), isso deixa de ser razoável, e o ONS reescreve meses já publicados (D8).

**Decisão** (começando pelo constrained-off eólico)
- Cada arquivo da bronze é **um mês inteiro**, então o mês é a unidade de reprocessamento. O job grava cada mês com `mode("overwrite")` + `replaceWhere "ano = X AND mes = Y"`.
- **O que já foi processado fica na própria silver**, nas colunas `_source_file` e `_source_etag`. O job compara com o manifesto da ingestão e processa só os meses novos ou com ETag diferente.
- **Um commit por mês.** Se o job cair no meio, os meses gravados não são refeitos.
- `--full` reprocessa tudo; `--dry-run` lista o que faria.

**Alternativas consideradas**
- **MERGE por chave:** serve quando chegam linhas avulsas (CDC). Aqui a fonte entrega o mês inteiro. O `replaceWhere` substitui a partição sem join e já remove linhas que a fonte apagou, o que o MERGE só faria com `WHEN NOT MATCHED BY SOURCE`.
- **Arquivo de estado separado** (como o manifesto da ingestão): pode divergir da tabela se o job cair entre gravar o dado e gravar o estado. Com a ETag dentro da tabela, o estado e o dado são gravados no mesmo commit.
- **Todos os meses num commit só:** é atômico, mas exige processar 46 milhões de linhas de uma vez numa máquina com pouca RAM, e uma falha perde tudo.

**Proteção:** se um arquivo trouxer linha de outro mês, o Delta recusa a escrita (`DELTA_REPLACE_WHERE_MISMATCH`) em vez de apagar a partição errada.

**Resultado:** o primeiro backfill parou em 2024-09 (D14). A segunda execução pulou os 5 meses já gravados e continuou de 2024-09.

---

## D14 — Duplicidade: cópia idêntica sai, conflito vai para quarentena

**Data:** 05/12/2026

**Contexto:** a chave `(din_instante, id_ons)` do constrained-off eólico veio da amostra de set/2026 (`06`). No histórico, `garantir_chave_unica` (D12) parou o job em 2024-09. A investigação encontrou **772 linhas** em chaves repetidas, de 46,2 milhões:

| Caso | Linhas | Onde |
|---|---|---|
| Cópias 100% idênticas | 770 (385 pares) | Dias inteiros repetidos: Serra do Assuruá 8, 20 e 24 (BA, 2024-09), Ventos de Santo Antônio 06 (BA, 2025-04), Caetité F (BA, 2024-10) |
| Mesma chave, valores diferentes | 2 | RNST4 (Cajuína B12), 27/04/2025 09:30: geração verificada 12,622 × 9,536 MWmed |

**Decisão** (função `separar_por_chave` no `common.py`)
1. **Linhas 100% iguais:** fica uma. `dropDuplicates()` **sem argumentos** compara a linha inteira e não perde informação. O que o D12 proíbe é `dropDuplicates(chave)`, que escolhe entre linhas diferentes.
2. **Mesma chave com conteúdo diferente:** todas as versões vão para `silver/coff_eolica_quarentena`, com a coluna `_motivo`. Nenhuma entra na silver, porque escolher uma seria inventar dado.
3. **Limite:** se a quarentena passar de **0,1% das linhas do mês**, o job falha. Isso indicaria uma mudança estrutural na fonte, que precisa de investigação.

**Consequências**
- RNST4 fica com **46** meias-horas em 27/04/2025 na silver. A fonte tem 48 linhas nesse dia, mas com 09:30 duas vezes e **sem 14:00**. Hipótese (não confirmada): uma das versões de 09:30 é a medição das 14:00 com o horário errado. Escolher qualquer uma das duas poria um valor possivelmente errado na silver. O teste de completude da gold precisa considerar a quarentena.
- O job registra, por mês, quantas cópias removeu e quantas linhas foram para a quarentena.
- A geração e a carga continuam com `garantir_chave_unica`, porque não têm repetição.

---

## D15 — Buckets criados pelo Terraform, rodando pela imagem Docker oficial

**Data:** 06/12/2026

**Contexto:** os buckets eram criados pelo serviço `minio-init` do `docker-compose.yml`, um script com comandos `mc`. Funciona, mas é imperativo e não detecta quando alguém muda algo à mão.

**Decisão**
- A infraestrutura do MinIO fica em `infra/terraform/`: bucket `bronze` com versionamento e bucket `silver` sem versionamento (o histórico da silver está no `_delta_log`). Provider da comunidade `aminueza/minio`, travado em `~> 3.48`.
- O Terraform roda pela imagem oficial `hashicorp/terraform:1.17.3`, via `./infra/terraform.sh`. Não precisa instalar nada, e a versão fica fixa para todos.
- Credenciais entram como `TF_VAR_*` lidas do `.env`. Nenhum segredo fica em arquivo `.tf`.
- O `minio-init` saiu do compose. Os buckets têm **um dono só**, e dois mecanismos criando o mesmo recurso seria convite a divergência.
- **State local** (`terraform.tfstate`, fora do Git). O lock dos providers (`.terraform.lock.hcl`) é versionado.

**Migração dos buckets existentes:** blocos `import` trouxeram os 3 recursos para o state (`Plan: 3 to import, 0 to add, 0 to change, 0 to destroy`). Depois, os blocos foram **removidos**: num ambiente novo, `import` de recurso que não existe falha. O teste num MinIO descartável confirmou: sem os blocos, `apply` cria os 3 recursos e um segundo `plan` não mostra mudanças.

**Drift testado:** com o versionamento da bronze suspenso à mão, o `plan` mostrou `status = "Suspended" -> "Enabled"`, e o `apply` corrigiu in-place.

**Alternativas consideradas**
- **Manter o `minio-init`:** mais simples, mas não detecta drift e não pratica IaC, que é pedido em vaga.
- **OpenTofu:** fork open source do Terraform, compatível com este código. Terraform foi escolhido por ser o nome que aparece nas vagas.
- **State remoto no próprio MinIO** (backend `s3`): é o padrão em equipe (na AWS, S3 com `use_lockfile`), mas cria a dependência circular de guardar o state no storage que o Terraform gerencia. Para um projeto de uma pessoa, local basta.

---

## D16 — Um usuário por etapa do pipeline, com permissão mínima

**Data:** 06/12/2026

**Contexto:** a ingestão e os jobs Spark usavam o administrador do MinIO. Um bug na silver poderia apagar a bronze, e uma credencial vazada daria acesso a tudo.

**Decisão** (`infra/terraform/iam.tf`)

| Usuário | Bronze | Silver | Usado por |
|---|---|---|---|
| `ons-ingestao` | listar, ler, gravar (**sem apagar**) | nenhum acesso | `ingestion/ingest.py` |
| `ons-transformacao` | listar, ler | listar, ler, gravar, apagar | `spark/jobs/*` |
| administrador | tudo | tudo | Terraform e servidor MinIO |

- **A ingestão não consegue destruir histórico.** Com o versionamento da bronze ligado (D15), sobrescrever cria uma versão nova e guarda a anterior, e a política não dá `DeleteObject`.
- **O Spark nunca altera o dado bruto.** Na silver, ele pode apagar, porque o Delta reescreve arquivos e o `VACUUM` remove os antigos.
- As senhas ficam no `.env` (`INGESTAO_*`, `TRANSFORMACAO_*`) e entram no Terraform como `TF_VAR_*`. O código lê a credencial da sua etapa e nunca a do administrador.
- `ListBucket` na bronze também para a ingestão: sem ele, ler um manifesto que ainda não existe devolve `AccessDenied` em vez de `NoSuchKey`, e a primeira execução quebraria.

**Verificação:** `infra/testar_permissoes.py` tenta cada operação com cada usuário contra o MinIO real e compara com a matriz acima. Ele também confirma que sobrescrever na bronze guarda a versão anterior. Primeira execução: 19 de 19 conforme a política. Depois, o pipeline inteiro rodou com os usuários novos: a ingestão copiou 44 MB (nov e dez/2026 novos, out/2026 reescrito) e a silver incremental (D13) processou só os 3 meses que mudaram.

**Fora das políticas:** experimentos locais fora do repositório usam o administrador de forma explícita, porque escrevem num bucket que o Terraform não gerencia. A leitura da silver pelo dbt, pelo notebook `02-silver` e pelo site usa o usuário só de leitura (`ons-leitura`).

**Na AWS:** o equivalente são **IAM roles** em vez de usuários com chave: a Lambda de ingestão e o job Glue assumem cada um a sua role, com credenciais temporárias, e não existe senha para vazar.

**Alternativa considerada:** um único usuário "pipeline" para as duas etapas. É mais simples, mas deixaria a ingestão alterar a silver e o Spark alterar a bronze, que é justamente o que se quer impedir.

---

## D17 — Geração também incremental e com a política de duplicidade

**Data:** 06/12/2026

**Contexto:** com os dados de nov/2026, a silver da geração parou em `garantir_chave_unica` (D12). A térmica SANTA CRUZ (RJ, `RJUSSC`) aparece duplicada em todas as horas de nov e dez/2026: 816 pares, todos 100% idênticos. Como a silver da geração era reescrita inteira, nenhum mês novo entrava enquanto o problema existisse.

**Decisão**
- A lógica do D13 (incremental por mês, ETag na tabela) e do D14 (cópia idêntica sai, conflito vai para quarentena, falha acima de 0,1% do mês) saiu do job do constrained-off e virou o executor `silver_mensal` no `common.py`. Os jobs da geração e do constrained-off agora só definem a transformação.
- A tabela da geração foi recriada uma vez com `--full`, para ganhar a coluna `_source_etag`. Sem ela, o job recusa rodar incremental e pede `--full`, em vez de reprocessar tudo em silêncio.
- A carga continua reescrita inteira com `garantir_chave_unica`: é um arquivo anual pequeno (~4 mil linhas).

**Resultado**
- 33 meses, 16.287.035 linhas na silver. A soma da bronze é 16.287.851; a diferença de **816 são as cópias da SANTA CRUZ** (720 em nov, 96 em dez). Nenhuma linha em quarentena.
- A segunda execução não processou nenhum mês.
- A chave `(din_instante, id_estado, nom_usina, id_ons)` continua única para tudo o que não é cópia exata.

**Por que não só remover as cópias e manter a reescrita total:** resolveria o caso, mas cada execução continuaria reprocessando 16 milhões de linhas para incorporar alguns arquivos novos por dia.

---

## D18 — Evidence no lugar do Metabase, publicado no GitHub Pages

**Data:** 06/12/2026

**Contexto:** o Metabase estava no plano para os dashboards. Ele roda só localmente: quem visita o repositório não vê o painel, só prints nos posts.

**Decisão**
- O painel é feito no **Evidence**: páginas em Markdown com consultas SQL, compiladas num **site estático** e publicadas no **GitHub Pages** (gratuito para repositório público).
- Uma página por pergunta de negócio: matriz energética, energia renovável cortada (curtailment) e consumo.
- O Evidence lê a gold do **DuckDB** gerado pelo dbt. Como o GitHub não enxerga o MinIO local, os marts (agregados, poucos MB) são exportados para o repositório e o GitHub Actions faz o build e a publicação.

**Por quê**
- **Link público:** recrutador e leitor do LinkedIn abrem o painel no navegador, sem rodar nada.
- **Painel como código:** cada gráfico é SQL versionado, revisado em pull request, como o resto do pipeline.
- **Custo zero e menos peso local:** o Metabase consumiria ~1 GB de RAM numa máquina que já está no limite.

**Alternativas consideradas**
- **Metabase:** familiar e rápido, mas sem link público grátis, e não acrescenta habilidade nova.
- **Observable Framework:** também gera site estático no GitHub Pages, mas exige JavaScript nas páginas.
- **Streamlit:** link grátis no Community Cloud, mas o app "dorme" sem uso e precisa de servidor.
- **Frontend próprio (React):** mais trabalho, e frontend não é o foco do projeto.

**Consequência:** atualizar o site é rodar o pipeline, exportar os marts e dar push. Automatizar tudo no GitHub Actions (a fonte é pública) fica para depois.

---

## D19 — Gold com dbt Core + DuckDB: fatos como views, dimensão de usina tipo 1

**Data:** 06/12/2026

**Ferramenta:** dbt Core 1.12 com o adaptador `dbt-duckdb`. O dbt v2 (lançado em 14/09/2026) traz um DuckDB embutido que **não carrega extensões**, e a gold depende de `httpfs` e `delta` para ler a silver no MinIO. Migrar para a v2 fica para quando isso for suportado.

**Onde a gold mora:** no arquivo `dbt/ons_gold.duckdb` (fora do Git). O dbt lê a silver com o usuário `ons-leitura`, que só lê a silver (D16).

**Camadas**

| Schema | O que tem | Materialização |
|---|---|---|
| `staging` | Uma view por tabela da silver, com nomes padronizados e a chave `usina_id` | view |
| `core` | `dim_data`, `dim_subsistema`, `dim_fonte`, `dim_usina` | tabela (pequenas) |
| `core` | `fct_geracao_horaria`, `fct_coff_eolica_semihoraria`, `fct_carga_diaria` | **view** sobre a silver |
| `marts` | `mart_matriz_mensal`, `mart_curtailment_mensal`, `mart_demanda_diaria` | tabela, lida pelo Evidence |

**Fatos como views:** na primeira versão, os fatos eram tabelas e copiavam 64 milhões de linhas que já estão na silver: o arquivo da gold ficou com **2.083 MiB** e o build levou ~61 s. Com os fatos como views sobre o Delta: **2,5 MiB** e **32 s**, com os mesmos testes. A silver continua sendo a única cópia do dado detalhado; a gold guarda o modelo e as respostas.

**Chave da usina:** `usina_id = coalesce(id_ons, 'PQU:' || estado || ':' || nome)`. O `id_ons` é estável (nunca repete no mesmo instante); o nome não (mudou em 565 usinas). As 117 "Pequenas Usinas" sem `id_ons` são agregados por estado, identificados por estado + nome. Algumas ganharam `id_ons` depois e aparecem com duas chaves; para a matriz por fonte isso não muda nada.

**Dimensão de usina tipo 1, sem SCD 2:** 5 usinas mudaram de subsistema e 1 de estado no período. Como a fonte repete subsistema, estado e combustível em **cada linha**, o fato guarda os valores da hora da medição, e o histórico fica correto sem versionar a dimensão. A `dim_usina` guarda só os atributos mais recentes. O SCD 2 (lab 4) seria necessário se o fato não trouxesse esses atributos.

**Fontes:** `seeds/fontes.csv` classifica os 12 combustíveis do ONS em fonte, grupo e renovável. "Resíduos Industriais" conta como não renovável, por cautela. O teste de relacionamento do fato com a `dim_fonte` falha se o ONS publicar um combustível novo.

**Curtailment provisório** (*substituído pelo D20*): o mart mostra a **frequência** de restrição (% das meias-horas) e a geração verificada, mas **não a energia cortada em MWh**, até a fórmula ser validada na RO-AO.BR.13.

**Testes: 53** (51 passam, 2 avisos esperados)
- Unicidade e não nulo nas chaves; relacionamentos fato → dimensão; frescor das 3 fontes (aviso com 3 dias, erro com 7).
- Reconciliação: a energia do `mart_matriz_mensal` bate com a do fato.
- Regras: geração não abaixo de −5 MWmed; carga positiva.
- **Aviso 1:** o conjunto `CJU_BA4ECLA` (BA, 22 usinas, 13.728 meias-horas entre 06 e 18/11/2024) existe no constrained-off, mas não na geração.
- **Aviso 2:** 16 usina × dia com número de horas diferente de 24, o mesmo número do lab de qualidade.
- **Erro que o teste pegou:** o grão do mart de curtailment foi declarado como mês × estado, mas a Bahia tem eólicas em dois subsistemas (NE e SE). O grão certo é mês × subsistema × estado.

**Checagem de sanidade** (não são números para publicar sem revisão): ~700 TWh por ano, ~88% renovável, carga média de ~80 GWmed, e eólicas do Nordeste com restrição em ~41–44% das meias-horas em 2025–2026.

---

## D20 — Energia cortada: fórmula validada e a apuração oficial do ONS como fonte

**Data:** 06/12/2026

**Contexto:** o mart de curtailment não mostrava MWh cortados, porque a fórmula do `06` era uma hipótese. Ela usava a `val_geracaoreferenciafinal` e dava resultados estranhos no RS.

**O que a documentação oficial diz**
- **RO-AO.BR.13 rev. 09** (vigente desde 18/06/2026): a Geração de Referência vem da curva de produtividade × vento (eólicas) ou da função de produtividade × irradiância (solares). A **Referência Final** é o menor valor entre a referência e a disponibilidade, ajustado pela tolerância de limitação e rateado pela capacidade das usinas do conjunto. O item 4.1 manda registrar os horários em **hora de Brasília**, o que confirma a premissa do D7.
- **Dicionário do detalhamento por usina** (v1.5): `val_geracaoestimada` **é** a Geração de Referência. A Referência Final só existe para restrições por **indisponibilidade externa (REL)** e vai para a CCEE para calcular o ressarcimento.
- **Dicionário do conjunto agregado** (v1.5): define a **GNRa (Geração Não Realizada Apurada)** como "a diferença entre a geração de referência e a geração verificada (se menor que zero, GNRa = 0), nos períodos em que houve limitação de geração". Traz também o motivo (ENE, CNF, REL, PAR) e a origem (LOC, SIS).

**Validação empírica**
- **A fórmula reproduz a GNRa publicada em 100% das meias-horas limitadas** de todos os 33 meses (contrato no teste `gnra_segue_a_formula_oficial`).
- Fora da limitação, a GNRa é sempre nula.
- Contra o detalhamento por usina (pares conjunto × meia-hora, set/2026): 219.264 de 219.264 casam; a flag de restrição coincide 100%; a GNRa calculada dá 3.462 GWh contra 3.459 GWh oficiais (+0,09%). O `max(…, 0)` precisa ser aplicado **no conjunto**: usina a usina dá +2,2%.
- Nos meses consolidados, a referência é idêntica nas duas fontes (até 0,19%). A GNRa difere de −2,8% a +1,8%, porque a geração verificada do agregado **inclui usinas em teste**. Nos ~90 dias mais recentes, as duas fontes podem estar em versões diferentes da consolidação, porque a rotina dá 90 dias para revisões.
- **A hipótese do `06` estava errada:** com a Referência Final, ela media só a parte ressarcível (REL). O "caso estranho do RS" era real.

**Decisão**
- Ingerir o conjunto agregado (`restricao_coff_eolica_tm`) como quarto conjunto: 33 arquivos, 120 MiB, 7,3 milhões de linhas, sem chave repetida e com um layout só. Ele usa o mesmo `ingest.py` e o mesmo executor `silver_mensal`.
- O `mart_curtailment_mensal` passa a usar a **GNRa oficial**, com grão mês × subsistema × estado × **motivo**. O detalhamento por usina continua para análises por usina e para a reconciliação.
- Testes novos: o contrato da fórmula (erro) e a reconciliação entre as duas fontes, só nos meses consolidados (aviso se a referência divergir mais de 0,5% ou a GNRa mais de 3%).

**Testes: 71** (68 passam, 3 avisos esperados)
- Os 2 avisos do D19 continuam.
- **Aviso 3:** o mesmo `CJU_BA4ECLA` do aviso 1 aparece no agregado: 624 meias-horas (13 dias × 48) entre 06 e 18/11/2024, com 2.547 MWh de GNRa, e não existe na `dim_usina`.

**Alternativa considerada:** calcular a energia cortada só pelo detalhamento, que já estava na silver. Fica a ~0,1–2% do oficial, mas **sem o motivo do corte**, que é a informação mais útil para a página.

**Checagem de sanidade** (para revisar antes de publicar): a parcela do potencial eólico perdida por corte foi de 9,6% (abr–dez/2024) para ~19–20% em 2025 e 2026. O motivo predominante mudou de **confiabilidade elétrica** (61% do corte em 2024) para **energético** (63% em 2026), ou seja, sobra energia sem carga para absorvê-la. O Sul passou de 1,8% para 22,4% do potencial perdido em 2026; a maior parte vem de um único evento (D22).

---

## D21 — Site no Legacy Evidence (40.x), com os marts exportados em Parquet

**Data:** 07/12/2026

**Contexto:** ao criar o projeto pelo template oficial, apareceu o Evidence novo (Core e Studio), que mudou de arquitetura. O SQL passou a rodar num servidor, e não mais no navegador. Hospedar por conta própria exige um container Docker ligado a um banco remoto (MotherDuck ou bucket S3), com login HTTP Basic por padrão. O Studio publica com acesso fechado por padrão. Isso quebra a premissa do D18: site estático, gratuito e público no GitHub Pages. A versão antiga, agora chamada "Legacy Evidence" (`@evidence-dev/evidence` 40.1.8, sem release desde fev/2026), continua gerando site estático com DuckDB-WASM.

**Decisão**
- O site usa o **Legacy Evidence 40.1.8**, com as versões fixadas no `package.json` e no `package-lock.json`. O `typescript` fica em **5.4.2**, porque o 7 quebra a instalação por dependência de pares.
- `evidence/exportar_marts.py` copia os marts da gold para `evidence/dados/*.parquet` (~100 KiB), que vão para o repositório. O source `ons` é um DuckDB em memória que lê esses arquivos. Assim o build não depende do MinIO.
- O tema segue o design: cores fixas por fonte, por motivo de corte, por subsistema e por ano, nos modos claro e escuro, com a fonte IBM Plex.
- `seeds/fontes.csv` ganhou a coluna `categoria`, com as 6 categorias de cor fixa do site: a biomassa sai do grupo "Térmica" e as demais térmicas viram "Térmica não renovável". Isso soma 2 testes, e o total passa de 71 para 73.
- Primeira entrega: home e página de curtailment. Depois vieram matriz e demanda.
- A página de demanda cruza a carga com o corte por dia da semana. Para isso, entrou o `mart_curtailment_diario` (dia × subsistema × motivo, ~7 mil linhas), e o dbt passou a 57 testes (77 nós no `dbt build`, contando modelos e seeds). O cruzamento confirma a hipótese do design: aos domingos, ~20% do potencial eólico é cortado por motivo energético, contra ~6% nos dias úteis.

**Limitações conhecidas (o Legacy Evidence não tem i18n)**
- Números: a formatação é en-US. KPIs e textos em GWh usam strings já formatadas em pt-BR no SQL (`24.528`). Gráficos e tabelas usam inteiros sem separador de milhar, para não ficar "24,528", que em português se lê como decimal.
- Datas: o eixo X dos gráficos mensais usa um `formatter` do ECharts com meses em português. O seletor de período, a busca da tabela, "On this page" e "Built with Evidence" continuam em inglês.

**Alternativas consideradas**
- **Evidence novo, hospedado por conta própria:** precisaria de container e banco remoto (custo e manutenção), e a sintaxe Markdoc obrigaria a reescrever o design.
- **Outra ferramenta de site estático com DuckDB no navegador:** mantém o GitHub Pages, mas exige trocar o design pelos componentes de outra ferramenta.

**Risco:** a linha legacy pode deixar de receber correções. Como o site é estático e as versões estão fixadas, o build continua reproduzível. Se o Legacy Evidence quebrar, as consultas SQL e os marts servem para qualquer outra ferramenta.

---

## D22 — O salto do Sul em 2026 é um evento, não uma tendência

**Data:** 08/12/2026

**Contexto:** a página de curtailment destacava o Sul, que passou de ~2% para 22% do potencial eólico perdido em 2026. No RS, o motivo predominante era **indisponibilidade externa** (`REL`), o único com direito a ressarcimento. Antes de usar o número num post, era preciso saber de onde ele vinha.

**O que os dados mostram** (`fct_curtailment_semihorario`)
- Do corte `REL` no RS, 99,9% vem de dois conjuntos: **Santa Vitória do Palmar** (`CJU_RSSVPA`, 562 GWh) e **Marmeleiro 2** (`CJU_RSMRO2`, 254 GWh). Os dois ficam no extremo sul do estado.
- O desligamento durou de **06/08/2026 17:00 a 01/11/2026 11:00**, cerca de 87 dias. Começou na mesma meia-hora nos dois conjuntos e não teve interrupções. A geração verificada foi **zero** em setembro e outubro, enquanto a referência seguia em até ~590 MW e ~207 MW: havia vento, mas as usinas estavam desconectadas. O ONS marcou a origem como local (`LOC`).
- Depois de 01/11, as usinas voltaram com no máximo ~184 MW e ~89 MW, e o corte passou a ser quase todo energético.
- Impacto em 2026: o evento responde por 815 dos 1.254 GWh cortados no Sul (65%). Sem ele, o potencial perdido fica em **9,2%** no Sul (e não 22,3%), 9,0% no RS (e não 23,5%) e 19,7% no Brasil (e não 20,2%).

**Causa confirmada pelo ONS:** a própria apuração traz a descrição de cada restrição (`dsc_restricao`, já gravada na silver). Em todas as meias-horas `REL` do evento, nos dois conjuntos, ela diz: **"Desligamento das LT 525 kV Povo Novo / Marmeleiro C2. SGI N° 46.066-26"**, com ponto de conexão nas SE Marmeleiro 2 e Santa Vitória do Palmar 2, 525 kV. SGI é o número da intervenção no sistema de gestão de intervenções do ONS. O boletim diário do ONS (SDRO, "Principais Ocorrências no SIN") não registra o evento em 06–08/08, porque só lista ocorrências na Rede de Operação com interrupção de carga.

**Por que a linha caiu (provável, não confirmado pelo ONS):** o início coincide com o ciclone extratropical de 06–07/08/2026. Ele derrubou torres de transmissão da Axia Energia na Lagoa Mirim e deixou Santa Vitória do Palmar e o Chuí sem energia ([A Hora do Sul](https://ahoradosul.com.br/conteudos/2026/08/07/extremo-sul-esta-praticamente-incomunicavel-apos-passagem-do-ciclone/), [Canal Solar](https://canalsolar.com.br/ciclone-torres-de-transmissao-rio-grande-do-sul/)). Em 21/09/2026, outra torre de 525 kV da Axia caiu entre Vila da Quinta e Taim ([A Hora do Sul](https://ahoradosul.com.br/conteudos/2026/09/21/queda-de-torre-deixa-quase-14-mil-consumidores-sem-energia-em-santa-vitoria-do-palmar-e-chui/)). Em set/2025, a queda de torres da LT 525 kV Marmeleiro 2 – Santa Vitória do Palmar 2 já tinha parado eólicas da região ([CanalEnergia](https://www.canalenergia.com.br/noticias/53322412/queda-de-torres-causa-apagao-em-santa-vitoria-do-palmar-no-rs)). Segundo a cobertura local, 24 das 26 torres danificadas são da Axia, a dona da LT Povo Novo / Marmeleiro ([A Hora do Sul, 11/08/2026](https://ahoradosul.com.br/conteudos/2026/08/11/santa-vitoria-do-palmar-e-chui-chegam-a-115-horas-sem-luz/)). Nenhuma matéria cita a linha pelo nome.

**Decisão**
- O KPI do Sul continua no site, mas o texto conta o evento: os 65% do corte e o potencial perdido sem ele (~9%). A consulta `sul` calcula os dois números a partir do mart (RS × `REL` × ago–nov/2026). O site cita o desligamento da LT 525 kV Povo Novo – Marmeleiro C2, que vem do ONS, mas não cita o ciclone.
- O texto do evento só aparece quando o ano mais recente é 2026. Em 2027, a página volta ao texto genérico.

---

## Em aberto

- [ ] **Orquestração com Airflow (próxima etapa):** hoje as etapas rodam em sequência pela linha de comando (README). Falta escolher entre o compose oficial com `LocalExecutor` e o `airflow standalone`, e escrever a DAG `ons_lakehouse_daily` (seção 6 do `03-projeto.md`).
- [x] **Fórmula de energia cortada:** validada contra a GNRa oficial (D20).
- [x] **Publicar o site:** repositório público e Pages ativado em 08/12/2026. O workflow `.github/workflows/site.yml` valida o build em PR e publica em push no `main`: [pcarvalho04.github.io/ons-energy-lakehouse](https://pcarvalho04.github.io/ons-energy-lakehouse/).
- [ ] **"Outras Multi-Combustível" das Pequenas Usinas (Tipo III):** ~13 TWh/ano (~2,5% da geração), agregado por estado e sem detalhe do combustível, classificado como não renovável. Se parte for biomassa, a parcela renovável real é maior. A metodologia do site registra a limitação. A geração distribuída (Pequenas Usinas MMGD, ~59 TWh de solar em 2025) já está incluída na solar.
- [ ] **Biomassa com pouca cobertura:** o volume informado cai de ~900 para ~200 GWh/mês a partir de out/2025, e desde mai/2026 cerca de 72% das horas de biomassa vêm sem medição. Investigar se é mudança de modalidade das usinas, ou se a biomassa deve sair da matriz até a fonte se estabilizar. Por ora, a página de matriz avisa na nota da tabela.
- [x] **Salto do Sul em 2026:** investigado (D22). É o desligamento de Santa Vitória do Palmar e Marmeleiro 2 pelo desligamento da LT 525 kV Povo Novo / Marmeleiro C2, confirmada no `dsc_restricao` do ONS.
- [ ] **Constrained-off solar:** mesmo par de conjuntos (`restricao_coff_fotovoltaica_tm` e `_detail_tm`); entra pelo mesmo caminho do D20 na fase 2.
