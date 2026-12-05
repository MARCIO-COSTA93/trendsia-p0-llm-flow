import logging
import os
import sys
import time
import httpx
from dotenv import load_dotenv
from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    OpenAI,
    RateLimitError,
)

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("classificador_p0")

CATEGORIAS_PADRAO = ["Dúvida", "Reclamação", "Elogio", "Suporte Técnico"]

PROMPT_SISTEMA_PADRAO = (
    "Você é um assistente de triagem de atendimento ao cliente. "
    "Classifique o texto do usuário em EXATAMENTE uma das categorias: "
    "Dúvida, Reclamação, Elogio, Suporte Técnico. "
    "Responda apenas com o nome da categoria."
)

# Valores de referência estimados por 1M de tokens (modelos open-weight / hospedagem equivalente)
CUSTO_ESTIMADO_ENTRADA_1M = 0.15
CUSTO_ESTIMADO_SAIDA_1M = 0.60


class ErroClassificacao(Exception):
    """Erro controlado com mensagem compreensível para o usuário."""


def capturar_entrada() -> str:
    """1. Captura a entrada via CLI, variável de ambiente TEXTO_ENTRADA ou terminal interativo."""
    if len(sys.argv) > 1:
        texto = " ".join(sys.argv[1:])
    elif os.getenv("TEXTO_ENTRADA") is not None:
        texto = os.environ["TEXTO_ENTRADA"]
    elif sys.stdin.isatty():
        texto = input("Digite uma solicitação para classificar: ")
    else:
        texto = ""

    if not texto or not texto.strip():
        raise ErroClassificacao(
            "Nenhuma solicitação foi informada. "
            "Forneça um texto via terminal, argumento CLI ou variável TEXTO_ENTRADA."
        )
    return texto.strip()


def carregar_configuracao() -> dict:
    """2. Carrega e valida parâmetros externos sem expor credenciais nos logs."""
    base_url = (os.getenv("LLM_BASE_URL") or "").strip()
    api_key = (os.getenv("LLM_API_KEY") or "").strip()

    if not base_url:
        raise ErroClassificacao(
            "Configuração ausente: defina LLM_BASE_URL no arquivo .env ou nas variáveis do ambiente."
        )
    if not api_key:
        raise ErroClassificacao(
            "Credencial ausente: defina LLM_API_KEY no arquivo .env ou nas variáveis do ambiente."
        )

    try:
        temperature = float(os.getenv("LLM_TEMPERATURE", "0.2"))
        max_tokens = int(os.getenv("LLM_MAX_TOKENS", "1024"))
        timeout = float(os.getenv("LLM_TIMEOUT", "180"))
    except ValueError:
        raise ErroClassificacao(
            "Configuração inválida: LLM_TEMPERATURE, LLM_MAX_TOKENS e LLM_TIMEOUT devem ser numéricos."
        )

    categorias_env = os.getenv("CATEGORIAS_PERMITIDAS", "")
    categorias = (
        [c.strip() for c in categorias_env.split(",") if c.strip()]
        if categorias_env.strip()
        else CATEGORIAS_PADRAO
    )

    return {
        "base_url": base_url,
        "api_key": api_key,
        "model": os.getenv("LLM_MODEL", "qwen3.5:9b-q4_K_M").strip(),
        "temperature": temperature,
        "max_tokens": max_tokens,
        "timeout": timeout,
        "verify_ssl": os.getenv("LLM_VERIFY_SSL", "true").lower() != "false",
        "system_prompt": os.getenv("SYSTEM_PROMPT", PROMPT_SISTEMA_PADRAO).strip(),
        "categorias": categorias,
        "simular_erro": os.getenv("SIMULAR_ERRO", "").strip().lower(),
    }


def preparar_solicitacao(texto: str, config: dict) -> dict:
    """3. Monta o payload estruturado da requisição ao LLM."""
    return {
        "model": config["model"],
        "messages": [
            {"role": "system", "content": config["system_prompt"]},
            {"role": "user", "content": texto},
        ],
        "temperature": config["temperature"],
        "max_tokens": config["max_tokens"],
    }


def criar_cliente(config: dict) -> OpenAI:
    """Instancia o cliente compatível com OpenAI API."""
    return OpenAI(
        api_key=config["api_key"],
        base_url=config["base_url"],
        timeout=config["timeout"],
        http_client=httpx.Client(verify=config["verify_ssl"]),
    )


