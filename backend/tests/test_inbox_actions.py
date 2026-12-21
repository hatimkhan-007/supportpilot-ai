from app.models.conversation import Conversation
from app.models.message import Message
from app.models.user import User
from tests.chat_helpers import chat_url, new_chat, say, token_headers
from tests.conftest import auth_headers
from tests.inbox_helpers import chat_with, conv_id, inbox, listing, patch, reply
from tests.team_helpers import add_agent


def setup_conversation(client, db_session, text="What is your refund policy?"):
    business, slug, _ = new_chat(client)
    created = chat_with(client, slug, text, "Sam")
    return business, slug, created, conv_id(db_session, created)


def detail(client, business, cid, user="alice"):
    return client.get(inbox(business, cid), headers=auth_headers(user)).json()


# ----------------------------------------------------------------------- status


def test_status_can_be_changed(client, db_session):
    business, _, _, cid = setup_conversation(client, db_session)
    for status in ("pending", "resolved", "open"):
        response = patch(client, business, cid, status=status)
        assert response.status_code == 200 and response.json()["status"] == status


def test_invalid_updates_are_rejected(client, db_session):
    business, _, _, cid = setup_conversation(client, db_session)
    assert patch(client, business, cid, status="archived").status_code == 422
    assert patch(client, business, cid, handler="human").status_code == 422  # unknown field
    assert detail(client, business, cid)["status"] == "open"


def test_resolving_returns_the_conversation_to_the_ai(client, db_session):
    business, _, _, cid = setup_conversation(client, db_session)
    client.post(inbox(business, f"{cid}/handoff"), headers=auth_headers())
    assert detail(client, business, cid)["handler"] == "human"
    resolved = patch(client, business, cid, status="resolved").json()
    assert (resolved["status"], resolved["handler"]) == ("resolved", "ai")


def test_a_customer_message_reopens_a_resolved_conversation(client, db_session):
    business, _, created, cid = setup_conversation(client, db_session)
    patch(client, business, cid, status="resolved")
    say(client, created, "One more refund question")
    assert detail(client, business, cid)["status"] == "open"


def test_unanswered_questions_become_pending(client, db_session):
    business, _, _, cid = setup_conversation(client, db_session, "Do you offer zebra grooming?")
    summary = detail(client, business, cid)
    assert (summary["status"], summary["needs_attention"]) == ("pending", True)


# --------------------------------------------------------------------- assignment


def test_assign_to_owner_agent_and_unassign(client, db_session):
    business, _, _, cid = setup_conversation(client, db_session)
    add_agent(client, business, "agnes")
    options = {o["name"]: o["id"] for o in client.get(inbox(business, "assignees"), headers=auth_headers()).json()}

    assigned = patch(client, business, cid, assigned_to_id=options["Agnes"]).json()
    assert assigned["assigned_to"] == {"id": options["Agnes"], "name": "Agnes", "role": "agent"}
    assert patch(client, business, cid, assigned_to_id=options["Alice"]).json()["assigned_to"]["role"] == "owner"
    assert patch(client, business, cid, assigned_to_id=None).json()["assigned_to"] is None


def test_omitting_assigned_to_id_leaves_it_unchanged(client, db_session):
    business, _, _, cid = setup_conversation(client, db_session)
    owner_id = client.get(inbox(business, "assignees"), headers=auth_headers()).json()[0]["id"]
    patch(client, business, cid, assigned_to_id=owner_id)
    assert patch(client, business, cid, status="pending").json()["assigned_to"]["id"] == owner_id


def test_cannot_assign_to_people_outside_the_business(client, db_session):
    business, _, _, cid = setup_conversation(client, db_session)
    client.get("/api/v1/auth/me", headers=auth_headers("stranger"))
    stranger = db_session.query(User).filter_by(email="stranger@example.com").one()
    for bad in (stranger.id, "no-such-user"):
        assert patch(client, business, cid, assigned_to_id=bad).status_code == 422
    assert detail(client, business, cid)["assigned_to"] is None


