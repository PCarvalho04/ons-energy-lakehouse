"""Configuração compartilhada dos jobs Spark (bronze -> silver)."""

import json
import os
import time
from pathlib import Path

import boto3
from delta import configure_spark_with_delta_pip
from delta.tables import DeltaTable
from dotenv import load_dotenv
from pyspark.sql import SparkSession, Window
from pyspark.sql import functions as F

ROOT = Path(__file__).resolve().parents[2]

# Versão do hadoop-aws precisa ser a mesma do Hadoop embutido no PySpark (3.4.1 no Spark 4.0)
HADOOP_AWS = "org.apache.hadoop:hadoop-aws:3.4.1"


def carregar_env():
    load_dotenv(ROOT / ".env")


def credenciais():
    """Usuário dos jobs Spark: lê a bronze e grava a silver, e nada além disso (D16)."""
    return os.environ["TRANSFORMACAO_ACCESS_KEY"], os.environ["TRANSFORMACAO_SECRET_KEY"]


def spark_session(app):
    access_key, secret_key = credenciais()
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
        .config("spark.hadoop.fs.s3a.access.key", access_key)
        .config("spark.hadoop.fs.s3a.secret.key", secret_key)
        .config("spark.hadoop.fs.s3a.path.style.access", "true")
        .config("spark.hadoop.fs.s3a.connection.ssl.enabled", "false")
    )
    spark = configure_spark_with_delta_pip(builder, extra_packages=[HADOOP_AWS]).getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    return spark


def bronze_client():
    access_key, secret_key = credenciais()
    return boto3.client(
        "s3",
        endpoint_url=os.environ["MINIO_ENDPOINT"],
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        region_name="us-east-1",
    )


def ler_manifesto(conjunto):
    """Manifesto da ingestão: {arquivo da fonte: {etag, bronze_key, ...}}."""
    bucket = os.environ["BRONZE_BUCKET"]
    corpo = bronze_client().get_object(Bucket=bucket, Key=f"_manifest/{conjunto}.json")["Body"].read()
    return json.loads(corpo)


def arquivos_bronze(conjunto):
    """Chaves dos arquivos do conjunto na bronze, lidas do manifesto da ingestão."""
    return sorted(item["bronze_key"] for item in ler_manifesto(conjunto).values())


def garantir_chave_unica(df, chave):
    """Falha se a chave se repetir, em vez de escolher uma linha e descartar a outra (D12).

    dropDuplicates(chave) apaga dado sem avisar quando duas linhas diferentes têm a mesma chave.
    """
    repetidas = df.groupBy(*chave).count().where("count > 1")
    exemplos = repetidas.limit(5).collect()
    if exemplos:
        raise ValueError(f"chave {chave} não é única; exemplos: {exemplos}")
    return df


def separar_por_chave(df, chave):
    """Política de duplicidade do D14. Devolve (limpo, quarentena, copias_removidas).

    1. Linhas 100% iguais: fica uma. `dropDuplicates()` sem argumentos compara a linha
       inteira, então não perde informação (diferente de `dropDuplicates(chave)`, D12).
    2. Mesma chave com conteúdo diferente: todas as versões vão para a quarentena,
       nenhuma para a silver. Escolher uma seria inventar dado.
    """
    sem_copias = df.dropDuplicates()
    copias = df.count() - sem_copias.count()
    marcado = sem_copias.withColumn("_n", F.count("*").over(Window.partitionBy(*chave)))
    limpo = marcado.where("_n = 1").drop("_n")
    quarentena = (
        marcado.where("_n > 1")
        .drop("_n")
        .withColumn("_motivo", F.lit(f"chave {', '.join(chave)} repetida com conteúdo diferente"))
    )
    return limpo, quarentena, copias


def silver_path(tabela):
    return f"s3a://{os.environ['SILVER_BUCKET']}/{tabela}"


# --- Silver incremental por mês (D13) com a política de duplicidade (D14) ------------------

LIMITE_QUARENTENA = 0.001  # 0,1% das linhas do mês


