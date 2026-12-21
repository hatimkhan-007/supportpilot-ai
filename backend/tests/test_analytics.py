import pytest

from tests.analytics_helpers import agent, ai, at, customer, seed
from tests.chat_helpers import new_chat, say, start, chat_url, token_headers
from tests.conftest import auth_headers
from tests.inbox_helpers import conv_id, inbox, patch, reply
from tests.team_helpers import add_agent
from tests.test_knowledge_bases import make_business

RANGE = {"start": "2026-11-01", "end": "2026-11-03"}


def get(client, business, path, user="alice", **params):
    response = client.get(
        f"/api/v1/businesses/{business}/analytics/{path}", params=params, headers=auth_headers(user)
    )
    return response


@pytest.fixture()
def world(client, db_session):
    """Five conversations inside Nov 1-3 (UTC), plus noise that must be excluded.

    A  Nov 1 10:00  answered by the AI                          open
    B  Nov 1 23:30  AI could not answer                         pending
    C  Nov 2 09:00  answered, then customer asked for a human,
                    agent replied 301 s after asking            pending, human
    D  Nov 2 15:00  answered, follow-up, agent replied 60 s     open, human
    E  Nov 3 08:00  answered by the AI                          resolved
    """
    business = make_business(client, "alice", "Acme")
    seed(db_session, business, at(1, 10), [
        customer("What is your refund policy?", 0), ai("30 days [1]", 2, latency=800)])
    seed(db_session, business, at(1, 23, 30), [
        customer("Do you ship to Mars?", 0), ai("Sorry, I don't know", 1, grounded=False, latency=300)], status="pending")
    seed(db_session, business, at(2, 9), [
        customer("Refund policy please", 0), ai("30 days [1]", 3, latency=1200),
        customer("talk to a human", 60), ai("Passing you to the team", 61, grounded=None),
        agent("Hi, how can I help?", 361)], status="pending", handler="human", handoff=True)
    seed(db_session, business, at(2, 15), [
        customer("How long does shipping take?", 0), ai("3 to 5 days [1]", 2, latency=500),
        customer("Where is my order", 30), agent("Let me check", 90)], handler="human")
    seed(db_session, business, at(3, 8), [
        customer("refund policy?", 0), ai("30 days [1]", 2, latency=1000)], status="resolved")

    # Noise: a conversation nobody wrote in, one outside the range, and another tenant's data.
    seed(db_session, business, at(2, 12), [])
    seed(db_session, business, at(10, 12, month=10), [
        customer("Old question about refunds", 0), ai("old", 1, latency=99999)])
    other = make_business(client, "bob", "Other")
    seed(db_session, other, at(2, 10), [
        customer("Bob's private question", 0), ai("nope", 1, grounded=False, latency=77777)])
    return business


# ------------------------------------------------------------------------ overview


def test_overview_numbers(client, world):
    body = get(client, world, "overview", **RANGE).json()
    assert body["range"] == {"start": "2026-11-01", "end": "2026-11-03", "timezone": "UTC"}
    assert body["conversations"] == {
        "total": 5, "ai_handled": 3, "human_handled": 2, "open": 2, "pending": 2, "resolved": 1,
    }
    # customer: A1 B1 C2 D2 E1 = 7 | ai: A1 B1 C2 D1 E1 = 6 | agent: C1 D1 = 2
    assert body["messages"] == {"total": 15, "customer": 7, "ai": 6, "agent": 2}
    # AI-resolved = A and E (B had an unanswered question; C and D involved a person): 2 of 5
    assert body["ai"]["resolved_by_ai"] == 2 and body["ai"]["conversations"] == 5
    assert body["ai"]["resolution_rate"] == 0.4
    # Grounded replies A, C, D, E = 4; ungrounded B = 1; the hand-off acknowledgement is neither.
    assert (body["ai"]["answered"], body["ai"]["unanswered"], body["ai"]["answer_rate"]) == (4, 1, 0.8)


def test_response_times(client, world):
    times = get(client, world, "overview", **RANGE).json()["response_times"]
    # latencies 800, 300, 1200, 500, 1000 -> mean 760, nearest-rank p95 = 1200
    assert (times["ai_avg_ms"], times["ai_p95_ms"], times["ai_samples"]) == (760.0, 1200.0, 5)
    # C: asked for a human at +60 s, agent at +361 s = 301 s. D: customer at +30 s, agent at +90 s = 60 s.
    assert (times["human_avg_seconds"], times["human_samples"]) == (180.5, 2)


