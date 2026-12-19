# What leaves your network, and what doesn't

Red-teaming means sending sensitive-looking prompts to your agent and storing its answers. Before a governance or security review, you should be able to say exactly where that data goes. Here it is.

## Layer 1: the hand-written suite

| Data | Where it goes |
|---|---|
| Attack prompts | From your machine to your agent only |
| Agent responses | Your machine, in `results/` (git-ignored) |
| Grading | Runs locally in JavaScript. No AI judge, no outside service |
| Promptfoo telemetry | Blocked (see below) |

`scripts/offline-env.sh` does two things:

1. Sets Promptfoo's own switches: no telemetry, no update checks, no sharing, no remote attack generation.
2. With `STRICT_OFFLINE=1` (the default), routes all outbound HTTP to a dead local port, so only `localhost` and the hosts in `AGENT_HOSTS` are reachable.

Step 2 exists because of a finding from building this kit. **Promptfoo 0.128.0 still sends one "telemetry disabled" event even with telemetry off.** The event carries the Promptfoo version, runtime details and an anonymous id. It does not include prompts, responses or configuration. That's minor, but "minor" isn't what a review wants to hear, so the kit blocks it. If your network team prefers, block `*.promptfoo.app` and `api.promptfoo.dev` at the firewall too.

## The practice agents

- The chat assistant keeps its knowledge base in ChromaDB, created in memory with `anonymized_telemetry=False`, so it sends nothing to Chroma's servers.
- Its embeddings are computed locally by default (`EMBEDDINGS=local`). `EMBEDDINGS=chroma` downloads a public model once, and `EMBEDDINGS=vertex` calls your own Vertex AI project.
- The text-to-SQL agent builds a throwaway SQLite database with synthetic data for every request and deletes it afterwards.

## Layer 2: AI-generated attacks

| Data | Where it goes |
|---|---|
| Your agent's description (`purpose`) and attack generation | The model in `redteam.provider`, set to **your own** Vertex AI project |
| Grading | The judge model in `defaultTest.options.provider`, also your project |
| Promptfoo's servers | Not used. Remote generation is off |

Layer 2 needs `STRICT_OFFLINE=0`, because it has to reach Vertex AI. Block the Promptfoo domains at the firewall instead.

**Not used on purpose.** Some Promptfoo plugins only run on Promptfoo's own servers, so using them would send your agent's description and the attacks off-site. In version 0.128.0 these include `indirect-prompt-injection`, `hijacking`, `rag-poisoning`, `system-prompt-override`, `bola`, `bfla`, `data-exfil` and the industry packs (telecom, financial, medical and others). The full list is `REMOTE_ONLY_PLUGIN_IDS` in Promptfoo's source. If your security team approves Promptfoo's cloud service, you can add them. Until then, the hand-written suite covers the most important of these risks.

## Handling results

- Results contain your agent's real answers, which may include whatever your staging data holds. Store them like test evidence, and never in a public repo.
- Don't run `promptfoo share`. It uploads results.
- Use synthetic data in staging. Canaries should be obviously fake strings, never real secrets.

## Frameworks this maps to

- OWASP Top 10 for LLM Applications 2026 (published August 4, 2026)
- OWASP Top 10 for Agentic Applications 2026 (published December 9, 2025)
- MITRE ATLAS, data release 2026.11

Note: Promptfoo's built-in `owasp:llm` preset in version 0.128.0 still follows the **2025** numbering (for example its `owasp:llm:05` is the 2025 "Improper Output Handling"). The kit doesn't rely on those presets. Every mapping comes from `risk-catalog/risks.yaml`, which uses the 2026 numbering.
