# Full Sample Project Walkthrough

This chapter ties everything together: how to run the solution, how each file participates, and a guided tour of a complete CRUD session for the **User / Employee** record (`Id, Name, Email, Phone, DateOfBirth`).

{{fig:full_system|Figure 18.1 – The complete system: API with MediatR pipeline, SQL Server, Redis, RabbitMQ and the consumer worker.}}

## Solution overview

{{file:Users.API.slnx}}

| Project | Type | Responsibility |
|---|---|---|
| `Users.API` | ASP.NET Core Web API (`Microsoft.NET.Sdk.Web`, net10.0) | REST endpoints, JWT login, CQRS with MediatR, pipeline behaviors, validation, Redis caching & rate limiting, EF Core persistence, publishes integration events |
| `Users.Consumer` | Worker Service (`Microsoft.NET.Sdk.Worker`, net10.0) | Background consumer of the `user-created` RabbitMQ queue |

## Prerequisites

- .NET 10 SDK, Visual Studio 2022/2026 or VS Code / Rider.
- SQL Server LocalDB (installed with Visual Studio) – or SQL Server in Docker.
- Docker Desktop for Redis and RabbitMQ.
- `dotnet-ef` tool: `dotnet tool install --global dotnet-ef`.

## Step-by-step: running locally

```bash
# 1. infrastructure
docker run -d --name redis    -p 6379:6379 redis:7
docker run -d --name rabbitmq -p 5672:5672 -p 15672:15672 rabbitmq:3-management

# 2. database (from the repository root)
dotnet ef database update --project Users.API

# 3. run the API   (https://localhost:7268, http://localhost:5046)
dotnet run --project Users.API --launch-profile https

# 4. run the consumer in a second terminal
dotnet run --project Users.Consumer

# 5. open Swagger UI
#    https://localhost:7268/swagger
```

## Configuration

`appsettings.json` (secrets replaced with placeholders – keep real values in *user-secrets* or a vault):

```json
{
  "Logging": { "LogLevel": { "Default": "Information", "Microsoft.AspNetCore": "Warning" } },
  "AllowedHosts": "*",
  "ConnectionStrings": {
    "DefaultConnection": "Server=(localdb)\\MSSQLLocalDB;Database=UsersAPI;TrustServerCertificate=true;Trusted_Connection=true;"
  },
  "Jwt": {
    "Key": "<at-least-32-character-secret>",
    "Issuer": "EMS",
    "Audience": "EMSUsers"
  }
}
```

```bash
dotnet user-secrets init --project Users.API
dotnet user-secrets set "Jwt:Key" "<long-random-secret>" --project Users.API
```

## Program.cs – composition root

