# Classificador de Solicitações de Atendimento (P0 — Primeiro Fluxo com LLM)

Aplicação em Python que utiliza um modelo de linguagem (LLM) via API compatível com OpenAI para classificar mensagens livres de atendimento ao cliente em categorias predefinidas.

## 1. Problema Escolhido e Público-Alvo

* **Formulação do problema:** Uma pessoa que realiza triagem de atendimento ao cliente precisa transformar mensagens livres enviadas por usuários em uma classificação estruturada por categoria (`Dúvida`, `Reclamação`, `Elogio` ou `Suporte Técnico`), porque atualmente enfrenta lentidão, retrabalho e inconsistência na leitura e distribuição manual dos chamados.
* **Usuário / Público-alvo:** Equipes de suporte técnico, atendimento ao cliente e pequenos negócios que recebem mensagens textuais variadas e precisam direcioná-las rapidamente para o setor responsável.

## 2. Justificativa para o Uso de um LLM

Regras fixas baseadas em palavras-chave falham com facilidade diante de sinônimos, ironia, erros de digitação, textos longos ou mensagens que misturam contexto e pedido (por exemplo: *"Adorei o atendimento anterior, mas hoje o sistema caiu e não consigo emitir nota"*). Um LLM compreende a intenção semântica principal da frase e retorna diretamente a categoria adequada sem exigir manutenção constante de listas de expressões regulares.

## 3. Funcionamento da Solução

O fluxo foi dividido em seis responsabilidades independentes no arquivo `main.py`:

1. **`capturar_entrada()`**: Lê a mensagem via argumento de linha de comando (`sys.argv`), variável de ambiente `TEXTO_ENTRADA` ou entrada interativa (`input()`), bloqueando textos vazios.
2. **`carregar_configuracao()`**: Carrega e valida `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`, `LLM_TEMPERATURE`, `LLM_MAX_TOKENS`, `LLM_TIMEOUT`, `LLM_VERIFY_SSL` e `SYSTEM_PROMPT` a partir de variáveis de ambiente.
3. **`preparar_solicitacao()`**: Monta o payload estruturado contendo o prompt de sistema (regras de classificação) e a mensagem do usuário.
4. **`chamar_modelo()`**: Envia a requisição à API do LLM e trata falhas de autenticação, timeout, indisponibilidade de rede e erros HTTP com mensagens amigáveis.
5. **`tratar_resposta()`**: Valida se a resposta pertence às categorias permitidas e calcula latência, consumo de tokens e estimativa de custo.
6. **`apresentar_resultado()`**: Registra logs operacionais seguros (sem expor chaves) e exibe o resultado formatado.

## 4. Limites do Projeto

Conforme o escopo do P0, esta solução permanece intencionalmente enxuta:
* Execução em linha de comando / container com entrada e saída estritamente textuais.
* Integração com um único modelo de linguagem via API.
* Sem interface gráfica, aplicação web, banco de dados, RAG ou múltiplos agentes.

## 5. Requisitos e Instalação (Ambiente Local)

* **Versão do Python:** Python 3.11 ou superior.
* **Principais bibliotecas (`requirements.txt`):** `openai`, `httpx`, `python-dotenv`.

### Passo a passo para instalação local:

```bash
# 1. Clonar o repositório
git clone https://github.com/MARCIO-COSTA93/trendsia-p0-llm-flow.git
cd trendsia-p0-llm-flow

# 2. Criar e ativar um ambiente virtual limpo
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

# 3. Instalar as dependências declaradas
pip install --upgrade pip
pip install -r requirements.txt
```

### Executando os testes

```bash
pip install -r requirements-dev.txt
python -m pytest
```

Os testes usam mocks, então não precisam de chave nem de acesso a um LLM.

## 6. Configuração do LLM

A aplicação lê toda a configuração de variáveis de ambiente. Localmente, crie um arquivo `.env` a partir do modelo:

```bash
# Windows
copy .env.example .env
# Linux/macOS
cp .env.example .env
```

