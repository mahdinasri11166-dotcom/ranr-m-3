# ابزارهای کانتینری (Docker)

داخل Setup **镜像** کانتینر نیست. با Docker Desktop:

| ID | Image |
|----|--------|
| mobsf | opensecurity/mobile-security-framework-mobsf:latest |
| zap | ghcr.io/zaproxy/zaproxy:stable |
| wpscan | wpscanteam/wpscan |

## دستورات ایجنت / چت
- `docker_available`
- `list_container_tools`
- `docker_pull tool_id=mobsf confirm=true`
- `docker_run_detached tool_id=mobsf confirm=true`

نیاز به تأیید (`confirm=true`) برای pull/run.
