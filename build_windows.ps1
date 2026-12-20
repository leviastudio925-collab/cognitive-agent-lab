param([switch]$Lite)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$python = '.\.venv\Scripts\python.exe'
& $python -m PyInstaller --noconfirm --clean --windowed --name CognitiveAgentLab --add-data 'app/static;app/static' --collect-data webview --collect-data pythonnet --collect-binaries clr_loader --hidden-import uvicorn.protocols.websockets.wsproto_impl --hidden-import webview.platforms.winforms --hidden-import webview.platforms.edgechromium --collect-all sherpa_onnx --collect-all faster_whisper --collect-all ctranslate2 --collect-binaries onnxruntime --copy-metadata huggingface-hub desktop.py
if ($LASTEXITCODE) { exit $LASTEXITCODE }
$compiler = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe", "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if (!$compiler) { throw 'Inno Setup 6 is required' }
if ($Lite) {
    & $compiler '/DLite' installer.iss
    exit $LASTEXITCODE
}
$engineDir = if ($env:CAL_ENGINE_DIR) { $env:CAL_ENGINE_DIR } else { "$env:LOCALAPPDATA\Programs\Ollama" }
$voiceDir = if ($env:CAL_ASR_MODEL) { $env:CAL_ASR_MODEL } else { "$env:LOCALAPPDATA\CognitiveAgentLab\models\whisper-small" }
& $compiler "/DEngineDir=$engineDir" "/DVoiceDir=$voiceDir" installer.iss
exit $LASTEXITCODE
