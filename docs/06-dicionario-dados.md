# 06 — Dicionário de dados

Resultado da exploração em [`notebooks/01-exploracao.ipynb`](../notebooks/01-exploracao.ipynb) sobre amostras de **set/2026** (conjuntos mensais) e **2026 até o início de outubro** (conjuntos anuais), coletadas em 03/10/2026.

Fonte: bucket público `s3://ons-aws-prod-opendata/dataset/` (acesso com `--no-sign-request`). Cada pasta traz também o dicionário oficial (`DicionarioDados_*.pdf` e `.json`).

---

## Visão geral

| Conjunto | Pasta | Arquivo | Partição | Desde | Volume 2023+ | Grão |
|---|---|---|---|---|---|---|
| Geração por usina | `geracao_usina_2_ho` | `GERACAO_USINA-2_AAAA[_MM].parquet` | anual até 2021, **mensal desde 2022** | 2000 | ~195 MiB | usina × hora |
| Constrained-off eólica | `restricao_coff_eolica_detail_tm` | `RESTRICAO_COFF_EOLICA_DETAIL_AAAA_MM.parquet` | mensal | 2021-10 | ~479 MiB | usina × meia-hora |
| Constrained-off solar | `restricao_coff_fotovoltaica_detail_tm` | `RESTRICAO_COFF_FOTOVOLTAICA_DETAIL_AAAA_MM.parquet` | mensal | **2024-04** | ~132 MiB | usina × meia-hora |
| EAR por subsistema | `ear_subsistema_di` | `EAR_DIARIO_SUBSISTEMA_AAAA.parquet` | anual | 2000 | < 1 MiB | subsistema × dia |
| Carga diária | `carga_energia_di` | `CARGA_ENERGIA_AAAA.parquet` | anual | 2000 | < 1 MiB | subsistema × dia |
| CMO semi-horário | `cmo_tm` | `CMO_SEMIHORARIO_AAAA.parquet` | anual | 2020 | ~1 MiB | subsistema × meia-hora |

**Total 2023+:** ~808 MiB em Parquet.

Pastas parecidas que **não** são as do projeto: `carga_energia_me` (carga mensal, arquivo único), `cmo_se` (CMO semanal), `restricao_coff_*_tm` sem `_detail` (nível conjunto, outro layout).

### Observações que valem para todos

- **Arquivos do período corrente são reescritos com o mesmo nome.** O arquivo anual de 2026 e o mensal do mês aberto mudam sem mudar de nome → a ingestão incremental precisa comparar **ETag/Last-Modified**, não só o nome.
- **Fuso:** todas as colunas de instante são `TIMESTAMP` sem fuso, e os dicionários oficiais não informam o fuso. Horário de Brasília (UTC−3, sem horário de verão desde 2019), **confirmado** para o constrained-off pela RO-AO.BR.13 (item 4.1).
- **Unidade MWmed:** potência média no intervalo. Energia (MWh) = MWmed × duração do intervalo em horas (1 h na geração, 0,5 h no constrained-off e no CMO).
- **Frescor diferente por fonte:** na coleta, carga ia até 02/10, EAR até 03/10 e CMO até 04/10.

---

## Geração por usina

- **Chave:** `(din_instante, id_estado, nom_usina, id_ons)`. Nome **não** identifica usina: existem duas "UTE SUZANO" (MS e MA), e no histórico há híbridos eólica + solar e hidro + térmica com o mesmo nome no mesmo estado (D12 em `07`). Desde nov/2026, a térmica SANTA CRUZ (RJ) vem com todas as horas duplicadas em cópias idênticas (D17).
- **Dois layouts:** até abr/2026 `val_geracao` é texto e "sem medição" vem como zero; desde mai/2026 é DOUBLE e "sem medição" vem como nulo (D11 em `07`).
- **Completude:** 24 linhas por usina × dia, sem buracos.
- **Linhas no mês:** 519.840 (722 usinas × 720 horas).

