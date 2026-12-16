# 당일 날씨 수집(F011, 결정 0033): Cloud Scheduler가 10분마다 Cloud Run Job을 실행하고,
# 작업이 기상청 API허브(수원 119) 응답을 bus-raw에 발행한다. 버스 수집기와 따로 배포·실패한다.
# 이미지는 저장소 Dockerfile(수집기와 같은 이미지, 명령만 다름)을 Cloud Build로 만든다:
#   gcloud builds submit --tag <var.weather_job_image> .
# API허브 키는 Secret kma-apihub-key에 Terraform 밖에서 넣는다(값은 상태 파일에 남기지 않는다).

variable "weather_job_image" {
  type    = string
  default = "us-central1-docker.pkg.dev/transportacle/transportacle/collector:weather-2"
}

resource "google_project_service" "weather_job" {
  for_each           = toset(["artifactregistry.googleapis.com", "cloudbuild.googleapis.com", "cloudscheduler.googleapis.com"])
  service            = each.key
  disable_on_destroy = false
}

resource "google_artifact_registry_repository" "images" {
  repository_id = "transportacle"
  location      = var.region
  format        = "DOCKER"
  cleanup_policies {
    id     = "keep-recent"
    action = "KEEP"
    most_recent_versions {
      keep_count = 5
    }
  }
  depends_on = [google_project_service.weather_job]
}

resource "google_service_account" "weather_job" {
  account_id   = "weather-job"
  display_name = "transportacle weather ingest job (API허브 → bus-raw)"
}

resource "google_pubsub_topic_iam_member" "weather_publish" {
  topic  = google_pubsub_topic.bus_raw.id
  role   = "roles/pubsub.publisher"
  member = "serviceAccount:${google_service_account.weather_job.email}"
}

resource "google_secret_manager_secret" "kma_key" {
  secret_id = "kma-apihub-key"
  replication {
    auto {}
  }
}

resource "google_secret_manager_secret_iam_member" "weather_kma_key" {
  secret_id = google_secret_manager_secret.kma_key.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.weather_job.email}"
}

resource "google_cloud_run_v2_job" "weather" {
  name                = "weather-job"
  location            = var.region
  deletion_protection = false
  template {
    task_count = 1
    template {
      service_account = google_service_account.weather_job.email
      max_retries     = 1
      timeout         = "300s"
      containers {
        image   = var.weather_job_image
        command = ["python", "collector/weather_job.py"]
        env {
          name  = "PUBSUB_TOPIC"
          value = google_pubsub_topic.bus_raw.id
        }
        env {
          name = "KMA_APIHUB_KEY"
          value_source {
            secret_key_ref {
              secret  = google_secret_manager_secret.kma_key.secret_id
              version = "latest"
            }
          }
        }
        resources {
          limits = { cpu = "1", memory = "512Mi" }
        }
      }
    }
  }
  depends_on = [google_project_service.grafana, google_secret_manager_secret_iam_member.weather_kma_key]
}

# 스케줄러가 작업을 실행할 때 쓰는 계정(작업 계정과 같게 둔다: 이 작업만 실행 가능)
resource "google_cloud_run_v2_job_iam_member" "weather_invoker" {
  name     = google_cloud_run_v2_job.weather.name
  location = var.region
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.weather_job.email}"
}

resource "google_cloud_scheduler_job" "weather" {
  name      = "weather-job-every-10m"
  region    = var.region
  schedule  = "*/10 * * * *"
  time_zone = "Asia/Seoul"
  http_target {
    http_method = "POST"
    uri         = "https://run.googleapis.com/v2/projects/${var.project}/locations/${var.region}/jobs/${google_cloud_run_v2_job.weather.name}:run"
    oauth_token {
      service_account_email = google_service_account.weather_job.email
    }
  }
  retry_config {
    retry_count = 1
  }
  depends_on = [google_project_service.weather_job, google_cloud_run_v2_job_iam_member.weather_invoker]
}

# ---- 감시: 성공 줄이 40분 없거나, 오류 줄이 나오면 알린다(P2: 날씨는 결측 규칙으로 버틴다) ----
resource "google_logging_metric" "weather_ok" {
  name   = "weather_job_ok"
  filter = "resource.type=\"cloud_run_job\" AND resource.labels.job_name=\"weather-job\" AND jsonPayload.event=\"weather_done\" AND severity=\"INFO\""
  metric_descriptor {
    metric_kind = "DELTA"
    value_type  = "INT64"
  }
}

resource "google_monitoring_alert_policy" "weather_silent" {
  display_name          = "P2 날씨 수집 40분 성공 없음"
  severity              = "WARNING"
  combiner              = "OR"
  notification_channels = local.channels
  conditions {
    display_name = "weather_job_ok 40분 없음"
    condition_absent {
      filter   = "resource.type=\"cloud_run_job\" AND metric.type=\"logging.googleapis.com/user/${google_logging_metric.weather_ok.name}\""
      duration = "2400s"
      aggregations {
        alignment_period   = "600s"
        per_series_aligner = "ALIGN_SUM"
      }
    }
  }
  documentation {
    content   = "날씨 작업이 40분 동안 성공하지 못했다. 서빙은 결측 규칙(p_cal_rt)으로 계속된다. ${local.runbook}#p2-날씨-수집"
    mime_type = "text/markdown"
  }
}

resource "google_monitoring_alert_policy" "weather_error" {
  display_name          = "P2 날씨 수집 오류"
  severity              = "WARNING"
  combiner              = "OR"
  notification_channels = local.channels
  conditions {
    display_name = "weather-job ERROR 줄"
    condition_matched_log {
      # 작업 stdout의 ERROR만(키·4xx·5xx·발행 실패). 일시적 시간 초과는 WARNING이고, 실행 실패 시스템 로그는 세지 않는다(12-16 오류 메일 7건)
      filter = "resource.type=\"cloud_run_job\" AND resource.labels.job_name=\"weather-job\" AND log_id(\"run.googleapis.com/stdout\") AND severity>=ERROR"
    }
  }
  alert_strategy {
    notification_rate_limit {
      period = "3600s"
    }
    auto_close = "3600s"
  }
  documentation {
    content   = "날씨 작업 오류(키·활용신청 4xx, 5xx, 발행 실패). 시간 초과는 여기 오지 않고 40분 연속이면 '성공 없음'으로 온다. ${local.runbook}#p2-날씨-수집"
    mime_type = "text/markdown"
  }
}
