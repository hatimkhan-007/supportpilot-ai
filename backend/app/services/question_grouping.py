"""Group similar customer questions by shared keywords.

This is deliberately simple and deterministic (no model or network calls):
questions are reduced to their meaningful words and merged when those word
sets overlap enough (Jaccard similarity). It catches rewordings such as
"What is your refund policy?" / "refund policy please" but not paraphrases
that share no vocabulary.
"""

import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime

DEFAULT_THRESHOLD = 0.6

_STOPWORDS = frozenset(
    """a an the is are was were be been am do does did done have has had i you we it my your our
    to of for in on at and or but with about this that these those me us them they he she can could
    would should will shall may might please pls hi hello hey thanks thank ok okay yes no not just
    what how when where who why which there here any some tell know want need get got let""".split()
)
_WORD = re.compile(r"[a-z0-9]+")


def keywords(text: str) -> frozenset[str]:
    """Meaningful, lightly normalised words of ``text`` (simple plurals folded)."""
    words = []
    for word in _WORD.findall(text.lower()):
        if word in _STOPWORDS or len(word) < 2:
            continue
        if len(word) > 4 and word.endswith("ies"):
            word = word[:-3] + "y"  # policies -> policy
        elif len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
            word = word[:-1]  # refunds -> refund
        words.append(word)
    return frozenset(words)


def similarity(a: frozenset[str], b: frozenset[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


@dataclass(frozen=True)
class Question:
    text: str
    asked_at: datetime
    conversation_id: int


@dataclass
class QuestionGroup:
    question: str  # the most common wording in the group
    count: int
    last_asked_at: datetime
    conversation_id: int  # a conversation where it was last asked
    variants: int = 1  # distinct wordings merged into the group
    _signature: frozenset[str] = field(default_factory=frozenset, repr=False)


def group_questions(questions: list[Question], threshold: float = DEFAULT_THRESHOLD) -> list[QuestionGroup]:
    """Group ``questions``; most frequent group first. Content-free messages
    (greetings, thanks, single letters) are ignored."""
    by_wording: dict[str, list[Question]] = {}
    for q in questions:
        key = " ".join(_WORD.findall(q.text.lower()))
        if keywords(q.text):
            by_wording.setdefault(key, []).append(q)

    # Most common wordings first so they become group representatives.
    wordings = sorted(
        by_wording.values(),
        key=lambda qs: (-len(qs), -max(q.asked_at.timestamp() for q in qs), qs[0].text.lower()),
    )

    groups: list[QuestionGroup] = []
    for same_wording in wordings:
        latest = max(same_wording, key=lambda q: q.asked_at)
        counts = Counter(q.text.strip() for q in same_wording)
        signature = keywords(latest.text)
        target = next((g for g in groups if similarity(g._signature, signature) >= threshold), None)
        if target is None:
            groups.append(
                QuestionGroup(
                    question=counts.most_common(1)[0][0],
                    count=len(same_wording),
                    last_asked_at=latest.asked_at,
                    conversation_id=latest.conversation_id,
                    _signature=signature,
                )
            )
        else:
            target.count += len(same_wording)
            target.variants += 1
            if latest.asked_at > target.last_asked_at:
                target.last_asked_at = latest.asked_at
                target.conversation_id = latest.conversation_id

    return sorted(groups, key=lambda g: (-g.count, -g.last_asked_at.timestamp(), g.question.lower()))
