---
title: Início
hide_title: true
sidebar_position: 0
og:
  title: O que os dados do ONS dizem sobre a energia do Brasil?
  description: Geração, desperdício e consumo de eletricidade no Brasil, com dados públicos do ONS desde abril de 2024.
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


```sql renovavel
select
    sum(energia_gwh) filter (where renovavel) / sum(energia_gwh) as pct_renovavel,
    min(year(mes)) || '–' || right(cast(max(year(mes)) as varchar), 2) as anos
from ons.matriz
where mes_completo and year(mes) >= 2025
```

```sql curtailment_ano
select
    year(mes) as ano,
    sum(energia_cortada_gwh) / nullif(sum(geracao_verificada_gwh) + sum(energia_cortada_gwh), 0) as pct_perdido
from ons.curtailment
where mes_completo
group by 1
```

```sql potencial
select
    a.pct_perdido,
    100 * (a.pct_perdido - b.pct_perdido) as delta_pp_2024,
    a.ano
from ${curtailment_ano} as a
join ${curtailment_ano} as b on b.ano = 2024
where a.ano = (select max(ano) from ${curtailment_ano})
```

```sql carga
with brasil as (
    select data, sum(carga_mwmed) as carga_mwmed
    from ons.demanda
    group by data
)
select
    replace(format('{:,.0f}', avg(carga_mwmed)), ',', '.') as carga_txt,
    max(year(data)) as ano
from brasil
where year(data) = (select max(year(data)) from brasil)
```

```sql pct_mensal
select
    mes,
    sum(energia_cortada_gwh) / nullif(sum(geracao_verificada_gwh) + sum(energia_cortada_gwh), 0) as pct_perdido
from ons.curtailment
where mes_completo
group by mes
order by mes
```

```sql periodo
select
    ['janeiro','fevereiro','março','abril','maio','junho','julho','agosto','setembro','outubro','novembro','dezembro'][month(max(mes))]
        || ' de ' || year(max(mes)) as ate
from ons.curtailment
where mes_completo
```

# O que os dados do ONS dizem sobre a energia do Brasil?

Três perguntas sobre geração, desperdício e consumo de eletricidade, respondidas com dados públicos do ONS de abril de 2024 a {periodo[0].ate}.

<Grid cols=2>
    <BigValue
        data={renovavel}
        value=pct_renovavel
        title="Geração renovável · {renovavel[0].anos}"
        fmt=pct0
    />
    <BigValue
        data={potencial}
        value=pct_perdido
        title="Potencial eólico perdido · {potencial[0].ano}"
        fmt=pct0
        comparison=delta_pp_2024
        comparisonFmt='+0" p.p.";-0" p.p."'
        comparisonTitle="vs 2024"
        downIsGood=true
        link="/curtailment"
    />
    <BigValue
        data={carga}
        value=carga_txt
        title="Carga média · {carga[0].ano} (MWmed)"
    />
</Grid>

Destaque: as eólicas deixaram de gerar cerca de um quinto do que poderiam em 2025 e 2026.

<LineChart
    data={pct_mensal}
    x=mes
    echartsOptions={eixoMes}
    y=pct_perdido
    title="Parcela do potencial eólico perdida, por mês"
    yFmt=pct0
    lineColor=accent
    yMin=0
    chartAreaHeight=150
/>

## Três perguntas

**01 · Curtailment**<br/>
[Quanto do potencial eólico o Brasil deixa de gerar? →](/curtailment)<br/>
A perda dobrou desde 2024, e o motivo mudou.

**02 · Matriz** <span class="text-base-content-muted">(em construção)</span><br/>
De onde vem a eletricidade do Brasil, e quanto dela é renovável?<br/>
Geração por fonte e por subsistema.

**03 · Demanda** <span class="text-base-content-muted">(em construção)</span><br/>
Como a carga de energia varia ao longo da semana e do ano?<br/>
Quando o consumo cai, a energia sobra.

## Como o site é feito

1. **Ingestão:** um script Python baixa, de forma incremental, os arquivos Parquet que o ONS publica num bucket S3 público e guarda o dado bruto na camada bronze (MinIO, compatível com S3).
2. **Tratamento:** jobs PySpark limpam e padronizam o dado em tabelas Delta Lake na camada silver, processando só os meses novos ou alterados.
3. **Modelagem:** o dbt, sobre o DuckDB, monta um star schema e as tabelas de cada página na camada gold, com 73 testes de qualidade. A energia cortada reproduz a apuração oficial do ONS.
4. **Infraestrutura:** os buckets e os usuários com permissão mínima são criados com Terraform.
5. **Site:** páginas em Markdown e SQL no Evidence, compiladas num site estático e publicadas no GitHub Pages pelo GitHub Actions.

{@partial "rodape.md"}
