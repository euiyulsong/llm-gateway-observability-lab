"""Send multi-turn chats for 2 users x 2 sessions x 2 backends through LiteLLM,
then read back Langfuse to verify user/session/token attributes were recorded."""
import sys, base64, requests
from common import *

SESSIONS = [
    ("alice", "sess-alice-vllm",   "qwen-vllm"),
    ("alice", "sess-alice-sglang", "qwen-sglang"),
    ("bob",   "sess-bob-vllm",     "qwen-vllm"),
    ("bob",   "sess-bob-sglang",   "qwen-sglang"),
]
QUESTIONS = ["Say hello in Korean in one sentence.",
             "Now translate that into English.",
             "Give one fun fact about the number 7."]

for user, sid, model in SESSIONS:
    history = []
    for turn, q in enumerate(QUESTIONS, 1):
        history.append({"role": "user", "content": q})
        r = chat(MASTER, model, history, metadata={
            "trace_user_id": user, "session_id": sid,
            "trace_name": f"{model}-chat", "tags": ["lab", model]})
        r.raise_for_status()
        answer = r.json()["choices"][0]["message"]["content"]
        history.append({"role": "assistant", "content": answer})
        u = r.json()["usage"]
        print(f"{user:6} {sid:20} {model:12} turn{turn} prompt={u['prompt_tokens']:4} completion={u['completion_tokens']:3} total={u['total_tokens']:4}")

# Langfuse v4 (events_only) disables the legacy /api/public/observations API,
# so verify by reading the ClickHouse events table that Langfuse writes to.
import subprocess, time
time.sleep(25)  # ingestion is async: MinIO -> worker -> ClickHouse
q = ("SELECT user_id, session_id, provided_model_name, count() AS generations, "
     "sum(usage_details['total']) AS total_tokens FROM events_full WHERE type='GENERATION' "
     "GROUP BY user_id, session_id, provided_model_name ORDER BY user_id, session_id FORMAT PrettyCompact")
out = subprocess.run(["docker", "exec", "llm-gateway-lab-clickhouse-1", "clickhouse-client",
                      "-u", "clickhouse", "--password", "clickhouse", "-q", q], capture_output=True, text=True)
print("Langfuse ClickHouse events_full (GENERATION):")
print(out.stdout or out.stderr)
