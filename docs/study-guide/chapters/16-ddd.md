# Domain-Driven Design (DDD) Overview

## What is DDD?

<div class="def" markdown="1">
**Domain-Driven Design** (Eric Evans, 2003) is an approach to software development that focuses on modelling the **core business domain** in code, in close collaboration with domain experts, using a shared **ubiquitous language**.
</div>

DDD has two halves:

| Strategic design (big picture) | Tactical design (building blocks) |
|---|---|
| Ubiquitous language | Entities |
| Bounded contexts | Value objects |
| Context maps (shared kernel, ACL, customer/supplier) | Aggregates & aggregate roots |
| Subdomains: core, supporting, generic | Domain events |
| | Repositories, factories, domain services |

**Bounded context** – an explicit boundary within which a model and its language are consistent. "User" in the *Identity* context (username, password, roles) is a different model from "Employee" in the *HR* context (name, DOB, phone) – exactly the split between `UserAuthorization` and `User` in this repo.

## Anemic vs. rich domain model

The project's `User` is **anemic**: public setters, no behaviour, all rules in handlers/validators.

```csharp
public class User                     // anemic – a data bag
{
    public int Id { get; set; }
    public string Name { get; set; }
    public string Email { get; set; }
    public string Phone { get; set; }
    public string DateOfBirth { get; set; }
}
```

That is perfectly fine for CRUD. When business rules grow, a **rich model** protects its own invariants. The rest of this chapter refactors `User` into a DDD-style `Employee`.

## Entities

<div class="def" markdown="1">
An **entity** is an object defined by its **identity**, which stays the same while its attributes change. Two employees with the same name are still different employees.
</div>

```csharp
public abstract class Entity<TId> where TId : notnull
{
    public TId Id { get; protected set; } = default!;
    private readonly List<IDomainEvent> _events = new();
    public IReadOnlyCollection<IDomainEvent> DomainEvents => _events.AsReadOnly();
    protected void Raise(IDomainEvent e) => _events.Add(e);
    public void ClearDomainEvents() => _events.Clear();

    public override bool Equals(object? obj) =>
        obj is Entity<TId> other && GetType() == other.GetType() && Id.Equals(other.Id);
    public override int GetHashCode() => Id.GetHashCode();
}
```

## Value Objects

<div class="def" markdown="1">
A **value object** is defined only by its **values**, has no identity, and is **immutable**. Two `Email("a@b.com")` instances are equal. Value objects validate themselves so an invalid one can never exist.
</div>

```csharp
public sealed record Email
{
    public string Value { get; }
    private Email(string value) => Value = value;

    public static Email Create(string value)
    {
        if (string.IsNullOrWhiteSpace(value) || !value.Contains('@'))
            throw new DomainException($"'{value}' is not a valid email.");
        return new Email(value.Trim().ToLowerInvariant());
    }
    public override string ToString() => Value;
}

public sealed record Phone
{
    public string Value { get; }
    private Phone(string v) => Value = v;
    public static Phone Create(string v) =>
        Regex.IsMatch(v ?? "", @"^\+?[0-9\- ]{7,15}$") ? new Phone(v!) : throw new DomainException("Invalid phone.");
}
```

C# `record` gives value equality and immutability for free. Also prefer `DateOnly DateOfBirth` over `string` – the type system then rules out invalid dates (the repo stores DOB as `nvarchar(max)`).

EF Core mapping of value objects:

```csharp
modelBuilder.Entity<Employee>(b =>
{
    b.Property(e => e.Email).HasConversion(v => v.Value, v => Email.Create(v)).HasMaxLength(256);
    b.HasIndex(e => e.Email).IsUnique();
    b.Property(e => e.Phone).HasConversion(v => v.Value, v => Phone.Create(v)).HasMaxLength(20);
    b.Property(e => e.Name).HasMaxLength(50);
    // or: b.ComplexProperty(e => e.Address);  (EF Core 8+ complex types)
});
```

