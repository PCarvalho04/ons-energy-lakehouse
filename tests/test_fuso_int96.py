"""D10: o ONS grava os instantes em INT96, que o Spark lê como UTC.

Este teste grava um Parquet INT96 de verdade e mostra o bug original: com a sessão
em America/Sao_Paulo, a meia-noite de 01/01 vira 21h de 31/12 e a carga perde um dia.
"""

import datetime as dt

import pytest

import silver_carga


@pytest.fixture
def parquet_int96(spark, df, tmp_path):
    caminho = str(tmp_path / "carga_int96.parquet")
    spark.conf.set("spark.sql.parquet.outputTimestampType", "INT96")
    try:
        df(
            [("2026-01-01 00:00:00", "N", 7649.44)],
            "din_instante STRING, id_subsistema STRING, val_cargaenergiamwmed DOUBLE",
        ).write.parquet(caminho)
    finally:
        spark.conf.unset("spark.sql.parquet.outputTimestampType")
    return caminho


def data_lida(spark, caminho, fuso):
    anterior = spark.conf.get("spark.sql.session.timeZone")
    spark.conf.set("spark.sql.session.timeZone", fuso)
    try:
        return silver_carga.transformar(spark.read.parquet(caminho), "2024-04-01").first().data
    finally:
        spark.conf.set("spark.sql.session.timeZone", anterior)


def test_sessao_em_utc_mantem_o_dia(spark, parquet_int96):
    assert data_lida(spark, parquet_int96, "UTC") == dt.date(2026, 1, 1)


def test_sessao_em_sao_paulo_reproduz_o_bug(spark, parquet_int96):
    # Documenta por que os jobs fixam a sessão em UTC (common.spark_session)
    assert data_lida(spark, parquet_int96, "America/Sao_Paulo") == dt.date(2025, 12, 31)
