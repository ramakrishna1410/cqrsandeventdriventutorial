# Azure API Management (APIM)

## What it is

<div class="def" markdown="1">
**Azure API Management** is a hybrid, multi-cloud platform for publishing, securing, transforming, monitoring and monetising APIs. It has three parts: the **API gateway** (data plane that proxies calls and runs policies), the **management plane** (ARM/portal/APIOps to configure APIs, products and policies) and the **developer portal** (self-service documentation and subscription keys).
</div>

{{fig:apim_overview|Figure 9.1 – APIM as the single front door for web, partner and internal consumers; policies are enforced before traffic reaches any backend.}}

## Core concepts

| Concept | Meaning | Users.API example |
|---|---|---|
| API | A set of operations imported from OpenAPI, WSDL, GraphQL, Functions, Logic Apps, App Service | `users-api` with path `/users` |
| Operation | One method + URL template | `GET /users/{id}` |
| Backend | Target service definition (URL, credentials, circuit breaker, load-balanced pool) | `https://users-api.azurewebsites.net/api` |
| Product | Bundle of APIs offered to consumers, with terms, approval, quotas | "HR Partners" product, 1000 calls/day |
| Subscription | Key pair (`Ocp-Apim-Subscription-Key`) scoped to a product/API | One per consuming app |
| Policy | XML pipeline: `inbound` → `backend` → `outbound` → `on-error` | JWT validation, rate limiting, caching |
| Named value | Configuration/secret (can reference Key Vault) used in policies | `{{users-backend-url}}` |
| Version | Breaking change line (`v1`, `v2`) by path, query or header | `/users/v2` |
| Revision | Non-breaking change to a version; test with `;rev=2`, then make current | Add caching policy |
| Workspace | Decentralised API management for teams in one instance | HR team workspace |

## Policy scopes and evaluation

Global (All APIs) → Workspace → Product → API → Operation. `<base />` decides where the parent scope's policies run.

```xml
<policies>
  <inbound>
    <base />
    <!-- 1. security: validate Entra ID token -->
    <validate-azure-ad-token tenant-id="{{tenant-id}}" header-name="Authorization"
                             failed-validation-httpcode="401">
      <audiences><audience>api://users-api</audience></audiences>
      <required-claims>
        <claim name="roles" match="any"><value>Users.Read</value><value>Users.ReadWrite.All</value></claim>
      </required-claims>
    </validate-azure-ad-token>

    <!-- 2. throttling per caller (subscription or token subject) -->
    <rate-limit-by-key calls="100" renewal-period="60"
        counter-key="@(context.Subscription?.Key ?? context.Request.IpAddress)" />
    <quota-by-key calls="100000" renewal-period="86400" counter-key="@(context.Subscription?.Id)" />

    <!-- 3. CORS for the SPA -->
    <cors allow-credentials="true">
      <allowed-origins><origin>https://hr.contoso.com</origin></allowed-origins>
      <allowed-methods><method>GET</method><method>POST</method><method>PUT</method><method>DELETE</method></allowed-methods>
      <allowed-headers><header>*</header></allowed-headers>
    </cors>

    <!-- 4. correlation + routing -->
    <set-header name="x-correlation-id" exists-action="skip"><value>@(context.RequestId.ToString())</value></set-header>
    <set-backend-service backend-id="users-api-backend" />

    <!-- 5. call backend with APIM's managed identity (backend validates this token) -->
    <authentication-managed-identity resource="api://users-api" />

    <!-- 6. response cache for GET list -->
    <cache-lookup vary-by-developer="false" vary-by-developer-groups="false" downstream-caching-type="none" />
  </inbound>
  <backend>
    <forward-request timeout="30" />
  </backend>
  <outbound>
    <base />
    <cache-store duration="60" />
    <set-header name="X-Powered-By" exists-action="delete" />
    <set-header name="X-AspNet-Version" exists-action="delete" />
  </outbound>
  <on-error>
    <base />
  </on-error>
</policies>
```

Other frequently asked policies:

