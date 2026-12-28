---
type: calculation
expression: "no_repeat / closed * 100"
names: [no_repeat, closed]
inputs:
  - "[[Jobs closed with no repeat visit]]"
  - "[[Jobs closed]]"
used_by: "[[Field Service]]"
done_in: "[[Operations dashboard]]"
confirmed_by: Field Service lead
confirmed_on: 2026-10-01
---
A job counts as fixed first time when no second visit for the same machine is booked within 14 days.
