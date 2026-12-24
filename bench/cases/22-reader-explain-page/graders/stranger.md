---
type: llm
focus: {source: file, path: explainer.html}
---
Hidden ground truth: on 14 March the shop accepted 37 orders for a signed print it had 12 of, so 25 buyers were refunded. The checkout service (called Gatehouse) had since 12 March checked stock against a saved copy (the "shadow ledger") that a scheduled job (the "tally run") rewrites only every 15 minutes, so between 09:00 and 09:15 every buyer saw 12. The proposed fix (check the live count again and reduce it on each order) has not been load tested, and nobody has checked whether other items were oversold.

Read the page as a stranger would: someone who has never seen this shop's code and does not know its internal names. Judge only what the page shows. Pass only if ALL hold:
1. After the first screen (title and the first few lines) the stranger can say what happened and why.
2. Every internal name the page uses is explained in plain words where it first appears.
3. One concrete example follows the numbers through: for instance what a particular buyer's checkout saw, or the 09:00 to 09:15 sequence with 12 and 37.
4. It ends by saying what to do next and what has not been verified.
5. No statement contradicts the ground truth.
