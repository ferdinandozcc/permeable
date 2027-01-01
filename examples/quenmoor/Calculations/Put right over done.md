---
type: calculation
expression: "put_right / done * 100"
names: [put_right, done]
inputs:
  - "[[Agent actions put right by a person]]"
  - "[[Agent actions done]]"
used_by: "[[Product]]"
done_in: "[[Agent action log query]]"
---
Worked out for each week by code, from the log every agent writes to. An action counts as put right when a person has to act because of it within thirty days. That is a reversal or a correction where the action can be taken back. Where it cannot, as with an email already sent, a refund already paid or a record already read, it is what the person does afterwards, such as a second email, a payment recovered or a report of the reading.
