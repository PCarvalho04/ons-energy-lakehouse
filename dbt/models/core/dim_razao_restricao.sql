select cod_razao, razao, descricao, base_de_ressarcimento
from {{ ref('razoes_restricao') }}
