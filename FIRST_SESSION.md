# A first session with one real person, on one number

Built by `python -m permeable build`. Do not edit by hand. The questions below are read from the code that asks them.

No session has been held with a real team as this is written. This page is how to hold the first one. Nobody has timed one, so the time given is a guess.

## What to bring

- One number the person answers for or works on, with the value last reported and where it was reported.
- A laptop with this repository and a terminal. The session runs at a terminal and nowhere else.
- A folder outside this repository for the map. A real company's map never goes in a public repository, and `new` refuses to start one here.
- The person's agreement on what leaves the room. Only counts do. See the last part of this page.

## How long

Plan 45 minutes for one number. Stop when the time is up. A question nobody could answer is a result and not a failure.

## Before the person arrives

```
python -m permeable new ../first-map --company "The company" --as-of 2027-01-12 --number "The number"
```

Use the real day. `new` leaves one empty note for the number and nothing else.

## If they share documents beforehand

Put them in a folder outside the map, each with a line `Date: 2027-01-05` at its top. Once the map has a few notes, this shows the sentences that name a note and its open question together. It proposes no answer and writes nothing.

```
python -m permeable --map ../first-map find --in ../their-documents
```

## In the room

1. Ask and type. With no team named, the session asks every open question and confirms nothing. Type what the person says, in their words. Press Enter on a question they cannot answer, and it stays open.

   ```
   python -m permeable --map ../first-map session --on 2027-01-12
   ```

2. Read back. Run it again with the person's team named. The session reads each note of that team back, and the person confirms it with their role or disputes it in their own words. You never type a confirmation for them.

   ```
   python -m permeable --map ../first-map session --team "Their team" --on 2027-01-12
   ```

3. Show them the walk and the questions left open, each under the role that can answer it.

   ```
   python -m permeable --map ../first-map walk
   python -m permeable --map ../first-map next
   ```

## The questions, in order

The session asks what is nearest the number first. These are all of them, by layer.

**The number**

- What unit is this number in?
- What is its target?
- Is it better when it goes up or when it goes down?
- Where is this value published?
- How is it counted?
- Who answers for this number?
- Who can change how this number is counted, or its target?

**How it is counted**

- How is it worked out? Write it with those short names.
- Give a short name to each thing that goes in, in the same order.
- Which figures go into this calculation?
- Where is this calculation actually done?
- Which team counts it this way?

**Each figure that goes in**

- Where does this data live?
- Who owns this figure?
- What work makes this figure bigger or smaller?

**Where each figure is kept**

- Who owns this data?
- How does someone get access to it?
- How often is it updated?

**The work that moves a figure**

- Who does this work?
- How is this work measured?
- Where is this work written down?
- How long until a change in this work shows in the figures it moves?
- What is the situation there today?

**The team that does the work**

- Who is the contact and where do you reach them?
- Which AI tools may this team use?
- What skills does this team have?
- What does this team work with?

A piece of work, a data source and a team also carry a state, which is green, amber or red, with one sentence on why.

## What gets written down

- In the map folder, one note for each thing named, with the answers as typed.
- In `Sessions/` of that folder, a record of the session with what was answered, left open, confirmed and disputed. It holds the person's words, so it stays in that folder.
- Nothing in this repository.

## What leaves the room

Counts and a day. This prints one line for each session, with no name, no company and no figure from the map.

```
python -m permeable --map ../first-map counts
```

Paste the line into `sessions.json` in this repository, inside the square brackets. The section "First real session" of the README is built from that file, and the build refuses a line that holds anything but a day and whole numbers.

## What can stop a first session, as the code stands

- **There is no sheet to print beforehand.** `sheet` needs a team that is already in the map, and a new map has none. This page is the sheet for a first session.
- **A new map opens with a warning.** `new` leaves the number without its unit, its target and its direction, so every command says 3 things in the notes could not be read until those three are answered. They are the first questions the session asks.
- **There is no way back.** An answer is written when Enter is pressed. To change one, open the note in an editor after the session.
- **One person types.** The session is a loop of questions at a terminal, and a room can tire of it. Keep to one number.
- **The read back needs the team to exist.** The team is added during the first run, when the person names who does the work. Until then the second command has nobody to read back to.
- **Nothing reads a filled sheet.** Notes taken on paper are typed in by hand afterwards.
