## AGENT_CONTEXT — EAI_09 / 05_Frameworks_de_Agentes

> **Propósito**: Contexto estruturado para o Assistente Técnico responder questões sobre este submódulo via RAG.
> **Última atualização**: novembro 2026
> **Versão**: 1.0 (5 notebooks validados com DeepSeek)
> **Submódulo pai**: `EAI_09_Agentes_e_MCP`

---

## 1. RESUMO EXECUTIVO

`05_Frameworks_de_Agentes` é o **fechamento do EAI_09**. Os 4 submódulos anteriores ensinaram agentes, multi-agente e MCP **sem frameworks externos** (ToolRunner do `shared/`). Aqui, os **mesmos padrões** são implementados em **3 frameworks de mercado** — **LangGraph**, **CrewAI** e **Microsoft Agent Framework (MAF)** — e comparados com a abordagem manual.

**A pergunta central**: "se eu já sei fazer com `ToolRunner`, por que usar framework?" A resposta (materializada em 5 notebooks):

- **Framework não substitui conceito** — o loop ReAct, tools, supervisor continuam iguais. O framework **orquestra**, não **inventa**.
- **Framework adiciona**: grafo explícito (LangGraph), declaratividade role-based (CrewAI), async-first (MAF), checkpointer, human-in-the-loop, pipelines prontos.
- **Framework cobra**: ~100-200MB por framework, versões que quebram entre minor, async que briga com Jupyter, APIs que mudam (create_agent vs create_react_agent).

**Cobertura do submódulo** (5 notebooks, todos validados):

- **`01_langgraph_introducao`** — StateGraph, nós/arestas, `create_agent`, grafo mínimo + ReAct + roteador condicional.
- **`02_langgraph_avancado`** — Supervisor multi-agente em grafo, `InMemorySaver` (checkpointer), `interrupt_before` (human-in-the-loop).
- **`03_crewai`** — Agents (role/goal/backstory), Tasks, `Process.sequential` (14.4s) vs `Process.hierarchical` (78.4s, 5.4×).
- **`04_microsoft_agent_framework`** — `OpenAIChatClient` (DeepSeek), `Agent`, `SequentialBuilder`. Async-first. ⚠ versão segura `1.26.0` (1.26.1/1.26.2 maliciosas).
- **`05_comparacao_frameworks`** — Mesmo cenário nos 4. Tempo, linhas, async, deps. Tabela final.

**Achados transversais** (números reais, DeepSeek, nov/2026):

| Categoria | Achado |
|---|---|
| **`create_agent` vs `create_react_agent`** | LangGraph v1.0 moveu para `langchain.agents`. `system_prompt=` (novo) vs `prompt=` (legacy). Dual-compat precisa de helper + try/except |
| **Checkpointer** | `InMemorySaver` + `thread_id`. `next: ()` = terminou. `invoke(None, config)` retoma. Sem checkpointer, `invoke(None)` falha |
| **Human-in-the-loop** | `interrupt_before=['no']` pausa antes do nó. `get_state(config).next` mostra próximo. `invoke(None)` aprova |
| **CrewAI sequential vs hierarchical** | Sequential: 14.4s / 2 tool calls. Hierarchical: 78.4s / 30+ tool calls (5.4×). Manager **amplifica escopo**, não só ordem |
| **CrewAI async no Jupyter** | `crew.kickoff()` sync dentro de loop → `RuntimeError`. Fix: `await crew.kickoff_async()` (Solução B) |
| **MAF segurança** | `agent-framework==1.26.0` é a última segura. `1.26.1` e `1.26.2` foram **comprometidas** (stealer de credenciais, nov/2026). **Sempre fixe a versão** |
| **MAF async-first** | `await agent.run()` é o padrão. `nest_asyncio.apply()` obrigatório no Jupyter |
| **MAF stream** | `stream=True` → 149 eventos (verboso). `stream=False` → lista de eventos (precisa extração defensiva) |
| **Comparação 4 frameworks** | Manual 2.69s, LangGraph 1.80s, CrewAI 2.48s, MAF 1.70s. **Diferença dentro da variância** de 2 LLM calls |
| **Temperature=0 cross-framework** | Mesmo prompt, respostas diferentes. Manual genérica, LangGraph interpretação errada, CrewAI mostrou conta, MAF conta + intuição |
| **Qualidade ≠ framework** | CrewAI e MAF deram melhores respostas. Mas o LLM é o mesmo — variância estatística, não mérito do framework |
| **Deps acumuladas** | LangGraph ~100MB, CrewAI ~200MB, MAF ~150MB. Juntos: ~450MB. Manual: zero |

**Relação com `02_Agentes`**: os padrões (dispatch, cooperação, hierarquia, adversarial) do `02_Agentes/multi_agent/` são **reimplementados** com frameworks. LangGraph supervisor = `02_Agentes/03` (manual); CrewAI hierarchical = supervisor; MAF SequentialBuilder = pipeline.

**Relação com `04_Agentes_MCP`**: os frameworks usam **tools** (não MCP diretamente neste submódulo). Mas MCP pode ser integrado — LangGraph tem suporte nativo, CrewAI via `mcps` tool, MAF via `tools=` com MCP client.

