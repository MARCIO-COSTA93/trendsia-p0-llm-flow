import os
import sys
import httpx
from dotenv import load_dotenv
from openai import (
    OpenAI, AuthenticationError, APITimeoutError,
    APIConnectionError, RateLimitError, APIStatusError,
)

load_dotenv()

CATEGORIAS = ["Dúvida", "Reclamação", "Elogio", "Suporte Técnico"]

PROMPT_SISTEMA = (
    "Você é um assistente de triagem de atendimento ao cliente. "
    "Classifique o texto do usuário em EXATAMENTE uma das categorias: "
    "Dúvida, Reclamação, Elogio, Suporte Técnico. "
    "Responda apenas com o nome da categoria."
)


class ErroClassificacao(Exception):
    """Erro com mensagem amigável para o usuário."""


def criar_cliente() -> OpenAI:
    verificar_ssl = os.getenv("LLM_VERIFY_SSL", "true").lower() != "false"
    return OpenAI(
        api_key=os.getenv("LLM_API_KEY", "sem-chave"),
        base_url=os.getenv("LLM_BASE_URL") or None,
        timeout=30,
        http_client=httpx.Client(verify=verificar_ssl),
    )


def classificar_solicitacao(texto: str, client=None) -> str:
    if not texto or not texto.strip():
        raise ErroClassificacao("Nenhum texto foi informado.")

    client = client or criar_cliente()
    modelo = os.getenv("LLM_MODEL", "qwen3.5:9b-q4_K_M")

    try:
        resposta = client.chat.completions.create(
            model=modelo,
            messages=[
                {"role": "system", "content": PROMPT_SISTEMA},
                {"role": "user", "content": texto},
            ],
            temperature=float(os.getenv("LLM_TEMPERATURE", "0.2")),
        )
    except AuthenticationError:
        raise ErroClassificacao("Chave inválida ou sem permissão.")
    except APITimeoutError:
        raise ErroClassificacao("O serviço demorou demais para responder.")
    except APIConnectionError:
        raise ErroClassificacao("Não foi possível conectar ao serviço.")
    except RateLimitError:
        raise ErroClassificacao("Limite de requisições atingido.")
    except APIStatusError as e:
        raise ErroClassificacao(f"Erro do serviço (HTTP {e.status_code}).")

    categoria = (resposta.choices[0].message.content or "").strip().rstrip(".")
    if categoria not in CATEGORIAS:
        raise ErroClassificacao(f"Resposta fora das categorias: {categoria!r}")
    return categoria


def obter_texto() -> str:
    if len(sys.argv) > 1:
        return " ".join(sys.argv[1:])
    if os.getenv("TEXTO_ENTRADA"):
        return os.environ["TEXTO_ENTRADA"]
    if sys.stdin.isatty():
        return input("Digite uma solicitação: ")
    return ""


def main() -> int:
    print("=== Classificador de Solicitações (P0 LLM Flow) ===")
    try:
        categoria = classificar_solicitacao(obter_texto())
    except ErroClassificacao as e:
        print(f"Erro: {e}")
        return 1
    print(f"Categoria: {categoria}")
    return 0


if __name__ == "__main__":
    sys.exit(main())