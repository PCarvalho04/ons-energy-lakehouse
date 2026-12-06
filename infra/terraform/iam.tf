# Usuários do pipeline com permissão mínima (D16). O administrador fica só para o Terraform.

locals {
  bronze = "arn:aws:s3:::${minio_s3_bucket.bronze.bucket}"
  silver = "arn:aws:s3:::${minio_s3_bucket.silver.bucket}"
}

# --- Ingestão: ONS -> bronze ---------------------------------------------------------
# Lê e grava a bronze, mas não apaga. Com o versionamento ligado, sobrescrever cria uma
# versão nova e a anterior continua guardada: a ingestão não consegue destruir histórico.

resource "minio_iam_policy" "ingestao" {
  name = "ons-ingestao"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "ListarBronze"
        Effect   = "Allow"
        Action   = ["s3:ListBucket"] # sem ele, ler um manifesto inexistente dá AccessDenied em vez de NoSuchKey
        Resource = [local.bronze]
      },
      {
        Sid    = "LerEGravarBronze"
        Effect = "Allow"
        Action = [
          "s3:GetObject",
          "s3:PutObject",
          "s3:AbortMultipartUpload", # upload_fileobj usa multipart em arquivo grande
          "s3:ListMultipartUploadParts",
        ]
        Resource = ["${local.bronze}/*"]
      },
    ]
  })
}

resource "minio_iam_user" "ingestao" {
  name   = var.ingestao_access_key
  secret = var.ingestao_secret_key
}

resource "minio_iam_user_policy_attachment" "ingestao" {
  user_name   = minio_iam_user.ingestao.name
  policy_name = minio_iam_policy.ingestao.name
}

# --- Transformação: bronze -> silver (Spark) ------------------------------------------
# Só lê a bronze. Na silver, apaga também: o Delta reescreve arquivos e o VACUUM remove os antigos.

resource "minio_iam_policy" "transformacao" {
  name = "ons-transformacao"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "ListarBronzeESilver"
        Effect   = "Allow"
        Action   = ["s3:ListBucket", "s3:ListBucketMultipartUploads"]
        Resource = [local.bronze, local.silver]
      },
      {
        Sid      = "LerBronze"
        Effect   = "Allow"
        Action   = ["s3:GetObject"]
        Resource = ["${local.bronze}/*"]
      },
      {
        Sid    = "GerenciarSilver"
        Effect = "Allow"
        Action = [
          "s3:GetObject",
          "s3:PutObject",
          "s3:DeleteObject",
          "s3:AbortMultipartUpload",
          "s3:ListMultipartUploadParts",
        ]
        Resource = ["${local.silver}/*"]
      },
    ]
  })
}

resource "minio_iam_user" "transformacao" {
  name   = var.transformacao_access_key
  secret = var.transformacao_secret_key
}

resource "minio_iam_user_policy_attachment" "transformacao" {
  user_name   = minio_iam_user.transformacao.name
  policy_name = minio_iam_policy.transformacao.name
}

# --- Leitura: silver -> gold (dbt + DuckDB) -------------------------------------------
# A gold mora num arquivo DuckDB local (D18). O dbt só precisa ler a silver.

resource "minio_iam_policy" "leitura" {
  name = "ons-leitura"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "ListarSilver"
        Effect   = "Allow"
        Action   = ["s3:ListBucket"]
        Resource = [local.silver]
      },
      {
        Sid      = "LerSilver"
        Effect   = "Allow"
        Action   = ["s3:GetObject"]
        Resource = ["${local.silver}/*"]
      },
    ]
  })
}

resource "minio_iam_user" "leitura" {
  name   = var.leitura_access_key
  secret = var.leitura_secret_key
}

resource "minio_iam_user_policy_attachment" "leitura" {
  user_name   = minio_iam_user.leitura.name
  policy_name = minio_iam_policy.leitura.name
}
