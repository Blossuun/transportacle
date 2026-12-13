# 전달: 수집기가 응답마다 원본을 발행한다(결정 0024 결정 2).
resource "google_project_service" "pubsub" {
  service            = "pubsub.googleapis.com"
  disable_on_destroy = false
}

resource "google_pubsub_topic" "bus_raw" {
  name                       = "bus-raw"
  message_retention_duration = "604800s" # 7일: 구독이 늦게 붙어도 다시 받을 수 있게
  depends_on                 = [google_project_service.pubsub]
}

# 수집기 VM의 서비스 계정만 발행할 수 있다.
resource "google_pubsub_topic_iam_member" "collector_publish" {
  topic  = google_pubsub_topic.bus_raw.id
  role   = "roles/pubsub.publisher"
  member = "serviceAccount:${google_compute_instance.collector.service_account[0].email}"
}

output "bus_raw_topic" {
  value = google_pubsub_topic.bus_raw.id
}

# 서빙(F023, 결정 0024 결정 4): 서빙 VM이 끌어와 실시간 편 상태를 만든다. 재시작 때 seek로 몇 분 되감는다(토픽 7일 보관).
resource "google_pubsub_subscription" "bus_raw_serving" {
  name                       = "bus-raw-serving"
  topic                      = google_pubsub_topic.bus_raw.id
  ack_deadline_seconds       = 60
  message_retention_duration = "86400s"
  expiration_policy {
    ttl = "" # 만료 없음
  }
}

resource "google_pubsub_subscription_iam_member" "serving_subscriber" {
  subscription = google_pubsub_subscription.bus_raw_serving.name
  role         = "roles/pubsub.subscriber"
  member       = "serviceAccount:${google_service_account.serving.email}"
}
