# Analytics

Every figure is computed from the stored conversations and messages when the
request is made. Nothing is sampled, cached or hard-coded. Analytics are
visible to the **business owner only** (support agents get 404).

All endpoints live under `/api/v1/businesses/{id}/analytics` and accept:

| Parameter | Meaning | Default |
|---|---|---|
| `start`, `end` | Inclusive local dates (`YYYY-MM-DD`) | last 30 days, ending today |
| `tz` | IANA time zone, e.g. `Asia/Karachi` | `UTC` |

The range may span at most 366 days. Timestamps are stored in UTC; `tz`
decides where day boundaries fall and what "today" means.

| Endpoint | Returns |
|---|---|
| `GET …/overview` | Totals, AI vs human handling, resolution and answer rates, response times |
| `GET …/trends` | Per-day conversations started and messages by sender (zero-filled) |
| `GET …/questions/frequent` | Most common customer questions (`limit`, default 10) |
| `GET …/questions/unanswered` | Questions the knowledge base could not answer (`limit`, default 20) |

## Definitions

* **Conversation**: a conversation with at least one message, counted in the
  range in which it *started*. Conversations nobody wrote in are ignored.
* **Human-handled**: a person was involved. That means any of: an agent wrote a
  message, the customer asked for a person, or a person currently holds the
  conversation. Every other conversation is **AI-handled**.
  A person who takes over and then hands back without writing anything is not
  detected, unless the customer had asked for one.
* **AI resolution rate**: conversations with *no human involvement and no
  unanswered question*, divided by all conversations. The numerator
  (`resolved_by_ai`) and denominator (`conversations`) are returned alongside.
  It is a containment measure: an open conversation the AI answered fully
  counts as resolved by the AI, even if the customer never confirmed.
* **Answer rate**: AI replies grounded in the knowledge base divided by all
  AI replies. Hand-off acknowledgements are not counted.
* **AI response time**: the stored time to produce each AI reply (retrieval
  plus generation), including quick fallback replies. Reported as mean and
  95th percentile (nearest rank). For streamed replies it is the time until the
  full reply is stored, not the time to the first token.
* **Human response time**: seconds from the moment a customer needed a person
  (their first message the AI has not answered, or the hand-off request) to
  the next agent message. Timestamps have one-second resolution.
* **Unanswered question**: the customer message that immediately preceded an
  AI reply flagged as not grounded.
* **Frequent questions**: customer messages grouped by shared keywords
  (Jaccard similarity of meaningful words ≥ 0.6, simple plural folding,
  greetings ignored). This catches rewordings such as "What is your refund
  policy?" and "refund policy please", but **not** paraphrases that share no
  vocabulary. Up to 5,000 of the most recent messages in the range are
  analysed; `truncated: true` is returned when there were more.

## Limits

* Per-day buckets, percentiles and human response times are computed in
  application code over the rows in the range. Measured on about 12,900
  messages (in-memory SQLite) the endpoints answered in 25–137 ms. A tenant
  with millions of messages would need pre-aggregated daily rollups.
* AI reply latency is only recorded from the release that introduced it;
  older replies have no latency and are excluded from the averages.
