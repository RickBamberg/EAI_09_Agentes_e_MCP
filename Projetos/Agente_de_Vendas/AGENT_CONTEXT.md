# AGENT_CONTEXT — EAI_09 / Projetos / Agente_de_Vendas

> **Propósito:** Contexto estruturado para o Assistente Técnico responder questões sobre este projeto via RAG.
>
> **Última atualização:** dezembro 2026  
> **Versão:** 1.0  
> **Submódulo pai:** `EAI_09_Agentes_e_MCP / Projetos`

---

## 1. RESUMO EXECUTIVO

Projeto final do EAI_09: **agente conversacional sobre um banco SQLite de vendas** (`DBVendas.db`, aproximadamente 100 mil transações entre 2010 e 2021).

O agente LLM (DeepSeek `deepseek-chat`) recebe perguntas em português, decide qual ferramenta chamar, executa e responde com tabela Markdown, gráfico (base64) ou planilha Excel.

### Três camadas de entrega

1. **`agente.py`** — núcleo: system prompt + 3 ferramentas + loop ReAct.
2. **`app.py`** — interface Flask (porta 5000) com chatbot HTML + histórico.
3. **`api.py`** — API FastAPI (porta 8001) com autenticação por API Key + Swagger.

**Origem:** migrado do `EAI_07_AI_Generative / 06_Projetos_Reais / Agente_de_Vendas`.

O banco `DBVendas.db` e o pipeline ML (backtest, previsão de demanda) foram construídos **no EAI_07** e chegam prontos — este projeto **consome** o banco, não o constrói. Ver seção 7.

### Três ferramentas expostas ao LLM

- `sql_query(query)` — SELECT → tabela Markdown (máx. 50 linhas).
- `gerar_grafico(query, tipo, titulo, eixo_x, eixo_y, coluna_serie)` — base64 PNG.
- `export_excel(query, nome_arquivo, incluir_grafico)` — `.xlsx` formatado em `outputs/`.

### Números de referência

*Medições realizadas em novembro/2026 com `deepseek-chat`.*

- 14 tabelas.
- `vendas` = 99.942 linhas.
- `itens_vendas` = 100.000 linhas.
- Dimensões:
  - 212 produtos.
  - 22 subcategorias.
  - 7 categorias.
  - 21 marcas.
  - 2 canais ("Internet" / "Loja Física").
  - 18.484 clientes.
  - 31 cidades.
- `previsao_demanda` = 636 linhas (212 produtos × 3 meses).
- `backtest_multinivel` = 36 linhas (4 níveis × 9 anos).
- `modelo_escolhido` = 9 linhas (3 candidatos × 3 níveis).

---

## 2. ESTRUTURA DE ARQUIVOS

```text
Agente_de_Vendas/
├── AGENT_CONTEXT.md              ← este arquivo
├── README.md                     ← pitch humano, setup, resultados
├── agente.py                     ← núcleo: prompt + tools + loop ReAct
├── app.py                        ← Flask 5000 (chatbot + histórico)
├── api.py                        ← FastAPI 8001 (REST + API Key)
├── requirements.txt              ← dependências do projeto
├── estrutura_projeto.txt          ← árvore de diretórios resumida
├── DER.pdf                       ← diagrama entidade-relacionamento
├── data/
│   └── DBVendas.db               ← SQLite, 14 tabelas, ~100k vendas
├── logs/
│   ├── requisicoes.db            ← SQLite: registro de cada requisição
│   └── requisicoes.log           ← log texto (Python logging)
├── mcp_servers/
│   └── vendas_server.py          ← Servidor MCP (expõe as 3 ferramentas via protocolo)
├── notebooks/
│   ├── agente_vendas.ipynb       ← MVP: desenvolvimento iterativo
│   ├── agente_com_mcp.ipynb      ← agente como cliente MCP (novo)
│   └── avaliacao_do_agente.ipynb ← avaliação sistemática (novo)
├── outputs/                      ← planilhas .xlsx exportadas
├── planilhas/                    ← fontes originais EAI_07 (não usadas pelo agente)
│   ├── Clientes.csv / .txt
│   ├── Canal.xlsx / Categoria.xlsx / Cidade.xlsx / Marca.xlsx
│   ├── Produto.xlsx / Subcategoria.xlsx
│   └── vendas_2010_2013.xlsx / _2014_2017.xlsx / _2018_2021.xlsx
└── templates/
    ├── index.html                ← chatbot dark mode
    └── rederiza_api_imagem.html  ← [verificar typo no nome]
```

