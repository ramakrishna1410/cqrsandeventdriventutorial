# Technical Leadership and Behavioural Questions

At 10+ years, around a third of the interview evaluates **how you lead**: analytical thinking, communication, collaboration with cross-functional teams (business analysts, QA, security, infra, partner teams), mentoring and ownership during incidents.

## The STAR method

**S**ituation (context, briefly) → **T**ask (your responsibility) → **A**ction (what *you* did, with specifics, ~60% of the answer) → **R**esult (quantified outcome + what you learned). Keep each story to about 2 minutes.

## Prepared STAR stories built from this project

<div class="warn" markdown="1">
**Make these yours.** The stories below are templates built on the real code in this project. Replace the details with what actually happened in your own projects (numbers, teams, incidents). Interviewers dig into follow-ups, and a true story with modest results beats an impressive one you can't defend.
</div>

<div class="qa" markdown="1">
<div class="q">1. Tell me about a time you improved the architecture of an existing system.</div>

**S**: Our Users/Employee API had grown around a single `UserService` with every operation; logging and validation were duplicated and reads hit SQL every time.
**T**: As lead, improve maintainability and performance without a rewrite.
**A**: I introduced CQRS with MediatR (one handler per use case), moved logging, validation, exception logging, performance timing and caching into pipeline behaviors, added FluentValidation, and implemented cache-aside with Redis plus invalidation in command handlers. I migrated endpoint by endpoint, kept the old code for reference and wrote handler unit tests.
**R**: New endpoints became a 3-file change, validation was consistent, list-endpoint latency dropped significantly on cache hits, and the codebase was ready for event-driven integration.
</div>

<div class="qa" markdown="1">
<div class="q">2. Describe a production issue you troubleshot.</div>

**S**: Users reported "500 on create user", but HR could see the records.
**T**: Find the root cause and prevent a recurrence.
**A**: Correlating logs by request showed `SaveChangesAsync` succeeded and the broker publish then failed because the broker was restarting: a dual-write problem. Short term, I added retry and alerting. Long term, I designed a transactional outbox with an idempotent consumer and a DLQ, and added a health check for the broker.
**R**: No lost events and no misleading 500s after the change; the outbox became our standard for every integration event.
</div>

<div class="qa" markdown="1">
<div class="q">3. Tell me about a disagreement with another team.</div>

**S**: The security team wanted all partner integrations on mTLS only; the partner team wanted simple API keys to go live quickly.
**T**: Reach a secure solution without missing the go-live.
**A**: I set up a joint session, mapped the risks (data sensitivity, partner capability), and proposed APIM with OAuth client credentials plus subscription keys for metering, mTLS for the two partners handling PII, and IP allow-lists for the pilot. I documented the decision in an ADR.
**R**: Go-live on time, security signed off, and the pattern became our partner onboarding standard.
</div>

<div class="qa" markdown="1">
<div class="q">4. How do you mentor developers / raise the bar?</div>

I use the reference implementation (this project) for onboarding: each pattern has a working example. I run design reviews with a checklist (API design, error contract, security, observability, idempotency), pair on the first handler or Function, and give review feedback that explains the *why*. Example result: junior developers delivered integration features independently within their first month, and PR review cycles dropped.
</div>

<div class="qa" markdown="1">
<div class="q">5. Tell me about a time you had to deliver under a tight deadline.</div>

Scope with the product owner to an MVP (e.g. only the create/update events the CRM needed). Use Logic Apps connectors instead of custom code for the non-critical notification flow, keep the core path in tested code, and agree on follow-up items in the backlog. Communicate risks early with clear options rather than surprises.
</div>

<div class="qa" markdown="1">
<div class="q">6. Describe a decision you made that turned out wrong.</div>

Initially I cached with `IMemoryCache`. After scaling the App Service to multiple instances we saw inconsistent lists between requests. I owned it, switched to a Redis-based `IDistributedCache` (a configuration change thanks to the abstraction), and added "scale-out readiness" to our design checklist. The lesson: design for horizontal scale from day one in the cloud.
</div>

## Leadership topics and model answers

| Topic | Points to make |
|---|---|
| Estimation | Break into slices; spike unknowns; ranges with confidence, not single numbers; include integration testing with partners and environment setup |
| Code review | Automate style/linters; reviewers focus on design, correctness, security, tests; small PRs; respectful, explain why |
| Technical debt | Make it visible (backlog items, ADRs), tie it to business risk, reserve capacity (~15–20%), fix alongside related features |
| Architecture decisions | ADRs: context, options, decision, consequences; involve stakeholders; revisit when facts change |
| Incident management | Mitigate first, communicate status regularly, blameless post-mortem, action items with owners |
| Working with BAs / product | Turn requirements into API contracts and sequence diagrams early; review OpenAPI with consumers |
| Working with QA | Contract tests, test data strategy, environments with stubs (APIM mock policies) |
| Working with security/infra | Threat modelling (STRIDE), shift-left scanning, shared IaC modules |
| Stakeholder communication | Explain trade-offs in business terms (cost, risk, time-to-market); one-page architecture summaries |
| Handling under-performers | Clarify expectations, pair, give specific feedback, support plan, escalate fairly |

## Questions to ask the interviewer

1. What does the current integration landscape look like: BizTalk, Logic Apps, custom services? What's the modernization roadmap?
2. How many APIs/partners go through APIM today, and who owns API governance?
3. Which messaging services are standard (Service Bus, Event Grid, Kafka/Event Hubs)?
4. How are environments, IaC and APIM configuration managed? Is there APIOps?
5. What are the biggest operational pain points today (incidents, DLQs, performance)?
6. How large is the team, and what's the split between development, support and architecture work for this role?
7. What would success look like for this role in the first 6 months?
