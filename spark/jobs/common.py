"""Configuração compartilhada dos jobs Spark (bronze -> silver)."""

import json
import os
from pathlib import Path

import boto3
from delta import configure_spark_with_delta_pip
from dotenv import load_dotenv
from pyspark.sql import SparkSession

ROOT = Path(__file__).resolve().parents[2]

# Versão do hadoop-aws precisa ser a mesma do Hadoop embutido no PySpark (3.4.1 no Spark 4.0)
HADOOP_AWS = "org.apache.hadoop:hadoop-aws:3.4.1"


def carregar_env():
    load_dotenv(ROOT / ".env")


def spark_session(app):
    builder = (
        SparkSession.builder.appName(app)
        .master("local[*]")
        .config("spark.driver.memory", "1g")
        .config("spark.sql.shuffle.partitions", "32")
        .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
        .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog")
        # Os instantes do ONS vêm em INT96, que o Spark lê como UTC. Com a sessão em UTC
        # o horário de Brasília gravado na fonte passa sem conversão (D7, D10).
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.hadoop.fs.s3a.endpoint", os.environ["MINIO_ENDPOINT"])
        .config("spark.hadoop.fs.s3a.access.key", os.environ["MINIO_ROOT_USER"])
        .config("spark.hadoop.fs.s3a.secret.key", os.environ["MINIO_ROOT_PASSWORD"])
        .config("spark.hadoop.fs.s3a.path.style.access", "true")
        .config("spark.hadoop.fs.s3a.connection.ssl.enabled", "false")
    )
    spark = configure_spark_with_delta_pip(builder, extra_packages=[HADOOP_AWS]).getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    return spark


def bronze_client():
    return boto3.client(
        "s3",
        endpoint_url=os.environ["MINIO_ENDPOINT"],
        aws_access_key_id=os.environ["MINIO_ROOT_USER"],
        aws_secret_access_key=os.environ["MINIO_ROOT_PASSWORD"],
        region_name="us-east-1",
    )


def arquivos_bronze(conjunto):
    """Chaves dos arquivos do conjunto na bronze, lidas do manifesto da ingestão."""
    bucket = os.environ["BRONZE_BUCKET"]
    corpo = bronze_client().get_object(Bucket=bucket, Key=f"_manifest/{conjunto}.json")["Body"].read()
    return sorted(item["bronze_key"] for item in json.loads(corpo).values())


def garantir_chave_unica(df, chave):
    """Falha se a chave se repetir, em vez de escolher uma linha e descartar a outra (D12).

    dropDuplicates(chave) apaga dado sem avisar quando duas linhas diferentes têm a mesma chave.
    """
    repetidas = df.groupBy(*chave).count().where("count > 1")
    exemplos = repetidas.limit(5).collect()
    if exemplos:
        raise ValueError(f"chave {chave} não é única; exemplos: {exemplos}")
    return df


def silver_path(tabela):
    return f"s3a://{os.environ['SILVER_BUCKET']}/{tabela}"
