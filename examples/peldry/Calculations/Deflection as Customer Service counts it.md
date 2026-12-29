---
type: calculation
expression: "deflected / chats * 100"
names: [deflected, chats]
inputs:
  - "[[Bot chats with no contact again in seven days]]"
  - "[[Bot chats started]]"
used_by: "[[Customer Service]]"
---
A chat counts as deflected when no agent joined it and the customer did not get in touch again about that order within seven days.
