---
title: Demanda
hide_title: true
sidebar_position: 3
og:
  title: Como a carga de energia varia ao longo da semana e do ano?
  description: Carga diária por subsistema, e o que ela tem a ver com o corte de energia eólica. Dados públicos do ONS.
---

<script>
    // Eixo X de datas com meses em português: o Evidence formata datas em inglês (D21)
    const MESES = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez'];
    const rotuloMes = (v) => {
        const d = new Date(v);
        return MESES[d.getUTCMonth()] + '/' + String(d.getUTCFullYear()).slice(2);
    };
    const eixoMes = { xAxis: { axisLabel: { formatter: rotuloMes } } };
    const SUBSISTEMAS = ['SE/CO', 'S', 'NE', 'N'];
</script>

<!--
  Fontes: ons.demanda = mart_demanda_diaria (carga por dia × subsistema, com o calendário);
          ons.curtailment_diario = mart_curtailment_diario (corte eólico por dia × subsistema × motivo).
  Carga em MWmed: a média da potência ao longo do dia. Brasil = soma dos subsistemas no dia.
  Estações pelo calendário do hemisfério sul (dim_data).
-->

```sql dias
select distinct data from ons.demanda order by data
```

```sql opcoes_subsistema
select distinct
    id_subsistema,
    case id_subsistema when 'SE' then 'SE/CO' else id_subsistema end as rotulo
from ons.demanda
order by rotulo
```

```sql filtrado
-- Carga por dia, somando os subsistemas escolhidos
select
    data,
    any_value(dia_semana)      as dia_semana,
    any_value(nome_dia_semana) as nome_dia_semana,
    any_value(fim_de_semana)   as fim_de_semana,
    any_value(estacao)         as estacao,
    sum(carga_mwmed)           as carga_mwmed
from ons.demanda
where data between '${inputs.periodo.start}' and '${inputs.periodo.end}'
  and id_subsistema like '${inputs.subsistema.value}'
group by data
```

```sql kpi
with pico as (select data, carga_mwmed from ${filtrado} order by carga_mwmed desc limit 1)
select
    replace(format('{:,.0f}', avg(f.carga_mwmed)), ',', '.')                                     as media_txt,
    (select replace(format('{:,.0f}', carga_mwmed), ',', '.') from pico)                          as pico_txt,
    (select strftime(data, '%d/%m/%Y') from pico)                                                 as pico_data,
    avg(f.carga_mwmed) filter (where f.fim_de_semana) / avg(f.carga_mwmed) filter (where not f.fim_de_semana) - 1
                                                                                                  as fds_vs_util
from ${filtrado} as f
```

```sql ano_a_ano
-- Mesmo intervalo do ano nos dois anos: de 1º de janeiro até o último dia com dado
with brasil as (
    select data, sum(carga_mwmed) as carga_mwmed
    from ons.demanda
    where id_subsistema like '${inputs.subsistema.value}'
    group by data
),
ultimo as (select max(data) as data from brasil)
select
    year((select data from ultimo))                                                               as ano,
    year((select data from ultimo)) - 1                                                           as ano_anterior,
    avg(carga_mwmed) filter (where year(data) = year((select data from ultimo)))
      / avg(carga_mwmed) filter (where year(data) = year((select data from ultimo)) - 1
                               and dayofyear(data) <= dayofyear((select data from ultimo))) - 1  as variacao
from brasil
```

```sql carga_tempo
-- Ignora o filtro de subsistema: compara os quatro
select
    date_trunc('${inputs.grao}', data)                                     as periodo,
    case id_subsistema when 'SE' then 'SE/CO' else id_subsistema end       as subsistema,
    avg(carga_mwmed) / 1000                                                as carga_mil_mwmed
from ons.demanda
where data between '${inputs.periodo.start}' and '${inputs.periodo.end}'
group by all
order by periodo
```

