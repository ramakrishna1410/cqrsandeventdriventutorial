# OAuth 2.0, JWT and API Security

## Vocabulary

| Term | Meaning |
|---|---|
| **Authentication (AuthN)** | Who are you? (verify identity) |
| **Authorization (AuthZ)** | What are you allowed to do? (roles, scopes, policies) |
| **OAuth 2.0** | *Delegated authorization* framework (RFC 6749): a client obtains an **access token** from an **authorization server** to call a **resource server** (API) |
| **OpenID Connect (OIDC)** | Identity layer on top of OAuth 2.0 – adds the **id_token** and `/userinfo` |
| **JWT** (RFC 7519) | Compact signed token `header.payload.signature` (Base64Url); used as an access token / id token |
| **Scope** | Delegated permission granted to an app on behalf of a user (`Users.Read`) – claim `scp` |
| **App role** | Permission granted to a user or application (`Users.ReadWrite.All`) – claim `roles` |
| **Audience (`aud`)** | Which API the token is for; your API must reject tokens for other audiences |
| **Issuer (`iss`)** | Who minted the token (Entra ID tenant URL) |

## OAuth 2.0 flows – which one when

| Flow (grant) | Client | Use |
|---|---|---|
| **Authorization Code + PKCE** | SPA, mobile, web apps with a user | Default for anything with a signed-in user |
| **Client Credentials** | Daemon, background job, service-to-service | Azure Function calling Users.API; partner B2B integration |
| **On-Behalf-Of (OBO)** | API calling a downstream API as the user | Users.API → Microsoft Graph as the user |
| **Device Code** | CLI / TV without browser | Tools |
| Refresh token | Any | Renew access tokens without re-login |
| ~~Implicit~~, ~~ROPC (password)~~ | – | **Deprecated / avoid**. The project's demo login is effectively ROPC with hard-coded credentials |

{{fig:auth_code_pkce|Figure 5.1 – Authorization Code + PKCE for the SPA, with APIM validating the token before the API.}}

{{fig:client_credentials|Figure 5.2 – Client credentials: a background service calls the API with an app-only token.}}

## JWT anatomy

```text
eyJhbGciOiJSUzI1NiIsImtpZCI6IjEyMyJ9 . eyJpc3MiOiJodHRwczovL2xvZ2lu... . SflKxwRJSMeKKF2QT4...
            header                              payload (claims)                 signature
```

```json
{ "alg": "RS256", "kid": "abc123", "typ": "JWT" }
{
  "iss": "https://login.microsoftonline.com/<tenant-id>/v2.0",
  "aud": "api://users-api",
  "sub": "u-7f1c…", "oid": "…", "azp": "<client-id>",
  "scp": "Users.Read Users.Write",
  "roles": [ "Users.Admin" ],
  "iat": 1797000000, "nbf": 1797000000, "exp": 1797003600
}
```

- **HS256** (symmetric HMAC, shared secret, used in the project) vs. **RS256/ES256** (asymmetric: the identity provider signs with its private key and APIs validate with public keys from the JWKS endpoint `/.well-known/openid-configuration`). Use asymmetric keys in enterprises, so APIs never hold a signing secret.
- A JWT is **signed, not encrypted**: anyone can read the payload, so never put secrets or PII in it.
- Validate **signature, issuer, audience, lifetime (`exp`/`nbf`), algorithm**, then **scopes/roles**.

## JWT in the project

Token issuing (demo):

