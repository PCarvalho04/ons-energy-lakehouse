-- Reconciliação entre as duas fontes do ONS (D20), nos pares conjunto × meia-hora que existem nas duas
-- e só em meses consolidados: a RO-AO.BR.13 dá 90 dias para revisões, e meses recentes ainda mudam.
--
-- Referência: o agregado tem que bater com a soma da estimada das usinas do conjunto (tolerância 0,5%).
-- GNRa: diferenças pequenas são esperadas porque a geração verificada do agregado inclui usinas em teste
-- (dicionário do ONS); acima de 3% indicaria mudança de método.
{{ config(severity='warn') }}
with detalhe as (
    select id_ons_agregado as id_ons, din_instante,
           sum(val_geracao_estimada_mwmed) as referencia,
           greatest(sum(val_geracao_estimada_mwmed) - sum(val_geracao_verificada_mwmed), 0) as gnra
    from {{ ref('fct_coff_eolica_semihoraria') }}
    group by 1, 2
),

consolidado as (
    select max(data) - interval 90 day as ate from {{ ref('fct_curtailment_semihorario') }}
),

por_mes as (
    select cast(date_trunc('month', c.data) as date) as mes,
           sum(c.val_geracao_referencia_mwmed) as referencia_oficial, sum(d.referencia) as referencia_detalhe,
           sum(c.val_gnra_mwmed) as gnra_oficial, sum(d.gnra) as gnra_detalhe
    from {{ ref('fct_curtailment_semihorario') }} as c
    join detalhe as d using (id_ons, din_instante)
    where c.fl_limitada
    group by 1
)

select mes,
       round(100 * (referencia_detalhe / referencia_oficial - 1), 2) as diferenca_referencia_pct,
       round(100 * (gnra_detalhe / gnra_oficial - 1), 2) as diferenca_gnra_pct
from por_mes
where last_day(mes) < (select ate from consolidado)
  and (abs(referencia_detalhe / referencia_oficial - 1) > 0.005 or abs(gnra_detalhe / gnra_oficial - 1) > 0.03)