{{file:Users.API/Program.cs#L51-140}}

Reading it top to bottom:

1. **Swagger + controllers** – `AddSwaggerGen`, `AddControllers`.
2. **EF Core** – `AddDbContext<AppDBContext>` with SQL Server.
3. **CORS** – policy `ReactPolicy` for the deployed React front-end.
4. **JWT authentication** – validates issuer, audience, lifetime and signing key from configuration.
5. **Messaging & services** – `RabbitMqPublisher` singleton, `IRateLimitService` scoped.
6. **Redis** – `AddStackExchangeRedisCache` → `IDistributedCache`.
7. **MediatR** – assembly scanning for handlers and notification handlers.
8. **FluentValidation** – assembly scanning for validators.
9. **Pipeline behaviors** in order: Exception, Logging, Validator, Caching, Performance.
10. **Middleware**: HTTPS redirection → CORS → Authentication → Authorization → Swagger (dev) → controllers.

## Data layer and migration

{{file:Users.API/Migrations/20261120053612_InitialDBCreation.cs#L11-28}}

```bash
dotnet ef migrations add InitialDBCreation --project Users.API
dotnet ef database update --project Users.API
```

## Authentication

{{file:Users.API/Controllers/AuthController.cs}}

{{file:Users.API/DTOs/LoginRequest.cs}}

The demo checks hard-coded credentials and issues a 1-hour HMAC-SHA256 JWT with `Name` and `Role` claims. `[Authorize]` is currently commented out on `UsersController`; uncomment it to require `Authorization: Bearer <token>`. In a real system credentials would be verified against a user store with hashed passwords (ASP.NET Core Identity, an identity provider such as Entra ID, Auth0 or Keycloak).

## Guided CRUD session

### 1. Login

```http
POST https://localhost:7268/api/auth/login
Content-Type: application/json

{ "username": "admin", "password": "admin123" }

→ 200 OK  { "token": "eyJhbGciOiJIUzI1NiIs..." }
```

### 2. Create an employee

```http
POST https://localhost:7268/api/users
Content-Type: application/json
Authorization: Bearer <token>

{ "name": "Asha Rao", "email": "asha.rao@example.com", "phone": "+91-9876543210", "dateOfBirth": "1995-04-12" }
```

What you observe:

| Where | What |
|---|---|
| API logs | `Handling CreateUserCommand…`, `CreateUserCommand took 85 ms`, `Handled CreateUserCommand` |
| SQL | new row in `dbo.Users` with Id = 1 |
| RabbitMQ UI | `user-created` queue briefly shows Ready/Unacked = 1 (if consumer is slow/stopped) |
| Consumer logs | `Received User Created Message`, `Id: 1`, `Name: Asha Rao`, … |
| Redis | `UsersApiusers_all` deleted |
| Response | `201 Created`, `Location: /api/Users/1` |

Invalid input (`"email": "not-an-email"`, `"name": ""`) → `ValidatorBehavior` throws `ValidationException`; the handler never runs and nothing is written to SQL or RabbitMQ.

### 3. List employees (cache-aside + rate limit)

```http
GET https://localhost:7268/api/users
```

- 1st call → `Cache Miss: users_all` → SQL query → stored in Redis for 5 minutes.
- 2nd call → `Cache Hit: users_all` → no SQL.
- 11th call within the window → `429 Too Many Requests`.

```text
redis-cli> KEYS *
1) "UsersApiusers_all"
2) "UsersApirate_limit:LocalUser"
redis-cli> GET UsersApirate_limit:LocalUser      # WRONGTYPE – IDistributedCache stores a hash
redis-cli> HGET UsersApirate_limit:LocalUser data
"3"
```

### 4. Get by id

```http
GET https://localhost:7268/api/users/1     → 200 OK  (or 404 if missing)
```

### 5. Update

```http
PUT https://localhost:7268/api/users/1
Content-Type: application/json

{ "name": "Asha R.", "email": "asha.r@example.com", "phone": "+91-9000000000", "dateOfBirth": "1995-04-12" }

→ 200 OK  (updated user);  Redis key users_all removed
```

### 6. Delete

```http
DELETE https://localhost:7268/api/users/1   → 204 No Content  (404 if not found)
```

## File-by-file responsibility map

| File | Pattern / concept | Chapter |
|---|---|---|
| `Controllers/UsersController.cs` | Thin controller, `IMediator.Send` | 3, 4 |
| `Controllers/AuthController.cs` | JWT issuing | 18 |
| `Features/.../CreateUserCommand.cs` + handler + validator | Command, FluentValidation, integration event, invalidation | 3, 6, 10, 14 |
| `Features/.../UpdateUser*`, `DeleteUser*` | Commands + invalidation | 3, 10 |
| `Features/.../GetUsers*`, `GetUserById*` | Queries, `ICacheable` | 3, 9 |
| `Behaviors/*.cs` | Pipeline behaviors | 5 |
| `Caching/ICacheable.cs` | Marker interface for cache-aside | 9 |
| `RateLimitServce.cs`, `Services/IRateLimitService.cs` | Redis rate limiting | 11 |
| `Events/UserCreatedEvent.cs`, `EventHandlers/*` | Domain events (`INotification`) | 12 |
| `Messaging/RabbitMqPublisher.cs`, `UserCreatedMessage.cs` | Producer, message contract | 14 |
| `Services/IUserService.cs`, `UserService.cs` | Original service layer (reference) | 2 |
| `* - Copy.cs` files | Earlier iterations kept as commented reference | 2, 3 |
| `Data/AppDBContext.cs`, `Migrations/*` | EF Core persistence | 2, 18 |
| `Users.Consumer/Worker.cs` | BackgroundService consumer with manual ACK | 14 |

## Evolution of the code (learning path)

| Stage | Code | Where to see it |
|---|---|---|
| 1. Service layer | Controller → `IUserService` | `UsersController - Copy.cs`, `UserService.cs` |
| 2. CQRS without MediatR | Controller injects `CreateUserCommandHandler` directly | `UsersController - Copy (2).cs`, `CreateUserCommandHandler - Copy.cs` |
| 3. CQRS with MediatR | `IRequest`/`IRequestHandler`, `IMediator.Send` | current `Features/` |
| 4. Behaviors + validation | Pipeline | `Behaviors/`, validator |
| 5. In-memory caching | `IMemoryCache` | commented code in `CachingBehavior.cs` and handlers |
| 6. Redis | `IDistributedCache`, rate limiting | `Program.cs`, `RateLimitServce.cs` |
| 7. Domain events | `INotification` | `Events/`, `EventHandlers/` |
| 8. Integration events | RabbitMQ producer/consumer | `Messaging/`, `Users.Consumer/` |

## Suggested exercises

1. Cache `GetUserByIdQuery` with key `user:{id}` and invalidate it in update/delete.
2. Map `ValidationException` → 400 and a new `NotFoundException` → 404 using `IExceptionHandler`.
3. Re-enable domain events and add a third handler that increments a Redis counter `stats:users:created`.
4. Replace `RateLimitServce` with the atomic `INCR` version and use the JWT user name as client id.
5. Make the queue durable, publish persistent messages with confirms, and add a DLQ.
6. Introduce `Users.Contracts` class library shared by both projects.
7. Implement the Outbox pattern and test it by stopping RabbitMQ during a POST.
8. Refactor `User` into a rich `Employee` aggregate with `Email`/`Phone` value objects and `DateOnly`.
9. Write unit tests for every handler and validator, and an integration test with Testcontainers (SQL, Redis, RabbitMQ).
