# Introduction to Enterprise Architecture

## What is Enterprise Architecture?

<div class="def" markdown="1">
**Definition.** *Enterprise application architecture* is the set of structural decisions that decide how a business application is split into parts (layers, modules, services), how those parts talk to each other, and how cross-cutting concerns (security, logging, caching, validation, messaging) are handled consistently.
</div>

Small demo apps put everything into a controller: read the request, validate it, run SQL, send an email, return JSON. That works for 5 endpoints. Enterprise systems have hundreds of endpoints, many developers, several databases and other systems that must be told when something happens. Without structure the code becomes a "big ball of mud" where every change breaks something else.

Good enterprise architecture aims for these **quality attributes**:

| Attribute | Meaning | How this project addresses it |
|---|---|---|
| Maintainability | Easy to change one feature without touching others | One folder per use case (`Features/Users/Commands/CreateUser`) |
| Testability | Business logic can be unit tested without HTTP or DB | Handlers are plain classes with injected dependencies |
| Scalability | Handle more load by adding instances | Stateless API + shared Redis cache |
| Performance | Fast responses | Cache-aside with Redis, performance logging behavior |
| Reliability | Survive failures of other components | Asynchronous messaging with RabbitMQ and manual ACK |
| Security | Only allowed users do allowed things | JWT bearer authentication |
| Observability | Know what the system is doing | Logging, exception and performance behaviors |
| Loose coupling | Parts don't know each other's internals | MediatR, domain events, integration events |

## Architectural styles you will meet

**Monolith** – one deployable unit. Simple to build, test and deploy. Becomes hard to scale teams on.

**Layered (N-tier) architecture** – code split horizontally into Presentation → Business/Application → Data Access. Each layer only calls the layer below.

**Clean / Onion / Hexagonal architecture** – the *Domain* is at the centre and has no dependencies. Infrastructure (EF Core, Redis, RabbitMQ) depends on the domain, never the other way round (Dependency Inversion Principle).

**Vertical slice architecture** – code organised by *feature* (use case) instead of by technical layer. Each slice contains its request, handler, validator and DTOs. This repo uses vertical slices: `Features/Users/Commands/CreateUser/*`.

**Microservices** – the system is split into independently deployable services, each owning its own data, communicating via HTTP/gRPC and messages. The `Users.API` + `Users.Consumer` pair is a tiny example of two processes cooperating through RabbitMQ.

**Event-driven architecture** – components react to *events* ("UserCreated") instead of calling each other directly. Gives loose coupling and asynchronous processing.

{{fig:layers|Figure 1.1 – Classic layered / clean architecture. Arrows show compile-time dependencies.}}

## A typical enterprise landscape

{{fig:enterprise|Figure 1.2 – Clients go through a gateway to services; each service owns its database; services share a cache and a message broker.}}

## Core principles

- **Separation of Concerns (SoC)** – each class has one reason to change. The controller handles HTTP, the handler handles business logic, the behavior handles logging.
- **SOLID** – especially *Single Responsibility* (one handler per use case), *Open/Closed* (add a new pipeline behavior without changing handlers) and *Dependency Inversion* (depend on `IDistributedCache`, not on Redis directly).
- **DRY for cross-cutting concerns** – logging, validation and caching are written once as pipeline behaviors instead of being copied into every endpoint.
- **Explicit boundaries** – commands, queries, events and messages are explicit types with names from the business language.
- **Asynchronous by default for side effects** – sending a welcome email should not slow down "create user".

## How this guide is organised

The guide follows the evolution of the sample project:

1. Start with a classic **Service Layer** (`IUserService` / `UserService` – still in the repo for reference).
2. Refactor to **CQRS** with **MediatR** (commands, queries, handlers).
3. Add **pipeline behaviors** (logging, validation, exception, performance, caching).
4. Add **FluentValidation**, then **IMemoryCache**, then **Redis** via `IDistributedCache`.
5. Add **domain events** (in-process) and **integration events** with **RabbitMQ** (cross-process).
6. Round off with **distributed systems** and **DDD** theory, a **full walkthrough**, command cheat-sheets and **interview questions**.

<div class="tip" markdown="1">
**Study tip.** Keep the repository open next to this PDF. Every code listing labelled "File:" is copied from the real project, so you can set breakpoints and watch the flow described in each chapter.
</div>
