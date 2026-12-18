# Azure Integration Services – The Big Picture

## The family

<div class="def" markdown="1">
**Azure Integration Services (AIS)** is Microsoft's name for the set of PaaS services used together to build enterprise integrations: **API Management** (APIs), **Logic Apps** (workflows), **Service Bus** (enterprise messaging), **Event Grid** (event routing), and in practice **Azure Functions** (custom code), plus **Event Hubs** (streaming) and **Data Factory** (bulk data movement).
</div>

| Service | Paradigm | Strength | Typical use |
|---|---|---|---|
| API Management | Synchronous request/response | Security, governance, façade, developer portal | Expose & protect APIs to partners/apps |
| Logic Apps | Workflow orchestration | 1000+ connectors (SAP, Salesforce, O365, SFTP, EDI/AS2) | Business processes, B2B, SaaS integration |
| Functions | Event-driven code | Custom logic, transformation, high throughput | Glue code, enrichment, lightweight APIs |
| Service Bus | Messaging (commands, business events) | Durable, ordered (sessions), transactions, DLQ | Reliable decoupling between systems |
| Event Grid | Event routing (push, discrete events) | Massive fan-out, filters, Azure-native sources | "Something happened" notifications |
| Event Hubs | Event streaming (telemetry) | Millions of events/s, partitions, replay, Kafka API | IoT, clickstream, logs, CDC streams |
| Data Factory | ETL / ELT | Bulk copy, mapping data flows, schedules | Nightly data loads, migration |

## Choosing the right messaging service

| Question | Service Bus | Event Grid | Event Hubs |
|---|---|---|---|
| Message vs. event | **Message** – sender expects it to be processed ("CreateInvoice") | **Discrete event** – notification of a state change ("BlobCreated") | **Event stream** – series of facts/telemetry |
| Delivery | Pull (peek-lock) | Push (webhook/handlers) | Pull (consumer groups, checkpoints) |
| Ordering | FIFO with **sessions** | No | Per partition |
| Transactions / dedupe | ✔ | ✘ | ✘ |
| Retention | Until consumed (TTL) | 24 h retry window | 1–90 days, replayable |
| Throughput | High | Very high fan-out | Very high ingestion |
| Payload | up to 256 KB (Standard) / 100 MB (Premium) | 1 MB | 1 MB |

Rule of thumb: **Service Bus for business transactions, Event Grid for reactive notifications, Event Hubs for streams.** They combine. For example, Event Grid can route blob events into a Service Bus queue for reliable processing.

## Mapping the project onto AIS

| Today (repo) | Azure Integration Services equivalent |
|---|---|
| `Users.API` exposed directly | APIM in front (security, throttling, versioning, dev portal) |
| `RabbitMqPublisher` → queue `user-created` | `ServiceBusSender` → topic `user-events` |
| `Users.Consumer` worker | Service Bus-triggered **Function** (email), **Logic App** (CRM/O365), more subscribers |
| Domain events (MediatR) in-process | Stay in-process; integration events go to Service Bus / Event Grid |
| Hand-rolled Redis rate limiter | APIM `rate-limit-by-key` / `quota-by-key` |
| Nothing for files | Blob Storage + Event Grid + Function for bulk employee CSV imports |

## Reference integration architecture

{{fig:azure_target|Figure 10.1 – Front Door/WAF → APIM → App Service API → Azure SQL / Redis / Service Bus → Functions and Logic Apps, with Entra ID, Key Vault and Application Insights.}}

## Hybrid connectivity (on-premises systems)

| Need | Option |
|---|---|
| Logic App to on-prem SQL / file share / SAP | **On-premises data gateway** (Consumption) or VNet integration (Standard) |
| APIs hosted on-prem but governed centrally | APIM **self-hosted gateway** (container) |
| Expose on-prem services without opening inbound ports | **Azure Relay** (Hybrid Connections) |
| Private network to Azure | VPN Gateway / ExpressRoute + private endpoints |
| Legacy BizTalk | Migrate to Logic Apps Standard (BizTalk Server end of mainstream support 2028) |

## Governance responsibilities of the Integration Tech Lead

- Integration **catalogue**: every API and message contract with owner, version, SLA and consumers (APIM + a schema registry or wiki).
- **Standards**: naming (`{domain}.{entity}.{event}.v1`), error format, correlation headers, security baseline, retry/DLQ policy.
- **Environments & promotion**: IaC for every AIS resource; APIOps; Logic Apps Standard deployed like code.
- **Operations**: dashboards, DLQ handling runbooks, alert routing, capacity reviews, cost reviews (APIM tier, Service Bus units, Logic App actions).
- **Security reviews**: managed identities everywhere, private endpoints, no secrets in workflows, least privilege RBAC.
