-- Grão: subsistema × dia.
select data, id_subsistema, carga_mwmed, energia_mwh
from {{ ref('stg_silver__carga_diaria') }}
