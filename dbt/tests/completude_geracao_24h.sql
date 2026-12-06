-- Usina × dia com número de horas diferente de 24. Aviso: a fonte tem lacunas pontuais (docs/07, lab de qualidade).
{{ config(severity='warn') }}
select usina_id, data, count(*) as horas
from {{ ref('fct_geracao_horaria') }}
where data < (select max(data) from {{ ref('fct_geracao_horaria') }})
group by all
having count(*) <> 24
