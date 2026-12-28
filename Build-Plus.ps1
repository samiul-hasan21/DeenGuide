# Build a personally signed DeenGuide Plus release from this extracted source tree.
[CmdletBinding()]
param(
    [ValidateRange(1,2100000000)][int]$VersionCode = 101,
    [string]$VersionName = "3.2",
    [switch]$CreateKey
)
$ErrorActionPreference = "Stop"
$keyDir = Join-Path $HOME ".deenguide-signing"
$keystore = Join-Path $keyDir "plus.p12"
$names = @("KEYSTORE_PATH","KEY_ALIAS","KEYSTORE_PASSWORD","KEY_PASSWORD","VERSION_CODE","VERSION_NAME","DEENGUIDE_ORIGINAL","DEENGUIDE_PREVIEW")
$previous = @{}
foreach ($name in $names) { $previous[$name] = [Environment]::GetEnvironmentVariable($name,"Process") }
Push-Location $PSScriptRoot
try {
    if ($CreateKey) {
        if (Test-Path -LiteralPath $keystore) { throw "A key already exists. Run again without -CreateKey." }
        New-Item -ItemType Directory -Force -Path $keyDir | Out-Null
        Write-Host "Create a private password and save it in your password manager."
        & keytool -genkeypair -keystore $keystore -storetype PKCS12 -alias plus -keyalg RSA -keysize 3072 -validity 10000 -dname "CN=DeenGuide Plus,C=BD"
        if ($LASTEXITCODE -ne 0) { throw "Keystore creation failed." }
        Write-Host "Keep an encrypted backup outside your project of $keystore"
    }
    if (!(Test-Path -LiteralPath $keystore)) { throw "Missing $keystore. Restore your backup. Use -CreateKey only for your first personally signed build." }
    & py -3 android/sync_assets.py
    if ($LASTEXITCODE -ne 0) { throw "Asset checks failed." }
    $password = Read-Host "Enter the Plus keystore password" -AsSecureString
    $env:KEYSTORE_PASSWORD = [System.Net.NetworkCredential]::new("",$password).Password
    $env:KEY_PASSWORD = $env:KEYSTORE_PASSWORD
    $env:KEYSTORE_PATH = $keystore
    $env:KEY_ALIAS = "plus"
    $env:DEENGUIDE_ORIGINAL = "0"
    $env:DEENGUIDE_PREVIEW = "0"
    $env:VERSION_CODE = [string]$VersionCode
    $env:VERSION_NAME = $VersionName
    Set-Location android
    & .\gradlew.bat --no-daemon :app:assembleRelease
    if ($LASTEXITCODE -ne 0) { throw "Gradle failed. Check your JDK and Android SDK." }
    $apk = (Resolve-Path "app\build\outputs\apk\release\app-release.apk").Path
    Write-Host "Signed APK saved to $apk"
} finally {
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name,$previous[$name],"Process") }
    if ($password) { $password.Dispose() }
    Pop-Location
}
