from datetime import datetime, timedelta, timezone

from app.services.question_grouping import Question, group_questions, keywords, similarity

T0 = datetime(2026, 11, 1, tzinfo=timezone.utc)


def qs(*texts):
    return [Question(t, T0 + timedelta(minutes=i), i + 1) for i, t in enumerate(texts)]


def test_keywords_drop_stopwords_and_plurals():
    assert keywords("What is your Refund Policy?") == {"refund", "policy"}
    assert keywords("refunds policies") == {"refund", "policy"}
    assert keywords("address glass") == {"address", "glass"}  # "ss" endings are not plurals
    assert keywords("hi, thanks!") == frozenset()


def test_similarity():
    assert similarity(frozenset({"a", "b"}), frozenset({"a", "b"})) == 1.0
    assert similarity(frozenset({"a", "b"}), frozenset({"a", "c"})) == 1 / 3
    assert similarity(frozenset(), frozenset({"a"})) == 0.0


def test_rewordings_are_grouped_and_counted():
    groups = group_questions(qs(
        "What is your refund policy?",
        "refund policy please",
        "Refund policy?",
        "How do I reset my password?",
    ))
    assert [(g.question, g.count) for g in groups] == [
        ("Refund policy?", 3),  # ties between wordings go to the most recent one
        ("How do I reset my password?", 1),
    ]
    assert groups[0].variants == 3 and groups[1].variants == 1


def test_unrelated_questions_stay_separate():
    groups = group_questions(qs("refund policy", "shipping delivery time", "opening hours"))
    assert sorted(g.count for g in groups) == [1, 1, 1]


def test_greetings_and_noise_are_ignored():
    assert group_questions(qs("hi", "hello!!", "thanks", "ok", "?")) == []


def test_representative_is_the_most_common_exact_wording():
    groups = group_questions(qs("refund policy", "Refund Policy?", "refund policy", "refund policy"))
    assert groups[0].question == "refund policy" and groups[0].count == 4


def test_tracks_latest_occurrence():
    groups = group_questions(qs("refund policy", "shipping time", "refund policy please"))
    refund = next(g for g in groups if "refund" in g.question)
    assert refund.last_asked_at == T0 + timedelta(minutes=2) and refund.conversation_id == 3


def test_ordering_is_by_count_then_recency_and_deterministic():
    questions = qs("alpha topic", "beta topic here", "gamma subject", "gamma subject")
    first = group_questions(questions)
    assert first[0].question == "gamma subject"
    assert [g.question for g in first] == [g.question for g in group_questions(list(reversed(questions)))]


def test_threshold_controls_merging():
    pair = qs("refund policy details", "refund policy")
    assert len(group_questions(pair, threshold=0.6)) == 1  # 2/3 overlap
    assert len(group_questions(pair, threshold=0.9)) == 2
