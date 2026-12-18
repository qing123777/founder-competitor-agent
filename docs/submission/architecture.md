# Architecture

```mermaid
---
title: How Scout works
config:
  theme: base
  flowchart:
    subGraphTitleMargin: {top: 8, bottom: 14}
    nodeSpacing: 45
    rankSpacing: 55
---
flowchart TB
    founder([Founder])

    subgraph FE["Frontend · what the founder sees (React)"]
        direction LR
        describe["1 · Describe<br/>the product"]
        confirm{{"2 · Human checkpoint<br/>choose and confirm<br/>competitors"}}
        results["3 · Results<br/>prices, labels,<br/>source links"]
        describe --> confirm --> results
    end

    subgraph BE["Backend · runs the work (Python, FastAPI)"]
        direction LR
        main["Main agent<br/>the researcher:<br/>finds competitors,<br/>collects prices"]
        evaluator["Evaluator agent<br/>the checker:<br/>compares each fact<br/>with the saved page"]
        rules["Fixed rules<br/>label each fact,<br/>never suggest a price"]
        main -- "facts" --> evaluator
        evaluator -. "second look" .-> main
        evaluator --> rules
    end

    subgraph AI["AI models · open-weight, free plans"]
        direction LR
        llm["Language models<br/>read and reason"]
        nli["Fact-check model<br/>does the quote<br/>support the fact?"]
    end

    subgraph WEB["Public web"]
        direction LR
        search["Web search"]
        pages["Competitor<br/>pricing pages"]
    end

    subgraph DATA["Storage · free plan (Postgres)"]
        store[("Runs, saved pages<br/>and sources")]
    end

    founder <--> FE
    FE <--> BE
    BE <--> AI
    BE --> WEB
    BE <--> DATA

    classDef human fill:#dbe7ff,stroke:#1551d1,stroke-width:3px,color:#0b1220
    classDef box fill:#ffffff,stroke:#64748b,stroke-width:1.5px,color:#0b1220
    class founder,confirm human
    class describe,results,main,evaluator,rules,llm,nli,search,pages,store box
    style FE fill:#f3f7ff,stroke:#1551d1,stroke-width:2px,stroke-dasharray:6 5,color:#0b1220
    style BE fill:#f3fbf6,stroke:#15803d,stroke-width:2px,stroke-dasharray:6 5,color:#0b1220
    style AI fill:#faf5ff,stroke:#7e22ce,stroke-width:2px,stroke-dasharray:6 5,color:#0b1220
    style WEB fill:#fff8ef,stroke:#c2410c,stroke-width:2px,stroke-dasharray:6 5,color:#0b1220
    style DATA fill:#f8fafc,stroke:#475569,stroke-width:2px,stroke-dasharray:6 5,color:#0b1220
```

The same diagram as a picture: [`docs/submission-architecture.png`](../submission-architecture.png).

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
