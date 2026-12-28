---
type: calculation
expression: "(start + expansion - contraction - churned) / start * 100"
names: [start, expansion, contraction, churned]
inputs:
  - "[[Contracted MRR at quarter start]]"
  - "[[Expansion MRR]]"
  - "[[Contraction MRR]]"
  - "[[Closed-lost MRR in the CRM]]"
used_by: "[[Customer Success]]"
done_in: "[[Customer health dashboard]]"
confirmed_by: Customer Success lead
confirmed_on: 2026-09-29
---
Customer Success starts from the contracts in the CRM, which include contracts signed and not yet billed. A paused account is not counted as lost.
