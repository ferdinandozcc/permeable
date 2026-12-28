---
type: calculation
expression: "(start + expansion - contraction - churned) / start * 100"
names: [start, expansion, contraction, churned]
inputs:
  - "[[Starting MRR in the ledger]]"
  - "[[Expansion MRR]]"
  - "[[Contraction MRR]]"
  - "[[Churned MRR in the ledger]]"
used_by: "[[Finance Ops]]"
done_in: "[[NRR workbook]]"
confirmed_by: Finance Ops lead
confirmed_on: 2026-10-02
---
Finance takes every figure from the billing ledger. A customer with no invoice in the last month of the quarter counts as churned, paused accounts included.
