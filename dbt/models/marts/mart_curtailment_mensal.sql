-- Página "Desperdício": quanta energia eólica deixou de ser gerada por ordem do ONS, e por quê.
-- Fonte oficial: GNRa da apuração do ONS (D20). Grão: mês × subsistema × estado × motivo.
-- As meias-horas sem restrição entram com motivo 'SEM': elas somam na geração, não no corte.
with ultimo_dia as (
    select max(data) as data from {{ ref('fct_curtailment_semihorario') }}
)

select
    cast(date_trunc('month', c.data) as date)                       as mes,
    c.id_subsistema,
    s.subsistema,
    c.id_estado,
    coalesce(c.cod_razao, 'SEM')                                     as cod_razao,
    coalesce(r.razao, 'Sem restrição')                               as razao,
    coalesce(r.base_de_ressarcimento, false)                         as base_de_ressarcimento,
    count(distinct c.id_ons)                                         as conjuntos_ou_usinas,
    count(*)                                                         as meias_horas,
    count(*) filter (where c.fl_limitada)                            as meias_horas_limitadas,
    sum(c.energia_verificada_mwh) / 1000                             as geracao_verificada_gwh,
    sum(c.energia_cortada_mwh) / 1000                                as energia_cortada_gwh,
    last_day(min(c.data)) <= (select data from ultimo_dia)           as mes_completo
from {{ ref('fct_curtailment_semihorario') }} as c
join {{ ref('dim_subsistema') }} as s using (id_subsistema)
left join {{ ref('dim_razao_restricao') }} as r using (cod_razao)
group by all