def chamar_modelo(payload: dict, config: dict, client=None):
    """4. Executa a chamada ao modelo e trata falhas de rede, autenticação e indisponibilidade."""
    simular = config.get("simular_erro", "")
    if simular == "credencial_invalida":
        raise ErroClassificacao("Falha de autenticação: credencial inválida ou sem permissão de acesso.")
    if simular == "timeout":
        raise ErroClassificacao("O serviço de LLM demorou demais para responder (timeout).")
    if simular == "indisponivel":
        raise ErroClassificacao("Não foi possível conectar ao serviço de LLM (serviço indisponível).")

    cliente = client or criar_cliente(config)
    logger.info(
        "Enviando solicitação ao modelo '%s' (temperature=%.2f, max_tokens=%d, ssl=%s)",
        payload["model"],
        payload["temperature"],
        payload["max_tokens"],
        config["verify_ssl"],
    )

    inicio = time.perf_counter()
    try:
        resposta = cliente.chat.completions.create(**payload)
    except AuthenticationError:
        raise ErroClassificacao("Falha de autenticação: credencial inválida ou sem permissão de acesso.")
    except APITimeoutError:
        raise ErroClassificacao("O serviço de LLM demorou demais para responder (timeout).")
    except APIConnectionError:
        raise ErroClassificacao("Não foi possível conectar ao serviço de LLM (serviço indisponível).")
    except RateLimitError:
        raise ErroClassificacao("Limite de requisições atingido no serviço de LLM. Tente novamente.")
    except APIStatusError as e:
        raise ErroClassificacao(f"Erro retornado pelo serviço de LLM (HTTP {e.status_code}).")
    except Exception:
        raise ErroClassificacao("Erro inesperado ao comunicar com o serviço de LLM.")

    latencia = time.perf_counter() - inicio
    return resposta, latencia


def tratar_resposta(resposta, categorias_validas: list, latencia: float) -> dict:
    """5. Valida o formato da resposta e extrai métricas de tokens e custo estimado."""
    if not resposta or not getattr(resposta, "choices", None):
        raise ErroClassificacao("O serviço retornou uma resposta vazia ou em formato inesperado.")

    conteudo = getattr(resposta.choices[0].message, "content", None)
    if not conteudo or not conteudo.strip():
        raise ErroClassificacao("O modelo retornou uma resposta em branco.")

    categoria = conteudo.strip().rstrip(".")
    if categoria not in categorias_validas:
        raise ErroClassificacao(
            f"Resposta fora das categorias esperadas ({', '.join(categorias_validas)}): {categoria!r}"
        )

    uso = getattr(resposta, "usage", None)
    tokens_entrada = getattr(uso, "prompt_tokens", 0) or 0
    tokens_saida = getattr(uso, "completion_tokens", 0) or 0
    tokens_total = getattr(uso, "total_tokens", tokens_entrada + tokens_saida) or 0

    custo_estimado = (
        (tokens_entrada / 1_000_000) * CUSTO_ESTIMADO_ENTRADA_1M
        + (tokens_saida / 1_000_000) * CUSTO_ESTIMADO_SAIDA_1M
    )

    return {
        "categoria": categoria,
        "latencia_s": round(latencia, 3),
        "tokens_entrada": tokens_entrada,
        "tokens_saida": tokens_saida,
        "tokens_total": tokens_total,
        "custo_estimado_usd": custo_estimado,
    }


def apresentar_resultado(texto: str, resultado: dict) -> None:
    """6. Exibe a classificação e as métricas operacionais de forma legível."""
    logger.info(
        "Classificação concluída com sucesso em %.3fs (tokens=%d)",
        resultado["latencia_s"],
        resultado["tokens_total"],
    )
    print("\n--- Resultado da Triagem ---")
    print(f"Solicitação: {texto}")
    print(f"Categoria:   {resultado['categoria']}")
    print(
        f"Métricas:    latência={resultado['latencia_s']}s | "
        f"tokens={resultado['tokens_total']} "
        f"(entrada={resultado['tokens_entrada']}, saída={resultado['tokens_saida']}) | "
        f"custo_estimado=US$ {resultado['custo_estimado_usd']:.6f}"
    )
    print("----------------------------\n")


def executar_fluxo(texto: str = None, client=None) -> dict:
    """Orquestra as 6 etapas do fluxo de classificação."""
    entrada = texto.strip() if texto is not None else capturar_entrada()
    if not entrada:
        raise ErroClassificacao("Nenhuma solicitação foi informada.")
    config = carregar_configuracao()
    payload = preparar_solicitacao(entrada, config)
    resposta, latencia = chamar_modelo(payload, config, client=client)
    resultado = tratar_resposta(resposta, config["categorias"], latencia)
    apresentar_resultado(entrada, resultado)
    return resultado


def main() -> int:
    print("=== Classificador de Solicitações (P0 LLM Flow) ===")
    try:
        executar_fluxo()
    except ErroClassificacao as e:
        logger.error("Execução encerrada de forma controlada: %s", e)
        print(f"Erro: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())