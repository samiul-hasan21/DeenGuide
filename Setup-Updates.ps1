# Run once from the DeenGuide repository root after reviewing the patch.
# This script never builds, publishes, tags or changes existing keys.
$ErrorActionPreference = "Stop"
$repo = "samiul-hasan21/DeenGuide"
$names = @(gh secret list --repo $repo --json name --jq '.[].name')
if ($LASTEXITCODE -ne 0) { throw "Check gh auth status and your repository permissions." }
foreach ($name in @("GOOGLE_API_KEY","OPENROUTER_API_KEY","KEYSTORE_B64","KEY_ALIAS","KEYSTORE_PASSWORD","KEY_PASSWORD")) {
    if ($names -notcontains $name) { throw "Missing $name in Actions secrets. Keep your original signing key." }
}
if ($names -contains "DG_UPDATE_KEY") {
    Write-Host "The update channel is already configured. No secrets were changed."
    return
}
$directory = Join-Path $HOME ".deenguide-signing"
New-Item -ItemType Directory -Force -Path $directory | Out-Null
$file = Join-Path $directory "update-channel.bin"
if (!(Test-Path -LiteralPath $file)) {
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        $bytes = New-Object byte[] 32
        $rng.GetBytes($bytes)
        $stream = [IO.File]::Open($file,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write)
        try { $stream.Write($bytes,0,32) } finally { $stream.Dispose() }
    } finally { $rng.Dispose() }
}
$bytes = [IO.File]::ReadAllBytes($file)
if ($bytes.Length -ne 32) { throw "Unexpected backup size. Restore the original update-channel.bin." }
[Convert]::ToBase64String($bytes) | gh secret set DG_UPDATE_KEY --repo $repo
if ($LASTEXITCODE -ne 0) { throw "Upload failed. Keep $file and rerun this script." }
Write-Host "Configured DG_UPDATE_KEY. Keep an encrypted backup of $file with your signing backup."