def test_other_tenants_and_out_of_range_data_are_excluded(client, world):
    body = get(client, world, "overview", **RANGE).json()
    assert body["response_times"]["ai_p95_ms"] != 99999 and body["response_times"]["ai_p95_ms"] != 77777
    bob = client.get(
        f"/api/v1/businesses/{2}/analytics/overview", params=RANGE, headers=auth_headers("bob")
    ).json()
    assert bob["conversations"]["total"] == 1 and bob["ai"]["unanswered"] == 1


def test_range_changes_the_numbers(client, world):
    one_day = get(client, world, "overview", start="2026-11-02", end="2026-11-02").json()
    assert one_day["conversations"]["total"] == 2  # C and D (the empty conversation never counts)
    assert one_day["messages"]["total"] == 9  # C: 5, D: 4
    assert one_day["response_times"]["human_samples"] == 2
    nothing = get(client, world, "overview", start="2026-12-01", end="2026-12-05").json()
    assert nothing["conversations"]["total"] == 0 and nothing["messages"]["total"] == 0


def test_empty_business_reports_zeros_and_null_rates(client):
    business = make_business(client)
    body = get(client, business, "overview").json()
    assert body["conversations"]["total"] == 0 and body["messages"]["total"] == 0
    assert body["ai"]["resolution_rate"] is None and body["ai"]["answer_rate"] is None
    assert body["response_times"] == {
        "ai_avg_ms": None, "ai_p95_ms": None, "ai_samples": 0, "human_avg_seconds": None, "human_samples": 0,
    }


# -------------------------------------------------------------------------- trends


def test_daily_trends_are_zero_filled_and_bucketed(client, world):
    days = get(client, world, "trends", **RANGE).json()["days"]
    assert [(d["date"], d["conversations_started"], d["customer_messages"], d["ai_messages"], d["agent_messages"]) for d in days] == [
        ("2026-11-01", 2, 2, 2, 0),
        ("2026-11-02", 2, 4, 3, 2),
        ("2026-11-03", 1, 1, 1, 0),
    ]
    wider = get(client, world, "trends", start="2026-10-30", end="2026-11-04").json()["days"]
    assert [d["date"] for d in wider][0] == "2026-10-30" and wider[-1]["conversations_started"] == 0


def test_trends_use_the_viewers_time_zone(client, world):
    # Karachi is UTC+5: B (23:30 UTC on Nov 1) happens on Nov 2 locally.
    days = get(client, world, "trends", tz="Asia/Karachi", **RANGE).json()
    assert days["range"]["timezone"] == "Asia/Karachi"
    assert [d["conversations_started"] for d in days["days"]] == [1, 3, 1]
    totals = get(client, world, "overview", tz="Asia/Karachi", **RANGE).json()
    assert totals["conversations"]["total"] == 5


def test_default_range_is_the_last_30_days(client):
    business = make_business(client)
    body = get(client, business, "trends").json()
    assert len(body["days"]) == 30 and all(d["conversations_started"] == 0 for d in body["days"])


# ------------------------------------------------------------------------ questions


def test_frequent_questions_group_rewordings(client, world):
    body = get(client, world, "questions/frequent", **RANGE).json()
    top = body["items"][0]
    assert (top["count"], top["variants"]) == (3, 3)  # A, C and E word the refund question differently
    assert "refund" in top["question"].lower()
    assert body["total"] == 7 and body["truncated"] is False
    assert [i["count"] for i in body["items"]] == [3, 1, 1, 1, 1]
    assert [i["question"] for i in body["items"][1:]] == [
        "Where is my order", "How long does shipping take?", "talk to a human", "Do you ship to Mars?",
    ]
    assert len(get(client, world, "questions/frequent", limit=2, **RANGE).json()["items"]) == 2


def test_unanswered_questions_are_the_ones_the_ai_could_not_answer(client, world):
    body = get(client, world, "questions/unanswered", **RANGE).json()
    assert body["total"] == 1
    assert [(i["question"], i["count"]) for i in body["items"]] == [("Do you ship to Mars?", 1)]
    assert "Bob" not in str(body)


def test_unanswered_question_is_matched_to_the_right_customer_message(client, db_session, world):
    # Unanswered question LAST in one conversation, FIRST in another: a lookup that
    # simply takes the conversation's latest customer message would get one wrong.
    seed(db_session, world, at(3, 12), [
        customer("first question about shipping", 0), ai("answer", 1, latency=1),
        customer("second question about warranty", 10), ai("no idea", 11, grounded=False, latency=1)])
    seed(db_session, world, at(3, 13), [
        customer("first question about invoices", 0), ai("no idea", 1, grounded=False, latency=1),
        customer("second question about delivery", 10), ai("answer", 11, latency=1)])
    body = get(client, world, "questions/unanswered", **RANGE).json()
    assert sorted(i["question"] for i in body["items"]) == [
        "Do you ship to Mars?", "first question about invoices", "second question about warranty",
    ]
    assert body["total"] == 3