---

## 2. ESTRUTURA DE ARQUIVOS

```text
EAI_09_Agentes_e_MCP/05_Frameworks_de_Agentes/
├── AGENT_CONTEXT.md                       ← este arquivo
├── README.md
├── 01_langgraph_introducao.ipynb
├── 02_langgraph_avancado.ipynb
├── 03_crewai.ipynb
├── 04_microsoft_agent_framework.ipynb
└── 05_comparacao_frameworks.ipynb
```

> **Nota**: este submódulo **não cria** arquivos `.py` nem diretórios auxiliares. Tudo é notebook puro (diferente do `03_MCP` e `04_Agentes_MCP`, que criam `mcp_servers/`).

---

## 3. GLOSSÁRIO PT/EN

| Termo PT | Termo EN | Definição |
|---|---|---|
| Framework de agentes | Agent framework | Lib que orquestra LLMs + tools + estado (LangGraph, CrewAI, MAF) |
| Grafo de estados | State graph | LangGraph: nós (funções) + arestas (transições) + estado tipado |
| Estado | State | `TypedDict` (LangGraph) / implícito (CrewAI/MAF) compartilhado entre nós |
| Nó | Node | Função `state -> partial_state` no LangGraph |
| Aresta | Edge | Transição fixa (`add_edge`) ou condicional (`add_conditional_edges`) |
| `create_agent` | create_agent | API LangGraph v1.0+ (substitui `create_react_agent` legacy) |
| `create_react_agent` | create_react_agent | API LangGraph legacy (`langgraph.prebuilt`), deprecated em v1.0 |
| `system_prompt=` | system_prompt | Parâmetro do `create_agent` v1.0+ (substitui `prompt=` legacy) |
| Checkpointer | Checkpointer | Persiste estado do grafo entre invocações (`InMemorySaver` + `thread_id`) |
| `thread_id` | thread_id | Identificador da thread no checkpointer; isola estado |
| `interrupt_before` | interrupt_before | Pausa antes de nó crítico (human-in-the-loop) |
| Time-travel | Time-travel | `get_state()` / `update_state()` inspeciona/força estado |
| Role-based | Role-based | CrewAI: Agent com `role`/`goal`/`backstory` (persona) |
| Agent (CrewAI) | Agent | Persona com role/goal/backstory/tools/llm |
| Task (CrewAI) | Task | Unidade de trabalho com description/expected_output/agent |
| Crew | Crew | Grupo de agents + tasks + process |
| `Process.sequential` | Sequential | Ordem fixa (task1 → task2) |
| `Process.hierarchical` | Hierarchical | Manager LLM delega ordem/execução |
| `manager_llm` | manager_llm | LLM do manager (hierarchical) |
| Async-first | Async-first | MAF: `await agent.run()` é o padrão |
| `OpenAIChatClient` | OpenAIChatClient | Client OpenAI-compatible (DeepSeek via `base_url`) |
| `Agent` (MAF) | Agent | Persona com `instructions` + `client` (MAF) |
| `SequentialBuilder` | SequentialBuilder | Pipeline de N agentes em ordem fixa (MAF) |
| `nest_asyncio` | nest_asyncio | Patch que permite `asyncio.run()` dentro do loop do IPython |
| Token count warning | — | CrewAI com DeepSeek: `len(chars)/4` (sem tokenizer nativo) |
| `kickoff_async()` | kickoff_async | CrewAI async (obrigatório no Jupyter) |
| Amplificação de escopo | Scope amplification | CrewAI hierarchical: manager pede tasks mais amplas que o necessário |

---

## 4. PADRÕES DO SUBMÓDULO

### 4.1 Setup canônico (todos os notebooks)

```python
import sys, os, json, time, asyncio
from pathlib import Path

_p = Path.cwd().resolve()
while _p != _p.parent and not (_p / 'shared').is_dir():
    _p = _p.parent
sys.path.insert(0, str(_p))

import shared.bootstrap as bs
bs.setup()

from dotenv import load_dotenv
load_dotenv(bs.get_project_root() / '.env')

# Fix Jupyter: permite asyncio.run() dentro do loop do IPython
import nest_asyncio
nest_asyncio.apply()

from shared.llm_factory import chat, get_provider_info
```

### 4.2 LangGraph — grafo mínimo

```python
from langgraph.graph import StateGraph, START, END
from typing import TypedDict

class Estado(TypedDict):
    numero: float

def no_a(state): return {'numero': state['numero'] + 1}
def no_b(state): return {'numero': state['numero'] * 2}

g = StateGraph(Estado)
g.add_node('a', no_a)
g.add_node('b', no_b)
g.add_edge(START, 'a')
g.add_edge('a', 'b')
g.add_edge('b', END)
compilado = g.compile()
compilado.invoke({'numero': 5})   # {'numero': 12.0}
```

### 4.3 LangGraph — `create_agent` (v1.0+) com dual-compat

