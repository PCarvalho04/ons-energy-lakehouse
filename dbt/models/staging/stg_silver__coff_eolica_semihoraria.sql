-- Uma linha por usina eólica × meia-hora. Energia (MWh) = MWmed × 0,5 h.
select
    din_instante,
    cast(din_instante as date)                 as data,
    id_ons,
    id_ons_agregado,                           -- liga com a geração, que publica as Tipo II-C por conjunto (D4)
    nom_usina,
    nom_conjuntousina                          as nom_conjunto,
    id_estado,
    id_subsistema,
    nom_modalidadeoperacao                     as modalidade,
    val_vento_ms,
    val_geracao_estimada_mwmed,
    val_geracao_verificada_mwmed,
    val_geracao_referencia_mwmed,              -- nulo = não se aplica (D6)
    fl_geracao_restrita,
    fl_vento_invalido
from {{ source('silver', 'coff_eolica_semihoraria') }}
