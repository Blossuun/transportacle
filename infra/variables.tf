variable "project" {
  type    = string
  default = "transportacle"
}

variable "region" {
  type    = string
  default = "us-central1"
}

variable "zone" {
  type    = string
  default = "us-central1-a"
}

# 알림(결정 0026). 값은 Git 제외 terraform.tfvars에 둔다.
variable "alert_email" {
  type = string
}

variable "billing_account" {
  type = string
}

variable "budget_krw" {
  type        = number
  default     = 140000 # 월 $100 상당(환율 약 1,400원 가정, 미확인). 크레딧을 빼고 실제 사용액 기준
  description = "결제 계정 통화가 KRW라 예산도 KRW로 적는다"
}