```sql dia_semana_ano
with anos as (select distinct cast(year(data) as varchar) as ano from ons.demanda),
dias as (select distinct dia_semana, nome_dia_semana from ons.demanda),
dados as (
    select dia_semana, cast(year(data) as varchar) as ano, avg(carga_mwmed) / 1000 as carga_mil_mwmed
    from ${filtrado}
    group by all
)
select d.dia_semana, d.nome_dia_semana, a.ano, x.carga_mil_mwmed
from dias as d
cross join anos as a
left join dados as x on x.dia_semana = d.dia_semana and x.ano = a.ano
order by d.dia_semana, a.ano
```

```sql estacao_subsistema
-- Ignora o filtro de subsistema: compara os quatro
select
    estacao,
    case id_subsistema when 'SE' then 'SE/CO' else id_subsistema end as subsistema,
    avg(carga_mwmed) / 1000                                           as carga_mil_mwmed
from ons.demanda
where data between '${inputs.periodo.start}' and '${inputs.periodo.end}'
group by estacao, id_subsistema
order by case estacao when 'verão' then 1 when 'outono' then 2 when 'inverno' then 3 else 4 end
```

```sql corte_dia_semana
-- Cruzamento com o curtailment: % do potencial eólico cortado por motivo energético, por dia da semana
select
    dia_semana,
    any_value(nome_dia_semana) as nome_dia_semana,
    sum(energia_cortada_gwh) filter (where cod_razao = 'ENE')
      / nullif(sum(geracao_verificada_gwh) + sum(energia_cortada_gwh), 0) as pct_energetico
from ons.curtailment_diario
where data between '${inputs.periodo.start}' and '${inputs.periodo.end}'
  and id_subsistema like '${inputs.subsistema.value}'
group by dia_semana
order by dia_semana
```

```sql historia
-- Números do texto: sempre Brasil, período inteiro
with b as (
    select data, any_value(fim_de_semana) as fds, sum(carga_mwmed) as c
    from ons.demanda
    group by data
),
corte as (
    select
        fim_de_semana,
        dia_semana,
        sum(energia_cortada_gwh) filter (where cod_razao = 'ENE')
          / nullif(sum(geracao_verificada_gwh) + sum(energia_cortada_gwh), 0) as pct
    from ons.curtailment_diario
    group by all
),
corte_util as (
    select
        sum(energia_cortada_gwh) filter (where cod_razao = 'ENE')
          / nullif(sum(geracao_verificada_gwh) + sum(energia_cortada_gwh), 0) as pct
    from ons.curtailment_diario
    where not fim_de_semana
),
carga_sub as (
    select
        sum(carga_mwmed) filter (where id_subsistema = 'SE') / sum(carga_mwmed) as pct_seco
    from ons.demanda
)
select
    format('{:.0f}', 100 * (1 - avg(c) filter (where fds) / avg(c) filter (where not fds))) || '%'   as queda_fds,
    (select format('{:.0f}', 100 * pct) || '%' from corte where dia_semana = 7)                      as corte_domingo,
    (select format('{:.0f}', 100 * pct) || '%' from corte where dia_semana = 6)                      as corte_sabado,
    (select format('{:.0f}', 100 * pct) || '%' from corte_util)                                      as corte_util,
    (select format('{:.0f}', 100 * pct_seco) || '%' from carga_sub)                                  as pct_seco
from b
```

```sql menores
with f as (
    select *, carga_mwmed / avg(carga_mwmed) over (partition by date_trunc('month', data)) - 1 as desvio_mes
    from ${filtrado}
)
select
    strftime(data, '%d/%m/%Y')                               as data_txt,
    nome_dia_semana,
    estacao,
    round(carga_mwmed)                                       as carga_mwmed,
    desvio_mes
from f
order by carga_mwmed
limit 10
```

# Como a carga de energia varia ao longo da semana e do ano?

O corte por motivo energético acontece quando há geração disponível e não há consumo para absorvê-la. Esta página mostra quando a carga cai.

