# 일회성 학습·실험을 GCP 스팟 VM에서 돌린다(결정 0032). PC는 업로드가 끝나면 꺼도 된다.
#   powershell -ExecutionPolicy Bypass -File infra/jobs/run_spot.ps1 -Name f011-wx `
#     -Command "uv run --group model models/wx_effect.py prep && uv run --group model models/wx_effect.py run" `
#     -Inputs data/lake/work/features_test.parquet,data/lake/work/lead_seats_full.parquet -Outputs data/lake/work/f011
# 결과: gs://transportacle-raw-1/train/<Name>/{status.json,train.log,out/}. 출력은 train/inputs/에도 복사된다(다음 실행의 캐시).
param(
    [Parameter(Mandatory)][ValidatePattern('^[a-z0-9-]{1,40}$')][string]$Name,
    [Parameter(Mandatory)][string]$Command,
    [string[]]$Inputs = @(),
    [string[]]$Outputs = @(),
    [string]$MachineType = "n2-highmem-8",
    [int]$MaxHours = 3,
    [int]$DiskGb = 50,
    [switch]$Keep  # 끝나도 VM을 지우지 않는다(디버깅용, 최대 실행 시간이 지나면 지워진다)
)
$ErrorActionPreference = "Stop"
# -File 로 부르면 a,b 가 문자열 하나로 들어온다
$Inputs = @($Inputs | ForEach-Object { $_ -split ',' } | Where-Object { $_ })
$Outputs = @($Outputs | ForEach-Object { $_ -split ',' } | Where-Object { $_ })
$Bucket = "gs://transportacle-raw-1"
$Zone = "us-central1-a"
$Project = "transportacle"
$Base = "$Bucket/train/$Name"
$Root = (git rev-parse --show-toplevel).Trim()
Set-Location $Root
$Tmp = Join-Path $env:TEMP "run_spot_$Name"
New-Item -ItemType Directory -Force $Tmp | Out-Null
$Utf8 = New-Object System.Text.UTF8Encoding($false)
function Write-Plain($path, $text) { [IO.File]::WriteAllText($path, $text, $Utf8) }

# 1. 코드 묶음: 추적 + 추적 안 된(무시 제외) 파일 중 실제로 있는 것
$files = git ls-files -co --exclude-standard | Where-Object { Test-Path -LiteralPath $_ -PathType Leaf }
Write-Plain "$Tmp/files.txt" (($files -join "`n") + "`n")
& "$env:SystemRoot\System32\tar.exe" -czf "$Tmp/code.tgz" -T "$Tmp/files.txt"  # Git Bash tar는 C: 를 원격 호스트로 읽는다
if ($LASTEXITCODE) { throw "tar 실패" }
gcloud storage cp "$Tmp/code.tgz" "$Base/code.tgz" --quiet
if ($LASTEXITCODE) { throw "코드 업로드 실패" }
Write-Host ("코드 {0}개 파일 업로드" -f $files.Count)

# 2. 입력: 버킷의 CRC32C와 다를 때만 올린다(큰 파일은 병렬 합성 업로드라 MD5가 없다)
foreach ($f in $Inputs) {
    $rel = $f -replace '\\', '/'
    $crc = gcloud storage hash $rel --skip-md5 --format="value(crc32c_hash)"
    $ErrorActionPreference = "Continue"  # 없으면 404를 stderr로 내는데, Stop이면 gcloud.ps1이 예외로 바꾼다
    $remote = gcloud storage objects describe "$Bucket/train/inputs/$rel" --format="value(crc32c_hash)" 2>$null
    $ErrorActionPreference = "Stop"
    if ($remote -eq $crc) { Write-Host "입력 같음: $rel"; continue }
    Write-Host "입력 업로드: $rel"
    gcloud storage cp $rel "$Bucket/train/inputs/$rel" --quiet
    if ($LASTEXITCODE) { throw "입력 업로드 실패: $rel" }
}

# 3. 스팟 VM. 명령·목록은 쉼표·&& 가 gcloud.cmd 인자 해석에 걸리지 않게 파일로 넘긴다
Write-Plain "$Tmp/command.txt" $Command
Write-Plain "$Tmp/inputs.txt" (($Inputs | ForEach-Object { $_ -replace '\\', '/' }) -join ',')
Write-Plain "$Tmp/outputs.txt" (($Outputs | ForEach-Object { $_ -replace '\\', '/' }) -join ',')
$startup = "$Tmp/startup_train.sh"  # Windows 체크아웃이 CRLF여도 VM에서 돌도록 LF로 바꿔 넘긴다
Write-Plain $startup ((Get-Content -Raw -Encoding UTF8 (Join-Path $Root "infra/jobs/startup_train.sh")) -replace "`r`n", "`n")
gcloud compute instances create "train-$Name" --project $Project --zone $Zone --machine-type $MachineType `
    --provisioning-model=SPOT --instance-termination-action=DELETE --max-run-duration="$($MaxHours)h" `
    --no-address --service-account="train-job@$Project.iam.gserviceaccount.com" `
    --scopes=cloud-platform --image-family=debian-13 --image-project=debian-cloud `
    --boot-disk-size="$($DiskGb)GB" --boot-disk-type=pd-balanced `
    --metadata="train-name=$Name,train-bucket=$Bucket,train-keep=$([int]$Keep.IsPresent)" `
    --metadata-from-file="startup-script=$startup,train-command=$Tmp/command.txt,train-inputs=$Tmp/inputs.txt,train-outputs=$Tmp/outputs.txt"
if ($LASTEXITCODE) { throw "VM 생성 실패" }
Write-Host "확인: gcloud storage cat $Base/status.json"
Write-Host "로그(실행 중): gcloud compute instances get-serial-port-output train-$Name --zone $Zone"
