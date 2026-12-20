$ErrorActionPreference = 'Stop'
$revision = '98590b7ed6443e77b714204da2757d75e1a642f4'
$base = "https://huggingface.co/csukuangfj/sherpa-onnx-streaming-zipformer-bilingual-zh-en-2023-02-20/resolve/$revision"
$dest = Join-Path $env:LOCALAPPDATA 'CognitiveAgentLab\models\zipformer-zh-en'
$files = @{
    'tokens.txt' = 'a8e0e4ec53810e433789b54a5c0134a7eaa2ffca595a6334d54c00da858841d3'
    'encoder-epoch-99-avg-1.int8.onnx' = '8fa764187a261844f859d7143ebaa563af5d10adfece4c18a8f414c88cba2a9b'
    'decoder-epoch-99-avg-1.int8.onnx' = '1a70c593d71e53f023f5f55b0b4cfff5055abb786ee3992e5f63dc2e273cc4fa'
    'joiner-epoch-99-avg-1.int8.onnx' = '1ed689c5ed19dbaa725d9d191bb4822b5f4855a39e1ffd28cbc1f340d25b2ee0'
}
New-Item -Path $dest -ItemType Directory -Force | Out-Null
foreach ($file in $files.GetEnumerator()) {
    $path = Join-Path $dest $file.Key
    if ((Test-Path -LiteralPath $path) -and (Get-FileHash -LiteralPath $path).Hash -eq $file.Value) { continue }
    $temp = Join-Path $dest ([guid]::NewGuid().ToString() + '.part')
    try {
        Invoke-WebRequest -Uri "$base/$($file.Key)" -OutFile $temp
        if ((Get-FileHash -LiteralPath $temp).Hash -ne $file.Value) { throw "Invalid checksum for $($file.Key)" }
        Move-Item -LiteralPath $temp -Destination $path -Force
    } finally {
        if (Test-Path -LiteralPath $temp) { Remove-Item -LiteralPath $temp }
    }
}
