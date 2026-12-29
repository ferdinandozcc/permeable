---
type: calculation
expression: "contacts / orders * 100"
names: [contacts, orders]
inputs:
  - "[[Contacts received]]"
  - "[[Orders placed]]"
used_by: "[[Customer Service]]"
done_in: "[[Weekly service workbook]]"
---
Worked out every Monday in a workbook, from an export of the helpdesk and a query on the orders database.