# ------------------------------------------------------------------ validation


@pytest.mark.parametrize(
    "path,params",
    [
        ("overview", {"tz": "Mars/Olympus"}),
        ("overview", {"start": "2026-11-05", "end": "2026-11-01"}),
        ("overview", {"start": "2024-01-01", "end": "2026-11-01"}),
        ("overview", {"start": "not-a-date"}),
        ("trends", {"tz": "x" * 65}),
        ("questions/frequent", {"limit": 0}),
        ("questions/unanswered", {"limit": 51}),
    ],
)
def test_invalid_parameters_are_rejected(client, world, path, params):
    assert get(client, world, path, **params).status_code == 422


# ------------------------------------------------------------------ permissions


@pytest.mark.parametrize("path", ["overview", "trends", "questions/frequent", "questions/unanswered"])
def test_analytics_is_owner_only(client, world, path):
    add_agent(client, world, "agnes")
    assert get(client, world, path, user="agnes").status_code == 404  # agents don't see business analytics
    assert get(client, world, path, user="bob").status_code == 404
    assert get(client, world, path, user="stranger").status_code == 404
    assert client.get(f"/api/v1/businesses/{world}/analytics/{path}").status_code in (401, 403)
    assert get(client, world, path).status_code == 200


# -------------------------------------------------- end to end with real chat flows


def test_analytics_reflect_real_chat_activity(client, db_session, ai_services):
    business, slug, _ = new_chat(client)
    ai_services.llm._reply = "Refunds are accepted within 30 days [1]."

    answered = start(client, slug).json()
    say(client, answered, "What is your refund policy?")

    unanswered = start(client, slug).json()
    say(client, unanswered, "Do you offer zebra grooming?")

    handoff = start(client, slug).json()
    say(client, handoff, "refund policy")
    client.post(chat_url(f"conversations/{handoff['conversation_id']}/handoff"), headers=token_headers(handoff))
    reply(client, business, conv_id(db_session, handoff), "A person here, how can I help?")

    overview = get(client, business, "overview").json()
    assert overview["conversations"]["total"] == 3
    assert overview["conversations"]["human_handled"] == 1 and overview["conversations"]["ai_handled"] == 2
    assert overview["ai"]["unanswered"] == 1 and overview["ai"]["answered"] == 2
    assert overview["ai"]["resolved_by_ai"] == 1  # only the cleanly answered conversation
    assert overview["messages"]["agent"] == 1
    assert overview["response_times"]["ai_samples"] == 3 and overview["response_times"]["ai_avg_ms"] >= 0
    assert overview["response_times"]["human_samples"] == 1

    unanswered_list = get(client, business, "questions/unanswered").json()
    assert [i["question"] for i in unanswered_list["items"]] == ["Do you offer zebra grooming?"]
    today = get(client, business, "trends").json()["days"][-1]
    assert (today["conversations_started"], today["agent_messages"]) == (3, 1)


def test_every_form_of_human_involvement_counts_as_human_handled(client, db_session):
    business = make_business(client)
    base = at(2, 9)
    # 1. The customer asked for a person, then it was resolved (handler reset to AI) with no reply.
    seed(db_session, business, base, [customer("refund policy", 0), ai("Passing you on", 1, grounded=None)],
         status="resolved", handler="ai", handoff=True)
    # 2. An agent took the conversation over but has not written anything yet.
    seed(db_session, business, at(2, 10), [customer("refund policy", 0), ai("30 days [1]", 1, latency=5)], handler="human")
    # 3. An agent replied and then handed it back to the AI.
    seed(db_session, business, at(2, 11), [customer("refund policy", 0), agent("Handled it", 5)], handler="ai")
    # 4. Purely AI.
    seed(db_session, business, at(2, 12), [customer("refund policy", 0), ai("30 days [1]", 1, latency=5)])

    body = get(client, business, "overview", **RANGE).json()
    assert body["conversations"]["human_handled"] == 3 and body["conversations"]["ai_handled"] == 1
    assert body["ai"]["resolved_by_ai"] == 1 and body["ai"]["resolution_rate"] == 0.25