| Coluna | Tipo | Unidade | Exemplo | Observação |
|---|---|---|---|---|
| `din_instante` | TIMESTAMP | — | `2026-09-01 00:00:00` | início da hora |
| `id_subsistema` | VARCHAR | — | `NE` | `N`, `NE`, `S`, `SE` |
| `nom_subsistema` | VARCHAR | — | `NORDESTE` | maiúsculas |
| `id_estado` | VARCHAR | — | `BA` | UF |
| `nom_estado` | VARCHAR | — | `BAHIA` | |
| `cod_modalidadeoperacao` | VARCHAR | — | `TIPO I` | inclui `Conjunto de Usinas` e `Pequenas Usinas (...)` |
| `nom_tipousina` | VARCHAR | — | `EOLIELÉTRICA` | 5 tipos: hidro, eólica, solar, térmica, nuclear |
| `nom_tipocombustivel` | VARCHAR | — | `Gás` | 12 valores; detalha a térmica |
| `nom_usina` | VARCHAR | — | `CONJUNTO EÓLICO PAULINO NEVES` | não é chave |
| `id_ons` | VARCHAR | — | `CJU_MAPLN` | **16% nulo**: só nas "Pequenas Usinas" |
| `ceg` | VARCHAR | — | `UHE.PH.AM.000190-2.01` | código ANEEL; `-` em conjuntos e pequenas usinas |
| `val_geracao` | DOUBLE | MWmed | `244.45` | **12% nulo**; mínimo −1,4 |

**Achados**
- **"Pequenas Usinas (MMGD)" e "Pequenas Usinas (Tipo III)"** não são usinas: são agregados por estado, sem `id_ons` e com `ceg = '-'`.
- **Eólicas e solares Tipo II-C aparecem por conjunto** (`id_ons` começando com `CJU_`), não por usina.
- **Nulos em `val_geracao`** concentram-se em biomassa e PCH (Tipo II e III). Nulo ≠ zero: não há medição, não "geração zero".
- **Negativos** são poucos e pequenos (≈ −1,4 MWmed) em usina solar à noite: consumo interno. Plausíveis.

---

## Constrained-off eólica

- **Chave:** `(din_instante, id_ons)`. No histórico (abr/2024 em diante), há 385 pares de linhas 100% idênticas e 1 chave com valores diferentes (RNST4, 27/04/2025 09:30). Tratamento no D14 de `07`.
- **Completude:** 48 linhas por usina × dia.
- **Linhas no mês:** 1.519.200 (1.055 usinas em ~143 conjuntos × 1.440 meias-horas).

| Coluna | Tipo | Unidade | Exemplo | Observação |
|---|---|---|---|---|
| `id_subsistema` | VARCHAR | — | `NE` | |
| `id_estado` | VARCHAR | — | `MA` | |
| `nom_modalidadeoperacao` | VARCHAR | — | `Tipo II-C` | `Tipo I`, `Tipo II-B`, `Tipo II-C` (grafia diferente da geração: `TIPO I`) |
| `nom_conjuntousina` | VARCHAR | — | `Conj. Paulino Neves` | nulo fora de conjunto (1%) |
| `nom_usina` | VARCHAR | — | `Delta 3 I` | |
| `id_ons` | VARCHAR | — | `MAEDT1` | id da **usina** |
| `ceg` | VARCHAR | — | `EOL.CV.MA.033682-3.01` | |
| `din_instante` | TIMESTAMP | — | `2026-09-01 00:30:00` | início da meia-hora (inferido: vai de 00:00 a 23:30) |
| `val_ventoverificado` | DOUBLE | m/s | `8.095` | o PDF oficial diz "m3/s" (erro de digitação) |
| `flg_dadoventoinvalido` | INTEGER | flag 0/1 | `0` | dado de vento inválido após consistência |
| `val_geracaoestimada` | DOUBLE | MWmed | `19.54` | estimada pela curva vento × potência |
| `val_geracaoverificada` | DOUBLE | MWmed | `22.652` | |
| `id_ons_conjuntousina` | VARCHAR | — | `CJU_MAPLN` | id do **conjunto**; nulo fora de conjunto |
| `nom_origemvento` | VARCHAR | — | `Supervisão` | `Supervisão` ou `Agente` |
| `flg_dadoventosupervisaoinvalido` | INTEGER | flag 0/1 | `0` | |
| `nom_origemgeracaoreferencia` | VARCHAR | — | `Curva` | `Curva`, `Períodos Anteriores`, `Garantia Física`, combinado |
| `val_geracaoreferenciafinal` | DOUBLE | MWmed | `4.095` | **95% nulo por definição**; pode ser menor que a verificada |
| `flg_geracaorestrita` | INTEGER | flag 0/1 | `1` | houve limitação do conjunto na meia-hora |

