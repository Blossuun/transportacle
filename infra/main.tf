# 결정 0024: 역할별 GCP 자원. 지금은 손으로 만든 기존 자원 두 개를 가져온 상태다(F019).

# 수집: 무료 등급 e2-micro에 수집기만 둔다.
resource "google_compute_instance" "collector" {
  name         = "collector"
  machine_type = "e2-micro"
  zone         = var.zone

  key_revocation_action_type = "NONE"

  boot_disk {
    auto_delete = true
    device_name = "collector"
    guest_os_features = ["UEFI_COMPATIBLE", "VIRTIO_SCSI_MULTIQUEUE", "GVNIC", "SEV_CAPABLE",
    "SEV_SNP_CAPABLE", "SEV_LIVE_MIGRATABLE_V2", "IDPF", "SUSPEND_SAFE_FPR"]
    initialize_params {
      image = "debian-cloud/debian-13"
      size  = 30
      type  = "pd-standard"
    }
  }

  network_interface {
    network    = "default"
    subnetwork = "default"
    stack_type = "IPV4_ONLY"
    access_config {
      network_tier = "PREMIUM" # 임시 외부 IP
    }
  }

  scheduling {
    automatic_restart   = true
    on_host_maintenance = "MIGRATE"
    provisioning_model  = "STANDARD"
  }

  service_account {
    email  = "collector-backup@${var.project}.iam.gserviceaccount.com"
    scopes = ["https://www.googleapis.com/auth/cloud-platform"]
  }

  shielded_instance_config {
    enable_integrity_monitoring = true
    enable_secure_boot          = false
    enable_vtpm                 = true
  }

  lifecycle {
    # ssh-keys는 gcloud compute ssh가 넣고 지우는 값이다(계정·키라 저장소에 두지 않는다).
    # 부트 이미지는 만든 뒤 바꿔도 디스크가 다시 만들어지지 않게 무시한다.
    ignore_changes = [metadata, boot_disk[0].initialize_params[0].image]
  }
}

# 보관: 원본 백업 버킷.
resource "google_storage_bucket" "raw" {
  name                        = "transportacle-raw-1"
  location                    = "US-CENTRAL1"
  storage_class               = "STANDARD"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = false

  encryption {
    customer_managed_encryption_enforcement_config {
      restriction_mode = "NotRestricted"
    }
    customer_supplied_encryption_enforcement_config {
      restriction_mode = "FullyRestricted"
    }
    google_managed_encryption_enforcement_config {
      restriction_mode = "NotRestricted"
    }
  }

  soft_delete_policy {
    retention_duration_seconds = 604800
  }
}
