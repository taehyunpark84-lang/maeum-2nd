# 와이파이가 달라도 접속되게: 백엔드(8000)는 Cloudflare 임시 터널, 앱 화면은 Expo 터널로 엽니다.
# start-tunnel.cmd 가 api / worker / emotion 창을 띄운 뒤 이 스크립트를 실행합니다.
param(
    [int]$ApiPort = 8000,
    [int]$ExpoPort = 8081,
    [string]$NodeHome = "$env:LOCALAPPDATA/Author Software/nvm/installs/v24.21.0"
)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
$settingsPath = Join-Path $projectRoot 'scripts/local-development.json'
if (Test-Path $settingsPath) {
    $settings = Get-Content $settingsPath -Raw | ConvertFrom-Json
    if (-not $PSBoundParameters.ContainsKey('ApiPort')) { $ApiPort = [int]$settings.ApiPort }
    if (-not $PSBoundParameters.ContainsKey('ExpoPort')) { $ExpoPort = [int]$settings.ExpoPort }
}

# 1) cloudflared 찾기 (설치: winget install --id Cloudflare.cloudflared  또는 tools\cloudflared.exe 에 넣기)
$cloudflared = Join-Path $projectRoot 'tools/cloudflared.exe'
if (-not (Test-Path $cloudflared)) {
    $found = Get-Command cloudflared -ErrorAction SilentlyContinue
    if (-not $found) {
        $default = "${env:ProgramFiles(x86)}\cloudflared\cloudflared.exe"
        if (Test-Path $default) { $cloudflared = $default }
        else { throw 'cloudflared 가 없습니다. PowerShell 에서  winget install --id Cloudflare.cloudflared  실행 후 이 창을 닫고 start-tunnel.cmd 를 다시 실행하세요.' }
    } else { $cloudflared = $found.Source }
}
if (-not (Test-Path (Join-Path $projectRoot 'mobile/.env'))) { throw 'mobile/.env 가 없습니다. setup-local.cmd 를 먼저 실행하세요.' }

# 2) 백엔드가 켜질 때까지 기다리기
Write-Host "백엔드(127.0.0.1:$ApiPort) 기다리는 중..."
$ready = $false
for ($i = 0; $i -lt 60; $i++) {
    try {
        $client = [System.Net.Sockets.TcpClient]::new('127.0.0.1', $ApiPort); $client.Close(); $ready = $true; break
    } catch { Start-Sleep -Seconds 2 }
}
if (-not $ready) { throw "백엔드가 $ApiPort 포트에서 켜지지 않았습니다. '1 API' 창의 에러를 확인하세요." }

# 3) 백엔드 터널 열기 (별도 창, 주소는 로그 파일에서 읽음)
# cloudflared 는 진행 상황을 에러 출력으로 내보내므로 그걸 파일로 받아 주소를 찾습니다.
# 같은 창에 붙어 있어서 이 창을 닫으면 터널도 같이 꺼집니다.
# 짧은 시간에 여러 번 켜면 Cloudflare 가 잠깐 막습니다(429). 그때는 기다렸다가 자동으로 다시 시도합니다.
$log = Join-Path $env:TEMP "maeum-tunnel-$ApiPort.log"
$out = Join-Path $env:TEMP "maeum-tunnel-$ApiPort.out.log"
$apiUrl = $null
$waits = @(30, 60, 120, 180)
for ($try = 0; $try -le $waits.Count -and -not $apiUrl; $try++) {
    Remove-Item $log, $out -ErrorAction SilentlyContinue
    $tunnel = Start-Process -FilePath $cloudflared -PassThru -NoNewWindow `
        -RedirectStandardError $log -RedirectStandardOutput $out `
        -ArgumentList @('tunnel', '--url', "http://127.0.0.1:$ApiPort")
    for ($i = 0; $i -lt 60 -and -not $apiUrl; $i++) {
        Start-Sleep -Seconds 1
        if (Test-Path $log) {
            $m = [regex]::Match([string](Get-Content $log -Raw), 'https://[a-z0-9-]+\.trycloudflare\.com')
            if ($m.Success) { $apiUrl = $m.Value; break }
        }
        if ($tunnel.HasExited) { break }
    }
    if ($apiUrl) { break }
    Stop-Process -Id $tunnel.Id -ErrorAction SilentlyContinue
    $text = if (Test-Path $log) { [string](Get-Content $log -Raw) } else { '' }
    if ($try -lt $waits.Count -and $text -match '429|Too Many|rate') {
        $wait = $waits[$try]
        Write-Host "Cloudflare 가 잠깐 막았습니다(429: 짧은 시간에 너무 자주 켬). $wait 초 뒤 다시 시도합니다... ($($try + 1)/$($waits.Count))" -ForegroundColor Yellow
        Start-Sleep -Seconds $wait
        continue
    }
    Write-Host "cloudflared 위치: $cloudflared" -ForegroundColor Yellow
    if ($text) { Write-Host '--- cloudflared 로그 마지막 부분 ---' -ForegroundColor Yellow; Get-Content $log -Tail 15 }
    throw 'cloudflared 가 터널을 만들지 못했습니다. 위 로그를 확인하세요.'
}
if (-not $apiUrl) { Stop-Process -Id $tunnel.Id -ErrorAction SilentlyContinue; throw '터널 주소를 받지 못했습니다. 다시 실행해 보세요.' }

# 새 주소는 인터넷에 퍼지는 데 몇 초 걸립니다.
Write-Host "백엔드 터널 주소: $apiUrl  (연결 확인 중...)"
for ($i = 0; $i -lt 20; $i++) {
    try { Invoke-WebRequest "$apiUrl/docs" -UseBasicParsing -TimeoutSec 5 | Out-Null; break } catch { Start-Sleep -Seconds 2 }
}

Write-Host ''
Write-Host '=============================================================' -ForegroundColor Green
Write-Host " 백엔드 주소: $apiUrl" -ForegroundColor Green
Write-Host ' 아래에 나오는 QR 을 찍으면 와이파이가 달라도 접속됩니다.' -ForegroundColor Green
Write-Host ' 이 주소를 아는 사람은 서버에 접속할 수 있으니 시연 때만 켜 두세요.' -ForegroundColor Yellow
Write-Host ' 끝낼 때는 이 창에서 Ctrl+C (터널도 같이 닫힙니다).' -ForegroundColor Green
Write-Host '=============================================================' -ForegroundColor Green
Write-Host ''

# 4) 앱 화면을 Expo 터널로 시작. mobile\.env 는 건드리지 않고, 이번 실행에서만 API 주소를 터널 주소로 바꿉니다.
$previousApi = $env:EXPO_PUBLIC_API_URL
$previousPath = $env:Path
Push-Location (Join-Path $projectRoot 'mobile')
try {
    $env:EXPO_PUBLIC_API_URL = $apiUrl
    if (Test-Path "$NodeHome/node.exe") { $env:Path = "$NodeHome;$env:Path" }
    & npm.cmd start -- --tunnel --clear --port $ExpoPort
} finally {
    Pop-Location
    $env:EXPO_PUBLIC_API_URL = $previousApi
    $env:Path = $previousPath
    Stop-Process -Id $tunnel.Id -ErrorAction SilentlyContinue
}
