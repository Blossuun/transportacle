# F034, 결정 0031: Cloud Run Grafana. 로그인 없이 공개 대시보드만 본다(익명 Viewer).
# 편집·설정은 관리자 로그인(비밀번호는 Secret Manager, 값은 Terraform 밖에서 넣는다). 대시보드·데이터 출처는 Git 파일에서 복원.
# 공개라서 Grafana 서비스 계정은 지표 보기와 집계 표(gold/quality) 읽기만 갖는다. 원본(raw)은 읽지 못한다.

resource "google_project_service" "grafana" {
  for_each           = toset(["run.googleapis.com", "secretmanager.googleapis.com", "cloudresourcemanager.googleapis.com"])
  service            = each.key
  disable_on_destroy = false
}

resource "google_service_account" "grafana" {
  account_id   = "grafana-viewer"
  display_name = "Grafana 공개 대시보드(읽기 전용, 키 없음)"
}

resource "google_project_iam_member" "grafana" {
  for_each = toset(["roles/monitoring.viewer", "roles/bigquery.jobUser"])
  project  = var.project
  role     = each.key
  member   = "serviceAccount:${google_service_account.grafana.email}"
}

# ---- 집계 표(BigQuery 외부 표, 버킷 gold/quality를 그대로 읽는다) ----
resource "google_bigquery_dataset" "public" {
  dataset_id  = "transportacle_public"
  location    = var.region
  description = "공개 대시보드용 집계 표만. 원본·편 단위 자료는 두지 않는다."
}

resource "google_bigquery_dataset_iam_member" "grafana" {
  dataset_id = google_bigquery_dataset.public.dataset_id
  role       = "roles/bigquery.dataViewer"
  member     = "serviceAccount:${google_service_account.grafana.email}"
}

resource "google_bigquery_table" "quality_daily" {
  dataset_id          = google_bigquery_dataset.public.dataset_id
  table_id            = "quality_daily"
  deletion_protection = false
  description         = "날짜·정류장별 모델 품질(F029). 출처 gs://${google_storage_bucket.raw.name}/lake/gold/quality/"
  external_data_configuration {
    autodetect    = true
    source_format = "PARQUET"
    source_uris   = ["gs://${google_storage_bucket.raw.name}/lake/gold/quality/*metrics.parquet"]
  }
}

# 외부 표는 조회하는 쪽 권한으로 GCS를 읽는다. 객체는 gold/quality 아래만, 목록은 버킷 단위(파일 이름만 보임).
resource "google_storage_bucket_iam_member" "grafana_quality" {
  bucket = google_storage_bucket.raw.name
  role   = "roles/storage.objectViewer"
  member = "serviceAccount:${google_service_account.grafana.email}"
  condition {
    title      = "gold-quality-only"
    expression = "resource.type == \"storage.googleapis.com/Bucket\" || resource.name.startsWith(\"projects/_/buckets/${google_storage_bucket.raw.name}/objects/lake/gold/quality/\")"
  }
}

# ---- 수집 요청 지표(대시보드의 요청 수·실패 종류·응답 시간) ----
resource "google_logging_metric" "collector_requests" {
  name   = "collector_requests"
  filter = "log_id(\"collector_json\") AND jsonPayload.event=\"request\" AND NOT jsonPayload.test=true"
  metric_descriptor {
    metric_kind = "DELTA"
    value_type  = "INT64"
    labels {
      key = "api"
    }
    labels {
      key = "kind"
    }
  }
  label_extractors = {
    api  = "EXTRACT(jsonPayload.api)"
    kind = "EXTRACT(jsonPayload.kind)"
  }
}

resource "google_logging_metric" "collector_latency" {
  name            = "collector_latency_ms"
  filter          = "log_id(\"collector_json\") AND jsonPayload.event=\"request\" AND NOT jsonPayload.test=true"
  value_extractor = "EXTRACT(jsonPayload.elapsed_ms)"
  metric_descriptor {
    metric_kind = "DELTA"
    value_type  = "DISTRIBUTION"
    unit        = "ms"
    labels {
      key = "api"
    }
  }
  label_extractors = {
    api = "EXTRACT(jsonPayload.api)"
  }
  bucket_options {
    exponential_buckets {
      num_finite_buckets = 20
      growth_factor      = 1.5
      scale              = 50
    }
  }
}

# ---- 서빙·배치 지표(journald, Ops Agent: infra/vm/ops-agent-journald.yaml) ----
resource "google_logging_metric" "serving_lag" {
  name            = "serving_lag_s"
  filter          = "log_id(\"journald\") AND jsonPayload._SYSTEMD_UNIT=\"serving.service\" AND jsonPayload.MESSAGE:\"INFO state as_of=\" AND jsonPayload.MESSAGE:\"lag_s=\" AND NOT jsonPayload.MESSAGE:\"lag_s=na\""
  value_extractor = "REGEXP_EXTRACT(jsonPayload.MESSAGE, \"lag_s=([0-9.]+)\")"
  metric_descriptor {
    metric_kind = "DELTA"
    value_type  = "DISTRIBUTION"
    unit        = "s"
  }
  bucket_options {
    exponential_buckets {
      num_finite_buckets = 20
      growth_factor      = 1.6
      scale              = 0.1
    }
  }
}

resource "google_logging_metric" "serving_errors" {
  name   = "serving_errors"
  filter = "log_id(\"journald\") AND jsonPayload._SYSTEMD_UNIT=\"serving.service\" AND (jsonPayload.MESSAGE:\" WARNING \" OR jsonPayload.MESSAGE:\" ERROR \" OR jsonPayload.MESSAGE:\"Traceback\")"
  metric_descriptor {
    metric_kind = "DELTA"
    value_type  = "INT64"
  }
}

