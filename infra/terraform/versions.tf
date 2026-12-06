terraform {
  required_version = "~> 1.17"

  required_providers {
    # Provider da comunidade para o MinIO: fala com a API S3 e com a API de administração
    minio = {
      source  = "aminueza/minio"
      version = "~> 3.48"
    }
  }

  # State local (D15). Na AWS seria um backend "s3" com use_lockfile = true.
}
