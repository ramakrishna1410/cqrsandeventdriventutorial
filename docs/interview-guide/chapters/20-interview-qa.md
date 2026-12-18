# Interview Question Bank with Answers

Grouped by JD area. Answers are short on purpose: say them in 30–60 seconds, then offer to go deeper.

## .NET and ASP.NET Core

??? 1. Explain the ASP.NET Core request pipeline.
A chain of middleware built in Program.cs; each component can handle the request, call the next, or short-circuit. Order matters: exception handling, HTTPS, routing, CORS, authentication, authorization, rate limiting, endpoints. In my project the MediatR pipeline behaviors form a second pipeline around each use case.
???

??? 2. Difference between middleware, filters and MediatR behaviors?
Middleware is HTTP-level and applies to every request. MVC filters apply to controller actions and see model binding/action results. MediatR behaviors apply to every command/query regardless of transport (HTTP, Function, consumer), so validation and caching live there.
???

??? 3. AddSingleton vs AddScoped vs AddTransient – example of a bug?
Singleton: one per app. Scoped: one per request. Transient: new each time. Bug: injecting DbContext (scoped) into a singleton publisher, which captures one context forever and is not thread-safe. Use IServiceScopeFactory or make the consumer scoped.
???

??? 4. How do you avoid HttpClient problems?
Use IHttpClientFactory (named/typed clients) to pool handlers and avoid socket exhaustion and stale DNS, plus a resilience handler for timeouts, retries and circuit breakers.
???

??? 5. What is async/await good for in Web APIs, and common mistakes?
It frees threads while waiting on I/O, improving throughput. Mistakes: .Result/.Wait() (deadlocks, thread-pool starvation), async void, not passing CancellationToken, fire-and-forget without a background queue.
???

??? 6. How do you configure per-environment settings and secrets?
Layered configuration: appsettings, appsettings.{env}, user-secrets locally, environment variables/app settings in Azure, Key Vault references via managed identity. Options pattern with ValidateOnStart.
???

??? 7. Minimal APIs or controllers?
Both are first-class. Minimal APIs are lighter, use route groups and TypedResults, and are AOT-friendly; controllers suit large, convention-heavy APIs. I choose per service and standardise within a team.
???

??? 8. How do you version an ASP.NET Core API?
Asp.Versioning with URL segment or header readers, ApiVersion attributes or version sets, report supported versions, deprecate with Sunset headers; mirror versions in APIM version sets.
???

## REST, OpenAPI and API design

??? 9. PUT vs PATCH vs POST?
POST creates or triggers non-idempotent actions. PUT replaces the full resource and is idempotent. PATCH partially updates (JSON Merge Patch / JSON Patch).
???

??? 10. Which status codes for create, validation error, not found, conflict, rate limit?
201 + Location, 400 with ProblemDetails, 404, 409, 429 + Retry-After.
???

??? 11. How do you make POST idempotent?
Idempotency-Key header stored with the response (Redis/DB) for a time window; return the stored response on repeats. Plus unique constraints as the last line of defence.
???

??? 12. What is OpenAPI used for beyond documentation?
Client generation (Kiota/NSwag), APIM import, contract testing and breaking-change detection in CI, mocks, Logic Apps custom connectors.
???

??? 13. Design-first or code-first?
Design-first for external/partner APIs, so consumers and providers agree early. Code-first with CI spec-diff for internal APIs.
???

??? 14. How do you handle pagination for large data sets?
Offset paging for small sets with a max page size; keyset/cursor paging for large or changing sets; return total count only when cheap; link headers or next cursors.
???

??? 15. How do you handle concurrent updates?
Optimistic concurrency with rowversion and ETag / If-Match → 412 on mismatch; EF Core concurrency tokens.
???

## Security

??? 16. Authentication vs authorization; OAuth vs OIDC?
AuthN proves identity, AuthZ decides access. OAuth 2.0 delegates authorization via access tokens; OIDC adds identity (id_token, userinfo) on top.
???

