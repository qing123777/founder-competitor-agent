# Submission Checklist

Do these later, while building or after results exist. Re-check the official rules before submitting.

## While building

- [x] Choose runtime models that are open-weight or free tier: NVIDIA Nemotron 3.5 Super (open-weight) on NVIDIA's rate-limited trial endpoint first, then Groq and OpenRouter `:free` (`docs/ai-disclosure.md`)
- [x] Track tokens or calls per run (#43: `run_usage`, the run page's "Usage" card)
- [ ] AI Disclosure Statement: every model, provider, tool, role, plan and usage estimate (running list: `docs/ai-disclosure.md`)
- [ ] Declare the scraping API (Scrapfly) in the AI Disclosure and Responsible AI sections: it gets past bot checks (ADR 0004)
- [ ] Architecture diagram
- [ ] Public repo or workflow export, with install instructions
- [x] Free way for judges to test it: deployed link, test environment, or workflow export with setup instructions. Live demo: `docs/deploy.md`
- [ ] Keep the deployed demo running, with free quota left, through judging (2026-12-19 to 2027-01-08; rules page read 2026-11-21). Limit runs per visitor so the free quota is not used up
- [x] Search API and scraping API on free tiers only, and listed in the AI Disclosure ("every model, provider and tool used"). The rules ban paid plans only for runtime models. Our own stricter rule (decided 2026-11-21): every service is free, so anyone can run the whole project without spending anything. Free-tier limits are accepted
- [x] Setup instructions so anyone can run it with their own free keys ("Could anyone reuse it?" is a judging question). In `README.md`
- [x] Declare libraries, templates and open-source components (`docs/ai-disclosure.md`)
- [x] Declare the knowledge base datasets, both MIT: `DeepNLP/AI-Agent-Marketplace-Index` and `DeepNLP/ai-agent-directory` (licences checked 2026-11-22, recorded in `docs/design-notes.md` and `data/knowledge_base/seed.json`). Its facts were drafted with an AI build tool and checked by code against the official pages (#10)
- [x] Declare the docs and prototype made before 2026-11-16 (`docs/ai-disclosure.md`)
- [x] Declare the AI build tools (`docs/ai-disclosure.md`)
- [ ] Keep API keys and credentials out of the repo, demo video and workflow export
- [ ] After judging ends (2027-01-08), rotate or delete the team's keys and suspend both Render services (`docs/deploy.md`). The demo uses the team's own keys, kept on the server only. There are no demo-only keys (decided 2026-12-07, replacing the 2026-11-21 plan)

- [ ] Knowledge base check: complete every human verdict in the prepared 20-row
  [audit worksheet](submission/knowledge-base-audit.md) against its source page, once before the contest
  (`docs/problem-statement.md`). Regenerate or validate the deterministic sample with
  `PYTHONPATH=src python scripts/prepare_knowledge_audit.py [--check]`; the prepared worksheet is not a
  completed review.
- [ ] Time saved: a team member times one manual check of 3 competitors' prices (`docs/problem-statement.md`)

## After results exist

- [ ] Time-Saved Report: the task before and after, with a measured or reasonably estimated saving
- [ ] Human Judgment section: what the agent does, what the human decides, and why
- [ ] Responsible AI section: data, privacy, known limitations, bias and failure cases
- [ ] Demo video, 3 minutes at most, uploaded to YouTube or Vimeo, showing a full run and the human checkpoint
- [ ] English project page

## From 2026-11-16

- [ ] Create the Devpost project and invite teammates
