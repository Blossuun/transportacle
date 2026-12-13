# 알림(결정 0026 결정 3·4, F032). P1 = CRITICAL(데이터가 지금 새는 중), P2 = WARNING(지연·부분 실패).
# 대응 절차: docs/runbook.md

locals {
  runbook  = "https://github.com/Blossuun/transportacle/blob/main/docs/runbook.md"
  channels = [google_monitoring_notification_channel.email.id]
}

resource "google_monitoring_notification_channel" "email" {
  display_name = "운영 알림 이메일"
  type         = "email"
  labels = {
    email_address = var.alert_email
  }
}

# ---- 로그 기반 지표 ----
resource "google_logging_metric" "collector_log_lines" {
  name   = "collector_log_lines"
  filter = "log_id(\"collector_json\")"
  metric_descriptor {
    metric_kind = "DELTA"
    value_type  = "INT64"
  }
}

resource "google_logging_metric" "collector_retry_failures" {
  name   = "collector_retry_failures"
  filter = "log_id(\"collector_json\") AND jsonPayload.event=\"request\" AND jsonPayload.kind=\"retry\""
  metric_descriptor {
    metric_kind = "DELTA"
    value_type  = "INT64"
  }
}

resource "google_logging_metric" "pubsub_publish_failed" {
  name   = "pubsub_publish_failed"
  filter = "log_id(\"collector_json\") AND jsonPayload.event=\"pubsub_publish_failed\""
  metric_descriptor {
    metric_kind = "DELTA"
    value_type  = "INT64"
  }
}

# ---- P1 ----
resource "google_monitoring_alert_policy" "collector_silent" {
  display_name          = "P1 수집기 로그 20분 없음"
  severity              = "CRITICAL"
  combiner              = "OR"
  notification_channels = local.channels
  conditions {
    display_name = "collector_json 20분 없음"
    condition_absent {
      filter   = "resource.type=\"gce_instance\" AND metric.type=\"logging.googleapis.com/user/${google_logging_metric.collector_log_lines.name}\""
      duration = "1200s"
      aggregations {
        alignment_period   = "300s"
        per_series_aligner = "ALIGN_SUM"
      }
    }
  }
  documentation {
    content   = "수집기가 대기 중에도 10분마다 남기는 로그가 20분 없다. 프로세스·VM 정지 의심. ${local.runbook}#p1-수집기-로그-없음"
    mime_type = "text/markdown"
  }
}

resource "google_logging_metric" "collector_multi_log_lines" {
  name   = "collector_multi_log_lines"
  filter = "log_id(\"collector_multi_json\")"
  metric_descriptor {
    metric_kind = "DELTA"
    value_type  = "INT64"
  }
}

resource "google_monitoring_alert_policy" "collector_multi_silent" {
  display_name          = "P2 다노선 수집기 로그 20분 없음"
  severity              = "WARNING"
  combiner              = "OR"
  notification_channels = local.channels
  conditions {
    display_name = "collector_multi_json 20분 없음"
    condition_absent {
      filter   = "resource.type=\"gce_instance\" AND metric.type=\"logging.googleapis.com/user/${google_logging_metric.collector_multi_log_lines.name}\""
      duration = "1200s"
      aggregations {
        alignment_period   = "300s"
        per_series_aligner = "ALIGN_SUM"
      }
    }
  }
  documentation {
    content   = "다노선 수집기(collector-multi)가 10분마다 남기는 로그가 20분 없다. 3103 수집과는 별개. ${local.runbook}#p2-다노선-수집기"
    mime_type = "text/markdown"
  }
}

resource "google_monitoring_alert_policy" "collector_multi_restart" {
  display_name          = "P2 다노선 수집기 재시작"
  severity              = "WARNING"
  combiner              = "OR"
  notification_channels = local.channels
  conditions {
    display_name = "collector-multi.service 종료·재시작"
    condition_matched_log {
      filter = "log_id(\"journald\") AND jsonPayload.MESSAGE:\"collector-multi.service\" AND (jsonPayload.MESSAGE:\"Main process exited\" OR jsonPayload.MESSAGE:\"Scheduled restart\")"
    }
  }
  alert_strategy {
    notification_rate_limit {
      period = "1800s"
    }
    auto_close = "1800s"
  }
  documentation {
    content   = "다노선 수집기가 비정상 종료해 systemd가 다시 띄웠다. ${local.runbook}#p2-다노선-수집기"
    mime_type = "text/markdown"
  }
}

