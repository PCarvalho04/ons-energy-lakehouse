select combustivel, fonte, grupo, renovavel
from {{ ref('fontes') }}
