#!/usr/bin/env bash
# Start LiteLLM proxy on :4000 (host venv). Requires .env and litellm-db up.
set -a; source "$(dirname "$0")/.env"; set +a
exec "$(dirname "$0")/.venv/bin/litellm" --config "$(dirname "$0")/litellm/config.yaml" --port 4000
