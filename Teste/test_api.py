import argparse
import json
from datetime import datetime, timezone
from urllib.request import Request, urlopen


def main() -> None:
    parser = argparse.ArgumentParser(description="Envia JSON e verifica a página da API.")
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    base_url = parser.parse_args().base_url.rstrip("/")

    payload = {
        "origem": "computador local",
        "mensagem": "Teste de comunicação",
        "enviado_em": datetime.now(timezone.utc).isoformat(),
    }
    request = Request(
        f"{base_url}/api/receive",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    with urlopen(request, timeout=10) as response:
        confirmation = json.load(response)

    if confirmation.get("status") != "received":
        raise RuntimeError("A API não confirmou o recebimento do JSON.")

    with urlopen(f"{base_url}/", timeout=10) as response:
        page = response.read().decode("utf-8")

    if payload["mensagem"] not in page:
        raise RuntimeError("A página não mostrou o JSON enviado.")

    print(f"Teste concluído: JSON recebido e exibido em {base_url}/.")


if __name__ == "__main__":
    main()
