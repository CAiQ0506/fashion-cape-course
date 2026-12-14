$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
$projectRoot = Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $projectRoot
$projectPython = Join-Path $projectRoot '.venv\Scripts\python.exe'
foreach ($stage in @('cache','calibrate','course','evaluate')) {
    & $projectPython -u scripts/run_experiments.py $stage *> "results/logs/benchmark_$stage.log"
    if ($LASTEXITCODE -ne 0) { throw "Experiment stage $stage failed. See results/logs/benchmark_$stage.log" }
    Write-Output "Completed experiment stage $stage"
}
