# 일회성 학습·실험(결정 0032): 스팟 VM은 infra/jobs/run_spot.ps1이 그때그때 만들고, 끝나면 스스로 지운다.
# 여기에는 오래 남는 것(서비스 계정·권한)만 둔다. VM 이름은 train- 로 시작해야 한다.

resource "google_service_account" "train" {
  account_id   = "train-job"
  display_name = "transportacle one-off training spot VM"
}

# 원본 버킷의 train/ 아래만 읽고 쓴다(목록 조회는 버킷 자체에 평가되므로 함께 허용).
resource "google_storage_bucket_iam_member" "train_raw" {
  bucket = google_storage_bucket.raw.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_service_account.train.email}"
  condition {
    title      = "train-prefix-only"
    expression = "resource.type == \"storage.googleapis.com/Bucket\" || resource.name.startsWith(\"projects/_/buckets/${google_storage_bucket.raw.name}/objects/train/\")"
  }
}

# 작업이 끝나면 자기 VM과 부트 디스크를 지운다. train- 접두 VM·디스크로만 한정.
resource "google_project_iam_member" "train_self_delete" {
  project = var.project
  role    = "roles/compute.instanceAdmin.v1"
  member  = "serviceAccount:${google_service_account.train.email}"
  condition {
    title      = "train-instances-only"
    expression = "resource.name.startsWith(\"projects/${var.project}/zones/${var.zone}/instances/train-\") || resource.name.startsWith(\"projects/${var.project}/zones/${var.zone}/disks/train-\")"
  }
}
