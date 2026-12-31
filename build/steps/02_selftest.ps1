$ErrorActionPreference = "Stop"
python -m pip install --upgrade pip -q
if (Test-Path requirements-core.txt) { python -m pip install -r requirements-core.txt -q }
$env:PYTHONPATH = (Join-Path $PWD "scripts\python")
python (Join-Path $PWD "scripts\python\selftest.py")
if ($LASTEXITCODE -ne 0) { throw "selftest failed" }
python -m unittest scripts.python.tests.test_intent_and_scan -v
Write-Host "selftest + unit tests OK"