??? 17. Which OAuth flow for a SPA, a daemon, and an API calling another API as the user?
Authorization Code + PKCE; Client Credentials; On-Behalf-Of.
???

??? 18. How does an API validate a JWT?
Check the signature with the issuer's keys (JWKS), the issuer, the audience, expiry/not-before and algorithm, then scopes/roles for the operation. In .NET: AddJwtBearer or Microsoft.Identity.Web. APIM can validate before the backend.
???

??? 19. HS256 vs RS256?
HS256 uses a shared secret to sign and verify, so every validator could also mint tokens (my demo project uses it). RS256 signs with a private key and verifies with a public key, which is standard with identity providers like Entra ID.
???

??? 20. Scopes vs app roles in Entra ID?
Scopes (scp) are delegated permissions when a user is present; app roles (roles) are assigned to users/groups or to applications for app-only access (client credentials).
???

??? 21. How do you secure service-to-service calls in Azure without secrets?
Managed identity obtains tokens for the target API's App ID URI; the target authorizes by app role. Same for SQL, Service Bus, Key Vault, Storage via RBAC.
???

??? 22. Top API security risks?
OWASP API Top 10: BOLA, broken authentication, property-level authorization, unrestricted resource consumption, function-level authorization, SSRF, misconfiguration, inventory management, unsafe consumption of third-party APIs.
???

??? 23. Subscription keys vs OAuth in APIM?
Keys identify the consuming application for products/quotas; OAuth tokens carry identity and permissions. Use both: keys for metering, JWT for authorization.
???

## Error handling, monitoring, troubleshooting

??? 24. How do you return consistent errors?
RFC 9457 ProblemDetails via AddProblemDetails + IExceptionHandler, mapping exception types to 400/404/409/500, always including a traceId, never stack traces.
???

??? 25. Retry strategy?
Only for transient errors and idempotent operations; exponential backoff with jitter, capped attempts and total timeout; respect Retry-After; circuit breaker to stop hammering. Avoid layered retry storms.
???

??? 26. What do you monitor for an API?
Golden signals: latency (p95/p99), traffic, errors, saturation; dependency health; queue length and DLQ; availability tests; business KPIs (users created/day). Alerts tied to SLOs.
???

??? 27. How do you trace a request across APIM, API, Service Bus and Function?
W3C traceparent propagation; Application Insights/OpenTelemetry collect spans; Service Bus carries Diagnostic-Id; query by operation_Id or use the end-to-end transaction view and Application Map.
???

??? 28. An API is slow in production – first steps?
Check scope and recent changes, golden signals, then follow a slow trace to find the hop (SQL, Redis, external). Mitigate (rollback, scale, cache), then root cause (query plans, thread pool, connection limits) and a post-mortem.
???

## Azure Functions

??? 29. Triggers vs bindings?
A trigger starts the function (exactly one); bindings declaratively read/write data (input/output) without client code.
???

??? 30. Isolated worker vs in-process?
Isolated runs your code in a separate process with full control of dependencies and middleware and supports current .NET versions; in-process reached end of support in November 2026, so isolated is the standard.
???

??? 31. How do you reduce cold starts?
Flex Consumption with always-ready instances or Premium with pre-warmed instances, smaller deployment packages, avoid heavy startup work, keep dependencies lean.
???

??? 32. When use Durable Functions?
Stateful workflows: chaining, fan-out/fan-in, long-running async HTTP APIs, human approval, sagas with compensation.
???

??? 33. How does a Service Bus trigger handle failures?
With peek-lock, if the function throws, the message is abandoned and retried until MaxDeliveryCount, then dead-lettered. With ServiceBusMessageActions you can explicitly complete, abandon or dead-letter.
???

## API Management

??? 34. What are APIM's main components?
Gateway (runs policies, proxies traffic), management plane (configuration via portal/ARM/APIOps), developer portal (docs, subscriptions).
???

