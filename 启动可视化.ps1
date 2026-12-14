$ErrorActionPreference = 'Stop'
$project = $PSScriptRoot
if (Test-Path -LiteralPath (Join-Path $PSScriptRoot '代码/app.py')) {
    $project = Join-Path $PSScriptRoot '代码'
}
$python = Join-Path $project '.venv/Scripts/pythonw.exe'
if (-not (Test-Path -LiteralPath $python)) { $python = 'D:\人工智能算法\FashionResearch\.venv\Scripts\pythonw.exe' }
if (-not (Test-Path -LiteralPath $python)) { throw '未找到项目运行环境，请先按README配置Python环境与模型。' }
$address = 'http://127.0.0.1:7860'
$ready = $false
try { $response = Invoke-RestMethod -Uri ($address+'/api/health') -TimeoutSec 2; $ready = $response.service -eq 'fashion-parsing' } catch {}
if (-not $ready) {
    $logs = Join-Path $project 'results/logs'
    New-Item -ItemType Directory -Force -Path $logs | Out-Null
    Start-Process -FilePath $python -ArgumentList 'scripts/serve_visualization.py' -WorkingDirectory $project -WindowStyle Hidden
    for ($attempt=0; $attempt -lt 120; $attempt++) {
        Start-Sleep -Milliseconds 500
        try { $response=Invoke-RestMethod -Uri ($address+'/api/health') -TimeoutSec 1; if ($response.service -eq 'fashion-parsing') { $ready=$true; break } } catch {}
    }
}
if (-not $ready) { throw '服务启动未完成，请检查项目results/logs目录。' }
Start-Process $address
