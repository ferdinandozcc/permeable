---
type: calculation
expression: "delivered / planned * 100"
names: [delivered, planned]
inputs:
  - "[[Points delivered in the sprint]]"
  - "[[Points planned for the sprint]]"
used_by: "[[PMO]]"
done_in: "[[Delivery data pipeline]]"
---
Worked out for each sprint by code, from the issues of the delivery tracker. Only issues committed to the sprint count on either side, so work added during a sprint is neither planned nor delivered here. Points are each team's own and are added across teams as they are.