| Entity | Value object |
|---|---|
| Has identity (Id) | No identity |
| Mutable over its lifetime | Immutable – replace, don't modify |
| Equality by Id | Equality by all values |
| `Employee`, `Order` | `Email`, `Phone`, `Money`, `Address`, `DateRange` |

## Aggregates

<div class="def" markdown="1">
An **aggregate** is a cluster of entities and value objects treated as **one unit for data changes**. It has a single entry point – the **aggregate root** – and enforces all invariants inside its boundary. Outside objects may only hold references to the root (by Id).
</div>

{{fig:ddd_aggregate|Figure 16.1 – The Employee aggregate: root entity, value objects, child entity, raised event, and a repository that loads/saves the whole aggregate.}}

```csharp
public sealed class Employee : Entity<int>          // aggregate root
{
    public string Name { get; private set; } = default!;
    public Email Email { get; private set; } = default!;
    public Phone Phone { get; private set; } = default!;
    public DateOnly DateOfBirth { get; private set; }

    private Employee() { }                           // for EF Core

    public static Employee Register(string name, Email email, Phone phone, DateOnly dob, DateOnly today)
    {
        if (string.IsNullOrWhiteSpace(name)) throw new DomainException("Name is required.");
        if (dob > today.AddYears(-18)) throw new DomainException("Employee must be 18+.");

        var e = new Employee { Name = name.Trim(), Email = email, Phone = phone, DateOfBirth = dob };
        e.Raise(new EmployeeRegistered(email.Value));
        return e;
    }

    public void ChangeContact(Email email, Phone phone)
    {
        if (Email == email && Phone == phone) return;     // value equality
        Email = email; Phone = phone;
        Raise(new EmployeeContactChanged(Id, email.Value));
    }
}
```

Aggregate design rules (Vaughn Vernon):

1. Protect true invariants inside the aggregate boundary.
2. Design **small** aggregates.
3. Reference other aggregates **by identity only** (`ManagerId`, not `Manager`).
4. Use **eventual consistency** (domain events) between aggregates – modify one aggregate per transaction.

Repository per aggregate root:

```csharp
public interface IEmployeeRepository
{
    Task<Employee?> GetAsync(int id, CancellationToken ct);
    void Add(Employee employee);
    void Remove(Employee employee);
}
```

The command handler becomes very thin – it orchestrates, the domain decides:

```csharp
public async Task<int> Handle(RegisterEmployeeCommand c, CancellationToken ct)
{
    var employee = Employee.Register(c.Name, Email.Create(c.Email), Phone.Create(c.Phone),
                                     DateOnly.Parse(c.DateOfBirth), DateOnly.FromDateTime(DateTime.Today));
    _repository.Add(employee);
    await _unitOfWork.SaveChangesAsync(ct);     // dispatches EmployeeRegistered after commit
    return employee.Id;
}
```

## Domain events in DDD

Domain events (chapter 12) are a first-class DDD building block: they capture *facts* the business cares about (`EmployeeRegistered`, `EmployeeContactChanged`) and allow other aggregates to react with eventual consistency.

```csharp
public interface IDomainEvent : INotification { }                 // reuse MediatR for dispatch
public sealed record EmployeeRegistered(string Email) : IDomainEvent;
public sealed record EmployeeContactChanged(int EmployeeId, string Email) : IDomainEvent;
```

## Other building blocks

- **Domain service** – logic that doesn't belong to one entity (`SalaryCalculator`, `EmailUniquenessChecker`).
- **Factory** – complex creation logic (`Employee.Register`).
- **Specification** – reusable query/business predicates.
- **Anti-corruption layer (ACL)** – translate another context's model so it doesn't leak into yours.

## How DDD, CQRS and events fit together

- **Commands** load an aggregate, call a method on it, save it → aggregate raises **domain events**.
- **Domain events** update other aggregates or produce **integration events** (via Outbox) for other bounded contexts.
- **Queries** bypass the domain model entirely and read optimised projections/DTOs (often cached).