---

## 3. GLOSSÁRIO PT/EN

| PT | EN | Uso neste projeto |
|---|---|---|
| Agente | Agent | LLM que decide próximo passo |
| Ferramenta | Tool | Função exposta ao LLM (`sql_query`, etc.) |
| Chamada de ferramenta | Tool call | LLM pede execução de uma ferramenta |
| Instrução de sistema | System prompt | Regras que definem o agente |
| Loop ReAct | ReAct loop | Reason → Act → Observe → Repeat |
| Sessão | Session | Conversa isolada (`sessao_id`) |
| Histórico | History | Lista de mensagens `role/content` |
| Consulta | Query | SQL SELECT |
| Tabela de resultado | Result set | Saída de `sql_query` (Markdown) |
| Planilha | Spreadsheet | Arquivo `.xlsx` (openpyxl) |
| Data URI | Data URI | Formato `data:image/png;base64,...` |
| Base64 | Base64 | Encoding do PNG do gráfico |
| Log de requisições | Request log | `logs/requisicoes.{log,db}` |
| Sessão em memória | In-memory session | `sessoes: dict[str, list]` |
| Chave de API | API Key | Header `X-API-Key` (FastAPI) |
| Travessia de caminho | Path traversal | Bloqueio em `/download` e `/excel` |
| Filtro de segurança | Safety filter | Remove `<ds_safety>` do DeepSeek |

---

## 4. PADRÕES DO PROJETO

### 4.1 Setup canônico (`agente.py`, `app.py`, `api.py`)

Bootstrap antes de importar `shared/` (padrão §4.1 do EAI_09):

```python
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

_p = BASE_DIR
while _p != _p.parent and not (_p / 'shared').is_dir():
    _p = _p.parent

sys.path.insert(0, str(_p))

import shared.bootstrap as bs
RAIZ_PROJETAO = bs.setup_from_file(__file__)

from shared.llm_factory import _strip_safety
from shared.tool_runner_ext import executar_com_tools_detalhado
```

### 4.2 Configuração de `.env`

- `app.py` e `api.py` sobem diretórios até encontrar `.env` (máximo de 6 níveis).
- Raiz correta: `Especialista_em_AI_New/.env` (3 níveis acima do projeto).
- Atenção: o caminho antigo `../..` (EAI_07) aponta para `EAI_09_Agentes_e_MCP/` — **não tem `.env` ali**.
- Sempre usar bootstrap.

### 4.3 Loop ReAct (delegado a `shared/`)

`agente.responder()` chama `executar_com_tools_detalhado()` de `shared/tool_runner_ext.py`, que:

- Reaproveita `_get_client`, `_normalizar_args`, `_parse_dsml` do `tool_runner.py`.
- Aceita `historico`, `on_tool_result`, `temperature`.
- Retorna `{texto, historico, iteracoes, tools_usadas}`.

**Nunca reimplementar o loop.**

`shared/tool_runner.py` original continua intacto para os EAI_07/08/09 (dívida técnica: consolidar `_ext` no original quando houver confiança).

### 4.4 Filtro `<ds_safety>`

DeepSeek injeta `<ds_safety>...</ds_safety>` em algumas respostas.

`agente.responder()` aplica `_strip_safety(r['texto'])` no final — mesma regex que `shared/llm_factory.chat()` usa.

**Não reimplementar.**

### 4.5 Captura de side-effects (`__GRAFICO__` / `__EXCEL__`)

Ferramentas retornam strings com prefixo:

- `__GRAFICO__data:image/png;base64,...` → extrai para `resultado['grafico']`.
- `__EXCEL__/caminho/arq.xlsx||mensagem` → extrai caminho para `resultado['excel']`.

Wrappers em `agente.responder()` (`_wrap_grafico`, `_wrap_excel`) fazem isso antes de enviar ao LLM.

O LLM recebe "Gráfico gerado..." em vez do base64 (evita gastar tokens com payload de 100 KB).

### 4.6 Persistência de sessão

`app.py` e `api.py` mantêm `sessoes: dict[str, list]` (janela de 40 mensagens).

**Importante:** salvar `resultado['historico'][-40:]`.

