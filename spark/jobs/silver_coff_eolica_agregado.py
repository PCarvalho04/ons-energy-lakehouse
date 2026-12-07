"""Bronze -> silver: apuração oficial do constrained-off eólico, por conjunto (ou usina Tipo I) × meia-hora.

É o conjunto `restricao_coff_eolica_tm` do ONS. Além da geração verificada e de referência,
traz a Geração Não Realizada Apurada (GNRa = energia cortada) e o motivo e a origem de cada
restrição (D20). O detalhamento por usina (`silver_coff_eolica.py`) não tem o motivo.

Incremental por mês (D13) e com a política de duplicidade do D14, pelo executor `silver_mensal`.

Uso:
    uv run python spark/jobs/silver_coff_eolica_agregado.py              # só o que mudou
    uv run python spark/jobs/silver_coff_eolica_agregado.py --dry-run    # lista o que faria
    uv run python spark/jobs/silver_coff_eolica_agregado.py --full       # recria a tabela
"""

import argparse
import os
import sys

from pyspark.sql import functions as F

from common import carregar_env, silver_mensal, silver_path, spark_session

CONJUNTO = "coff_eolica_agregado"
TABELA = "coff_eolica_agregado_semihoraria"
TABELA_QUARENTENA = "coff_eolica_agregado_quarentena"
CHAVE = ["din_instante", "id_ons"]


def texto(coluna, nome=None):
    """trim, e texto vazio vira nulo (D5)."""
    limpo = F.trim(coluna)
    return F.when(limpo == "", None).otherwise(limpo).alias(nome or coluna)


def mwmed(coluna, nome):
    return F.col(coluna).cast("double").alias(nome)


def minutos(coluna):
    return F.col(coluna).cast("int").alias(coluna)


def transformar(bronze, source_file, source_etag):
    instante = F.col("din_instante").cast("timestamp_ntz")  # hora de Brasília (D7; item 4.1 da RO-AO.BR.13)
    return bronze.select(
        instante.alias("din_instante"),
        texto("id_subsistema"),
        texto("id_estado"),
        # nom_subsistema e nom_estado ficam de fora: os nomes vêm das dimensões (D5)
        texto("id_ons"),  # conjunto (CJU_...) ou usina Tipo I/II-B
        texto("nom_usina"),
        F.when(F.trim("ceg") == "-", None).otherwise(F.trim("ceg")).alias("ceg"),
        mwmed("val_geracao", "val_geracao_verificada_mwmed"),
        # Nulo = sem limitação naquela meia-hora; zero = o ONS mandou ficar sem gerar
        mwmed("val_geracaolimitada", "val_geracao_limitada_mwmed"),
        F.col("val_geracaolimitada").isNotNull().alias("fl_limitada"),
        mwmed("val_disponibilidade", "val_disponibilidade_mwmed"),
        mwmed("val_geracaoreferencia", "val_geracao_referencia_mwmed"),
        # Só existe em restrição por indisponibilidade externa (REL): é a base do ressarcimento (D6)
        mwmed("val_geracaoreferenciafinal", "val_geracao_referencia_final_mwmed"),
        # GNRa: max(referência − verificada, 0) nas meias-horas limitadas; nula fora delas (D20)
        mwmed("val_geracaonaorealizadaapurada", "val_gnra_mwmed"),
        texto("cod_razaorestricao", "cod_razao"),  # REL, CNF, ENE, PAR
        texto("cod_origemrestricao", "cod_origem"),  # LOC, SIS
        texto("dsc_restricao"),
        texto("id_pontoconexao"),
        texto("nom_pontoconexao"),
        texto("nom_agenteoperador"),
        minutos("num_minutos_rel"),
        minutos("num_minutos_cnf"),
        minutos("num_minutos_ene"),
        minutos("num_minutos_restricao"),
        F.lit(source_file).alias("_source_file"),
        F.lit(source_etag).alias("_source_etag"),
        F.year(instante).alias("ano"),
        F.month(instante).alias("mes"),
    )


def resumo(spark):
    df = spark.read.format("delta").load(silver_path(TABELA))
    df.groupBy("ano").agg(
        F.countDistinct("mes").alias("meses"),
        F.count("*").alias("linhas"),
        F.countDistinct("id_ons").alias("conjuntos_ou_usinas"),
        F.round(100 * F.avg(F.col("fl_limitada").cast("int")), 1).alias("pct_limitada"),
        F.round(F.sum("val_geracao_verificada_mwmed") * 0.5 / 1e6, 2).alias("gerada_twh"),
        F.round(F.sum("val_gnra_mwmed") * 0.5 / 1e6, 2).alias("gnra_twh"),
    ).orderBy("ano").show()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true", help="lista os meses que seriam processados")
    parser.add_argument("--full", action="store_true", help="recria a tabela com todos os meses do manifesto")
    args = parser.parse_args()

    carregar_env()
    bucket = os.environ["BRONZE_BUCKET"]
    spark = spark_session("silver_coff_eolica_agregado")

    def preparar(item):
        bronze = spark.read.parquet(f"s3a://{bucket}/{item['bronze_key']}")
        return transformar(bronze, item["bronze_key"], item["etag"])

    fila = silver_mensal(spark, CONJUNTO, TABELA, TABELA_QUARENTENA, CHAVE, preparar, args.full, args.dry_run)
    if fila and not args.dry_run:
        resumo(spark)

    spark.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
