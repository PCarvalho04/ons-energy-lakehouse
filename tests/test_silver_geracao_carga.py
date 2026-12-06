import datetime as dt

import silver_carga
import silver_geracao

GERACAO = """
    din_instante STRING, id_subsistema STRING, id_estado STRING, cod_modalidadeoperacao STRING,
    nom_tipousina STRING, nom_tipocombustivel STRING, nom_usina STRING, id_ons STRING, ceg STRING,
    val_geracao STRING
"""


def geracao(df, *valores, modalidade="TIPO I", instante="2026-04-10 13:00:00"):
    linhas = [
        (instante, "NE ", "BA", modalidade, "EOLIELÉTRICA", "Eólica", "Usina X", f"BAX{i}", "-", v)
        for i, v in enumerate(valores)
    ]
    return df(linhas, GERACAO)


def silver(bronze, layout="texto"):
    return silver_geracao.transformar(bronze, layout, "2024-04-01", "geracao/ano=2026/mes=04/x.parquet", "etag1")


def test_layout_texto_converte_e_vazio_vira_nulo(df):
    # D11: até abr/2026 val_geracao vinha como texto
    linhas = silver(geracao(df, "52.92000000", "0E-8", "")).collect()
    assert [r.val_geracao_mwmed for r in linhas] == [52.92, 0.0, None]
    assert {r._layout_fonte for r in linhas} == {"texto"}
    assert {(r._source_file, r._source_etag) for r in linhas} == {("geracao/ano=2026/mes=04/x.parquet", "etag1")}


def test_pequenas_usinas_sao_marcadas_como_agregado(df):
    (r,) = silver(geracao(df, "1.0", modalidade="Pequenas Usinas (MMGD)")).collect()
    assert r.fl_agregado_estado is True
    assert (r.id_subsistema, r.ceg) == ("NE", None)


def test_geracao_recorta_o_backfill(df):
    # D2: o que vem antes de abr/2024 não entra na silver
    assert silver(geracao(df, "1.0", instante="2024-03-31 23:00:00")).count() == 0


def test_carga_vira_data_sem_deslocar_o_dia(df):
    # D10: o bug original deixava todas as datas um dia antes
    dados = df(
        [("2026-01-01 00:00:00", "N ", "Norte", 7649.44), ("2024-03-31 00:00:00", "S", "Sul", 1.0)],
        "din_instante STRING, id_subsistema STRING, nom_subsistema STRING, val_cargaenergiamwmed DOUBLE",
    )
    (r,) = silver_carga.transformar(dados, "2024-04-01").collect()
    assert (r.data, r.id_subsistema, r.val_carga_mwmed) == (dt.date(2026, 1, 1), "N", 7649.44)
    assert "nom_subsistema" not in r.asDict()  # o nome vem da dim_subsistema (D5)
