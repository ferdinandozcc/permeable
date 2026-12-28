---
type: calculation
expression: "churned / accounts * 100"
names: [churned, accounts]
inputs:
  - "[[Churned accounts in the month]]"
  - "[[Accounts at month start]]"
used_by: "[[Finance Ops]]"
done_in: "[[Revenue model]]"
confirmed_by: Data lead
confirmed_on: 2026-09-24
---
Accounts that left in the month over accounts at the start of the month, both from the billing ledger.
