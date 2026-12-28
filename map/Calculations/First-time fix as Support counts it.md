---
type: calculation
expression: "not_reopened / tickets * 100"
names: [not_reopened, tickets]
inputs:
  - "[[Tickets not reopened]]"
  - "[[Tickets closed]]"
used_by: "[[Support]]"
---
Support counts a fault as fixed first time when its ticket is not reopened within 7 days. Written down by the operations office from a conversation.
