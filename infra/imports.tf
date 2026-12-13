# 결정 0024 결정 6: 손으로 만든 기존 자원을 Terraform으로 가져온다.
import {
  to = google_compute_instance.collector
  id = "projects/transportacle/zones/us-central1-a/instances/collector"
}

import {
  to = google_storage_bucket.raw
  id = "transportacle-raw-1"
}
