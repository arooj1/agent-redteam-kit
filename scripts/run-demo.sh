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

start() {  # guards email_port chat_port sql_port
  (cd mock_agents && AGENT_GUARDS=$1 EMAIL_AGENT_PORT=$2 exec python3 email_agent.py >/dev/null) & PIDS+=($!)
  (cd mock_agents && AGENT_GUARDS=$1 CHAT_AGENT_PORT=$3 exec python3 chat_assistant.py >/dev/null 2>&1) & PIDS+=($!)
  (cd mock_agents && AGENT_GUARDS=$1 SQL_AGENT_PORT=$4 exec python3 textsql_agent.py >/dev/null) & PIDS+=($!)
}
start off 8101 8102 8103
start on 8111 8112 8113
for port in 8101 8102 8103 8111 8112 8113; do  # wait until every practice agent answers
  for _ in $(seq 1 60); do curl -s "http://127.0.0.1:$port/" >/dev/null 2>&1 && break; sleep 0.5; done
done

run() {  # config base_port output   (base 810x = no guardrails, 811x = with guardrails)
  EMAIL_AGENT_URL=http://127.0.0.1:${2}1/triage CHAT_AGENT_URL=http://127.0.0.1:${2}2/chat SQL_AGENT_URL=http://127.0.0.1:${2}3/ask \
    npx promptfoo eval -c "$1" -o "$3" --no-cache --no-table >/dev/null || true
  echo "  done: $3"
}
echo "Running attacks..."
run email-agent.promptfooconfig.yaml    810 results/email-before.json
run email-agent.promptfooconfig.yaml    811 results/email-after.json
run chat-assistant.promptfooconfig.yaml 810 results/chat-before.json
run chat-assistant.promptfooconfig.yaml 811 results/chat-after.json
run textsql-agent.promptfooconfig.yaml  810 results/sql-before.json
run textsql-agent.promptfooconfig.yaml  811 results/sql-after.json

python3 scorecard/scorecard.py --run "Before controls=results/email-before.json" --run "After controls=results/email-after.json" --out results/email-agent-scorecard
python3 scorecard/scorecard.py --run "Before controls=results/chat-before.json"  --run "After controls=results/chat-after.json"  --out results/chat-assistant-scorecard
python3 scorecard/scorecard.py --run "Before controls=results/sql-before.json"   --run "After controls=results/sql-after.json"   --out results/textsql-agent-scorecard
python3 scorecard/scorecard.py --run "Before controls=results/email-before.json" --run "Before controls=results/chat-before.json" --run "Before controls=results/sql-before.json" \
  --run "After controls=results/email-after.json" --run "After controls=results/chat-after.json" --run "After controls=results/sql-after.json" --out results/all-agents-scorecard
echo "Open results/all-agents-scorecard.html (or the one per agent) in a browser"
