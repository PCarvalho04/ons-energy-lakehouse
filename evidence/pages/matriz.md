---
title: Matriz energética
hide_title: true
sidebar_position: 2
og:
  title: De onde vem a eletricidade do Brasil, e quanto dela é renovável?
  description: Geração por fonte nos quatro subsistemas do SIN, com dados públicos do ONS desde abril de 2024.
---

<script>
    // Eixo X de datas com meses em português: o Evidence formata datas em inglês (D21)
    const MESES = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez'];
    const rotuloMes = (v) => {
        const d = new Date(v);
        return MESES[d.getUTCMonth()] + '/' + String(d.getUTCFullYear()).slice(2);
    };
    const eixoMes = { xAxis: { axisLabel: { formatter: rotuloMes } } };
    const CATEGORIAS = ['Hidráulica', 'Eólica', 'Solar', 'Biomassa', 'Nuclear', 'Térmica não renovável'];
</script>

<!--
  Fonte: ons.matriz = mart_matriz_mensal (geração verificada por usina, agregada por mês × subsistema × fonte).
  categoria: as 6 cores fixas do site (seeds/fontes.csv). Só meses completos.
  Comparações "vs 2024" usam, em 2024, só os meses do ano presentes no período filtrado (sazonalidade).
-->

```sql meses
select distinct mes from ons.matriz where mes_completo order by mes
```

```sql filtrado
select *
from ons.matriz
where mes_completo
  and mes between '${inputs.periodo.start}' and '${inputs.periodo.end}'
  and id_subsistema like '${inputs.subsistema}'
```

```sql kpi
with periodo as (
    select
        sum(energia_gwh) filter (where renovavel) / sum(energia_gwh)                          as pct_renovavel,
        sum(energia_gwh) / 1000                                                               as total_twh,
        sum(energia_gwh) filter (where categoria in ('Eólica', 'Solar')) / sum(energia_gwh)   as pct_eol_sol,
        sum(energia_gwh) filter (where categoria = 'Hidráulica') / sum(energia_gwh)           as pct_hidro
    from ${filtrado}
),
base_2024 as (
    select
        sum(energia_gwh) filter (where categoria in ('Eólica', 'Solar')) / sum(energia_gwh)   as pct_eol_sol,
        sum(energia_gwh) filter (where categoria = 'Hidráulica') / sum(energia_gwh)           as pct_hidro
    from ons.matriz
    where year(mes) = 2024
      and id_subsistema like '${inputs.subsistema}'
      and month(mes) in (select distinct month(mes) from ${filtrado})
)
select
    p.pct_renovavel,
    replace(format('{:,.0f}', p.total_twh), ',', '.')   as total_txt,
    p.pct_eol_sol,
    100 * (p.pct_eol_sol - b.pct_eol_sol)                as delta_eol_sol,
    p.pct_hidro,
    100 * (p.pct_hidro - b.pct_hidro)                    as delta_hidro
from periodo as p, base_2024 as b
```

```sql por_fonte
-- Todas as categorias em todos os meses (com zero), para cada fonte manter a mesma cor qualquer que seja o filtro
with categorias as (select distinct categoria from ons.matriz),
meses_filtro as (select distinct mes from ${filtrado})
select
    m.mes,
    c.categoria,
    coalesce(sum(f.energia_gwh), 0) / 1000 as twh
from meses_filtro as m
cross join categorias as c
left join ${filtrado} as f on f.mes = m.mes and f.categoria = c.categoria
group by m.mes, c.categoria
order by m.mes
```

```sql renovavel_mensal
select
    mes,
    sum(energia_gwh) filter (where renovavel) / sum(energia_gwh) as pct_renovavel
from ${filtrado}
group by mes
order by mes
```

```sql por_subsistema
-- Ignora o filtro de subsistema: compara os quatro
with categorias as (select distinct categoria from ons.matriz),
subs as (select distinct id_subsistema from ons.matriz),
dados as (
    select id_subsistema, categoria, sum(energia_gwh) as gwh
    from ons.matriz
    where mes_completo
      and mes between '${inputs.periodo.start}' and '${inputs.periodo.end}'
    group by all
)
select
    case s.id_subsistema when 'SE' then 'SE/CO' else s.id_subsistema end as subsistema,
    c.categoria,
    coalesce(d.gwh, 0) as gwh
from subs as s
cross join categorias as c
left join dados as d on d.id_subsistema = s.id_subsistema and d.categoria = c.categoria
order by case s.id_subsistema when 'N' then 1 when 'SE' then 2 when 'S' then 3 else 4 end
```

