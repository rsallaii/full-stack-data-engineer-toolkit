# Customer Journey Measurement

Status: draft

## The setting: a SaaS business

A SaaS business sells a subscription. Customers find the
product through search and content, through email campaigns,
and through prompts inside the product itself. They sign up,
often try before they pay, subscribe, and then renew, upgrade,
or cancel over time. Revenue is recurring, and some of it
comes back out as refunds and cancellations. Growth money is
spent across all of those channels at once, by different
teams, and every channel can point to its own numbers showing
it works.

## The business question

Leadership's question is an allocation question: how should
budget and effort be divided across channels, and within each
channel across campaigns, so growth money earns net revenue
that stays? The answer is a portfolio, not a winning channel:
every channel keeps a share, and the shares move as evidence
moves.

No single method answers that alone, and a chief marketing
officer with a statistics background would not ask one to:

- **Marketing mix modeling** works top down: aggregate spend
  and outcomes over time, estimating each channel's total
  contribution, where it saturates, and the effects no journey
  can see, like a billboard or the season. It is the
  cross-channel allocation tool, typically run quarterly.
- **Attribution**, this pipeline, works bottom up: journey by
  journey, rebuilt daily, at campaign level. It shows which
  journeys precede revenue and where they leak. It guides
  decisions inside channels, and gives the mix model something
  concrete to be checked against.
- **Experiments and holdouts** answer the causal question both
  methods approximate: what actually happens to revenue when a
  channel is turned up or off. Their readouts land in weeks,
  and calibrate the other two.

So this pipeline's promise is narrower, and more defensible
for it: per campaign, per day, revenue credited by a
written rule, reconciling to 100% with an honest unattributed
share. Allocation decisions combine that with the mix model
and experiment readouts. Attribution sold on its own as the
allocation answer is oversold.

Walking backwards from the question is what designs this
pipeline:

- For its part in answering it, this pipeline must produce
  revenue credited per campaign per day, in numbers that
  reconcile with finance.
- That needs each purchase connected to the touchpoints that
  came before it: a customer journey, ending in an outcome.
- That needs touchpoints and purchases recorded as events,
  joined by a shared identity, inside a stated time window.
- That needs a written rule for how credit is assigned when a
  journey has several touchpoints: the attribution model.
- And it needs honesty about the journeys that cannot be
  reconstructed, so unattributed revenue is reported rather
  than forced onto a channel, and the totals add up to 100%.

Attribution is the defined rule that does the connecting.
Revenue arrives as its own events: a purchase, a subscription
payment, a renewal. The work that caused it happened earlier
and somewhere else: a campaign, an email, an in-app prompt, a
web visit. Attribution connects the two, so a team can say
which work a given amount of revenue belongs to, with the
rule written down and applied the same way every time.

## What this pipeline promises

Four promises, stated in business terms. The rest of this
document, and the spec and evals behind it, exist to keep
them.

- **Every dollar is accounted for.** Each day's purchase
  revenue is either credited to a campaign or reported as
  unattributed. Credited plus unattributed always equals
  100% of purchase revenue, reconciled with finance.
- **No invented journeys.** When the touchpoints cannot be
  seen, the revenue is unattributed, never forced onto a
  probable campaign. An honest gap in the numbers is worth
  more than a confident wrong answer.
- **The rule is written, and named on every figure.** Credit
  follows the stated model, last touch, and every output row
  names the model that produced it, so any number can be
  challenged and reproduced.
- **Numbers do not change silently.** A model change applies
  from the day it is adopted. Restating history under a new
  model is a separate, declared rebuild, never a quiet edit.

## How a journey is represented

Three primitives, and everything else is derived. A
**touchpoint** is one recorded contact: identity key,
timestamp, channel, campaign, interaction type. An
**outcome** is one recorded result with a value; in this
pipeline the outcome is a purchase, valued at its purchase
amount. Refunds are excluded from the outcome by decision;
see Money rules. A **customer journey** is stored as a table:
one row per outcome, carrying that outcome's preceding
touchpoints inside the lookback window as an ordered list.
Attribution reads this table and nothing else. Touchpoints
that never lead to an outcome have no journey row; they stay
in the touchpoints table, and they are what leakage questions
are asked of.

The record is incomplete, and that is a property of the
world, not a defect of the pipeline. We only ever see the
touchpoints our own systems record. A customer might hear
about the product from a friend, see it on a billboard, hear
it mentioned on a podcast, or research it on a work laptop
and buy on a phone where the identity never connects. Some
customers buy with no recorded touchpoint at all: real
revenue, and no journey we can honestly reconstruct.

That is why the unattributed category is permanent rather
than a data problem to be eliminated. Every outcome is either
credited to a touchpoint or lands in unattributed, so credited
revenue plus unattributed revenue always equals total
purchase revenue: the books reconcile to 100%. A shrinking unattributed
share can mean better instrumentation. An unattributed share
of zero would mean the model is inventing journeys.

The showcase considers three channels, with one assumption
each:

- **Email**: a touchpoint counts on click. Sends and opens are
  recorded (they feed the email metrics pipeline) but earn no
  credit; opens in particular are unreliable, because privacy
  features prefetch them.
