# Final Revision: Cheat Sheet and 7-Day Plan

## One-page cheat sheet

| Area | Must-remember facts |
|---|---|
| ASP.NET Core | Middleware order: exception → HTTPS → routing → CORS → authN → authZ → rate limit → endpoints; DI lifetimes; IHttpClientFactory; options + ValidateOnStart; health checks |
| REST | Nouns; verbs; idempotency (PUT/DELETE yes, POST no → Idempotency-Key); 201+Location, 204, 400, 401, 403, 404, 409, 412, 429; RFC 9457 ProblemDetails; paging; ETags; versioning |
| OpenAPI | 3.0/3.1; Swashbuckle or built-in `AddOpenApi()`; security scheme; ProducesResponseType; import into APIM; Kiota/NSwag clients; design-first for partners |
| Security | Auth Code + PKCE, Client Credentials, OBO; JWT validation (sig, iss, aud, exp, alg) then scopes/roles; RS256 over HS256; managed identity; OWASP API Top 10; CORS ≠ security boundary |
| Errors | IExceptionHandler + AddProblemDetails; traceId; retry with jitter + circuit breaker; idempotency; DLQ |
| Observability | Logs + metrics + traces; App Insights/OpenTelemetry; traceparent; KQL `requests`, `dependencies`, `exceptions`; SLOs; alerts on DLQ, p95, failure rate |
| Functions | Triggers/bindings; isolated worker; Flex Consumption / Premium; Service Bus trigger with message actions; Durable patterns; identity-based connections |
| APIM | Gateway / management plane / dev portal; products + subscriptions; policies inbound/backend/outbound/on-error; validate-jwt, rate-limit-by-key, quota, cache, set-backend-service; versions vs revisions; APIOps; restrict backend |
| Service Bus | Queue vs topic; peek-lock; DLQ; sessions (FIFO); duplicate detection; scheduled; transactions; Premium for VNet & 100 MB; RBAC Data Sender/Receiver |
| Event Grid | Push, filters, CloudEvents, 24 h retry + dead-letter, system vs custom topics, webhook validation |
| Logic Apps | Consumption vs Standard; connectors; runAfter + scopes for try/catch; retry policies; on-prem data gateway; BizTalk migration |
| Patterns | Outbox, inbox, saga, claim check, competing consumers, pub/sub, content-based router, translator, enricher, strangler fig, ACL, BFF, async request-reply |
| DevOps | Trunk-based + PR policies; multi-stage YAML; environments + approvals; workload identity federation; Bicep; slots + swap; EF bundles; build once deploy many |
| Cloud security | Managed identity, Key Vault, private endpoints, WAF, Defender for Cloud, Azure Policy, least privilege, no secrets in git |
| Modernization | 6 Rs; strangler fig via APIM; SOAP-to-REST; phased plan; decommission by telemetry |

## Your project in 10 facts

1. .NET 10 ASP.NET Core Web API + .NET Worker Service, solution `Users.API.slnx`.
2. CRUD on User/Employee: Id, Name, Email, Phone, DateOfBirth; EF Core + SQL Server (LocalDB locally, Azure SQL in cloud).
3. CQRS with MediatR 15: 3 commands, 2 queries, one handler each.
4. Five pipeline behaviors: Exception → Logging → Validator → Caching → Performance.
5. FluentValidation on `CreateUserCommand`.
6. Redis via `IDistributedCache`: cache-aside for `GetUsersQuery` (`users_all`, 5 min) + invalidation in commands; Redis rate limiter (10 req / 60 s).
7. Domain events: `UserCreatedEvent` + two `INotificationHandler`s (publish currently commented out).
8. Integration events: `UserCreatedMessage` → RabbitMQ queue `user-created` → `Users.Consumer` with manual ACK.
9. JWT bearer auth (HS256, demo login), Swagger, CORS for a React SPA on Azure Static Web Apps.
10. Deployed to Azure App Service via a Web Deploy publish profile.

Known improvement points (say them proactively; it shows judgement): exception → status mapping, outbox, atomic rate limiter, durable RabbitMQ setup / Service Bus migration, secrets to Key Vault, Entra ID auth, DTOs, `DateOnly`, tests and a CI/CD pipeline.

## 7-day hands-on preparation plan

| Day | Build / do | Outcome to talk about |
|---|---|---|
| 1 | Add `IExceptionHandler` + ProblemDetails; DTOs; fix 404 on update; enable `[Authorize]` | Clean error contract |
| 2 | Create Entra ID app registrations; switch to `AddMicrosoftIdentityWebApi`; test with a client-credentials token | Real OAuth 2.0 |
| 3 | Create Service Bus (Standard) + topic `user-events`; implement `ServiceBusPublisher` with `DefaultAzureCredential` | RabbitMQ → Service Bus |
| 4 | Create a Function App (isolated, Flex Consumption) with a Service Bus trigger replacing `Users.Consumer`; test DLQ by throwing | Functions + DLQ |
| 5 | Create APIM (Developer or Consumption tier); import OpenAPI; add `validate-azure-ad-token`, `rate-limit-by-key`, CORS | APIM policies |
| 6 | Add App Insights (OpenTelemetry); run KQL queries; build one alert; create a simple Logic App on a topic subscription | Observability + Logic Apps |
| 7 | Azure DevOps YAML pipeline: build, test, deploy to App Service slot + swap; rehearse pitch, STAR stories and 20 Q&As aloud | CI/CD + confidence |

<div class="tip" markdown="1">
**Cost control.** Use free/low tiers (APIM Consumption or Developer, Service Bus Standard, Functions Flex Consumption, App Service F1/B1). Put everything in one resource group with a budget alert and delete it after practising: `az group delete -n rg-interview-lab`.
</div>

## Interview-day checklist

- ☐ 90-second pitch rehearsed (chapter 1) and the target architecture diagram ready to draw.
- ☐ Six STAR stories, made your own (chapter 19).
- ☐ Code walkthrough ready: `Program.cs`, a behavior, a handler, `Worker.cs`, and their Azure equivalents.
- ☐ Two system-design answers practised (chapter 21) with the RADIO-S framework.
- ☐ Questions for the interviewer (chapter 19).
- ☐ Repo cleaned of secrets before sharing it with anyone.
- ☐ Laptop: VS/VS Code, Azure portal logged in, Swagger running locally in case of a live demo.

Good luck. Lead with clarity, back every claim with something you've built, and always close a technical answer with the trade-off.