def ano_mes(bronze_key):
    """`geracao/ano=2026/mes=09/arquivo.parquet` -> (2026, 9)."""
    partes = dict(p.split("=") for p in bronze_key.split("/") if "=" in p)
    return int(partes["ano"]), int(partes["mes"])


def processados(spark, destino):
    """(arquivo, etag) já gravados na silver. A própria tabela é a fonte da verdade (D13)."""
    if not DeltaTable.isDeltaTable(spark, destino):
        return set()
    tabela = spark.read.format("delta").load(destino)
    if "_source_etag" not in tabela.columns:
        raise ValueError(f"{destino} não tem _source_etag (tabela anterior ao D13). Rode com --full uma vez.")
    linhas = tabela.select("_source_file", "_source_etag").distinct().collect()
    return {(r._source_file, r._source_etag) for r in linhas}


def pendentes(manifesto, feitos, full=False):
    """Itens do manifesto ainda não gravados com a ETag atual, em ordem cronológica."""
    itens = sorted(manifesto.values(), key=lambda i: i["bronze_key"])
    if full:
        return itens
    return [i for i in itens if (i["bronze_key"], i["etag"]) not in feitos]


def gravar_particao(spark, df, destino, ano, mes, recriar=False):
    escrita = df.write.format("delta").mode("overwrite").partitionBy("ano", "mes")
    if recriar or not DeltaTable.isDeltaTable(spark, destino):
        escrita = escrita.option("overwriteSchema", "true")
    else:
        # Substitui só a partição do mês. Se o arquivo trouxer linha de outro mês,
        # o Delta recusa a escrita (DELTA_REPLACE_WHERE_MISMATCH) em vez de apagar a partição errada.
        escrita = escrita.option("replaceWhere", f"ano = {ano} AND mes = {mes}")
    escrita.save(destino)


def silver_mensal(spark, conjunto, tabela, tabela_quarentena, chave, preparar, full=False, dry_run=False):
    """Processa, mês a mês, os arquivos da bronze que são novos ou mudaram.

    `preparar(item)` recebe um item do manifesto e devolve o DataFrame já transformado,
    com `_source_file`, `_source_etag`, `ano` e `mes`. Com `full`, a tabela é recriada
    (o primeiro mês sobrescreve tudo, inclusive o schema) e os demais entram por partição.
    """
    destino, destino_q = silver_path(tabela), silver_path(tabela_quarentena)
    fila = pendentes(ler_manifesto(conjunto), set() if full else processados(spark, destino), full)
    print(f"[{tabela}] meses a processar: {len(fila)}")

    for posicao, item in enumerate(fila):
        if dry_run:
            print(f"  {item['bronze_key']}  (etag {item['etag'][:8]}…)")
            continue
        t0 = time.monotonic()
        ano, mes = ano_mes(item["bronze_key"])
        silver = preparar(item)
        linhas = silver.count()

        limpo, quarentena, copias = separar_por_chave(silver, chave)
        n_quarentena = quarentena.count()
        if n_quarentena > LIMITE_QUARENTENA * linhas:
            raise ValueError(
                f"{ano}-{mes:02d}: {n_quarentena} linhas em quarentena (> {LIMITE_QUARENTENA:.1%} do mês). "
                "Mudança estrutural na fonte? Investigar antes de gravar."
            )

        recriar = full and posicao == 0
        agora = F.current_timestamp()
        gravar_particao(spark, limpo.withColumn("_processed_at", agora), destino, ano, mes, recriar)
        # A quarentena é gravada também vazia se a tabela já existe: limpa o mês num reprocessamento
        if n_quarentena or DeltaTable.isDeltaTable(spark, destino_q):
            gravar_particao(spark, quarentena.withColumn("_processed_at", agora), destino_q, ano, mes, recriar)

        # Um commit por mês: se cair no meio, os meses já gravados não são refeitos
        extras = (f" · cópias removidas: {copias}" if copias else "") + (
            f" · quarentena: {n_quarentena}" if n_quarentena else ""
        )
        print(f"  {ano}-{mes:02d}: {linhas:,} linhas{extras} · {time.monotonic() - t0:.1f} s")

    return fila
