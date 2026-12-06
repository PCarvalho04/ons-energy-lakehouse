#!/usr/bin/env bash
# Roda o Terraform pela imagem Docker oficial, sem instalar nada na máquina.
#
# Uso (na raiz do repositório):
#   ./infra/terraform.sh init
#   ./infra/terraform.sh plan
#   ./infra/terraform.sh apply
#
# As credenciais vêm do .env e entram como variáveis TF_VAR_*; não ficam em arquivo .tf.
set -euo pipefail

TERRAFORM_IMAGE="hashicorp/terraform:1.17.3"

cd "$(dirname "$0")/.."
set -a
# shellcheck disable=SC1091
. ./.env
set +a

tty=()
[ -t 0 ] && tty=(-t)

exec docker run --rm -i "${tty[@]}" \
  --network host \
  --user "$(id -u):$(id -g)" \
  -e HOME=/tmp \
  -e TF_VAR_minio_server="${MINIO_ENDPOINT#http://}" \
  -e TF_VAR_minio_user="$MINIO_ROOT_USER" \
  -e TF_VAR_minio_password="$MINIO_ROOT_PASSWORD" \
  -e TF_VAR_bronze_bucket="$BRONZE_BUCKET" \
  -e TF_VAR_silver_bucket="$SILVER_BUCKET" \
  -e TF_VAR_ingestao_access_key="$INGESTAO_ACCESS_KEY" \
  -e TF_VAR_ingestao_secret_key="$INGESTAO_SECRET_KEY" \
  -e TF_VAR_transformacao_access_key="$TRANSFORMACAO_ACCESS_KEY" \
  -e TF_VAR_transformacao_secret_key="$TRANSFORMACAO_SECRET_KEY" \
  -e TF_VAR_leitura_access_key="$LEITURA_ACCESS_KEY" \
  -e TF_VAR_leitura_secret_key="$LEITURA_SECRET_KEY" \
  -v "$PWD/infra/terraform:/work" \
  -w /work \
  "$TERRAFORM_IMAGE" "$@"
