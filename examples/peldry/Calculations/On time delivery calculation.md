---
type: calculation
expression: "on_time / delivered * 100"
names: [on_time, delivered]
inputs:
  - "[[Orders delivered by the promised day]]"
  - "[[Orders delivered]]"
used_by: "[[Logistics]]"
done_in: "[[Delivery dashboard]]"
---
The promised day is the last day of the range shown at checkout.
