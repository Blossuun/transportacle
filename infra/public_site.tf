# 공개 설명 페이지(F039, 결정 0037). 누구나 읽기만 한다.
# https://storage.googleapis.com/transportacle-public/index.html
# 페이지가 같은 버킷의 live.json(서빙 VM, 2분마다)·night.json(배치 VM, 매일 밤)을 1분마다 다시 읽는다.

resource "google_storage_bucket" "public" {
  name                        = "transportacle-public"
  location                    = "US-CENTRAL1"
  storage_class               = "STANDARD"
  uniform_bucket_level_access = true
  public_access_prevention    = "inherited"
  force_destroy               = false
}

resource "google_storage_bucket_iam_member" "public_read" {
  bucket = google_storage_bucket.public.name
  role   = "roles/storage.objectViewer"
  member = "allUsers"
}

# live.json 덮어쓰기(삭제 권한 포함)
resource "google_storage_bucket_iam_member" "public_serving_write" {
  bucket = google_storage_bucket.public.name
  role   = "roles/storage.objectUser"
  member = "serviceAccount:${google_service_account.serving.email}"
}

resource "google_storage_bucket_iam_member" "public_batch_write" {
  bucket = google_storage_bucket.public.name
  role   = "roles/storage.objectUser"
  member = "serviceAccount:${google_service_account.batch.email}"
}

resource "google_storage_bucket_object" "public_page" {
  bucket        = google_storage_bucket.public.name
  name          = "index.html"
  source        = "${path.module}/../site/index.html"
  content_type  = "text/html; charset=utf-8"
  cache_control = "no-cache, max-age=0"
}
