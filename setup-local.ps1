# 처음 한 번만 실행: 파이썬 가상환경, 패키지, DB, 감정 모델, 앱 패키지를 준비합니다.
# 실행: 이 폴더의 setup-local.cmd 더블클릭 (또는 powershell -ExecutionPolicy Bypass -File setup-local.ps1)
param([string]$Python = '')
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
foreach ($shared in @('backend/.venv/Lib/site-packages/maeum-shared.pth', 'scripts/emotion_server/.venv/Lib/site-packages/maeum-shared.pth')) {
    if (Test-Path (Join-Path $root $shared)) {
        throw 'Shared Python packages are in use. Prepare an independent venv before installing. See docs/INTEGRATION_ENVIRONMENT_2026_12_07.md.'
    }
}

Set-Location $root

function Step($text) { Write-Host ''; Write-Host "==== $text ====" -ForegroundColor Cyan }
function Fail($text) { Write-Host ''; Write-Host "[중단] $text" -ForegroundColor Red; exit 1 }

if ($root -match '[^\x00-\x7F]' -or $root -match ' ') {
    Write-Host "[주의] 폴더 경로에 한글이나 띄어쓰기가 있습니다: $root" -ForegroundColor Yellow
    Write-Host '        일부 패키지 설치가 실패할 수 있습니다. 실패하면 C:\maeum-2nd 처럼 영어 경로로 옮겨 주세요.' -ForegroundColor Yellow
}

# ---------- 1. Python 찾기 ----------
Step '1/6 Python 확인'
if (-not $Python) {
    foreach ($v in @('3.12', '3.13', '3.14')) {
        try { $p = (& py "-$v" -c "import sys; print(sys.executable)" 2>$null); if ($LASTEXITCODE -eq 0 -and $p) { $Python = $p.Trim(); break } } catch {}
    }
}
if (-not $Python) {
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd -and $cmd.Source -notmatch 'WindowsApps') {
        try { $p = (& $cmd.Source -c "import sys; print(sys.executable)"); if ($p) { $Python = $p.Trim() } } catch {}
    }
}
if (-not $Python) { Fail 'Python을 찾지 못했습니다. python.org에서 Python 3.12를 설치한 뒤 다시 실행하세요.' }
if ($Python -match 'WindowsApps') { Fail "Microsoft Store용 Python입니다($Python). python.org에서 받은 Python 3.12를 설치하세요." }
$ver = & $Python -c "import sys; print('%d.%d' % sys.version_info[:2])"
Write-Host "Python: $Python ($ver)"
if ([version]$ver -lt [version]'3.12') { Fail 'Python 3.12 이상이 필요합니다.' }

# ---------- 2. 백엔드 ----------
Step '2/6 백엔드 패키지 설치 (backend\.venv)'
if (-not (Test-Path 'backend\.venv\Scripts\python.exe')) { & $Python -m venv backend\.venv }
$bpy = Join-Path $root 'backend\.venv\Scripts\python.exe'
& $bpy -m pip install --upgrade pip
& $bpy -m pip install -r backend\requirements.lock.txt
if ($LASTEXITCODE -ne 0) { Fail '백엔드 패키지 설치에 실패했습니다. 위의 빨간 오류를 확인하세요.' }

Step '3/6 데이터베이스 만들기 (backend\storage\maeum-2nd.db)'
Push-Location backend
& $bpy -m alembic upgrade head
$code = $LASTEXITCODE
Pop-Location
if ($code -ne 0) { Fail 'DB 준비(alembic upgrade head)에 실패했습니다.' }