resource "google_monitoring_alert_policy" "collector_retry_failures" {
  display_name          = "P1 수집 시간 초과·5xx 5분 5건 이상"
  severity              = "CRITICAL"
  combiner              = "OR"
  notification_channels = local.channels
  conditions {
    display_name = "재시도 뒤에도 실패한 요청"
    condition_threshold {
      filter          = "resource.type=\"gce_instance\" AND metric.type=\"logging.googleapis.com/user/${google_logging_metric.collector_retry_failures.name}\""
      comparison      = "COMPARISON_GT"
      threshold_value = 4
      duration        = "0s"
      aggregations {
        alignment_period   = "300s"
        per_series_aligner = "ALIGN_SUM"
      }
    }
  }
  documentation {
    content   = "API 시간 초과·연결 오류·5xx가 재시도 뒤에도 5분에 5건 이상. ${local.runbook}#p1-수집-실패"
    mime_type = "text/markdown"
  }
}

resource "google_monitoring_alert_policy" "collector_client_error" {
  display_name          = "P1 API 4xx·결과 코드 오류"
  severity              = "CRITICAL"
  combiner              = "OR"
  notification_channels = local.channels
  conditions {
    display_name = "kind=client 또는 result_code"
    condition_matched_log {
      filter = "log_id(\"collector_json\") AND jsonPayload.event=\"request\" AND (jsonPayload.kind=\"client\" OR jsonPayload.kind=\"result_code\")"
    }
  }
  alert_strategy {
    notification_rate_limit {
      period = "300s"
    }
    auto_close = "1800s"
  }
  documentation {
    content   = "재시도해도 같은 오류(키 미등록·한도 초과·잘못된 요청). ${local.runbook}#p1-api-오류"
    mime_type = "text/markdown"
  }
}

resource "google_monitoring_alert_policy" "vm_oom" {
  display_name          = "P1 VM 메모리 부족 강제 종료"
  severity              = "CRITICAL"
  combiner              = "OR"
  notification_channels = local.channels
  conditions {
    display_name = "커널 OOM"
    condition_matched_log {
      filter = "log_id(\"journald\") AND (jsonPayload.MESSAGE:\"Out of memory\" OR jsonPayload.MESSAGE:\"oom-kill\")"
    }
  }
  alert_strategy {
    notification_rate_limit {
      period = "300s"
    }
    auto_close = "1800s"
  }
  documentation {
    content   = "e2-micro 메모리 부족으로 프로세스가 죽었다. ${local.runbook}#p1-메모리-부족"
    mime_type = "text/markdown"
  }
}

resource "google_monitoring_alert_policy" "vm_down" {
  display_name          = "P1 VM 꺼짐(가동 시간 지표 5분 없음)"
  severity              = "CRITICAL"
  combiner              = "OR"
  notification_channels = local.channels
  conditions {
    display_name = "collector·serving·batch uptime 없음"
    condition_absent {
      filter   = "resource.type=\"gce_instance\" AND metric.type=\"compute.googleapis.com/instance/uptime\" AND metric.labels.instance_name=one_of(\"collector\",\"serving\",\"batch\")"
      duration = "300s"
      aggregations {
        alignment_period     = "60s"
        per_series_aligner   = "ALIGN_MAX"
        cross_series_reducer = "REDUCE_MAX"
        group_by_fields      = ["metric.label.instance_name"]
      }
    }
  }
  alert_strategy {
    auto_close = "1800s"
  }
  documentation {
    content   = "VM이 멈췄거나 꺼졌다(수집기면 데이터가 새는 중). ${local.runbook}#p1-vm-꺼짐"
    mime_type = "text/markdown"
  }
}

# ---- P2 ----
resource "google_monitoring_alert_policy" "collector_restart" {
  display_name          = "P2 수집기 재시작"
  severity              = "WARNING"
  combiner              = "OR"
  notification_channels = local.channels
  conditions {
    display_name = "collector.service 종료·재시작"
    condition_matched_log {
      filter = "log_id(\"journald\") AND jsonPayload.MESSAGE:\"collector.service\" AND (jsonPayload.MESSAGE:\"Main process exited\" OR jsonPayload.MESSAGE:\"Scheduled restart\")"
    }
  }
  alert_strategy {
    notification_rate_limit {
      period = "1800s"
    }
    auto_close = "1800s"
  }
  documentation {
    content   = "수집기가 비정상 종료해 systemd가 다시 띄웠다. ${local.runbook}#p2-수집기-재시작"
    mime_type = "text/markdown"
  }
}

