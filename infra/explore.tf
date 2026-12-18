# ---- 탐색용 BigQuery 외부 표(원본은 버킷 그대로, PC로 받지 않는다. 메모리 explore-with-bigquery) ----
resource "google_bigquery_dataset" "explore" {
  dataset_id  = "transportacle_explore"
  location    = var.region
  description = "원본 탐색용 외부 표. 비공개(소유자만)."
}

# 실시간 원본(수집기 jsonl). raw/는 12-13까지, pubsub/bus-raw/는 12-13부터. 겹치는 줄은 조회에서 (api, params, requested_at)로 지운다.
resource "google_bigquery_table" "bus_raw" {
  dataset_id          = google_bigquery_dataset.explore.dataset_id
  table_id            = "bus_raw"
  deletion_protection = false
  external_data_configuration {
    autodetect            = false
    source_format         = "NEWLINE_DELIMITED_JSON"
    ignore_unknown_values = true
    source_uris = [
      "gs://${google_storage_bucket.raw.name}/raw/*.jsonl",
      "gs://${google_storage_bucket.raw.name}/pubsub/bus-raw/*",
    ]
    schema = jsonencode([
      { name = "requested_at", type = "STRING" },
      { name = "received_at", type = "STRING" },
      { name = "api", type = "STRING" },
      { name = "params", type = "RECORD", fields = [
        { name = "routeId", type = "STRING" },
        { name = "stationId", type = "STRING" },
      ] },
      { name = "status", type = "INT64" },
      { name = "body", type = "STRING" },
    ])
  }
}