```sql fonte_ano
-- Anos com menos de 12 meses completos levam asterisco
with anos as (
    select year(mes) as ano, count(distinct mes) < 12 as parcial
    from ons.matriz
    where mes_completo
    group by 1
)
pivot (
    select
        f.categoria as "Fonte",
        case when bool_or(f.renovavel) over (partition by f.categoria) then 'sim' else 'não' end as "Renovável",
        cast(a.ano as varchar) || case when a.parcial then '*' else '' end as ano,
        f.energia_gwh / 1000 as twh,
        case f.categoria when 'Hidráulica' then 1 when 'Eólica' then 2 when 'Solar' then 3
                         when 'Biomassa' then 4 when 'Nuclear' then 5 else 6 end as ordem
    from ons.matriz as f
    join anos as a on a.ano = year(f.mes)
    where f.mes_completo
      and f.id_subsistema like '${inputs.subsistema}'
)
on ano
using round(sum(twh), 1)
group by ordem, "Fonte", "Renovável"
order by ordem
```

```sql historia
-- Números do texto: sempre Brasil, abril a novembro de cada ano (os meses presentes em todos os anos)
with t as (
    select
        year(mes) as ano,
        sum(energia_gwh) filter (where renovavel) / sum(energia_gwh)                          as renov,
        sum(energia_gwh) filter (where categoria = 'Hidráulica') / sum(energia_gwh)           as hidro,
        sum(energia_gwh) filter (where categoria in ('Eólica', 'Solar')) / sum(energia_gwh)   as eol_sol,
        sum(energia_gwh) filter (where categoria = 'Solar') / sum(energia_gwh)                as solar,
        sum(energia_gwh) filter (where categoria = 'Eólica') / sum(energia_gwh)               as eolica
    from ons.matriz
    where mes_completo and month(mes) between 4 and 11
    group by 1
),
ult as (select max(ano) as ano from t)
select
    max(ano)                                                                                     as ano_atual,
    format('{:.0f}', 100 * min(renov)) || '%'                                                    as renov_min,
    format('{:.0f}', 100 * max(renov)) || '%'                                                    as renov_max,
    (select format('{:.0f}', 100 * sum(energia_gwh) filter (where categoria = 'Hidráulica') / sum(energia_gwh)) || '%'
       from ons.matriz where mes_completo)                                                       as hidro_media,
    format('{:.0f}', 100 * max(eol_sol) filter (where ano = 2024)) || '%'                        as eol_sol_2024,
    format('{:.0f}', 100 * max(eol_sol) filter (where ano = (select ano from ult))) || '%'       as eol_sol_atual,
    format('{:.0f}', 100 * max(solar) filter (where ano = 2024)) || '%'                          as solar_2024,
    format('{:.0f}', 100 * max(solar) filter (where ano = (select ano from ult))) || '%'         as solar_atual,
    format('{:.0f}', 100 * max(eolica) filter (where ano = (select ano from ult) - 1)) || '%'    as eolica_anterior,
    format('{:.0f}', 100 * max(eolica) filter (where ano = (select ano from ult))) || '%'        as eolica_atual
from t
```

```sql sazonal
-- Média da parcela renovável por mês do ano, Brasil
with m as (
    select mes, sum(energia_gwh) filter (where renovavel) / sum(energia_gwh) as r
    from ons.matriz
    where mes_completo
    group by mes
),
por_mes as (select month(mes) as m, avg(r) as r from m group by 1)
select
    format('{:.0f}', 100 * avg(r) filter (where m between 1 and 5)) || '%'   as umido,
    format('{:.0f}', 100 * avg(r) filter (where m in (9, 10))) || '%'        as seco
from por_mes
```

```sql nordeste
with t as (
    select
        sum(energia_gwh) filter (where id_subsistema = 'NE' and categoria = 'Eólica')
            / sum(energia_gwh) filter (where id_subsistema = 'NE')            as eolica_no_ne,
        sum(energia_gwh) filter (where id_subsistema = 'NE' and categoria = 'Eólica')
            / sum(energia_gwh) filter (where categoria = 'Eólica')            as ne_da_eolica
    from ons.matriz
    where mes_completo
)
select
    format('{:.0f}', 100 * eolica_no_ne) || '%' as eolica_no_ne,
    format('{:.0f}', 100 * ne_da_eolica) || '%' as ne_da_eolica
from t
```

# De onde vem a eletricidade do Brasil, e quanto dela é renovável?

Geração mensal por fonte nos quatro subsistemas do SIN: Norte, Nordeste, Sudeste/Centro-Oeste e Sul.

