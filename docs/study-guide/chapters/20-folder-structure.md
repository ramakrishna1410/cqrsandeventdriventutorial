# Folder Structure

## Current repository layout

```text
cqrsandeventdriventutorial/
├── Users.API.slnx                          # solution (new XML .slnx format)
├── .gitignore
├── Users.API/                              # ASP.NET Core Web API
│   ├── Program.cs                          # composition root: DI, pipeline, middleware
│   ├── Users.API.csproj
│   ├── Users.API.http                      # HTTP requests for VS / VS Code REST client
│   ├── appsettings.json / appsettings.Development.json
│   ├── RateLimitServce.cs                  # Redis-based rate limiter
│   ├── Behaviors/                          # MediatR pipeline behaviors
│   │   ├── ExceptionBehavior.cs
│   │   ├── LoggingBehavior.cs
│   │   ├── ValidatorBehavior.cs
│   │   ├── CachingBehavior.cs
│   │   └── PerformanceBehavior.cs
│   ├── Caching/
│   │   └── ICacheable.cs                   # marker interface for cacheable queries
│   ├── Controllers/
│   │   ├── AuthController.cs               # JWT login
│   │   ├── UsersController.cs              # CRUD via IMediator
│   │   ├── UsersController - Copy.cs       # reference: service-layer version
│   │   └── UsersController - Copy (2).cs   # reference: direct handler version
│   ├── Data/
│   │   └── AppDBContext.cs
│   ├── DTOs/
│   │   └── LoginRequest.cs
│   ├── Events/
│   │   └── UserCreatedEvent.cs             # domain event (INotification)
│   ├── EventHandlers/
│   │   ├── UserCreatedEventHandler.cs
│   │   └── UserAuditHandler.cs
│   ├── Features/
│   │   └── Users/
│   │       ├── Commands/
│   │       │   ├── CreateUser/             # command + handler + validator (+ reference copies)
│   │       │   ├── UpdateUser/
│   │       │   └── DeleteUser/
│   │       └── Queries/
│   │           ├── GetUsers/
│   │           └── GetUserById/
│   ├── Messaging/
│   │   ├── RabbitMqPublisher.cs            # producer
│   │   └── UserCreatedMessage.cs           # integration event contract
│   ├── Migrations/                         # EF Core migrations
│   ├── Models/
│   │   ├── User.cs
│   │   └── UserAuthorization.cs
│   ├── Properties/
│   │   ├── launchSettings.json
│   │   └── PublishProfiles/                # Azure Web Deploy profile
│   └── Services/
│       ├── IUserService.cs / UserService.cs     # reference: service layer
│       └── IRateLimitService.cs
└── Users.Consumer/                         # Worker Service
    ├── Program.cs                          # AddHostedService<Worker>()
    ├── Worker.cs                           # RabbitMQ consumer
    ├── Consumer/
    │   └── UserCreatedMessage.cs           # consumer-side copy of the contract
    ├── appsettings.json
    └── Users.Consumer.csproj
```

## Why "Features/…/UseCase" (vertical slices)?

Everything needed to understand *Create User* is in one folder:

```text
Features/Users/Commands/CreateUser/
├── CreateUserCommand.cs            # input
├── CreateUserCommandHandler.cs     # logic
└── CreateUserCommandValidator.cs   # rules
```

Benefits: high cohesion, easy to find, easy to delete a feature, small merge conflicts, new developers navigate by business capability.

## Recommended structure for a growing system (Clean Architecture + CQRS)

```text
src/
├── Users.Domain/                     # no dependencies
│   ├── Employees/ Employee.cs, Email.cs, Phone.cs, Events/EmployeeRegistered.cs
│   ├── Abstractions/ Entity.cs, IDomainEvent.cs, DomainException.cs
│   └── Repositories/ IEmployeeRepository.cs
├── Users.Application/                # depends on Domain
│   ├── Abstractions/ ICacheable.cs, IMessagePublisher.cs, IUnitOfWork.cs
│   ├── Behaviors/ Logging, Validation, Exception, Caching, Performance
│   └── Employees/
│       ├── Commands/ RegisterEmployee/, UpdateEmployee/, DeleteEmployee/
│       ├── Queries/  GetEmployees/, GetEmployeeById/  (+ EmployeeDto)
│       └── EventHandlers/
├── Users.Infrastructure/             # depends on Application + Domain
│   ├── Persistence/ AppDbContext.cs, Configurations/, Migrations/, Repositories/
│   ├── Caching/ RedisRateLimitService.cs
│   ├── Messaging/ RabbitMqPublisher.cs, Outbox/
│   └── DependencyInjection.cs        # AddInfrastructure(this IServiceCollection, IConfiguration)
├── Users.Contracts/                  # shared integration-event contracts (NuGet)
│   └── UserCreatedMessage.cs
├── Users.API/                        # depends on Application + Infrastructure
│   ├── Controllers/ or Endpoints/
│   ├── ExceptionHandlers/
│   └── Program.cs
└── Users.Consumer/                   # depends on Contracts (+ Application if needed)
tests/
├── Users.Domain.Tests/
├── Users.Application.Tests/
└── Users.API.IntegrationTests/
docker-compose.yml
```

| Project | References | Contains |
|---|---|---|
| Domain | – | Entities, value objects, aggregates, domain events, repository interfaces |
| Application | Domain | Use cases (commands/queries/handlers), behaviors, validators, DTOs, interfaces for infrastructure |
| Infrastructure | Application, Domain | EF Core, Redis, RabbitMQ, e-mail, file storage implementations |
| API | Application, Infrastructure | HTTP endpoints, auth, middleware, composition root |
| Contracts | – | Message classes shared with other services |
