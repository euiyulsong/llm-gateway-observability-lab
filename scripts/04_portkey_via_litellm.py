"""Portkey gateway in front of LiteLLM: client -> Portkey(:8787) -> LiteLLM(:4000) -> vLLM/SGLang.
Portkey loadbalance config spreads requests across both backends; traces still land in Langfuse."""
import json
from common import *

config = {"strategy": {"mode": "loadbalance"}, "targets": [
    {"weight": 0.5, "provider": "openai", "api_key": MASTER, "custom_host": "http://host.docker.internal:4000/v1",
     "override_params": {"model": "qwen-vllm"}},
    {"weight": 0.5, "provider": "openai", "api_key": MASTER, "custom_host": "http://host.docker.internal:4000/v1",
     "override_params": {"model": "qwen-sglang"}}]}
hdrs = {"x-portkey-config": json.dumps(config), "x-portkey-trace-id": "portkey-lb-demo"}
seen = {}
for i in range(6):
    r = requests.post(f"{PORTKEY}/v1/chat/completions", timeout=120, headers={**hdrs, "Authorization": f"Bearer {MASTER}", "Content-Type": "application/json"},
        json={"model": "ignored", "max_tokens": 16, "messages": [{"role": "user", "content": f"portkey test {i}"}],
              "metadata": {"trace_user_id": "portkey-user", "session_id": "portkey-session", "tags": ["portkey"]}})
    if r.status_code != 200:
        print(f"req {i}: HTTP {r.status_code} {r.text[:200]}"); continue
    m = r.json().get("model")
    seen[m] = seen.get(m, 0) + 1
    print(f"req {i}: HTTP 200 served_model={m} tokens={r.json()['usage']['total_tokens']}")
print("distribution:", seen)
