-- Grão: conjunto (ou usina Tipo I) × meia-hora. Fonte oficial da energia cortada (D20).
-- GNRa = max(referência − verificada, 0) nas meias-horas limitadas (RO-AO.BR.13 e dicionário do ONS);
-- o contrato é conferido pelo teste gnra_segue_a_formula_oficial.
select
    din_instante,
    data,
    id_ons,
    id_subsistema,
    id_estado,
    fl_limitada,
    cod_razao,
    cod_origem,
    val_geracao_verificada_mwmed,
    val_geracao_referencia_mwmed,
    val_gnra_mwmed,
    val_geracao_verificada_mwmed * 0.5          as energia_verificada_mwh,
    coalesce(val_gnra_mwmed, 0) * 0.5           as energia_cortada_mwh
from {{ ref('stg_silver__coff_eolica_agregado_semihoraria') }}