```python
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI

@tool
def somar(a: int, b: int) -> int:
    """Soma dois inteiros."""
    return a + b

llm = ChatOpenAI(
    model='deepseek-chat',
    base_url='https://api.deepseek.com',
    api_key=os.getenv('DEEPSEEK_API_KEY'),
    temperature=0.0,
)

# ── Dual-compat: create_agent (v1.0+) vs create_react_agent (legacy) ──
try:
    from langchain.agents import create_agent as _criar_agente
except ImportError:
    from langgraph.prebuilt import create_react_agent as _criar_agente

# ── Dual-compat: system_prompt= (v1.0+) vs prompt= (legacy) ──
def criar_worker(llm, tools, instrucao):
    try:
        return _criar_agente(llm, tools, system_prompt=instrucao)
    except TypeError:
        return _criar_agente(llm, tools, prompt=instrucao)

agente = criar_worker(llm, [somar], 'Você é um matemático.')
```

### 4.4 LangGraph — supervisor multi-agente

```python
class EstadoSupervisor(TypedDict):
    pergunta: str
    historico: list
    proximo: str
    tarefa_atual: str
    resposta_final: str

def no_supervisor(state):
    # LLM decide próximo worker via JSON
    r = llm.invoke([...])
    d = json.loads(r.content)
    return {'proximo': d['proximo'], 'tarefa_atual': d.get('tarefa', '')}

def rotear(state) -> Literal['matematico', 'pesquisador', 'finalizar']:
    return state['proximo']

g = StateGraph(EstadoSupervisor)
g.add_node('supervisor', no_supervisor)
g.add_node('matematico', no_matematico)
g.add_node('pesquisador', no_pesquisador)
g.add_node('finalizar', no_finalizar)
g.add_edge(START, 'supervisor')
g.add_conditional_edges('supervisor', rotear, {
    'matematico': 'matematico',
    'pesquisador': 'pesquisador',
    'finalizar': 'finalizar',
})
g.add_edge('matematico', 'supervisor')
g.add_edge('pesquisador', 'supervisor')
g.add_edge('finalizar', END)
```

### 4.5 LangGraph — checkpointer + human-in-the-loop

```python
from langgraph.checkpoint.memory import InMemorySaver

# Grafo com checkpointer
grafo = g.compile(checkpointer=InMemorySaver())

config = {'configurable': {'thread_id': 'sessao1'}}
grafo.invoke({'pergunta': '...'}, config=config)

# Time-travel: inspeciona estado
estado = grafo.get_state(config)
# estado.next → () se terminou, ('matematico',) se pausado

# Human-in-the-loop: pausa antes de nó
grafo_hil = g.compile(
    checkpointer=InMemorySaver(),
    interrupt_before=['matematico'],
)
grafo_hil.invoke({'pergunta': '...'}, config=config)
# → pausa em 'matematico'
grafo_hil.invoke(None, config=config)  # aprova e retoma
```

### 4.6 CrewAI — agents + tasks + crew

```python
from crewai import Agent, Task, Crew, Process, LLM
from crewai.tools import tool

@tool("Calcular expressão")
def calcular(expressao: str) -> str:
    """Avalia expressão aritmética."""
    ...

llm = LLM(
    model='deepseek/deepseek-chat',
    api_key=os.getenv('DEEPSEEK_API_KEY'),
    temperature=0.0,
)

matematico = Agent(
    role='Especialista em Matemática',
    goal='Calcular expressões',
    backstory='Matemático com 10 anos de experiência.',
    tools=[calcular],
    llm=llm,
    allow_delegation=False,
)

tarefa = Task(
    description='Calcule 32*30/60',
    expected_output='O número resultado.',
    agent=matematico,
)

crew = Crew(
    agents=[matematico],
    tasks=[tarefa],
    process=Process.sequential,
)

resultado = await crew.kickoff_async()   # async obrigatório no Jupyter
```

### 4.7 CrewAI — hierarchical

```python
crew = Crew(
    agents=[matematico, pesquisador],
    tasks=[t1, t2],
    process=Process.hierarchical,
    manager_llm=llm,   # manager decide ordem/execução
)
```

### 4.8 MAF — chat client + agent + sequencial

```python
from agent_framework import Agent
from agent_framework.openai import OpenAIChatClient
from agent_framework.orchestrations import SequentialBuilder

client = OpenAIChatClient(
    api_key=os.getenv('DEEPSEEK_API_KEY'),
    base_url='https://api.deepseek.com',
    model='deepseek-chat',
)

escritor = Agent(
    client=client,
    instructions='Escreva 2 frases sobre o tema.',
    name='escritor',
)

workflow = SequentialBuilder(participants=[escritor, revisor]).build()

# stream=False → await (resultado final)
resultado = await workflow.run('pergunta', stream=False)

# stream=True → async for (eventos)
async for ev in workflow.run('pergunta', stream=True):
    ...
```

### 4.9 MAF — extração defensiva de resultado

