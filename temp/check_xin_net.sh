#!/usr/bin/env bash
for url in http://172.31.129.226:9997/v1/models http://172.26.0.1:9997/v1/models http://host.docker.internal:9997/v1/models http://172.20.0.4:9997/v1/models http://xinference:9997/v1/models; do
  echo "--- $url"
  docker exec shopify-manager-backend-1 curl -sS --max-time 5 -o /dev/null -w "%{http_code}\n" -H "Authorization: Bearer xf-JPdTVJ3u7a5RyTosCAjtLoxRIXITewbR3d82jqDOzOl7bnZ9" "$url" 2>&1 || true
done
