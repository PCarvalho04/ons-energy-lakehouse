-- Página "Matriz": de onde vem a energia, por mês, subsistema e fonte.
with ultimo_dia as (
    select max(data) as data from {{ ref('fct_geracao_horaria') }}
)

select
    cast(date_trunc('month', g.data) as date)                       as mes,
    g.id_subsistema,
    s.subsistema,
    f.fonte,
    f.grupo,
    f.categoria,
    f.renovavel,
    sum(g.energia_mwh) / 1000                                        as energia_gwh,
    count(*)                                                         as horas_usina,
    count(*) filter (where g.val_geracao_mwmed is null)              as horas_sem_medicao,
    -- O mês corrente está incompleto: o site precisa saber para não comparar com meses fechados
    last_day(min(g.data)) <= (select data from ultimo_dia)           as mes_completo
from {{ ref('fct_geracao_horaria') }} as g
join {{ ref('dim_fonte') }} as f using (combustivel)
join {{ ref('dim_subsistema') }} as s using (id_subsistema)
group by all