| Variável | Descrição | Valor usado no LLM institucional |
| :--- | :--- | :--- |
| `LLM_BASE_URL` | Endereço da API compatível com OpenAI | `https://llm-internal.softex:9001/v1` |
| `LLM_API_KEY` | Credencial. O endpoint institucional respondeu sem chave real | `sem-chave` |
| `LLM_MODEL` | Modelo utilizado | `qwen3.5:9b-q4_K_M` |
| `LLM_TEMPERATURE` | Temperatura da geração | `0.2` |
| `LLM_MAX_TOKENS` | Limite de tokens da resposta (padrão no código: `1024`) | `1024` |
| `LLM_TIMEOUT` | Tempo máximo de espera, em segundos (padrão no código: `180`) | `180` |
| `LLM_VERIFY_SSL` | Verificação do certificado SSL (padrão no código: `true`) | `false` (certificado interno) |
| `TEXTO_ENTRADA` | Texto a classificar, quando não há terminal interativo | qualquer mensagem |
| `SIMULAR_ERRO` | Opcional: simula falhas (`credencial_invalida`, `timeout`, `indisponivel`) | vazio |

**Atenção:** o `qwen3.5` gasta tokens em raciocínio antes da resposta final. Em testes no portal, com `LLM_MAX_TOKENS=32` a resposta veio em branco e com timeout de 30 s a chamada falhou. Por isso os padrões do código são `LLM_MAX_TOKENS=1024` e `LLM_TIMEOUT=180`.

Nunca coloque chaves reais no código, no `.env.example` ou no GitHub. O `.env` está no `.gitignore`.

## 7. Como executar

**Localmente:**

```bash
python main.py "Meu aplicativo travou na tela de login"
```

Também é possível definir `TEXTO_ENTRADA` ou rodar sem argumentos para digitar a mensagem.

**No Devel LLM Portal (LLM institucional):**

```bash
docker build -t NOME_DA_IMAGEM:latest .
docker save --output NOME_DA_IMAGEM.tar NOME_DA_IMAGEM:latest
```

(`NOME_DA_IMAGEM` é um identificador único seu, sem caracteres especiais, como exige o portal.)

1. No portal, clique em **Enviar container** e faça o upload do `.tar`.
2. Em **Editar**, informe as variáveis da seção 6, uma por linha, incluindo `TEXTO_ENTRADA`.
3. Clique em **Iniciar**, aguarde o estado voltar para **Parado** e abra **Logs**.

O endpoint `llm-internal.softex:9001` só é acessível de dentro do ambiente do portal, por isso a execução institucional exige o container.

## 8. Testes de sucesso e de falha

* **Testes automatizados:** `python -m pytest` retorna `7 passed`. Cobrem entrada vazia, credencial ausente, URL ausente, fluxo com sucesso simulado, credencial inválida, timeout, indisponibilidade e resposta fora das categorias.
* **Execuções reais no portal (02/12 e 05/12/2026):** sucesso com `Suporte Técnico` em 21,9 s (260 tokens). Falhas tratadas de forma controlada: resposta em branco, HTTP 502 e timeout.
* Os detalhes, com tabelas e logs, estão em [`RELATORIO_EXECUCAO.md`](RELATORIO_EXECUCAO.md).

## 9. Decisões principais

* **Entrada híbrida** (argumento, variável de ambiente e `input()`), porque o container do portal não é interativo.
* **SDK da OpenAI com `LLM_BASE_URL` configurável**, porque o endpoint institucional é compatível com esse formato.
* **Verificação SSL configurável**, mantendo o padrão seguro e desativando só por configuração externa.
* **Validação da saída do modelo**, rejeitando respostas em branco ou fora das quatro categorias.
* **Tentativas automáticas:** o SDK da OpenAI repete a requisição até 2 vezes (padrão da biblioteca) antes de falhar; o código então encerra de forma controlada.

Mais justificativas e alternativas consideradas estão no `RELATORIO_EXECUCAO.md`.

## 10. Declaração de uso de ferramentas de IA

* **Gemini:** apoio na estrutura das seis funções, nos testes unitários com mocks e na revisão da documentação.
* **Claude (Anthropic), em chat:** orientação sobre o portal e o Docker, Git e GitHub (branches e Pull Requests), interpretação dos logs de execução, diagnóstico de erros do terminal e revisão da documentação.
* **Verificação:** executei os testes, conferi os logs reais do portal e validei a imagem Docker no portal. Os valores finais de `LLM_MAX_TOKENS` e `LLM_TIMEOUT` foram definidos por mim a partir desses testes.
* Nenhuma chave real foi commitada.