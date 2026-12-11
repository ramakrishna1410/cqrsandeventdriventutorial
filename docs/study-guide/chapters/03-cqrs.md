# CQRS – Command Query Responsibility Segregation

## Definition and origin

<div class="def" markdown="1">
**CQRS** is a pattern that uses **separate models for updating data (Commands) and reading data (Queries)**. A method either *changes state* and returns (almost) nothing, or *returns data* and changes nothing.
</div>

CQRS grew out of Bertrand Meyer's **CQS principle** (Command–Query Separation) at the *method* level: "asking a question should not change the answer". Greg Young lifted it to the *architecture* level around 2010: separate objects, separate handlers, and optionally separate databases for reads and writes.

CQRS comes in levels. Most teams use level 1 or 2:

| Level | Description | This repo |
|---|---|---|
| 1. Separate classes | Commands and queries are distinct types with distinct handlers, one database | ✔ |
| 2. Separate read path optimisations | Queries use caching, projections, `AsNoTracking`, Dapper, views | ✔ Redis cache for `GetUsersQuery` |
| 3. Separate read store | Writes go to SQL; events update a denormalised read DB (Mongo, Elastic, Redis) | Possible with RabbitMQ consumer |
| 4. Event sourcing | The write model stores events instead of current state | Not used |

{{fig:cqrs_overview|Figure 3.1 – CQRS in the Users API. Commands change the write model; queries read via the cache; commands invalidate the cache.}}

## Commands

A **command** expresses an *intent to change state*, named with an imperative verb: `CreateUser`, `UpdateUser`, `DeleteUser`. It is handled by **exactly one** handler. It may be rejected (validation, business rules).

Characteristics:

- Imperative name (`CreateUserCommand`, not `UserCommand`).
- Contains only the data needed for the change.
- Returns nothing, an Id, a boolean, or the created resource (pragmatic CQRS).
- Should be validated before it reaches the handler.

### CreateUser – command, validator and handler

{{file:Users.API/Features/Users/Commands/CreateUser/CreateUserCommand.cs}}

{{file:Users.API/Features/Users/Commands/CreateUser/CreateUserCommandHandler.cs}}

What the handler does, step by step:

1. Maps the command into a `User` entity.
2. `_context.Users.Add(user)` + `SaveChangesAsync` → SQL `INSERT`; EF fills `user.Id` from the identity column.
3. Publishes a `UserCreatedMessage` to RabbitMQ (integration event, chapter 14).
4. Removes the `users_all` key from Redis so the next `GetUsersQuery` reloads fresh data (cache invalidation, chapter 10).
5. Returns the created user; the controller wraps it in `201 Created`.

### UpdateUser

{{file:Users.API/Features/Users/Commands/UpdateUser/UpdateUserCommand.cs}}

{{file:Users.API/Features/Users/Commands/UpdateUser/UpdateUserCommandHandler.cs}}

<div class="warn" markdown="1">
**Observation.** When the user does not exist the handler throws a generic `Exception`, so the controller's `if (updatedUser == null) return NotFound();` never runs and the client gets a **500**. Better options: return `User?` and `null` (like `DeleteUserHandler` returns `false`), or throw a custom `NotFoundException` that an exception handler maps to 404.
</div>

### DeleteUser

{{file:Users.API/Features/Users/Commands/DeleteUser/DeleteUserCommand.cs}}

{{file:Users.API/Features/Users/Commands/DeleteUser/DeleteUserHandler.cs}}

## Queries

A **query** asks for data and **must not change state**. It is named after what it returns: `GetUsers`, `GetUserById`. Queries can be cached, served from replicas, and optimised independently.

{{file:Users.API/Features/Users/Queries/GetUsers/GetUsersQuery.cs}}

`GetUsersQuery` implements the marker interface `ICacheable`, which tells the `CachingBehavior` to cache its result under `users_all` for 5 minutes.

{{file:Users.API/Caching/ICacheable.cs}}

{{file:Users.API/Features/Users/Queries/GetUsers/GetUsersQueryHandler.cs}}

{{file:Users.API/Features/Users/Queries/GetUserById/GetUserByIdQuery.cs}}

{{file:Users.API/Features/Users/Queries/GetUserById/GetUserByIdQueryHandler.cs}}

<div class="tip" markdown="1">
**Read-side optimisation ideas.** Use `AsNoTracking()` in query handlers (no change tracking needed), project to a DTO with `Select(...)` instead of returning the entity, and add paging (`Skip/Take`) to `GetUsersQuery`.
</div>

## The controller – thin and mediator-driven

{{file:Users.API/Controllers/UsersController.cs}}

The controller depends only on `IMediator` (plus the rate-limit service). It does not know which class handles a request.

| HTTP | Route | Request sent | Handler | Success | Failure |
|---|---|---|---|---|---|
| POST | `/api/users` | `CreateUserCommand` | `CreateUserCommandHandler` | 201 + Location | 500 on validation (see ch. 5) |
| GET | `/api/users` | `GetUsersQuery` | `GetUsersQueryHandler` | 200 list | 429 if rate-limited |
| GET | `/api/users/{id}` | `GetUserByIdQuery` | `GetUserByIdQueryHandler` | 200 | 404 |
| PUT | `/api/users/{id}` | `UpdateUserCommand` | `UpdateUserCommandHandler` | 200 | 500 when missing |
| DELETE | `/api/users/{id}` | `DeleteUserCommand` | `DeleteUserHandler` | 204 | 404 |

