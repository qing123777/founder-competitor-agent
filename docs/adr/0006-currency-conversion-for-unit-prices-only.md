---
status: accepted
---

# Unit prices can be converted; the evidence matrix never is

On 2026-11-22 we decided not to convert currencies at all, so every figure stayed exactly as the page showed it. On 2026-11-29 (spec #21, ticket #26) we reversed that for unit prices and market price ranges only: competitors price in different currencies, and a range across "$" and "€" cannot be read without one. The evidence matrix still keeps every claim as the page shows it, since a claim must match its quote.

Rates are the European Central Bank's reference rates through Frankfurter (free, no key), for the run's day, fetched once per run and stored with it, so a reload shows the same figures. Each converted figure shows its rate, the rate's day and the source. Unit prices open in USD. When the rates cannot be fetched, figures stay as shown with a red warning, and the fetch is retried only after a few minutes. With `RATES_URL=off`, no currency is offered at all.
