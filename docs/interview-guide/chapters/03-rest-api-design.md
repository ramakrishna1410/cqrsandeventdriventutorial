# REST API Design

## REST in one paragraph

<div class="def" markdown="1">
**REST** (Representational State Transfer, Roy Fielding 2000) is an architectural style for networked APIs built on these constraints: **client–server**, **stateless** requests, **cacheable** responses, a **uniform interface** (resources identified by URIs and manipulated through representations with standard HTTP methods), a **layered system** (gateways, proxies) and optional code-on-demand.
</div>

Richardson Maturity Model: Level 0 (one endpoint, RPC over HTTP) → Level 1 (resources) → Level 2 (HTTP verbs and status codes, which is where most "REST" APIs sit, including this project) → Level 3 (hypermedia / HATEOAS).

## Resource and URI design

| Guideline | Good | Avoid |
|---|---|---|
| Nouns, plural | `/api/users`, `/api/users/42` | `/api/getUsers`, `/api/user/delete/42` |
| Hierarchy for ownership | `/api/users/42/addresses` | `/api/addressesForUser?id=42` |
| Lower-case, hyphens | `/api/employee-roles` | `/api/EmployeeRoles` |
| Filtering/sorting/paging in query | `/api/users?country=IN&sort=-createdAt&page=2&pageSize=50` | separate endpoints per filter |
| Actions that aren't CRUD | `POST /api/users/42/deactivate` (sub-resource) | `GET /api/deactivateUser?id=42` |
| Versioning | `/api/v1/users` or header `api-version: 2026-01-01` | breaking changes without a version |

## HTTP methods and idempotency

| Method | Purpose | Safe | Idempotent | Project endpoint |
|---|---|---|---|---|
| GET | Read | ✔ | ✔ | `GET /api/users`, `GET /api/users/{id}` |
| POST | Create / non-idempotent action | ✘ | ✘ | `POST /api/users` |
| PUT | Replace whole resource | ✘ | ✔ | `PUT /api/users/{id}` |
| PATCH | Partial update (JSON Patch / Merge Patch) | ✘ | ✘ (can be) | – |
| DELETE | Remove | ✘ | ✔ | `DELETE /api/users/{id}` |
| HEAD / OPTIONS | Metadata / CORS preflight | ✔ | ✔ | – |

**Making POST safe to retry**: accept an `Idempotency-Key` header, store `key → response` (Redis, 24 h). On a repeat, return the stored response instead of creating a duplicate. This is essential when APIM, Logic Apps or clients retry after timeouts.

```csharp
app.MapPost("/api/users", async (CreateUserCommand cmd, HttpRequest req, IDistributedCache cache, ISender s) =>
{
    var key = req.Headers["Idempotency-Key"].ToString();
    if (!string.IsNullOrEmpty(key) && await cache.GetStringAsync($"idem:{key}") is { } prior)
        return Results.Content(prior, "application/json", statusCode: 201);
    var user = await s.Send(cmd);
    if (!string.IsNullOrEmpty(key))
        await cache.SetStringAsync($"idem:{key}", JsonSerializer.Serialize(user),
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromHours(24) });
    return Results.Created($"/api/users/{user.Id}", user);
});
```

## Status codes you must use correctly

| Code | When | Project today | Recommended |
|---|---|---|---|
| 200 OK | Successful GET/PUT with body | GET, PUT | ✔ |
| 201 Created + `Location` | Resource created | `CreatedAtAction(nameof(GetUserById)…)` ✔ | ✔ |
| 202 Accepted | Async processing started (return a status URL) | – | Long-running imports |
| 204 No Content | Success without body | DELETE ✔ | ✔ |
| 400 Bad Request | Validation failure | 500 (unmapped `ValidationException`) ✘ | Map to 400 `ValidationProblemDetails` |
| 401 Unauthorized | Missing/invalid token | from JwtBearer ✔ | ✔ |
| 403 Forbidden | Authenticated but not allowed | – | Policies/roles |
| 404 Not Found | Missing resource | GET/DELETE ✔, PUT returns 500 ✘ | Return 404 from PUT |
| 409 Conflict | Duplicate email, concurrency conflict | – | Unique index → 409 |
| 412 Precondition Failed | `If-Match` ETag mismatch | – | Optimistic concurrency |
| 415 / 422 | Wrong media type / semantic error | – | As needed |
| 429 Too Many Requests + `Retry-After` | Rate limit | `StatusCode(429, …)` ✔ | Add `Retry-After` |
| 500 / 502 / 503 / 504 | Server / upstream / unavailable / timeout | – | ProblemDetails, no stack traces |