O histórico completo inclui as tool calls intermediárias. Salvar apenas `[user, assistant]` descarta as queries e tabelas que o LLM já viu (bug corrigido no refactor).

### 4.7 Registro de requisições

Cada resposta final grava em `logs/requisicoes.db` (tabela `requisicoes`):

- `sessao_id`
- `timestamp`
- `pergunta`
- `resposta` (500 chars)
- `tem_grafico`
- `tem_excel`
- `tools_usadas`
- `iteracoes`
- `duracao_ms`

Também registra em `logs/requisicoes.log` via logging.

Ambos são compartilhados entre Flask e FastAPI.

### 4.8 Tabelas Markdown

`sql_query()` usa:

```python
df.head(50).to_markdown(index=False)
```

- Precisa de `tabulate>=0.9`.
- Fallback para `to_string()` se ausente.
- Frontend (`index.html`) renderiza `.md-table` com `overflow-x: auto`.

---

## 5. COMPONENTES — CONTEXTO DETALHADO

### 5.1 `agente.py` — núcleo

**System prompt:** f-string com 4 blocos:

1. Identidade.
2. Capacidades (3 tools).
3. Regras críticas (uma query completa, Markdown preservado, "MOSTRAR vs VISUALIZAR", tipos de gráfico, export, insights).
4. Schema DDL das 14 tabelas e 4 exemplos de queries.

`temperature=0` na chamada do LLM (determinismo).

#### Ferramentas

| Nome | Assinatura | Retorno |
|---|---|---|
| `sql_query` | `(query: str) -> str` | Tabela Markdown + [N linha(s)] |
| `gerar_grafico` | `(query, tipo='bar', titulo='', eixo_x='', eixo_y='', coluna_serie='') -> str` | `__GRAFICO__data:image/png;base64,...` |
| `export_excel` | `(query, nome_arquivo='relatorio', incluir_grafico=True) -> str` | `__EXCEL__/caminho.xlsx||N linhas exportadas...` |

#### Retorno de `responder(pergunta, historico, max_iter=8)`

```python
{
    'texto': str,           # markdown final, sem <ds_safety>
    'grafico': str | None,  # data URI base64
    'excel': str | None,    # caminho absoluto
    'iteracoes': int,
    'tools_usadas': list[str],
    'historico': list,      # completo — inclui tool_calls
}
```

### 5.2 `app.py` — Flask (porta 5000)

| Rota | Método | Descrição |
|---|---|---|
| `/` | GET | Chatbot HTML (`templates/index.html`) |
| `/chat` | POST | `{pergunta, sessao_id}` → `{texto, grafico, excel, iteracoes, tools, duracao_ms}` |
| `/limpar` | POST | Limpa sessão em memória |
| `/download/<arquivo>` | GET | Download de Excel em `outputs/` (com proteção path traversal) |
| `/historico` | GET | Últimas 50 requisições (JSON) |
| `/status` | GET | Healthcheck (vendas, modelo, DB path) |

### 5.3 `api.py` — FastAPI (porta 8001)

**Autenticação:** header `X-API-Key` em todos os endpoints, exceto `/docs` e `/redoc`.

**Configuração `.env`:** `API_KEYS=chave1,chave2`. Se ausente → chave temporária `dev-<hex>`.

| Rota | Método | Auth | Descrição |
|---|---|---|---|
| `/pergunta` | POST | Sim | Pergunta completa (`PerguntaRequest`) |
| `/historico` | GET | Sim | Últimas N, filtro opcional `?sessao_id=` |
| `/excel/{arquivo}` | GET | Sim | Download Excel (path traversal bloqueado) |
| `/limpar/{sessao_id}` | POST | Sim | Limpa sessão |
| `/status` | GET | Sim | Healthcheck |
| `/docs` | GET | Não | Swagger UI |
| `/redoc` | GET | Não | ReDoc |

**Modelos Pydantic:**

- `PerguntaRequest` (pergunta: 3–1000 chars, `sessao_id='default'`, `max_iter=8`).
- `PerguntaResponse` (13 campos, incluindo `duracao_ms`).

### 5.4 `notebooks/agente_vendas.ipynb` — MVP (10 células)

Desenvolvimento iterativo. Setup do notebook sobe 3 níveis até `shared/`:

```python
from pathlib import Path

current_dir = Path.cwd()
shared_dir = current_dir.parent.parent.parent / 'shared'
sys.path.insert(0, str(shared_dir))

DB_PATH = os.path.abspath('../data/DBVendas.db')
load_dotenv('../../../.env')
```

