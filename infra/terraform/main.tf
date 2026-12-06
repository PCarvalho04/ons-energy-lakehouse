provider "minio" {
  minio_server   = var.minio_server
  minio_user     = var.minio_user
  minio_password = var.minio_password
  minio_ssl      = false
}

# Bronze: cópia fiel da fonte. O versionamento guarda a versão anterior quando o ONS
# reescreve um arquivo com o mesmo nome (D8).
resource "minio_s3_bucket" "bronze" {
  bucket = var.bronze_bucket
}

resource "minio_s3_bucket_versioning" "bronze" {
  bucket = minio_s3_bucket.bronze.bucket

  versioning_configuration {
    status = "Enabled"
  }
}

# Silver: sem versionamento do bucket. O histórico fica no _delta_log (time travel),
# e versionar o bucket guardaria cada arquivo duas vezes.
resource "minio_s3_bucket" "silver" {
  bucket = var.silver_bucket
}