# ---------- 3. 감정 모델 ----------
Step '4/6 감정 분류 서버 준비 (scripts\emotion_server)'
$es = Join-Path $root 'scripts\emotion_server'
$model = Join-Path $es 'koelectra_emotion6_v2_best'
if (-not (Test-Path (Join-Path $model 'model.safetensors'))) {
    $zip = Get-ChildItem -Path @($root, $es, (Join-Path $HOME 'Downloads'), (Join-Path $HOME 'Desktop')) -Filter 'koelectra_emotion6_v2_best*.zip' -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($zip) {
        Write-Host "모델 압축 파일을 찾았습니다: $($zip.FullName)"
        Expand-Archive -Path $zip.FullName -DestinationPath $es -Force
    }
}
if (-not (Test-Path (Join-Path $model 'model.safetensors'))) {
    Fail "v2 모델이 없습니다. koelectra_emotion6_v2_best 폴더를 $es 안에 넣고 다시 실행하세요. (그 안에 model.safetensors, config.json, tokenizer.json 이 있어야 합니다)"
}
Write-Host "모델: $model"
if (-not (Test-Path (Join-Path $es '.venv\Scripts\python.exe'))) { & $Python -m venv (Join-Path $es '.venv') }
$epy = Join-Path $es '.venv\Scripts\python.exe'
& $epy -m pip install --upgrade pip
& $epy -m pip install -r (Join-Path $es 'requirements.lock.txt')
if ($LASTEXITCODE -ne 0) {
    Write-Host '고정 버전 설치에 실패해서 기본 버전으로 다시 시도합니다.' -ForegroundColor Yellow
    & $epy -m pip install torch --index-url https://download.pytorch.org/whl/cpu
    & $epy -m pip install -r (Join-Path $es 'requirements.txt')
    if ($LASTEXITCODE -ne 0) { Fail '감정 서버 패키지 설치에 실패했습니다.' }
}
Write-Host '모델 불러오기 시험 중...'
& $epy -c "from transformers import AutoTokenizer, AutoModelForSequenceClassification as M; import sys; d=sys.argv[1]; AutoTokenizer.from_pretrained(d, local_files_only=True); m=M.from_pretrained(d, local_files_only=True, use_safetensors=True); print('모델 라벨:', list(m.config.id2label.values()))" $model
if ($LASTEXITCODE -ne 0) { Fail '모델을 불러오지 못했습니다.' }

# ---------- 4. 앱 ----------
Step '5/6 앱 패키지 설치 (mobile)'
if (-not (Get-Command npm.cmd -ErrorAction SilentlyContinue)) { Fail 'Node.js가 없습니다. nodejs.org에서 LTS 버전을 설치한 뒤 다시 실행하세요.' }
Push-Location mobile
& npm.cmd ci
if ($LASTEXITCODE -ne 0) { & npm.cmd install }
$code = $LASTEXITCODE
Pop-Location
if ($code -ne 0) { Fail '앱 패키지 설치에 실패했습니다.' }

# ---------- 5. 설정 확인 ----------
Step '6/6 설정 확인'
$envText = Get-Content 'mobile\.env' -Raw
$m = [regex]::Match($envText, '(?m)^EXPO_PUBLIC_API_URL=http://([0-9.]+):')
$ips = [System.Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces() | ForEach-Object { $_.GetIPProperties().UnicastAddresses } | ForEach-Object { $_.Address.ToString() }
if ($m.Success -and ($ips -contains $m.Groups[1].Value)) {
    Write-Host "앱 접속 주소 OK: $($m.Groups[1].Value)" -ForegroundColor Green
} else {
    Write-Host "[주의] mobile\.env의 주소($($m.Groups[1].Value))가 지금 이 PC의 IP가 아닙니다." -ForegroundColor Yellow
    Write-Host "        ipconfig로 Wi-Fi IPv4를 확인해서 mobile\.env를 고쳐 주세요. 지금 PC IP: $(($ips | Where-Object { $_ -match '^\d+\.\d+\.\d+\.\d+$' -and $_ -ne '127.0.0.1' }) -join ', ')" -ForegroundColor Yellow
}
$key = [regex]::Match((Get-Content 'backend\.env' -Raw), '(?m)^OPENAI_API_KEY=(.*)$').Groups[1].Value.Trim()
if (-not $key) {
    Write-Host '[할 일] backend\.env 의 OPENAI_API_KEY= 뒤에 API 키를 넣어 주세요. 키가 없으면 API 창이 시작되지 않습니다.' -ForegroundColor Yellow
} else {
    Write-Host 'API 키 입력됨' -ForegroundColor Green
}
Write-Host ''
Write-Host '준비 완료! 이제 start-all.cmd 를 더블클릭하면 창 4개가 열립니다.' -ForegroundColor Green
