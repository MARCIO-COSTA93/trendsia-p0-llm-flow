# Relatório de Execução — P0 (Primeiro Fluxo com LLM)

## 1. Evolução por Nível

* **Nível Básico:** núcleo funcional em Python (`main.py`) que recebe uma solicitação textual, envia ao modelo via API compatível com OpenAI, extrai a categoria e exibe o resultado. Dependências em `requirements.txt` e configuração externa por variáveis de ambiente.
* **Nível Intermediário:** código dividido em seis funções com responsabilidades isoladas (`capturar_entrada`, `carregar_configuracao`, `preparar_solicitacao`, `chamar_modelo`, `tratar_resposta`, `apresentar_resultado`). Bloqueio de entrada vazia, tratamento de erros de configuração, autenticação, rede e formato de resposta, além de `.env.example`, `.gitignore` e uso de branch e Pull Request.
* **Nível Avançado:** parâmetros do modelo externalizados (`LLM_MODEL`, `LLM_TEMPERATURE`, `LLM_MAX_TOKENS`, `LLM_TIMEOUT`, `LLM_VERIFY_SSL`, `SYSTEM_PROMPT`), logs sem exposição de credenciais, cálculo de latência e custo estimado, testes unitários offline (`tests/test_classifier.py`), `Dockerfile` e execução no Devel LLM Portal.

## 2. Decisões Principais

1. **Entrada híbrida (`sys.argv`, `TEXTO_ENTRADA` e `input()`).**
   * *Alternativa:* usar só `input()`.
   * *Justificativa:* o container do portal roda sem terminal interativo. Aceitar argumento e variável de ambiente permite rodar localmente e no portal sem alterar o código.
2. **SDK da OpenAI apontando para o LLM institucional (`LLM_BASE_URL`).**
   * *Alternativa:* requisições HTTP manuais ou API comercial externa.
   * *Justificativa:* o SDK oferece exceções tipadas (autenticação, timeout, conexão, status HTTP) e o endpoint institucional é compatível com esse formato (confirmado por resposta HTTP 200 nos logs).
3. **Verificação SSL configurável (`LLM_VERIFY_SSL`).**
   * *Alternativa:* desabilitar SSL fixo no código.
   * *Justificativa:* o padrão do código é manter a verificação ligada. `LLM_VERIFY_SSL=false` é definido apenas por configuração externa, por causa do certificado interno do endpoint institucional.
4. **Validação da saída do modelo.**
   * *Justificativa:* respostas em branco ou fora das categorias permitidas (`Dúvida`, `Reclamação`, `Elogio`, `Suporte Técnico`) encerram a execução com mensagem clara, em vez de exibir um resultado inválido.
5. **Tentativas automáticas em falhas de comunicação.**
   * *Justificativa:* o SDK da OpenAI repete a requisição até 2 vezes (padrão da biblioteca), como mostram os logs ("retry 1 of 2"). Depois disso, o código encerra de forma controlada com mensagem clara.
6. **Padrões ajustados ao modelo institucional.**
   * *Justificativa:* após os testes no portal, os padrões de `LLM_MAX_TOKENS` e `LLM_TIMEOUT` passaram de 32 e 30 para 1024 e 180, valores com os quais o `qwen3.5` respondeu.

## 3. Testes e Resultados

### 3.1 Testes unitários (offline)

* Comando: `python -m pytest` (também funciona com `python -m unittest discover -s tests -v`).
* Resultado em 05/12/2026: `7 passed` (arquivo `tests/test_classifier.py`).
* Os testes usam mocks e não dependem de rede nem de chave de API.
* Dependência de teste declarada em `requirements-dev.txt`.

### 3.2 Casos cobertos

| Teste | Situação | Resultado esperado | Resultado obtido |
| :--- | :--- | :--- | :--- |
| Entrada vazia | `TEXTO_ENTRADA="   "` e sem argumentos | Bloquear antes de chamar a API | Execução bloqueada com mensagem "Nenhuma solicitação..." |
| Credencial ausente | `LLM_API_KEY=""` | Encerrar de forma controlada, sem expor segredos | Mensagem "Credencial ausente" |
| URL ausente | `LLM_BASE_URL=""` | Encerrar de forma controlada | Mensagem "Configuração ausente" |
| Fluxo completo com sucesso (simulado) | Resposta simulada "Suporte Técnico." | Categoria normalizada e métricas calculadas | Categoria `Suporte Técnico`, 48 tokens, custo estimado maior que zero |
| Credencial inválida (simulada) | `AuthenticationError` via mock | Mensagem compreensível, sem traceback | Mensagem "Falha de autenticação" |
| Timeout (simulado) | `APITimeoutError` via mock | Mensagem específica | Mensagem de timeout |
| Indisponibilidade (simulada) | `APIConnectionError` via mock | Mensagem específica | Mensagem de serviço indisponível |
| Resposta fora das categorias | Mock com "Categoria Inventada" | Rejeitar a resposta | Mensagem "fora das categorias" |

### 3.3 Execuções reais no Devel LLM Portal

Modelo institucional: `qwen3.5:9b-q4_K_M`, endpoint `/v1/chat/completions`, `LLM_VERIFY_SSL=false`.

