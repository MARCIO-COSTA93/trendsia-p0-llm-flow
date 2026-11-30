import os
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from openai import APIConnectionError, APITimeoutError, AuthenticationError

from main import (
    ErroClassificacao,
    capturar_entrada,
    carregar_configuracao,
    chamar_modelo,
    executar_fluxo,
    preparar_solicitacao,
    tratar_resposta,
)


def _criar_resposta_simulada(conteudo: str, prompt_tokens: int = 45, completion_tokens: int = 3):
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=conteudo))],
        usage=SimpleNamespace(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=prompt_tokens + completion_tokens,
        ),
    )


class TestClassificadorSolicitacoes(unittest.TestCase):
    def setUp(self):
        self.env_base = {
            "LLM_BASE_URL": "https://llm.local.test/v1",
            "LLM_API_KEY": "chave-teste-simulada",
            "LLM_MODEL": "qwen3.5:9b-q4_K_M",
            "LLM_TEMPERATURE": "0.1",
            "LLM_MAX_TOKENS": "20",
            "LLM_TIMEOUT": "15",
            "LLM_VERIFY_SSL": "false",
            "SIMULAR_ERRO": "",
        }

    def test_entrada_vazia_deve_falhar(self):
        with patch.dict(os.environ, {"TEXTO_ENTRADA": "   "}, clear=False):
            with patch("sys.argv", ["main.py"]):
                with self.assertRaises(ErroClassificacao) as ctx:
                    capturar_entrada()
                self.assertIn("Nenhuma solicitação", str(ctx.exception))

    def test_configuracao_credencial_ausente(self):
        env_sem_chave = {**self.env_base, "LLM_API_KEY": ""}
        with patch.dict(os.environ, env_sem_chave, clear=False):
            with self.assertRaises(ErroClassificacao) as ctx:
                carregar_configuracao()
            self.assertIn("Credencial ausente", str(ctx.exception))

    def test_configuracao_url_ausente(self):
        env_sem_url = {**self.env_base, "LLM_BASE_URL": ""}
        with patch.dict(os.environ, env_sem_url, clear=False):
            with self.assertRaises(ErroClassificacao) as ctx:
                carregar_configuracao()
            self.assertIn("Configuração ausente", str(ctx.exception))

    def test_fluxo_completo_simulado_com_sucesso(self):
        cliente_mock = MagicMock()
        cliente_mock.chat.completions.create.return_value = _criar_resposta_simulada("Suporte Técnico.")

        with patch.dict(os.environ, self.env_base, clear=False):
            resultado = executar_fluxo(
                texto="Não consigo acessar minha conta após redefinir a senha.",
                client=cliente_mock,
            )

        self.assertEqual(resultado["categoria"], "Suporte Técnico")
        self.assertEqual(resultado["tokens_total"], 48)
        self.assertGreater(resultado["custo_estimado_usd"], 0)

    def test_credencial_invalida_simulada(self):
        cliente_mock = MagicMock()
        cliente_mock.chat.completions.create.side_effect = AuthenticationError(
            message="Unauthorized", response=MagicMock(status_code=401), body=None
        )

        with patch.dict(os.environ, self.env_base, clear=False):
            config = carregar_configuracao()
            payload = preparar_solicitacao("Qual o horário de atendimento?", config)
            with self.assertRaises(ErroClassificacao) as ctx:
                chamar_modelo(payload, config, client=cliente_mock)
            self.assertIn("Falha de autenticação", str(ctx.exception))

    def test_timeout_e_indisponibilidade_simulados(self):
        cliente_mock = MagicMock()
        cliente_mock.chat.completions.create.side_effect = APITimeoutError(request=MagicMock())

        with patch.dict(os.environ, self.env_base, clear=False):
            config = carregar_configuracao()
            payload = preparar_solicitacao("Excelente atendimento!", config)
            with self.assertRaises(ErroClassificacao) as ctx:
                chamar_modelo(payload, config, client=cliente_mock)
            self.assertIn("timeout", str(ctx.exception).lower())

        cliente_mock.chat.completions.create.side_effect = APIConnectionError(request=MagicMock())
        with patch.dict(os.environ, self.env_base, clear=False):
            config = carregar_configuracao()
            payload = preparar_solicitacao("Excelente atendimento!", config)
            with self.assertRaises(ErroClassificacao) as ctx:
                chamar_modelo(payload, config, client=cliente_mock)
            self.assertIn("indisponível", str(ctx.exception).lower())

    def test_resposta_fora_das_categorias(self):
        resposta_invalida = _criar_resposta_simulada("Categoria Inventada")
        with self.assertRaises(ErroClassificacao) as ctx:
            tratar_resposta(resposta_invalida, ["Dúvida", "Reclamação", "Elogio", "Suporte Técnico"], 0.5)
        self.assertIn("fora das categorias", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()