// ProjectGuard – Azure-mål (IaC). STATUS: designet, IKKE deployet.
// Opretter betalingskrævende ressourcer; må kun køres efter gruppens godkendelse af abonnement og omkostninger.
// Deploy (eksempel):  az deployment group create -g rg-projectguard-test -f infra/main.bicep -p infra/main.parameters.json
targetScope = 'resourceGroup'

@description('Navnepræfiks, fx pg-test')
param prefix string = 'pg-test'
param location string = resourceGroup().location
@description('Image-tag = commit-SHA fra GHCR')
param imageTag string
param ghcrOwner string
@secure()
param postgresAdminPassword string
@secure()
param jwtSecret string

var apiImage = 'ghcr.io/${ghcrOwner}/projectguard-niras-api:${imageTag}'
var webImage = 'ghcr.io/${ghcrOwner}/projectguard-niras-web:${imageTag}'

// Observability: logs fra Container Apps samles i Log Analytics
resource logs 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: '${prefix}-logs'
  location: location
  properties: { sku: { name: 'PerGB2018' }, retentionInDays: 30 }
}

// Hemmeligheder ude af koden: Key Vault med RBAC
resource kv 'Microsoft.KeyVault/vaults@2023-07-01' = {
  name: '${replace(prefix, '-', '')}kv${uniqueString(resourceGroup().id)}'
  location: location
  properties: {
    tenantId: subscription().tenantId
    sku: { family: 'A', name: 'standard' }
    enableRbacAuthorization: true
    enableSoftDelete: true
  }
}
resource kvJwt 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = { parent: kv, name: 'jwt-secret', properties: { value: jwtSecret } }
resource kvDb 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = {
  parent: kv
  name: 'database-url'
  properties: { value: 'postgresql+psycopg://pgadmin:${postgresAdminPassword}@${pg.properties.fullyQualifiedDomainName}:5432/projectguard?sslmode=require' }
}

// PostgreSQL Flexible Server – mindste burstable SKU til test
resource pg 'Microsoft.DBforPostgreSQL/flexibleServers@2023-12-01-preview' = {
  name: '${prefix}-pg-${uniqueString(resourceGroup().id)}'
  location: location
  sku: { name: 'Standard_B1ms', tier: 'Burstable' }
  properties: {
    version: '16'
    administratorLogin: 'pgadmin'
    administratorLoginPassword: postgresAdminPassword
    storage: { storageSizeGB: 32 }
    backup: { backupRetentionDays: 7, geoRedundantBackup: 'Disabled' }
    highAvailability: { mode: 'Disabled' }
  }
}
resource pgDb 'Microsoft.DBforPostgreSQL/flexibleServers/databases@2023-12-01-preview' = { parent: pg, name: 'projectguard' }
// Kun Azure-tjenester må forbinde (ingen offentlig adgang for alle IP'er)
resource pgFw 'Microsoft.DBforPostgreSQL/flexibleServers/firewallRules@2023-12-01-preview' = {
  parent: pg
  name: 'AllowAzureServices'
  properties: { startIpAddress: '0.0.0.0', endIpAddress: '0.0.0.0' }
}

resource env 'Microsoft.App/managedEnvironments@2024-03-01' = {
  name: '${prefix}-env'
  location: location
  properties: {
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: { customerId: logs.properties.customerId, sharedKey: logs.listKeys().primarySharedKey }
    }
  }
}

// API: kun intern ingress (nås alene via web-proxyen); managed identity læser hemmeligheder fra Key Vault
resource api 'Microsoft.App/containerApps@2024-03-01' = {
  name: 'api'
  location: location
  identity: { type: 'SystemAssigned' }
  properties: {
    managedEnvironmentId: env.id
    configuration: {
      ingress: { external: false, targetPort: 8000, transport: 'auto', allowInsecure: false }
      secrets: [
        { name: 'jwt-secret', keyVaultUrl: kvJwt.properties.secretUri, identity: 'system' }
        { name: 'database-url', keyVaultUrl: kvDb.properties.secretUri, identity: 'system' }
      ]
    }
    template: {
      containers: [
        {
          name: 'api'
          image: apiImage
          resources: { cpu: json('0.5'), memory: '1Gi' }
          env: [
            { name: 'PG_ENVIRONMENT', value: 'production' }
            { name: 'PG_JWT_SECRET', secretRef: 'jwt-secret' }
            { name: 'PG_DATABASE_URL', secretRef: 'database-url' }
            { name: 'PG_SEED_DEMO', value: 'true' }
          ]
          probes: [
            { type: 'Liveness', httpGet: { path: '/health/live', port: 8000 } }
            { type: 'Readiness', httpGet: { path: '/health/ready', port: 8000 } }
          ]
        }
      ]
      scale: { minReplicas: 0, maxReplicas: 2 }
    }
  }
}

// Giv API'ets identitet læseret til Key Vault-hemmeligheder (Key Vault Secrets User)
resource kvRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(kv.id, api.id, 'kv-secrets-user')
  scope: kv
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '4633458b-17de-408a-b874-0445c86b69e6')
    principalId: api.identity.principalId
    principalType: 'ServicePrincipal'
  }
}

// Web: eneste offentlige indgang (HTTPS); nginx proxier /api og /health til den interne API-app
resource web 'Microsoft.App/containerApps@2024-03-01' = {
  name: 'web'
  location: location
  properties: {
    managedEnvironmentId: env.id
    configuration: { ingress: { external: true, targetPort: 8080, allowInsecure: false } }
    template: {
      containers: [ {
        name: 'web'
        image: webImage
        resources: { cpu: json('0.25'), memory: '0.5Gi' }
        env: [ { name: 'API_UPSTREAM', value: 'http://api' } ]
      } ]
      scale: { minReplicas: 0, maxReplicas: 2 }
    }
  }
}

output webUrl string = 'https://${web.properties.configuration.ingress.fqdn}'
