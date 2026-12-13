"""Teste simples do endpoint já implantado, sem dependências externas."""

from __future__ import annotations

import argparse
import json
import urllib.error
import urllib.request


def main() -> int:
    parser = argparse.ArgumentParser(description="Envia uma pergunta ao Assistente Serverless.")
    parser.add_argument("--url", required=True, help="URL do endpoint /assistente")
    parser.add_argument(
        "--prompt",
        default="Explique o que é AWS Step Functions em poucas palavras.",
        help="Pergunta enviada ao assistente.",
    )
    args = parser.parse_args()

    payload = json.dumps({"prompt": args.prompt}, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        args.url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=35) as response:
            print(f"HTTP {response.status}")
            print(json.dumps(json.loads(response.read()), ensure_ascii=False, indent=2))
    except urllib.error.HTTPError as exc:
        print(f"HTTP {exc.code}")
        print(exc.read().decode("utf-8", errors="replace"))
        return 1
    except urllib.error.URLError as exc:
        print(f"Falha ao acessar o endpoint: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