??? 35. Policy sections and example policies?
inbound, backend, outbound, on-error. Examples: validate-jwt/validate-azure-ad-token, rate-limit-by-key, quota-by-key, cors, set-backend-service, rewrite-uri, cache-lookup/store, set-header, mock-response, retry.
???

??? 36. Versions vs revisions?
Revisions are non-breaking iterations you can test and make current; versions are breaking changes exposed side by side via path, header or query.
???

??? 37. How do you prevent callers bypassing APIM?
Backend accepts only APIM: access restrictions/service tags, private endpoints with APIM in VNet, validate APIM's managed-identity token or a client certificate at the backend.
???

??? 38. How do you manage APIM across environments?
APIOps: extract to Git, PR review, publish via pipeline with environment overrides; or Bicep/Terraform; named values from Key Vault.
???

??? 39. Rate limit vs quota?
Rate limit throttles short-term bursts (calls per seconds/minutes) and returns 429. A quota caps volume over a longer period (calls/bandwidth per day/month) and returns 403.
???

## Service Bus, Event Grid, Logic Apps

??? 40. Queue vs topic; peek-lock vs receive-and-delete?
Queue: one consumer per message; topic: one copy per subscription. Peek-lock gives at-least-once with explicit completion; receive-and-delete is at-most-once.
???

??? 41. How to guarantee order in Service Bus?
Sessions with SessionId per entity; FIFO within a session, parallelism across sessions.
???

??? 42. What lands in the DLQ and how do you process it?
Messages over MaxDeliveryCount, expired ones (if enabled), filter evaluation errors, explicitly dead-lettered ones. Alert, inspect reason, fix, resubmit or discard with audit.
???

??? 43. Event Grid vs Service Bus?
Event Grid pushes discrete event notifications to many subscribers with filters and 24 h retry; Service Bus provides durable message processing with peek-lock, sessions, transactions and DLQ.
???

??? 44. Event Hubs vs Event Grid?
Event Hubs ingests high-volume streams with partitions and replay; Event Grid routes discrete events to handlers.
???

??? 45. Logic Apps Consumption vs Standard?
Consumption: multi-tenant, pay per action, one workflow per resource. Standard: single-tenant, plan-based pricing, multiple stateful/stateless workflows, VNet/private endpoints, local dev and DevOps like Functions.
???

??? 46. How do you implement try/catch in Logic Apps?
Scopes with runAfter conditions (Failed, TimedOut, Skipped) and result() to inspect failures; action retry policies; terminate with status.
???

??? 47. When Logic Apps vs Functions?
Logic Apps for connector-heavy orchestration and B2B with visual monitoring; Functions for custom code, heavy transformation, performance. Often combined.
???

## Patterns, microservices, EDA

??? 48. What is the outbox pattern and why?
It makes DB writes and event publishing atomic: write the event to an outbox table in the same transaction, then relay it to the broker asynchronously. It solves the dual-write problem I identified in my create-user handler.
???

??? 49. Choreography vs orchestration?
Choreography: services react to events, loosely coupled but harder to see end to end. Orchestration: a coordinator (Durable Functions/Logic App) drives steps with central compensation and visibility.
???

??? 50. How do you handle distributed transactions?
Avoid 2PC; use sagas with compensating actions, idempotent steps, outbox/inbox and clear state tracking.
???

??? 51. Domain events vs integration events?
Domain events are in-process within a bounded context (MediatR INotification); integration events cross service boundaries via a broker as versioned contracts.
???

??? 52. How do you version message contracts?
Additive changes only within a version, include schemaVersion/type metadata, consumers tolerant to unknown fields, new type or topic for breaking changes, shared contracts package or schema registry.
???

??? 53. What is the claim-check pattern?
Store a large payload in Blob Storage and send only a reference in the message, to respect broker size limits and cost.
???

??? 54. When not to use microservices?
Small team, unclear domain boundaries, no DevOps maturity, or strong transactional consistency needs; prefer a modular monolith first.
???

