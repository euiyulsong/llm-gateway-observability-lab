import os, requests
LITELLM = os.environ.get("LITELLM_URL", "http://localhost:4000")
MASTER = os.environ.get("LITELLM_MASTER_KEY", "")
PORTKEY = os.environ.get("PORTKEY_URL", "http://localhost:8787")
LF_HOST = os.environ.get("LANGFUSE_HOST", "http://localhost:3100")
LF_PK = os.environ.get("LANGFUSE_PUBLIC_KEY", "")
LF_SK = os.environ.get("LANGFUSE_SECRET_KEY", "")

def chat(key, model, messages, metadata=None, base=LITELLM, extra_headers=None):
    h = {"Authorization": f"Bearer {key}"}
    if extra_headers: h.update(extra_headers)
    body = {"model": model, "messages": messages, "max_tokens": 48, "temperature": 0}
    if metadata: body["metadata"] = metadata
    return requests.post(f"{base}/v1/chat/completions", json=body, headers=h, timeout=120)
