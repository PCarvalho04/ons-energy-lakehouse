-- Página "Consumo": carga por dia e subsistema, com o calendário para perfis por dia da semana e estação.
-- A fonte é diária: não há perfil por hora.
select
    c.data,
    c.id_subsistema,
    s.subsistema,
    c.carga_mwmed,
    c.energia_mwh / 1000          as energia_gwh,
    d.ano,
    d.mes,
    d.inicio_mes,
    d.dia_semana,
    d.nome_dia_semana,
    d.fim_de_semana,
    d.estacao
from {{ ref('fct_carga_diaria') }} as c
join {{ ref('dim_subsistema') }} as s using (id_subsistema)
join {{ ref('dim_data') }} as d using (data)
