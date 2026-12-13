# 서빙(결정 0024 결정 4, F008): 수집기와 다른 VM. 외부 IP 없이 Cloud NAT로 나가고, SSH는 IAP 터널로만 들어온다.
# 크기는 F008 측정으로 정한다(e2-small로 재고, M + O ≤ 0.9 × MemTotal 이면 낮춘다).

resource "google_project_service" "iap" {
  service            = "iap.googleapis.com"
  disable_on_destroy = false
}

resource "google_service_account" "serving" {
  account_id   = "serving"
  display_name = "transportacle serving VM"
}

resource "google_storage_bucket_iam_member" "serving_read_raw" {
  bucket = google_storage_bucket.raw.name
  role   = "roles/storage.objectViewer"
  member = "serviceAccount:${google_service_account.serving.email}"
}

resource "google_project_iam_member" "serving_log_writer" {
  project = var.project
  role    = "roles/logging.logWriter"
  member  = "serviceAccount:${google_service_account.serving.email}"
}

resource "google_project_iam_member" "serving_metric_writer" {
  project = var.project
  role    = "roles/monitoring.metricWriter"
  member  = "serviceAccount:${google_service_account.serving.email}"
}

resource "google_compute_router" "nat" {
  name    = "nat-router"
  region  = var.region
  network = "default"
}

resource "google_compute_router_nat" "nat" {
  name                               = "nat"
  router                             = google_compute_router.nat.name
  region                             = var.region
  nat_ip_allocate_option             = "AUTO_ONLY"
  source_subnetwork_ip_ranges_to_nat = "ALL_SUBNETWORKS_ALL_IP_RANGES"
  log_config {
    enable = true
    filter = "ERRORS_ONLY"
  }
}

resource "google_compute_firewall" "iap_ssh" {
  name          = "allow-iap-ssh-serving"
  network       = "default"
  direction     = "INGRESS"
  source_ranges = ["35.235.240.0/20"] # IAP TCP 전달 대역
  target_tags   = ["serving", "iap-ssh"]
  allow {
    protocol = "tcp"
    ports    = ["22"]
  }
}

resource "google_compute_instance" "serving" {
  name         = "serving"
  machine_type = "e2-small"
  zone         = var.zone
  tags         = ["serving"]

  boot_disk {
    auto_delete = true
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
    email  = google_service_account.serving.email
    scopes = ["https://www.googleapis.com/auth/cloud-platform"]
  }

  shielded_instance_config {
    enable_integrity_monitoring = true
    enable_secure_boot          = true
    enable_vtpm                 = true
  }

  allow_stopping_for_update = true # 크기 변경(F008 측정 뒤)

  lifecycle {
    ignore_changes = [metadata, boot_disk[0].initialize_params[0].image]
  }
}
