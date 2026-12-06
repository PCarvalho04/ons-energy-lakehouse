import datetime as dt

import pytest

from silver_coff_eolica import transformar, validar_flags

# Colunas da fonte (RESTRICAO_COFF_EOLICA_DETAIL), com din_instante em texto (ver conftest)
SCHEMA = """
    id_subsistema STRING, id_estado STRING, nom_modalidadeoperacao STRING, nom_conjuntousina STRING,
    nom_usina STRING, id_ons STRING, ceg STRING, din_instante STRING, val_ventoverificado DOUBLE,
    flg_dadoventoinvalido INT, val_geracaoestimada DOUBLE, val_geracaoverificada DOUBLE,
    id_ons_conjuntousina STRING, nom_origemvento STRING, flg_dadoventosupervisaoinvalido INT,
    nom_origemgeracaoreferencia STRING, val_geracaoreferenciafinal DOUBLE, flg_geracaorestrita INT
"""


def linha(**campos):
    base = dict(
        id_subsistema="NE", id_estado="MA", nom_modalidadeoperacao="Tipo II-C",
        nom_conjuntousina="Conj. Paulino Neves", nom_usina="Delta 3 I", id_ons="MAEDT1",
        ceg="EOL.CV.MA.033682-3.01", din_instante="2026-09-01 00:30:00", val_ventoverificado=8.095,
        flg_dadoventoinvalido=0, val_geracaoestimada=19.54, val_geracaoverificada=22.652,
        id_ons_conjuntousina="CJU_MAPLN", nom_origemvento="Supervisão", flg_dadoventosupervisaoinvalido=0,
        nom_origemgeracaoreferencia="Curva", val_geracaoreferenciafinal=None, flg_geracaorestrita=1,
    )  # fmt: skip
    base.update(campos)
    return tuple(base[c.split()[0]] for c in SCHEMA.strip().replace("\n", " ").split(", "))


def silver(df, *linhas):
    return transformar(df(list(linhas), SCHEMA), "coff_eolica/ano=2026/mes=09/x.parquet", "etag1").collect()


def test_codigos_sem_espaco(df):
    (r,) = silver(df, linha(id_subsistema="N ", id_ons=" MAEDT1 ", id_estado="MA "))
    assert (r.id_subsistema, r.id_ons, r.id_estado) == ("N", "MAEDT1", "MA")  # D5


def test_id_agregado_usa_conjunto_e_cai_para_a_usina(df):
    # D4: Tipo II-C liga pelo conjunto; Tipo I/II-B (sem conjunto) liga pelo próprio id
    em_conjunto, sozinha = silver(
        df, linha(), linha(id_ons="BAUSI1", id_ons_conjuntousina=None, din_instante="2026-09-01 01:00:00")
    )
    assert em_conjunto.id_ons_agregado == "CJU_MAPLN"
    assert sozinha.id_ons_agregado == "BAUSI1"


def test_nulo_com_significado_continua_nulo(df):
    (r,) = silver(df, linha(val_geracaoreferenciafinal=None))
    assert r.val_geracao_referencia_mwmed is None  # D6: "não se aplica", não zero


def test_ceg_traco_vira_nulo_e_flags_viram_booleano(df):
    (r,) = silver(df, linha(ceg="-", flg_geracaorestrita=1, flg_dadoventoinvalido=0))
    assert r.ceg is None
    assert (r.fl_geracao_restrita, r.fl_vento_invalido) == (True, False)


def test_instante_vira_timestamp_sem_fuso_e_gera_particao(df):
    # D7: horário de Brasília guardado como TIMESTAMP sem fuso. O INT96 em si é testado em test_fuso_int96.py
    (r,) = silver(df, linha(din_instante="2026-01-01 00:00:00"))
    assert r.din_instante == dt.datetime(2026, 1, 1, 0, 0)
    assert (r.ano, r.mes) == (2026, 1)
    assert (r._source_file, r._source_etag) == ("coff_eolica/ano=2026/mes=09/x.parquet", "etag1")


def test_flag_fora_de_0_1_falha(df):
    with pytest.raises(ValueError, match="flags fora de 0/1"):
        validar_flags(df([linha(flg_geracaorestrita=2)], SCHEMA))