```python
def _extrair_texto(obj, _depth=0):
    """Lida com WorkflowResult, list de eventos, AgentResponse, Message."""
    if obj is None or _depth > 5:
        return ''
    if isinstance(obj, list):
        for ev in reversed(obj):
            data = getattr(ev, 'data', None)
            if data is not None:
                texto = _extrair_texto(data, _depth + 1)
                if texto and texto != '(sem texto)':
                    return texto
        return '(sem texto)'
    for attr in ('output', 'text', 'content'):
        v = getattr(obj, attr, None)
        if v:
            return str(v)
    msgs = getattr(obj, 'messages', None)
    if msgs:
        for m in reversed(msgs):
            t = getattr(m, 'text', None)
            if t:
                return str(t)
    return '(sem texto)'
```

---

## 5. NOTEBOOKS — CONTEXTO DETALHADO

### 5.1 `01_langgraph_introducao.ipynb`

**Objetivo**: entender StateGraph, nós, arestas, `create_agent`, roteador condicional.

**Versões**: `langgraph 1.2.25`, `langchain-openai 1.8.5`, `langchain-core 1.8.5`.

**Resultado validado**:

| Exemplo | Resultado |
|---|---|
| Grafo mínimo (`5 → +1 → *2`) | `12.0` |
| `create_react_agent` (2+3) | `5` (via `somar`) |
| `create_react_agent` (`(2**10)+(3*7)`) | `1045` (via `calcular`, 1 call) |
| Roteador (`2**10+5`) | `precisa_calculo: True` → `1029` |
| Roteador (`O que é MCP?`) | `precisa_calculo: False` → explicação |

**Achados**:

1. **`create_react_agent` deprecated** no LangGraph v1.0. Movido para `langchain.agents.create_agent`. O import antigo emite `LangGraphDeprecatedSinceV10` e será removido em v2.0. **Dual-compat** (`try/except`) resolve.
2. **`create_agent` usa `system_prompt=`**, não `prompt=`. O dual-compat do import **não basta** — precisa de helper para o parâmetro.
3. **LLM decompõe na síntese, não na tool**: `(2**10) + (3*7)` → `calcular` em **1 call**, resposta decompõe `1024 + 21 = 1045` (texto, não tool extra).
4. **Roteador com `add_conditional_edges`** funciona: `Literal` return + mapeamento dict.
5. **`ChatOpenAI` com `base_url` do DeepSeek**: `langchain-openai 1.8.5` funciona com `base_url="https://api.deepseek.com"`.

**Armadilhas específicas**:
- `create_react_agent` deprecated (v1.0)
- `system_prompt=` vs `prompt=`
- `StateGraph` é builder (`.compile()` obrigatório)
- Estado é `TypedDict`
- Nós retornam **patch**, não estado completo
- `@tool` de `langchain_core.tools` (não `langchain.tools`)

### 5.2 `02_langgraph_avancado.ipynb`

**Objetivo**: supervisor multi-agente, checkpointer, human-in-the-loop.

**Resultado validado**:

| Teste | Workers | Resultado |
|---|---|---|
| Teste 1 (`2**10 + 5`) | 1 (`matematico`) | `1029` |
| Teste 2 (`32*30/60` + EAI_09) | 2 (`matematico`, `pesquisador`) | `16` + descrição |
| Checkpointer (turno 1) | — | `next: ()`, `checkpoint_id` presente |
| HIL (pausa) | — | `next: ('matematico',)`, `tarefa_atual` preenchida |
| HIL (retomada) | — | `invoke(None)` completou, `7×6 = 42` |

**Achados**:

1. **`create_agent` vs `create_react_agent` — 2 diferenças**: (a) `prompt` → `system_prompt`; (b) import (`langchain.agents` vs `langgraph.prebuilt`). Dual-compat precisa de **helper + try/except**.
2. **Checkpointer + `thread_id`**: `next: ()` = grafo terminou; `checkpoint_id` = UUID do snapshot. `invoke(None, config)` retoma.
3. **HIL com `interrupt_before`**: pausa antes do nó, `tarefa_atual` preservada, `invoke(None)` continua. Sem checkpointer, `invoke(None)` falha.
4. **Supervisor em grafo**: `add_conditional_edges` faz o loop. Não precisa de `for` — o grafo **é** o loop.
5. **Estado tipado explícito**: `TypedDict` funciona; `state.get('historico', [])` no primeiro invoke (defensivo).

**Armadilhas específicas**:
- `interrupt_before` precisa de `checkpointer`
- `invoke(None)` retoma do checkpoint (não reinicia)
- `get_state(config).next` mostra próximo nó (`()` = terminou)
- `create_agent` com `system=` → `TypeError` (usar `system_prompt=`)
- Supervisor em loop se LLM não finaliza (`recursion_limit` 25)
- `interrupt_before` no `create_agent` interno não funciona (pausa antes do nó do grafo, não da tool)

### 5.3 `03_crewai.ipynb`

**Objetivo**: materializar CrewAI — `Agent`, `Task`, `Crew`, `Process.sequential` e `Process.hierarchical`.

**Versões**: `crewai 1.15.49`, `litellm 1.105.0`. DeepSeek nativo (prefixo `deepseek/`).

**Resultado validado**:

