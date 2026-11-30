# Relatório de Execução — P0 (Primeiro Fluxo com LLM)

## 1. Evolução por Nível

* **Nível Básico (`p0-basico`):** Construção do núcleo funcional em Python (`main.py`) capaz de receber uma solicitação textual, enviar ao modelo institucional via API compatível com OpenAI, extrair a categoria classificada e exibir no terminal/logs, com dependências declaradas em `requirements.txt` e variáveis externas via `.env`.
* **Nível Intermediário (`p0-intermediario`):** Refatoração do código em seis funções com responsabilidades isoladas (`capturar_entrada`, `carregar_configuracao`, `preparar_solicitacao`, `chamar_modelo`, `tratar_resposta` e `apresentar_resultado`), bloqueio de entradas vazias, tratamento amigável de erros de configuração, autenticação, rede e formato de resposta, além da criação de `.env.example`, `.gitignore` e integração via branch e Pull Request.
* **Nível Avançado (`p0-avancado`):** Externalização completa dos parâmetros do modelo (`LLM_MODEL`, `LLM_TEMPERATURE`, `LLM_MAX_TOKENS`, `LLM_TIMEOUT`, `SYSTEM_PROMPT`), inclusão de logs estruturados sem exposição de credenciais, cálculo de latência e estimativa de custo por chamada, criação de suíte de testes unitários offline (`tests/test_classifier.py`) e validação em ambiente limpo.

## 2. Decisões Principais

1. **Captura híbrida de entrada (`sys.argv`, `TEXTO_ENTRADA` e `input()`):**
   * *Alternativa considerada:* Utilizar apenas `input()` no terminal.
   * *Justificativa:* O portal institucional Devel executa containers em modo não interativo; aceitar argumentos CLI e variáveis de ambiente permite rodar tanto localmente quanto no Devel sem alterar o código.
2. **Cliente OpenAI SDK apontando para o LLM institucional (`LLM_BASE_URL`):**
   * *Alternativa considerada:* Requisições HTTP manuais com `requests` ou uso de API comercial externa.
   * *Justificativa:* O SDK oficial da OpenAI oferece tipagem clara de exceções (`AuthenticationError`, `APITimeoutError`, `APIConnectionError`) e compatibilidade direta com o endpoint institucional do Devel.
3. **Configuração opcional de verificação SSL (`LLM_VERIFY_SSL`):**
   * *Alternativa considerada:* Desabilitar SSL fixamente no código.
   * *Justificativa:* Manter `verify=True` como padrão seguro e permitir `LLM_VERIFY_SSL=false` apenas via configuração externa atende ao certificado interno do Devel sem comprometer boas práticas.

## 3. Testes e Resultados

| Teste | Entrada ou situação | Resultado esperado | Resultado obtido |
| :--- | :--- | :--- | :--- |
| **Entrada válida (real no Devel)** | `"Meu sistema está apresentando erro 500 ao tentar emitir a nota fiscal."` | Classificar como `Suporte Técnico` e exibir métricas de tokens/latência | Classificado como `Suporte Técnico` com 68 tokens e custo estimado exibido |
| **Entrada vazia** | `TEXTO_ENTRADA="   "` sem argumentos CLI | Impedir chamada à API e orientar o usuário | Execução bloqueada com mensagem clara antes da chamada ao LLM |
| **Credencial ausente** | `LLM_API_KEY=""` | Encerrar de forma controlada sem expor segredos | Mensagem `"Credencial ausente: defina LLM_API_KEY..."` e código de saída `1` |
| **Credencial inválida (simulado)** | `AuthenticationError` (HTTP 401) via mock / `SIMULAR_ERRO` | Tratar falha de autenticação com mensagem compreensível | Mensagem `"Falha de autenticação: credencial inválida..."` sem traceback cru |
| **Timeout / Indisponibilidade (simulado)** | `APITimeoutError` e `APIConnectionError` via mock | Informar indisponibilidade do serviço de forma clara | Mensagens específicas de timeout e indisponibilidade exibidas |
| **Suíte unitária offline** | `python -m unittest discover -s tests -v` | Executar todos os testes locais sem acesso à rede | 7 testes executados com sucesso (`OK`) |

## 4. Falhas e Limitações

* **O que aconteceu:** Durante os primeiros testes no portal Devel, o container encerrava sem exibir mensagens nos logs ou falhava por ausência de entrada interativa (`EOFError` ao chamar `input()`). Além disso, a verificação padrão de certificado SSL rejeitava o certificado interno do endpoint institucional.
* **Como foi identificado:** Inspeção dos logs de execução do container no painel do Devel e testes locais simulando execução sem TTY (`< /dev/null`).
* **Como foi tratado:** Adição da flag `-u` no `CMD` do `Dockerfile` (`python -u main.py`), verificação de `sys.stdin.isatty()` combinada com `TEXTO_ENTRADA` e criação da variável `LLM_VERIFY_SSL`.
* **O que permanece:** Como o container no Devel é efêmero e não interativo, cada teste de texto distinto no portal exige atualizar a variável de ambiente `TEXTO_ENTRADA` antes de iniciar a execução.

## 5. Uso de IA no Desenvolvimento

* **Ferramenta utilizada:** Gemini (assistente de IA).
* **Tarefa delegada:** Apoio na estruturação modular das 6 funções em Python, elaboração dos casos de teste unitário com `unittest.mock` e revisão da estrutura da documentação (`README.md` e `RELATORIO_EXECUCAO.md`).
* **Resultado aproveitado:** Organização das exceções específicas da biblioteca `openai`, cálculo de estimativa de tokens/custo e estrutura dos testes offline.
* **Correções e alterações realizadas:** Ajuste manual dos parâmetros de conexão (`LLM_VERIFY_SSL`, `LLM_BASE_URL` e modelo `qwen3.5:9b-q4_K_M`) para adequação à infraestrutura real do portal Devel e simplificação do `Dockerfile`.
* **Forma de verificação:** Execução da suíte de testes unitários offline (`unittest`), testes em ambiente virtual limpo e validação de container Docker tanto localmente quanto no portal Devel.

## 6. Reflexão Final

* **Principal aprendizado:** Integrar um LLM em produção vai muito além de enviar um prompt; exige isolar configurações sensíveis, prever falhas de rede/formato e garantir que qualquer pessoa reproduza o ambiente sem depender da máquina do autor.
* **Competência mais desenvolvida:** Integração programática com APIs de LLM (`C03`) aliada à organização modular e tratamento defensivo de erros em Python (`C01`).
* **Aspecto a aprimorar:** Evoluir futuramente a validação de saída para formatos estruturados (como JSON Schema) e adicionar suporte a processamento em lote de arquivos CSV de atendimento.