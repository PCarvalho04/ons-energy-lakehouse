-- Grão: usina × hora (o mais fino da fonte). Subsistema, estado e combustível são os da hora da medição.
select
    din_instante,
    data,
    usina_id,
    id_subsistema,
    id_estado,
    combustivel,
    val_geracao_mwmed,
    energia_mwh,
    layout_fonte
from {{ ref('stg_silver__geracao_horaria') }}
