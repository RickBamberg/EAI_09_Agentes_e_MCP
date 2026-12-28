# Agente de Vendas

Agente conversacional em linguagem natural sobre o banco de dados de vendas `DBVendas.db`. Responde perguntas analíticas, gera gráficos inline e exporta relatórios Excel — tudo via chat ou via API REST autenticada.

---

## O que você vai ver

| Camada | O que faz | Vem de onde |
|---|---|---|
| **Agente LLM** | Recebe pergunta em PT-BR, decide a ferramenta, gera a query e responde com insights | `agente.py` (loop ReAct via `shared/`) |
| **Interface Web** | Chatbot dark mode com painel de histórico e renderização de gráficos | Flask (`app.py`) na porta 5000 |
| **API REST** | Integração com sistemas externos, autenticação via API Key e docs Swagger | FastAPI (`api.py`) na porta 8001 |
| **Banco de Dados** | SQLite com 14 tabelas (vendas, produtos, clientes, previsão de demanda) | Pré-construído no EAI_07 (pipeline ETL/ML) |

Você digita uma pergunta como *"Quais os 5 produtos mais vendidos em 2021?"* e o agente:

1. Decide qual ferramenta usar (SQL, gráfico ou Excel).
2. Gera e executa a query correta no banco.
3. Responde em português com análise e insights dos dados.

| Tipo de pedido | O que acontece |
|---|---|
| Pergunta analítica | Tabela formatada em Markdown + análise em texto |
| *"Gere um gráfico de..."* | Gráfico PNG inline no chat (base64) |
| *"Exporte para Excel"* | Arquivo `.xlsx` formatado disponível para download |

---

## Setup

### 1. Ambiente e Dependências

Recomendado usar o ambiente virtual/conda do projetão (ex: `esp_ai`).

```bash
conda activate esp_ai  # ou seu ambiente do projetão
pip install -r requirements.txt
```

**`requirements.txt`** (arquivo na raiz do projeto):

```text
openai>=1.30
python-dotenv>=1.0
pandas>=2.0
openpyxl>=3.1
tabulate>=0.9
matplotlib>=3.7
flask>=3.0
fastapi>=0.110
uvicorn[standard]>=0.29
```

### 2. Variáveis de Ambiente (`.env`)

O arquivo `.env` fica na **raiz do projetão** (onde está a pasta `shared/`). O `agente.py` usa o `bootstrap` para encontrá-lo automaticamente, não importa de onde você rode.

```env
DEEPSEEK_API_KEY=sk-...
LLM_MODEL=deepseek-chat
LLM_PROVIDER=deepseek

# Para a API FastAPI — lista separada por vírgula
API_KEYS=minha-chave-secreta,outra-chave
```

---

## Como usar

### Opção A: Interface Web (Flask)

```bash
cd EAI_09_Agentes_e_MCP/Projetos/Agente_de_Vendas
python app.py
```

