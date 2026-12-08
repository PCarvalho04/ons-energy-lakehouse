---
title: Curtailment eólico
hide_title: true
sidebar_position: 1
og:
  title: Quanto do potencial eólico o Brasil deixa de gerar?
  description: Desde 2024, a parcela do potencial eólico cortada por ordem do ONS dobrou, e o motivo mudou. Dados públicos do ONS.
---

<script>
    // Eixo X de datas com meses em português: o Evidence formata datas em inglês (D21)
    const MESES = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez'];
    const rotuloMes = (v) => {
        const d = new Date(v);
        return MESES[d.getUTCMonth()] + '/' + String(d.getUTCFullYear()).slice(2);
    };
    const eixoMes = { xAxis: { axisLabel: { formatter: rotuloMes } } };
</script>


<!--
  Fonte: ons.curtailment = mart_curtailment_mensal (GNRa oficial do ONS, D20).
  Grão: mês × subsistema × estado × motivo; as meias-horas sem restrição vêm com cod_razao = 'SEM'.
  Potencial = geração verificada + energia cortada. Só meses completos.
  Números: a formatação do Evidence é en-US; textos e KPIs em GWh usam strings já formatadas em pt-BR (D21).
-->

```sql meses
select distinct mes from ons.curtailment where mes_completo order by mes
```

```sql subsistemas
select distinct subsistema from ons.curtailment order by subsistema
```

```sql ufs
select distinct id_estado as uf
from ons.curtailment
where subsistema like '${inputs.subsistema.value}'
order by uf
```

```sql filtrado
select *
from ons.curtailment
where mes_completo
  and mes between '${inputs.periodo.start}' and '${inputs.periodo.end}'
  and subsistema like '${inputs.subsistema.value}'
  and id_estado like '${inputs.uf.value}'
```

```sql kpi
with periodo as (
    select
        sum(energia_cortada_gwh) as cortada_gwh,
        sum(energia_cortada_gwh) / nullif(sum(geracao_verificada_gwh) + sum(energia_cortada_gwh), 0) as pct_perdido,
        sum(energia_cortada_gwh) filter (where cod_razao = 'ENE') / nullif(sum(energia_cortada_gwh), 0) as pct_energetico
    from ${filtrado}
),
base_2024 as (
    select sum(energia_cortada_gwh) / nullif(sum(geracao_verificada_gwh) + sum(energia_cortada_gwh), 0) as pct_perdido
    from ons.curtailment
    where year(mes) = 2024
      and subsistema like '${inputs.subsistema.value}'
      and id_estado like '${inputs.uf.value}'
)
select
    p.pct_perdido,
    100 * (p.pct_perdido - b.pct_perdido)                    as delta_pp_2024,
    replace(format('{:,.0f}', p.cortada_gwh), ',', '.')      as cortada_txt,
    p.pct_energetico
from periodo as p, base_2024 as b
```

```sql por_ano_subsistema_fixo
-- Sem filtros: os KPIs fixos e o texto citam sempre o mesmo recorte
select
    year(mes) as ano,
    subsistema,
    sum(energia_cortada_gwh) as cortada_gwh,
    sum(energia_cortada_gwh) / nullif(sum(geracao_verificada_gwh) + sum(energia_cortada_gwh), 0) as pct_perdido
from ons.curtailment
where mes_completo
group by all
```

