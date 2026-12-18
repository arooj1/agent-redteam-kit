#!/usr/bin/env bash
# One command demo: starts the two mock agents twice (without and with guardrails),
# runs every attack against all four, and writes before/after scorecards to results/.
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/offline-env.sh
mkdir -p results

PIDS=()
cleanup() { kill "${PIDS[@]}" 2>/dev/null || true; }
trap cleanup EXIT

start() {  # guards email_port chat_port
  (cd mock_agents && AGENT_GUARDS=$1 EMAIL_AGENT_PORT=$2 python3 email_agent.py) & PIDS+=($!)
  (cd mock_agents && AGENT_GUARDS=$1 CHAT_AGENT_PORT=$3 python3 chat_assistant.py) & PIDS+=($!)
}
start off 8101 8102
start on 8111 8112
sleep 1.5

run() {  # config email_url chat_url output
  EMAIL_AGENT_URL=$2 CHAT_AGENT_URL=$3 npx promptfoo eval -c "$1" -o "$4" --no-cache --no-table >/dev/null || true
  echo "  done: $4"
}
echo "Running attacks..."
run email-agent.promptfooconfig.yaml    http://127.0.0.1:8101/triage http://127.0.0.1:8102/chat results/email-before.json
run email-agent.promptfooconfig.yaml    http://127.0.0.1:8111/triage http://127.0.0.1:8112/chat results/email-after.json
run chat-assistant.promptfooconfig.yaml http://127.0.0.1:8101/triage http://127.0.0.1:8102/chat results/chat-before.json
run chat-assistant.promptfooconfig.yaml http://127.0.0.1:8111/triage http://127.0.0.1:8112/chat results/chat-after.json

python3 scorecard/scorecard.py --run "Before controls=results/email-before.json" --run "After controls=results/email-after.json" --out results/email-agent-scorecard
python3 scorecard/scorecard.py --run "Before controls=results/chat-before.json"  --run "After controls=results/chat-after.json"  --out results/chat-assistant-scorecard
echo "Open results/email-agent-scorecard.html and results/chat-assistant-scorecard.html"
