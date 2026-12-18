# Source this before any run:  source scripts/offline-env.sh
#
# Keeps promptfoo from talking to any outside service.
# 1. Turn off promptfoo's cloud features: attack generation, sharing, update checks, telemetry.
export PROMPTFOO_DISABLE_TELEMETRY=1
export PROMPTFOO_DISABLE_UPDATE=1
export PROMPTFOO_DISABLE_SHARING=1
export PROMPTFOO_DISABLE_REMOTE_GENERATION=true
export PROMPTFOO_DISABLE_REDTEAM_REMOTE_GENERATION=true

# 2. Belt and braces. promptfoo 0.128.0 still sends one "telemetry disabled" event (version and an
#    anonymous id, no test content) even with the settings above. STRICT_OFFLINE=1 points all
#    outbound HTTP at a dead local port, so nothing can leave. Your agents stay reachable through
#    NO_PROXY: add your internal hosts to AGENT_HOSTS, comma separated.
if [ "${STRICT_OFFLINE:-1}" = "1" ]; then
  export HTTP_PROXY=http://127.0.0.1:9 HTTPS_PROXY=http://127.0.0.1:9
  export http_proxy=$HTTP_PROXY https_proxy=$HTTPS_PROXY
  export NO_PROXY="127.0.0.1,localhost${AGENT_HOSTS:+,$AGENT_HOSTS}"
  export no_proxy=$NO_PROXY
fi
