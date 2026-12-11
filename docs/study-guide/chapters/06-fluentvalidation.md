# FluentValidation

## What and why

<div class="def" markdown="1">
**FluentValidation** is a .NET library for building strongly-typed validation rules with a fluent, lambda-based API. Rules live in a separate `AbstractValidator<T>` class instead of attributes on the model.
</div>

| Data annotations (`[Required]`, `[EmailAddress]`) | FluentValidation |
|---|---|
| Rules mixed into the model | Rules in a separate, testable class |
| Limited conditional logic | `When`, `Unless`, `DependentRules`, custom predicates |
| Async rules awkward | `MustAsync` (e.g. check DB for unique email) |
| Works with MVC model state | Works anywhere: MediatR pipeline, consumers, background jobs |

Package used: `FluentValidation.DependencyInjectionExtensions` 12.2.0 (includes the core `FluentValidation` package).

## The project's validator

{{file:Users.API/Features/Users/Commands/CreateUser/CreateUserCommandValidator.cs}}

Registration – scans the assembly for every `AbstractValidator<T>` and registers it as `IValidator<T>` (scoped by default):

```csharp
builder.Services.AddValidatorsFromAssemblyContaining<CreateUserCommandValidator>();
```

The `ValidatorBehavior` (chapter 5) receives `IEnumerable<IValidator<CreateUserCommand>>` and runs them before the handler.

## A complete validator for the Employee/User model

```csharp
public class CreateUserCommandValidator : AbstractValidator<CreateUserCommand>
{
    public CreateUserCommandValidator(AppDBContext db)
    {
        RuleFor(x => x.Name)
            .NotEmpty().WithMessage("Name is required.")
            .MaximumLength(50)
            .Matches(@"^[\p{L} .'-]+$").WithMessage("Name contains invalid characters.");

        RuleFor(x => x.Email)
            .Cascade(CascadeMode.Stop)               // stop at the first failing rule
            .NotEmpty()
            .EmailAddress()
            .MustAsync(async (email, ct) => !await db.Users.AnyAsync(u => u.Email == email, ct))
            .WithMessage("Email '{PropertyValue}' is already registered.");

        RuleFor(x => x.Phone)
            .NotEmpty()
            .Matches(@"^\+?[0-9\- ]{7,15}$").WithMessage("Phone must be 7–15 digits.");

        RuleFor(x => x.DateOfBirth)
            .NotEmpty()
            .Must(BeAValidDate).WithMessage("DateOfBirth must be in yyyy-MM-dd format.")
            .Must(BeAtLeast18).WithMessage("Employee must be at least 18 years old.");
    }

    private static bool BeAValidDate(string value) =>
        DateOnly.TryParseExact(value, "yyyy-MM-dd", out _);

    private static bool BeAtLeast18(string value) =>
        DateOnly.TryParseExact(value, "yyyy-MM-dd", out var dob) &&
        dob <= DateOnly.FromDateTime(DateTime.Today).AddYears(-18);
}
```

And for updates (reusing rules with `Include`):

```csharp
public class UpdateUserCommandValidator : AbstractValidator<UpdateUserCommand>
{
    public UpdateUserCommandValidator()
    {
        RuleFor(x => x.Id).GreaterThan(0);
        RuleFor(x => x.Name).NotEmpty().MaximumLength(50);
        RuleFor(x => x.Email).NotEmpty().EmailAddress();
        RuleFor(x => x.Phone).NotEmpty();
        RuleFor(x => x.DateOfBirth).NotEmpty();
    }
}
```

## Common rules cheat-sheet

| Rule | Example |
|---|---|
| Null/empty | `NotNull()`, `NotEmpty()`, `Empty()` |
| Length | `Length(2, 50)`, `MinimumLength(2)`, `MaximumLength(50)` |
| Comparison | `GreaterThan(0)`, `InclusiveBetween(18, 60)`, `LessThanOrEqualTo(x => x.Max)` |
| Format | `EmailAddress()`, `Matches(regex)`, `CreditCard()`, `IsInEnum()` |
| Custom | `Must(predicate)`, `MustAsync(asyncPredicate)`, `Custom((v, ctx) => ...)` |
| Conditional | `.When(x => x.IsManager)`, `.Unless(...)` |
| Collections | `RuleForEach(x => x.Addresses).SetValidator(new AddressValidator())` |
| Messages | `.WithMessage("...")`, `.WithErrorCode("E001")`, `.WithName("Date of birth")` |
| Severity | `.WithSeverity(Severity.Warning)` |

## Validation result and the exception

```csharp
ValidationResult result = await validator.ValidateAsync(command);
if (!result.IsValid)
    foreach (var f in result.Errors)
        Console.WriteLine($"{f.PropertyName}: {f.ErrorMessage}");

// or throw directly
await validator.ValidateAndThrowAsync(command);   // throws ValidationException
```

Sample 400 response body once mapped via `IExceptionHandler` (chapter 5):

```json
{
  "type": "https://tools.ietf.org/html/rfc9110#section-15.5.1",
  "title": "One or more validation errors occurred.",
  "status": 400,
  "errors": {
    "Email": [ "Invalid email format." ],
    "Name":  [ "Name is required." ]
  }
}
```

## Testing validators

```csharp
using FluentValidation.TestHelper;

[Fact]
public void Empty_name_fails()
{
    var v = new CreateUserCommandValidator();
    var r = v.TestValidate(new CreateUserCommand { Name = "", Email = "a@b.com", Phone = "1", DateOfBirth = "1990-01-01" });
    r.ShouldHaveValidationErrorFor(x => x.Name).WithErrorMessage("Name is required.");
    r.ShouldNotHaveValidationErrorFor(x => x.Email);
}
```

## Input validation vs. business rules

- **Input validation** (format, required, length) → FluentValidation in the pipeline. Fast, no side effects.
- **Business invariants** (an employee can't be their own manager; can't delete a user with open orders) → domain model / handler, because they need the current state and must hold under concurrency.
- A DB unique index is still required for "email must be unique": a `MustAsync` check is subject to race conditions between two simultaneous requests.
