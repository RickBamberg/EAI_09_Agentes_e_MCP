# Agentes com MCP: Descoberta Dinâmica, Multi-Server e Casos de Uso

> Três notebooks que colocam um **agente** (LLM + ToolRunner) na frente de MCP servers. O `ToolRunner` não muda — só a fonte das tools. Em 3 níveis: 1 server (escolha dinâmica), 2 servers (cross-server, parallel), caso de uso real (pesquisa cross-módulo).

## O que você vai ver

| Camada | O que faz | Vem de onde |
|---|---|---|
| **Agente com 1 server** | `ToolRunner` descobre 3 tools via `list_tools()`; LLM escolhe; bridge sync↔async | `03_MCP/03_consumindo_mcp_server` |
| **Multi-server** | 2 servers (`calculadora` + `projeto`); 5 tools agregadas; parallel cross-server | `01` + `02_Agentes/multi_agent` |
| **Caso de uso real** | Pesquisa cross-módulo via `agents://`; 3 reads em parallel; síntese honesta | `01` + `02` + `03_MCP` |

## Setup

```bash
# Na raiz do projetão (que contém shared/):
pip install -r requirements.txt
```

MCP está nas dependências do Chat B. **Recomendado**: `pip install "mcp>=2.0"` (SDK v2).

**Pré-requisito**: rodar `03_MCP/02_construindo_mcp_server` antes — o `04` reusa `03_MCP/mcp_servers/calculadora.py`.

Crie o `.env` na raiz:

```text
LLM_PROVIDER=deepseek
LLM_MODEL=deepseek-chat
DEEPSEEK_API_KEY=sk-...
```

## Como usar

1. Siga a ordem: `01_agente_com_mcp` → `02_multi_mcp_servers` → `03_casos_de_uso_mcp`.
2. Cada notebook é **autocontido** (roda do zero), mas depende do `calculadora.py` do `03_MCP`.
3. Os `.py` em `04_Agentes_MCP/mcp_servers/` são criados pelas células dos notebooks.
4. **`mode='auto'`** é obrigatório (implícito no `Client(params)`). **Não** force `mode='stdio'` — quebra o bridge.
5. Se um notebook falhar, **rode do zero** (Kernel → Restart & Run All).

## Resultados validados

**Ambiente**: DeepSeek / `deepseek-chat` + MCP SDK v2, novembro 2026.

| Notebook | Tempo | Achado principal |
|---|---|---|
| `01_agente_com_mcp` | ~31s/teste | ToolRunner reusado sem mudanças; 3 tools descobertas; Teste 3 sequencializou (dependência real) |
| `02_multi_mcp_servers` | ~33s/teste | **Parallel cross-server materializado**: `ler_resource` (calc) + `contar_notebooks` (projeto) em 1 iteração; 32 notebooks contados |
| `03_casos_de_uso_mcp` | 29.7s | **Parallel cross-módulo**: 3 `agents://` em 1 iteração; **LLM honesto com truncamento** ("as leituras retornaram conteúdo truncado...") |

**Achados transversais**:

- **ToolRunner sem mudanças**: zero edits no `shared/tool_runner.py`. Fonte muda (MCP), interface não.
- **Descoberta dinâmica**: `list_tools()` por spawn. Server adiciona tool → próxima run vê.
- **Parallel materializado 2×**: cross-server (`02`) e cross-módulo (`03`).
- **Sequential quando dependente**: `01` Teste 3 (`ler_resource` → `calcular`). O LLM reconheceu a dependência.
- **LLM honesto**: `03` declarou truncamento em vez de inventar.
- **Custo**: ~30s/teste = ~15s (`mode='auto'`) + 1-3 iterações LLM.

## Armadilhas conhecidas

1. **`mode='stdio'` quebra o bridge.** `run_coroutine_threadsafe` de outro thread é rejeitado pelo anyio em `'stdio'`. Use `mode='auto'` (default).
2. **`mode='auto'` custa ~15s/spawn.** N servers = N × 15s. Em produção sem bridge, `'stdio'` corta para ~3s.
3. **`_make(tool.name, sync)` — closure com argumentos.** Se usar `lambda:` sem argumentos no loop, cai em late binding (todos apontam para o último sync).
4. **`ler_resource` é tool sintética.** MCP separa tools de resources. O notebook envelopa `read_resource()` em tool.
5. **`agents://EAI_09` (root) não existe.** Fallback pega o primeiro `AGENT_CONTEXT.md` alfabeticamente. Use `agents://EAI_09/03_MCP` explícito.
6. **Truncamento 2000 chars.** Suficiente para "o que cobre?", insuficiente para "compare em detalhe". Para análise profunda: FAISS ou paginação.
7. **Colisão de nome de tool entre servers.** Prefixar ou unificar. `ler_resource` foi unificado no `02`.
8. **Parallel cross-server não é parallel real.** `ToolRunner` executa serialmente; o LLM pediu parallel (1 iter com 2 tool_calls). Ganho: LLM vê os 2 resultados juntos.
9. **`buscar_agente_context` é redundante** — o LLM prefere `ler_resource`. Candidata a remoção.
10. **Subprocess orphan.** Se notebook travar, `calculadora.py`/`projeto_mcp.py` fica órfão. `pkill -f mcp_servers` (Linux/Mac) ou Task Manager (Windows).

## Próximos passos

- **`05_Frameworks_de_Agentes/`** — LangGraph, CrewAI, Microsoft Agent Framework (os mesmos padrões com libs externas).
- **`Projetos/Agente_de_Vendas/`** — projeto integrador.

---

**Módulo**: `EAI_09_Agentes_e_MCP`
**Submódulo**: `04_Agentes_MCP`
**Versão**: 1.0 (3 notebooks validados)

---