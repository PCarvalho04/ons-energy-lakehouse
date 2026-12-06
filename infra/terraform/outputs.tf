output "buckets" {
  description = "Buckets das camadas, para conferência"
  value = {
    bronze = minio_s3_bucket.bronze.bucket
    silver = minio_s3_bucket.silver.bucket
  }
}