## Request flow

### Command flow – POST /api/users

{{fig:create_flow|Figure 3.2 – Sequence of a Create User request through MediatR, the pipeline, SQL Server, RabbitMQ and Redis.}}

1. The client posts JSON `{ "name", "email", "phone", "dateOfBirth" }`.
2. Model binding creates a `CreateUserCommand`; `[ApiController]` returns 400 automatically if the JSON is malformed.
3. `_mediator.Send(command)` resolves `IRequestHandler<CreateUserCommand, User>` and wraps it in all registered `IPipelineBehavior<CreateUserCommand, User>`s.
4. Behaviors run in registration order: Exception → Logging → Validator → Caching (skipped – not `ICacheable`) → Performance.
5. The handler saves, publishes the message, invalidates the cache.
6. The response travels back out through the behaviors (Performance logs the elapsed time, Logging logs "Handled").
7. The controller returns `201 Created` with a `Location: /api/users/{id}` header.

### Query flow – GET /api/users

{{fig:get_flow|Figure 3.3 – Sequence of a Get Users request with rate limiting and cache-aside. On a cache hit the handler is never called.}}

### Sample HTTP requests

```http
POST https://localhost:7268/api/users
Content-Type: application/json

{
  "name": "Asha Rao",
  "email": "asha.rao@example.com",
  "phone": "+91-9876543210",
  "dateOfBirth": "1995-04-12"
}

### Response: 201 Created
### Location: https://localhost:7268/api/Users/1
{ "id": 1, "name": "Asha Rao", "email": "asha.rao@example.com",
  "phone": "+91-9876543210", "dateOfBirth": "1995-04-12" }

GET    https://localhost:7268/api/users
GET    https://localhost:7268/api/users/1
PUT    https://localhost:7268/api/users/1      (same JSON body as POST)
DELETE https://localhost:7268/api/users/1
```

## Architecture diagrams – write side vs. read side

At level 3, the read side gets its own store which is updated asynchronously from events:

```text
             +-------------------- WRITE SIDE --------------------+
 Command --> | Handler --> Domain model --> SQL Server (normalised) |
             |                       \--> Outbox --> RabbitMQ      |
             +-----------------------------------|----------------+
                                                 v  UserCreated / UserUpdated
             +-------------------- READ SIDE ---------------------+
 Query   --> | Handler --> Read DB (denormalised: Redis/Mongo/ES) |
             |            ^-- Projector (consumer) updates it      |
             +----------------------------------------------------+
```

This brings **eventual consistency**: just after a write, the read model may briefly show old data. That is the main trade-off of full CQRS.

## Pros and cons

| Pros | Cons |
|---|---|
| Single Responsibility – one small handler per use case | More files and types (request + handler + validator per use case) |
| Reads and writes can be optimised and scaled independently | Indirection – "Go to definition" on `Send()` doesn't jump to the handler |
| Cross-cutting concerns plug in via pipeline behaviors | Overkill for tiny CRUD apps |
| Easier unit testing – handler needs only its own dependencies | With separate read stores: eventual consistency and sync complexity |
| Clear, intention-revealing names in the codebase | Team must agree on conventions (folder structure, naming) |
| Fits naturally with events, DDD and microservices | Can be misused to hide large "god handlers" |

### When to use / not to use

- ✅ Complex domains with distinct read and write requirements, high read:write ratio, collaborative domains, systems that publish events.
- ❌ Simple CRUD with no business rules, prototypes, very small teams where indirection costs more than it saves.

## Interview questions – CQRS

<div class="qa" markdown="1">
<div class="q">Q1. What is CQRS and how is it different from CQS?</div>
CQS is a method-level rule: a method either returns data or changes state. CQRS applies the same idea at architectural level: separate *models*, handlers and optionally *stores* for writes and reads.
</div>

<div class="qa" markdown="1">
<div class="q">Q2. Does CQRS require two databases?</div>
No. Separate classes and handlers against one database is already CQRS (level 1). Separate stores are an optional step for scale, at the cost of eventual consistency.
</div>

<div class="qa" markdown="1">
<div class="q">Q3. Can a command return a value?</div>
Strictly, no. Pragmatically, returning the new Id or the created resource is common and accepted (this repo returns `User`). What a command must not do is act as a query for unrelated data.
</div>

<div class="qa" markdown="1">
<div class="q">Q4. Is CQRS the same as Event Sourcing?</div>
No. They combine well (events feed the read model) but are independent. You can do CQRS with plain state storage, as this project does.
</div>

<div class="qa" markdown="1">
<div class="q">Q5. How do you handle eventual consistency for the UI?</div>
Return the created resource from the command, use optimistic UI updates, poll or push (SignalR) when the read model catches up, or read your own writes from the write store for that user.
</div>

<div class="qa" markdown="1">
<div class="q">Q6. Where do you put validation in CQRS?</div>
Input validation runs before the handler (FluentValidation + a validation pipeline behavior). Business invariants live in the domain model / handler.
</div>

<div class="qa" markdown="1">
<div class="q">Q7. Why use MediatR for CQRS?</div>
It decouples controllers from handlers (they only know `IMediator`), discovers handlers automatically, and provides a pipeline for cross-cutting concerns. CQRS itself does not need MediatR; you can call handlers directly (as `UsersController - Copy (2).cs` did).
</div>
