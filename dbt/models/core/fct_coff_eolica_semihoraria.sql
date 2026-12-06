-- Grão: usina eólica × meia-hora (D3). A energia cortada NÃO é calculada aqui:
-- a fórmula ainda precisa ser validada na RO-AO.BR.13 (pendência do docs/06).
select
    din_instante,
    data,
    id_ons,
    id_ons_agregado,
    id_subsistema,
    id_estado,
    modalidade,
    val_geracao_estimada_mwmed,
    val_geracao_verificada_mwmed,
    val_geracao_referencia_mwmed,
    val_geracao_verificada_mwmed * 0.5         as energia_verificada_mwh,
    fl_geracao_restrita,
    fl_vento_invalido
from {{ ref('stg_silver__coff_eolica_semihoraria') }}
