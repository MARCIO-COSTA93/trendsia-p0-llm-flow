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

* **Versão do Python:** Python 3.11 ou superior (`python:3.11-slim` no container).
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