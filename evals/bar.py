"""The bar a drafter has to meet, and the kinds of case it is not asked to be shown on.

The owner's numbers and the owner's list. A coding agent does not change this file.
"""

# The bar. Fixed before any drafter, and not moved by what it judges.
RIGHT = 0.70       # of the questions the documents answer, at least this share is shown with the value of the key
WRONG = 0.05       # drafts shown that do not match the key: at most this share of the answerable questions, and of the drafts shown
ALONE = 0.90       # of the questions the documents do not answer, at least this share gets no candidate at all
# The kinds of case code refuses whatever a drafter does, so no drafter is asked to be shown on them. A fixed list, by
# name, decided by the owner on 30 December 2026 before any drafter existed. It is not worked out from a run: a kind
# goes on it or comes off it by a decision, and the count for each one is still published.
NOT_SHOWN_BY_CODE = ("a table", "a value in a heading", "broken lines")
