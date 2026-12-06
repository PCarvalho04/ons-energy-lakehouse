-- Uma linha por usina, com os atributos mais recentes (SCD tipo 1).
-- O histórico de subsistema e estado não se perde: o fato guarda os da hora da medição (D19).
select
    usina_id,
    arg_max(id_ons, din_instante)              as id_ons,
    arg_max(nom_usina, din_instante)           as nom_usina,
    arg_max(id_estado, din_instante)           as id_estado,
    arg_max(id_subsistema, din_instante)       as id_subsistema,
    arg_max(modalidade, din_instante)          as modalidade,
    arg_max(tipo_usina, din_instante)          as tipo_usina,
    arg_max(combustivel, din_instante)         as combustivel,
    arg_max(ceg, din_instante)                 as ceg,
    bool_or(fl_agregado_estado)                as fl_agregado_estado,
    min(data)                                  as primeira_data,
    max(data)                                  as ultima_data
from {{ ref('stg_silver__geracao_horaria') }}
group by usina_id
