# OpenAPI / Swagger

## Definitions

<div class="def" markdown="1">
**OpenAPI Specification (OAS)** is a language-agnostic JSON/YAML description of an HTTP API: paths, operations, parameters, request/response schemas, security schemes and examples. Current versions: 3.0, 3.1 (full JSON Schema alignment). **Swagger** is the original name of the specification (up to 2.0) and of the tooling around it (Swagger UI, Swagger Editor, Swagger Codegen).
</div>

What an OpenAPI document enables:

- Interactive documentation (Swagger UI, Redoc, Scalar).
- Client SDK generation (NSwag, Kiota, AutoRest, openapi-generator).
- **Import into Azure API Management** (APIM creates operations, schemas and a test console from it).
- Contract testing and linting (Spectral), mock servers, Power Platform custom connectors, Logic Apps HTTP + Swagger actions.

## In the project – Swashbuckle

```csharp
builder.Services.AddSwaggerGen();          // Program.cs
...
if (app.Environment.IsDevelopment())
{
    app.UseSwagger();                      // /swagger/v1/swagger.json
    app.UseSwaggerUI();                    // /swagger
}
```

The JWT security definition is written but commented out. Here is a complete, working version for Swashbuckle with Microsoft.OpenApi 2.x/3.x (the package version in the project):

```csharp
builder.Services.AddSwaggerGen(o =>
{
    o.SwaggerDoc("v1", new OpenApiInfo
    {
        Title = "Users API", Version = "v1",
        Description = "Employee/User CRUD – CQRS, MediatR, Redis cache, Service Bus events",
        Contact = new OpenApiContact { Name = "Integration Team", Email = "integration@contoso.com" }
    });

    o.AddSecurityDefinition("Bearer", new OpenApiSecurityScheme
    {
        Type = SecuritySchemeType.Http,
        Scheme = "bearer",
        BearerFormat = "JWT",
        Description = "Paste the token from POST /api/auth/login"
    });
    o.AddSecurityRequirement(document => new OpenApiSecurityRequirement
    {
        [new OpenApiSecuritySchemeReference("Bearer", document)] = []
    });

    // XML comments: <GenerateDocumentationFile>true</GenerateDocumentationFile> in the csproj
    var xml = Path.Combine(AppContext.BaseDirectory, $"{typeof(Program).Assembly.GetName().Name}.xml");
    o.IncludeXmlComments(xml);
});
```

<div class="tip" markdown="1">
**Why the commented code no longer compiles.** Microsoft.OpenApi 2.0+ (used by Swashbuckle 10+) removed `OpenApiReference`. A requirement now references a scheme with `OpenApiSecuritySchemeReference`, and `AddSecurityRequirement` takes a function of the document. Spotting breaking changes like this during upgrades is a good modernization story.
</div>

## Documenting endpoints

```csharp
/// <summary>Creates a user / employee.</summary>
/// <response code="201">Created; Location header points to the new resource.</response>
/// <response code="400">Validation failed (ProblemDetails).</response>
[HttpPost]
[ProducesResponseType<User>(StatusCodes.Status201Created)]
[ProducesResponseType<ValidationProblemDetails>(StatusCodes.Status400BadRequest)]
[Consumes("application/json")]
public async Task<IActionResult> CreateUser(CreateUserCommand command) { ... }
```

For minimal APIs: `.WithName()`, `.WithSummary()`, `.WithDescription()`, `.Produces<T>(201)`, `.ProducesValidationProblem()`, or `TypedResults` (metadata is inferred).

## Built-in OpenAPI in .NET 9/10

ASP.NET Core now generates OpenAPI documents itself (`Microsoft.AspNetCore.OpenApi`). The project's template line `//builder.Services.AddOpenApi();` is that feature:

```csharp
builder.Services.AddOpenApi(o =>
{
    o.AddDocumentTransformer((doc, ctx, ct) =>
    {
        doc.Info.Title = "Users API";
        return Task.CompletedTask;
    });
});
app.MapOpenApi();                                    // /openapi/v1.json
app.MapScalarApiReference();                         // Scalar.AspNetCore UI (optional)
```

Build-time generation (`Microsoft.Extensions.ApiDescription.Server`) writes the JSON file during `dotnet build`. You can publish it as a pipeline artifact and import it into APIM.

## Design-first vs. code-first

| Code-first (project today) | Design-first / contract-first |
|---|---|
| Spec generated from controllers | Spec written and reviewed first (YAML), then code generated or validated against it |
| Fast for a single team | Best for integration programs with many consumers and partners |
| Risk: accidental breaking changes | Consumers can start against a mock (APIM mock-response policy) in parallel |
| Guard with: spec diff in CI (`oasdiff`), Spectral lint | Guard with: contract tests, PR review of the spec |

As an Integration Tech Lead, recommend **design-first for external/partner APIs** and code-first + CI spec diff for internal APIs.

## OpenAPI in the Azure toolchain

```bash
# import / update an API in APIM from the running app's spec
az apim api import --resource-group rg-integration --service-name apim-contoso \
  --api-id users-api --path users --specification-format OpenApiJson \
  --specification-url https://users-api.azurewebsites.net/swagger/v1/swagger.json

# generate a typed C# client for a consumer
dotnet tool install --global Microsoft.OpenApi.Kiota
kiota generate -l CSharp -d swagger.json -c UsersClient -n Contoso.Users.Client -o ./Client
```

Logic Apps and Power Automate can call the API through a **custom connector** built from the same OpenAPI file.

## Swagger in production?

Usually disabled or protected, as the project does with `IsDevelopment()`. In APIM-fronted systems the **developer portal** is the public documentation, generated from the imported spec, with subscription-key self-service.