def test_cannot_assign_to_an_agent_of_a_different_business(client, db_session):
    business, _, _, cid = setup_conversation(client, db_session)
    other, _, _ = new_chat(client, name="Other")
    add_agent(client, other, "olga")
    options = client.get(inbox(other, "assignees"), headers=auth_headers()).json()
    olga = next(o["id"] for o in options if o["name"] == "Olga")
    assert patch(client, business, cid, assigned_to_id=olga).status_code == 422


def test_filter_by_assignee(client, db_session):
    business, slug, _ = new_chat(client)
    add_agent(client, business, "agnes")
    mine = chat_with(client, slug, "refund policy", "Mine")
    other = chat_with(client, slug, "refund policy", "Theirs")
    chat_with(client, slug, "refund policy", "Nobody")
    ids = {o["name"]: o["id"] for o in client.get(inbox(business, "assignees"), headers=auth_headers()).json()}
    patch(client, business, conv_id(db_session, mine), assigned_to_id=ids["Alice"])
    patch(client, business, conv_id(db_session, other), assigned_to_id=ids["Agnes"])
    names = lambda **p: sorted(i["customer_name"] for i in listing(client, business, **p)["items"])  # noqa: E731
    assert names(assigned="me") == ["Mine"]
    assert names(assigned="unassigned") == ["Nobody"]
    assert names(assigned=ids["Agnes"]) == ["Theirs"]
    assert sorted(i["customer_name"] for i in listing(client, business, "agnes", assigned="me")["items"]) == ["Theirs"]


# ------------------------------------------------------------------------ replies


def test_agent_reply_is_stored_attributed_and_takes_over(client, db_session, ai_services):
    business, _, created, cid = setup_conversation(client, db_session)
    response = reply(client, business, cid, "  Hi Sam, I can help with that.  ")
    assert response.status_code == 201
    body = response.json()
    assert (body["role"], body["content"], body["author_name"]) == ("agent", "Hi Sam, I can help with that.", "Alice")

    summary = detail(client, business, cid)
    assert summary["handler"] == "human" and summary["assigned_to"]["name"] == "Alice"
    assert summary["messages"][-1]["author_name"] == "Alice"
    stored = db_session.query(Message).filter_by(role="agent").one()
    conversation = db_session.get(Conversation, cid)
    assert stored.author_id is not None
    assert (stored.conversation_id, stored.business_id) == (cid, conversation.business_id)


def test_reply_reopens_pending_and_resolved_conversations(client, db_session):
    business, _, _, cid = setup_conversation(client, db_session, "Do you offer zebra grooming?")
    assert detail(client, business, cid)["status"] == "pending"
    reply(client, business, cid, "On it")
    assert detail(client, business, cid)["status"] == "open"
    patch(client, business, cid, status="resolved")
    reply(client, business, cid, "Following up")
    assert detail(client, business, cid)["status"] == "open"


def test_reply_does_not_steal_an_existing_assignment(client, db_session):
    business, _, _, cid = setup_conversation(client, db_session)
    add_agent(client, business, "agnes")
    agnes = next(o["id"] for o in client.get(inbox(business, "assignees"), headers=auth_headers()).json() if o["name"] == "Agnes")
    patch(client, business, cid, assigned_to_id=agnes)
    reply(client, business, cid, "Owner chiming in")
    assert detail(client, business, cid)["assigned_to"]["name"] == "Agnes"


def test_reply_validation(client, db_session):
    business, _, _, cid = setup_conversation(client, db_session)
    for bad in ("", "   ", "x" * 4001):
        assert reply(client, business, cid, bad).status_code == 422
    assert len(detail(client, business, cid)["messages"]) == 2