**Células:**

1. Imports, `.env`, cliente DeepSeek.
2. `get_connection()` + `listar_tabelas()`.
3. `SCHEMA_DDL`.
4. 3 ferramentas (`sql_query`, `gerar_grafico`, `export_excel`).
5. `TOOLS` (schemas OpenAI) + `FUNCOES`.
6. `SYSTEM_PROMPT`.
7. Loop ReAct (`agente_responder()`).
8. `chat_agente()` interativo (`input()`, comandos limpar/sair).
9. Bateria de 10 perguntas de teste automatizadas.
10. Testes unitários das ferramentas (sem LLM).

### 5.5 `notebooks/agente_com_mcp.ipynb` + `mcp_servers/vendas_server.py`

O notebook demonstra o agente consumindo as ferramentas via **protocolo MCP**.
Para isso, o servidor real está implementado em `mcp_servers/vendas_server.py`
(FastMCP). O notebook usa a conexão in-memory (para didática), mas o arquivo `.py`
permite que o Claude Desktop, Cursor ou LangGraph se conectem via subprocesso (stdio).
A integração de produção (múltiplos servidores MCP) está em `04_Agentes_MCP/`.

### 5.6 `notebooks/avaliacao_do_agente.ipynb` (novo — Chat B)

**Em construção.**

Objetivo: avaliação sistemática — bateria de 20–30 perguntas com respostas esperadas, medir:

- Acerto de ferramenta.
- Latência.
- Tokens.
- Taxa de re-consulta.
- Alucinação de números.

### 5.7 Ferramentas — detalhes de implementação

**`sql_query`:**

- Bloqueia não-SELECT.
- `pd.read_sql` com `row_factory=sqlite3.Row`.
- `to_markdown(index=False)` (fallback `to_string()`).
- Sufixo `[N linha(s)]`.

**`gerar_grafico`:**

- Backend Agg.
- Paleta `['#4f8ef7', '#f7824f', '#4ff79e', '#f74f9e', '#f7d44f']`.
- Fundo `#1a1f2e`.
- Com `coluna_serie` → `df.pivot` (uma série por grupo).
- Sem → apenas `numeric_cols[0]`.
- Tipos: `bar`, `barh`, `line`, `area`, `pizza` (pizza agrupa 8+ fatias em "Outros").
- DPI 130, `figsize=(11, 4.5)`.

**`export_excel`:**

- Header `#1F4E79`.
- Linhas alternadas `#DCE6F1`.
- Bordas `#CCCCCC`.
- Aba "Dados" + aba "Gráfico" (`BarChart` openpyxl) se `incluir_grafico=True` e há coluna numérica.
- `nome_limpo = nome.replace(' ', '_').replace('/', '-')`.

---

## 6. ERROS COMUNS / ARMADILHAS

### 6.1 `.env` no caminho errado após migração

`../..` apontava para a raiz do EAI_07; agora aponta para `EAI_09_Agentes_e_MCP/` (sem `.env`).

Usar `bs.get_project_root() / '.env'` ou subir até encontrar.

### 6.2 `sql_query` retorna ASCII, não Markdown

Se `tabulate` não estiver instalado, `to_markdown()` falha silenciosamente para `to_string()`.

```bash
pip install tabulate>=0.9
```

### 6.3 Coluna `"Erro_%"` precisa de aspas duplas

`%` é especial em SQLite.

```sql
SELECT AVG("Erro_%") FROM backtest_multinivel;
```

Usar aspas duplas sempre.

### 6.4 Data como TEXT

SQLite não tem tipo DATE.

Comparação correta:

```sql
strftime('%Y', Data_Venda) = '2021'
```

Não usar `YEAR()` (não existe no SQLite).

### 6.5 Pivot falha com índice não único

Em `gerar_grafico`, com `coluna_serie`, se a query retornar 2 linhas com mesmo `(eixo_x, coluna_serie)`, `df.pivot()` gera erro.

Adicionar `GROUP BY` na query ou coluna extra de agregação.

### 6.6 Path traversal em `/download`

Flask original não bloqueava path traversal.

**Corrigido:** mesmo tratamento que `/excel/{arquivo}` da FastAPI.

Nunca remover essa proteção.