**Achados**
- **`val_geracaoreferenciafinal`** só é calculada quando a restrição foi por indisponibilidade externa (REL). Nulo aqui significa "não se aplica", **não** dado faltante — não converter para zero.
- **`flg_geracaorestrita = 1` sem referência** é comum (~700 mil linhas): houve restrição, mas não do tipo que gera ressarcimento.
- **O JSON do dicionário desta pasta descreve outro layout** (`val_geracaolimitada`, `cod_razaorestricao`…), que não existe no arquivo `_detail`: é o layout do conjunto agregado (`restricao_coff_eolica_tm`, seção abaixo). Usar o PDF e o schema real.
- **`val_geracaoestimada` é a Geração de Referência:** o dicionário oficial (v1.5) a define como "estimativa de quanto a usina poderia gerar caso não houvesse limitação", calculada pela RO-AO.BR.13.
- **Energia cortada (validada, D20):** `max(Σ estimada − Σ verificada, 0) × 0,5` MWh, **somando por conjunto antes do `max`**, nas meias-horas com `flg_geracaorestrita = 1`. Aplicar o `max` usina a usina infla o total em ~2%. A fonte oficial é a GNRa do conjunto agregado.
- ~~Fórmula de energia cortada (hipótese): `max(val_geracaoreferenciafinal − verificada, 0)`~~. **Errada:** a referência final só existe para restrições por indisponibilidade externa (REL) e mede a parte ressarcível, não o corte total. O "caso estranho do RS" (259 GWh cortados contra 195 GWh gerados em set/2026) era real: o Sul perdeu 56% do potencial naquele mês, quase todo por REL.

---

## Constrained-off eólica: apuração por conjunto (agregado)

Pasta `restricao_coff_eolica_tm`, arquivo `RESTRICAO_COFF_EOLICA_AAAA_MM.parquet` (mensal). Entrou no projeto no D20.

- **Grão:** conjunto de usinas (`CJU_…`) ou usina Tipo I/II-B × meia-hora. **Chave:** `(din_instante, id_ons)`, sem repetição em abr/2024–dez/2026 (7,3 milhões de linhas, um layout só, instantes em INT96).
- **O que tem a mais que o detalhamento:** geração limitada, disponibilidade, **GNRa** (energia cortada oficial), **motivo** da restrição e **origem** (local ou sistêmica).

| Coluna | Tipo | Unidade | Observação |
|---|---|---|---|
| `val_geracao` | DOUBLE | MWmed | verificada; **inclui usinas em teste** (o detalhamento não) |
| `val_geracaolimitada` | DOUBLE | MWmed | nulo = sem limitação; zero = o ONS mandou não gerar |
| `val_disponibilidade` | DOUBLE | MWmed | disponibilidade eletromecânica |
| `val_geracaoreferencia` | DOUBLE | MWmed | igual à soma da `val_geracaoestimada` das usinas do conjunto |
| `val_geracaoreferenciafinal` | DOUBLE | MWmed | só em restrição REL; base do ressarcimento (ESS) |
| `cod_razaorestricao` | VARCHAR | — | `ENE` energética, `CNF` confiabilidade, `REL` indisponibilidade externa, `PAR` parecer de acesso |
| `cod_origemrestricao` | VARCHAR | — | `LOC` local, `SIS` sistêmica |
| `val_geracaonaorealizadaapurada` | DOUBLE | MWmed | **GNRa** = `max(referência − verificada, 0)` nas meias-horas limitadas; nula fora delas |
| `num_minutos_rel/cnf/ene/restricao` | INT | min | minutos de restrição por motivo na meia-hora |

