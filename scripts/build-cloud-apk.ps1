param(
    [string]$JavaHome = 'C:\Program Files\Java\jdk-21.0.12',
    [string]$AndroidSdk = "$env:LOCALAPPDATA/Android/Sdk",
    [switch]$Offline
)
$ErrorActionPreference = 'Stop'
$previousPath = $env:Path
$names = @('EXPO_PUBLIC_APP_MODE', 'EXPO_PUBLIC_LOCAL_DEVELOPMENT', 'EXPO_PUBLIC_DEVELOPMENT_INSTANCE', 'EXPO_PUBLIC_API_URL')
$previous = @{}
foreach ($name in $names) { $previous[$name] = [Environment]::GetEnvironmentVariable($name, 'Process') }
try {
    . (Join-Path $PSScriptRoot 'use-node.ps1')
    $env:EXPO_PUBLIC_APP_MODE = 'api'
    $env:EXPO_PUBLIC_LOCAL_DEVELOPMENT = '0'
    $env:EXPO_PUBLIC_DEVELOPMENT_INSTANCE = ''
    $env:EXPO_PUBLIC_API_URL = 'https://34.158.202.133'
    $buildArgs = @{ JavaHome = $JavaHome; AndroidSdk = $AndroidSdk }
    if ($Offline) { $buildArgs.Offline = $true }
    & (Join-Path $PSScriptRoot 'build-test-apk.ps1') @buildArgs
    $root = Split-Path $PSScriptRoot -Parent
    $manifest = Get-Content (Join-Path $root 'mobile/app.json') -Raw | ConvertFrom-Json
    $file = Join-Path $root 'output/apk/maeum-2nd-test-arm64.apk'
    $versioned = Join-Path $root ("output/apk/maeum-{0}-arm64.apk" -f $manifest.expo.version)
    Copy-Item -LiteralPath $file -Destination $versioned
    Get-Item -LiteralPath $versioned | Select-Object FullName, Length
} finally {
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name, $previous[$name], 'Process') }
    $env:Path = $previousPath
}