{{file:Users.API/Controllers/AuthController.cs#L22-76}}

Token validation:

{{file:Users.API/Program.cs#L65-82}}

How you critique it in an interview (lead-level answer):

| Observation | Risk | Production fix |
|---|---|---|
| Hard-coded `admin/admin123` | Credential leak, no user store | Delegate to **Microsoft Entra ID** (or Entra External ID / B2C for customers) |
| Symmetric key in `appsettings.json` and committed to git | Anyone with repo access can mint tokens | Asymmetric tokens from the IdP; secrets in **Key Vault**; rotate leaked keys |
| `[Authorize]` commented out on `UsersController` | API is anonymous | Require auth globally: `FallbackPolicy = RequireAuthenticatedUser()` |
| `DateTime.Now` for `expires` | Time-zone bugs | `DateTime.UtcNow` |
| No refresh tokens / revocation | Long sessions or frequent logins | Short-lived access tokens + refresh tokens from the IdP |
| No scope/role checks per operation | Any user can delete | Policies: `Users.Read` for GET, `Users.Write` for POST/PUT/DELETE |

## Microsoft Entra ID integration (Microsoft.Identity.Web)

```csharp
// Program.cs
builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddMicrosoftIdentityWebApi(builder.Configuration.GetSection("AzureAd"));

builder.Services.AddAuthorizationBuilder()
    .AddPolicy("Users.Read",  p => p.RequireScopeOrAppPermission(["Users.Read", "Users.Write"], ["Users.ReadWrite.All"]))
    .AddPolicy("Users.Write", p => p.RequireScopeOrAppPermission(["Users.Write"], ["Users.ReadWrite.All"]))
    .SetFallbackPolicy(new AuthorizationPolicyBuilder().RequireAuthenticatedUser().Build());
```

```json
"AzureAd": {
  "Instance": "https://login.microsoftonline.com/",
  "TenantId": "<tenant-guid>",
  "ClientId": "<users-api-app-registration-client-id>",
  "Audience": "api://users-api"
}
```

```csharp
[Authorize(Policy = "Users.Write")]
[HttpPost] public async Task<IActionResult> CreateUser(CreateUserCommand command) { ... }

[Authorize(Policy = "Users.Read")]
[HttpGet]  public async Task<IActionResult> GetUsers() { ... }
```

App registration steps: register **Users.API** → *Expose an API* (`api://users-api`, scopes `Users.Read`, `Users.Write`) → *App roles* (`Users.ReadWrite.All`, allowed member type Applications) → register client apps (SPA with redirect URI; daemon/Function) → grant permissions / admin consent.

### Service-to-service without secrets: managed identity

```csharp
// inside an Azure Function / App Service with a system-assigned managed identity
var credential = new DefaultAzureCredential();
var token = await credential.GetTokenAsync(new TokenRequestContext(["api://users-api/.default"]));
http.DefaultRequestHeaders.Authorization = new("Bearer", token.Token);
```

No client secret to store or rotate. The identity is granted the `Users.ReadWrite.All` app role on the Users.API registration.

## Securing APIs in depth – OWASP API Security Top 10 (2023)

| # | Risk | Mitigation in this stack |
|---|---|---|
| API1 | Broken Object Level Authorization (BOLA) | Check the caller owns/can access `users/{id}`, not just "is authenticated" |
| API2 | Broken Authentication | Entra ID, short-lived tokens, `validate-jwt` in APIM + API |
| API3 | Broken Object Property Level Authorization | DTOs; no mass assignment; hide sensitive fields |
| API4 | Unrestricted Resource Consumption | Rate limits/quotas (APIM, Redis limiter), paging limits, request size limits |
| API5 | Broken Function Level Authorization | Policies per operation (`Users.Write` for DELETE) |
| API6 | Unrestricted Access to Sensitive Business Flows | Bot protection, per-user quotas, CAPTCHA |
| API7 | Server-Side Request Forgery | Validate outbound URLs; egress restrictions (NSG/firewall) |
| API8 | Security Misconfiguration | HTTPS only, CORS allow-list (as in `ReactPolicy`), no Swagger in prod, security headers |
| API9 | Improper Inventory Management | APIM as API catalogue; retire old versions |
| API10 | Unsafe Consumption of APIs | Validate third-party responses; timeouts; TLS |

Other controls: TLS 1.2+, **mTLS / client certificates** for B2B partners (APIM `validate-client-certificate`), IP allow-lists, **WAF** on Front Door/Application Gateway, **private endpoints** so the backend is reachable only from APIM, input validation (FluentValidation), output encoding, secret scanning in pipelines.

## API keys vs. OAuth

| API key (APIM subscription key) | OAuth 2.0 access token |
|---|---|
| Identifies the **calling application/product**, for metering and quotas | Identifies **user and/or app** with scopes/roles, for authorization |
| Long-lived, shared secret | Short-lived, signed, revocable by policy |
| Fine for low-risk, internal or analytics use | Required for user data and enterprise security |

Typical APIM pattern: **both**. The subscription key does product/quota tracking and the JWT does authorization.

## CORS (the project's `ReactPolicy`)

CORS is a **browser** mechanism, not an API security boundary: it only stops other websites' JavaScript from reading responses. Allow-list exact origins (as the project does), never combine `AllowAnyOrigin` with credentials, and remember that server-to-server callers ignore CORS entirely.
