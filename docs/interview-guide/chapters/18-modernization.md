# API Modernization and Cloud Migration

## Vocabulary

| Term | Meaning |
|---|---|
| **API modernization** | Evolving legacy interfaces (SOAP/WCF/ASMX, RPC-style, file drops, DB links) into secure, documented, versioned REST/event APIs, often behind a gateway |
| **Cloud migration** | Moving workloads to the cloud; the "R" strategies below |
| **Strangler fig** | Replace a legacy system incrementally by routing features one at a time to the new implementation |
| **Anti-corruption layer** | Translation layer protecting the new model from legacy concepts |
| **Landing zone** | Pre-configured Azure environment (subscriptions, networking, identity, policy) to migrate into |

### Migration strategies (the 6/7 Rs)

| Strategy | Meaning | Example for this project |
|---|---|---|
| Rehost (lift & shift) | Move as-is to IaaS VMs | IIS VM running Users.API, RabbitMQ VM, SQL VM |
| Replatform (lift & reshape) | Minimal changes to use PaaS | App Service + Azure SQL + Azure Cache for Redis (**already done for the API**) |
| Refactor | Code changes to be cloud-native | RabbitMQ → Service Bus, Worker → Functions, Entra ID auth, managed identity |
| Rearchitect | Change the architecture | Split into services, event-driven read models, APIM front door |
| Rebuild | Rewrite on cloud-native stack | Rewrite legacy WCF services as minimal APIs/Functions |
| Replace | Buy SaaS | Use Dynamics 365 HR / Workday instead of custom HR |
| Retire / Retain | Switch off / keep on-prem for now | Decommission unused endpoints found via APIM analytics |

## The project's own modernization journey (tell this story)

| Stage | Before | After | Benefit |
|---|---|---|---|
| 1 | Fat controller / service layer (`IUserService`) | CQRS + MediatR vertical slices | Single responsibility, testability, reuse from Functions |
| 2 | Logging/validation repeated | Pipeline behaviors | Consistent cross-cutting concerns |
| 3 | `IMemoryCache` per instance | Redis `IDistributedCache` | Works with scale-out on App Service |
| 4 | Synchronous side effects | Domain events + RabbitMQ integration events | Decoupling, resilience |
| 5 | Local LocalDB + manual publish | Azure App Service + Azure SQL | Managed platform |
| 6 (target) | RabbitMQ, worker VM, symmetric JWT, secrets in config | Service Bus + Functions, Entra ID + APIM, Key Vault + managed identity, App Insights, DevOps pipeline | Enterprise-grade integration platform |

{{fig:azure_target|Figure 18.1 – Target Azure architecture for the Users platform.}}

## Step-by-step migration plan (target state)

**Phase 0 – Assess (1–2 weeks)**
- Inventory APIs, consumers, message flows, dependencies (Azure Migrate, App Service migration assistant, APIM analytics if already present).
- Non-functional requirements: SLAs, RPO/RTO, data residency, security/compliance, peak load.
- Choose landing zone, naming, tagging, network topology; define success metrics.

**Phase 1 – Foundation**
- Bicep for resource groups, VNet, Key Vault, Log Analytics + App Insights, APIM, Service Bus, Redis, SQL.
- Azure DevOps pipelines, service connections with workload identity federation, environments with approvals.

**Phase 2 – Secure and publish the existing API**
- Register Users.API in Entra ID; replace demo `AuthController` with Entra tokens; enable `[Authorize]` + policies.
- Import the OpenAPI into APIM; `validate-azure-ad-token`, rate limits, CORS, caching; restrict App Service to APIM.
- Move secrets to Key Vault; switch SQL to managed identity.

**Phase 3 – Messaging refactor**
- Introduce `IIntegrationEventPublisher`; implement `ServiceBusPublisher`; keep the RabbitMQ implementation for local dev (or use the Service Bus emulator / .NET Aspire).
- Add the transactional outbox.
- Migrate `Users.Consumer` to a Service Bus-triggered Function; add subscriptions for audit/CRM/Logic Apps.
- Run both paths in parallel during cut-over if consumers can't switch at once (dual publish behind a feature flag), then remove RabbitMQ.

**Phase 4 – Observe and optimise**
- OpenTelemetry → App Insights; dashboards, alerts, SLOs; load test (Azure Load Testing) at 2× expected peak.
- Tune Redis, SQL (indexes, serverless/elastic pools), autoscale rules; cost review.

**Phase 5 – Decommission**
- Remove legacy endpoints/infra after traffic reaches zero (APIM analytics as evidence); update the catalogue and runbooks.

## Modernising legacy APIs behind APIM (strangler fig)

{{fig:strangler|Figure 18.2 – The façade routes migrated paths to new services and the rest to the legacy system until it can be retired.}}

```xml
<!-- APIM: route by path while migrating -->
<inbound>
  <base />
  <choose>
    <when condition="@(context.Request.Url.Path.StartsWith("/users"))">
      <set-backend-service backend-id="users-api-azure" />
    </when>
    <otherwise>
      <set-backend-service backend-id="legacy-hr-wcf" />
    </otherwise>
  </choose>
</inbound>
```

SOAP-to-REST: APIM can import a WSDL and expose it as REST (`soap-to-rest`), transforming JSON ↔ XML with Liquid templates. This gives consumers a modern contract immediately while the backend is rewritten later.

## Risks and how you mitigate them

| Risk | Mitigation |
|---|---|
| Breaking existing consumers | Contract tests, keep URLs via APIM façade, versioning, parallel run |
| Data migration errors | Rehearsals, reconciliation reports, checksum/row counts, rollback plan |
| Performance regressions in the cloud (latency to on-prem) | Load test early, co-locate data, caching, ExpressRoute |
| Security gaps during transition | Security review per phase, private endpoints from day one |
| Cost overrun | Right-size tiers, autoscale, budgets and alerts, reserved capacity |
| Knowledge gaps in the team | Pairing, internal brown-bags, reference implementation (this project!) |

## Interview soundbite

> "I approach modernization incrementally, never big bang. Put a gateway façade in front, secure and observe what exists, then strangle the legacy pieces one capability at a time with contract tests protecting consumers. Messaging moves behind an abstraction so we can swap RabbitMQ for Service Bus without touching business handlers, and we decommission only when the telemetry shows zero traffic."
