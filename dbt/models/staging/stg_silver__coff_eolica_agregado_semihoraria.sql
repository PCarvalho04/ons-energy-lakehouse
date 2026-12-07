-- Uma linha por conjunto (ou usina Tipo I) × meia-hora. Energia (MWh) = MWmed × 0,5 h.
select
    din_instante,
    cast(din_instante as date)                  as data,
    id_ons,
    nom_usina,
    id_estado,
    id_subsistema,
    val_geracao_verificada_mwmed,
    val_geracao_limitada_mwmed,
    fl_limitada,
    val_disponibilidade_mwmed,
    val_geracao_referencia_mwmed,
    val_geracao_referencia_final_mwmed,
    val_gnra_mwmed,                             -- nula fora das meias-horas limitadas
    cod_razao,
    cod_origem,
    num_minutos_rel,
    num_minutos_cnf,
    num_minutos_ene,
    num_minutos_restricao
from {{ source('silver', 'coff_eolica_agregado_semihoraria') }}
