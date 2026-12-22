# API de teste de comunicação no Cloud Run

API pequena para receber um JSON do computador local e exibir o último JSON enviado na página inicial. O payload fica somente na memória do processo: pode desaparecer quando a instância reiniciar e não é compartilhado entre instâncias.

O endpoint de recebimento é `POST /api/receive`; a página de confirmação é `GET /`. O corpo deve ser JSON válido e ter no máximo 1 MiB.

## Testar localmente no Windows

Abra o PowerShell nesta pasta (`Teste`) e execute:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m pytest
```

Inicie a API:

```powershell
python -m uvicorn main:app --host 127.0.0.1 --port 8080
```

Em outro terminal PowerShell, ainda nesta pasta, envie o JSON de teste e confira a página:

```powershell
python test_api.py
```

Abra `http://127.0.0.1:8080/` para ver o último JSON recebido. Para testar um serviço já publicado, passe a URL:

```powershell
python test_api.py --base-url "https://SUA-URL"
```

## Publicar no Google Cloud Run

Instale o [Google Cloud CLI](https://cloud.google.com/sdk/docs/install), autentique-se e selecione um projeto com faturamento ativo:

```powershell
gcloud auth login
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com --project SEU_PROJECT_ID
```

Na pasta `Teste`, publique a aplicação (o código-fonte será construído pelo Cloud Build):

```powershell
.\deploy.ps1 -ProjectId "SEU_PROJECT_ID"
```

O script publica por padrão na região `southamerica-east1`, no serviço `api-teste-json`. Para alterar:

```powershell
.\deploy.ps1 -ProjectId "SEU_PROJECT_ID" -Region "us-central1" -Service "outro-nome"
```

O script habilita acesso não autenticado para permitir o POST do computador local pela internet. Portanto, o endpoint fica público; não envie dados sensíveis. Esta demonstração não persiste dados e não implementa autenticação. Para produção, restrinja o acesso e defina armazenamento e controles apropriados.

Após o deploy, teste a URL pública usando o comando exibido pelo script, ou consulte-a e rode o teste:

```powershell
$url = gcloud run services describe api-teste-json --project SEU_PROJECT_ID --region southamerica-east1 --format="value(status.url)"
python test_api.py --base-url $url
```
