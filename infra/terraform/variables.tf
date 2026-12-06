variable "minio_server" {
  description = "host:porta da API S3 do MinIO, sem http://"
  type        = string
  default     = "localhost:9000"
}

variable "minio_user" {
  description = "Usuário administrador do MinIO (MINIO_ROOT_USER do .env)"
  type        = string
}

variable "minio_password" {
  description = "Senha do administrador do MinIO (MINIO_ROOT_PASSWORD do .env)"
  type        = string
  sensitive   = true
}

variable "bronze_bucket" {
  description = "Bucket da camada bronze (BRONZE_BUCKET do .env)"
  type        = string
  default     = "bronze"
}

variable "silver_bucket" {
  description = "Bucket da camada silver (SILVER_BUCKET do .env)"
  type        = string
  default     = "silver"
}

variable "ingestao_access_key" {
  description = "Usuário da ingestão (INGESTAO_ACCESS_KEY do .env)"
  type        = string
  default     = "ons-ingestao"
}

variable "ingestao_secret_key" {
  description = "Senha do usuário da ingestão (INGESTAO_SECRET_KEY do .env)"
  type        = string
  sensitive   = true
}

variable "transformacao_access_key" {
  description = "Usuário dos jobs Spark (TRANSFORMACAO_ACCESS_KEY do .env)"
  type        = string
  default     = "ons-transformacao"
}

variable "transformacao_secret_key" {
  description = "Senha do usuário dos jobs Spark (TRANSFORMACAO_SECRET_KEY do .env)"
  type        = string
  sensitive   = true
}

variable "leitura_access_key" {
  description = "Usuário só de leitura da silver, usado pelo dbt (LEITURA_ACCESS_KEY do .env)"
  type        = string
  default     = "ons-leitura"
}

variable "leitura_secret_key" {
  description = "Senha do usuário de leitura (LEITURA_SECRET_KEY do .env)"
  type        = string
  sensitive   = true
}