**Validação da GNRa (D20):** a fórmula bate 100% com o valor publicado em todos os meses (teste `gnra_segue_a_formula_oficial`). Contra o detalhamento por usina, a referência é idêntica nos meses consolidados (até 0,19%), e a GNRa difere até ~3% por causa das usinas em teste.

---

## Constrained-off solar

Mesmo layout da eólica, trocando vento por irradiância.

- **Chave:** `(din_instante, id_ons)`.
- **Completude:** 48 linhas por usina × dia.
- **Linhas no mês:** 810.288 (565 usinas em ~80 conjuntos). Nem toda usina aparece em todos os dias (16.881 usina × dia, contra 16.950 se todas estivessem presentes o mês inteiro): provável entrada em operação no meio do mês.
- **Início em abr/2024:** não cobre 2023.

| Coluna (diferenças em relação à eólica) | Tipo | Unidade | Observação |
|---|---|---|---|
| `val_irradianciaverificado` | DOUBLE | W/m² | máx. 1.300 |
| `flg_dadoirradianciainvalido` | INTEGER | flag 0/1 | |
| `nom_origemirradiancia` | VARCHAR | — | `Supervisão` ou `Agente` |
| `flg_dadoirradianciasupervisaoinvalido` | INTEGER | flag 0/1 | |
| `nom_origemgeracaoreferencia` | VARCHAR | — | `Irradiância` no lugar de `Curva` |
| `val_geracaoreferenciafinal` | DOUBLE | MWmed | **99% nulo por definição** |

Só aparecem os subsistemas `NE` e `SE`, e as modalidades `Tipo II-B` e `Tipo II-C`.

---

## EAR por subsistema

- **Chave:** `(ear_data, id_subsistema)`.
- **Completude:** 4 subsistemas × 276 dias, sem buracos.

| Coluna | Tipo | Unidade | Exemplo | Observação |
|---|---|---|---|---|
| `id_subsistema` | VARCHAR | — | `'N '` | **`N` e `S` com espaço no fim** |
| `nom_subsistema` | VARCHAR | — | `NORTE` | |
| `ear_data` | **VARCHAR** | — | `2026-01-01` | data como texto; 100% converte para DATE |
| `ear_max_subsistema` | DOUBLE | MWmês | `15302.396` | constante por subsistema (capacidade) |
| `ear_verif_subsistema_mwmes` | DOUBLE | MWmês | `8377.915` | |
| `ear_verif_subsistema_percentual` | DOUBLE | % | `54.749` | entre 29% e 98% na amostra |

---

## Carga diária

- **Chave:** `(din_instante, id_subsistema)`.
- **Completude:** 4 subsistemas × 275 dias.

| Coluna | Tipo | Unidade | Exemplo | Observação |
|---|---|---|---|---|
| `id_subsistema` | VARCHAR | — | `N` | |
| `nom_subsistema` | VARCHAR | — | `Norte` | capitalização diferente; SE = `Sudeste/Centro-Oeste` |
| `din_instante` | TIMESTAMP | — | `2026-01-01 00:00:00` | sempre 00:00 → na prática é DATE |
| `val_cargaenergiamwmed` | DOUBLE | MWmed | `7649.44` | média do dia |

---

## CMO semi-horário

- **Chave:** `(din_instante, id_subsistema)`.
- **Completude:** 48 linhas por subsistema × dia.

| Coluna | Tipo | Unidade | Exemplo | Observação |
|---|---|---|---|---|
| `id_subsistema` | VARCHAR | — | `NE` | |
| `nom_subsistema` | VARCHAR | — | `NORDESTE` | |
| `din_instante` | TIMESTAMP | — | `2026-01-01 00:30:00` | início da meia-hora |
| `val_cmo` | **VARCHAR** | R$/MWh | `170.16` | número como texto; 100% converte |

