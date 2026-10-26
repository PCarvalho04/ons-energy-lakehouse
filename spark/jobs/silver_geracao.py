"""Bronze -> silver: geração por usina em base horária (Delta Lake).

A fonte tem dois layouts (D11): até abr/2026 `val_geracao` vem como texto
('52.92000000', '0E-8', '') e "sem medição" vem como zero; desde mai/2026 vem
como DOUBLE e "sem medição" vem como nulo. Cada layout é lido à parte e
marcado em `_layout_fonte`.

Uso:
    uv run python spark/jobs/silver_geracao.py
"""

import os
import sys
from collections import defaultdict

import pyarrow.parquet as pq
from pyarrow import fs
from pyspark.sql import functions as F

from common import arquivos_bronze, carregar_env, garantir_chave_unica, silver_path, spark_session

# Nome não identifica usina: há híbridos eólica + solar e hidro + térmica com o mesmo nome (D12)
CHAVE = ["din_instante", "id_estado", "nom_usina", "id_ons"]


def layouts(chaves):
    """Agrupa os arquivos pelo tipo físico de val_geracao, lendo só o rodapé do Parquet."""
    s3 = fs.S3FileSystem(
        endpoint_override=os.environ["MINIO_ENDPOINT"],
        access_key=os.environ["MINIO_ROOT_USER"],
        secret_key=os.environ["MINIO_ROOT_PASSWORD"],
        scheme="http",
        region="us-east-1",
    )
    grupos = defaultdict(list)
    bucket = os.environ["BRONZE_BUCKET"]
    for chave in chaves:
        schema = pq.read_schema(f"{bucket}/{chave}", filesystem=s3)
        layout = "texto" if str(schema.field("val_geracao").type) == "string" else "double"
        grupos[layout].append(f"s3a://{bucket}/{chave}")
    return grupos


def val_geracao(layout):
    if layout == "texto":
        texto = F.trim("val_geracao")
        return F.when(texto == "", None).otherwise(texto.cast("double"))
    return F.col("val_geracao").cast("double")


def codigo(coluna):
    return F.trim(coluna).alias(coluna)  # D5


def transformar(bronze, layout, inicio):
    instante = F.col("din_instante").cast("timestamp_ntz")  # horário de Brasília, sem fuso (D7)
    return bronze.select(
        instante.alias("din_instante"),
        codigo("id_subsistema"),
        codigo("id_estado"),
        codigo("cod_modalidadeoperacao"),
        codigo("nom_tipousina"),
        codigo("nom_tipocombustivel"),
        codigo("nom_usina"),
        codigo("id_ons"),
        F.when(F.trim("ceg") == "-", None).otherwise(F.trim("ceg")).alias("ceg"),
        # "Pequenas Usinas" são agregados por estado, não usinas (docs/06)
        F.trim("cod_modalidadeoperacao").startswith("Pequenas Usinas").alias("fl_agregado_estado"),
        val_geracao(layout).alias("val_geracao_mwmed"),  # nulo continua nulo (D6)
        F.lit(layout).alias("_layout_fonte"),
        F.input_file_name().alias("_source_file"),
        F.year(instante).alias("ano"),
        F.month(instante).alias("mes"),
    ).where(F.col("din_instante") >= F.lit(inicio).cast("timestamp_ntz"))


def main():
    carregar_env()
    destino = silver_path("geracao_horaria")
    inicio = os.environ["BACKFILL_START"] + "-01"

    spark = spark_session("silver_geracao")

    grupos = layouts(arquivos_bronze("geracao"))
    partes = [transformar(spark.read.parquet(*paths), layout, inicio) for layout, paths in grupos.items()]
    silver = partes[0]
    for parte in partes[1:]:
        silver = silver.unionByName(parte)

    silver = garantir_chave_unica(silver, CHAVE).withColumn("_processed_at", F.current_timestamp())

    # Reescreve inteira (~134 MiB na bronze). MERGE por mês entra quando a DAG diária existir.
    (
        silver.write.format("delta")
        .mode("overwrite")
        .option("overwriteSchema", "true")
        .partitionBy("ano", "mes")
        .save(destino)
    )

    resultado = spark.read.format("delta").load(destino)
    print(f"layouts: { {k: len(v) for k, v in grupos.items()} } -> {destino}")
    resultado.groupBy("_layout_fonte").agg(
        F.min("din_instante").alias("de"),
        F.max("din_instante").alias("ate"),
        F.count("*").alias("linhas"),
        F.countDistinct("id_estado", "nom_usina").alias("usinas"),
        F.round(100 * F.avg(F.col("val_geracao_mwmed").isNull().cast("int")), 1).alias("pct_nulo"),
        F.round(100 * F.avg((F.col("val_geracao_mwmed") == 0).cast("int")), 1).alias("pct_zero"),
        F.sum((F.col("val_geracao_mwmed") < 0).cast("int")).alias("negativos"),
    ).orderBy("de").show(truncate=False)

    spark.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