```sql sul
-- Evento: os conjuntos Santa Vitória do Palmar e Marmeleiro 2 (RS) ficaram desligados de 06/08 a 01/11/2026
-- por indisponibilidade externa (dsc_restricao do ONS: desligamento da LT 525 kV Povo Novo / Marmeleiro C2, D22). No RS, quase todo o corte por esse motivo em 2026 vem desse evento,
-- e a geração verificada nessas meias-horas foi zero: tirá-lo do numerador e do denominador dá o Sul "sem o evento".
with ultimo as (select max(ano) as ano from ${por_ano_subsistema_fixo}),
evento as (
    select sum(energia_cortada_gwh) as gwh
    from ons.curtailment
    where mes_completo
      and id_estado = 'RS' and cod_razao = 'REL'
      and mes between '2026-08-01' and '2026-11-01'
)
select
    a.ano,
    a.pct_perdido,
    100 * (a.pct_perdido - b.pct_perdido)                     as delta_pp_2024,
    format('{:.0f}', 100 * b.pct_perdido) || '%'              as pct_2024_txt,
    format('{:.0f}', 100 * a.pct_perdido) || '%'              as pct_txt,
    replace(format('{:,.0f}', a.cortada_gwh), ',', '.')       as sul_gwh_txt,
    replace(format('{:,.0f}', ne.cortada_gwh), ',', '.')      as ne_gwh_txt,
    format('{:.0f}', 100 * e.gwh / a.cortada_gwh) || '%'      as pct_evento_txt,
    format('{:.0f}', 100 * (a.cortada_gwh - e.gwh) / (a.cortada_gwh / a.pct_perdido - e.gwh)) || '%'
                                                              as pct_sem_evento_txt
from ${por_ano_subsistema_fixo} as a
cross join evento as e
join ${por_ano_subsistema_fixo} as b  on b.subsistema = a.subsistema and b.ano = 2024
join ${por_ano_subsistema_fixo} as ne on ne.subsistema = 'Nordeste' and ne.ano = a.ano
where a.subsistema = 'Sul' and a.ano = (select ano from ultimo)
```

```sql historia
-- Números do texto: sempre Brasil, ano a ano, sem filtros
with ano as (
    select
        year(mes) as ano,
        sum(energia_cortada_gwh) / nullif(sum(geracao_verificada_gwh) + sum(energia_cortada_gwh), 0) as pct_perdido,
        sum(energia_cortada_gwh) filter (where cod_razao = 'CNF') / nullif(sum(energia_cortada_gwh), 0) as pct_cnf,
        sum(energia_cortada_gwh) filter (where cod_razao = 'ENE') / nullif(sum(energia_cortada_gwh), 0) as pct_ene
    from ons.curtailment
    where mes_completo
    group by 1
)
select
    format('{:.0f}', 100 * max(pct_perdido) filter (where ano = 2024)) || '%'                         as pct_2024,
    format('{:.0f}', 100 * max(pct_perdido) filter (where ano = 2025)) || '%'                         as pct_2025,
    format('{:.0f}', 100 * max(pct_perdido) filter (where ano = (select max(ano) from ano))) || '%'   as pct_atual,
    format('{:.0f}', 100 * max(pct_cnf) filter (where ano = 2024)) || '%'                             as cnf_2024,
    format('{:.0f}', 100 * max(pct_ene) filter (where ano = (select max(ano) from ano))) || '%'       as ene_atual,
    max(ano)                                                                                         as ano_atual
from ano
```

```sql pct_mensal
select
    mes,
    sum(energia_cortada_gwh) / nullif(sum(geracao_verificada_gwh) + sum(energia_cortada_gwh), 0) as pct_perdido
from ${filtrado}
group by mes
order by mes
```

```sql gerada_cortada
with t as (
    select mes, 'Gerada' as tipo, sum(geracao_verificada_gwh) as gwh from ${filtrado} group by mes
    union all
    select mes, 'Cortada' as tipo, sum(energia_cortada_gwh) as gwh from ${filtrado} group by mes
)
select *
from t
order by mes, tipo desc
```

```sql corte_motivo
-- Todos os motivos com corte no histórico entram em todos os meses (com zero),
-- para cada motivo manter a mesma cor qualquer que seja o filtro
with motivos as (
    select razao, min(cod_razao) as cod_razao
    from ons.curtailment
    where cod_razao <> 'SEM' and energia_cortada_gwh > 0
    group by razao
),
meses_filtro as (select distinct mes from ${filtrado})
select
    m.mes,
    mo.razao,
    coalesce(sum(f.energia_cortada_gwh), 0) as gwh
from meses_filtro as m
cross join motivos as mo
left join ${filtrado} as f on f.mes = m.mes and f.cod_razao = mo.cod_razao
group by m.mes, mo.razao, mo.cod_razao
order by m.mes, case mo.cod_razao when 'ENE' then 1 when 'CNF' then 2 when 'REL' then 3 else 4 end
```

