# CI/CD, Git and Azure DevOps

## Where the project is today

`Users.API/Properties/PublishProfiles/users-api - Web Deploy.pubxml` shows the API is deployed to **Azure App Service** by **right-click publish / Web Deploy (MSDeploy)** from Visual Studio. That works for a demo, but it is not repeatable, auditable or gated. The interview story is: *"I moved it from manual publish to a YAML pipeline with automated tests, IaC and approvals."*

{{fig:cicd|Figure 16.1 – Branch → PR with policies → CI build/test/scan → artifact → staged deployments with approvals and slot swap; infrastructure and APIM deployed as code.}}

## Git practices

| Topic | Recommendation |
|---|---|
| Branching | **Trunk-based** with short-lived feature branches (`feature/1234-user-paging`) and PRs into `main`; release branches only if you must support multiple versions. GitFlow is heavier and suits slower, versioned releases |
| PR policies (Azure Repos branch policies) | Minimum 2 reviewers, linked work item, build validation must pass, comment resolution, no direct pushes to `main` |
| Commit hygiene | Small, meaningful commits; conventional commits (`feat:`, `fix:`); squash merge for linear history |
| Secrets | Never commit secrets: use `.gitignore`, user-secrets, Key Vault, and secret scanning (GitHub Advanced Security for Azure DevOps). Rotate anything ever committed |
| Versioning | SemVer for libraries/contracts (`Users.Contracts 1.2.0`); tag releases |
| Useful commands | `git rebase -i`, `git cherry-pick`, `git bisect`, `git revert`, `git reflog` (recovery) |

<div class="warn" markdown="1">
**Lesson from this repo.** `appsettings.json` contains the JWT signing key and a commented-out Azure SQL connection string with credentials, and `Users.API.http` contains a token. In an interview, turn this into a strength: *"I'd rotate those, move them to Key Vault and add secret scanning to the PR pipeline so it can't happen again."*
</div>

## Azure DevOps building blocks

| Component | Use |
|---|---|
| Azure Repos | Git hosting with branch policies |
| Azure Pipelines | YAML CI/CD, multi-stage, templates |
| Environments | Deployment targets with **approvals & checks** (manual approval, business hours, Azure Monitor alerts gate) |
| Service connections | Auth to Azure via **workload identity federation** (no secrets) |
| Variable groups / Library | Config per environment; link to Key Vault |
| Artifacts | Private NuGet feed (e.g. `Users.Contracts`) |
| Boards / Test Plans | Work items, traceability from story to deployment |

## Multi-stage YAML pipeline for this solution

```yaml
trigger:
  branches: { include: [ main ] }
pr:
  branches: { include: [ main ] }

variables:
  buildConfiguration: Release
  dotnetVersion: 10.0.x

stages:
- stage: Build
  jobs:
  - job: build_test
    pool: { vmImage: ubuntu-latest }
    steps:
    - task: UseDotNet@2
      inputs: { packageType: sdk, version: $(dotnetVersion) }
    - script: dotnet restore Users.API.slnx
      displayName: Restore
    - script: dotnet build Users.API.slnx -c $(buildConfiguration) --no-restore
      displayName: Build
    - script: dotnet test Users.API.slnx -c $(buildConfiguration) --no-build --collect:"XPlat Code Coverage" --logger trx
      displayName: Unit & integration tests
    - task: PublishTestResults@2
      inputs: { testResultsFormat: VSTest, testResultsFiles: '**/*.trx' }
    - script: dotnet list Users.API.slnx package --vulnerable --include-transitive
      displayName: Vulnerable package check
    - script: dotnet publish Users.API/Users.API.csproj -c $(buildConfiguration) -o $(Build.ArtifactStagingDirectory)/api
      displayName: Publish API
    - script: dotnet publish Users.Functions/Users.Functions.csproj -c $(buildConfiguration) -o $(Build.ArtifactStagingDirectory)/func
      displayName: Publish Functions   # target project after migrating Users.Consumer (chapter 8)
    - task: CopyFiles@2
      displayName: Stage Bicep templates
      inputs: { SourceFolder: infra, TargetFolder: $(Build.ArtifactStagingDirectory)/infra }
    - script: dotnet ef migrations bundle -p Users.API -o $(Build.ArtifactStagingDirectory)/efbundle --self-contained -r linux-x64
      displayName: EF migrations bundle
    - publish: $(Build.ArtifactStagingDirectory)
      artifact: drop

- stage: Dev
  dependsOn: Build
  condition: and(succeeded(), eq(variables['Build.SourceBranch'], 'refs/heads/main'))
  jobs:
  - deployment: deploy_dev
    environment: users-dev
    pool: { vmImage: ubuntu-latest }
    strategy:
      runOnce:
        deploy:
          steps:
          - template: templates/deploy.yml
            parameters: { env: dev, serviceConnection: sc-users-dev }

- stage: Prod
  dependsOn: Dev
  jobs:
  - deployment: deploy_prod
    environment: users-prod              # approvals + checks configured on the environment
    pool: { vmImage: ubuntu-latest }
    strategy:
      runOnce:
        deploy:
          steps:
          - template: templates/deploy.yml
            parameters: { env: prod, serviceConnection: sc-users-prod, useSlot: true }
```