### 6.7 `max_iter` esgotado

Retorna:

`AVISO: número máximo de iterações atingido.`

Inclui `tools_usadas` e `iteracoes`, mas sem texto parcial.

Se frequente, revisar prompt (LLM está entrando em loop de re-consulta).

### 6.8 DSML com booleanos

`_parse_dsml` do `tool_runner.py` só tenta int/float.

`incluir_grafico=false` chega como string `"false"` (truthy) se cair no caminho DSML.

Não é regressão do refactor — já existia antes.

Documentar se virar problema.

### 6.9 Sessões em memória crescem sem limite

`sessoes` dict sem TTL.

Em produção longa, considerar `OrderedDict` com cap (~500 sessões).

### 6.10 Dois `.env` no projetão

Um em `Especialista_em_AI_New/` (global) e outro possível em `EAI_09_Agentes_e_MCP/` (resíduo da migração).

Sempre usar `bs.get_project_root()` para apontar para o global.

### 6.11 `temperature` default ≠ 0

O `tool_runner.py` original não aceita `temperature`.

Se `agente.responder()` não passar `temperature=0` explicitamente para `executar_com_tools_detalhado`, o DeepSeek usa 1.0 e a resposta varia.

**Sempre passar `temperature=0` no projeto.**

### 6.12 `agente_prompt.py` órfão

Existia como cópia divergente de `agente.py`.

Foi deletado (consolidado em `agente.py`). Se aparecer, é resíduo.

---

## 7. O QUE NÃO ESTÁ AQUI

- **Pipeline ETL:** (`converte_clientes`, `converte_produtos`, `converte_vendas`, `cria_calendario`): estava em `conversor/` no EAI_07. Ficou lá. Os `.xlsx`/`.csv` em `planilhas/` são as fontes originais preservadas — o agente não os lê.

- **Modelos ML:** (`backtest_geral`, `modelo_escolhido_metricas`, `previsao_multi_step`): treinados no EAI_07. As saídas (`backtest_multinivel`, `modelo_escolhido`, `previsao_demanda`, `previsao_pivot`) já estão no `DBVendas.db`.

- **Construção do `DBVendas.db`:** EAI_07. Este projeto consome o banco pronto.

- **MCP server:** `03_MCP/`. O `agente_com_mcp.ipynb` conecta ao servidor, não o constrói.

- **Frameworks de agente:** LangGraph, CrewAI, Microsoft Agent Framework — `05_Frameworks_de_Agentes/`.

- **Fundamentos:** ReAct, planejamento, reflexão — `01_Fundamentos_Agentes/`.

- **Single/tool-using/planner/multi agent:** `02_Agentes/`.

---

## 8. CONEXÕES COM OUTROS MÓDULOS

| De onde vem | O que fornece |
|---|---|
| EAI_07 / `06_Projetos_Reais` | Origem do projeto, banco + ML |
| EAI_08 / `01_LLM_Applications` | Function calling, ToolRunner |
| EAI_08 / `03_Workflows` | Workflow vs agente (decisão de design) |
| EAI_08 / `05_Orchestration` | Orquestração, supervisor |
| EAI_08 / `06_Guardrails` | Guardrails de tools (bloqueio não-SELECT) |
| EAI_09 / `01_Fundamentos_Agentes` | ReAct, plan-and-execute, reflexão |
| EAI_09 / `02_Agentes / tool_using_agent` | Padrão de tool-using agent |
| EAI_09 / `02_Agentes / multi_agent` | Supervisor (conexão futura) |
| `shared/llm_factory.py` | Provider + filtro `<ds_safety>` |
| `shared/tool_runner.py` | Parser DSML, aliases, client |
| `shared/tool_runner_ext.py` | Loop com histórico + on_tool_result + temperature |
| `shared/bootstrap.py` | Descoberta de shared/ e sys.path |

### Para onde vai (futuro)

- **03_MCP** — servidor MCP com as 3 ferramentas.
- **04_Agentes_MCP** — agente como cliente MCP.
- **05_Frameworks_de_Agentes** — mesmo agente em LangGraph/CrewAI.

---

## 9. FAQ

**Q: Flask e FastAPI podem rodar ao mesmo tempo?**

A: Sim. Portas diferentes (Flask 5000, FastAPI 8001). Ambos importam `agente.py` e escrevem em `logs/requisicoes.db`. SQLite suporta múltiplos escritores com WAL.

