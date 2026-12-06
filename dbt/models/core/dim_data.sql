-- Calendário do período coberto pelos fatos, um dia por linha.
with limites as (
    select min(data) as inicio, max(data) as fim
    from (
        select data from {{ ref('stg_silver__geracao_horaria') }}
        union all
        select data from {{ ref('stg_silver__carga_diaria') }}
        union all
        select data from {{ ref('stg_silver__coff_eolica_semihoraria') }}
    )
),

dias as (
    select cast(unnest(range(inicio, fim + interval 1 day, interval 1 day)) as date) as data
    from limites
)

select
    data,
    year(data)                                                   as ano,
    month(data)                                                  as mes,
    cast(date_trunc('month', data) as date)                      as inicio_mes,
    quarter(data)                                                as trimestre,
    isodow(data)                                                 as dia_semana,       -- 1 = segunda
    ['segunda', 'terça', 'quarta', 'quinta', 'sexta', 'sábado', 'domingo'][isodow(data)] as nome_dia_semana,
    isodow(data) >= 6                                            as fim_de_semana,
    -- Estações do hemisfério sul, por mês (aproximação meteorológica)
    case
        when month(data) in (12, 1, 2) then 'verão'
        when month(data) in (3, 4, 5) then 'outono'
        when month(data) in (6, 7, 8) then 'inverno'
        else 'primavera'
    end                                                          as estacao
from dias
