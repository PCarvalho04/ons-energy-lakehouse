-- Contrato com o ONS (D20): GNRa = max(referência − verificada, 0) nas meias-horas limitadas, e nula fora delas.
-- Se o ONS mudar a metodologia (a RO-AO.BR.13 está na revisão 09), este teste falha.
select din_instante, id_ons, fl_limitada, val_gnra_mwmed,
       greatest(val_geracao_referencia_mwmed - val_geracao_verificada_mwmed, 0) as formula
from {{ ref('fct_curtailment_semihorario') }}
where (fl_limitada and abs(val_gnra_mwmed - greatest(val_geracao_referencia_mwmed - val_geracao_verificada_mwmed, 0)) > 0.01)
   or (not fl_limitada and val_gnra_mwmed is not null)
