# 환경 준비와 기본 시험 (incremental-build). 서버는 띄우지 않는다: 수집·예측은 VM, 로컬 파이프라인은 docker compose up -d --build
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
uv sync --group model
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
uv run python -m unittest discover -s tests
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
# 린트는 참고만(12-13 uvx ruff 설치가 파일 잠금 os error 32로 실패, troubleshooting 참조)
uvx ruff check .
if ($LASTEXITCODE -ne 0) { Write-Warning "ruff 실패(종료 코드 $LASTEXITCODE). 시험은 통과" }
exit 0
