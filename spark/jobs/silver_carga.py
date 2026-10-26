"""Bronze -> silver: carga diária por subsistema (Delta Lake).

Aplica as regras de padronização do docs/07 e grava em s3a://silver/carga_diaria.

Uso:
    uv run python spark/jobs/silver_carga.py
"""

import os
import sys
from pathlib import Path

from delta import configure_spark_with_delta_pip
from dotenv import load_dotenv
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

ROOT = Path(__file__).resolve().parents[2]

# Versão do hadoop-aws precisa ser a mesma do Hadoop embutido no PySpark (3.4.1 no Spark 4.0)
HADOOP_AWS = "org.apache.hadoop:hadoop-aws:3.4.1"


def spark_session():
    builder = (
        SparkSession.builder.appName("silver_carga")
        .master("local[*]")
        .config("spark.driver.memory", "1g")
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
    return configure_spark_with_delta_pip(builder, extra_packages=[HADOOP_AWS]).getOrCreate()


def transformar(bronze, inicio):
    return (
        bronze.select(
            F.to_date("din_instante").alias("data"),  # sempre 00:00 na fonte (D5)
            F.trim("id_subsistema").alias("id_subsistema"),  # D5
            F.col("val_cargaenergiamwmed").cast("double").alias("val_carga_mwmed"),
            F.input_file_name().alias("_source_file"),
        )
        # nom_subsistema fica de fora: o nome vem da dim_subsistema (D5)
        .where(F.col("data") >= F.lit(inicio))  # D2: arquivo anual de 2024 vem inteiro
        .dropDuplicates(["data", "id_subsistema"])
        .withColumn("_processed_at", F.current_timestamp())
    )


def main():
    load_dotenv(ROOT / ".env")
    bronze_path = f"s3a://{os.environ['BRONZE_BUCKET']}/carga/"
    silver_path = f"s3a://{os.environ['SILVER_BUCKET']}/carga_diaria"
    inicio = os.environ["BACKFILL_START"] + "-01"

    spark = spark_session()
    spark.sparkContext.setLogLevel("WARN")

    bronze = spark.read.parquet(bronze_path)
    silver = transformar(bronze, inicio)

    # Tabela pequena: reescreve inteira. MERGE incremental entra com os conjuntos grandes.
    silver.write.format("delta").mode("overwrite").option("overwriteSchema", "true").save(silver_path)

    resultado = spark.read.format("delta").load(silver_path)
    print(f"bronze: {bronze.count()} linhas · silver: {resultado.count()} linhas -> {silver_path}")
    resultado.groupBy("id_subsistema").agg(
        F.min("data").alias("de"), F.max("data").alias("ate"), F.count("*").alias("dias")
    ).orderBy("id_subsistema").show()

    spark.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
