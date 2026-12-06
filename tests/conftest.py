"""SparkSession local para os testes: sem MinIO, sem Delta, roda em qualquer máquina (e no CI)."""

import pytest
from pyspark.sql import SparkSession
from pyspark.sql import functions as F


@pytest.fixture(scope="session")
def spark():
    sessao = (
        SparkSession.builder.master("local[1]")
        .appName("testes")
        .config("spark.sql.shuffle.partitions", "1")
        .config("spark.sql.session.timeZone", "UTC")  # igual aos jobs (D10)
        .config("spark.ui.enabled", "false")
        .getOrCreate()
    )
    sessao.sparkContext.setLogLevel("ERROR")
    yield sessao
    sessao.stop()


@pytest.fixture
def df(spark):
    """Cria um DataFrame a partir de tuplas. Colunas `din_instante` em texto viram TIMESTAMP
    interpretado na sessão (UTC), como o Spark faz com o INT96 da fonte."""

    def criar(linhas, schema):
        dados = spark.createDataFrame(linhas, schema)
        if "din_instante" in dados.columns:
            dados = dados.withColumn("din_instante", F.to_timestamp("din_instante"))
        return dados

    return criar
