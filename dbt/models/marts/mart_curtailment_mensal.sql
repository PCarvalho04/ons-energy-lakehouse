-- Página "Desperdício" (provisória): com que frequência as eólicas são limitadas, por mês, subsistema e estado.
-- A energia cortada em MWh fica de fora até a fórmula ser validada na RO-AO.BR.13 (docs/06).
-- Não interpretar estimada − verificada como energia cortada: a estimada vem da curva vento × potência.
with ultimo_dia as (
    select max(data) as data from {{ ref('fct_coff_eolica_semihoraria') }}
)

select
    cast(date_trunc('month', c.data) as date)                        as mes,
    c.id_subsistema,
    s.subsistema,
    c.id_estado,
    count(distinct c.id_ons)                                         as usinas,
    count(*)                                                         as meias_horas,
    count(*) filter (where c.fl_geracao_restrita)                    as meias_horas_restritas,
    round(100.0 * count(*) filter (where c.fl_geracao_restrita) / count(*), 2) as pct_restrita,
    sum(c.energia_verificada_mwh) / 1000                             as geracao_verificada_gwh,
    sum(c.val_geracao_estimada_mwmed * 0.5) / 1000                   as geracao_estimada_gwh,
    last_day(min(c.data)) <= (select data from ultimo_dia)           as mes_completo
from {{ ref('fct_coff_eolica_semihoraria') }} as c
join {{ ref('dim_subsistema') }} as s using (id_subsistema)
group by all