<Dropdown name=subsistema title="Subsistema" data={opcoes_subsistema} value=id_subsistema label=rotulo defaultValue="%">
    <DropdownOption value="%" valueLabel="Todos" />
</Dropdown>

<DateRange name=periodo title="Período" data={dias} dates=data />

<ButtonGroup name=grao title="Agrupar por">
    <ButtonGroupItem valueLabel="Dia" value="day" />
    <ButtonGroupItem valueLabel="Semana" value="week" default />
    <ButtonGroupItem valueLabel="Mês" value="month" />
</ButtonGroup>

<Grid cols=2>
    <BigValue
        data={kpi}
        value=media_txt
        title="Carga média (MWmed)"
        description="Média diária da carga no período e subsistema escolhidos. MWmed é a potência média ao longo do dia."
    />
    <BigValue
        data={kpi}
        value=pico_txt
        title="Maior carga · {kpi[0].pico_data}"
        description="Dia de maior carga média no período e subsistema escolhidos, em MWmed."
    />
    <BigValue
        data={kpi}
        value=fds_vs_util
        title="Fim de semana vs dia útil"
        fmt='+0%;-0%'
        description="Carga média de sábados e domingos comparada à dos dias úteis."
    />
    <BigValue
        data={ano_a_ano}
        value=variacao
        title="{ano_a_ano[0].ano} vs {ano_a_ano[0].ano_anterior}"
        fmt='+0%;-0%'
        description="Carga média de 1º de janeiro até o último dia com dado, comparada ao mesmo intervalo do ano anterior."
    />
</Grid>

O Sudeste/Centro-Oeste concentra a maior parte da carga do país: {historia[0].pct_seco} do total.

<LineChart
    data={carga_tempo}
    x=periodo
    y=carga_mil_mwmed
    series=subsistema
    title="Carga por subsistema"
    subtitle="mil MWmed · média do dia, da semana ou do mês · segue só o filtro de período"
    yFmt='0.0'
    yMin=0
    seriesOrder={SUBSISTEMAS}
    echartsOptions={eixoMes}
/>

Aos sábados e domingos, a carga do país cai cerca de {historia[0].queda_fds} em relação aos dias úteis.

<BarChart
    data={dia_semana_ano}
    x=nome_dia_semana
    y=carga_mil_mwmed
    series=ano
    type=grouped
    title="Carga média por dia da semana"
    subtitle="mil MWmed"
    yFmt='0.0'
    colorPalette=anos
    sort=false
/>

É nesses dias que mais sobra energia. Aos domingos, {historia[0].corte_domingo} do potencial eólico foi cortado por motivo energético; aos sábados, {historia[0].corte_sabado}; nos dias úteis, {historia[0].corte_util}.

<BarChart
    data={corte_dia_semana}
    x=nome_dia_semana
    y=pct_energetico
    title="Potencial eólico cortado por motivo energético, por dia da semana"
    subtitle="% do potencial · energia cortada por motivo energético ÷ (geração verificada + energia cortada)"
    yFmt=pct0
    fillColor=accent
    sort=false
/>

<BarChart
    data={estacao_subsistema}
    x=estacao
    y=carga_mil_mwmed
    series=subsistema
    type=grouped
    title="Carga média por estação"
    subtitle="mil MWmed · segue só o filtro de período"
    yFmt='0.0'
    seriesOrder={SUBSISTEMAS}
    sort=false
/>

### Os 10 dias de menor carga

<DataTable data={menores} rows=10>
    <Column id=data_txt title="Data" />
    <Column id=nome_dia_semana title="Dia" />
    <Column id=estacao title="Estação" />
    <Column id=carga_mwmed title="MWmed" fmt='0' />
    <Column id=desvio_mes title="vs média do mês" fmt='+0%;-0%' />
</DataTable>

[← Volte ao curtailment](/curtailment) e compare com os meses de mais corte energético.

{@partial "rodape.md"}
