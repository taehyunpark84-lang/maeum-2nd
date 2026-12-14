param(
    [string]$JavaHome = 'C:\Program Files\Java\jdk-21.0.12',
    [string]$AndroidSdk = 'C:\Users\dream\AppData\Local\Android\Sdk',
    [switch]$Offline,
    [string]$BuildCacheRoot = '',
    [string]$StagingRoot = ''
)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
$mobileRoot = Join-Path $projectRoot 'mobile'
$previousJava = $env:JAVA_HOME
$previousAndroid = $env:ANDROID_HOME
$previousNodeEnv = $env:NODE_ENV
$previousGradleHome = $env:GRADLE_USER_HOME
$previousTemp = $env:TEMP
$previousTmp = $env:TMP
Push-Location $mobileRoot
try {
    if (-not (Test-Path "$JavaHome/bin/java.exe")) { throw 'Java installation not found.' }
    if (-not (Test-Path "$AndroidSdk/platform-tools/adb.exe")) { throw 'Android SDK not found.' }
    $settingsPath = Join-Path $projectRoot 'scripts/local-development.json'
    if (-not $PSBoundParameters.ContainsKey('BuildCacheRoot') -and (Test-Path $settingsPath)) {
        $settings = Get-Content -LiteralPath $settingsPath -Raw | ConvertFrom-Json
        if ($settings.ApkBuildCacheRoot) { $BuildCacheRoot = [string]$settings.ApkBuildCacheRoot }
    }
    if (-not $PSBoundParameters.ContainsKey('StagingRoot') -and (Test-Path $settingsPath)) {
        $settings = Get-Content -LiteralPath $settingsPath -Raw | ConvertFrom-Json
        if ($settings.ApkStagingRoot) { $StagingRoot = [string]$settings.ApkStagingRoot }
    }
    $spaceRoot = $projectRoot
    if ($BuildCacheRoot) {
        $BuildCacheRoot = [System.IO.Path]::GetFullPath($BuildCacheRoot)
        New-Item -ItemType Directory -Path $BuildCacheRoot -Force | Out-Null
        $env:GRADLE_USER_HOME = Join-Path $BuildCacheRoot 'gradle-home'
        $env:TEMP = Join-Path $BuildCacheRoot 'temp'
        $env:TMP = $env:TEMP
        New-Item -ItemType Directory -Path $env:TEMP -Force | Out-Null
        $spaceRoot = $BuildCacheRoot
    }
    $drive = [System.IO.DriveInfo]::new([System.IO.Path]::GetPathRoot($spaceRoot))
    if ($drive.AvailableFreeSpace -lt 8GB) {
        throw "Insufficient build disk space on $($drive.Name). Free at least 8 GiB or supply -BuildCacheRoot on another drive."
    }
    if ($StagingRoot) {
        $StagingRoot = [System.IO.Path]::GetFullPath($StagingRoot)
        if (-not $BuildCacheRoot -or -not $StagingRoot.StartsWith($BuildCacheRoot.TrimEnd('\') + '\', [System.StringComparison]::OrdinalIgnoreCase)) {
            throw 'StagingRoot must be a dedicated directory within BuildCacheRoot.'
        }
        $initDirectory = Join-Path $env:GRADLE_USER_HOME 'init.d'
        New-Item -ItemType Directory -Path $initDirectory -Force | Out-Null
        $nativeInit = @'
// Local staged build only: keep generated C++ paths within Windows tool limits.
gradle.beforeProject { project ->
    ['com.android.application', 'com.android.library'].each { pluginId ->
        project.pluginManager.withPlugin(pluginId) {
            def android = project.extensions.getByName('android')
            android.defaultConfig.externalNativeBuild.cmake.arguments.add('-DCMAKE_OBJECT_PATH_MAX=250')
            android.externalNativeBuild.cmake.buildStagingDirectory = new File(gradle.gradleUserHomeDir.parentFile, 'n/' + Integer.toHexString(project.path.hashCode()))
        }
    }
}
'@
        Set-Content -LiteralPath (Join-Path $initDirectory 'maeum-short-native-paths.gradle') -Value $nativeInit -Encoding ascii
        $stagedMobile = Join-Path $StagingRoot 'mobile'
        New-Item -ItemType Directory -Path $stagedMobile -Force | Out-Null
        # Preserve generated native files in the short path, but never import .env or old CMake caches.
        & robocopy $mobileRoot $stagedMobile /E /R:1 /W:1 /XD (Join-Path $mobileRoot 'android') .cxx .gradle .expo /XF .env* *.apk *.log /NFL /NDL /NJH /NJS /NP
        if ($LASTEXITCODE -gt 7) { throw 'Failed to prepare the short build path.' }
        # Only remove source files previously staged by this script, never files in the actual project.
        $manifestPath = Join-Path $StagingRoot 'mobile-source-manifest.json'
        $sourceFiles = @(Get-ChildItem -LiteralPath (Join-Path $mobileRoot 'src') -Recurse -File |
            ForEach-Object { $_.FullName.Substring($mobileRoot.Length + 1) })
        if (Test-Path -LiteralPath $manifestPath) {
            foreach ($relative in @(Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json)) {
                $stale = [System.IO.Path]::GetFullPath((Join-Path $stagedMobile $relative))
                if (-not $stale.StartsWith((Join-Path $stagedMobile 'src') + '\', [System.StringComparison]::OrdinalIgnoreCase)) {
                    throw 'Unexpected staged source path.'
                }
                if ($relative -notin $sourceFiles -and (Test-Path -LiteralPath $stale -PathType Leaf)) {
                    Remove-Item -LiteralPath $stale
                }
            }
        }
        ConvertTo-Json -InputObject $sourceFiles | Set-Content -LiteralPath $manifestPath -Encoding utf8
        Set-Location $stagedMobile
    }
    $env:JAVA_HOME = $JavaHome
    $env:ANDROID_HOME = $AndroidSdk
    $env:NODE_ENV = 'production'
    & npx.cmd expo prebuild --platform android --no-install
    if ($LASTEXITCODE -ne 0) { throw 'Expo prebuild failed.' }
    Set-Location android
    $gradleArgs = @(':app:assembleRelease', '-PreactNativeArchitectures=arm64-v8a', '--console=plain', '--max-workers=2')
    if ($Offline) { $gradleArgs += '--offline' }
    & .\gradlew.bat @gradleArgs
    if ($LASTEXITCODE -ne 0) { throw 'APK build failed.' }
    $destination = Join-Path $projectRoot 'output/apk'
    New-Item -ItemType Directory -Force -Path $destination | Out-Null
    $apk = Join-Path $destination 'maeum-2nd-test-arm64.apk'
    Copy-Item -LiteralPath 'app/build/outputs/apk/release/app-release.apk' -Destination $apk
    Get-FileHash -Algorithm SHA256 -LiteralPath $apk
    Write-Output 'Test APK only: the generated Expo template uses a debug signing key for release builds.'
} finally {
    Pop-Location
    $env:JAVA_HOME = $previousJava
    $env:ANDROID_HOME = $previousAndroid
    $env:NODE_ENV = $previousNodeEnv
    $env:GRADLE_USER_HOME = $previousGradleHome
    $env:TEMP = $previousTemp
    $env:TMP = $previousTmp
}