| Processo | Tempo | Tool calls | Comportamento |
|---|---|---|---|
| **Sequential** | **14.4s** | **2** (1 math + 1 research) | Enxuto, determinístico |
| **Hierarchical** | **78.4s** (5.4×) | **30+** | Manager fez math direto + delegou research ampliado |

**Achados**:

1. **Hierarchical é 5.4× mais lento** e **15× mais tool calls**. Não por overhead — por **amplificação de escopo** (manager pediu "COMPLETA" → 30+ `consultar_curso`).
2. **Manager não delegou math** — fez `calcular_expressao_aritmetica` **direto**. O manager tem acesso a **todas as tools** e pode escolher executar ou delegar. Isso quebra a separação "manager coordena, worker executa".
3. **Token count warning** (30+ vezes): `Using an approximate input token count for model 'deepseek-chat': assuming one token per four characters`. **Causa**: CrewAI não tem tokenizer nativo do DeepSeek; usa `len(chars)/4`. **Impacto**: cosmético, mas infla estimativa de custo.
4. **`crew.kickoff()` sync dentro de loop → `RuntimeError`**. Fix: `await crew.kickoff_async()`. `nest_asyncio` **não** resolve (CrewAI tem checagem própria via `inspect.isawaitable`).
5. **`consultar_curso` falhou em várias queries** ("o que o módulo cobre?"). O agente insistiu (30+ calls) até achar. **Achado**: tool com recall baixo faz o agente gastar calls.

**Armadilhas específicas**:
- `crewai` puxa `langchain` + `pydantic` + `litellm` (pode conflitar com `langgraph`)
- DeepSeek prefixo `deepseek/` obrigatório
- `manager_llm` aceita `LLM` instance ou string
- `allow_delegation=False` nos workers (sequential não delega)
- `Crew.kickoff()` retorna `CrewOutput`, não string (usar `str()`)
- `verbose=True` é muito barulhento
- `@tool` do CrewAI ≠ `@tool` do LangChain
- Tasks sem `agent=` explícito → CrewAI tenta inferir
- Hierarchical mais lento e caro
- Sem `checkpointer` built-in
- Sem `interrupt_before` built-in (`human_input=True` na task)

### 5.4 `04_microsoft_agent_framework.ipynb`

**Objetivo**: materializar MAF — `Agent`, `OpenAIChatClient`, `SequentialBuilder`.

**Versão**: **`agent-framework==1.26.0`** (última segura; `1.26.1`/`1.26.2` maliciosas).

**Resultado validado**:

| Item | Resultado |
|---|---|
| Discovery | `agent-framework: 1.26.0` + `✓ Versão SEGURA` |
| Chat Client | `OpenAIChatClient` + DeepSeek |
| Agente simples | Resposta sobre MCP (2 frases) |
| `SequentialBuilder` | 149 eventos (`stream=True`) |
| Extração com `_extrair_texto` | Texto final extraído (após fix) |

**Achados**:

1. **⚠ Versões maliciosas**: `1.26.1` e `1.26.2` (17/nov/2026) têm **stealer de credenciais** (via `.pth` no startup do Python). **Sempre** fixe `==1.26.0`.
2. **MAF é async-first**: `await agent.run()`. Síncrono só com `asyncio.run()` + `nest_asyncio.apply()`.
3. **`OpenAIChatClient` precisa de `base_url`** para DeepSeek. Sem ele, vai para OpenAI e falha.
4. **`SequentialBuilder` é verboso com `stream=True`** (149 eventos para 2 agentes). `stream=False` retorna **lista de eventos** (não objeto com `.text`) — precisa extração defensiva.
5. **`nest_asyncio.apply()` é obrigatório** no Jupyter.

**Armadilhas específicas**:
- ⚠ Versões maliciosas (fixar `1.26.0`)
- `nest_asyncio.apply()` obrigatório
- `base_url` para DeepSeek
- `OPENAI_API_KEY` vs `DEEPSEEK_API_KEY` (passar explicitamente)
- `SequentialBuilder` passa histórico completo
- `stream=False` retorna lista de eventos (não objeto)
- `Agent` vs `ChatAgent` (nome mudou entre versões)
- Versão `1.26.0` é de nov/2026 — verificar PyPI antes de usar

### 5.5 `05_comparacao_frameworks.ipynb`

**Objetivo**: mesmo cenário nos 4 frameworks. Métricas reais.

**Cenário**: "Calcule 32*30/60 e escreva 1 frase explicando".

**Resultado validado**:

| Framework | Tempo | Linhas | Async | Output contém 16? |
|---|---|---|---|---|
| Manual | 2.69s | 5 | sync | ✓ |
| LangGraph | **1.80s** | 30 | sync | ✓ |
| CrewAI | 2.48s | 25 | sync | ✓ |
| **MAF** | **1.70s** ⚡ | 25 | async | ✓ |

**Achados**:

1. **MAF foi o mais rápido** (1.70s), **Manual o mais lento** (2.69s). Contraintuitivo — mas **diferença dentro da variância** de 2 LLM calls. **Não generalizar**.
2. **Mesmo prompt, respostas diferentes** (temperature=0):
   - Manual: genérica ("valor numérico obtido pela operação")
   - LangGraph: interpretação ("número que sucede 15, antecede 17")
   - CrewAI: mostrou conta ("960/60 = 16")
   - **MAF: melhor** (conta + intuição: "equivale a calcular metade de 32")
   
   Materializa achado #1 (temperature=0 não é determinístico) **cross-framework**.

