---
type: calculation
expression: "deflected / chats * 100"
names: [deflected, chats]
inputs:
  - "[[Bot chats closed without an agent]]"
  - "[[Bot chats started]]"
used_by: "[[Support Tooling]]"
done_in: "[[Bot vendor dashboard]]"
---
A chat counts as deflected when it ends and no agent joined it. This is the count the bot's vendor shows.
