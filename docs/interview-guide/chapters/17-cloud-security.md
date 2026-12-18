# Cloud Security on Azure

## Principles

- **Zero Trust**: verify explicitly, use least privilege, assume breach.
- **Defence in depth**: identity → network → application → data → monitoring.
- **Shared responsibility**: with PaaS (App Service, Functions, APIM, Service Bus), Microsoft secures the platform; you secure identities, configuration, code and data.
- **Well-Architected Framework – Security pillar** and the **Microsoft Cloud Security Benchmark** as checklists; **Defender for Cloud** to measure the secure score.

## Identity first: managed identities and RBAC

| Instead of… | Use… |
|---|---|
| SQL username/password in connection string | Entra auth: `Authentication=Active Directory Default` + managed identity as a DB user |
| Service Bus SAS connection string | `DefaultAzureCredential` + *Data Sender/Receiver* roles; `disableLocalAuth: true` |
| Redis access key | Microsoft Entra authentication for Azure Cache for Redis / Azure Managed Redis |
| Storage account key | RBAC (*Storage Blob Data Contributor*) |
| Secrets in app settings | Key Vault references, read via managed identity |
| Pipeline service principal secret | Workload identity federation (OIDC) |

```csharp
// Azure SQL with managed identity – no password anywhere
"ConnectionStrings": { "DefaultConnection":
  "Server=tcp:sql-users-prod.database.windows.net,1433;Database=UsersAPI;Authentication=Active Directory Default;Encrypt=True;" }
```

```sql
-- run once in the database as an Entra admin
CREATE USER [app-users-api-prod] FROM EXTERNAL PROVIDER;
ALTER ROLE db_datareader ADD MEMBER [app-users-api-prod];
ALTER ROLE db_datawriter ADD MEMBER [app-users-api-prod];
```

RBAC best practices: assign roles to groups or managed identities at the narrowest scope; use Privileged Identity Management (just-in-time) for humans; review access regularly.

## Secrets and keys – Azure Key Vault

- Store secrets, keys, certificates; RBAC-based access; soft delete + purge protection; private endpoint.
- App Service / Functions: `@Microsoft.KeyVault(SecretUri=...)` references; .NET: `AddAzureKeyVault(...)`.
- Rotate keys (Event Grid `SecretNearExpiry` event → Function rotates).
- **Remediate the repo**: rotate the JWT key and the SQL password found in `appsettings.json`, purge them from git history if the repo is shared, and prefer Entra-issued tokens so no signing key is held by the API at all.

## Network security

| Control | Purpose |
|---|---|
| Front Door / Application Gateway with **WAF** | OWASP rule sets, bot protection, DDoS edge |
| APIM in VNet (internal mode) / Standard v2 VNet integration | Gateway reaches private backends |
| **Private endpoints** for SQL, Redis, Service Bus Premium, Key Vault, Storage | No public exposure; disable public network access |
| App Service access restrictions | Only APIM (service tag/subnet) may call the API |
| NSGs, Azure Firewall | Egress control (prevents SSRF/data exfiltration) |
| DDoS Network Protection | Volumetric attack protection for VNets |

## Application security

- Validate tokens (issuer, audience, signature, lifetime) **in APIM and the API** (defence in depth).
- Authorization policies per operation; resource-level checks (BOLA).
- Input validation (FluentValidation), output encoding, parameterised queries (EF Core does this), size limits.
- Security headers (HSTS, `X-Content-Type-Options`, CSP for UIs); remove server banners (APIM outbound policy).
- Dependency hygiene: `dotnet list package --vulnerable`, Dependabot/Defender for DevOps. The project explicitly pins `System.Security.Cryptography.Pkcs` and `Microsoft.Bcl.Cryptography`, a sign of addressing vulnerable transitive packages.
- Don't log PII or tokens. The project's `LoggingBehavior` logs the whole request (`{@Request}`), which includes email, phone and DOB. Mask or log only ids in production.

## Data protection and compliance

- Encryption at rest is on by default (TDE for Azure SQL, SSE for Storage); customer-managed keys in Key Vault if required.
- TLS 1.2+ in transit; enforce minimum TLS version on every resource.
- PII classification (Microsoft Purview), data residency (Indian regions for DPDP Act 2023 considerations), retention policies, audit logs.
- Azure Policy to enforce guardrails (no public endpoints, required tags, allowed SKUs/regions).

## Monitoring for security

- Defender for Cloud plans (App Service, SQL, Key Vault, APIs, Storage, Resource Manager).
- Microsoft Sentinel (SIEM) on top of Log Analytics: alerts for anomalous sign-ins, mass deletion, key vault access spikes.
- APIM analytics for abuse patterns; WAF logs; Entra sign-in logs.

## Security review checklist for an integration

1. Who calls whom? Identity of every caller (user, app, managed identity).
2. How is each hop authenticated (OAuth, mTLS, managed identity) and authorized (scopes/roles)?
3. Where are secrets? (Ideally: none, only managed identities.)
4. Is every PaaS endpoint private or restricted?
5. Is data classified; is PII minimised in messages and logs?
6. Are message contracts validated on receipt?
7. Are failures and suspicious activity alerted on?
8. Is everything deployed via IaC with policy checks?
