---
title: Metodologia
hide_title: true
sidebar_position: 4
og:
  title: Como os dados foram tratados?
  description: Fontes, definições, pipeline e limitações do site Setor Elétrico em Dados.
---

```sql cobertura
select
    (select strftime(min(mes), '%m/%Y') from ons.curtailment)                         as inicio,
    (select strftime(max(mes), '%m/%Y') from ons.curtailment where mes_completo)      as fim_mensal,
    (select strftime(max(data), '%d/%m/%Y') from ons.demanda)                         as fim_diario
```

# Como os dados foram tratados?

Os dados vão de {cobertura[0].inicio} até {cobertura[0].fim_mensal} nas páginas mensais (geração e corte) e até {cobertura[0].fim_diario} na carga diária. As páginas usam só meses completos.

## Fontes

Todos os dados vêm do [Portal de Dados Abertos do ONS](https://dados.ons.org.br), que publica os arquivos em Parquet num bucket S3 público (`s3://ons-aws-prod-opendata/dataset/`).

| Conjunto | Pasta no bucket | Grão original | Usado em |
|---|---|---|---|
| Geração por usina | `geracao_usina_2_ho` | usina × hora | Matriz, Início |
| Constrained-off eólico, detalhamento por usina | `restricao_coff_eolica_detail_tm` | usina × meia-hora | conferência do corte oficial |
| Constrained-off eólico, apuração por conjunto | `restricao_coff_eolica_tm` | conjunto × meia-hora | Curtailment, Demanda, Início |
| Carga de energia diária | `carga_energia_di` | subsistema × dia | Demanda, Início |

## Definições

- **MWmed (megawatt médio):** potência média num intervalo. Energia (MWh) = MWmed × horas do intervalo.
- **Energia cortada (curtailment):** a Geração Não Realizada Apurada (GNRa) do ONS. É a diferença entre a geração de referência (o que o vento permitiria) e a geração verificada, só nas meias-horas em que o ONS limitou a usina, e nunca negativa. O cálculo do projeto reproduz o valor publicado pelo ONS em 100% das meias-horas limitadas.
- **Potencial eólico:** geração verificada + energia cortada.
- **Potencial perdido:** energia cortada ÷ potencial.
- **Renovável:** hidráulica, eólica, solar e biomassa. Nuclear, gás, carvão, óleo, outras multi-combustível e resíduos industriais contam como não renováveis. Resíduos industriais entram como não renováveis por cautela, porque boa parte é calor e gás de processo de origem fóssil.
- **Estações:** por mês, no hemisfério sul. Verão = dez a fev; outono = mar a mai; inverno = jun a ago; primavera = set a nov.
- **Subsistemas:** as quatro regiões elétricas do SIN. SE/CO = Sudeste/Centro-Oeste.

## Motivos de corte

O ONS classifica cada restrição de geração em um de quatro motivos (procedimento de rede RO-AO.BR.13):

- **Energético:** havia vento, mas não havia carga para absorver a energia.
- **Confiabilidade elétrica:** proteção da rede, sem equipamento indisponível.
- **Indisponibilidade externa:** um equipamento fora da usina (uma linha de transmissão, por exemplo) estava indisponível. É o **único motivo com direito a ressarcimento** ao gerador.
- **Parecer de acesso:** restrição já prevista no parecer de acesso da usina. Não teve corte no período.

## Pipeline

1. **Ingestão (Python):** baixa só os arquivos novos ou alterados do bucket do ONS e guarda o dado bruto na camada bronze (MinIO, compatível com S3).
2. **Tratamento (PySpark + Delta Lake):** padroniza tipos, fusos, nomes e chaves na camada silver, processando só os meses novos ou alterados. Linhas duplicadas vão para quarentena.
3. **Modelagem (dbt + DuckDB):** star schema e uma tabela por página na camada gold, com 77 testes de qualidade (chaves, relacionamentos, frescor, completude e o contrato da fórmula do corte).
4. **Site (Evidence):** as tabelas das páginas são exportadas em Parquet, e o Evidence gera um site estático em que as consultas SQL rodam no navegador. O GitHub Actions faz o build e publica no GitHub Pages.

A atualização é manual: o pipeline roda localmente, e um novo build publica os dados mais recentes. O código está em [github.com/PCarvalho04/ons-energy-lakehouse](https://github.com/PCarvalho04/ons-energy-lakehouse).

## Limitações

- **Anos parciais:** 2024 começa em abril, e o ano corrente vai até o último mês completo. As comparações com 2024 usam os mesmos meses do ano.
- **Revisões do ONS:** o ONS pode revisar os dados dos últimos ~90 dias. Os meses mais recentes podem mudar no próximo build.
- **Geração distribuída:** a solar inclui a micro e minigeração distribuída (MMGD, como painéis em telhados), que o ONS publica agregada por estado, e não usina a usina.
- **"Outras multi-combustível" das pequenas usinas:** cerca de 13 TWh por ano (~2,5% da geração) vêm como um agregado de pequenas usinas térmicas, sem detalhe do combustível. Entram como não renováveis. Se parte for biomassa, a parcela renovável real é um pouco maior.
- **Biomassa:** o volume informado cai a partir de outubro de 2025, e desde maio de 2026 cerca de 72% das horas de biomassa vêm sem medição na fonte. A queda reflete a cobertura do dado, não necessariamente a geração.
- **Corte e geração verificada:** a geração verificada da apuração do ONS inclui usinas em teste. Por isso, o potencial pode diferir até ~3% do calculado pelo detalhamento por usina.
- **Formato dos números:** o Evidence formata números no padrão americano. Nos KPIs e textos, os números aparecem no padrão brasileiro. Nos gráficos e tabelas, os valores grandes aparecem sem separador de milhar, e os decimais usam ponto.

{@partial "rodape.md"}
