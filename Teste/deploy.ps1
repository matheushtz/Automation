param(
    [Parameter(Mandatory = $true)]
    [string]$ProjectId,
    [string]$Region = "southamerica-east1",
    [string]$Service = "api-teste-json"
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Get-Command gcloud -ErrorAction SilentlyContinue)) {
    throw "Google Cloud CLI (gcloud) não encontrado. Instale e autentique-se antes de continuar."
}

gcloud config set project $ProjectId
if ($LASTEXITCODE -ne 0) {
    throw "Não foi possível selecionar o projeto $ProjectId."
}

gcloud run deploy $Service `
    --source . `
    --project $ProjectId `
    --region $Region `
    --allow-unauthenticated

if ($LASTEXITCODE -ne 0) {
    throw "O deploy do serviço no Cloud Run falhou."
}

Write-Host "Deploy concluído. Para testar, execute:"
Write-Host "python test_api.py --base-url (gcloud run services describe $Service --project $ProjectId --region $Region --format='value(status.url)')"