**Q: Como configurar API Keys na FastAPI?**

A: `API_KEYS=chave1,chave2` no `.env`. Se ausente, gera `dev-<hex>` e imprime no terminal.

**Q: `sessao_id` na API é o mesmo que no Flask?**

A: Não. Memórias separadas. Banco de registro é compartilhado, históricos em memória são independentes.

**Q: Por que o agente chamava `sql_query` duas vezes?**

A: DeepSeek fazia query exploratória e depois enriquecia. Corrigido no prompt com exemplos ❌/✅ e regra "uma única query completa".

Se voltar a acontecer, verificar se `resultado['historico'][-40:]` está sendo salvo (F4) — sem histórico, o LLM pode refazer queries em perguntas de acompanhamento.

**Q: Por que gráficos mostravam séries sobrepostas?**

A: Query com 4+ colunas numéricas era plotada toda de uma vez. Corrigido: sem `coluna_serie`, plota apenas `numeric_cols[0]`.

**Q: Como filtrar por ano em vendas?**

A: `strftime('%Y', Data_Venda) = '2021'` — não `YEAR()`.

**Q: A coluna `Erro_%` precisa de aspas?**

A: Sim, aspas duplas: `"Erro_%"`.

**Q: Como re-executar o ETL sem erros de UNIQUE?**

A: Não é problema deste projeto — ETL está no EAI_07. Aqui o banco chega pronto.

**Q: O histórico de requisições persiste entre restarts?**

A: `logs/requisicoes.db` persiste. `sessoes` (conversa em memória) perde no restart.

**Q: Por que o erro % do modelo de produto é tão alto (46–52%)?**

A: Variabilidade estocástica do nível produto. R² ≈ 0 confirma. Para decisão estratégica, usar canal (5,88%) ou categoria (9,38%).

**Q: Como o agente acessa o banco?**

A: `sqlite3` cru com `row_factory=sqlite3.Row`, `pd.read_sql` para DataFrame.

Nunca usar SQLAlchemy neste projeto (era só no ETL do EAI_07).

**Q: O agente pode modificar o banco?**

A: Não. `sql_query` bloqueia qualquer query que não comece com SELECT. Guardrail simples, mas efetivo.

**Q: O que acontece se tabulate não estiver instalado?**

A: `sql_query` faz fallback para `df.to_string()` — funciona, mas o frontend mostra texto ASCII em vez de tabela formatada.

**Q: Posso usar `shared/tool_runner.py` direto em vez de `tool_runner_ext.py`?**

A: Em outros módulos sim. Neste projeto não — falta histórico, temperature e captura de side-effects. `agente.py` importa especificamente do `_ext`.

**Q: Como medir a qualidade do agente?**

A: `notebooks/avaliacao_do_agente.ipynb` (em construção) — bateria de 20–30 perguntas com respostas esperadas + métricas (acerto de ferramenta, latência, tokens, taxa de re-consulta).

---

## 10. TAGS DE BUSCA

```text
agente vendas flask chatbot sqlite deepseek openai function calling tool use react loop

previsao demanda backtest multinivel random forest histgradientboosting sklearn media movel lag
data leakage rolling shift feature engineering

gerar grafico matplotlib base64 data uri coluna serie pivot multiplas series pizza

export excel openpyxl formatacao download

registro requisicoes historico sessao sqlite logging duracao ms

system prompt few shot query completa uma unica chamada regra critica

tabela markdown tabulate renderizacao html scroll horizontal

dark mode ibm plex mono syne inter css variables frontend reConsultar historico sidebar

fastapi api rest uvicorn autenticacao api key x-api-key pydantic basemodel swagger redoc

sessao_id max_iter duracao_ms grafico base64 excel arquivo download path traversal

flask fastapi porta 5000 8001 compartilhado registro requisicoes

shared llm_factory tool_runner tool_runner_ext bootstrap ds_safety strip_safety

EAI_09 Projetos Agente_de_Vendas migracao EAI_07 06_Projetos_Reais

on_tool_result executar_com_tools_detalhado historico completo temperatura zero

agente_com_mcp avaliacao_do_agente notebooks
```

---

**Versão:** 1.0  
**Módulo pai:** `EAI_09_Agentes_e_MCP`  
**Submódulo:** `Projetos / Agente_de_Vendas`  
**Última atualização:** dezembro 2026