# 로그(결정 0026 결정 1): VM Ops Agent가 수집기 로그와 systemd 로그를 Cloud Logging에 보낸다.
locals {
  collector_sa = "serviceAccount:${google_compute_instance.collector.service_account[0].email}"
}

resource "google_project_iam_member" "collector_log_writer" {
  project = var.project
  role    = "roles/logging.logWriter"
  member  = local.collector_sa
}

resource "google_project_iam_member" "collector_metric_writer" {
  project = var.project
  role    = "roles/monitoring.metricWriter"
  member  = local.collector_sa
}

# 장기 보관: Cloud Logging 기본 보관(30일) 밖으로 VM 로그를 GCS에 시간 단위 파일로 내보낸다.
resource "google_storage_bucket" "logs" {
  name                        = "transportacle-logs"
  location                    = "US-CENTRAL1"
  storage_class               = "STANDARD"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = false

  lifecycle_rule {
    condition {
      age = 30
    }
    action {
      type          = "SetStorageClass"
      storage_class = "NEARLINE"
    }
  }
}

resource "google_logging_project_sink" "vm_logs_to_gcs" {
  name                   = "vm-logs-to-gcs"
  destination            = "storage.googleapis.com/${google_storage_bucket.logs.name}"
  filter                 = "resource.type=\"gce_instance\" AND (log_id(\"collector_json\") OR log_id(\"collector_multi_json\") OR log_id(\"journald\") OR log_id(\"syslog\"))"
  unique_writer_identity = true
}

resource "google_storage_bucket_iam_member" "sink_writer" {
  bucket = google_storage_bucket.logs.name
  role   = "roles/storage.objectCreator"
  member = google_logging_project_sink.vm_logs_to_gcs.writer_identity
}

# 로그 분석(결정 0026 보강 O2): 기본 로그 버킷을 Log Analytics로 올리고 BigQuery 연결 데이터셋을 만든다.
# SQL로 로그를 조회한다(콘솔 Log Analytics 또는 BigQuery). 올린 뒤에는 되돌릴 수 없다.
resource "google_logging_project_bucket_config" "default" {
  project          = var.project
  location         = "global"
  bucket_id        = "_Default"
  retention_days   = 30
  enable_analytics = true
}

resource "google_logging_linked_dataset" "logs" {
  link_id     = "transportacle_logs"
  bucket      = google_logging_project_bucket_config.default.id
  description = "Cloud Logging _Default 버킷 연결(읽기 전용)"
}
