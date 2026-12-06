"""Bronze -> silver: geração por usina em base horária (Delta Lake).

A fonte tem dois layouts (D11): até abr/2026 `val_geracao` vem como texto
('52.92000000', '0E-8', '') e "sem medição" vem como zero; desde mai/2026 vem
como DOUBLE e "sem medição" vem como nulo. O layout de cada arquivo vem do
rodapé do Parquet e fica marcado em `_layout_fonte`.

Incremental por mês (D13) e com a política de duplicidade do D14 (D17), pelo
executor `silver_mensal` do `common.py`.

Uso:
    uv run python spark/jobs/silver_geracao.py              # só o que mudou
    uv run python spark/jobs/silver_geracao.py --dry-run    # lista o que faria
    uv run python spark/jobs/silver_geracao.py --full       # recria a tabela
"""

import argparse
import os
import sys

import pyarrow.parquet as pq
from pyarrow import fs
from pyspark.sql import functions as F

from common import carregar_env, credenciais, silver_mensal, silver_path, spark_session

CONJUNTO = "geracao"
TABELA = "geracao_horaria"
TABELA_QUARENTENA = "geracao_quarentena"
# Nome não identifica usina: há híbridos eólica + solar e hidro + térmica com o mesmo nome (D12)
CHAVE = ["din_instante", "id_estado", "nom_usina", "id_ons"]


def layout_do_arquivo(bronze_key):
    """`texto` ou `double`, pelo tipo físico de val_geracao. Lê só o rodapé do Parquet."""
    access_key, secret_key = credenciais()
    s3 = fs.S3FileSystem(
        endpoint_override=os.environ["MINIO_ENDPOINT"],
        access_key=access_key,
        secret_key=secret_key,
        scheme="http",
        region="us-east-1",
    )
    schema = pq.read_schema(f"{os.environ['BRONZE_BUCKET']}/{bronze_key}", filesystem=s3)
    return "texto" if str(schema.field("val_geracao").type) == "string" else "double"


def val_geracao(layout):
    if layout == "texto":
        texto = F.trim("val_geracao")
        return F.when(texto == "", None).otherwise(texto.cast("double"))
    return F.col("val_geracao").cast("double")


def codigo(coluna):
    return F.trim(coluna).alias(coluna)  # D5


def transformar(bronze, layout, inicio, source_file, source_etag):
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
        F.lit(source_file).alias("_source_file"),
        F.lit(source_etag).alias("_source_etag"),
        F.year(instante).alias("ano"),
        F.month(instante).alias("mes"),
    ).where(F.col("din_instante") >= F.lit(inicio).cast("timestamp_ntz"))


def resumo(spark):
    spark.read.format("delta").load(silver_path(TABELA)).groupBy("_layout_fonte").agg(
        F.min("din_instante").alias("de"),
        F.max("din_instante").alias("ate"),
        F.count("*").alias("linhas"),
        F.countDistinct("id_estado", "nom_usina").alias("usinas"),
        F.round(100 * F.avg(F.col("val_geracao_mwmed").isNull().cast("int")), 1).alias("pct_nulo"),
        F.round(100 * F.avg((F.col("val_geracao_mwmed") == 0).cast("int")), 1).alias("pct_zero"),
        F.sum((F.col("val_geracao_mwmed") < 0).cast("int")).alias("negativos"),
    ).orderBy("de").show(truncate=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true", help="lista os meses que seriam processados")
    parser.add_argument("--full", action="store_true", help="recria a tabela com todos os meses do manifesto")
    args = parser.parse_args()

    carregar_env()
    bucket = os.environ["BRONZE_BUCKET"]
    inicio = os.environ["BACKFILL_START"] + "-01"
    spark = spark_session("silver_geracao")

    def preparar(item):
        bronze = spark.read.parquet(f"s3a://{bucket}/{item['bronze_key']}")
        layout = layout_do_arquivo(item["bronze_key"])
        return transformar(bronze, layout, inicio, item["bronze_key"], item["etag"])

    fila = silver_mensal(spark, CONJUNTO, TABELA, TABELA_QUARENTENA, CHAVE, preparar, args.full, args.dry_run)
    if fila and not args.dry_run:
        resumo(spark)

    spark.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