## Error contract – RFC 9457 Problem Details

```json
{
  "type": "https://api.contoso.com/errors/validation",
  "title": "One or more validation errors occurred.",
  "status": 400,
  "instance": "/api/users",
  "traceId": "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01",
  "errors": { "Email": [ "Invalid email format." ] }
}
```

Use one error shape across all APIs and APIM policies, so consumers and Logic Apps can parse errors predictably.

## Paging, filtering, sorting

```csharp
public sealed record GetUsersPagedQuery(int Page = 1, int PageSize = 20, string? Search = null)
    : IRequest<PagedResult<UserDto>>;

public sealed record PagedResult<T>(IReadOnlyList<T> Items, int Page, int PageSize, int TotalCount);

// handler
var q = _context.Users.AsNoTracking();
if (!string.IsNullOrWhiteSpace(r.Search)) q = q.Where(u => u.Name.Contains(r.Search) || u.Email.Contains(r.Search));
var total = await q.CountAsync(ct);
var items = await q.OrderBy(u => u.Id).Skip((r.Page - 1) * r.PageSize).Take(r.PageSize)
                   .Select(u => new UserDto(u.Id, u.Name, u.Email)).ToListAsync(ct);
return new PagedResult<UserDto>(items, r.Page, r.PageSize, total);
```

For very large or fast-changing sets, prefer **keyset (cursor) paging**: `?after=1050&limit=50` → `WHERE Id > 1050 ORDER BY Id`.

## DTOs instead of entities

The project returns the EF entity `User` directly. At lead level, separate the **API contract** from the **persistence model**:

```csharp
public sealed record UserDto(int Id, string Name, string Email, string Phone, DateOnly DateOfBirth);
```

DTOs prevent over-posting, avoid leaking internal fields, and let the database evolve without breaking consumers.

## Concurrency – ETags

```csharp
// GET returns: ETag: "AAAAAAAAB9E="   (from a SQL rowversion column)
// PUT sends:   If-Match: "AAAAAAAAB9E="
// mismatch → 412 Precondition Failed (someone else updated the user first)
modelBuilder.Entity<User>().Property<byte[]>("RowVersion").IsRowVersion();
```

## Versioning

| Strategy | Example | Notes |
|---|---|---|
| URL segment | `/api/v2/users` | Most visible; easy in APIM |
| Query string | `/api/users?api-version=2.0` | Azure's own style |
| Header | `api-version: 2.0` / media type | Clean URLs; harder to test in a browser |

```csharp
// Asp.Versioning.Http / .Mvc
builder.Services.AddApiVersioning(o =>
{
    o.DefaultApiVersion = new ApiVersion(1, 0);
    o.AssumeDefaultVersionWhenUnspecified = true;
    o.ReportApiVersions = true;                        // api-supported-versions header
    o.ApiVersionReader = new UrlSegmentApiVersionReader();
});
```

Non-breaking changes (adding optional fields or endpoints) don't need a new version. Breaking changes (renaming or removing fields, changing types or semantics) do. Announce deprecation with a `Sunset` header and a migration window.

## API design checklist (use in design reviews)

- Resource names, verbs and status codes follow the guidelines.
- Consistent ProblemDetails errors with `traceId`.
- Pagination on every collection; maximum page size enforced.
- Idempotency for retried POSTs; ETags for concurrent updates.
- Versioning and deprecation policy defined.
- Auth scopes/roles per operation; no sensitive data in URLs (logs!).
- OpenAPI spec reviewed *before* implementation (contract-first) and linted (Spectral).
- Rate limits and quotas defined per consumer (APIM products).
- Correlation id propagated; SLOs (latency p95, error rate) agreed.
