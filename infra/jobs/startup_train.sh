#!/bin/bash
# 일회성 학습 스팟 VM 시작 스크립트(결정 0032). run_spot.ps1이 메타데이터로 넘긴 명령을 한 번 실행하고,
# 로그·status.json·출력 폴더를 gs://<버킷>/train/<이름>/에 올린 뒤 VM을 스스로 지운다.
# 출력 폴더는 train/inputs/<상대경로>에도 복사해 다음 실행의 입력(캐시)으로 쓸 수 있게 한다.
set -uo pipefail
MD=http://metadata.google.internal/computeMetadata/v1/instance
md() { curl -sf -H "Metadata-Flavor: Google" "$MD/$1"; }
NAME=$(md attributes/train-name)
CMD=$(md attributes/train-command)
INPUTS=$(md attributes/train-inputs || true)
OUTPUTS=$(md attributes/train-outputs || true)
BUCKET=$(md attributes/train-bucket)
KEEP=$(md attributes/train-keep || echo 0)
INST=$(md name)
ZONE=$(md zone | awk -F/ '{print $NF}')
BASE="$BUCKET/train/$NAME"
LOG=/var/log/train.log
W=/opt/train/repo
exec > >(tee -a "$LOG") 2>&1

status() {  # 단계 기록: started → finished(exit) 또는 crashed
  printf '{"name":"%s","instance":"%s","state":"%s","exit":%s,"at":"%s"}\n' \
    "$NAME" "$INST" "$1" "${2:-null}" "$(date -u +%FT%TZ)" | gcloud storage cp - "$BASE/status.json" --quiet
}

finish() {
  rc=$?
  echo "== 종료 exit=$rc $(date -u +%FT%TZ)"
  cd "$W" 2>/dev/null && for o in ${OUTPUTS//,/ }; do
    [ -e "$o" ] || { echo "출력 없음: $o"; continue; }
    gcloud storage rsync -r "$o" "$BASE/out/$o" --quiet
    gcloud storage rsync -r "$o" "$BUCKET/train/inputs/$o" --quiet
  done
  free -m | tee -a "$LOG"
  gcloud storage cp "$LOG" "$BASE/train.log" --quiet
  if [ "$rc" -eq 0 ]; then status finished "$rc"; else status crashed "$rc"; fi
  [ "$KEEP" = "1" ] && { echo "train-keep=1: VM을 지우지 않는다"; exit "$rc"; }
  gcloud compute instances delete "$INST" --zone "$ZONE" --quiet
}
trap finish EXIT

echo "== 시작 $NAME $(date -u +%FT%TZ) $(nproc)코어 $(free -g | awk '/Mem/{print $2}')GiB"
status started
mkdir -p "$W" && cd "$W"
gcloud storage cp "$BASE/code.tgz" /opt/train/code.tgz --quiet && tar xzf /opt/train/code.tgz -C "$W" || exit 10
for f in ${INPUTS//,/ }; do
  mkdir -p "$(dirname "$f")"
  gcloud storage cp "$BUCKET/train/inputs/$f" "$f" --quiet || exit 11
done
export HOME=/root
apt-get -qq update && apt-get -qq install -y libgomp1 >/dev/null || exit 13  # LightGBM 필요(F008과 같음)
curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR=/usr/local/bin UV_NO_MODIFY_PATH=1 sh || exit 12
echo "== 명령: $CMD"
start=$(date +%s)
bash -c "$CMD"
rc=$?
echo "== 명령 끝 exit=$rc $(( $(date +%s) - start ))초"
exit $rc
