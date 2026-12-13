# 배치(결정 0028, F010): Dagster(웹 서버·데몬·실행)를 수집·서빙과 다른 VM에 둔다.
# 산출물은 VM 디스크에서 만들고 끝나면 버킷 lake/gold/에 동기화한다(사용자 "A VM 디스크+버킷 동기화" 12-13).
# 외부 IP 없음(Cloud NAT), SSH·웹 화면은 IAP 터널로만.

resource "google_service_account" "batch" {
  account_id   = "batch-dagster"
  display_name = "transportacle batch VM (Dagster)"
}

# 원본 읽기 + lake/gold 쓰기. 버킷 단위 권한이라 쓰기 범위는 코드(gold_sync)가 lake/gold/로 한정한다.
resource "google_storage_bucket_iam_member" "batch_raw" {
  bucket = google_storage_bucket.raw.name
  role   = "roles/storage.objectAdmin"
  member = "serviceAccount:${google_service_account.batch.email}"
}

resource "google_project_iam_member" "batch_log_writer" {
  project = var.project
  role    = "roles/logging.logWriter"
  member  = "serviceAccount:${google_service_account.batch.email}"
}

resource "google_project_iam_member" "batch_metric_writer" {
  project = var.project
  role    = "roles/monitoring.metricWriter"
  member  = "serviceAccount:${google_service_account.batch.email}"
}

resource "google_compute_instance" "batch" {
  name         = "batch"
  machine_type = "e2-medium" # F010에서 측정한 최대 메모리로 다시 정한다
  zone         = var.zone
  tags         = ["iap-ssh"]

  boot_disk {
    auto_delete = false # 산출물·Dagster 실행 기록이 디스크에 있다
    initialize_params {
      image = "debian-cloud/debian-13"
      size  = 20
      type  = "pd-balanced"
    }
  }

  network_interface {
    network    = "default"
    subnetwork = "default"
    stack_type = "IPV4_ONLY" # 외부 IP 없음
  }

  scheduling {
    automatic_restart   = true
    on_host_maintenance = "MIGRATE"
  }

  service_account {
    email  = google_service_account.batch.email
    scopes = ["https://www.googleapis.com/auth/cloud-platform"]
  }

  shielded_instance_config {
    enable_integrity_monitoring = true
    enable_secure_boot          = true
    enable_vtpm                 = true
  }

  allow_stopping_for_update = true

  lifecycle {
    ignore_changes = [metadata, boot_disk[0].initialize_params[0].image]
  }
}
