# Tools cache (GitHub Actions)

- actions/cache path: `tools/`
- key: `tools-win-amd64-${{ hashFiles('scripts/python/tools_bootstrap.py') }}`
- bootstrap_ci skips download when check() finds binary (cache hit)
- manifest: tools/_cache_manifest.json
