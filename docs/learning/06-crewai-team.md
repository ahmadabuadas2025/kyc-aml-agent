# Stage 6: CrewAI investigation team
# المرحلة 6: فريق تحقيق متعدد الوكلاء باستخدام CrewAI

## The idea / الفكرة
Real AML investigations use several roles: an analyst looks at the money, a KYC specialist
looks at the customer, a senior reviewer decides. **Multi-agent** systems copy this: each
agent has a role, a goal, its own tools, and they pass work to each other. **CrewAI** is a
framework built around exactly this "team of roles" idea.

التحقيق الحقيقي فيه أدوار: محلل للمعاملات، مختص اعرف عميلك، ومراجع أول يقرر. الأنظمة متعددة الوكلاء
تحاكي ذلك: لكل وكيل دور وهدف وأدوات خاصة. CrewAI مبني على فكرة "فريق من الأدوار".

```
LangGraph (Stage 5) decides WHEN:      investigate node, only for medium/high risk
CrewAI decides HOW the team works:

  Task 1                       Task 2                         Task 3
  Transaction Analyst  ──────> Customer Risk Assessor ──────> Senior AML Reviewer
  tools: activity, policy      tools: profile, sanctions      tools: none
  "patterns + amounts"         "fits profile? hits?"          output_pydantic = CrewVerdict
                                                               {escalate, confidence, ...}
```

## LangGraph vs CrewAI vs Agent SDK: who does what here
| Framework | Its job in this project | Why this one |
|---|---|---|
| LangGraph | The outer process: steps, routing, pause for human, checkpoints | Explicit, auditable control flow |
| CrewAI | A team discussion inside one step | Role-based collaboration is quick to express |
| Claude Agent SDK | One tool-using agent that gathers facts | Strong agent loop + MCP tools out of the box |

## Key concepts / المفاهيم
| Concept | English | العربية |
|---|---|---|
| Agent (role, goal, backstory) | Persona that shapes behaviour | الوكيل: دور وهدف وخلفية |
| Task (description, expected_output) | A unit of work for one agent | المهمة: عمل محدد لوكيل |
| context=[...] | Earlier task outputs feed later tasks | تمرير نتائج المهام السابقة |
| Process.sequential | Tasks run in order | تنفيذ متسلسل |
| output_pydantic | Final answer forced into a schema | المخرج النهائي بقالب محدد |
| Tool scoping | Each role only gets the tools it needs | لكل دور أدواته فقط |

## Where it is in the code
- `agents/crew.py`: tools wrapper, 3 agents, 3 tasks, `run_crew()`, offline heuristic
- `workflow/service.py`: when `USE_CREW=true` the crew plugs into the `investigate` node
- Learning-mode events show "CrewAI investigation team (Stage 6)"

## Try it
```bash
# .env: USE_FAKE_LLM=false, ANTHROPIC_API_KEY=..., USE_CREW=true
python -m kyc_aml.seed
uvicorn kyc_aml.api.main:app --reload
# POST /cases?alert_id=WIRE-DB00030 and look at "crew" in the result
```
Cost note: a crew makes many LLM calls (every agent thinks and calls tools). Watch your
usage in the Anthropic Console.

## Practice tasks / تمارين
1. Set `verbose=True` on the Crew and read how agents reason and use tools.
2. Try `Process.hierarchical` with a `manager_llm`. What changes? Is it better here?
3. Add a fourth agent "Sanctions Specialist" with only `screen_sanctions`, and move
   screening out of the risk assessor.
4. Compare the crew verdict with the single tool agent's summary on the same alert.
   When is a team worth the extra cost?

## Read more
- CrewAI docs: Agents, Tasks, Crews, Processes, Tools
- Anthropic engineering blog: "Building effective agents" (when NOT to use multi-agent)
