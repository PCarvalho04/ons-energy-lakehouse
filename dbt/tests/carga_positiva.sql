select data, id_subsistema, carga_mwmed
from {{ ref('fct_carga_diaria') }}
where carga_mwmed <= 0