Acesse: [http://localhost:5000](http://localhost:5000)

A tela inicial mostra perguntas prontas. Digite qualquer pergunta e pressione **Enter**.

O painel lateral de histórico lista as consultas com as ferramentas usadas, indicadores de gráfico/Excel e latência. Clique em qualquer item para re-consultar.

### Opção B: API REST (FastAPI)

```bash
cd EAI_09_Agentes_e_MCP/Projetos/Agente_de_Vendas
python api.py
```

Acesse: [http://localhost:8001/docs](http://localhost:8001/docs) para o Swagger UI interativo.

> Flask e FastAPI podem rodar simultaneamente — portas diferentes (5000 e 8001) e compartilham o mesmo banco de registro (`logs/requisicoes.db`).

#### Exemplo de uso da API (cURL)

**Enviar pergunta:**

```bash
curl -X POST http://localhost:8001/pergunta \
  -H "X-API-Key: minha-chave-secreta" \
  -H "Content-Type: application/json" \
  -d '{"pergunta": "Quais os 5 produtos mais vendidos em 2021?", "sessao_id": "app-001"}'
```

**Baixar Excel gerado (se a pergunta anterior tiver exportado):**

```bash
curl -OJ http://localhost:8001/excel/relatorio.xlsx \
  -H "X-API-Key: minha-chave-secreta"
```

---

## Integração MCP (Model Context Protocol)

Este projeto implementa o padrão MCP do EAI_09. Além das interfaces Flask e FastAPI, o agente expõe suas 3 ferramentas (`sql_query`, `gerar_grafico`, `export_excel`) via **protocolo MCP** no arquivo `mcp_servers/vendas_server.py`.

Isso permite que **qualquer cliente MCP** (Claude Desktop, Cursor, LangGraph, CrewAI) se conecte ao banco de vendas sem precisar saber que ele foi escrito em Python ou que usa SQLite.

### 1. Rodando como subprocesso (stdio)

O servidor pode ser executado diretamente pelo terminal:

```bash
python mcp_servers/vendas_server.py
```

---

## Resultados Validados (DeepSeek `deepseek-chat`)

Medições reais feitas via interface Flask com o banco `DBVendas.db` completo (99.942 vendas).

| Tipo de Pergunta | Ferramenta | Latência Média | Observação |
|---|---|---|---|
| Consulta simples (Tabela) | `sql_query` | 4.100 ms | Tabela Markdown perfeitamente alinhada |
| Geração de Gráfico | `gerar_grafico` | 4.600 ms – 5.500 ms | PNG base64 (dark mode) com insights precisos |
| Exportação Excel | `export_excel` | 8.300 ms | Planilha 636 linhas, formatação e gráfico inclusos |
| **Teste F4 (Histórico)** | `gerar_grafico` | 4.500 ms | *"Agora faça um gráfico com esses números"* — não refez `sql_query` |

---

## Armadilhas Conhecidas

1. **`.env` no caminho errado:** Se o `agente.py` não achar a chave da API, verifique se o `.env` está na raiz do projetão (`Especialista_em_AI_New/`), não na raiz do `EAI_09`.

2. **Tabelas desformatadas (ASCII):** Se as tabelas saírem com `\t` em vez de `|`, o pacote `tabulate` não está instalado. Rode `pip install tabulate`.

3. **Coluna `"Erro_%"`:** O caractere `%` é especial no SQLite. Sempre use aspas duplas em queries: `AVG("Erro_%")`.

4. **Datas em texto:** O SQLite não tem tipo DATE. Use `strftime('%Y', Data_Venda) = '2021'`. Nunca use `YEAR()`.

5. **Gráficos sobrepostos:** O prompt instrui o LLM a usar `coluna_serie` (3 colunas) para múltiplas séries. Se ele errar, o código plota apenas a primeira coluna numérica para evitar distorções de escala.

6. **`agente_prompt.py` órfão:** Não edite esse arquivo se ele ainda existir. Todo o código canônico está consolidado em `agente.py`.

---

## Estrutura do Projeto

```text
Agente_de_Vendas/
├── agente.py                  ← núcleo: ferramentas, loop ReAct, logging
├── app.py                     ← interface web Flask (porta 5000)
├── api.py                     ← API REST FastAPI (porta 8001)
├── requirements.txt           ← dependências do projeto
├── mcp_servers/
│   └── vendas_server.py       ← Servidor MCP (expõe as 3 ferramentas via protocolo)
├── templates/
│   └── index.html             ← chatbot dark mode com painel de histórico
├── data/
│   └── DBVendas.db            ← banco SQLite (99.942 vendas, 14 tabelas)
├── planilhas/                 ← fontes originais (Excel + CSV)
├── notebooks/
│   ├── agente_vendas.ipynb       ← MVP do agente: prototipagem
│   ├── agente_com_mcp.ipynb      ← Agente consumindo ferramentas via MCP
│   └── avaliacao_do_agente.ipynb ← Testes automatizados de acurácia
├── logs/
│   ├── requisicoes.db         ← histórico de requisições (compartilhado Flask + API)
│   └── requisicoes.log        ← log em texto plano
└── outputs/                   ← arquivos Excel gerados pelo agente
```

---

## O Banco de Dados (Pré-construído no EAI_07)

O banco `data/DBVendas.db` foi construído e populado no módulo anterior (EAI_07 / 06_Projetos_Reais).

**Este projeto consome o banco pronto** e não precisa rodar o ETL novamente.

- **99.942 pedidos** (2010–2021)
- **100.000 itens**
- **2 canais**
- **212 produtos**
- **18.484 clientes**

**Previsão de demanda:** `previsao_demanda` (636 linhas: 212 produtos × 3 meses).

**Acurácia do backtest:**

- Canal: 5,88% de erro.
- Categoria: 9,38% de erro.
- Produto: 46,71% de erro (alta variabilidade inerente).