| Policy | Use |
|---|---|
| `validate-jwt` | Generic JWT validation (any IdP, OpenID config URL, claims) |
| `check-header`, `ip-filter` | Simple gatekeeping |
| `validate-content`, `validate-parameters` | Enforce the OpenAPI schema at the gateway |
| `rewrite-uri`, `set-query-parameter`, `set-body` | Façade over legacy URLs and payloads |
| `json-to-xml`, `xml-to-json`, liquid templates in `set-body` | SOAP/REST mediation |
| `send-request` / `send-one-way-request` | Call another service (token exchange, enrichment, audit) |
| `retry` | Retry backend on 5xx with conditions |
| `mock-response` | Contract-first: consumers start before the backend exists |
| `cache-lookup-value` / `cache-store-value` | Cache arbitrary values (e.g. tokens), optionally in external Redis |
| `llm-token-limit`, `azure-openai-*` | AI gateway policies for LLM APIs |
| `emit-metric`, `log-to-eventhub` | Custom telemetry / audit streams |

## Importing the Users API

```bash
az apim api import -g rg-integration -n apim-contoso --api-id users-api --path users \
  --display-name "Users API" --protocols https --subscription-required true \
  --specification-format OpenApiJson \
  --specification-url https://users-api.azurewebsites.net/swagger/v1/swagger.json

az apim product api add -g rg-integration -n apim-contoso --product-id hr-partners --api-id users-api
```

Then lock the backend down: App Service **access restrictions** allow only the APIM subnet/service tag, or use a **private endpoint** with APIM in a VNet (Premium/Standard v2 with VNet integration). Otherwise callers can bypass the gateway.

## Tiers (decision table)

| Tier | Notes |
|---|---|
| Consumption | Serverless, per-call billing, no developer portal, limited policies/caching; cold starts |
| Developer | Non-production only, no SLA |
| Basic v2 / Standard v2 | Fast provisioning, SLA; Standard v2 supports VNet integration to private backends |
| Premium (v2) | Multi-region, availability zones, full VNet injection, self-hosted gateways at scale |
| Self-hosted gateway | Containerised gateway running on-prem/other clouds, managed from Azure |

## Versioning and revisions in practice

- **Revision** = safe change (policy tweak, new optional field): create `rev 2`, test with `/users;rev=2/...`, make it current, keep a changelog.
- **Version** = breaking change: create `v2` in a version set (`/users/v2`); keep `v1` running; announce deprecation, monitor its traffic with analytics, retire it when traffic stops.

## APIOps – APIM as code

Treat APIM configuration like application code:

- Extract APIs, policies, products and named values to Git (Microsoft's **APIOps** toolkit `extractor` / `publisher`, or Bicep/Terraform).
- PR review of policy XML; validate in a dev APIM; promote through environments in Azure DevOps with environment-specific overrides (backend URLs, named values).

```yaml
- task: AzureCLI@2
  displayName: Publish APIM artifacts (APIOps)
  inputs:
    azureSubscription: sc-integration-prod
    scriptType: pscore
    scriptLocation: inlineScript
    inlineScript: |
      ./publisher --AZURE_RESOURCE_GROUP_NAME rg-integration `
                  --API_MANAGEMENT_SERVICE_NAME apim-contoso-prod `
                  --API_MANAGEMENT_SERVICE_OUTPUT_FOLDER_PATH $(Build.SourcesDirectory)/apim `
                  --CONFIGURATION_YAML_PATH $(Build.SourcesDirectory)/apim/configuration.prod.yaml
```

## Monitoring APIM

Diagnostic settings → Log Analytics (`ApiManagementGatewayLogs`), Application Insights logger per API (sampling, headers, body bytes), built-in Analytics blade, Azure Monitor metrics (`Requests`, `Capacity`, `Duration`, `BackendDuration`). Use the **Trace** feature (debug tracing in the test console) to step through policy execution when troubleshooting.

## APIM vs. other gateways

| | APIM | Application Gateway / Front Door | YARP / Ocelot |
|---|---|---|---|
| Layer | API management (L7, API-aware) | L7 load balancing, WAF, global edge | In-app reverse proxy library |
| Policies, products, dev portal | ✔ | ✘ | Custom code |
| Typical placement | Behind Front Door/App Gateway WAF | In front of APIM | Inside a microservice/BFF |
