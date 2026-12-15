$ErrorActionPreference = "Stop"

$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $Root

foreach ($artifact in @("dist\worker.mjs", "dist\XyranBridge.jar", "dist\XyranSharing.jar")) {
    if (-not (Test-Path $artifact)) {
        throw "Missing required artifact: $artifact. Build worker and Java artifacts first."
    }
}

$Work = Join-Path $Root ".build\pyinstaller-win"
$Stage = Join-Path $Root ".build\pyinstaller-win-stage"
Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $Work, $Stage
New-Item -ItemType Directory -Force -Path "$Work", "$Stage\dist", "$Stage\deployment", "$Stage\updater", "$Stage\compatibility", "$Stage\installer\assets" | Out-Null
Copy-Item "installer\assets\*" "$Stage\installer\assets\"

Copy-Item "dist\worker.mjs", "dist\XyranBridge.jar", "dist\XyranSharing.jar" "$Stage\dist\"
Copy-Item "deployment\controller.py", "deployment\preset.json", "deployment\protection.json" "$Stage\deployment\"
New-Item -ItemType File -Force "$Stage\deployment\__init__.py" | Out-Null
Copy-Item "updater\release.py" "$Stage\updater\"
New-Item -ItemType File -Force "$Stage\updater\__init__.py" | Out-Null
Copy-Item -Recurse "compatibility\*" "$Stage\compatibility\"

python -m PyInstaller `
    --noconfirm `
    --clean `
    --onefile `
    --windowed `
    --icon "$Root\release-tools\xyran-logo.ico" `
    --name Xyran-Setup-win64 `
    --workpath "$Work\setup" `
    --specpath "$Work" `
    --distpath "$Root\dist" `
    --paths "$Stage" `
    --paths "$Root" `
    --add-data "$Stage\deployment;deployment" `
    --add-data "$Stage\updater;updater" `
    --add-data "$Stage\compatibility;compatibility" `
    --add-data "$Stage\installer\assets;installer/assets" `
    --add-data "$Stage\dist;dist" `
    --hidden-import yaml `
    --hidden-import cryptography `
    --hidden-import deployment.controller `
    --hidden-import updater.release `
    --collect-submodules compatibility `
    --collect-submodules installer `
    "$Root\installer\app.py"

$Iscc = Get-Command iscc -ErrorAction SilentlyContinue
if ($Iscc) {
    & $Iscc.Source "$Root\release-tools\xyran-setup.iss"
}

Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $Work, $Stage
Write-Host "Windows x64 build complete in dist\"
