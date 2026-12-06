-- Uma linha por usina × hora. Energia (MWh) = potência média (MWmed) × 1 h.
select
    din_instante,
    cast(din_instante as date)                                         as data,
    -- id_ons é estável (o nome mudou em 565 usinas). As "Pequenas Usinas" sem id_ons são
    -- agregados por estado e ficam identificadas pelo estado + nome (D19).
    coalesce(id_ons, 'PQU:' || id_estado || ':' || nom_usina)          as usina_id,
    id_ons,
    nom_usina,
    id_estado,
    id_subsistema,
    cod_modalidadeoperacao                                             as modalidade,
    nom_tipousina                                                      as tipo_usina,
    nom_tipocombustivel                                                as combustivel,
    ceg,
    fl_agregado_estado,
    val_geracao_mwmed,                                                 -- nulo = sem medição (D6)
    val_geracao_mwmed * 1.0                                            as energia_mwh,
    _layout_fonte                                                      as layout_fonte
from {{ source('silver', 'geracao_horaria') }}
