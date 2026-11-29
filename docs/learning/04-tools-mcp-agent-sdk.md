# Stage 4: Rules, tools, MCP and the Claude Agent SDK
# المرحلة 4: القواعد والأدوات وبروتوكول MCP و Claude Agent SDK

## The idea / الفكرة
An LLM on its own can only talk. To investigate an alert it needs **tools**: functions
it can ask us to run (look up a transaction, screen a name, search policy). An **agent**
is an LLM in a loop: think, call a tool, read the result, repeat, then answer.

النموذج وحده يتكلم فقط. ليحقق في تنبيه يحتاج أدوات: دوال نشغلها له. الوكيل هو نموذج يعمل في حلقة:
يفكر، يستدعي أداة، يقرأ النتيجة، يكرر، ثم يجيب.

```
 transactions --> RULES ENGINE (deterministic) --> ALERT (rule + policy ref)
                                                      |
                                                      v
            ┌──────────── Agent loop (Claude Agent SDK) ────────────┐
            │ Claude: "I need the customer's profile"                 │
            │   -> tool_use get_customer_profile(ACC-003)             │
            │   <- {risk: medium, expected 30,000/month ...}           │
            │ Claude: "screen the beneficiary"                         │
            │   -> tool_use screen_sanctions("Falcon Trading FZE")    │
            │   <- potential match SYN-0001 (0.93)                     │
            │ ... until done -> factual summary                        │
            └──────────────────────────────────────────────────────────┘

 One implementation (KycTools), three front doors:
   Python call  |  MCP server (any MCP client)  |  Agent SDK in-process MCP tools
```

## Key concepts / المفاهيم
| Concept | English | العربية |
|---|---|---|
| Rules engine | Explainable, repeatable detection; finds candidates cheaply | محرك قواعد: كشف قابل للتفسير والتكرار |
| Tool / function calling | Model asks; your code executes; result goes back | النموذج يطلب، والكود ينفذ، والنتيجة تعود |
| Agent loop | Repeat think -> act -> observe until done | حلقة: تفكير ثم فعل ثم ملاحظة |
| MCP | A standard plug so any client can use your tools | معيار موحد لربط الأدوات بأي عميل |
| Least privilege | Read-only tools, built-in tools disabled | أقل صلاحيات: أدوات قراءة فقط |
| Fuzzy matching | Sanctions names are spelled many ways | المطابقة التقريبية للأسماء |

## Where it is in the code
- `store/db.py`: SQLAlchemy tables (customers, transactions, alerts), SQLite or Postgres
- `monitoring/rules.py`: structuring, large new-counterparty wire, high-risk country, CTR
- `tools/kyc_tools.py`: the 5 read-only tools + name normalization for sanctions
- `mcp_server.py`: the same tools as an MCP server (stdio)
- `agents/tool_agent.py`: Claude Agent SDK agent (`investigate_with_agent_sdk`) and an
  offline scripted version (`investigate_scripted`) used when `USE_FAKE_LLM=true`
- `seed.py`: loads everything (customers, transactions, alerts, policy index)

## Try it
```bash
python -m kyc_aml.seed                     # creates data/kyc.db and the policy index
# use the tools from Claude Code as an MCP server:
claude mcp add kyc -- python -m kyc_aml.mcp_server
# then ask Claude Code: "use the kyc tools to screen Falcon Trading FZE"
```
In Python (with an API key and USE_FAKE_LLM=false):
```python
from kyc_aml.agents.tool_agent import investigate
from kyc_aml.rag.store import get_store
from kyc_aml.store.db import get_session
from kyc_aml.tools.kyc_tools import KycTools
alert = {"account_id": "ACC-003", "transaction_ids": ["DB00030"],
         "description": "Outbound wire 48000 USD to new counterparty"}
print(investigate(KycTools(get_session, get_store()), alert))
```
The Agent SDK runs the Claude Code engine underneath (bundled in the pip package).

## Practice tasks / تمارين
1. Add a rule `rule_rapid_pass_through`: inbound then outbound of most of it within 48h
   (policy 02 §4). Add synthetic rows that trigger it and a test.
2. Add a tool `get_alert_history(account_id)` and expose it in all three places.
3. Lower the sanctions threshold to 0.6. What false positives appear? Why is a human
   always needed to confirm a match?
4. Watch which tools the real agent calls in `tool_calls`, and in which order.

## Read more
- Anthropic docs: Tool use; Claude Agent SDK (Python) overview, custom tools, MCP
- modelcontextprotocol.io: concepts (tools, resources, prompts)
- FATF: red flag indicators for money laundering