**Achados**
- **Ordenação como texto engana:** `max(val_cmo)` devolve `999.81`, mas o máximo numérico é **7.854,60**. Converter antes de qualquer agregação.
- **Faixa de R$ 0 a ~R$ 7.850/MWh.** O pico está em 31/08/2026, nos quatro subsistemas ao mesmo tempo, o que sugere evento do sistema e não erro de registro. CMO zero é frequente.

---

## Ligações entre conjuntos

### Subsistema

| Conjunto | `id_subsistema` | `nom_subsistema` |
|---|---|---|
| geração | `N`, `NE`, `S`, `SE` | `NORTE`, `NORDESTE`, `SUL`, `SUDESTE` |
| constrained-off | `N`, `NE`, `S`, `SE` | — (sem coluna) |
| EAR | **`N `**, `NE`, **`S `**, `SE` | `NORTE`, `NORDESTE`, `SUL`, `SUDESTE` |
| carga | `N`, `NE`, `S`, `SE` | `Norte`, `Nordeste`, `Sul`, `Sudeste/Centro-Oeste` |
| CMO | `N`, `NE`, `S`, `SE` | `NORTE`, `NORDESTE`, `SUL`, `SUDESTE` |

- **Chave de subsistema:** `trim(id_subsistema)`. Sem o `trim`, Norte e Sul do EAR somem de qualquer join, sem erro.
- **Nomes:** vêm de uma `dim_subsistema` própria, não das fontes.

### Usina: geração × constrained-off

| Ligação testada | Eólica (casam / total) | Solar (casam / total) |
|---|---|---|
| `id_ons` → `geracao.id_ons` | 11 / 1.055 | 5 / 565 |
| `ceg` → `geracao.ceg` | 11 / 1.055 | 5 / 565 |
| `id_ons_conjuntousina` → `geracao.id_ons` | 141 / 144 | 79 / 80 |
| **`coalesce(id_ons_conjuntousina, id_ons)` → `geracao.id_ons`** | **152 / 154** | **84 / 84** |

- A geração publica eólicas e solares Tipo II-C **no nível de conjunto**. O constrained-off detalha **cada usina** dentro do conjunto.
- Usinas Tipo I e II-B não estão em conjunto (`id_ons_conjuntousina` nulo) e ligam pelo próprio `id_ons`.
- Sobram 2 conjuntos eólicos sem par na geração de set/2026: `CJU_BAVBA` (Ventos da Bahia) e `CJU_RNMNV` (Mundo Novo).

### Grãos

| Conjunto | Tempo | Entidade |
|---|---|---|
| geração | hora | usina ou conjunto |
| constrained-off | meia-hora | usina (com conjunto) |
| CMO | meia-hora | subsistema |
| EAR, carga | dia | subsistema |

Para cruzar constrained-off com geração: agregar o constrained-off para **conjunto × hora** (média das duas meias-horas em MWmed, ou soma em MWh).

---

## Implicações para a silver

1. `trim` em todos os códigos (`id_subsistema`, `id_estado`, ids de usina).
2. Cast: `ear_data` → DATE, `val_cmo` → DOUBLE, `din_instante` da carga → DATE.
3. Padronizar modalidade (`TIPO I` × `Tipo I`) e nomes de subsistema via dimensão.
4. Coluna derivada `id_ons_agregado = coalesce(id_ons_conjuntousina, id_ons)` no constrained-off.
5. Manter nulos com significado ("não se aplica", "sem medição") como nulos; não converter para zero.
6. Teste de unicidade com as chaves acima em toda carga.

## Pendências

- [x] **Fuso:** confirmado. A RO-AO.BR.13 (rev. 09, item 4.1) determina o registro em hora de Brasília (UTC−3).
- [x] **Fórmula de corte:** validada contra a GNRa oficial (D20). A hipótese com a referência final estava errada, e o caso do RS era real.
- [ ] **CMO:** investigar o pico de 31/08/2026 e a frequência de CMO zero antes de definir a faixa plausível.
- [ ] **Série histórica:** repetir as checagens de chave e completude num mês de 2023 (os layouts podem ter mudado).
- [ ] **Conjuntos sem par:** verificar `CJU_BAVBA` e `CJU_RNMNV` em outros meses da geração.
