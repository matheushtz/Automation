param(
    [Parameter(Mandatory = $true)]
    [string]$ProjectId,
    [string]$Region = "southamerica-east1",
    [string]$Service = "claude-code-gateway"
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Get-Command gcloud -ErrorAction SilentlyContinue)) {
    throw "Google Cloud CLI (gcloud) não encontrado. Instale e autentique-se antes de continuar."
}

$SecretName = "$Service-gateway-token"
$RuntimeServiceAccountId = "claude-gateway-runner"
$RuntimeServiceAccount = "$RuntimeServiceAccountId@$ProjectId.iam.gserviceaccount.com"

gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com secretmanager.googleapis.com --project $ProjectId
if ($LASTEXITCODE -ne 0) {
    throw "Não foi possível habilitar as APIs necessárias no projeto."
}

gcloud iam service-accounts describe $RuntimeServiceAccount --project $ProjectId *> $null
if ($LASTEXITCODE -ne 0) {
    gcloud iam service-accounts create $RuntimeServiceAccountId `
        --display-name "Claude Code Cloud Run gateway" `
        --project $ProjectId
    if ($LASTEXITCODE -ne 0) {
        throw "Não foi possível criar a conta de serviço do gateway."
    }
}

gcloud secrets describe $SecretName --project $ProjectId *> $null
if ($LASTEXITCODE -ne 0) {
    gcloud secrets create $SecretName --replication-policy automatic --project $ProjectId
    if ($LASTEXITCODE -ne 0) {
        throw "Não foi possível criar o segredo do gateway."
    }
}

gcloud secrets add-iam-policy-binding $SecretName `
    --member "serviceAccount:$RuntimeServiceAccount" `
    --role roles/secretmanager.secretAccessor `
    --project $ProjectId
if ($LASTEXITCODE -ne 0) {
    throw "Não foi possível conceder acesso ao segredo para o serviço."
}

$randomBytes = New-Object byte[] 32
$randomGenerator = [System.Security.Cryptography.RandomNumberGenerator]::Create()
try {
    $randomGenerator.GetBytes($randomBytes)
}
finally {
    $randomGenerator.Dispose()
}
$GatewayToken = [Convert]::ToBase64String($randomBytes).TrimEnd("=").Replace("+", "-").Replace("/", "_")
$SecretFile = Join-Path $env:TEMP ("claude-gateway-token-" + [guid]::NewGuid().ToString("N"))

try {
    [System.IO.File]::WriteAllText(
        $SecretFile,
        $GatewayToken,
        [System.Text.UTF8Encoding]::new($false)
    )
    gcloud secrets versions add $SecretName --data-file $SecretFile --project $ProjectId
    if ($LASTEXITCODE -ne 0) {
        throw "Não foi possível gravar o token no Secret Manager."
    }
}
finally {
    if (Test-Path -LiteralPath $SecretFile) {
        Remove-Item -LiteralPath $SecretFile -Force
    }
}

gcloud run deploy $Service `
    --source . `
    --project $ProjectId `
    --region $Region `
    --service-account $RuntimeServiceAccount `
    --set-secrets "GATEWAY_TOKEN=${SecretName}:latest" `
    --timeout 3600 `
    --allow-unauthenticated
if ($LASTEXITCODE -ne 0) {
    throw "O deploy do gateway no Cloud Run falhou."
}

$ServiceUrl = gcloud run services describe $Service `
    --project $ProjectId `
    --region $Region `
    --format "value(status.url)"
if ($LASTEXITCODE -ne 0 -or -not $ServiceUrl) {
    throw "O serviço foi publicado, mas não foi possível obter sua URL."
}

Write-Host ""
Write-Host "Deploy concluído."
Write-Host "ANTHROPIC_BASE_URL: $ServiceUrl"
Write-Host "X-Gateway-Token: $GatewayToken"
Write-Host "Configure esses valores nas variáveis do Claude Code no VS Code. Guarde o token; ele não será mostrado novamente."
