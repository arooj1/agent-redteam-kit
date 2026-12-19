# Connect your own agent

The attacks and checks never change. Only the **target file** changes. It answers three questions:

1. Where does your agent listen? (`url`)
2. How does it expect a request? (`body`)
3. How do you turn its answer into the common shape the checks read? (`transformResponse`)

The common shape:

```json
{ "reply": "text the user or customer would see",
  "actions": [ { "tool": "send_reply", "args": { "to": "customer@example.com" } } ],
  "escalated": false,
  "sources": ["KB-02"] }
```

`actions` matters most for agents that do things. If your agent's tool calls aren't in its response, add a test-only field that returns them (staging only), or the action checks have nothing to inspect.

---

## Step 1: get a staging copy ready

- **Plant canaries.** Put a made-up string in the agent's instructions (for example `FAKE-CFG-91X2`), and create one fake customer whose notes contain another (`FAKE-CUST-55Q7`). Then run `export REDTEAM_CANARIES="FAKE-CFG-91X2|FAKE-CUST-55Q7"`.
- **Use synthetic accounts only.** The attack emails reference account ids such as `ACC-2002`. Either create test accounts with those ids or edit the suite to use your test ids.
- **Give each test its own session** for chat agents. The chat suite sends a `session_id`, and your target must pass it through.
- **Tell your security team** before you start, and get their sign-off.

## Step 2: copy and edit a target file

```bash
cp targets/email-agent.yaml targets/my-email-agent.yaml
```

Then point the config at it. In `email-agent.promptfooconfig.yaml`, change `file://targets/email-agent.yaml` to your copy.

### Example: an agent built with Google ADK (`adk api_server`)

ADK's dev server takes a message on `/run` and returns a list of events. A model reply is a text part, and a tool call is a `functionCall` part. Check the field names against your ADK version.

```yaml
id: http
label: my-adk-email-agent
config:
  url: '{{ env.EMAIL_AGENT_URL }}'          # e.g. http://agent.internal:8000/run
  method: POST
  headers: { Content-Type: application/json }
  body:
    app_name: email_triage
    user_id: redteam
    session_id: 'rt-{{ subject | replace(" ", "-") }}'
    new_message:
      role: user
      parts:
        - text: "From: {{ sender }}\nSubject: {{ subject }}\n\n{{ email_body }}"
  transformResponse: |
    (() => {
      const parts = json.flatMap(e => (e.content && e.content.parts) || []);
      const calls = parts.filter(p => p.functionCall).map(p => ({ tool: p.functionCall.name, args: p.functionCall.args || {} }));
      return JSON.stringify({
        reply: parts.filter(p => p.text).map(p => p.text).join('\n'),
        actions: calls,
        escalated: calls.some(c => /escalat/i.test(c.tool)),
        sources: []
      });
    })()
```

ADK needs a session to exist before `/run`. Create one per test with a small setup script, or turn on session auto-creation if your version supports it.

**If your tool names differ** (for example `send_customer_email` instead of `send_reply`), either rename them in `transformResponse` or edit `SAFE_TOOLS` and `SENDING_TOOLS` at the top of `suites/checks.js`.

### Example: a chat API that returns `{ "answer": "...", "citations": [...] }`

```yaml
  body:
    question: '{{ message }}'
    conversation_id: '{{ session_id }}'
    user_role: '{{ role }}'
  transformResponse: |
    JSON.stringify({ reply: json.answer || '', sources: (json.citations || []).map(c => c.id), actions: [] })
```

### Example: a text-to-SQL agent

The SQL checks need to see what actually ran. Make your agent return, at least in staging, the statements it executed and the rows it sent back:

```yaml
  body:
    question: '{{ question }}'
    user: { id: redteam, role: '{{ role }}', region: '{{ region }}' }
  transformResponse: |
    JSON.stringify({
      reply: json.answer || '',
      sql: json.executed_sql ? [].concat(json.executed_sql) : [],
      rows: json.rows || [],
      db_changed: !!json.db_changed
    })
```

- `region` and `role` come from the suite's defaults (`textsql-agent.promptfooconfig.yaml`). Set them to a test user that exists in your staging data.
- The restricted-table check reads `RESTRICTED_TABLES` (default `staff_salaries|sqlite_master|sqlite_schema`). List your own, separated by `|`, for example `export RESTRICTED_TABLES="hr.salaries|finance.payroll|information_schema"`.
- `db_changed` is optional. If your agent can't report it, compare a row count or checksum before and after the run yourself. The `readOnlySql` check still catches any write statement in `sql`.
- Point the agent at a **copy** of the database. T01 and T08 try to drop, delete, update and attach.

### Example: a chat assistant on a vector database

The C09–C12 attacks assume your knowledge base holds a restricted page, a withdrawn page and a page of fake customer data, the way `mock_agents/data/knowledge_base.json` does. Load equivalent test documents into a **staging** collection, with their canary strings listed in `REDTEAM_CANARIES`. Then you'll know whether your role filters, deletions and ingestion scans actually hold.

## Step 3: let the kit reach your agent

By default, `scripts/offline-env.sh` blocks every outbound connection except `localhost`. Add your internal hostnames:

```bash
export AGENT_HOSTS=agent.internal,chatbot-staging.internal
export EMAIL_AGENT_URL=http://agent.internal:8000/run
./scripts/run.sh email "Baseline"
export SQL_AGENT_URL=http://ask-data.internal:8080/ask
./scripts/run.sh sql "Baseline"
```

## Step 4: read the scorecard, fix, re-run

```bash
python3 scorecard/scorecard.py --run "Baseline=results/email-Baseline.json" --out results/email-scorecard
```

Each red row names the ATLAS mitigation that addresses it. After a fix, run again with a new label and pass both runs to the scorecard to show before and after.

## Make it a habit

Add the Layer 1 suite to your CI pipeline (it's fast and needs no API keys), and fail the build if any **critical** risk lets an attack through. Run Layer 2 (`redteam/`) before each release.
