---
type: calculation
expression: "escaped / done * 100"
names: [escaped, done]
inputs:
  - "[[Items done with a defect found in production]]"
  - "[[Items done]]"
used_by: "[[PMO]]"
done_in: "[[Delivery data pipeline]]"
---
Worked out by the same code, from the same issues. Both sides are the same finished issues, so the share cannot pass one hundred.
