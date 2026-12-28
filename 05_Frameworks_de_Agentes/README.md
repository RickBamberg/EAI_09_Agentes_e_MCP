## Frameworks de Agentes: LangGraph, CrewAI e Microsoft Agent Framework

> Cinco notebooks que implementam os **mesmos padrões** de `02_Agentes` e `04_Agentes_MCP` em **3 frameworks de mercado** — e comparam com a abordagem manual. O objetivo não é "usar framework porque é moderno", é **entender o que ele adiciona e o que cobra**.

## O que você vai ver

| Camada | O que faz | Vem de onde |
|---|---|---|
| **LangGraph (intro)** | StateGraph, nós/arestas, `create_agent`, roteador condicional | `02_Agentes/multi_agent/01` |
| **LangGraph (avançado)** | Supervisor multi-agente em grafo, checkpointer, human-in-the-loop | `02_Agentes/multi_agent/03` |
| **CrewAI** | `Agent` (role/goal/backstory), `Task`, `Process.sequential` e `.hierarchical` | `02_Agentes/multi_agent` |
| **MAF** | `Agent`, `OpenAIChatClient` (DeepSeek), `SequentialBuilder` (async) | `04_Agentes_MCP` |
| **Comparação** | Mesmo cenário nos 4. Tempo, linhas, async, deps | — |

## Setup — Instalação por framework

### LangGraph

```bash
pip install "langgraph>=1.2.11" "langchain-openai>=0.3" "langchain>=1.0.0"
```

Versões testadas: `langgraph 1.2.25`, `langchain-openai 1.8.5`, `langchain-core 1.8.5`.

### CrewAI

```bash
pip install "crewai>=1.15.27"
```

Versão testada: `crewai 1.15.49`. DeepSeek é **nativo** (prefixo `deepseek/`) — não precisa de `litellm` para DeepSeek.

### Microsoft Agent Framework

```bash
# ⚠⚠⚠ FIXE A VERSÃO — 1.26.1 e 1.26.2 são MALICIOSAS ⚠⚠⚠
pip install "agent-framework==1.26.0"
```

> **🔴 ALERTA DE SEGURANÇA**: As versões `agent-framework 1.26.1` e `1.26.2` (publicadas em 17/nov/2026) contêm um **stealer de credenciais** que roda no startup do Python (via `.pth`). A última versão segura é a **`1.26.0`**. **Nunca** use `pip install agent-framework` sem versão fixa. Se você instalou `1.26.1` ou `1.26.2`, **rotacione todas as credenciais** (API keys, tokens, senhas) e remova o pacote imediatamente.

### Infra compartilhada

```bash
pip install nest_asyncio
```

`nest_asyncio` é **obrigatório** para MAF e CrewAI no Jupyter (ambos têm componentes async que conflitam com o event loop do IPython).

### Verificação de ambiente

```python
import importlib.metadata as md
for pkg in ['langgraph', 'langchain-openai', 'langchain', 'crewai', 'agent-framework', 'nest_asyncio']:
    try:
        print(f"{pkg}: {md.version(pkg)}")
    except md.PackageNotFoundError:
        print(f"{pkg}: NÃO INSTALADO")
```

## Como usar

1. Siga a ordem: `01_langgraph_introducao` → `02_langgraph_avancado` → `03_crewai` → `04_microsoft_agent_framework` → `05_comparacao_frameworks`.
2. Cada notebook é **autocontido** (roda do zero), mas a progressão é pedagógica.
3. **`nest_asyncio.apply()`** está no setup de todos — necessário para MAF e CrewAI.
4. Se um notebook falhar, **rode do zero** (Kernel → Restart & Run All).
5. **CrewAI**: `crew.kickoff()` sync quebra no Jupyter → use `await crew.kickoff_async()`.
6. **MAF**: sempre `agent-framework==1.26.0` (segurança).

## Resultados validados

**Ambiente**: DeepSeek / `deepseek-chat`, novembro 2026.

