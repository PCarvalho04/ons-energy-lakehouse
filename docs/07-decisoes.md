# 07 — Registro de decisões

Formato: **o que foi decidido, o que mais foi considerado e por quê.** Decisões novas entram no fim; decisões revistas são marcadas como substituídas, não apagadas.

As decisões de stack (MinIO, PySpark, Delta, dbt-duckdb, Airflow, Metabase) estão na seção 3 do [`03-projeto.md`](03-projeto.md). Este registro começa nas decisões tomadas depois de conhecer os dados ([`06-dicionario-dados.md`](06-dicionario-dados.md)).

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

## Em aberto

- [ ] **Setup do Airflow:** compose oficial com `LocalExecutor` ou `airflow standalone`. Decidir na semana 8, quando o Airflow entrar.
- [ ] **Fórmula de energia cortada:** validar na RO-AO.BR.13 antes do mart de curtailment (pendência do `06`).
