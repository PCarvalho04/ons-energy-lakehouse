-- Reconciliação: a energia do mart tem que ser a mesma do fato (nenhuma linha perdida em join).
select abs(m.total - f.total) as diferenca_mwh
from (select sum(energia_gwh) * 1000 as total from {{ ref('mart_matriz_mensal') }}) as m,
     (select sum(energia_mwh) as total from {{ ref('fct_geracao_horaria') }}) as f
where abs(m.total - f.total) > 1
