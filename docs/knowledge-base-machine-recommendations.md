# Knowledge-base audit: machine recommendations

Checked on 2026-12-13 (Asia/Singapore) against the live source pages referenced by the deterministic
20-row audit. These are pre-review recommendations only. They do **not** populate `matches_source`,
`reviewer`, or `reviewed_at`, and they do not count as team approval.

The deterministic audit artifacts are current (`scripts/prepare_knowledge_audit.py --check`: pass,
20 unreviewed rows).

## Recommended approvals

| # | Audit ID | Item | Recommendation | Confidence | Machine check |
|---:|---|---|---|---|---|
| 1 | `59e0baeafc17` | eGain customer tag = `enterprise` | matches source | medium | The live company page says Global 2000 companies and government organizations use eGain. `enterprise` is a reasonable normalized customer tag. |
| 2 | `ebc1e0944176` | Tidio what-it-does | matches source | high | The live pricing page describes customer-service plans, a Human-only option, and a Lyro AI option. |
| 3 | `cc87aca73219` | Druid AI does tag = `agent platform` | matches source | high | The live page calls Druid an enterprise AI agent platform and links its AI Agent Builder. |
| 4 | `d4dce09afe69` | Druid AI what-it-does | matches source | high | The live about page says its trusted AI agents work inside complex business systems. |
| 5 | `ecc7555d3c26` | Talkdesk does tag = `voice agent` | matches source | medium | The pricing page describes an agentic AI virtual assistant for voice and digital channels. |
| 6 | `b7756212d6e4` | Zendesk about page | matches source | high | The URL resolves to a live Zendesk company page; it localized to the Brazilian site during this check. |
| 7 | `13f37d458d85` | eGain does tag = `customer support` | matches source | medium | The pricing page describes automating customer resolutions with an AI agent grounded in knowledge. |
| 8 | `a712f89589e4` | Callin.io pricing-unit fact = `per minute` | matches source | high | The live page explicitly says flat rate per minute and gives per-minute prices. |
| 9 | `208317b48d76` | Callin.io pricing-unit tag = `minute` | matches source | high | Same direct per-minute wording. |
| 10 | `7875e84a7679` | Druid AI customer tag = `enterprise` | matches source | high | The page says 300+ enterprises use Druid AI and describes enterprise AI. |
| 11 | `9635439b76c5` | Botpress pricing-unit tag = `seat` | matches source | high | The page includes seats and defines what a seat means. |
| 12 | `dd70ebc9f4c5` | Sintra AI pricing-unit tag = `credit` | matches source | high | The pricing page describes monthly credits and their consumption. |
| 13 | `ac4b966dbfce` | NiCE Cognigy customer tag = `enterprise` | matches source | high | The live about page repeatedly describes Enterprise AI Agents and enterprise systems/knowledge. |
| 14 | `883de57e382c` | Chatfuel pricing page | matches source | high | The stored URL resolves to Chatfuel's live pricing page. |
| 15 | `86e809ff69b9` | YourGPT pricing-unit tag = `credit` | matches source | high | The page lists AI Credits and explains that tasks consume them. |
| 16 | `b63826b799ac` | Kustomer pricing page | matches source | high | The stored URL resolves to Kustomer's live Pricing & ROI Calculator page. |
| 17 | `8873239ec59f` | eGain website | matches source | high | The pricing source and stored website are on the same live eGain origin. |
| 18 | `ee9213ffe524` | Sintra AI website | matches source | high | The pricing source and stored website are on the same live Sintra origin. |
| 19 | `3358699dc6a2` | CrewAI website | matches source | medium | The pricing URL resolves from `www.crewai.com` to canonical `crewai.com`; the stored website is the same site with a `www` redirect. |
| 20 | `3d9c26cff22e` | Rasa website | matches source | high | The pricing source and stored website are on the same live Rasa origin. |

## Approval-only workflow

Safe default: approve all high-confidence rows as a batch. Review the four medium-confidence semantic or
canonicalization mappings individually: `59e0baeafc17`, `ecc7555d3c26`, `13f37d458d85`, and
`3358699dc6a2`.

For each row, the team chooses only one action:

- **Approve recommendation** — records `matches_source: true`, reviewer, and date.
- **Override: does not match** — records `matches_source: false` plus a short correction note.
- **Override: cannot verify** — leaves `matches_source: null` plus the access or ambiguity note.

After approval, synchronize `evaluation/knowledge_base/audit-20.json` and
`docs/submission/knowledge-base-audit.md`, then rerun the audit validator. Until then, all human-verdict
fields must remain untouched.
