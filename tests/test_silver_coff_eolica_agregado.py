from silver_coff_eolica_agregado import transformar

# Colunas da fonte (RESTRICAO_COFF_EOLICA), com din_instante em texto (ver conftest)
SCHEMA = """
    id_subsistema STRING, nom_subsistema STRING, id_estado STRING, nom_estado STRING, nom_usina STRING,
    id_ons STRING, ceg STRING, din_instante STRING, val_geracao DOUBLE, val_geracaolimitada DOUBLE,
    val_disponibilidade DOUBLE, val_geracaoreferencia DOUBLE, val_geracaoreferenciafinal DOUBLE,
    cod_razaorestricao STRING, cod_origemrestricao STRING, dsc_restricao STRING, id_pontoconexao STRING,
    nom_pontoconexao STRING, nom_agenteoperador STRING, val_geracaonaorealizadaapurada DOUBLE,
    num_minutos_rel BIGINT, num_minutos_cnf BIGINT, num_minutos_ene BIGINT, num_minutos_restricao BIGINT
"""
COLUNAS = [c.split()[0] for c in SCHEMA.strip().replace("\n", " ").split(", ")]


def linha(**campos):
    base = dict(
        id_subsistema="NE ", nom_subsistema="NORDESTE", id_estado="BA", nom_estado="BAHIA",
        nom_usina="Conj. Serra do Assuruá", id_ons="CJU_BASAR ", ceg="-", din_instante="2026-09-10 14:30:00",
        val_geracao=94.0, val_geracaolimitada=100.0, val_disponibilidade=160.0, val_geracaoreferencia=150.0,
        val_geracaoreferenciafinal=None, cod_razaorestricao="ENE", cod_origemrestricao="SIS", dsc_restricao="",
        id_pontoconexao="BAXXX", nom_pontoconexao="SE Xxx", nom_agenteoperador="Agente",
        val_geracaonaorealizadaapurada=56.0, num_minutos_rel=0, num_minutos_cnf=0, num_minutos_ene=30,
        num_minutos_restricao=30,
    )  # fmt: skip
    base.update(campos)
    return tuple(base[c] for c in COLUNAS)


def silver(df, *linhas):
    return transformar(df(list(linhas), SCHEMA), "coff_eolica_agregado/ano=2026/mes=09/x.parquet", "etag1").collect()


def test_limitacao_vira_flag_e_gnra_passa_sem_alteracao(df):
    (r,) = silver(df, linha())
    assert r.fl_limitada is True
    assert (r.val_geracao_limitada_mwmed, r.val_gnra_mwmed) == (100.0, 56.0)
    assert (r.cod_razao, r.cod_origem, r.num_minutos_ene) == ("ENE", "SIS", 30)


def test_sem_limitacao_a_gnra_continua_nula(df):
    (r,) = silver(
        df, linha(val_geracaolimitada=None, val_geracaonaorealizadaapurada=None, cod_razaorestricao=None)
    )
    assert r.fl_limitada is False
    assert r.val_gnra_mwmed is None  # nulo = não houve corte, não "corte zero" (D6)
    assert r.cod_razao is None


def test_limitacao_zero_e_limitacao(df):
    # Limitada = 0 significa que o ONS mandou a usina ficar sem gerar
    (r,) = silver(df, linha(val_geracaolimitada=0.0))
    assert r.fl_limitada is True


def test_codigos_limpos_ceg_traco_e_texto_vazio_viram_nulo(df):
    (r,) = silver(df, linha())
    assert (r.id_subsistema, r.id_ons) == ("NE", "CJU_BASAR")
    assert r.ceg is None
    assert r.dsc_restricao is None
    assert "nom_subsistema" not in r.asDict()  # o nome vem da dim_subsistema (D5)
