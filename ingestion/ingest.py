"""Ingestão incremental: S3 público do ONS -> bronze (MinIO).

Copia os arquivos Parquet exatamente como vêm, sem transformar nada.
Um arquivo é copiado quando é novo ou quando a ETag mudou (D8 em docs/07):
o ONS reescreve com o mesmo nome o arquivo do período aberto e, às vezes,
o de meses já fechados.

Uso:
    uv run python ingestion/ingest.py                  # todos os conjuntos
    uv run python ingestion/ingest.py --dataset carga  # só um
    uv run python ingestion/ingest.py --dry-run        # só mostra o que faria
"""

import argparse
import json
import os
import re
import time
from datetime import UTC, datetime
from pathlib import Path

import boto3
import yaml
from botocore import UNSIGNED
from botocore.config import Config
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
DATASETS_FILE = Path(__file__).resolve().parent / "datasets.yml"

# CARGA_ENERGIA_2026.parquet  ->  ano=2026
# GERACAO_USINA-2_2026_09.parquet  ->  ano=2026, mes=09
PERIODO = re.compile(r"_(\d{4})(?:_(\d{2}))?\.parquet$")


def clientes():
    ons = boto3.client("s3", region_name="us-east-1", config=Config(signature_version=UNSIGNED))
    # Usuário da ingestão: lê e grava a bronze, mas não apaga e não vê a silver (D16)
    bronze = boto3.client(
        "s3",
        endpoint_url=os.environ["MINIO_ENDPOINT"],
        aws_access_key_id=os.environ["INGESTAO_ACCESS_KEY"],
        aws_secret_access_key=os.environ["INGESTAO_SECRET_KEY"],
        region_name="us-east-1",
    )
    return ons, bronze


def listar_fonte(ons, bucket, pasta, arquivo, inicio):
    """Arquivos Parquet do conjunto a partir de `inicio` (AAAA-MM)."""
    ano_ini, mes_ini = (int(x) for x in inicio.split("-"))
    paginas = ons.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=f"dataset/{pasta}/{arquivo}_")
    for pagina in paginas:
        for obj in pagina.get("Contents", []):
            m = PERIODO.search(obj["Key"])
            if not m:
                continue
            ano, mes = int(m.group(1)), m.group(2)
            # Arquivo anual entra inteiro se o ano começa antes do corte (D2: o recorte é na silver)
            if ano < ano_ini or (mes and ano == ano_ini and int(mes) < mes_ini):
                continue
            yield obj, ano, mes


def tamanho(n):
    return f"{n / 2**20:.1f} MiB" if n >= 2**20 else f"{n / 2**10:.0f} KiB"


def chave_bronze(nome, arquivo_fonte, ano, mes):
    particao = f"ano={ano}/mes={mes}" if mes else f"ano={ano}"
    return f"{nome}/{particao}/{arquivo_fonte}"


def ler_manifesto(bronze, bucket, nome):
    try:
        corpo = bronze.get_object(Bucket=bucket, Key=f"_manifest/{nome}.json")["Body"].read()
    except bronze.exceptions.NoSuchKey:
        return {}
    return json.loads(corpo)


def gravar_manifesto(bronze, bucket, nome, manifesto):
    bronze.put_object(
        Bucket=bucket,
        Key=f"_manifest/{nome}.json",
        Body=json.dumps(manifesto, indent=2, ensure_ascii=False).encode(),
        ContentType="application/json",
    )


def copiar(ons, bronze, bucket_fonte, obj, bucket_bronze, destino, ingerido_em):
    """Copia em streaming; os metadados vão no objeto, não no dado."""
    resposta = ons.get_object(Bucket=bucket_fonte, Key=obj["Key"], IfMatch=obj["ETag"])
    bronze.upload_fileobj(
        resposta["Body"],
        bucket_bronze,
        destino,
        ExtraArgs={
            "Metadata": {
                "source-key": obj["Key"],
                "source-etag": obj["ETag"].strip('"'),
                "source-last-modified": obj["LastModified"].isoformat(),
                "ingested-at": ingerido_em,
            }
        },
    )


def ingerir(nome, cfg, ons, bronze, dry_run):
    bucket_fonte = os.environ["ONS_BUCKET"]
    bucket_bronze = os.environ["BRONZE_BUCKET"]
    inicio = os.environ["BACKFILL_START"]

    manifesto = ler_manifesto(bronze, bucket_bronze, nome)
    novos = alterados = iguais = 0
    bytes_copiados = 0
    t0 = time.monotonic()

    for obj, ano, mes in listar_fonte(ons, bucket_fonte, cfg["pasta"], cfg["arquivo"], inicio):
        arquivo_fonte = obj["Key"].rsplit("/", 1)[-1]
        etag = obj["ETag"].strip('"')
        anterior = manifesto.get(arquivo_fonte)

        if anterior and anterior["etag"] == etag:
            iguais += 1
            continue

        status = "ALTERADO" if anterior else "NOVO"
        modificado = f"{obj['LastModified']:%Y-%m-%d %H:%M}"
        print(f"  {status:<8} {arquivo_fonte}  ({tamanho(obj['Size'])}, modificado em {modificado})")
        if anterior:
            alterados += 1
        else:
            novos += 1
        bytes_copiados += obj["Size"]
        if dry_run:
            continue

        ingerido_em = datetime.now(UTC).isoformat(timespec="seconds")
        destino = chave_bronze(nome, arquivo_fonte, ano, mes)
        copiar(ons, bronze, bucket_fonte, obj, bucket_bronze, destino, ingerido_em)

        manifesto[arquivo_fonte] = {
            "etag": etag,
            "last_modified": obj["LastModified"].isoformat(),
            "size": obj["Size"],
            "bronze_key": destino,
            "ingested_at": ingerido_em,
        }
        # Grava a cada arquivo: se cair no meio, a próxima execução continua de onde parou
        gravar_manifesto(bronze, bucket_bronze, nome, manifesto)

    segundos = time.monotonic() - t0
    print(
        f"[{nome}] novos: {novos} · alterados: {alterados} · inalterados: {iguais}"
        f" · {'a copiar' if dry_run else 'copiados'}: {tamanho(bytes_copiados)} em {segundos:.1f} s"
    )


def main():
    load_dotenv(ROOT / ".env")
    datasets = yaml.safe_load(DATASETS_FILE.read_text())["datasets"]

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dataset", choices=sorted(datasets), help="ingere só este conjunto")
    parser.add_argument("--dry-run", action="store_true", help="lista o que seria copiado, sem copiar")
    args = parser.parse_args()

    ons, bronze = clientes()
    for nome, cfg in datasets.items():
        if args.dataset and nome != args.dataset:
            continue
        print(f"[{nome}] s3://{os.environ['ONS_BUCKET']}/dataset/{cfg['pasta']}/")
        ingerir(nome, cfg, ons, bronze, args.dry_run)


if __name__ == "__main__":
    main()
