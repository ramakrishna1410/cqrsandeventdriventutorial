# Azure Logic Apps

## What and when

<div class="def" markdown="1">
**Azure Logic Apps** is a low-code integration platform for building automated **workflows** from a trigger and a sequence of actions, using 1000+ **connectors** (Office 365, SharePoint, Salesforce, SAP, Dynamics 365, ServiceNow, SFTP, SQL, Service Bus, HTTP) plus built-in control flow, data operations and enterprise integration (B2B, EDI, AS2, X12, EDIFACT, XML maps and schemas).
</div>

| | Consumption | Standard |
|---|---|---|
| Hosting | Multi-tenant, serverless | Single-tenant (Functions runtime), App Service / Workflow Standard plan, can run in containers |
| Workflows per resource | One | Many (stateful **and** stateless) |
| Pricing | Per action execution | Per plan (vCPU/memory) |
| Networking | Limited (on-prem data gateway) | VNet integration, private endpoints |
| Connectors | Managed connectors | Built-in (in-process, faster) + managed |
| DevOps | ARM templates | Project in VS Code, deploy like a Function App, local debugging |
| Enterprise integration | Integration account | Built-in maps/schemas + integration account |
| Recommendation | Simple, low-volume, quick automations | **Enterprise integration programs** |

## Example: react to UserCreated

{{fig:logicapp|Figure 13.1 – A workflow triggered by the user-events topic subscription.}}

Workflow definition (abridged `workflow.json`, Standard):

```json
{
  "definition": {
    "$schema": "https://schema.management.azure.com/providers/Microsoft.Logic/schemas/2016-06-01/workflowdefinition.json#",
    "triggers": {
      "When_messages_are_available_in_a_topic": {
        "type": "ServiceProvider",
        "inputs": {
          "parameters": { "topicName": "user-events", "subscriptionName": "o365", "isSessionsEnabled": false },
          "serviceProviderConfiguration": { "connectionName": "serviceBus", "operationId": "peekLockTopicMessages", "serviceProviderId": "/serviceProviders/serviceBus" }
        }
      }
    },
    "actions": {
      "Parse_UserCreated": {
        "type": "ParseJson",
        "inputs": {
          "content": "@triggerBody()?['contentData']",
          "schema": { "type": "object", "properties": {
            "UserId": { "type": "integer" }, "Name": { "type": "string" }, "Email": { "type": "string" } } }
        }
      },
      "Send_welcome_email": {
        "type": "ApiConnection",
        "runAfter": { "Parse_UserCreated": [ "Succeeded" ] },
        "inputs": {
          "host": { "connection": { "referenceName": "office365" } },
          "method": "post", "path": "/v2/Mail",
          "body": { "To": "@body('Parse_UserCreated')?['Email']",
                    "Subject": "Welcome to Contoso, @{body('Parse_UserCreated')?['Name']}",
                    "Body": "<p>Your employee profile has been created.</p>" }
        }
      },
      "Complete_message": {
        "type": "ServiceProvider",
        "runAfter": { "Send_welcome_email": [ "Succeeded" ] },
        "inputs": { "parameters": { "topicName": "user-events", "subscriptionName": "o365",
                    "lockToken": "@triggerBody()?['lockToken']" },
                    "serviceProviderConfiguration": { "connectionName": "serviceBus", "operationId": "completeTopicMessage", "serviceProviderId": "/serviceProviders/serviceBus" } }
      },
      "Dead_letter_on_failure": {
        "type": "ServiceProvider",
        "runAfter": { "Send_welcome_email": [ "Failed", "TimedOut" ] },
        "inputs": { "parameters": { "topicName": "user-events", "subscriptionName": "o365",
                    "lockToken": "@triggerBody()?['lockToken']", "deadLetterReason": "EmailFailed" },
                    "serviceProviderConfiguration": { "connectionName": "serviceBus", "operationId": "deadLetterTopicMessage", "serviceProviderId": "/serviceProviders/serviceBus" } }
      }
    }
  },
  "kind": "Stateful"
}
```

Key ideas to explain: **trigger → actions**, `runAfter` with statuses (`Succeeded`, `Failed`, `Skipped`, `TimedOut`) to build **try/catch** (also *Scope* actions), expressions (`@body()`, `@triggerBody()`, `@{...}` interpolation), and peek-lock + complete / dead-letter for reliable processing.

## Error handling, retries, monitoring

- Each action has a **retry policy** (default: exponential, 4 retries). Set it to none for non-idempotent calls.
- Wrap groups of actions in **Scopes**: `Try` scope, then a `Catch` scope with `runAfter: Failed/TimedOut` that logs `result('Try')` and notifies.
- **Run history** shows inputs and outputs of every action (secure inputs/outputs to hide secrets). Use diagnostic settings to send to Log Analytics; tracked properties for business correlation (employee id).
- Use concurrency control on triggers (degree of parallelism) and debatching (`splitOn`) for arrays.

## Calling Users.API from a Logic App

Use the **HTTP** action with **managed identity** authentication (`audience: api://users-api`), or import the API's OpenAPI into APIM and call it with the **API Management** connector. That way the workflow gets typed operations and the gateway enforces security.

## Logic Apps vs. Functions vs. Power Automate

| | Logic Apps | Functions | Power Automate |
|---|---|---|---|
| Audience | Integration developers / IT | Developers | Business users (citizen developers) |
| Strength | Connectors, orchestration, B2B, visual run history | Custom code, performance, complex transformations | Personal/team productivity automation |
| Governance | Azure RBAC, ARM/Bicep, DevOps | Same | Power Platform environments, DLP policies |

Lead-level guidance: use Logic Apps for **orchestration across connectors**, Functions for **compute-heavy or custom logic** (call Functions from Logic Apps when you need code), and keep business rules in the core APIs, not scattered across workflows.

## BizTalk migration angle

Many enterprises in India still run BizTalk Server. Logic Apps Standard is the migration target: BizTalk orchestrations → workflows, maps (XSLT) → built-in transforms, pipelines → workflow actions, adapters → connectors, ESB itineraries → APIM + Service Bus. Mention the BizTalk Migration tooling and a phased, interface-by-interface approach (strangler fig, chapter 18).