resource "google_logging_metric" "batch_events" {
  name   = "batch_events"
  filter = "log_id(\"journald\") AND jsonPayload._SYSTEMD_UNIT=\"dagster-daemon.service\" AND (jsonPayload.MESSAGE:\"RUN_SUCCESS\" OR jsonPayload.MESSAGE:\"RUN_FAILURE\" OR jsonPayload.MESSAGE:\"ASSET_CHECK_EVALUATION\")"
  metric_descriptor {
    metric_kind = "DELTA"
    value_type  = "INT64"
    labels {
      key = "event"
    }
  }
  label_extractors = {
    event = "REGEXP_EXTRACT(jsonPayload.MESSAGE, \"(RUN_SUCCESS|RUN_FAILURE|check '[a-z_]+' on '[a-z_0-9]+' (?:passed|failed))\")"
  }
}

# ---- 설정 파일(Git → 버킷 → Cloud Run 읽기 전용 마운트) ----
resource "google_storage_bucket" "grafana_config" {
  name                        = "${var.project}-grafana-config"
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = true
}

locals {
  grafana_files = {
    "provisioning/datasources/datasources.yaml" = "grafana/datasources.yaml"
    "provisioning/dashboards/dashboards.yaml"   = "grafana/dashboards.yaml"
    "dashboards/public.json"                    = "grafana/dashboards/public.json"
  }
}

resource "google_storage_bucket_object" "grafana" {
  for_each = local.grafana_files
  bucket   = google_storage_bucket.grafana_config.name
  name     = each.key
  source   = "${path.module}/${each.value}"
}

resource "google_storage_bucket_iam_member" "grafana_config" {
  bucket = google_storage_bucket.grafana_config.name
  role   = "roles/storage.objectViewer"
  member = "serviceAccount:${google_service_account.grafana.email}"
}

# ---- 관리자 비밀번호(값은 gcloud로 직접 넣는다: runbook "Grafana") ----
resource "google_secret_manager_secret" "grafana_admin" {
  secret_id = "grafana-admin-password"
  replication {
    auto {}
  }
  depends_on = [google_project_service.grafana]
}

resource "google_secret_manager_secret_iam_member" "grafana_admin" {
  secret_id = google_secret_manager_secret.grafana_admin.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.grafana.email}"
}

# ---- Cloud Run ----
resource "google_cloud_run_v2_service" "grafana" {
  name                = "grafana"
  location            = var.region
  ingress             = "INGRESS_TRAFFIC_ALL"
  deletion_protection = false

  template {
    service_account       = google_service_account.grafana.email
    execution_environment = "EXECUTION_ENVIRONMENT_GEN2" # GCS 마운트
    scaling {
      min_instance_count = 0
      max_instance_count = 1
    }
    volumes {
      name = "config"
      gcs {
        bucket    = google_storage_bucket.grafana_config.name
        read_only = true
      }
    }
    containers {
      image = "docker.io/grafana/grafana:13.3.3"
      ports {
        container_port = 3000
      }
      resources {
        limits = {
          cpu    = "1"
          memory = "1Gi"
        }
        cpu_idle = true
      }
      volume_mounts {
        name       = "config"
        mount_path = "/grafana-config"
      }
      dynamic "env" {
        for_each = {
          GF_PATHS_PROVISIONING                     = "/grafana-config/provisioning"
          GF_PLUGINS_PREINSTALL_SYNC                = "grafana-bigquery-datasource@3.6.0"
          GF_AUTH_ANONYMOUS_ENABLED                 = "true"
          GF_AUTH_ANONYMOUS_ORG_ROLE                = "Viewer"
          GF_AUTH_ANONYMOUS_HIDE_VERSION            = "true"
          GF_USERS_ALLOW_SIGN_UP                    = "false"
          GF_USERS_VIEWERS_CAN_EDIT                 = "false"
          GF_EXPLORE_ENABLED                        = "false"
          GF_SNAPSHOTS_ENABLED                      = "false"
          GF_ANALYTICS_REPORTING_ENABLED            = "false"
          GF_ANALYTICS_CHECK_FOR_UPDATES            = "false"
          GF_SECURITY_ADMIN_USER                    = "admin"
          GF_SECURITY_DISABLE_GRAVATAR              = "true"
          GF_DASHBOARDS_DEFAULT_HOME_DASHBOARD_PATH = "/grafana-config/dashboards/public.json"
        }
        content {
          name  = env.key
          value = env.value
        }
      }
      env {
        name  = "CONFIG_SHA" # 설정 파일이 바뀌면 새 리비전으로 다시 읽는다(GCS 마운트 변경은 실행 중엔 안 보일 수 있음)
        value = sha1(join("", [for k, v in local.grafana_files : filesha1("${path.module}/${v}")]))
      }
      env {
        name = "GF_SECURITY_ADMIN_PASSWORD"
        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.grafana_admin.secret_id
            version = "latest"
          }
        }
      }
      startup_probe {
        tcp_socket {
          port = 3000
        }
        period_seconds    = 5
        failure_threshold = 36
      }
    }
  }

  depends_on = [google_project_service.grafana, google_secret_manager_secret_iam_member.grafana_admin,
  google_storage_bucket_object.grafana]
}

resource "google_cloud_run_v2_service_iam_member" "public" {
  name     = google_cloud_run_v2_service.grafana.name
  location = google_cloud_run_v2_service.grafana.location
  role     = "roles/run.invoker"
  member   = "allUsers"
}

output "grafana_url" {
  value = google_cloud_run_v2_service.grafana.uri
}
