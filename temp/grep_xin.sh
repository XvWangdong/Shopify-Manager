#!/usr/bin/env bash
docker exec xinference sh -c "grep -rn 'enable_thinking' /opt/inference/xinference 2>/dev/null | head -30" || true
echo ---
docker exec xinference sh -c "grep -rn 'chat_template_kwargs' /opt/inference/xinference 2>/dev/null | head -30" || true
echo ---
docker exec xinference sh -c "grep -rn 'reasoning' /opt/inference/xinference/model/llm/llama_cpp/core.py 2>/dev/null | head -20" || true
