"""Bronze -> silver: constrained-off eólico por usina, em base semi-horária (Delta Lake).

Incremental por mês (D13) e com a política de duplicidade do D14, pelo executor
`silver_mensal` do `common.py`: só os meses novos ou com ETag diferente são
reprocessados; cópias idênticas saem; chave repetida com conteúdo diferente vai
para `coff_eolica_quarentena`.

Uso:
    uv run python spark/jobs/silver_coff_eolica.py              # só o que mudou
    uv run python spark/jobs/silver_coff_eolica.py --dry-run    # lista o que faria
    uv run python spark/jobs/silver_coff_eolica.py --full       # recria a tabela
"""

import argparse
import os
import sys

from pyspark.sql import functions as F

from common import carregar_env, silver_mensal, silver_path, spark_session

CONJUNTO = "coff_eolica"
TABELA = "coff_eolica_semihoraria"
TABELA_QUARENTENA = "coff_eolica_quarentena"
CHAVE = ["din_instante", "id_ons"]
FLAGS = {
    "flg_dadoventoinvalido": "fl_vento_invalido",
    "flg_dadoventosupervisaoinvalido": "fl_vento_supervisao_invalido",
    "flg_geracaorestrita": "fl_geracao_restrita",
}


def flag(coluna, nome):
    """0/1 da fonte vira booleano; qualquer outro valor vira nulo e é barrado em `validar_flags`."""
    c = F.col(coluna)
    return F.when(c == 1, True).when(c == 0, False).alias(nome)


def transformar(bronze, source_file, source_etag):
    instante = F.col("din_instante").cast("timestamp_ntz")  # horário de Brasília, sem fuso (D7, D10)
    id_ons = F.trim("id_ons")
    id_conjunto = F.trim("id_ons_conjuntousina")
    return bronze.select(
        instante.alias("din_instante"),
        F.trim("id_subsistema").alias("id_subsistema"),  # D5
        F.trim("id_estado").alias("id_estado"),
        F.trim("nom_modalidadeoperacao").alias("nom_modalidadeoperacao"),  # nome padronizado vem da dimensão (D5)
        F.trim("nom_conjuntousina").alias("nom_conjuntousina"),
        F.trim("nom_usina").alias("nom_usina"),
        id_ons.alias("id_ons"),
        id_conjunto.alias("id_ons_conjuntousina"),
        # Chave de ligação com a geração, que publica as Tipo II-C por conjunto (D4)
        F.coalesce(id_conjunto, id_ons).alias("id_ons_agregado"),
        F.when(F.trim("ceg") == "-", None).otherwise(F.trim("ceg")).alias("ceg"),
        F.col("val_ventoverificado").cast("double").alias("val_vento_ms"),
        F.col("val_geracaoestimada").cast("double").alias("val_geracao_estimada_mwmed"),
        F.col("val_geracaoverificada").cast("double").alias("val_geracao_verificada_mwmed"),
        # Nulo = "não se aplica" (só existe em restrição externa). Continua nulo (D6)
        F.col("val_geracaoreferenciafinal").cast("double").alias("val_geracao_referencia_mwmed"),
        F.trim("nom_origemvento").alias("nom_origem_vento"),
        F.trim("nom_origemgeracaoreferencia").alias("nom_origem_geracao_referencia"),
        *[flag(origem, destino) for origem, destino in FLAGS.items()],
        F.lit(source_file).alias("_source_file"),
        F.lit(source_etag).alias("_source_etag"),
        F.year(instante).alias("ano"),
        F.month(instante).alias("mes"),
    )


def validar_flags(bronze):
    """Falha se uma flag da fonte vier com valor fora de {0, 1, nulo}, em vez de perder a informação."""
    fora = bronze.where(" OR ".join(f"({c} IS NOT NULL AND {c} NOT IN (0, 1))" for c in FLAGS))
    exemplos = fora.select(*FLAGS).limit(5).collect()
    if exemplos:
        raise ValueError(f"flags fora de 0/1; exemplos: {exemplos}")


def resumo(spark):
    df = spark.read.format("delta").load(silver_path(TABELA))
    df.groupBy("ano").agg(
        F.countDistinct("mes").alias("meses"),
        F.count("*").alias("linhas"),
        F.countDistinct("id_ons").alias("usinas"),
        F.countDistinct("id_ons_agregado").alias("agregados"),
        F.round(100 * F.avg(F.col("fl_geracao_restrita").cast("int")), 1).alias("pct_restrita"),
        F.round(100 * F.avg(F.col("val_geracao_referencia_mwmed").isNotNull().cast("int")), 1).alias("pct_com_ref"),
    ).orderBy("ano").show()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true", help="lista os meses que seriam processados")
    parser.add_argument("--full", action="store_true", help="recria a tabela com todos os meses do manifesto")
    args = parser.parse_args()

    carregar_env()
    bucket = os.environ["BRONZE_BUCKET"]
    spark = spark_session("silver_coff_eolica")

    def preparar(item):
        bronze = spark.read.parquet(f"s3a://{bucket}/{item['bronze_key']}")
        validar_flags(bronze)
        return transformar(bronze, item["bronze_key"], item["etag"])

    fila = silver_mensal(spark, CONJUNTO, TABELA, TABELA_QUARENTENA, CHAVE, preparar, args.full, args.dry_run)
    if fila and not args.dry_run:
        resumo(spark)

    spark.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
