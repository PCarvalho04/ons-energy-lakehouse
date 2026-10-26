"""Bronze -> silver: carga diária por subsistema (Delta Lake).

Aplica as regras de padronização do docs/07 e grava em s3a://silver/carga_diaria.

Uso:
    uv run python spark/jobs/silver_carga.py
"""

import os
import sys

from pyspark.sql import functions as F

from common import carregar_env, garantir_chave_unica, silver_path, spark_session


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
        .withColumn("_processed_at", F.current_timestamp())
    )


def main():
    carregar_env()
    bronze_path = f"s3a://{os.environ['BRONZE_BUCKET']}/carga/"
    destino = silver_path("carga_diaria")
    inicio = os.environ["BACKFILL_START"] + "-01"

    spark = spark_session("silver_carga")

    bronze = spark.read.parquet(bronze_path)
    silver = garantir_chave_unica(transformar(bronze, inicio), ["data", "id_subsistema"])

    # Tabela pequena: reescreve inteira. MERGE incremental entra com os conjuntos grandes.
    silver.write.format("delta").mode("overwrite").option("overwriteSchema", "true").save(destino)

    resultado = spark.read.format("delta").load(destino)
    print(f"bronze: {bronze.count()} linhas · silver: {resultado.count()} linhas -> {destino}")
    resultado.groupBy("id_subsistema").agg(
        F.min("data").alias("de"), F.max("data").alias("ate"), F.count("*").alias("dias")
    ).orderBy("id_subsistema").show()

    spark.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
