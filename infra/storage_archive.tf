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

  depends_on = [
    google_storage_bucket_iam_member.pubsub_writer,
    google_storage_bucket_iam_member.pubsub_bucket_reader,
  ]
}