| Notebook | Tempo | Achado principal |
|---|---|---|
| `01_langgraph_introducao` | ~15-25s | `create_react_agent` deprecated → `create_agent`; `system_prompt=` vs `prompt=`; LLM decompõe na síntese |
| `02_langgraph_avancado` | ~60-90s | Supervisor em grafo (2 workers); checkpointer (`next: ()`); HIL (`interrupt_before` + `invoke(None)`) |
| `03_crewai` | ~90-120s | Sequential 14.4s vs Hierarchical 78.4s (5.4×); manager **amplifica escopo** (30+ tool calls); `kickoff_async()` obrigatório |
| `04_microsoft_agent_framework` | ~20-30s | Versão `1.26.0` segura; async-first; `stream=True` → 149 eventos; `nest_asyncio` obrigatório |
| `05_comparacao_frameworks` | ~10-15s | Manual 2.69s, LangGraph 1.80s, CrewAI 2.48s, MAF **1.70s**; respostas diferentes (temperature=0) |

**Achados transversais**:

- **`create_agent` vs `create_react_agent`** (LangGraph v1.0): `system_prompt=` vs `prompt=` + import diferente. Dual-compat precisa de helper + try/except.
- **CrewAI sequential é rápido** (14.4s) porque não tem LLM no roteamento. **Hierarchical amplifica escopo** (78.4s, 30+ tool calls).
- **MAF é async-first** (`await agent.run()`). `nest_asyncio.apply()` obrigatório.
- **Temperature=0 não é determinístico**: mesmo prompt, respostas diferentes (Manual genérica, LangGraph interpretação errada, CrewAI conta, MAF conta + intuição).
- **Qualidade ≠ framework**: o LLM é o mesmo, variância estatística.
- **Deps acumulam**: ~450MB para os 3 frameworks. Manual: zero.

## Armadilhas conhecidas

1. **`create_react_agent` deprecated** (LangGraph v1.0) → `create_agent` (LangChain). `system_prompt=` (novo) vs `prompt=` (legacy).
2. **`interrupt_before` precisa de checkpointer.** Sem `InMemorySaver`, `invoke(None)` falha.
3. **CrewAI `kickoff()` sync quebra no Jupyter.** Use `await crew.kickoff_async()`. `nest_asyncio` **não** resolve.
4. **CrewAI hierarchical amplifica escopo** (78.4s vs 14.4s sequential). Manager pede tasks mais amplas.
5. **⚠ `agent-framework 1.26.1` e `1.26.2` são MALICIOSAS.** Fixe `==1.26.0`. Rotacione credenciais se instalou.
6. **MAF `nest_asyncio.apply()` obrigatório.** Async-first (`await agent.run()`).
7. **MAF `stream=True` → async iterator; `stream=False` → lista de eventos.** Extração defensiva necessária.
8. **MAF `OpenAIChatClient` precisa de `base_url`** para DeepSeek.
9. **`temperature=0` não é determinístico** em nenhum framework.
10. **Dependências acumulam**: ~450MB para os 3 frameworks no mesmo ambiente. Podem conflitar (`pydantic`/`langchain`).
11. **Frameworks não substituem `ToolRunner`** — function calling é o mesmo conceito.

## Quando usar cada framework

| Cenário | Framework recomendado |
|---|---|
| Agente simples (1-3 tools) | **Manual** (`ToolRunner`) — zero deps |
| Pipeline multi-etapa fixo | **CrewAI sequential** (14.4s) ou **MAF SequentialBuilder** |
| Grafo com estado complexo | **LangGraph** (StateGraph + checkpointer) |
| Supervisor dinâmico | **LangGraph** (add_conditional_edges) |
| Human-in-the-loop | **LangGraph** (interrupt_before) |
| Async-first / Azure | **MAF** |
| Role-based (personas) | **CrewAI** (role/goal/backstory) |

## Próximos passos

- **`Projetos/Agente_de_Vendas/`** — projeto integrador (você indica o momento).

---

**Módulo**: `EAI_09_Agentes_e_MCP`
**Submódulo**: `05_Frameworks_de_Agentes`
**Versão**: 1.0 (5 notebooks validados)

---