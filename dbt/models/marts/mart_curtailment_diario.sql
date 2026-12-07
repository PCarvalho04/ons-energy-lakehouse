-- Página "Demanda": cruza o corte eólico com o calendário, por dia (a carga é diária).
-- Grão: dia × subsistema × motivo. As meias-horas sem restrição entram com motivo 'SEM'.
-- Potencial = geração verificada + energia cortada (D20).
select
    c.data,
    c.id_subsistema,
    coalesce(c.cod_razao, 'SEM')                 as cod_razao,
    d.dia_semana,
    d.nome_dia_semana,
    d.fim_de_semana,
    d.estacao,
    sum(c.energia_verificada_mwh) / 1000         as geracao_verificada_gwh,
    sum(c.energia_cortada_mwh) / 1000            as energia_cortada_gwh
from {{ ref('fct_curtailment_semihorario') }} as c
join {{ ref('dim_data') }} as d using (data)
group by all