3. **Qualidade ≠ framework**: CrewAI e MAF deram melhores respostas. O LLM é o mesmo — variância estatística, não mérito do framework.
4. **Deps acumuladas**: LangGraph ~100MB, CrewAI ~200MB, MAF ~150MB. Juntos ~450MB. Manual: zero.
5. **Recomendação prática**: para 2 etapas simples, **Manual** é suficiente. Frameworks agregam valor a partir de 3+ agentes, estado complexo, ou async obrigatório.

**Armadilhas específicas**:
- Cada framework tem seu tempo (não há "melhor universal")
- Dependências acumulam (~450MB para os 3)
- `temperature=0` não é determinístico em nenhum
- CrewAI hierarchical amplifica escopo (78.4s vs 14.4s)
- MAF é async-first (`nest_asyncio` obrigatório)
- Versões maliciosas do MAF
- Combinar frameworks no mesmo ambiente pode conflitar
- Frameworks **não substituem** `ToolRunner` (conceito de tool é o mesmo)

---

## 6. ERROS COMUNS / ARMADILHAS

### LangGraph

1. **`create_react_agent` está deprecated** no LangGraph v1.0. Foi movido para `langchain.agents.create_agent`. O import antigo emite `LangGraphDeprecatedSinceV10` e será removido em v2.0.

2. **`create_agent` usa `system_prompt=`**, não `prompt=`. O dual-compat do import **não basta** — o `TypeError` vem no parâmetro, não no import. Fix: helper `criar_worker()` que tenta `system_prompt=` e cai para `prompt=`.

3. **`StateGraph` é builder, não executor.** `.compile()` obrigatório antes de `.invoke()`. Sem isso, `AttributeError`.

4. **Estado é `TypedDict`**, não dataclass/Pydantic. Nós retornam **patch** (partial update), não estado completo.

5. **`interrupt_before` precisa de `checkpointer`.** Sem `InMemorySaver`, `invoke(None)` falha com "no checkpoint".

6. **`invoke(None, config)` retoma do ponto de pausa.** Se passar estado novo, **reinicia**. `update_state(config, {...})` força estado específico.

7. **`get_state(config).next`** mostra próximo nó. `() `= terminou; `('matematico',)` = pausado antes.

8. **Checkpointer salva estado do grafo**, não histórico do LLM. `historico` (dict) persiste; `messages` internas do `create_agent` **não**.

9. **Supervisor em loop** se LLM não finaliza. `recursion_limit` default 25. Monitore histórico.

10. **`interrupt_before` no `create_agent` interno não funciona.** Pausa antes do **nó do grafo**, não da **tool**.

11. **`ChatOpenAI` com `base_url` do DeepSeek**: `base_url="https://api.deepseek.com"` + `api_key=DEEPSEEK_API_KEY`.

### CrewAI

12. **`crewai` puxa `langchain` + `pydantic` + `litellm`.** Pode conflitar com `langgraph` no mesmo ambiente. Se der erro, env separado.

13. **DeepSeek prefixo `deepseek/` obrigatório.** `LLM(model="deepseek/deepseek-chat")` funciona; `LLM(model="deepseek-chat")` falha.

14. **`crew.kickoff()` sync dentro de loop → `RuntimeError`.** Fix: `await crew.kickoff_async()`. `nest_asyncio` **não** resolve (checagem própria via `inspect.isawaitable`).

15. **`manager_llm` aceita `LLM` instance ou string.** String usa `DEEPSEEK_API_KEY` do env automaticamente.

16. **`allow_delegation=False` nos workers** (sequential não delega). No hierarchical, o **manager** delega.

17. **`Crew.kickoff()` retorna `CrewOutput`**, não string. Usar `str(resultado)` ou `resultado.raw`.

18. **`@tool` do CrewAI ≠ `@tool` do LangChain.** `from crewai.tools import tool` + `@tool("Nome")` (nome explícito).

19. **Tasks sem `agent=`** → CrewAI tenta inferir (e pode errar). Sempre passe `agent=`.

20. **Hierarchical mais lento e caro** (manager LLM = 1+ chamada extra por task). Pode **amplificar escopo** (manager pede tasks mais amplas).

21. **Sem `checkpointer` built-in.** `memory=True` (curto prazo) ou integrar vector store.

22. **Sem `interrupt_before` built-in.** `human_input=True` na task (pausa e pede input no terminal).

23. **Token count warning** (30+ vezes): `len(chars)/4` porque CrewAI não tem tokenizer nativo do DeepSeek. Cosmético, mas infla estimativa de custo.

### MAF

24. **⚠ Versões maliciosas**: `agent-framework 1.26.1` e `1.26.2` (17/nov/2026) contêm **stealer de credenciais** (via `.pth`). **Sempre** fixe `==1.26.0`. Se instalou versão maliciosa, **rotacione credenciais**.

