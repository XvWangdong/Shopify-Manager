#!/usr/bin/env bash
set -e
time curl -sS --max-time 180 \
  -H "Authorization: Bearer xf-JPdTVJ3u7a5RyTosCAjtLoxRIXITewbR3d82jqDOzOl7bnZ9" \
  -H "Content-Type: application/json" \
  --data @/mnt/c/Users/ThinkBook/PycharmProjects/Shopify-Manager/temp/xin_chat.json \
  http://127.0.0.1:9997/v1/chat/completions
echo
