$ErrorActionPreference = "Stop"
$assets = Join-Path $PSScriptRoot "app\src\main\assets"
$target = Join-Path $assets "model-en-in"
if (Test-Path (Join-Path $target "uuid")) { Write-Host "Model already present"; exit 0 }
$zip = Join-Path $env:TEMP "vosk-model-small-en-in-0.4.zip"
Invoke-WebRequest "https://alphacephei.com/vosk/models/vosk-model-small-en-in-0.4.zip" -OutFile $zip
$unpacked = Join-Path $env:TEMP "vosk-en-in"
Expand-Archive $zip -DestinationPath $unpacked -Force
New-Item -ItemType Directory -Force $assets | Out-Null
Move-Item (Join-Path $unpacked "vosk-model-small-en-in-0.4") $target
Set-Content (Join-Path $target "uuid") "raag-en-in-0.4"
Remove-Item $zip, $unpacked -Recurse -Force
Write-Host "Model ready in $target"