<ButtonGroup name=subsistema title="Subsistema">
    <ButtonGroupItem valueLabel="Brasil" value="%" default />
    <ButtonGroupItem valueLabel="N" value="N" />
    <ButtonGroupItem valueLabel="NE" value="NE" />
    <ButtonGroupItem valueLabel="SE/CO" value="SE" />
    <ButtonGroupItem valueLabel="S" value="S" />
</ButtonGroup>

<DateRange name=periodo title="Período" data={meses} dates=mes />

<Grid cols=2>
    <BigValue
        data={kpi}
        value=pct_renovavel
        title="Geração renovável"
        fmt=pct0
        description="Hidráulica, eólica, solar e biomassa ÷ geração total, no período e subsistema filtrados."
    />
    <BigValue
        data={kpi}
        value=total_txt
        title="Geração total (TWh)"
        description="Geração verificada das usinas despachadas pelo ONS no período."
    />
    <BigValue
        data={kpi}
        value=pct_eol_sol
        title="Eólica + solar"
        fmt=pct0
        comparison=delta_eol_sol
        comparisonFmt='+0" p.p.";-0" p.p."'
        comparisonTitle="vs 2024"
        description="Parcela da geração. A comparação usa os mesmos meses do ano em 2024."
    />
    <BigValue
        data={kpi}
        value=pct_hidro
        title="Hidráulica"
        fmt=pct0
        comparison=delta_hidro
        comparisonFmt='+0" p.p.";-0" p.p."'
        neutralMin=-1
        neutralMax=1
        comparisonTitle="vs 2024"
        description="Parcela da geração. A comparação usa os mesmos meses do ano em 2024."
    />
</Grid>

A matriz é majoritariamente renovável, com a hidráulica como base: cerca de {historia[0].hidro_media} da geração. Eólica e solar foram de {historia[0].eol_sol_2024} para {historia[0].eol_sol_atual} da geração entre abril e novembro. O crescimento veio da solar, de {historia[0].solar_2024} para {historia[0].solar_atual}. A parcela eólica caiu de {historia[0].eolica_anterior} para {historia[0].eolica_atual} em {historia[0].ano_atual}, o ano em que o [corte de geração eólica](/curtailment) chegou a um quinto do potencial.

<AreaChart
    data={por_fonte}
    x=mes
    y=twh
    series=categoria
    type=stacked
    title="Geração por fonte"
    subtitle="TWh por mês"
    yFmt='0.0'
    colorPalette=fontes
    seriesOrder={CATEGORIAS}
    echartsOptions={eixoMes}
/>

A parcela renovável acompanha as estações: fica em torno de {sazonal[0].umido} de janeiro a maio, no período úmido, e cai para cerca de {sazonal[0].seco} em setembro e outubro, no período seco, quando as térmicas ganham espaço.

<LineChart
    data={renovavel_mensal}
    x=mes
    y=pct_renovavel
    title="Parcela renovável da geração"
    subtitle="% por mês"
    yFmt=pct0
    yMin=0
    yMax=1
    lineColor=positive
    echartsOptions={eixoMes}
/>

Cada região depende de fontes diferentes. O Nordeste é o único subsistema em que a hidráulica não é a principal fonte: {nordeste[0].eolica_no_ne} da geração de lá é eólica, e ele concentra {nordeste[0].ne_da_eolica} da geração eólica do país. É lá que acontece a maior parte do curtailment.

<BarChart
    data={por_subsistema}
    x=subsistema
    y=gwh
    series=categoria
    type=stacked100
    swapXY=true
    title="Fontes por subsistema"
    subtitle="% da geração no período · segue só o filtro de período"
    colorPalette=fontes
    seriesOrder={CATEGORIAS}
    sort=false
/>

### Geração por fonte e ano

<DataTable data={fonte_ano} rows=10>
    <Column id=Fonte />
    {#each Object.keys(fonte_ano[0] ?? {}).filter((k) => /^\d{4}/.test(k)) as ano}
        <Column id={ano} title={ano} fmt='0.0' />
    {/each}
    <Column id=Renovável />
</DataTable>

<div class="text-sm text-base-content-muted">

\* Ano parcial: 2024 começa em abril; o ano corrente vai até o último mês completo. Valores em TWh. A solar inclui a micro e minigeração distribuída (painéis em telhados), que o ONS publica agregada por estado. Mais detalhes na [metodologia](/metodologia).

A queda da biomassa reflete a cobertura do dado, não necessariamente a geração: desde maio de 2026, cerca de 72% das horas de biomassa vêm sem medição na fonte, e o volume informado já cai a partir de outubro de 2025.

</div>

{@partial "rodape.md"}
