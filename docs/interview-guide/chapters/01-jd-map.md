# The Role, the JD and Your Story

## What an Integration Tech Lead is hired to do

<div class="def" markdown="1">
An **Integration Tech Lead** owns how systems talk to each other: designing, building and governing APIs and messaging flows between applications, partners, SaaS products and legacy systems. On Azure that means **ASP.NET Core APIs** published through **API Management**, glue logic in **Azure Functions** and **Logic Apps**, and asynchronous flows on **Service Bus** and **Event Grid**. All of it is secured with **OAuth 2.0**, shipped through **Azure DevOps**, and monitored with **Application Insights**.
</div>

With 10+ years of experience you are judged on three levels at once:

| Level | What interviewers probe | How to show it |
|---|---|---|
| **Hands-on** | Can you still write and debug the code? | Walk through real code: pipeline behaviors, JWT setup, a Service Bus consumer |
| **Design** | Can you choose the right pattern and Azure service, and explain trade-offs? | "We used X because…, the trade-off was…, at larger scale I'd switch to…" |
| **Leadership** | Can you guide a team, review designs, handle incidents and talk to stakeholders? | STAR stories (chapter 19), standards you introduced, mentoring |

## JD-to-chapter map

| JD requirement | Where it is covered | Evidence from the project |
|---|---|---|
| .NET / ASP.NET Core Web APIs | Ch. 2 | `Users.API`, `Program.cs`, controllers, DI, middleware |
| REST APIs, API design | Ch. 3 | `UsersController` CRUD, status codes, `CreatedAtAction` |
| OpenAPI / Swagger | Ch. 4 | `AddSwaggerGen`, JWT security scheme (commented code) |
| OAuth 2.0 / JWT & API security | Ch. 5 | `AuthController`, `AddJwtBearer`, `[Authorize]` |
| Error handling, monitoring, troubleshooting | Ch. 6, 7 | `ExceptionBehavior`, `LoggingBehavior`, `PerformanceBehavior` |
| Azure Functions | Ch. 8 | Port `Users.Consumer` to a Service Bus-triggered Function |
| Azure API Management | Ch. 9 | Put APIM in front of `Users.API` |
| Azure Integration Services, Service Bus, Event Grid, Logic Apps | Ch. 10–13 | Replace RabbitMQ with Service Bus; Event Grid and Logic Apps extensions |
| Enterprise API & integration patterns | Ch. 14 | Cache-aside, competing consumers, outbox, pub/sub |
| Microservices & event-driven architecture | Ch. 15 | API + consumer communicating through a broker |
| CI/CD, Git & Azure DevOps | Ch. 16 | Existing Azure App Service publish profile → YAML pipeline |
| Cloud security, monitoring & observability | Ch. 7, 17 | Secrets → Key Vault, managed identity, App Insights |
| API modernization & cloud migration | Ch. 18 | Service layer → CQRS; local stack → Azure target architecture |
| Analytical, communication, collaboration skills | Ch. 19, 21 | STAR stories, system design answers |

## Your 90-second project pitch

Practise this aloud. It answers "Tell me about a recent project", and every sentence leads into a topic you have prepared.

> "I built a Users / Employee management API on **.NET 10 / ASP.NET Core** that I use as my reference architecture. It started as a classic **service layer**. I **modernised** it to **CQRS with MediatR**, with one handler per use case, and moved cross-cutting concerns into **pipeline behaviors** for exception logging, structured logging, **FluentValidation**, **Redis caching** with cache-aside and invalidation, and performance timing.
>
> It's secured with **JWT bearer authentication** and documented with **Swagger/OpenAPI**. For integration, when a user is created the API publishes an **integration event**. Locally that goes through **RabbitMQ** to a separate **worker service** that consumes it with manual acknowledgements. There's also an in-process **domain event** path through MediatR notifications. Redis also backs a simple **rate limiter**.
>
> It's deployed to **Azure App Service** with **Azure SQL**. My target Azure design swaps RabbitMQ for **Service Bus topics**, turns the worker into an **Azure Function**, puts **API Management** in front with `validate-jwt` and rate-limit policies, keeps secrets in **Key Vault** via **managed identity**, monitors with **Application Insights**, and ships through an **Azure DevOps** YAML pipeline. I'm happy to walk through any part, from the pipeline-behavior ordering to how I'd handle the dual-write problem with an outbox."

{{fig:azure_target|Figure 1.1 – The target Azure architecture you describe in your pitch (details in chapter 18).}}

## How to answer technical questions at lead level

Use a consistent structure:

1. **Definition** – one crisp sentence.
2. **How it works** – the mechanism, ideally with a diagram drawn in the air or on a whiteboard.
3. **Where I used it** – point to the project ("in my `CachingBehavior`…").
4. **Trade-offs** – what it costs, when *not* to use it.
5. **At scale / in production** – what you would add (monitoring, retries, security, governance).

Example: *"What is API Management?"* → gateway + developer portal + management plane (1) → policies run inbound/backend/outbound/on-error (2) → I'd put it in front of `Users.API` with `validate-jwt` and `rate-limit-by-key` (3) → it adds latency and cost, and the Consumption tier has cold starts (4) → APIOps for versioned policy deployment, a self-hosted gateway for on-prem, App Insights integration (5).

## Honest positioning

Some Azure pieces (Functions, APIM, Service Bus, Logic Apps) are not yet in the repository code. In interviews, describe them as **"how I designed / would migrate this project"**, and back that up with the concrete code in this guide. Interviewers value an accurate claim backed by deep understanding far more than an inflated one. Before the interview, try to build at least the Service Bus + Function and the APIM import yourself (chapter 22 has a 7-day hands-on plan); free Azure credits are enough.
