# Proxy do Claude Code no Cloud Run

Este serviço encaminha as chamadas Anthropic-compatíveis do Claude Code para `https://api.anthropic.com`. Ele permite que o Claude Code no computador use uma URL intermediária no Cloud Run; não é um proxy genérico e só encaminha `POST /v1/messages`, `POST /v1/messages/count_tokens` e `GET /v1/models`. As respostas são transmitidas em streaming.

O Claude Code continua usando a sessão da sua conta Claude. O gateway apenas encaminha o cabeçalho `Authorization` recebido e não armazena a sessão nem uma chave Anthropic. O uso continua sujeito aos limites e à cobrança da sua assinatura. Consulte a documentação oficial de [gateways do Claude Code](https://code.claude.com/docs/en/gateways) e [conexão a um gateway](https://code.claude.com/docs/en/llm-gateway-connect).

## Testar localmente no Windows

Na pasta `Teste`, crie um ambiente virtual e instale as dependências:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m pytest
```

Configure um token temporário do gateway e inicie o serviço:

```powershell
$env:GATEWAY_TOKEN = "token-local-de-teste"
python -m uvicorn main:app --host 127.0.0.1 --port 8080
```

Em outro terminal, configure o Claude Code e inicie-o:

```powershell
$env:ANTHROPIC_BASE_URL = "http://127.0.0.1:8080"
$env:ANTHROPIC_CUSTOM_HEADERS = "X-Gateway-Token: token-local-de-teste"
claude
```

Para somente verificar a conexão sem iniciar uma sessão do Claude Code:

```powershell
Invoke-WebRequest -Uri "http://127.0.0.1:8080/healthz" -UseBasicParsing
```

## Publicar no Cloud Run

Instale o [Google Cloud CLI](https://cloud.google.com/sdk/docs/install), autentique-se e use um projeto com faturamento ativo e permissões para criar serviços, contas de serviço e segredos:

```powershell
gcloud auth login
.\deploy.ps1 -ProjectId "SEU_PROJECT_ID"
```

O script habilita as APIs necessárias, cria uma conta de serviço com acesso somente ao segredo do gateway e publica na região `southamerica-east1`. A URL e o token do gateway são exibidos ao final do deploy. **Guarde o token em local seguro**: ele será renovado em cada execução do script.

O serviço Cloud Run é acessível pela internet para que o Claude Code local possa alcançá-lo, mas chamadas ao proxy exigem o token `X-Gateway-Token`. O token é armazenado no Secret Manager do Google Cloud; o segredo da sessão Claude é encaminhado em tempo de execução e não deve ser registrado nem compartilhado. Não exponha o token do gateway.

Para escolher outra região ou nome de serviço:

```powershell
.\deploy.ps1 -ProjectId "SEU_PROJECT_ID" -Region "us-central1" -Service "claude-code-gateway"
```

## Configurar a extensão Claude Code no VS Code

No VS Code, abra **Preferences: Open User Settings (JSON)** e adicione `claudeCode.environmentVariables`, usando a URL e o token mostrados pelo deploy:

```json
{
  "claudeCode.environmentVariables": [
    {
      "name": "ANTHROPIC_BASE_URL",
      "value": "https://URL-DO-SERVICO"
    },
    {
      "name": "ANTHROPIC_CUSTOM_HEADERS",
      "value": "X-Gateway-Token: COLE-AQUI-O-TOKEN"
    }
  ]
}
```

Salve as configurações e abra uma nova sessão do Claude Code. Não compartilhe nem versione o token. A configuração `ANTHROPIC_BASE_URL` faz o Claude Code enviar chamadas ao gateway, enquanto a sessão Claude autenticada no cliente fornece a autorização que o proxy encaminha à Anthropic.
