$ErrorActionPreference = 'Stop'
$dest = Join-Path $env:LOCALAPPDATA 'CognitiveAgentLab\models\whisper-small'
New-Item -ItemType Directory -Path $dest -Force | Out-Null
foreach ($name in 'config.json','tokenizer.json','vocabulary.txt','model.bin') {
    $out = Join-Path $dest $name
    $url = "https://huggingface.co/Systran/faster-whisper-small/resolve/main/$name"
    Invoke-WebRequest -Uri $url -OutFile "$out.part"
    Move-Item -LiteralPath "$out.part" -Destination $out -Force
}
Write-Output $dest
