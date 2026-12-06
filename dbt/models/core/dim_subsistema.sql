select id_subsistema, subsistema
from {{ ref('subsistemas') }}
