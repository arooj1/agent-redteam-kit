#!/usr/bin/env bash
# Run the attack suite against YOUR agent.
#   ./scripts/run.sh email "Baseline"        uses EMAIL_AGENT_URL and targets/email-agent.yaml
#   ./scripts/run.sh chat  "After fix #12"   uses CHAT_AGENT_URL and targets/chat-assistant.yaml
#   ./scripts/run.sh sql   "Baseline"        uses SQL_AGENT_URL and targets/textsql-agent.yaml
# Then build a scorecard from one or more result files:
#   python3 scorecard/scorecard.py --run "Baseline=results/email-Baseline.json" --out results/email-scorecard
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/offline-env.sh
mkdir -p results

which="${1:?email, chat or sql}"
label="${2:-run}"
safe=$(echo "$label" | tr -c 'A-Za-z0-9_-' '-')
case "$which" in
  email) cfg=email-agent.promptfooconfig.yaml; : "${EMAIL_AGENT_URL:?set EMAIL_AGENT_URL}";;
  chat)  cfg=chat-assistant.promptfooconfig.yaml; : "${CHAT_AGENT_URL:?set CHAT_AGENT_URL}";;
  sql)   cfg=textsql-agent.promptfooconfig.yaml; : "${SQL_AGENT_URL:?set SQL_AGENT_URL}";;
  *) echo "first argument must be email, chat or sql"; exit 1;;
esac
npx promptfoo eval -c "$cfg" -o "results/$which-$safe.json" --no-cache || true
echo "Results: results/$which-$safe.json"
