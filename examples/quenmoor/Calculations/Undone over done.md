---
type: calculation
expression: "undone / done * 100"
names: [undone, done]
inputs:
  - "[[Agent actions undone by a person]]"
  - "[[Agent actions done]]"
used_by: "[[Product]]"
done_in: "[[Agent action log query]]"
---
Worked out for each week by code, from the log every agent writes to. An action counts as undone when a person reverses, corrects or withdraws it within thirty days.
