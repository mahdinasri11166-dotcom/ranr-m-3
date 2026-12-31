# Build steps (modular)

PowerShell helpers under `build/steps/` — invoked by CI or locally on Windows:

1. `01_version_sync.ps1` — write version.json → NSI
2. `02_selftest.ps1` — pip core + selftest + unit tests

Full offline NSIS payload remains in `.github/workflows/build-nsis.yml` (heavy downloads).
Prefer calling these steps from the workflow to shrink duplicated logic over time.
