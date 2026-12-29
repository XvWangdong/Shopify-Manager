#!/usr/bin/env bash
set -e
echo "=== request with enable_thinking false ==="
time curl -sS --max-time 60 \
  -H "Authorization: Bearer xf-JPdTVJ3u7a5RyTosCAjtLoxRIXITewbR3d82jqDOzOl7bnZ9" \
  -H "Content-Type: application/json" \
  -d '{"model":"qwen3.5-35B","messages":[{"role":"user","content":"Reply with JSON {\"ok\":true}"}],"temperature":0,"max_tokens":64,"chat_template_kwargs":{"enable_thinking":false}}' \
  http://127.0.0.1:9997/v1/chat/completions | head -c 2000
echo
