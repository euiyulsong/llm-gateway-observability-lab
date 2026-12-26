"""API key management + throttling via LiteLLM virtual keys.
1) two scoped keys: alice (qwen-vllm only, rpm_limit=3) and bob (qwen-sglang only)
2) list keys (management), 3) hit alice 5x -> expect 429 after 3
4) alice's key on the other model -> expect rejection (model not allowed)
5) delete alice's key -> expect 401"""
from common import *
import time
RUN = str(int(time.time()))[-5:]

H = {"Authorization": f"Bearer {MASTER}"}
def gen(**kw):
    r = requests.post(f"{LITELLM}/key/generate", headers=H, json=kw, timeout=30); r.raise_for_status(); return r.json()["key"]

alice = gen(key_alias=f"alice-vllm-limited-{RUN}", user_id="alice", models=["qwen-vllm"],
            rpm_limit=3, max_parallel_requests=2, metadata={"team": "lab"})
bob = gen(key_alias=f"bob-sglang-{RUN}", user_id="bob", models=["qwen-sglang"], metadata={"team": "lab"})
print("created: alice-vllm-limited (models=[qwen-vllm], rpm_limit=3), bob-sglang (models=[qwen-sglang])")

lst = requests.get(f"{LITELLM}/key/list", headers=H, params={"size": 50, "return_full_object": "true"}, timeout=30).json()
for k in lst.get("keys", []):
    if k.get("key_alias") in (f"alice-vllm-limited-{RUN}", f"bob-sglang-{RUN}"):
        print(f"  key/list: alias={k['key_alias']} user={k.get('user_id')} models={k.get('models')} rpm_limit={k.get('rpm_limit')}")

msgs = [{"role": "user", "content": "ping"}]
for i in range(1, 6):
    r = chat(alice, "qwen-vllm", msgs)
    print(f"  alice request {i} (qwen-vllm) -> HTTP {r.status_code}  {r.text[:80]}")

r = chat(bob, "qwen-vllm", msgs)
print(f"  bob key on qwen-vllm (not allowed) -> HTTP {r.status_code}  {r.text[:110]}")
r = chat(bob, "qwen-sglang", msgs)
print(f"  bob key on qwen-sglang (allowed) -> HTTP {r.status_code}")

d = requests.post(f"{LITELLM}/key/delete", headers=H, json={"keys": [alice, bob]}, timeout=30)
print(f"deleted both keys -> HTTP {d.status_code}")
r = chat(alice, "qwen-vllm", msgs)
print(f"alice after delete -> HTTP {r.status_code}  {r.text[:90]}")