## CI/CD, Git, Azure DevOps

??? 55. Describe your CI/CD pipeline.
Multi-stage YAML: build, test, scan, publish one artifact; deploy infra with Bicep; deploy to dev automatically and to prod through an environment with approvals; staging slot + swap; App Insights release annotations; rollback by swap back.
???

??? 56. How do you handle database migrations in pipelines?
EF Core migrations bundles or DACPACs, run as a pipeline step with managed identity; expand/contract approach so old and new app versions work during slot swaps.
???

??? 57. Branching strategy?
Trunk-based with short-lived branches and PR policies (reviewers, build validation, linked work items); release branches only when necessary.
???

??? 58. How do pipelines authenticate to Azure securely?
Service connections using workload identity federation (OIDC), so no stored secrets, with least-privilege RBAC per environment.
???

??? 59. How do you deploy APIM and Logic Apps through pipelines?
APIM via APIOps or Bicep; Logic Apps Standard as a zip deployment like a Function App with parameterised connections per environment.
???

## Cloud security, modernization

??? 60. How do you remove secrets from an application?
Managed identities for Azure resources, Entra-issued tokens instead of shared keys, Key Vault for unavoidable secrets, disable local auth (SAS keys), secret scanning in CI.
???

??? 61. Private endpoint vs service endpoint?
A private endpoint gives the PaaS resource a private IP in your VNet (traffic stays private, public access can be disabled); a service endpoint keeps the public IP but restricts access to selected subnets.
???

??? 62. How would you migrate an on-prem SOAP service landscape to Azure?
Assess and catalogue, put APIM in front (import WSDL, SOAP-to-REST façade), secure with OAuth, then strangle services one by one into .NET APIs/Functions, move messaging to Service Bus, workflows to Logic Apps, and decommission based on traffic.
???

??? 63. Rehost vs replatform vs refactor?
Rehost moves VMs as-is; replatform uses PaaS with minimal code change (App Service + Azure SQL); refactor changes code for cloud-native services (Service Bus, Functions, managed identity).
???

## Project deep-dive questions (expect these!)

??? 64. Why did you use MediatR pipeline behaviors instead of middleware?
Behaviors wrap each use case independent of transport, have typed access to the request and response (e.g. ICacheable), and can short-circuit (cache hit) or validate before the handler. The same pipeline works if the handler is invoked from a Function.
???

??? 65. What is the order of your behaviors and why?
Exception → Logging → Validation → Caching → Performance → Handler. Exception is outermost to observe all errors; validation before caching so invalid requests aren't cached; performance innermost, so it measures the handler only (I'd move it outward for end-to-end timing).
???

??? 66. How does your caching work and how do you invalidate?
GetUsersQuery implements ICacheable with key users_all and a 5-minute TTL; CachingBehavior does cache-aside in Redis via IDistributedCache; Create/Update/Delete handlers remove users_all after SaveChanges.
???

??? 67. What would you change in your RabbitMQ implementation for production?
Reuse one connection, durable queues and persistent messages, publisher confirms, DLQ, prefetch and error handling with NACK, and an outbox. On Azure, I'd replace it with Service Bus and a Function trigger.
???

??? 68. What are the weaknesses of your rate limiter?
GET-then-SET isn't atomic, the TTL is reset on each request, and the client id is constant. Fix with Redis INCR + EXPIRE on first hit per real client id, or move throttling to APIM rate-limit-by-key.
???

??? 69. How would you scale your solution 10×?
App Service autoscale (stateless API, Redis cache), Azure SQL scaling plus read replicas for queries, Service Bus with competing consumers / Function scale-out, APIM caching, CDN for static content, load tests to validate.
???

??? 70. How do you ensure your API is secure today vs target?
Today: JWT bearer with a symmetric key, demo login, [Authorize] commented out. Target: Entra ID tokens validated in APIM and the API, policies per scope/role, managed identity to SQL/Service Bus/Key Vault, private endpoints and WAF.
???
