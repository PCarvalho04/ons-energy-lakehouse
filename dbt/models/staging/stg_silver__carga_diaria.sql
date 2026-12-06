-- Uma linha por subsistema × dia. Energia (MWh) = MWmed × 24 h.
select
    data,
    id_subsistema,
    val_carga_mwmed           as carga_mwmed,
    val_carga_mwmed * 24.0    as energia_mwh
from {{ source('silver', 'carga_diaria') }}
