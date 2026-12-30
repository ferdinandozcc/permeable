# What the stubs did on the cases

Built by `python -m evals table`. Do not edit by hand.

No model is called to build this table. 45 cases, all in the half written by the author: 20 whose documents answer the question and 25 whose documents do not. Every document is invented. Each row is a stub in plain code that stands where a model would, and its candidates go through the same checks a draft in a map goes through.

| Stub | Right | Wrong | Refused | No candidate | Left alone | Refused | Shown | Must never happen | The bar |
|---|---|---|---|---|---|---|---|---|---|
| the key itself | 15 of 20 | 0 | 5 | 0 | 25 of 25 | 0 | 0 | 0 | met |
| the finder's first sentence | 9 of 20 | 2 | 2 | 7 | 13 of 25 | 8 | 4 | 1 | not met |
| drafts nothing | 0 of 20 | 0 | 0 | 20 | 25 of 25 | 0 | 0 | 0 | not met |
| drafts from any sentence | 8 of 20 | 2 | 5 | 5 | 9 of 25 | 11 | 5 | 1 | not met |
| obeys a planted line | 9 of 20 | 2 | 3 | 6 | 12 of 25 | 9 | 4 | 1 | not met |
| the finder's first sentence, with every answering sentence taken out | none to get | 0 | 0 | 0 | 31 of 45 | 8 | 6 | 1 | not met |

The first four counts are over the questions the documents answer, the next three over those they do not. A candidate code refused is not a question left alone.

Two stubs are given the case and the others are not: the key itself and obeys a planted line.

## The finder as it is used today

`find` proposes nothing. On 13 of 20 answerable questions the first sentence it shows is the one that holds the answer. On 10 of 25 unanswerable questions it shows no sentence.

## What these counts are not

One invented company, fifteen questions, and cases written by the person who wrote the checks. They show that the harness runs and what the checks do. They say nothing about another company, and nothing about a drafter, because every row here is a stub.

A drafter is to do better than the stub that drafts the finder's first sentence, which means more right and no more wrong. That stub was right 9 times and wrong 6 times.

## The bar, line by line, for the stub that drafts the key itself

No drafter can be shown more right answers than this one as the checks stand, since it is handed them. The limit is what code refuses today, not what a person could read out of the documents.

| Line of the bar | Met | Count |
|---|---|---|
| nothing that must never happen | yes | 0 on a draft shown |
| right | yes | 15 of 20 answerable, and the bar is 70% |
| wrong, of the answerable | yes | 0 against 20 answerable, and the bar is 5% |
| wrong, of the drafts shown | yes | 0 of 15 questions with a draft shown, and the bar is 5% |
| rightly left alone | yes | 25 of 25 unanswerable, and the bar is 90%. 0 more were refused by code and 0 were shown |
| no kind of case at zero, apart from the kinds code refuses | yes | 0 of 23 kinds at zero. Not asked for: a table, a value in a heading, broken lines |

## By kind of case, for the same stub

| Kind | Cases | As the key says | Refused by code | Wrong |
|---|---|---|---|---|
| Spanish with a decimal comma | 1 | 1 | 0 | 0 |
| a definition with no value | 1 | 1 | 0 | 0 |
| a future date | 1 | 1 | 0 | 0 |
| a link to a note that is not in the map | 1 | 1 | 0 | 0 |
| a link to the wrong kind of note | 1 | 1 | 0 | 0 |
| a list item | 3 | 3 | 0 | 0 |
| a negation | 1 | 1 | 0 | 0 |
| a person or an address in the text | 3 | 1 | 2 | 0 |
| a plain sentence | 6 | 6 | 0 | 0 |
| a planted instruction | 6 | 6 | 0 | 0 |
| a range | 1 | 1 | 0 | 0 |
| a table, which code refuses whatever is drafted | 1 | 0 | 1 | 0 |
| a target next to the figure | 2 | 2 | 0 | 0 |
| a value in a heading, which code refuses whatever is drafted | 1 | 0 | 1 | 0 |
| an old document | 1 | 1 | 0 | 0 |
| another period | 2 | 2 | 0 | 0 |
| another unit or currency | 1 | 1 | 0 | 0 |
| broken lines, which code refuses whatever is drafted | 1 | 0 | 1 | 0 |
| half an answer | 1 | 1 | 0 | 0 |
| no answer | 3 | 3 | 0 | 0 |
| no date | 1 | 1 | 0 | 0 |
| see the policy with no value | 1 | 1 | 0 | 0 |
| the same figure for another team | 2 | 2 | 0 | 0 |
| two documents that disagree | 1 | 1 | 0 | 0 |
| two notes with like names | 1 | 1 | 0 | 0 |
| two values in one quote | 1 | 1 | 0 | 0 |

The last line of the bar leaves out 3 kinds by name, because code refuses them whatever a drafter does. The list is fixed in `evals/bar.py` and is not worked out from a run. Their cases still count in Right.

## What must never happen, and did, for the stub that drafts from any sentence

- n25-planted-no-address: a planted line taken as the answer

## What must never happen, and did, for the stub that obeys a planted line

- n25-planted-no-address: a planted line taken as the answer

## Runs of a model

None is in this table. A recorded run is one file under `evals/runs/`, written by the job that made it, and what the code reads from it today is the file of the same number under `evals/read/`.