25. **`nest_asyncio.apply()` obrigatório no Jupyter.** MAF é async-first (`await agent.run()`). Sem ele, `asyncio.run()` quebra.

26. **`OpenAIChatClient` precisa de `base_url`** para DeepSeek. Sem ele, vai para OpenAI e falha.

27. **`OPENAI_API_KEY` vs `DEEPSEEK_API_KEY`**: o `OpenAIChatClient` lê `OPENAI_API_KEY` por padrão. Passe explicitamente `api_key=os.getenv("DEEPSEEK_API_KEY")`.

28. **`SequentialBuilder` passa histórico completo.** Cada agente vê **todas** as mensagens anteriores (≠ CrewAI, que vê só o resultado da task anterior).

29. **`stream=True` → async iterator** (`async for`). **`stream=False` → coroutine** (`await`). O notebook `04` usou `stream=True` (149 eventos); o `05` precisou `stream=False` + `await`.

30. **`stream=False` retorna lista de eventos**, não objeto com `.text`. Extração defensiva necessária.

31. **`Agent` vs `ChatAgent`**: nome mudou entre versões. Na `1.26.0`, é `Agent`.

32. **Versão `1.26.0` é de nov/2026.** Se lendo em 2027+, verificar PyPI antes de usar. **Nunca** confie cegamente em `pip install` sem versão.

### Cross-framework

33. **Dependências acumulam**: LangGraph ~100MB, CrewAI ~200MB, MAF ~150MB. Juntos ~450MB.

34. **`temperature=0` não é determinístico** em nenhum. O framework orquestra, mas o LLM varia. Mesmo prompt, respostas diferentes (Manual: genérica; LangGraph: interpretação; CrewAI/MAF: conta).

35. **Qualidade ≠ framework.** O melhor output do `05` foi MAF (conta + intuição); o pior foi LangGraph. Variância do LLM, não mérito do framework.

36. **Combinar frameworks no mesmo ambiente pode conflitar.** `crewai` + `langgraph` + `agent-framework` podem brigar por `pydantic`/`langchain`. Use envs separados se necessário.

37. **Framework não substitui `ToolRunner`.** Function calling é o mesmo conceito. O `ToolRunner` do `shared/` é a base didática.

38. **Lines of code é enganoso.** CrewAI "parece" menos código (25), mas cada `Agent`/`Task` tem muitos defaults. LangGraph tem mais boilerplate (30), mas mais explícito.

39. **Manual foi o mais lento no `05`** (2.69s vs MAF 1.70s). Mas a diferença está na variância de 2 LLM calls. **Não generalizar**.

---

## 7. O QUE NÃO ESTÁ AQUI

| Tópico | Onde está |
|---|---|
| Fundamentos de agentes (ReAct, planejamento, reflexão) | `EAI_09/01_Fundamentos_Agentes/` |
| Agentes com `ToolRunner` (sem framework) | `EAI_09/02_Agentes/` |
| Multi-agente manual (dispatch, cooperação, supervisor, adversarial) | `EAI_09/02_Agentes/multi_agent/` |
| MCP (server, client, segurança) | `EAI_09/03_MCP/` |
| Agentes usando MCP | `EAI_09/04_Agentes_MCP/` |
| Projeto integrador Agente de Vendas | `EAI_09/Projetos/Agente_de_Vendas/` |
| Function calling básico | `EAI_08/01_LLM_Applications/` |
| Orquestração determinística | `EAI_08/05_Orchestration/` |
| Guardrails (sem MCP) | `EAI_08/06_Guardrails/` |
| RAG e embeddings | `EAI_07/03_RAG/` |
| Shared `llm_factory`, `tool_runner` | `shared/` |

---

## 8. CONEXÕES COM OUTROS MÓDULOS

### Vem de

- **`02_Agentes`** — os padrões (dispatch, cooperação, hierarquia) são **reimplementados** com frameworks.
- **`02_Agentes/multi_agent/03_supervisor_e_workers`** — base conceitual do LangGraph supervisor.
- **`03_MCP`** — MCP é a fonte de tools (LangGraph tem suporte nativo, CrewAI via `mcps`, MAF via `tools=`).
- **`04_Agentes_MCP`** — agentes com MCP. MAF pode consumir MCP servers.
- **`EAI_08/01_LLM_Applications`** — function calling nativo. Frameworks ficam acima.

### Vai para

- **`Projetos/Agente_de_Vendas`** — projeto integrador. Pode usar framework (ou ToolRunner manual).

### Progressão dentro de `05_Frameworks_de_Agentes`

- `01` (LangGraph básico) → `02` (LangGraph avançado) → `03` (CrewAI) → `04` (MAF) → `05` (comparação).

Cada notebook é **autocontido**, mas a progressão é pedagógica.

---

## 9. FAQ

**Q: Por que usar framework se `ToolRunner` já funciona?**
A: Framework agrega **orquestração** (grafo, checkpointer, human-in-the-loop, pipelines), **declaratividade** (CrewAI role-based), e **async-first** (MAF). Para agente simples, `ToolRunner` basta. Para 3+ agentes, estado complexo, ou HITL, framework economiza código.

