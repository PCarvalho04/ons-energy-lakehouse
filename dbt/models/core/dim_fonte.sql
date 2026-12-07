select combustivel, fonte, grupo, categoria, renovavel
from {{ ref('fontes') }}
