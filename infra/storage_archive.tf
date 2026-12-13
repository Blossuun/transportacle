# 보관: Pub/Sub → Cloud Storage 구독(결정 0024 결정 3). 22:15 rsync 타이머를 대신한다.
data "google_project" "this" {}

locals {
  pubsub_agent = "serviceAccount:service-${data.google_project.this.number}@gcp-sa-pubsub.iam.gserviceaccount.com"
}

# Pub/Sub 서비스 에이전트가 원본 버킷에 객체를 쓸 수 있어야 한다.
resource "google_storage_bucket_iam_member" "pubsub_writer" {
  bucket = google_storage_bucket.raw.name
  role   = "roles/storage.objectCreator"
  member = local.pubsub_agent
}

resource "google_storage_bucket_iam_member" "pubsub_bucket_reader" {
  bucket = google_storage_bucket.raw.name
  role   = "roles/storage.legacyBucketReader"
  member = local.pubsub_agent
}

resource "google_pubsub_subscription" "bus_raw_archive" {
  name  = "bus-raw-archive"
  topic = google_pubsub_topic.bus_raw.id

  cloud_storage_config {
    bucket                   = google_storage_bucket.raw.name
    filename_prefix          = "pubsub/bus-raw/"
    filename_suffix          = ".jsonl"
    filename_datetime_format = "YYYY-MM-DD/hh_mm_ssZ" # UTC 기준 폴더. 날짜 분류는 읽는 쪽이 requested_at으로 한다
    max_duration             = "300s"
    max_bytes                = 10000000
  }

  message_retention_duration = "604800s"
  ack_deadline_seconds       = 300

  # 결정 0026 결정 2: 5회 실패한 메시지는 실패 메시지 전용 토픽으로 보낸다(버리지 않고 7일 보관)
  dead_letter_policy {
    dead_letter_topic     = google_pubsub_topic.bus_raw_dead.id
    max_delivery_attempts = 5
  }

  depends_on = [
    google_storage_bucket_iam_member.pubsub_writer,
    google_storage_bucket_iam_member.pubsub_bucket_reader,
  ]
}

# 실패 메시지 전용 토픽과 보관용 구독(구독이 없으면 토픽에 온 메시지는 사라진다)
resource "google_pubsub_topic" "bus_raw_dead" {
  name                       = "bus-raw-dead"
  message_retention_duration = "604800s"
}

resource "google_pubsub_subscription" "bus_raw_dead_hold" {
  name                       = "bus-raw-dead-hold"
  topic                      = google_pubsub_topic.bus_raw_dead.id
  message_retention_duration = "604800s"
  ack_deadline_seconds       = 60
  expiration_policy {
    ttl = ""
  }
}

# Pub/Sub 서비스 에이전트가 실패 메시지를 옮기려면 전용 토픽 발행과 원래 구독 구독 권한이 필요하다
resource "google_pubsub_topic_iam_member" "dead_publisher" {
  topic  = google_pubsub_topic.bus_raw_dead.id
  role   = "roles/pubsub.publisher"
  member = local.pubsub_agent
}

resource "google_pubsub_subscription_iam_member" "archive_subscriber" {
  subscription = google_pubsub_subscription.bus_raw_archive.id
  role         = "roles/pubsub.subscriber"
  member       = local.pubsub_agent
}
