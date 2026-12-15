---
status: accepted
---

# A value written word for word in its quote needs no NLI check

The support check (`evaluator.support_check`) confirms the quote is on the saved page, that the claim's numbers are in the quote, and then asked an NLI model whether the quote supports the claim (score ≥ 0.8).

On a real run (2026-12-15, run `ecf52961`) the NLI model scored bare price lines low even when they were the claim word for word: Goelo's quote "99€/ month per workspace" scored 0.15 against the claim "It costs 99€/ month per workspace." Six of the run's prices ended `unknown` although each company's own page states them, as we checked by opening the pages.

Decided by the owner on 2026-12-15: when the claim's value appears word for word in a quote that is on the page (same normalising as the quote check) and the numbers match, the quote supports the claim and the NLI model is not asked. The check records `value_in_quote = true` instead of an NLI score. Any value the main agent rewords still goes to the NLI model. "Free" in a quote counts as the number 0, unless it is a free trial ("free trial", "free 14-day trial", "free for 14 days"; 2026-12-15).

What this does not check, as before: that the quote belongs to the claimed plan. The NLI sentence never named the plan either.
