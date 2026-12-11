"""Confere, contra o MinIO de verdade, se cada usuário pode só o que deveria (D16).

Tenta cada operação com cada usuário e compara com a matriz esperada. Os objetos de
teste ficam no prefixo `_teste_permissao/` e o administrador apaga todas as versões no fim.

Uso:
    uv run python infra/testar_permissoes.py
"""

import os
import sys
import uuid
from pathlib import Path

import boto3
from botocore.exceptions import ClientError
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
BRONZE = os.environ["BRONZE_BUCKET"]
SILVER = os.environ["SILVER_BUCKET"]
PREFIXO = "_teste_permissao/"
CHAVE = f"{PREFIXO}{uuid.uuid4().hex}.txt"


def cliente(usuario, senha):
    return boto3.client(
        "s3",
        endpoint_url=os.environ["MINIO_ENDPOINT"],
        aws_access_key_id=usuario,
        aws_secret_access_key=senha,
        region_name="us-east-1",
    )


def operacoes(bucket):
    return {
        f"listar {bucket}": lambda s3: s3.list_objects_v2(Bucket=bucket, MaxKeys=1),
        f"gravar {bucket}": lambda s3: s3.put_object(Bucket=bucket, Key=CHAVE, Body=b"teste"),
        f"ler {bucket}": lambda s3: s3.get_object(Bucket=bucket, Key=CHAVE)["Body"].read(),
        f"apagar {bucket}": lambda s3: s3.delete_object(Bucket=bucket, Key=CHAVE),
    }


# Ordem importa: gravar antes de ler e apagar
ESPERADO = {
    "INGESTAO": {
        f"listar {BRONZE}": True, f"gravar {BRONZE}": True, f"ler {BRONZE}": True, f"apagar {BRONZE}": False,
        f"listar {SILVER}": False, f"gravar {SILVER}": False, f"ler {SILVER}": False, f"apagar {SILVER}": False,
        "criar bucket": False,
    },
    "TRANSFORMACAO": {
        f"listar {BRONZE}": True, f"gravar {BRONZE}": False, f"ler {BRONZE}": True, f"apagar {BRONZE}": False,
        f"listar {SILVER}": True, f"gravar {SILVER}": True, f"ler {SILVER}": True, f"apagar {SILVER}": True,
        "criar bucket": False,
    },
    "LEITURA": {
        f"listar {BRONZE}": False, f"gravar {BRONZE}": False, f"ler {BRONZE}": False, f"apagar {BRONZE}": False,
        f"listar {SILVER}": True, f"gravar {SILVER}": False, f"ler {SILVER}": True, f"apagar {SILVER}": False,
        "criar bucket": False,
    },
}  # fmt: skip


def tentar(s3, operacao):
    try:
        operacao(s3)
        return True
    except ClientError as erro:
        if erro.response["Error"]["Code"] in ("AccessDenied", "403"):
            return False
        raise


def limpar(admin):
    """Apaga todas as versões dos objetos de teste (a bronze é versionada)."""
    for bucket in (BRONZE, SILVER):
        versoes = admin.list_object_versions(Bucket=bucket, Prefix=PREFIXO)
        for item in versoes.get("Versions", []) + versoes.get("DeleteMarkers", []):
            admin.delete_object(Bucket=bucket, Key=item["Key"], VersionId=item["VersionId"])


def main():
    admin = cliente(os.environ["MINIO_ROOT_USER"], os.environ["MINIO_ROOT_PASSWORD"])
    todas = {
        **operacoes(BRONZE),
        **operacoes(SILVER),
        "criar bucket": lambda s3: s3.create_bucket(Bucket="nao-deveria-existir"),
    }
    erros = 0
    try:
        for nome, esperado in ESPERADO.items():
            s3 = cliente(os.environ[f"{nome}_ACCESS_KEY"], os.environ[f"{nome}_SECRET_KEY"])
            print(f"\n{os.environ[f'{nome}_ACCESS_KEY']}")
            for operacao, deve_poder in esperado.items():
                # Para testar ler/apagar sem depender da própria permissão de gravar, o admin grava antes
                if operacao.startswith(("ler", "apagar")):
                    admin.put_object(Bucket=operacao.split()[1], Key=CHAVE, Body=b"teste")
                pode = tentar(s3, todas[operacao])
                ok = pode == deve_poder
                erros += not ok
                rotulo = {True: "permitido", False: "negado"}
                aviso = "" if ok else f"  (esperado: {rotulo[deve_poder]})"
                print(f"  {'ok ' if ok else 'ERRO'}  {operacao:<18} {rotulo[pode]:<10}{aviso}")

        # A ingestão sobrescreve, mas não destrói: a versão anterior continua na bronze
        ingestao = cliente(os.environ["INGESTAO_ACCESS_KEY"], os.environ["INGESTAO_SECRET_KEY"])
        chave = f"{PREFIXO}sobrescrita.txt"
        ingestao.put_object(Bucket=BRONZE, Key=chave, Body=b"v1")
        ingestao.put_object(Bucket=BRONZE, Key=chave, Body=b"v2")
        versoes = len(admin.list_object_versions(Bucket=BRONZE, Prefix=chave).get("Versions", []))
        ok = versoes == 2
        erros += not ok
        print(f"\n  {'ok ' if ok else 'ERRO'}  sobrescrever na bronze guarda a versão anterior ({versoes} versões)")
    finally:
        limpar(admin)

    print(f"\n{'Tudo conforme a política.' if not erros else f'{erros} divergência(s).'}")
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(main())
