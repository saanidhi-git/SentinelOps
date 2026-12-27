# Root cause analysis

1. **Signals:** each piece of evidence becomes a signal with a kind, such as "change" or
   "out of memory", and the time it was first seen, if known.
2. **Graph:** signals are linked by general knowledge of what can cause what. A link is
   refused if the effect was clearly seen before the cause.
3. **What if:** for each possible cause we ask which problems would have no explanation left
   if it had not happened.
4. **Score:** 40% the signal's own strength, 40% how much of the rest it explains, 20% how
   much only it explains. Problems that had already started before it lower the score, by up
   to half.
5. **Second opinion:** an LLM, if there is one, picks from the same list without seeing our
   ranking. It can add an explanation or a doubt, never a new cause.

| Verdict | Meaning |
|---|---|
| likely | a high score and no close rival |
| possible | worth checking first, but there is real doubt |
| unknown | not enough evidence |

Symptoms such as a high error rate are never named as the root cause. Every result lists
its doubts, including sources that could not be checked.

## Limits

- The confidence is a score, not a measured probability. The weights are judgment and have
  not been tuned on real incidents; the evaluation milestone will measure them.
- Only the affected service is examined, so a problem in another service appears as failing
  connections or timeouts.
- Metrics have no start time, so their order cannot be checked.
