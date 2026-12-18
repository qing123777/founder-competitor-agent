# Architecture

![Scout as a UML component diagram: the founder, the web app, the backend with its main and evaluator agents, the public web, the AI models and the storage. Each arrow names the data it carries.](../submission-architecture.svg)

Dotted boxes are the parts of the system. The blue words on the arrows say what data moves. The same picture as a
PNG: [`docs/submission-architecture.png`](../submission-architecture.png).

## How a run flows

| # | What happens | Who |
|---|---|---|
| 1 | The founder describes their product | Founder |
| 2 | One short model call checks it is an AI-agent product; if not, the run stops before any search | Scope gate |
| 3 | The main agent searches the web and proposes competitors. Sites whose terms ban scraping are blocked before any request; the other links are checked | Main agent |
| 4 | **Human checkpoint:** the founder keeps, swaps or removes competitors and confirms. No prices have been read yet | Founder |
| 5 | The main agent reads each confirmed pricing page, saves it and records facts | Main agent |
| 6 | Evaluator agents check each fact against the saved page; the NLI model scores whether the quote supports it | Evaluator agents + NLI |
| 7 | Plain code sets the labels, handles conflicts and dates, and works out unit prices | Code |
| 8 | The founder reviews the results, settles conflicts and asks follow-up questions. Scout never suggests a price | Founder |

## Components

| Component | Role | Runs on |
|---|---|---|
| React web app | Founder's screens: description, checkpoint, live progress, results | Served by the app (Render free) |
| FastAPI app | Runs, live progress, saved pages, usage | Render free web service |
| Main agent (Hermes Agent) | Finds competitors, reads pricing pages, records facts | Open-weight LLMs on free tiers: NVIDIA API catalog, then Groq, then OpenRouter `:free` |
| Evaluator agents (Hermes Agent) | Check every fact against the saved page | Same free LLM chain |
| NLI model | Scores whether a quote supports a claim | `cross-encoder/nli-deberta-v3-small` (open-weight), our own service on Render free |
| Web search | Finds competitor candidates | Tavily free tier, then Hermes keyless search |
| Page fetching | Reads public pages | Plain HTTP (follows `robots.txt`); Scrapfly free tier only after a bot check; Wayback Machine for old copies |
| Database | Runs, claims, saved pages, usage | Neon Postgres free tier |

All providers and limits: `docs/submission/ai-disclosure.md`.