def test_customer_sees_the_agent_reply_and_the_ai_stays_silent(client, db_session, ai_services):
    business, _, created, cid = setup_conversation(client, db_session)
    first_ids = [m["id"] for m in client.get(chat_url(f"conversations/{created['conversation_id']}"), headers=token_headers(created)).json()["messages"]]
    reply(client, business, cid, "A person here, how can I help?")
    calls_before = len(ai_services.llm.calls)

    # Customer polls for anything newer than what they already have.
    polled = client.get(
        chat_url(f"conversations/{created['conversation_id']}"),
        params={"after_id": max(first_ids)},
        headers=token_headers(created),
    ).json()
    assert [(m["role"], m["content"]) for m in polled["messages"]] == [("agent", "A person here, how can I help?")]
    assert polled["handler"] == "human"

    answer = say(client, created, "Thanks, what is your refund policy?").json()
    assert answer["ai_message"] is None
    assert len(ai_services.llm.calls) == calls_before


# --------------------------------------------------------------- handoff / release


def test_take_over_and_release(client, db_session, ai_services):
    business, _, created, cid = setup_conversation(client, db_session)
    taken = client.post(inbox(business, f"{cid}/handoff"), headers=auth_headers()).json()
    assert (taken["handler"], taken["assigned_to"]["name"]) == ("human", "Alice")
    assert say(client, created, "refund policy again").json()["ai_message"] is None

    released = client.post(inbox(business, f"{cid}/release"), headers=auth_headers()).json()
    assert released["handler"] == "ai"
    assert say(client, created, "refund policy once more").json()["ai_message"] is not None


def test_awaiting_human_flag_follows_who_spoke_last(client, db_session):
    business, _, created, cid = setup_conversation(client, db_session)
    client.post(inbox(business, f"{cid}/handoff"), headers=auth_headers())
    assert detail(client, business, cid)["awaiting_human"] is False  # the AI answered last
    say(client, created, "Are you there?")
    assert detail(client, business, cid)["awaiting_human"] is True
    assert listing(client, business)["items"][0]["needs_attention"] is True
    reply(client, business, cid, "Yes, here")
    assert detail(client, business, cid)["awaiting_human"] is False


# ---------------------------------------------------------- customer asks for human


def test_customer_can_request_a_human(client, db_session, ai_services):
    business, _, created, cid = setup_conversation(client, db_session)
    url = chat_url(f"conversations/{created['conversation_id']}/handoff")
    response = client.post(url, headers=token_headers(created))
    assert response.status_code == 200
    body = response.json()
    assert (body["handler"], body["status"]) == ("human", "pending")
    assert "support team" in body["message"]["content"]

    summary = detail(client, business, cid)
    assert (summary["handler"], summary["status"], summary["needs_attention"]) == ("human", "pending", True)
    assert summary["handoff_requested_at"] is not None
    assert say(client, created, "hello?").json()["ai_message"] is None


def test_requesting_a_human_twice_does_not_duplicate_the_acknowledgement(client, db_session):
    business, _, created, cid = setup_conversation(client, db_session)
    url = chat_url(f"conversations/{created['conversation_id']}/handoff")
    client.post(url, headers=token_headers(created))
    second = client.post(url, headers=token_headers(created)).json()
    assert second["message"] is None
    assert db_session.query(Message).filter(Message.content.like("I've passed your conversation%")).count() == 1


def test_handoff_request_requires_the_conversation_token(client, db_session):
    _, _, created, _ = setup_conversation(client, db_session)
    url = chat_url(f"conversations/{created['conversation_id']}/handoff")
    assert client.post(url).status_code == 401
    assert client.post(url, headers={"X-Conversation-Token": "wrong"}).status_code == 404


# ----------------------------------------------------------- removing team members


def test_removing_an_agent_unassigns_their_conversations(client, db_session):
    business, _, _, cid = setup_conversation(client, db_session)
    member = add_agent(client, business, "agnes")
    agnes = next(o["id"] for o in client.get(inbox(business, "assignees"), headers=auth_headers()).json() if o["name"] == "Agnes")
    patch(client, business, cid, assigned_to_id=agnes)
    reply(client, business, cid, "Agnes here", user="agnes")
    client.delete(f"/api/v1/businesses/{business}/team/{member}", headers=auth_headers())
    summary = detail(client, business, cid)
    assert summary["assigned_to"] is None
    assert summary["messages"][-1]["content"] == "Agnes here"  # history is preserved