- **Organic web**: a touchpoint is a session that arrives from
  organic search. A session that arrives from an email or
  campaign link belongs to that channel, not to web: the click
  and the visit it causes are one action, counted once. Without
  this rule web wins last touch almost every time, because
  nearly every credited action ends on the website.
- **In-app**: a touchpoint counts on interaction with a prompt
  inside the product. Impressions are recorded but earn no
  credit, so sheer prompt volume cannot farm attribution.

One journey shows the whole mechanics:

| When | Event | Channel |
|---|---|---|
| Jan 8 | Email clicked, January Newsletter | Email |
| Jan 9 | Session from organic search, pricing page | Organic web |
| Jan 9 | In-app upgrade prompt clicked | In-app |
| Jan 10 | Purchase, 120 | Outcome |

Last touch credits the in-app prompt with the full 120, and
the campaign totals for in-app read 120 while the other
channels read 0. One journey exercises the model, the window
and the identity join.

## The flow

```text
Revenue events + touchpoints > user journeys > model applied > attributed revenue
```

| Stage | What happens | Use case |
|---|---|---|
| Events arrive | Revenue events and touchpoints land continuously and are stored as received | data-ingestion / streaming-event-ingestion |
| Raw tables | One row per event, kept exactly as received | infra-and-storage / raw-storage |
| Clean events | Invalid events set aside with a reason; duplicates removed by transaction id and touchpoint id | data-transform / validation-and-cleansing, deduplication |
| User journeys | Each revenue event is matched to the same person's touchpoints inside the lookback window and stored as one row: the outcome plus its touchpoints in time order | data-transform / denormalization |
| Model applied | The attribution model reads the journey table and assigns each outcome's amount to one touchpoint, a split across several, or the unattributed bucket | data-transform / attribution |
| Totals | Credited amounts aggregated per campaign per day | data-transform / aggregation |
| Access | Each table readable by the teams that need it | permissions / table-access |
| Published | Campaign totals table available to reporting | data-export / publish-to-reporting |

## The tables

**Revenue events**: transaction_id, identity key (the person),
amount, currency, event timestamp.

**Touchpoints**: touchpoint_id, identity key, channel,
campaign_id, event timestamp.

**User journeys**: one row per outcome: transaction_id,
identity key, amount, currency, outcome timestamp, and the
outcome's preceding touchpoints inside the window as an
ordered list (each with touchpoint_id, channel, campaign_id,
timestamp), plus the touchpoint count. An outcome with no
preceding touchpoint has an empty list. This is the table
attribution is done from.

**Attributed revenue**: one row per revenue event per credited
touchpoint: transaction_id, touchpoint_id, campaign_id,
credited amount, the model that produced it, the day. A revenue
event with no matching touchpoint produces one row with the
touchpoint empty and the full amount in the unattributed
bucket. The credited amounts for one transaction always sum
to that transaction's amount.

**Campaign totals**, the published table: one row per campaign
per day per currency with the revenue credited to that
campaign. Credited plus unattributed equals total purchase
revenue for the day.

## Decisions worth naming

- **Attribution model: last touch is the default.** The most
  recent touchpoint inside the window earns the credit, because
  campaign reporting is usually read as "what was in front of
  the person just before they bought". First touch and equal
  split across the window are configuration options in the
  attribution use case, and every output row names the model
  that produced it, so two models can be compared on the same
  data instead of argued about.
- **Showcase: last touch only.** The worked example and the
  headline totals use one model, last touch, and one metric,
  purchase revenue. One model keeps the example simple, and
  every figure in it can be checked by hand against the sample
  data.
- **Lookback window: 3 days.** A touchpoint older than 3 days
  before the purchase earns nothing. The showcase business
  sells on fast, campaign driven decisions: the email lands,
  the person looks, the purchase follows within days, so the
  window matches that consideration cycle. A longer window
  would credit stale touches that did nothing, and this
  business would rather report an honest unattributed than a
  generous fiction. The window is configuration, set from
  each business's own cycle, and changing it means rerunning
  the affected days.
- **Identity join is deterministic.** Events and touchpoints
  match on the shared identity key only. When there is no key
  or no match, the revenue goes to the unattributed bucket,
  visible in every report. Revenue is never force matched to
  a probable touchpoint, because a wrong credit is worse than
  an honest unattributed.
- **Money rules.** Revenue is recognised on the day of the
  purchase event, at the purchase amount. Refunds and
  cancellations are excluded: they never enter this pipeline,
  so credited revenue is not reduced by them. Refund impact is
  a real question, answered by a separate analysis that joins
  refunds back to the campaign their original purchase was
  credited to; it is not netted into attribution, where it
  would blur what the model measures. Amounts are stored in
  the currency received, with the currency named on the row;
  conversion for reporting happens at publish time, never in
  the attributed table.
- **Reruns.** The pipeline rebuilds daily. Late events and
  corrected touchpoints are handled by rerunning the affected
  days. A model change
  applies from the day it is adopted; restating history under
  a new model is a separate, declared rebuild, so reported
  numbers never change silently.

