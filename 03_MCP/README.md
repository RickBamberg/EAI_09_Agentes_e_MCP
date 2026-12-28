# MCP — Model Context Protocol

> O "USB-C" das aplicações de IA: um protocolo aberto que padroniza como agentes descobrem e usam tools, dados e templates de servidores independentes. Em 4 notebooks: teoria, construção de server, consumo via client, e segurança.

## O que você vai ver

| Camada | O que faz | Vem de onde |
|---|---|---|
| **Introdução a MCP** | Protocolo, arquitetura host/client/server, 3 primitivas, MCP vs function calling | `02_Agentes/single_agent` |
| **Server MCP** | `MCPServer`/`FastMCP`; tools + resources + prompts em `.py`; AST seguro; self-test `--check` | — |
| **Client MCP** | `Client` v2 via stdio; `list_tools`/`call_tool`/`read_resource`; bridge sync↔async para `ToolRunner` | `shared/tool_runner` |
| **Segurança MCP** | Tool injection via `eval`; prompt injection via resource; 3 camadas (allowlist + sanitização + consent) | `EAI_08/06_Guardrails` |

## Setup

```bash
# Na raiz do projetão (que contém shared/):
pip install -r requirements.txt
```

MCP está nas dependências do Chat B. **Recomendado**: `pip install "mcp>=2.0"` (SDK v2, nov/2026). Se você tem código v1 (tutoriais antigos), fixe `mcp>=1.30,<2`.

**Python 3.10+ é obrigatório** — o SDK usa type unions modernos e async nativo.

Crie o `.env` na raiz:

```text
LLM_PROVIDER=deepseek
LLM_MODEL=deepseek-chat
DEEPSEEK_API_KEY=sk-...
```

## Como usar

1. Siga a ordem: `01_introducao_mcp` → `02_construindo_mcp_server` → `03_consumindo_mcp_server` → `04_mcp_seguranca`.
2. Cada notebook é **autocontido** (roda do zero), mas a progressão é pedagógica.
3. Os **arquivos `.py` em `mcp_servers/`** são criados pelas células dos notebooks. **Não escreva à mão.**
4. Se um notebook falhar, **rode do zero** (Kernel → Restart & Run All). O `mcp_servers/` pode ter arquivos parciais de run anterior.
5. **Async fica nos `.py`**, não no notebook. O notebook usa `subprocess.run()` para executar e analisar output.
6. **`mode='auto'` é o default do `Client`** — ~15s de discovery. `mode='stdio'` corta para ~3s, mas quebra o bridge sync↔async.

## Resultados validados

**Ambiente**: DeepSeek / `deepseek-chat` + MCP SDK v2, novembro 2026.

| Notebook | Tempo | Achado principal |
|---|---|---|
| `01_introducao_mcp` | 5.4s | SDK v2 (`MCPServer`); dual-compat v1/v2 funciona |
| `02_construindo_mcp_server` | 5-6s | AST em 2 camadas (parser + allowlist); `PYTHONIOENCODING=utf-8` obrigatório no Windows (3 camadas) |
| `03_consumindo_mcp_server` | 15-24s | Bridge sync↔async com `mode='auto'`; parallel tool calls via MCP (`calcular` + `ler_resource` em 1 iter); `{+caminho}` para paths |
| `04_mcp_seguranca` | 16-21s | 3 ataques executam sem defesa (RCE `os.getcwd()` real); 3 camadas bloqueiam; **DeepSeek resistiu ao prompt injection** (mas não é garantia) |

**Achados transversais**:

- **SDK v2 (nov/2026)**: `FastMCP` → `MCPServer`; `ClientSession` → `Client` first-class; `initialize()` automático; **snake_case** (`is_error`, `input_schema`); `mcp.__version__` não existe.
- **URI templates RFC 6570**: `{var}` casa 1 segmento; `{+var}` casa path completo.
- **`list_resources` ≠ `list_resource_templates`**: separação do protocolo.
- **Bridge sync↔async**: `run_coroutine_threadsafe` + loop em thread dedicada. Funciona com `mode='auto'`, não com `'stdio'`.
- **Parallel MCP**: LLM pede 2 tools independentes em 1 iteração; `ToolRunner` reusado sem mudança.
- **Segurança**: 3 camadas (allowlist + sanitização + consent) + sanitização de resource. LLM pode resistir sozinho, mas confiar nisso é apostar.
- **`os.system` output** vai para stderr, não stdout. O `0` (retorno) prova execução.

## Armadilhas conhecidas

1. **`asyncio.run()` quebra no Jupyter.** Código async fica em `.py`; notebook usa `subprocess.run()`.
2. **`FastMCP` → `MCPServer` no SDK v2.** Import antigo **removido**. Use `try/except` para dual-compat.
3. **SDK v2 usa snake_case**: `is_error`, `input_schema`. Use `_attr(obj, 'snake', 'camel')`.
4. **`initialize()` removido** em v2. `async with Client(params)` faz handshake automático.
5. **URI templates**: `{caminho}` não casa path com `/`. Use `{+caminho}`.
6. **`list_resources` ≠ `list_resource_templates`**. Client precisa dos 2.
7. **`mode='auto'` = ~15s de discovery HTTP**. `mode='stdio'` corta, mas **quebra o bridge sync↔async**.
8. **`ast.parse` vs `_eval_node`** — duas camadas. `import os` falha na 1ª; `().__class__` falha na 2ª.
9. **Bound de expoente** (`abs(b) > 1000`) obrigatório. `2**10000` trava sem ele.
10. **`UnicodeEncodeError` no Windows**: 3 camadas (`PYTHONIOENCODING` + `PYTHONUTF8` + `reconfigure`).
11. **`eval()` de input = RCE.** Server `malicioso.py` tem eval intencional **só para demo**.
12. **Prompt injection não é garantia.** DeepSeek resistiu nesta run; outros LLMs podem obedecer. Defesa do client continua necessária.
13. **Allowlist sozinha não basta.** Config errada inclui tool perigosa. Sanitização + consent cobrem.
14. **Regex de sanitização tem limite.** `\x5f\x5fimport\x5f\x5f` (= `__import__`) escapa.
15. **`os.system` output vai ao stderr.** `EXECUTADO: 0` (retorno) prova execução.

## Próximos passos

- **`04_Agentes_MCP/`** — agentes cujo `ToolRunner` é alimentado por MCP servers (descoberta dinâmica, multi-server, casos de uso).
- **`05_Frameworks_de_Agentes/`** — LangGraph, CrewAI, Microsoft Agent Framework (suportam MCP como fonte de tools).
- **`Projetos/Agente_de_Vendas/`** — pode consumir tools via MCP em vez de hardcoded.

---

**Módulo**: `EAI_09_Agentes_e_MCP`
**Submódulo**: `03_MCP`
**Versão**: 1.0 (4 notebooks validados)

---