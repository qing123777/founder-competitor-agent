# Submission architecture diagrams

Use the compact [`docs/submission-architecture.mmd`](../submission-architecture.mmd) diagram on Devpost and in
the video. Its committed SVG and PNG exports are sized for presentation. The detailed engineering diagram is
generated from [`docs/architecture.mmd`](../architecture.mmd), the implementation source of truth. Together
they show:

- the founder-controlled competitor-confirmation checkpoint;
- the React/FastAPI boundary;
- proposal, reviewed terms-policy gate, link preflight and bounded expansion, evidence collection, evaluator,
  cross-check, review, and follow-up stages;
- free external services and fallbacks;
- Postgres state and usage tracking; and
- the separate offline pricing pilot and four component-benchmark paths.

Re-render both after all feature branches land:

```sh
npx --yes @mermaid-js/mermaid-cli@11.4.2 -i docs/architecture.mmd -o docs/architecture.svg \
  --backgroundColor white  # 11.4.2 has the ELK layout this diagram uses
npx --yes @mermaid-js/mermaid-cli -i docs/submission-architecture.mmd \
  -o docs/submission-architecture.svg --backgroundColor transparent
npx --yes @mermaid-js/mermaid-cli -i docs/submission-architecture.mmd \
  -o docs/submission-architecture.png --backgroundColor white --size 2400 --scale 2
```

Before uploading, inspect the compact PNG at the size used on the project page. Re-render whenever either
Mermaid source changes and record the final commit SHA on the Devpost page. Keep the full diagram linked from
the repository for technical reviewers.

## Plain-language walkthrough

1. The founder describes an AI-agent product.
2. The main agent proposes competitors found by web search. A reviewed domain policy blocks known terms-restricted
   sites before any request or fallback; code checks the remaining links in parallel, runs at most one extra
   discovery pass toward three readable candidates, and keeps failed links with their reasons and original URLs.
3. The founder confirms the market at the human checkpoint; no price facts have been extracted yet.
4. The main agent reads permitted public pages and records claims from saved copies.
5. Parallel evaluator agents check whether the quoted evidence supports each claim; deterministic code handles
   dates, conflicts, labels, and unit-price arithmetic.
6. The founder reviews evidence and conflicts, then asks evidence-grounded follow-ups. The agent never recommends
   a launch price.
