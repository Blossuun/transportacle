terraform {
  required_version = ">= 1.5"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 7.0"
    }
  }

  # 상태 버킷은 Terraform 밖에서 한 번 만들었다(12-13):
  # gcloud storage buckets create gs://transportacle-tfstate --location=us-central1 --uniform-bucket-level-access --public-access-prevention
  # gcloud storage buckets update gs://transportacle-tfstate --versioning
  # 인증: GOOGLE_OAUTH_ACCESS_TOKEN=$(gcloud auth print-access-token) 또는 ADC.
  backend "gcs" {
    bucket = "transportacle-tfstate"
    prefix = "infra"
  }
}

provider "google" {
  project = var.project
  region  = var.region
  zone    = var.zone

  # 가져온 자원에 goog-terraform-provisioned 라벨을 붙이지 않는다(붙이면 기존 자원이 바뀐다).
  add_terraform_attribution_label = false
}
