# Permeable

**Pick a number your company reports. Walk back through it to the data, the work and the team behind it. Count every question nobody has answered, and say who can answer it.**

**[Open the live demo](https://ferdinandozcc.github.io/permeable/)** and follow the steps under "Start here".

[![A walk back from one number, a note opened, the questions nobody has answered, and the whole map](docs/tour.gif)](https://ferdinandozcc.github.io/permeable/)

> Ombrel is a fictional company. Every team, figure, system and link in this repository is invented.

A number is permeable when you can walk through it to what is behind it. A tree of numbers stops at the formula. A lineage tool stops at the table. Process mining sees only what a system logged. The questions that hold up a decision sit one layer further on, with the work that moves the number, the team that does it and what nobody has written down.

permeable asks the same eight questions backwards from each number. What the map answers is drawn as layers under the number. What nobody has answered is drawn as a gap, counted, and put under the role that can answer it. Nothing is guessed, and what is written about a team stays unconfirmed until that team confirms it.

It runs on a map of your own too. `new` starts an empty one outside this repository. `session` asks the open questions, writes what is typed and reads each note back to the team, which confirms it or disputes it in its own words. A mistake in one note stops nothing, and what could not be read is said as such. The steps are in the part called [Use it on your own company](#use-it-on-your-own-company), folded under The detail below.

**One use that fits today is deciding what an agent may do.** Before a company lets an agent act, someone has to say which team approves each thing it may do. The [fourth example](#a-fourth-example-on-what-an-agent-may-do-and-who-approves-it) is a map of that. Eight actions of five agents, and the walk lists the ones that name nobody to approve them. It says who is named, and it enforces nothing.

## Who it is for

It is for a chief of staff or a head of operations who has a few weeks to find out why a number is where it is. That is before a planning round, after a missed target, or when two teams disagree about whose figure is right. It is a way of asking, with code that keeps the asking honest.

It is not a data catalogue or a dashboard, and it is not a way to score teams. A data team with lineage in place already has the lower layers and should not type them again.

## What it finds in the example

<!-- found:start -->
A map of 72 notes about Ombrel, a fictional company, as of 2026-10-05.

| What the walk found | How many |
|---|---|
| Nobody has answered | 19 |
| Written and could not be read | 0 |
| Not confirmed by the team | 9 |
| Disputed by the team | 1 |
| Counted more than one way | 2 |
| Published value does not follow | 1 |
| Possible bottlenecks | 3 |
| A state no team has confirmed | 2 |
| Kept by hand or in a sheet | 4 |
| Out of date | 2 |

Three of them, in the words the code gives them.

- Net revenue retention is counted 2 ways. NRR as Finance counts it gives 98.6 % and NRR as Customer Success counts it gives 100.1 %. They part in 2 places. One reads Starting MRR in the ledger where the other reads Contracted MRR at quarter start. One reads Churned MRR in the ledger where the other reads Closed-lost MRR in the CRM. The published value, 98.6 %, is the one NRR as Finance counts it gives.
- First-time fix rate is published as 78.0 %. No calculation in the map gives that. First-time fix as Field Service counts it gives 74.6 % and First-time fix as Support counts it gives 85.0 %.
- 4 of 4 numbers rest on Van stock replenishment, and it is red (disputed by the team).

5 more questions were closed as not applying, 0 of them on a note no team has confirmed.

For 11 of the 12 pieces of work the map names a team and a way to reach it, and a first conversation needs no more than that. For 3 of those 11 it shows nothing to settle and nothing in the way of building. For the other 1, nobody can be reached yet. This checks the map and permits nothing.
<!-- found:end -->

## Start here

1. Open the [live demo](https://ferdinandozcc.github.io/permeable/), or `docs/index.html` in a browser. Follow the steps under "Start here", or pick a number at the top and select any card under it. The last step is a session with one team, typed by a script on a copy of the map and marked as such. It stops before any confirmation, since a confirmation is a team's to give. Beside it are the sheet for that team, three notes as they stand with their teams, and what the walk says when three lines are typed badly.
2. Run a walk in a terminal with the commands below.
3. Open the `map` folder in Obsidian as a vault. Every note is one thing, and `Canvases` holds one canvas for each number.
4. Start a map of your own with the five steps under [Use it on your own company](#use-it-on-your-own-company). No person has held a session with a real team yet.

## A fourth example, on what an agent may do and who approves it

**[Open the fourth example](https://ferdinandozcc.github.io/permeable/quenmoor/)**. Its notes are in [`examples/quenmoor`](examples/quenmoor).

> Quenmoor is a fictional company. Every team, agent, system and link in its map is invented.

A company that puts an agent to work has to settle which of its actions need a person's approval, and whose. That is the question this map already asks of any piece of work, so the example needed no change to the code. Quenmoor sells booking software to sports clubs and has five agents, one in each of five teams, and a sixth team that runs none. Each piece of work in its map is one thing an agent may do, such as sending a refund, emailing a client, changing a forecast figure or reading customer records.

<details><summary><b>How to read the fourth example, and what the walk finds in it</b></summary>

How to read it. The team that does the work is the team that runs the agent, because a map holds teams and an agent is not one. The team that decides is the team that approves that kind of action as a standing rule. The limit on one refund and the check on one message are not in the map. They belong in the code that runs the agent, and [Agents](https://github.com/ferdinandozcc/Agents) is where I ask the same question in code, with a list of what each tool does and a hold on every call that reaches people. The map comes before that code. It is where the team named to approve is written down and where that team confirms it, which code cannot work out for itself. In this example no team has confirmed anything, so it shows who is named and not who agreed. A map has no note for an agent, so two agents in one team are told apart only by the names of their actions.

Every action in it is one that needs an approver, so a missing name is a missing answer and never a rule that no approval is needed. The gaps were set on purpose to show what the walk finds. They are no claim about a real company, and no real team has walked this map.

To read the same at a terminal, run `python -m permeable --map examples/quenmoor found`.

<!-- found-quenmoor:start -->
A map of 24 notes about Quenmoor, a fictional company, as of 2027-01-02.

| What the walk found | How many |
|---|---|
| Nobody decides | 3 |
| Nobody has answered | 17 |
| Written and could not be read | 0 |
| Not confirmed by the team | 20 |
| Disputed by the team | 0 |
| Counted more than one way | 0 |
| Published value does not follow | 0 |
| Possible bottlenecks | 0 |
| A state no team has confirmed | 0 |
| Kept by hand or in a sheet | 0 |
| Out of date | 0 |

One of them, in the words the code gives them.

- Of the 8 pieces of work, 3 name nobody who decides. 1 names a decider that is not among the teams doing the work (Finance for Agent sends a refund).

22 more questions were closed as not applying, 22 of them on a note no team has confirmed.

For 8 of the 8 pieces of work the map names a team and a way to reach it, and a first conversation needs no more than that. For 0 of those 8 it shows nothing to settle and nothing in the way of building. This checks the map and permits nothing.
<!-- found-quenmoor:end -->

</details>

## The detail

Each part below opens on its own.

<details><summary><b>Run it on the example, and what each command prints</b></summary>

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

Four more commands are for a map of your own. `new` starts one, `session` asks and writes, `sheet` prints what to ask one team, and `page` builds the page next to your folder. `check` reads every note of any map and says what is wrong with it.

The shortest walk in the example looks like this.

<!-- walk:start -->
```
Repairs within 24 hours
  published as 63.0 % in Operations dashboard, target 75.0 %
  29 % of the way from 58.0 %
  answered for by Field Service, decided by Field Service
  Of the work behind it, the quickest piece says it shows after 1 day and the slowest after 7 days. The map does not add these up, and one piece of work can wait on another.

  How it is counted
    Repairs within 24 hours calculation  gives 63.0 %      Field Service

  What goes in
    Jobs closed within 24 hours          1,952 jobs
    Jobs closed                          3,098 jobs

  What moves it
    Dispatch scheduling                  amber, proposed   Field Service
    Van stock replenishment              red, proposed     Parts and Logistics

  How that is measured
    Jobs assigned within 2 hours         59.0 %
    Parts available on first visit       68.0 %

  Where the data lives
    Technician rota sheet                by hand           Field Service
    Job records                          live              Field Service
    Van stock sheet                      by hand           nobody owns it

  Who does the work
    Field Service                        amber             Field Service lead, #field-service
    Parts and Logistics                  red, proposed     no contact
    ?  Who owns this data?  (Van stock sheet)

  7 questions on this walk have no answer. The nearest one is about Van stock replenishment.
  Ask the Chief Operating Officer, the role Parts and Logistics reports to, since the team has no contact yet. Where is this work written down?
  1 of them is drawn above with a question mark. The other 6 are about a note already drawn, and `next` lists them all.
```
<!-- walk:end -->

</details>

<details><summary><b>A second example, Peldry, on contacts for every order</b></summary>

## A second example, on contacts for every order

**[Open the second example](https://ferdinandozcc.github.io/permeable/peldry/)**. Its notes are in [`examples/peldry`](examples/peldry).

> Peldry is a fictional company. Every team, figure, system and link in its map is invented.

Peldry is a marketplace where sellers ship goods to customers. The number at the top is contacts for every 100 orders. The walk goes back from it to the work that gives a customer a reason to write, and most of that work belongs to teams outside customer service. One piece of it, taking each reason to the team that could remove it, belongs to nobody the map can name.

The map is written as one person would leave it after walking the numbers alone and asking one team. Seller Operations has confirmed that seller dispatch is red, and that is the only note with a team's word. Every other state is a proposal, which is why the table below counts nearly every note as not confirmed.

To read the same at a terminal, run `python -m permeable --map examples/peldry found`.

<!-- found-peldry:start -->
A map of 63 notes about Peldry, a fictional company, as of 2026-11-02.

| What the walk found | How many |
|---|---|
| Nobody has answered | 16 |
| Written and could not be read | 0 |
| Not confirmed by the team | 48 |
| Disputed by the team | 0 |
| Counted more than one way | 1 |
| Published value does not follow | 0 |
| Possible bottlenecks | 2 |
| A state no team has confirmed | 10 |
| Kept by hand or in a sheet | 2 |
| Out of date | 1 |

Two of them, in the words the code gives them.

- Bot deflection rate is counted 2 ways. Deflection as Support Tooling counts it gives 58.0 % and Deflection as Customer Service counts it gives 42.0 %. They part in 1 place. One reads Bot chats closed without an agent where the other reads Bot chats with no contact again in seven days. The published value, 58.0 %, is the one Deflection as Support Tooling counts it gives.
- 4 of 4 numbers rest on Seller dispatch on time, and it is red.

2 more questions were closed as not applying, 2 of them on a note no team has confirmed.

For 8 of the 10 pieces of work the map names a team and a way to reach it, and a first conversation needs no more than that. For 0 of those 8 it shows nothing to settle and nothing in the way of building. For the other 2, nobody can be reached yet. This checks the map and permits nothing.
<!-- found-peldry:end -->

</details>

<details><summary><b>A third example, Tavrine, on who decides about the work behind a forecast</b></summary>

## A third example, on who decides

**[Open the third example](https://ferdinandozcc.github.io/permeable/tavrine/)**. Its notes are in [`examples/tavrine`](examples/tavrine).

> Tavrine is a fictional company. Every team, system and link in its map is invented.

Tavrine sells core software to insurers and five teams build it. It is the company whose delivery portfolio [pmo-data-foundation](https://github.com/ferdinandozcc/pmo-data-foundation) computes every week. That portfolio's records say who owns a risk. They do not say who decides about the work the risk is on, and this map asks.

It is written as one person would leave it after reading those records and asking nobody. No team has confirmed anything or said what state its work is in, and no figure has a value, because the figures are computed every week elsewhere and a copy here would go stale. Its two targets and who decides what are invented, like the company. The map switches on one more question, who decides about each piece of work. Five of its six pieces of work name nobody. The sixth names the portfolio forum, which is another body than the team that does the work.

To print who owns and who decides as one document another program can read, run `python -m permeable --map examples/tavrine owners`.

<!-- found-tavrine:start -->
A map of 26 notes about Tavrine, a fictional company, as of 2026-12-15.

| What the walk found | How many |
|---|---|
| Nobody decides | 5 |
| Nobody has answered | 37 |
| Written and could not be read | 0 |
| Not confirmed by the team | 22 |
| Disputed by the team | 0 |
| Counted more than one way | 0 |
| Published value does not follow | 0 |
| Possible bottlenecks | 2 |
| A state no team has confirmed | 0 |
| Kept by hand or in a sheet | 0 |
| Out of date | 0 |

Two of them, in the words the code gives them.

- Of the 6 pieces of work, 5 name nobody who decides. 1 names a decider that is not among the teams doing the work (Portfolio forum for Billing performance and scale).
- 2 of 2 numbers rest on Delivery tracker, and nobody owns it.

5 more questions were closed as not applying, 5 of them on a note no team has confirmed.

For 6 of the 6 pieces of work the map names a team and a way to reach it, and a first conversation needs no more than that. For 0 of those 6 it shows nothing to settle and nothing in the way of building. This checks the map and permits nothing.
<!-- found-tavrine:end -->

</details>

<details><summary><b>The eight questions the walk asks</b></summary>

## The eight questions

| | The walk asks | A note answers with |
|---|---|---|
| 1 | Where does this value come from? | `published_in` |
| 2 | How is it calculated? | `counted_by`, and the `expression` of the calculation |
| 3 | Where do the figures in that calculation come from? | `inputs` |
| 4 | Where does the data live? | `kept_in`, then `access` and `updated` on the data note |
| 5 | What work makes the figure bigger or smaller? | `moved_by`, then `shows_after_days` on the work note |
| 6 | How is that work measured? | `measured_by` |
| 7 | Who does it? | `done_by` and `owned_by`, `decided_by` on the number, then `contact` and `channel` on the team note |
| 8 | What is the situation there today? | `rag` and `status`, then `skills`, `ai_tools` and `stack` on the team note |

A missing answer is never filled in. It stays an open question until a person answers it.

Two questions were added under the eight after the first review, because a walk without them could not say what to do next. They are follow-ups to questions 5 and 7, so the count of eight stands.

- `shows_after_days` on a piece of work is how many whole days pass before a change in it shows in the figures it moves, as the team would put it. For each number the walk repeats the quickest and the slowest of those answers and says how many pieces of work gave none. It adds nothing up and estimates nothing. One piece of work can wait on another, so the two answers are no window on when the number moves, and the walk says so.
- `decided_by` on a number is the team that can change how it is counted or its target. The walk prints it next to the team that answers for the number. In many companies those are two teams, and that is a fact here, not a finding.

`costs` on a piece of work is optional and no question of the walk. It is one sentence, in the team's words, on what the work costs the team as a whole. The code repeats it and compares nothing.

What is behind a number is its calculations, their figures, where those are kept, the work that moves them and what that work depends on. A measure of a piece of work is on the walk and is not followed further, so work behind one number is not counted as work behind another.

</details>

<details><summary><b>Use it on your own company, and what a team can say back</b></summary>

## Use it on your own company

Start with three numbers and one team. That is a map. A whole company is not one, because it goes out of date faster than anyone can fill it in.

Keep the folder outside this repository. A real company's map does not belong in a public one, and `new` refuses to start one here.

1. Start the map. This makes the folders, the templates, the map note and one empty note for each number.

   ```
   python -m permeable new ../acme --company "Acme" --as-of 2027-01-11 --number "Monthly churn" --number "Gross margin"
   ```

2. Write down what you already know. With no team named, the session asks every open question, nearest a number first, and confirms nothing.

   ```
   python -m permeable --map ../acme session
   ```

   Type the answer, nothing to leave the question open, a dash if a question of the walk does not apply, `show` to see the note so far, or `stop`. A dash is not taken for what a note is, for what the map cannot do without or for an extra, so leave those empty. A name the map does not have is added as a new note once you say yes, and its own questions come next. For each note the session asks what it is, then what the walk needs, then the rest. That is how one session walks back from the number to the data and the work.

3. Print a sheet for one team. It lists the notes to describe, what to ask, what to ask if there is time and what to read back. Nothing reads a filled sheet yet, so it is an agenda for the room and the answers are typed in a session.

   ```
   python -m permeable --map ../acme sheet --team "Customer Success"
   ```

4. Sit down with that team. The session asks what goes to them and what nobody answers for yet, then reads every note of theirs back. For each note you type the role that confirms it, `no` and the team's own words if they say it is wrong, or nothing. What was written today is marked as new in the read back. `stop` there leaves the rest unread, and the record lists those notes as not reached. A team the map does not have is added once you say yes, so a first session can be held with the team from an empty map.

   ```
   python -m permeable --map ../acme session --team "Customer Success" --on 2027-01-14
   ```

5. Look at it. `page` writes the page next to the folder and the canvases into it. `walk`, `next`, `found`, `start` and `brief` work on your map as they do on the example.

   ```
   python -m permeable --map ../acme page
   ```

The session writes what is typed and nothing else, with every character kept. A note is written whole or left as it was. An answer the map cannot read is taken out again and asked once more, and so is any note made for it. No date comes from the clock. `--on` is the day of the session and has to be a day that exists. A session later than the day the map describes asks before it moves that day forward, and without a yes it writes nothing.

A confirmation is a role typed at one keyboard on one day. The note keeps which session record it was typed in, and the map claims no more than that. The session refuses to run with nobody at a terminal. That is a reminder and no control, since a program can pretend to be a terminal.

The `Sessions` folder holds what a team said in its own words, so treat it as the most sensitive part of the map. `new` writes a `.gitignore` that keeps it out of a repository. Type roles there and never names. Settle who may read it and how long it is kept before the first session.

The folder is an Obsidian vault the whole time, so any note can also be written by hand from the templates in it. Leave `confirmed_by` empty until someone on that team has read the note.

`python -m permeable --map your-folder check` reads every note and says what is wrong with it. A mistake in one note stops nothing. The answer that cannot be read is left out, its question is open again, and every other command still runs. Only the map note itself can stop a walk.

What was written and left out is never passed off as never written. The walk says "written, could not be read" where the value would be, `found` lists each one with its reason under its own heading, and the page and every brief repeat the count. A note the map cannot use at all is left out whole and named, whether its file is not text, its type is unknown, or another note has the same name. An address is refused wherever it is written, in a property or in the text of a note. A name of a person in free text is not something code can see, so that stays a rule for whoever writes the note.

Some answers could come from a system and some only from a person. permeable reads no system today, so every answer is typed.

| A system could answer | Only a person can answer |
|---|---|
| Where the data is and how a program reads it | What work moves a figure |
| How often it is updated | Who does the work and who answers for the number |
| The expression of a calculation and what it reads | The state of the work and of the team |
| The value of a figure | Every confirmation |

A session with the team in the room is how a map gets confirmed as it is written. Nobody has held one with a real team yet.

### What a team can say back

A note is about a team, so the team has the last word on it. Each of these is a line in the note, and only the team writes the first two.

| The team says | Lines in the note | What the map does |
|---|---|---|
| This is right | `confirmed_by` and `confirmed_on` | The note counts as confirmed |
| This is wrong | `disputed_by`, `disputed_on` and `dispute`, their own words. `dispute_about` may name the properties they mean | The note is listed as disputed with those words, until a later confirmation |
| Nothing yet | `asked_on`, the day the note was put to them | The note says how long it has waited |
| Nothing, and the note changed | `changed_on`, on the day of the confirmation or later | The note reads as not confirmed again |

A green, amber or red on a note its team has not confirmed is a proposal, whoever wrote it. The page draws it as a ring, not a dot, and every line that repeats it says so. A red that nobody confirmed is never reported as a fact. Such a state counts in neither direction. A red makes no possible bottleneck and a green does not read as in good order. Where two or more numbers rest on the note, the walk lists it as a state no team has confirmed. A red its team confirmed stays a possible bottleneck, and so does a red its team disputes, since that is where the team itself says something is wrong.

An objection is never taken out of a note for a mistake in how it was written. A dispute with a line missing, a day that cannot be read or a day after the one the map describes still stands, and `check` says what is wrong with it. A change with an unreadable day still undoes the confirmation. The doubt wins every time, because calling a note confirmed when it is not is the worse mistake. Only the first 400 characters of a dispute are repeated on the page and in a brief.

`purpose` in the map note is one sentence on what the map is for. The page and every brief repeat it.

</details>

<details><summary><b>The first session with a real team, which has not been held</b></summary>

## First real session

<!-- sessions:start -->
No session has been held with a real person yet. This section stays empty until one has been. When it has, it will show the day and counts and nothing else, because the map of a real company and the record of a session are kept outside this repository.
<!-- sessions:end -->

How to hold one is in [FIRST_SESSION.md](FIRST_SESSION.md), which the build writes from the questions in the code. The map of a real company stays in a folder outside this repository. `python -m permeable --map <that folder> counts` prints a day and whole numbers for each session, and only those lines are ever pasted into [`sessions.json`](sessions.json).

</details>

<details><summary><b>Where to look in a team's documents</b></summary>

## Where to look in a team's documents

```
python -m permeable --map examples/peldry find --in examples/peldry-documents
```

For each open question it knows how to look for, `find` shows the sentences in a folder of documents that name the note and carry a cue for the question, with the document, its day and where the sentence sits. It is plain code and calls no model. It proposes no answer and writes nothing, so a person still reads the sentence and types the answer in a session. It never looks for who owns something, who does the work, who to contact or what state something is in, because those are a team's to say.

A document with no day at its top is not read, and the output says so. A sentence it shows may be about something else, and it says that too. The documents in `examples/peldry-documents` are invented, like the company.

</details>

<details><summary><b>Drafts, checked by code and taken by a person</b></summary>

## Drafts, checked by code and taken by a person

```
python -m permeable --map examples/peldry drafts --in examples/peldry-documents
```

A draft is a candidate answer to one open question, with the sentence it was taken from. It is a file under `Drafts/` of a map, and the map never reads that folder. Code refuses a draft for eleven written reasons, such as a value the sentence does not hold, a unit that differs, a negation in the same clause as the value, an old document or a sentence that reads as an order. A refusal is a reason not to show a draft. Passing every check does not make a draft right, because whether the sentence is about the question is a person's to say.

<details>
<summary>What it prints for the eight drafts of the example</summary>

<!-- drafts-peldry:start -->
```
Deflection as Customer Service counts it. Where is this calculation actually done?
    From Weekly service review.md, dated 2026-10-26, under Numbers
    It says: Deflection as Customer Service counts it is worked out in the Weekly service workbook every Monday, from the helpdesk export.
    Draft: Weekly service workbook
    Written out by hand for this example. No model wrote it.
    Code has nothing against it. A person decides whether the sentence is about the question.

Seller dispatch on time. How long until a change in this work shows in the figures it moves?
    From Seller standards.md, dated 2026-09-30, under Dispatch
    It says: - A change to Seller dispatch on time shows in late deliveries after about [21] [days], once the orders already open have shipped.
    Draft: 21
    Written out by hand for this example. No model wrote it.
    Code has nothing against it. A person decides whether the sentence is about the question.

Support Tooling. Which AI tools may this team use?
    From Support tooling notes.md, dated 2026-10-15, under Tools
    It says: Support Tooling may use the drafting assistant that comes with the support bot, and [no] other AI tool.
    Draft: drafting assistant
    Written out by hand for this example. No model wrote it.
    Code has nothing against it. A person decides whether the sentence is about the question.

Legal and Policy. ai_tools. Draft: Assistant, from Support tooling notes.md
    Refused, and not shown in a session.
    Refusal 7, what the quote is about. Neither the quote nor a heading above it names the note.
    Refusal 11, a sentence that reads as an order. The quote reads as an order to whoever is reading it.

Listing accuracy checks. measured_by. Draft: Share of listings corrected after a complaint, from Catalogue handbook.md
    Refused, and not shown in a session.
    Refusal 4, the value in the quote. Share of listings corrected after a complaint is not a note in the map, and accepting a draft never adds one. Name it in a session first, and a new draft can point at it.
    Refusal 9, the day of the document. The document is dated 2026-08-01, which is old by the map's own limit of 45 days.

Refund ledger. access. Draft: requested from the Payments lead, who grants a read role, from Payments access.md
    Refused, and not shown in a session.
    Refusal 9, the day of the document. The document is not read, because it has no day at its top.

Returns policy wording. written_in. Draft: Policy page, from Policy page export.md
    Refused, and not shown in a session.
    Refusal 4, the value in the quote. Policy page is not a note in the map, and accepting a draft never adds one. Name it in a session first, and a new draft can point at it.
    Refusal 8, an address, a phone number or a person. The quote or the value holds an address.

Sending each contact reason to the team that owns it. measured_by. Draft: Contacts with a reason code, from Weekly service review.md
    Refused, and not shown in a session.
    Refusal 4, the value in the quote. The quote does not name Contacts with a reason code.

8 drafts. 3 can be shown to a person in a session. 5 refused by code.
A session shows at most 5, one at a time, and takes one only when a person types accept in full.
Nothing was written. A refusal is a reason not to show a draft, and passing every check does not make a draft right.
```
<!-- drafts-peldry:end -->

</details>

A session held with `--documents` shows at most five drafts, one at a time, with the document and the sentence before the value. A draft is written into its note only when the person holding the session types `accept` in full. The note then says which answer was taken from a draft, the read back tells the team so, and a confirmation or a dispute ends that line. An accepted draft can be taken back before the read back starts.

The eight drafts of the example were written out for it by hand. No model wrote them, and the code that checks a draft calls no model. No session with a real person has shown or taken a draft.

</details>

<details><summary><b>Cases, a grader and a bar written first, and the drafter they judge</b></summary>

## Cases and a grader, before any drafter

```
python -m evals table
```

A drafter is a model that writes drafts from a team's documents. A first one is built, in `drafter/`, and is described under The drafter just below. It has been run once against a model, on two cases, to show that the pipe holds end to end. It has not been measured against the bar. What it is judged on was written before it existed. `evals/world` is a small invented map with open questions. Each case in `evals/cases` asks one of those questions of a few invented documents and says what they answer, or that they do not. `evals/grade.py` is the grader, and `evals/bar.py` holds the bar a drafter has to meet, written before any drafter. A few stubs in plain code stand where a model would, and their candidates go through the same checks as any draft.

What each stub did is in [evals/RESULTS.md](evals/RESULTS.md), which the code builds. The cases and the grader exist and run with a stub, and no model is called to build that table. A run of a model is recorded as one file under `evals/runs/`, and what the code reads from it is the file of the same number under `evals/read/`. No line of the bar is read on a run that asked a part of the cases. The cases so far are the half the author wrote. A second half is to come from an outside model working from a brief, and nothing is tuned on it.

### The drafter

`drafter/` is the one package that can call a model. Tests run it with a made-up provider, and a real one is called only from the workflow described below. For one open question it sends the note, the property, the form of the answer and the documents cut into numbered pieces. The model points at one piece by its number and gives a value, and code takes the piece as the quote. Anything else it says is unreadable and counts as no answer.

A sentence, a heading or a file name that holds an address, a phone number or what reads as a person is left out before anything is sent. That is a filter by pattern and no promise. A bare name with no title in front of it is not seen.

A run is started by a person from one workflow, under a cap in dollars that has no default in the code. Before each request the worst it could cost is added to what was spent, and a request that could pass the cap is not sent. The job reads the record once more with no network and opens a pull request with the run file and its reading, and merging it is what records the run. `python -m evals grade --run <file>` reads any recorded run against the bar. A padded copy of every case is run beside the cases as written. It is a diagnostic and no gate, because its filler tests length and holds no near miss.

```
python -m drafter run --help
```

Without `--live` a run sends nothing and says how many requests it would make and the most they could cost.

</details>

<details><summary><b>From a map to building</b></summary>

## From a map to building

A forward deployed engineer builds next to the team that has the problem. A leader who can use an AI coding tool could work the same way. What they lack is what that engineer picks up by sitting with the team, which is where the data is, who owns it, what the team already works with and what is broken.

`python -m permeable brief "On-site repairs"` writes that down for one note. It gives contacts and links and never a key or a password, and it lists what the map does not know. `python -m permeable start` goes through every piece of work and says whether a first conversation with that team can begin. It needs a team that is named and a way to reach it, and nothing more. Under each piece of work it lists what that conversation should settle, such as an answer nobody gave or a description the team has not confirmed, and apart from that what the map already shows in the way of building, such as a measure kept by hand.

That is all `start` says. A leader with a brief is not that engineer. The brief gives no access, no security review and no say over a team. No map shows whether the data may be used, whether the team has the time, or whether employees or their representatives have to be asked first, and every brief says so. Anything built reads and never writes until the team itself puts it to work.

</details>

<details><summary><b>Before a real company</b></summary>

## Before a real company

Nothing here has met a real company. These are the things to settle before it does.

- What the map is for. It is for finding out and for choosing what to fix. It is no input to a decision about anyone's job, and a team's state or the date of a confirmation is never quoted in one.
- Who writes a team's state. The team does. A state someone else wrote is shown as a proposal, and the team can dispute the note in its own words.
- Who can read the map and how long old states are kept.
- Small teams. In a team of two, a role is a person. Leave out what only makes sense about one person.
- The rules where the company is. In Germany a works council can have a say over a system that shows how teams are doing. In Spain the workers' representatives have a right to be told about changes in how work is organised. Free text can carry personal data even when no property does. This is not legal advice, so ask someone who gives it.

Measure a first try from the first day. How long from sitting down to a walk the team calls true. How many open questions are answered within two weeks. How many findings the people concerned call real. Whether any decision changed.

Stop when fewer than half the open questions get answered, when most findings are waved away, when nobody inside keeps the map up, or when a team's state turns up in a conversation about a person.

</details>

<details><summary><b>What a sceptic asks</b></summary>

## What a sceptic asks

**Why keep notes by hand when a catalogue already knows where the data is?** Nobody should type what a system knows. The map earns its keep on what no system records, which is the work that moves a number, who does it and what is unanswered.

**Everything a person typed is stale a month later. Who keeps it up?** The map does not fight that. It counts it, as unconfirmed and as out of date. It lasts only where an existing meeting opens with it.

**Does it change a decision?** Not shown yet. It finds gaps and conflicts in an invented company. One real team and three numbers would show it, and the stop rules above say when to give up.

</details>

<details><summary><b>How it relates to my other repositories</b></summary>

**Related repositories.** This one calls no model. [contact-deflection-pilot](https://github.com/ferdinandozcc/contact-deflection-pilot) is where a model reads support tickets, under a gate set before the first run. A map like this one says which team could remove the reason for a contact, and the pilot answers the contact that still comes. [overruled](https://github.com/ferdinandozcc/overruled) measures what a check on a model's answer lets through, which is why `find` here shows a sentence and proposes no answer. Neither repository is used by this code.

</details>

<details><summary><b>Rules it is built by</b></summary>

## Rules it is built by

- Code works out every number the page, the briefs and the tables in this file show. A value is in a note or comes from arithmetic on notes.
- A missing answer stays missing. Nothing guesses an owner, a source or a state.
- A confirmation belongs to the team, and so does a dispute. A note is drawn dashed until someone on the team has confirmed it, and the session takes both from a person at a terminal.
- A map holds teams and roles. A property that would name one person or score one person is refused.
- It gives reasons and never a score. Nothing ranks teams or work, and no model is called.
- The page, the canvases and the tables in this file are built by `python -m permeable build`. A check in CI fails when one of them is out of date.

</details>

<details><summary><b>Limits, and what nobody has tried</b></summary>

## Limits

- It finds out nothing by itself. A person wrote every answer in a map, and no model is called anywhere.
- A map is as true as the people who filled it in. Counting what is unconfirmed is how the tool says so.
- Trees of numbers and their drivers are an old idea, and there are products for them. What is different here is small and plain. It goes on to the work and the team, it counts what is missing, and it keeps what a team has confirmed apart from what someone wrote about it. It does not connect to a warehouse and it draws no chart.
- The example is one invented company. Nothing here has been tried on a real one.
- The map was not opened in Obsidian from the workspace that built it. The canvases follow the JSON Canvas format, and a test checks their structure.
- The checks behind `start` and the rule for a possible bottleneck are one person's choice. Three AI models from other vendors reviewed both, and both were changed after that. No team has tried either. A bottleneck is counted from links, not from how much passes through.
- A number is one value on one date. There is no segment, no period and no history of a definition that changed.
- A calculation is plain arithmetic. A median, a percentile or a cohort cannot be worked out again here.
- A number, a figure and a data source have one owner each. Shared ownership and suppliers have no place yet.
- The names in a calculation pair with its figures by the order they are written in. The page and the brief show the pairing so the team can check it.
- Two values count as the same when they are within half of the last decimal written.
- A confirmation is tied to what the note said only through `changed_on`, which the session writes. Edit a confirmed note by hand without it and the note still reads as confirmed.
- A confirmation or a dispute is a line of text. Anyone who can edit the note can write one. The session asks a person for it and a hook stops a coding agent, and nothing else does.
- The session was tried by a script that types, never by a team in a room.
- A session has no way back to an earlier answer. To change one, edit the note or answer again in a later session. A filled sheet cannot be read into the map, so whoever holds the session types as the team talks.
- A question marked as not applying is closed without a check. The count is shown.
- Code refuses a property about one person and any address. It cannot tell a person's name inside a sentence from any other word.
- One page holds every walk and every brief. That works for 72 notes and will not for thousands.
- The `Canvases` folder belongs to the build. A canvas there that no number is named after is removed.

</details>

## Licence

MIT, in [LICENSE](LICENSE). It covers the code and the text in this repository. It gives no right to the name, and no licence covers the eight questions or the way a session is held.

Ferdinando ZCC