resource "google_monitoring_alert_policy" "pubsub_publish_failed" {
  display_name          = "P2 Pub/Sub 발행 실패 10분 10건 이상"
  severity              = "WARNING"
  combiner              = "OR"
  notification_channels = local.channels
  conditions {
    display_name = "발행 실패(보류 파일에 쌓임)"
    condition_threshold {
      filter          = "resource.type=\"gce_instance\" AND metric.type=\"logging.googleapis.com/user/${google_logging_metric.pubsub_publish_failed.name}\""
      comparison      = "COMPARISON_GT"
      threshold_value = 9
      duration        = "0s"
      aggregations {
        alignment_period   = "600s"
        per_series_aligner = "ALIGN_SUM"
      }
    }
  }
  documentation {
    content   = "발행 실패분은 VM data/pubsub_pending.jsonl에 보류되고 다음 성공 때 다시 보낸다. ${local.runbook}#p2-발행-보류"
    mime_type = "text/markdown"
  }
}

resource "google_monitoring_alert_policy" "archive_backlog" {
  display_name          = "P2 보관 구독 지연 15분 초과"
  severity              = "WARNING"
  combiner              = "OR"
  notification_channels = local.channels
  conditions {
    display_name = "bus-raw-archive 미처리 최고령 > 900초"
    condition_threshold {
      filter          = "resource.type=\"pubsub_subscription\" AND resource.labels.subscription_id=\"${google_pubsub_subscription.bus_raw_archive.name}\" AND metric.type=\"pubsub.googleapis.com/subscription/oldest_unacked_message_age\""
      comparison      = "COMPARISON_GT"
      threshold_value = 900
      duration        = "0s"
      aggregations {
        alignment_period   = "60s"
        per_series_aligner = "ALIGN_MAX"
      }
    }
  }
  documentation {
    content   = "Cloud Storage 보관 구독이 쓰지 못하고 있다(권한·버킷). ${local.runbook}#p2-보관-지연"
    mime_type = "text/markdown"
  }
}

resource "google_monitoring_alert_policy" "dead_letter" {
  display_name          = "P2 실패 메시지 전용 토픽에 메시지 있음"
  severity              = "WARNING"
  combiner              = "OR"
  notification_channels = local.channels
  conditions {
    display_name = "bus-raw-dead-hold 미전달 > 0"
    condition_threshold {
      filter          = "resource.type=\"pubsub_subscription\" AND resource.labels.subscription_id=\"${google_pubsub_subscription.bus_raw_dead_hold.name}\" AND metric.type=\"pubsub.googleapis.com/subscription/num_undelivered_messages\""
      comparison      = "COMPARISON_GT"
      threshold_value = 0
      duration        = "0s"
      aggregations {
        alignment_period   = "60s"
        per_series_aligner = "ALIGN_MAX"
      }
    }
  }
  documentation {
    content   = "보관 구독이 5회 실패한 메시지가 bus-raw-dead로 옮겨졌다(7일 보관). ${local.runbook}#p2-실패-메시지"
    mime_type = "text/markdown"
  }
}

# ---- 예산 ----
resource "google_project_service" "billingbudgets" {
  service            = "billingbudgets.googleapis.com"
  disable_on_destroy = false
}

provider "google" {
  alias                 = "billing"
  project               = var.project
  user_project_override = true # 사용자 토큰으로 예산 API를 부를 때 할당량 프로젝트가 필요하다
  billing_project       = var.project
}

resource "google_billing_budget" "monthly" {
  provider        = google.billing
  billing_account = var.billing_account
  display_name    = "transportacle 월 예산"

  budget_filter {
    projects               = ["projects/${data.google_project.this.number}"]
    credit_types_treatment = "EXCLUDE_ALL_CREDITS" # 크레딧 전 실제 사용액으로 본다(크레딧 $300, 2027-03-10 만료)
    calendar_period        = "MONTH"
  }

  amount {
    specified_amount {
      currency_code = "KRW"
      units         = tostring(var.budget_krw)
    }
  }

  threshold_rules {
    threshold_percent = 0.5
  }
  threshold_rules {
    threshold_percent = 0.9
  }
  threshold_rules {
    threshold_percent = 1.0
  }
  threshold_rules {
    threshold_percent = 1.0
    spend_basis       = "FORECASTED_SPEND"
  }

  all_updates_rule {
    monitoring_notification_channels = local.channels
    disable_default_iam_recipients   = false
  }

  depends_on = [google_project_service.billingbudgets]
}
