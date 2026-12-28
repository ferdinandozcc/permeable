# permeable

**Start at a number. Walk back to the data, the work and the team behind it, and see every question nobody has answered.**

![A walk back from one number, a note opened, the questions nobody has answered, and the whole map](docs/tour.gif)

> Ombrel is a fictional company. Every team, figure, system and link in this repository is invented.

A company sets objectives and picks numbers to show whether it is meeting them. Ask where one of those numbers comes from and the answers stop early. permeable asks the same eight questions backwards from each number. It draws what the map answers as layers under the number, and it draws what nobody has answered as a gap, with the person who can answer it.

## What it finds in the example

<!-- found:start -->
A map of 72 notes about Ombrel, a fictional company, as of 2026-10-05.

| What the walk found | How many |
|---|---|
| Nobody has answered | 17 |
| Not confirmed by the team | 9 |
| Counted more than one way | 2 |
| Published value does not follow | 1 |
| Bottlenecks | 3 |
| Kept by hand | 4 |
| Out of date | 2 |

Three of them, in the words the code gives them.

- Net revenue retention is counted 2 ways. NRR as Finance counts it gives 98.6 % and NRR as Customer Success counts it gives 100.1 %. They part in 2 places. One reads Starting MRR in the ledger where the other reads Contracted MRR at quarter start. One reads Churned MRR in the ledger where the other reads Closed-lost MRR in the CRM. The published value, 98.6 %, is the one NRR as Finance counts it gives.
- First-time fix rate is published as 78.0 %. No calculation in the map gives that. First-time fix as Field Service counts it gives 74.6 % and First-time fix as Support counts it gives 85.0 %.
- 4 of 4 numbers rest on Van stock replenishment, and it is red.

The map shows nothing in the way of building on 3 of the 12 pieces of work. The other 9 are blocked, each with its reasons.
<!-- found:end -->

## Start here

1. Open `docs/index.html` in a browser. Pick a number at the top, then select any card under it.
2. Run a walk in a terminal with the commands below.
3. Open the `map` folder in Obsidian as a vault. Every note is one thing, and `Canvases` holds one canvas for each number.

## Run it

It needs Python 3.10 or later and nothing else.

```
python -m permeable walk "Net revenue retention"
python -m permeable next
python -m permeable found
python -m permeable start
python -m permeable brief "On-site repairs"
```

`walk` goes back from one number. `next` lists the questions nobody has answered, under the person who can answer them. `found` lists everything the rules found. `start` and `brief` are explained further down.

The shortest walk in the example looks like this.

<!-- walk:start -->
```
Repairs within 24 hours
  published as 63.0 % in Operations dashboard, target 75.0 %
  29 % of the way from 58.0 %
  answered for by Field Service

  How it is counted
    Repairs within 24 hours calculation  gives 63.0 %      Field Service

  What goes in
    Jobs closed within 24 hours          1,952 jobs
    Jobs closed                          3,098 jobs

  What moves it
    Dispatch scheduling                  amber             Field Service
    Van stock replenishment              red               Parts and Logistics

  How that is measured
    Jobs assigned within 2 hours         59.0 %
    Parts available on first visit       68.0 %

  Where the data lives
    Technician rota sheet                by hand           Field Service
    Job records                          live              Field Service
    Van stock sheet                      by hand           nobody owns it

  Who does the work
    Field Service                        amber             Field Service lead, #field-service
    Parts and Logistics                  red               no contact
    ?  Who owns this data?  (Van stock sheet)

  7 questions on this walk have no answer. The nearest one is about Van stock replenishment.
  Ask the Chief Operating Officer. Where is this work written down?
```
<!-- walk:end -->

## The eight questions

| | The walk asks | A note answers with |
|---|---|---|
| 1 | Where does this value come from? | `published_in` |
| 2 | How is it calculated? | `counted_by`, and the `expression` of the calculation |
| 3 | Where do the figures in that calculation come from? | `inputs` |
| 4 | Where does the data live? | `kept_in`, then `access` and `updated` on the data note |
| 5 | What work makes the figure bigger or smaller? | `moved_by` |
| 6 | How is that work measured? | `measured_by` |
| 7 | Who does it? | `done_by` and `owned_by`, then `contact` and `channel` on the team note |
| 8 | What is the situation there today? | `rag` and `status`, then `skills`, `ai_tools` and `stack` on the team note |

A missing answer is never filled in. It stays an open question until a person answers it.

## Use it on your own company

1. Make a folder, copy `map/Templates/Map.md` into it and fill it in.
2. Copy the number template once for each number you report. Write its target and where it is published, and stop there.
3. Run `python -m permeable --map your-folder next`. It says whom to ask and what to ask them.
4. Write what they tell you as notes, from the other templates. Leave `confirmed_by` empty until someone on that team has read the note.
5. Run it again. Each round takes the map one step further back from the number.

`python -m permeable --map your-folder check` reads every note and says what is wrong with it.

## From a map to building

A forward deployed engineer builds next to the team that has the problem. A leader who can use an AI coding tool could work the same way. What they lack is what that engineer picks up by sitting with the team, which is where the data is, who owns it, what the team already works with and what is broken.

`python -m permeable brief "On-site repairs"` writes that down for one note. It gives contacts and links and never a key or a password, and it lists what the map does not know. `python -m permeable start` goes through every piece of work and says whether the map shows anything in the way of building there, with the reasons.

Those reasons come from a few plain checks in `permeable/findings.py`. They check the map. They are not a permission, and the team's contact still says yes or no.

## Rules it is built by

- Code works out every number the page, the briefs and the tables in this file show. A value is in a note or comes from arithmetic on notes.
- A missing answer stays missing. Nothing guesses an owner, a source or a state.
- A confirmation belongs to the team. A note is drawn dashed until someone on the team has confirmed it.
- A map holds teams and roles. A property that would name one person or score one person is refused.
- The page, the canvases and the tables in this file are built by `python -m permeable build`. A check in CI fails when one of them is out of date.

## Limits

- It finds out nothing by itself. A person wrote every answer in a map, and no model is called anywhere.
- A map is as true as the people who filled it in. Counting what is unconfirmed is how the tool says so.
- Trees of numbers and their drivers are an old idea, and there are products for them. This one goes on past the formula to the data, the work and the team, and it counts what is missing. It does not connect to a warehouse and it draws no chart.
- The example is one invented company. Nothing here has been tried on a real one.
- The map was not opened in Obsidian from the workspace that built it. The canvases follow the JSON Canvas format, and a test checks their structure.
- The checks behind `start` are one person's choice. Nobody has validated them.
- There is no licence yet.

Ferdinando ZCC
