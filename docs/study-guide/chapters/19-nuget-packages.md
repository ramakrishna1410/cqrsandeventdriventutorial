# NuGet Packages

## Users.API

{{file:Users.API/Users.API.csproj}}

| Package | Version | Purpose | Used in |
|---|---|---|---|
| `MediatR` | 15.0.0 | Mediator, requests, notifications, pipeline behaviors | Handlers, behaviors, controller |
| `FluentValidation.DependencyInjectionExtensions` | 12.2.0 | Validators + `AddValidatorsFromAssemblyContaining` | `CreateUserCommandValidator`, `ValidatorBehavior` |
| `Microsoft.EntityFrameworkCore` | 10.0.13 | ORM core | `AppDBContext` |
| `Microsoft.EntityFrameworkCore.SqlServer` | 10.0.13 | SQL Server provider (`UseSqlServer`) | `Program.cs` |
| `Microsoft.EntityFrameworkCore.Tools` | 10.0.13 | `Add-Migration`/`Update-Database` in Package Manager Console (design-time only, `PrivateAssets=all`) | Migrations |
| `Microsoft.Extensions.Caching.StackExchangeRedis` | 11.0.1 | `IDistributedCache` backed by Redis (`AddStackExchangeRedisCache`) | `CachingBehavior`, handlers, `RateLimitServce` |
| `RabbitMQ.Client` | 6.8.1 | AMQP client (`ConnectionFactory`, `IModel`) | `RabbitMqPublisher` |
| `Microsoft.AspNetCore.Authentication.JwtBearer` | 10.0.13 | JWT bearer authentication middleware | `Program.cs`, `AuthController` |
| `Swashbuckle.AspNetCore` | 11.0.1 | Swagger/OpenAPI generation + Swagger UI | `AddSwaggerGen`, `UseSwaggerUI` |
| `Microsoft.OpenApi` | 3.11.1 | OpenAPI object model (security scheme types) | commented Swagger JWT config |
| `Microsoft.Bcl.Cryptography`, `System.Security.Cryptography.Pkcs` | 10.0.x | Cryptography dependencies (typically pinned to resolve vulnerable transitive versions) | transitive |

`Microsoft.Extensions.Caching.Memory` (`IMemoryCache`) ships with the ASP.NET Core shared framework – no package needed.

## Users.Consumer

{{file:Users.Consumer/Users.Consumer.csproj}}

| Package | Purpose |
|---|---|
| `Microsoft.Extensions.Hosting` | Generic Host, `BackgroundService`, DI, logging, configuration |
| `RabbitMQ.Client` 6.8.1 | Consumer (`EventingBasicConsumer`, `BasicConsume`, `BasicAck`) |

## Install commands

```bash
# Users.API
dotnet add Users.API package MediatR --version 15.0.0
dotnet add Users.API package FluentValidation.DependencyInjectionExtensions --version 12.2.0
dotnet add Users.API package Microsoft.EntityFrameworkCore.SqlServer
dotnet add Users.API package Microsoft.EntityFrameworkCore.Tools
dotnet add Users.API package Microsoft.Extensions.Caching.StackExchangeRedis
dotnet add Users.API package RabbitMQ.Client --version 6.8.1
dotnet add Users.API package Microsoft.AspNetCore.Authentication.JwtBearer
dotnet add Users.API package Swashbuckle.AspNetCore

# Users.Consumer
dotnet add Users.Consumer package RabbitMQ.Client --version 6.8.1
```

Package Manager Console equivalent: `Install-Package MediatR -Version 15.0.0`.

## Useful additions (not in the repo yet)

| Package | Why |
|---|---|
| `StackExchange.Redis` | Direct Redis API: `INCR`, locks, Pub/Sub, Lua (comes transitively with the caching package) |
| `Microsoft.Extensions.Caching.Hybrid` | `HybridCache` – L1+L2 with stampede protection and tags |
| `Serilog.AspNetCore` | Structured logging (renders `{@Request}` nicely) |
| `Polly` / `Microsoft.Extensions.Http.Resilience` | Retries, circuit breakers, timeouts |
| `MassTransit.RabbitMQ` | High-level messaging with outbox, retries, sagas |
| `AspNetCore.HealthChecks.Redis`, `.RabbitMQ`, `.SqlServer` | Health checks |
| `OpenTelemetry.Extensions.Hosting` + instrumentations | Distributed tracing & metrics |
| `xunit`, `Moq`/`NSubstitute`, `FluentAssertions`, `Microsoft.EntityFrameworkCore.InMemory` | Unit tests |
| `Testcontainers.MsSql`, `Testcontainers.Redis`, `Testcontainers.RabbitMq` | Integration tests with real containers |
| `Microsoft.AspNetCore.Mvc.Testing` | `WebApplicationFactory` end-to-end API tests |

## Useful dotnet CLI commands

```bash
dotnet list package                  # list referenced packages
dotnet list package --outdated       # check for updates
dotnet list package --vulnerable     # security advisories
dotnet remove Users.API package Microsoft.OpenApi
dotnet restore
dotnet build
dotnet tool install --global dotnet-ef
```