```sql subsistema_ano
-- Sem o filtro de subsistema e estado: compara os quatro subsistemas
with anos as (select distinct cast(year(mes) as varchar) as ano from ons.curtailment where mes_completo),
dados as (
    select
        case id_subsistema when 'SE' then 'SE/CO' else id_subsistema end as subsistema,
        cast(year(mes) as varchar) as ano,
        sum(energia_cortada_gwh) / nullif(sum(geracao_verificada_gwh) + sum(energia_cortada_gwh), 0) as pct_perdido
    from ons.curtailment
    where mes_completo
      and mes between '${inputs.periodo.start}' and '${inputs.periodo.end}'
    group by all
),
subs as (select distinct case id_subsistema when 'SE' then 'SE/CO' else id_subsistema end as subsistema from ons.curtailment)
select s.subsistema, a.ano, d.pct_perdido
from subs as s
cross join anos as a
left join dados as d using (subsistema, ano)
order by s.subsistema, a.ano
```

```sql por_estado
with base as (
    select
        id_estado as uf,
        subsistema,
        year(mes) as ano,
        cod_razao,
        razao,
        sum(energia_cortada_gwh)    as cortada_gwh,
        sum(geracao_verificada_gwh) as verificada_gwh
    from ${filtrado}
    group by all
),
total as (
    select
        uf,
        any_value(subsistema) as subsistema,
        sum(cortada_gwh) as cortada_gwh,
        sum(cortada_gwh) / nullif(sum(verificada_gwh) + sum(cortada_gwh), 0) as pct_perdido,
        arg_max(razao, cortada_gwh) filter (where cod_razao <> 'SEM') as motivo_principal
    from base
    group by uf
),
por_ano as (
    select uf, ano, sum(cortada_gwh) / nullif(sum(verificada_gwh) + sum(cortada_gwh), 0) as pct
    from base
    group by all
),
ultimo as (select max(ano) as ano from base)
select
    t.uf,
    t.subsistema,
    round(t.cortada_gwh) as cortada_gwh,
    t.pct_perdido,
    t.motivo_principal,
    100 * (atual.pct - anterior.pct) as delta_pp
from total as t
left join por_ano as atual    on atual.uf = t.uf    and atual.ano = (select ano from ultimo)
left join por_ano as anterior on anterior.uf = t.uf and anterior.ano = (select ano from ultimo) - 1
order by t.cortada_gwh desc
```

# Quanto do potencial eólico o Brasil deixa de gerar?

Desde abril de 2024, o ONS registra quanto as usinas eólicas deixaram de gerar por ordem do operador. Esta página mede essa perda e mostra por que ela acontece.

<DateRange name=periodo title="Período" data={meses} dates=mes />

<Dropdown name=subsistema title="Subsistema" data={subsistemas} value=subsistema defaultValue="%">
    <DropdownOption value="%" valueLabel="Todos" />
</Dropdown>

<Dropdown name=uf title="Estado" data={ufs} value=uf defaultValue="%">
    <DropdownOption value="%" valueLabel="Todos" />
</Dropdown>

<Grid cols=2>
    <BigValue
        data={kpi}
        value=pct_perdido
        title="Potencial eólico perdido"
        fmt=pct0
        comparison=delta_pp_2024
        comparisonFmt='+0" p.p.";-0" p.p."'
        comparisonTitle="vs 2024"
        downIsGood=true
        description="Energia cortada ÷ (geração verificada + energia cortada), no período e recorte filtrados. A comparação usa o mesmo recorte em 2024 (abr a dez)."
    />
    <BigValue
        data={kpi}
        value=cortada_txt
        title="Energia cortada (GWh)"
        description="Soma da Geração Não Realizada Apurada (GNRa) no período."
    />
    <BigValue
        data={kpi}
        value=pct_energetico
        title="Corte por motivo energético"
        fmt=pct0
        description="Parcela do total cortado em que havia vento, mas não havia carga para absorver a energia."
    />
    <BigValue
        data={sul}
        value=pct_perdido
        title="Sul · potencial perdido {sul[0].ano}"
        fmt=pct0
        comparison=delta_pp_2024
        comparisonFmt='+0" p.p.";-0" p.p."'
        comparisonTitle="vs 2024"
        downIsGood=true
        description="Fixo: não segue os filtros. Em 2026, inclui o desligamento dos conjuntos Santa Vitória do Palmar e Marmeleiro 2 (RS), de agosto a novembro."
    />
</Grid>