| Data/hora (UTC) | Configuração | Resultado | O que demonstra |
| :--- | :--- | :--- | :--- |
| 02/12/2026 22:03 | `max_tokens=32` | HTTP 200, mas resposta em branco. Execução encerrada com "O modelo retornou uma resposta em branco." (cerca de 16 s) | Falha tratada |
| 05/12/2026 15:58 | `max_tokens=1024` | HTTP 502 Bad Gateway nas 3 tentativas (1 inicial e 2 retries do SDK). Encerrada com "Erro retornado pelo serviço de LLM (HTTP 502)." | Indisponibilidade tratada |
| 05/12/2026 16:01 | `max_tokens=1024`, timeout padrão (30 s) | Sem resposta em cerca de 30 s por tentativa, 2 retries do SDK. Encerrada com "O serviço de LLM demorou demais para responder (timeout)." | Timeout tratado |
| 05/12/2026 16:05 | `max_tokens=1024`, `LLM_TIMEOUT=180` | **Sucesso.** HTTP 200, categoria `Suporte Técnico`, latência 21,9 s, 260 tokens (78 de entrada e 182 de saída), custo estimado US$ 0,000121 | Fluxo completo |
| 05/12/2026 19:05 | Padrões do código (`max_tokens=1024`, `LLM_TIMEOUT=180`), sem definir essas variáveis, imagem reconstruída | **Sucesso.** HTTP 200, categoria `Elogio` para "Adorei o atendimento, muito obrigado!", latência 114,3 s, 253 tokens (78 de entrada e 175 de saída), custo estimado US$ 0,000117 | Novos padrões funcionam; latência variável exige o timeout de 180 s |

Trecho do log de sucesso (05/12/2026):

```text
[INFO] Enviando solicitação ao modelo 'qwen3.5:9b-q4_K_M' (temperature=0.20, max_tokens=1024, ssl=False)
[INFO] HTTP Request: POST https://llm-internal.softex:9001/v1/chat/completions "HTTP/1.1 200 OK"
[INFO] Classificação concluída com sucesso em 21.927s (tokens=260)

--- Resultado da Triagem ---
Solicitação: Meu aplicativo travou na tela de login
Categoria:   Suporte Técnico
Métricas:    latência=21.927s | tokens=260 (entrada=78, saída=182) | custo_estimado=US$ 0.000121
----------------------------
```

## 4. Falhas e Limitações

* **Execução sem terminal interativo e SSL (primeiros testes):** o container encerrava sem mensagens ou falhava com `EOFError` ao chamar `input()`, e a verificação SSL padrão rejeitava o certificado interno. Foi identificado pelos logs do portal. O tratamento foi o uso de `python -u` no `Dockerfile`, a leitura de `TEXTO_ENTRADA` quando não há terminal e a variável `LLM_VERIFY_SSL`.
* **Resposta em branco com `max_tokens=32`:** a resposta final veio vazia.
* **Timeout de 30 s insuficiente:** a tentativa de 05/12 às 16:01 estourou o tempo.
* **HTTP 502:** instabilidade do servidor do LLM em 05/12, às 15:58. Não é falha do código, mas foi tratada com os retries do SDK e encerramento controlado.
* **Hipótese sobre a causa (não confirmada):** o modelo parece gastar tokens em raciocínio antes da resposta final, já que foram 182 tokens de saída para devolver uma única palavra. Isso explicaria a resposta em branco com 32 tokens e a latência maior. Os valores que funcionaram foram `LLM_MAX_TOKENS=1024` e `LLM_TIMEOUT=180`, que agora são os padrões do código.
* **Limitação:** o container do portal é efêmero e não interativo. Cada texto novo exige alterar `TEXTO_ENTRADA` antes de iniciar.
* **Limitação:** não há teste automatizado para o caso de resposta em branco, que ocorreu de fato no portal.
* **Limitação:** uma variável `TEXTO_ENTRADA` definida, mas vazia, bloqueia a entrada interativa pelo terminal.
* **Latência variável:** o mesmo modelo respondeu em 21,9 s e em 114,3 s em execuções diferentes de 05/12. Hipótese (não confirmada): carga do servidor institucional.

## 5. Uso de IA no Desenvolvimento

* **Ferramentas utilizadas:**
  * Gemini: apoio na estruturação modular das seis funções, nos testes unitários com mocks e na revisão da documentação.
  * Claude (Anthropic), em chat: orientação sobre o fluxo do portal e do Docker, Git e GitHub (branches e Pull Requests), interpretação dos logs de execução, diagnóstico de erros do terminal e revisão da documentação.
* **Resultado aproveitado:** organização das exceções do SDK, estimativa de tokens e custo, estrutura dos testes offline, diagnóstico dos logs do portal e ajuste dos parâmetros de execução.
* **Correções e alterações feitas por mim:** ajuste de `LLM_VERIFY_SSL`, `LLM_BASE_URL` e do modelo para a infraestrutura real do portal, simplificação do `Dockerfile`, e definição de `LLM_MAX_TOKENS=1024` e `LLM_TIMEOUT=180` a partir dos testes no portal.
* **Verificação:** execução dos testes (`python -m pytest`, 7 passed), conferência dos logs do portal e validação da imagem Docker no portal Devel.
* **Segurança:** nenhuma chave real foi commitada. O `.env` está no `.gitignore` e a imagem Docker o ignora por meio do `.dockerignore`.

## 6. Reflexão Final

* **Principal aprendizado:** integrar um LLM vai além de enviar um prompt. Parâmetros como limite de tokens e timeout dependem do modelo, e só os logs reais do ambiente mostraram isso. Também é preciso isolar configurações sensíveis e prever falhas de rede e de formato.
* **Competências mais desenvolvidas:** integração com API de LLM (C03), organização modular e tratamento de erros em Python (C01), e uso de Git com branches e Pull Requests (C02).
* **A aprimorar:** validação de saída em formato estruturado (JSON), processamento em lote e teste automatizado para o caso de resposta em branco.