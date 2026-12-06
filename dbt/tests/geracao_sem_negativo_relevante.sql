-- Pequenos negativos são consumo interno (solar à noite, até ≈ −1,4 MWmed). Abaixo de −5 é erro.
select usina_id, din_instante, val_geracao_mwmed
from {{ ref('fct_geracao_horaria') }}
where val_geracao_mwmed < -5