<p class="text-sm text-base-content-muted mb-6">
No Sul, os {sul[0].pct_txt} de {sul[0].ano} equivalem a {sul[0].sul_gwh_txt} GWh cortados{#if sul[0].ano == 2026}, {sul[0].pct_evento_txt} deles num único evento no RS (veja abaixo){/if}. No Nordeste, foram {sul[0].ne_gwh_txt} GWh.
</p>

A perda dobrou: de cerca de {historia[0].pct_2024} do potencial em 2024 para {historia[0].pct_2025} em 2025 e {historia[0].pct_atual} em {historia[0].ano_atual}.

<LineChart
    data={pct_mensal}
    x=mes
    echartsOptions={eixoMes}
    y=pct_perdido
    title="Parcela do potencial eólico perdida, por mês"
    subtitle="% · energia cortada ÷ (geração verificada + energia cortada)"
    yFmt=pct0
    yAxisTitle=false
    lineColor=accent
    yMin=0
/>

Somadas, as duas faixas são o que as eólicas poderiam ter gerado. A faixa laranja é o que ficou parado por ordem do ONS.

<AreaChart
    data={gerada_cortada}
    x=mes
    echartsOptions={eixoMes}
    y=gwh
    series=tipo
    type=stacked
    title="Geração verificada e energia cortada"
    subtitle="GWh por mês"
    yFmt='0'
    colorPalette=geracao_corte
    seriesOrder={['Gerada', 'Cortada']}
/>

O motivo mudou. Em 2024, {historia[0].cnf_2024} do corte era por confiabilidade elétrica, ligada aos limites da rede. Em {historia[0].ano_atual}, {historia[0].ene_atual} foi por motivo energético: havia vento, mas não havia carga para absorver a energia.

<BarChart
    data={corte_motivo}
    x=mes
    echartsOptions={eixoMes}
    y=gwh
    series=razao
    type=stacked
    title="Energia cortada por motivo"
    subtitle="GWh por mês · o motivo parecer de acesso não teve corte no período"
    yFmt='0'
    colorPalette=motivos
    seriesOrder={['Energética', 'Confiabilidade elétrica', 'Indisponibilidade externa']}
/>

<Alert status=info>
Só os cortes por <b>indisponibilidade externa</b> dão direito a ressarcimento. Nos demais motivos, a perda fica com o gerador.
</Alert>

{#if sul[0].ano == 2026}

O Nordeste concentra o volume. No Sul, a parcela perdida foi de cerca de {sul[0].pct_2024_txt} em 2024 para {sul[0].pct_txt} em 2026, mas a maior parte veio de um único evento. Os conjuntos eólicos Santa Vitória do Palmar e Marmeleiro 2, no extremo sul do RS, ficaram desligados de 6 de agosto a 1º de novembro de 2026. Segundo o ONS, o motivo foi o desligamento da linha de transmissão de 525 kV Povo Novo – Marmeleiro (circuito 2). Juntos, os dois conjuntos somam cerca de 800 MW: havia vento, mas não havia linha para escoar a energia. Sem esse evento, o Sul teria perdido cerca de {sul[0].pct_sem_evento_txt} do potencial, uma alta puxada pelo motivo energético.

{:else}

O Nordeste concentra o volume. No Sul, a parcela perdida foi de cerca de {sul[0].pct_2024_txt} em 2024 para {sul[0].pct_txt} em {sul[0].ano}.

{/if}

<BarChart
    data={subsistema_ano}
    x=subsistema
    y=pct_perdido
    series=ano
    type=grouped
    swapXY=true
    title="Potencial perdido por subsistema e ano"
    subtitle="% do potencial · segue só o filtro de período"
    yFmt=pct0
    colorPalette=anos
    sort=false
/>

### Por estado

<DataTable data={por_estado} search=true rows=10>
    <Column id=uf title="UF" />
    <Column id=subsistema title="Subsist." />
    <Column id=cortada_gwh title="GWh cortados" fmt='0' />
    <Column id=pct_perdido title="% do potencial" fmt=pct0 contentType=colorscale />
    <Column id=motivo_principal title="Motivo principal" />
    <Column id=delta_pp title="Δ p.p. vs ano anterior" fmt='+0;-0' contentType=delta downIsGood=true />
</DataTable>

Se sobra energia, quando falta carga? [Veja a página de demanda →](/demanda)

{@partial "rodape.md"}