`templates/deploy.yml` (core steps):

```yaml
parameters:
- name: env
- name: serviceConnection
- name: useSlot
  default: false
steps:
- task: AzureCLI@2
  displayName: Deploy infrastructure (Bicep)
  inputs:
    azureSubscription: ${{ parameters.serviceConnection }}
    scriptType: bash
    scriptLocation: inlineScript
    inlineScript: >
      az deployment group create -g rg-users-${{ parameters.env }}
      -f $(Pipeline.Workspace)/drop/infra/main.bicep -p env=${{ parameters.env }}
- task: AzureCLI@2
  displayName: Apply EF migrations
  inputs:
    azureSubscription: ${{ parameters.serviceConnection }}
    scriptType: bash
    scriptLocation: inlineScript
    inlineScript: $(Pipeline.Workspace)/drop/efbundle --connection "$(SqlConnection)"
- task: AzureWebApp@1
  displayName: Deploy API
  inputs:
    azureSubscription: ${{ parameters.serviceConnection }}
    appName: app-users-api-${{ parameters.env }}
    package: $(Pipeline.Workspace)/drop/api
    ${{ if parameters.useSlot }}:
      deployToSlotOrASE: true
      resourceGroupName: rg-users-${{ parameters.env }}
      slotName: staging
- ${{ if parameters.useSlot }}:
  - task: AzureAppServiceManage@0
    displayName: Swap staging → production
    inputs:
      azureSubscription: ${{ parameters.serviceConnection }}
      action: Swap Slots
      webAppName: app-users-api-${{ parameters.env }}
      resourceGroupName: rg-users-${{ parameters.env }}
      sourceSlot: staging
- task: AzureFunctionApp@2
  displayName: Deploy Functions
  inputs:
    azureSubscription: ${{ parameters.serviceConnection }}
    appType: functionAppLinux
    appName: func-users-${{ parameters.env }}
    package: $(Pipeline.Workspace)/drop/func
```

Talking points:

- **Build once, deploy many**: the same artifact is promoted through environments; only configuration changes.
- **Zero-downtime**: deploy to a staging slot, warm up (health check), swap; roll back by swapping back.
- **Database changes**: EF migrations bundle or DACPAC; backward-compatible (expand/contract) migrations so old and new code both work during the swap.
- **Quality gates**: tests, coverage threshold, SonarQube/CodeQL, dependency scanning, container scanning, OpenAPI diff (breaking-change detection).
- **Security**: workload identity federation service connections, Key Vault-linked variable groups, least-privilege per environment, approvals for prod.
- **IaC**: Bicep/Terraform for App Service, SQL, Redis, Service Bus, Functions, APIM, Key Vault, App Insights; APIOps for APIM content.
- **Observability of releases**: release annotations in App Insights; automated rollback when the alert gate fires.

## Deployment strategies

| Strategy | How | Azure |
|---|---|---|
| Rolling | Replace instances gradually | App Service/ACA default |
| Blue-green | Two environments, switch traffic | Slots swap, Front Door origin switch |
| Canary | Small % of traffic to new version | Slot traffic routing (`x-ms-routing-name`), ACA revisions with traffic split, APIM revisions |
| Feature flags | Ship dark, enable per user/tenant | Azure App Configuration feature manager |

## GitHub Actions equivalent (if asked)

```yaml
- uses: azure/login@v2
  with: { client-id: ${{ vars.AZURE_CLIENT_ID }}, tenant-id: ${{ vars.AZURE_TENANT_ID }}, subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }} }  # OIDC federation
- uses: azure/webapps-deploy@v3
  with: { app-name: app-users-api-prod, slot-name: staging, package: ./api }
```
