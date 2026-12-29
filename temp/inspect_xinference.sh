#!/usr/bin/env bash
set -e
echo "=== xinference container ==="
docker ps -a --format '{{.Names}} | {{.Image}} | {{.Status}} | {{.Ports}}' | grep -i xinference || true
docker inspect xinference --format '{{json .NetworkSettings.Networks}}' 2>/dev/null || true
echo
echo "=== host listen 9997 ==="
ss -ltnp | grep 9997 || true
echo "=== curl models from host 127.0.0.1 ==="
curl -sS --max-time 15 -H "Authorization: Bearer xf-JPdTVJ3u7a5RyTosCAjtLoxRIXITewbR3d82jqDOzOl7bnZ9" http://127.0.0.1:9997/v1/models | head -c 4000
echo
echo "=== curl models from backend container ==="
docker exec shopify-manager-backend-1 python - <<'PY'
import urllib.request, json
for url in ["http://host.docker.internal:9997/v1/models", "http://172.31.129.226:9997/v1/models", "http://172.17.0.1:9997/v1/models", "http://xinference:9997/v1/models"]:
    try:
        req=urllib.request.Request(url, headers={"Authorization":"Bearer xf-JPdTVJ3u7a5RyTosCAjtLoxRIXITewbR3d82jqDOzOl7bnZ9"})
        with urllib.request.urlopen(req, timeout=5) as r:
            print(url, r.status, r.read()[:200])
    except Exception as e:
        print(url, "ERR", type(e).__name__, e)
PY