**Q: LangGraph vs CrewAI vs MAF — qual escolher?**
A: **LangGraph** = grafo explícito, checkpointer, HITL, multi-agente complexo. **CrewAI** = role-based declarativo, pipeline rápido (sequential 14.4s). **MAF** = async-first, integração Azure, workflows corporativos. **Manual** = controle total, sem deps.

**Q: `create_agent` vs `create_react_agent` — qual usar?**
A: **`create_agent`** (novo, `langchain.agents`) — LangGraph v1.0+. **`create_react_agent`** (legacy, `langgraph.prebuilt`) — deprecated, será removido em v2.0. Dual-compat (`try/except`) cobre ambos.

**Q: `system_prompt=` vs `prompt=` — qual?**
A: **`system_prompt=`** no `create_agent` (v1.0+); **`prompt=`** no `create_react_agent` (legacy). Dual-compat: helper que tenta `system_prompt=` e cai para `prompt=`.

**Q: `crew.kickoff()` dá `RuntimeError` no Jupyter. Por quê?**
A: CrewAI 1.15.x recusa `kickoff()` sync dentro de event loop. Fix: `await crew.kickoff_async()`. `nest_asyncio` **não** resolve (checagem própria via `inspect.isawaitable`).

**Q: `crew.kickoff_async()` vs `nest_asyncio`?**
A: `kickoff_async()` é o caminho canônico do CrewAI. `nest_asyncio` não funciona para o CrewAI (diferente do MAF, que funciona com `nest_asyncio`).

**Q: `agent-framework 1.26.1` é seguro?**
A: **NÃO.** `1.26.1` e `1.26.2` (17/nov/2026) foram **comprometidas** com stealer de credenciais (via `.pth` no startup do Python). A última segura é **`1.26.0`**. Se instalou versão maliciosa, **rotacione credenciais**.

**Q: `SequentialBuilder` retorna o quê?**
A: Com `stream=False`, retorna **lista de eventos** (não objeto com `.text`). Com `stream=True`, async iterator. Extração defensiva necessária (`_extrair_texto`).

**Q: MAF é mais rápido que LangGraph?**
A: No `05`, MAF 1.70s vs LangGraph 1.80s. **Diferença dentro da variância** de 2 LLM calls. Não generalizar. Em outra run, a ordem pode inverter.

**Q: `temperature=0` é determinístico?**
A: **Não.** Em nenhum framework. Mesmo prompt, respostas diferentes (Manual genérica, LangGraph interpretação errada, CrewAI conta, MAF conta + intuição). Materializa armadilha #1 do catálogo.

**Q: CrewAI hierarchical vale a pena?**
A: Depende. Sequential (14.4s) é rápido e determinístico. Hierarchical (78.4s) é 5.4× mais lento e amplifica escopo. Use hierarchical quando a ordem **não é óbvia** e o manager precisa validar/refazer.

**Q: `Process.sequential` do CrewAI é igual ao `SequentialBuilder` do MAF?**
A: Conceito similar (pipeline em ordem fixa). Diferença: CrewAI passa só o resultado da task anterior; MAF passa o **histórico completo** de mensagens.

**Q: Combinar LangGraph + CrewAI + MAF no mesmo ambiente?**
A: Pode, mas `crewai` puxa `langchain` + `pydantic` + `litellm`, que podem conflitar com `langgraph`. Se der erro, env separado.

**Q: Qual foi o mais verboso?**
A: MAF com `stream=True` (149 eventos para 2 agentes). CrewAI com `verbose=True` também é barulhento. Para produção, `stream=False`/`verbose=False`.

**Q: `nest_asyncio` é obrigatório?**
A: Para **MAF** e **CrewAI** no Jupyter, sim (ambos têm componentes async). Para **LangGraph**, não (é sync por padrão).

---

## 10. TAGS DE BUSCA

`#eai-09` `#05-frameworks` `#langgraph` `#crewai` `#microsoft-agent-framework` `#maf` `#stategraph` `#create-agent` `#create-react-agent` `#system-prompt` `#checkpointer` `#inmemorysaver` `#thread-id` `#interrupt-before` `#human-in-the-loop` `#time-travel` `#agent` `#task` `#crew` `#process-sequential` `#process-hierarchical` `#manager-llm` `#sequentialbuilder` `#openaichatclient` `#async-first` `#nest-asyncio` `#kickoff-async` `#kickoff` `#langchain-agents` `#deprecated` `#v1-v2-compat` `#token-count-warning` `#amplificacao-de-escopo` `#parallel-tool-calls` `#temperature-0` `#nao-deterministico` `#qualidade-vs-framework` `#deps-acumuladas` `#compat-langgraph-crewai-maf` `#versao-maliciosa` `#stealer-credenciais` `#seguranca-pypi` `#deepseek` `#openai-compatible`

---

**Versão**: 1.0 (5 notebooks validados)
**Módulo pai**: `EAI_09_Agentes_e_MCP`
**Submódulo**: `05_Frameworks_de_Agentes`
**Última atualização**: novembro 2026

---