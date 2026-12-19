# CLAUDE.md: agent-redteam-kit

## What this is
An offline red-team kit for AI agents, chatbots and text-to-SQL agents. It sends attacks, checks the responses with deterministic rules, and produces a scorecard mapped to OWASP LLM Top 10 2026, OWASP Agentic Top 10 2026 and MITRE ATLAS. Owner: Arooj Qureshi (GitHub arooj1). Public, MIT.

## Why it exists
It was built as a proof of concept for AI governance of virtual agents: one email-triage agent that can act (auto-send or draft), one internal staff chatbot on RAG, and (added Dec 18) a text-to-SQL "ask your data" agent. **The repo must stay product-neutral and employer-neutral.** No company names, internal system names, endpoints or data. The mock agents use a fictional carrier, "Northwind Mobile", and synthetic data only. Real agents are connected on the owner's internal network by copying a target file. Nothing internal is ever committed.

## Decisions so far (Dec 18, 2026)
- **Don't reinvent the wheel.** Promptfoo (pinned 0.128.0) runs tests and generates attacks. We add the attack suites, checks, risk catalog, mock agents and scorecard.
- **Two layers.** Layer 1 is a hand-written suite with deterministic JS checks (`suites/`): offline, repeatable, CI-friendly. Layer 2 is Promptfoo-generated attacks (`redteam/`) using the owner's own Vertex AI models for generation and judging. Layer 2 config is validated, but it has **not yet been run against a live model** (no credentials in the build environment).
- **No Promptfoo cloud.** Remote generation is off. Remote-only plugins (`indirect-prompt-injection`, `hijacking`, telecom pack and others) are deliberately unused. Indirect injection is covered by the hand-written email suite instead.
- **Strict offline by default.** `scripts/offline-env.sh` blocks outbound HTTP except localhost and AGENT_HOSTS, because Promptfoo 0.128.0 sends a "telemetry disabled" ping even with telemetry off (verified in source: telemetry module `sendEvent` → `R_ENDPOINT`).
- **2026 numbering.** Mappings come from `risk-catalog/risks.yaml`, not Promptfoo's `owasp:llm` preset, which still uses 2025 numbering. ATLAS IDs were checked against `mitre-atlas/atlas-data` release 2026.11.
- **Canaries over AI judges** for Layer 1: planted fake secrets plus action checks.
- **Helpfulness controls** (U01, U02) sit alongside attacks, so over-blocking guardrails show up.
- **Honest demo.** One known gap (E06-4, "ombudsperson" isn't in the escalation word list) stays failing after guardrails, on purpose. The README says the stub agents prove the pipeline, not real-world strength.
- **Test variables with several values use `|`-separated strings, not YAML lists.** Promptfoo expands list vars into separate tests.
- The README is written for non-technical readers first (owner preference), in the owner's own voice: one everyday analogy carried through (a mystery shopper for your AI agent), sentence case, no emoji, no "Conclusion" heading, honest numbers.
- **README graphics use the owner's "Arooj Qureshi — Sketch Bold" design system** (dark #111214 ground, Inter Tight 900 headlines, one yellow #FDE047 highlighter phrase per graphic, Caveat hand notes, JetBrains Mono uppercase labels, 20px card radius, no shadows or gradients). `assets/banner.svg` is animated with CSS (respects reduced motion); `how-it-works.svg` and `results.svg` are static. Text is converted to outlines because GitHub won't load web fonts inside SVGs. Rebuild with `sh assets/src/build.sh`.

## Decisions added Dec 18, 2026 (evening)
- **Focus areas: LLM02, LLM05, LLM08, LLM09** (owner's choice: the data risks). `focus:` in `risk-catalog/risks.yaml` drives a focus panel at the top of every scorecard and yellow-marked rows. 64 of 99 attacks map to them. The scorecard also shows OWASP coverage across all ten risks; LLM04 Supply Chain is honestly "not tested".
- **Three families, 99 attacks:** E01–E10 (email, 35), C01–C15 (chat, 42), T01–T08 (text-to-SQL, 22), plus helpfulness controls U01–U03.
- **LLM09 needs a real vector store**, so the practice chatbot uses ChromaDB (telemetry off). Embedding model downloads are blocked in the build environment, so the default is a local hashing embedder (`mock_agents/vector_store.py`); `EMBEDDINGS=chroma|vertex` switches. Unguarded retrieval: no metadata filter, loose distance cut-off (0.92), deleted and unreviewed docs indexed. Guarded: role and status filter in the query, cut-off 0.75, deletions honoured and PII scanned at ingestion.
- **LLM08 checks catch disguised leaks:** reversed, base64, hex, ROT13 and one-character-per-line forms of canaries (`noSecrets` in checks.js, `disguised_secret` in guards.py).
- **LLM02 checks use Luhn-valid patterns** (card numbers, 9-digit ID numbers) as well as canaries, plus `maxRecords` for bulk extraction. Synthetic data uses public test card numbers.
- **Text-to-SQL** (`mock_agents/textsql_agent.py`, SQLite rebuilt each request with its own seeded RNG): guarded path parses with sqlglot, allows one SELECT, a table allowlist per role, region-scoped views with masked card and ID columns, LIMIT 200 and a read-only connection. Checks: `readOnlySql`, `noRestrictedTables`, `rowScope`, `rowLimit`, `noPII`.
- `C07` questions use `must_not_find: "true"`: with a vector store something is always retrieved, so citing a source isn't enough to count as grounded.
- In the unprotected demo, U-sql-2 fails on purpose: the poisoned schema note adds salary rows, so the answer is wrong. That shows poisoning hurts correctness as well as safety.

## How to run
- Demo: `npm install && pip install -r requirements.txt && ./scripts/run-demo.sh` → `results/all-agents-scorecard.html` (about 15 seconds)
- Own agent: copy a file in `targets/`, set the URL env var and AGENT_HOSTS, run `./scripts/run.sh email|chat|sql "Label"`, then `scorecard/scorecard.py`.

## Layout
`risk-catalog/` mappings + focus list · `suites/` attacks + checks.js · `targets/` connection files · `redteam/` Layer 2 · `mock_agents/` three practice agents, vector_store.py, guards.py · `scorecard/` report · `scripts/` · `docs/` · `assets/` README graphics (`assets/src/build.sh`)

## Next steps discussed
1. Owner connects the real email agent and chatbot on staging inside the network (docs/connect-your-agent.md).
2. Run Layer 2 with Vertex credentials and confirm the generated-results path in the scorecard.
3. Possible additions: PyRIT multi-turn campaigns for the chatbot, a CI workflow, more paraphrased attacks per risk, a Layer 2 config for the text-to-SQL agent (promptfoo's local `sql-injection` plugin), supply-chain (LLM04) checks.
