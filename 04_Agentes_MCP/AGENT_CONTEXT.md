# AGENT_CONTEXT — EAI_09 / 04_Agentes_MCP

> **Propósito**: Contexto estruturado para o Assistente Técnico responder questões sobre este submódulo via RAG.
> **Última atualização**: novembro 2026
> **Versão**: 1.0 (3 notebooks validados com DeepSeek + MCP SDK v2)
> **Submódulo pai**: `EAI_09_Agentes_e_MCP`

---

## 1. RESUMO EXECUTIVO

`04_Agentes_MCP` é o **elo entre agentes e MCP**. O `03_MCP` construiu o **server** (`calculadora.py`) e o **client** (chama `list_tools`/`call_tool` explicitamente). Aqui, o **agente** (LLM + `ToolRunner`) decide **quais** tools chamar — o client vira infraestrutura invisível.

**A pergunta central**: se `02_Agentes` já tem `ToolRunner` funcionando com tools hardcoded, **o que muda** quando as tools vêm via MCP?

**Resposta (materializada em 3 notebooks)**:

- **Nada no `ToolRunner`** — reusado **sem mudanças**. Aceita schemas (dicts) + funções (callables), a fonte é irrelevante.
- **Tudo na fonte** — schemas vêm de `list_tools()` (runtime, dinâmico); implementações vêm de `call_tool()` (bridge sync↔async); descoberta é **por spawn**, não estática.
- **Novo poder** — **multi-server** (agente orquestra 2+ servers) e **parallel cross-server** (tools independentes de servers diferentes em 1 iteração).
- **Novo custo** — `mode='auto'` do `Client` faz discovery HTTP (~15s/spawn). 2 servers = ~30s só de startup.

**Cobertura do submódulo** (3 notebooks, todos validados):

- **`01_agente_com_mcp`** — 1 MCP server (`calculadora.py`), 3 tools. Agente decide, itera (1-3 iters). Testa simples/complexa/domínio.
- **`02_multi_mcp_servers`** — 2 MCP servers (`calculadora.py` + `projeto_mcp.py` novo), 5 tools. Agente orquestra cross-server. Testa sequential e parallel.
- **`03_casos_de_uso_mcp`** — caso de uso real: pesquisa cross-módulo via `agents://`. Agente lê 3 `AGENT_CONTEXT.md` em parallel e sintetiza.

**Achados transversais** (números reais, DeepSeek + MCP SDK v2, nov/2026):

| Categoria | Achado |
|---|---|
| **ToolRunner reutilizado** | Zero mudanças no `shared/tool_runner.py`. Schemas vêm de `list_tools()`, funções de `call_tool()` via bridge. O agente **não sabe** que é MCP |
| **Descoberta dinâmica** | `list_tools()` a **cada spawn**. Se o server adicionar tool nova, próxima run vê. Sem cache (limitação documentada) |
| **Bridge sync↔async** | `run_coroutine_threadsafe` + loop dedicado. Funciona com `mode='auto'`; **não** com `mode='stdio'` (anyio rejeita) |
| **Parallel cross-server** | Materializado no `02` Teste 2: `ler_resource` (calculadora) + `contar_notebooks` (projeto) em **1 iteração** |
| **Parallel cross-módulo** | Materializado no `03`: 3 `ler_resource('agents://EAI_0X')` em **1 iteração** |
| **Sequential quando dependente** | `01` Teste 3: `ler_resource('info://curso')` → `calcular('11*20')` (2 iters — correto, dependência real) |
| **LLM honesto com truncamento** | `03`: o agente declarou explicitamente *"as leituras do EAI_07 e EAI_08 retornaram conteúdo truncado"*. Não inventou o que não viu |
| **`buscar_agente_context` redundante** | `02` + `03`: o LLM **não chamou** essa tool, preferiu `ler_resource` (descrição mais atrativa). Candidata a remoção no `projeto_mcp.py` |
| **Truncamento 2000 chars** | `agents://` trunca em 2000. Suficiente para "o que cobre?", insuficiente para "compare em detalhe" (EAI_07 tem ~15KB) |
| **Custo de iterações** | `mode='auto'` (~15s) + 1-3 iterações LLM (~2-3s cada) = ~30s/teste. Sem bridge (só `await`), cairia para ~15s |

**Relação com `03_MCP`**: o `03` ensinou **o que é MCP** (server + client isolados). O `04` ensina **como agentes usam MCP**. A ponte é o `ToolRunner` — que o aluno já conhece do `02_Agentes`. O `04` só troca a **fonte** das tools.

**Relação com `05_Frameworks`**: os 3 notebooks usam **MCP + ToolRunner manual** (controle total). O `05` mostra os mesmos padrões em **LangGraph, CrewAI, MS Agent Framework** (libs externas). O `04` é a base: entender o que acontece por baixo antes de usar framework.

---

## 2. ESTRUTURA DE ARQUIVOS

```text
EAI_09_Agentes_e_MCP/04_Agentes_MCP/
├── AGENT_CONTEXT.md                       ← este arquivo
├── README.md
├── 01_agente_com_mcp.ipynb                (1 server; 3 testes)
├── 02_multi_mcp_servers.ipynb             (2 servers; cross-server)
├── 03_casos_de_uso_mcp.ipynb              (caso de uso: pesquisa cross-módulo)
└── mcp_servers/                           (criado pelas células dos notebooks)
    ├── agente_simples_mcp.py              ← 01 cria (~180 linhas)
    ├── projeto_mcp.py                     ← 02 cria (~110 linhas)
    ├── agente_multi_mcp.py                ← 02 cria (~200 linhas)
    └── agente_pesquisa.py                 ← 03 cria (~160 linhas)
```

> **Nota**: o `calculadora.py` **não é re-criado** no `04`. Ele vive em `03_MCP/mcp_servers/calculadora.py` e é **reusado** pelos 3 notebooks do `04` (via `CALCULADORA = _p / 'EAI_09_Agentes_e_MCP' / '03_MCP' / 'mcp_servers' / 'calculadora.py'`). Cada notebook do `04` roda sozinho, mas depende do `03` estar completo.

---

## 3. GLOSSÁRIO PT/EN

| Termo PT | Termo EN | Definição |
|---|---|---|
| Agente com MCP | MCP-enabled agent | Agente cujo `ToolRunner` recebe tools de MCP servers (não hardcoded) |
| Bridge sync↔async | Sync-async bridge | Wrapper que expõe métodos síncronos sobre `Client` async (loop dedicado + `run_coroutine_threadsafe`) |
| Multi-server | Multi-server | Agente orquestra 2+ MCP servers; 1 catálogo agregado |
| Agregação de catálogo | Catalog aggregation | Juntar `list_tools()` de N servers em 1 `ToolRunner` |
| Mapa tool→server | Tool-to-server map | Dicionário `{tool_name: (sync, label)}` para o wrapper saber qual `MCPClientSync` chamar |
| `ler_resource` unificado | Unified resource reader | Tool sintética que tenta em cada server até achar o resource (evita duplicação de nome) |
| Parallel cross-server | Cross-server parallel | 2+ tools de servers diferentes em 1 iteração (independentes) |
| Parallel cross-módulo | Cross-module parallel | 3+ `agents://X` em 1 iteração (resources independentes) |
| Descoberta dinâmica | Dynamic discovery | `list_tools()` em runtime. Server muda, próximo spawn vê |
| `mode='auto'` | — | Default do `Client` v2. Discovery HTTP (~15s) antes de cair em stdio |
| `mode='stdio'` | — | Força stdio. Corta ~12s, mas **quebra o bridge** (anyio) |
| Tool sintética | Synthetic tool | Tool que **não** vem do `list_tools()` — o notebook envelopa `read_resource()` como tool para o LLM poder chamar |
| `run_coroutine_threadsafe` | — | `asyncio` API que agenda corrotina de outro thread. Base do bridge |
| `loop.run_until_complete` | — | `asyncio` API que roda o loop até a corrotina terminar (thread dedicada) |
| `threading.Event` | — | Sincronização entre thread principal e thread do bridge (`_ready`, `_stop`) |
| System prompt especializado | Role prompt | `SYSTEM` do `ToolRunner` define o papel (ex: "analista de curso, leia antes de comparar") |
| Truncamento de resource | Resource truncation | `agents://` do `02_03_MCP` corta em 2000 chars. Suficiente para "o que cobre?", não para "compare em detalhe" |
| `buscar_agente_context` | — | Tool do `projeto_mcp.py` (500 chars). **Redundante** com `ler_resource` (LLM preferiu este) |
| `contar_notebooks` | — | Tool do `projeto_mcp.py`. Filtra `.ipynb_checkpoints`, prefix-match de módulo |
| Caso de uso real | Real-world use case | `03`: "compare o que EAI_07, EAI_08 e EAI_09/03_MCP cobrem" — sem MCP, você hardcodaria 3 AGENT_CONTEXT no prompt |
| Hardcode vs runtime | — | Hardcode: você lê arquivos e cola no prompt. Runtime: agente puxa via MCP |
| Descoberta vs busca | Discovery vs search | `agents://` = leitura direta ("quero o AGENT_CONTEXT de EAI_07"). FAISS = busca semântica ("o que o curso diz sobre RAG?") |

---

## 4. PADRÕES DO SUBMÓDULO

### 4.1 Setup canônico (notebook)

```python
import sys, os, json, subprocess, time
from pathlib import Path

_p = Path.cwd().resolve()
while _p != _p.parent and not (_p / 'shared').is_dir():
    _p = _p.parent
sys.path.insert(0, str(_p))

import shared.bootstrap as bs
bs.setup()

from dotenv import load_dotenv
load_dotenv(bs.get_project_root() / '.env')

from shared.llm_factory import get_provider_info
print(f"Provider: {get_provider_info()['provider']}")

# Paths importantes
DIR_03 = bs.get_project_root() / 'EAI_09_Agentes_e_MCP' / '03_MCP' / 'mcp_servers'
DIR_04 = bs.get_project_root() / 'EAI_09_Agentes_e_MCP' / '04_Agentes_MCP' / 'mcp_servers'
DIR_04.mkdir(parents=True, exist_ok=True)
```

### 4.2 Bridge sync↔async (base de todos os agentes)

```python
class MCPClientSync:
    def __init__(self, server_path, label=''):
        self.server_path = server_path
        self.label = label
        self.loop = None
        self.thread = None
        self.client = None
        self._ready = threading.Event()
        self._stop = None
        self._error = None

    def start(self, timeout=20.0):
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()
        if not self._ready.wait(timeout=timeout):
            if self._error:
                raise RuntimeError(f'MCP[{self.label}] falhou: {self._error}')
            raise RuntimeError(f'timeout MCP[{self.label}]')

    def _run(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        try:
            self.loop.run_until_complete(self._async_main())
        except Exception as e:
            self._error = f'{type(e).__name__}: {e}'
            self._ready.set()
        finally:
            self.loop.close()

    async def _async_main(self):
        params = StdioServerParameters(command=sys.executable, args=[str(self.server_path)])
        async with Client(params) as client:   # mode='auto' — NÃO forçar 'stdio'
            self.client = client
            self._stop = asyncio.Event()
            self._ready.set()
            await self._stop.wait()

    def _call(self, coro_factory, timeout=30.0):
        future = asyncio.run_coroutine_threadsafe(coro_factory(self.client), self.loop)
        return future.result(timeout=timeout)

    def list_tools(self):            return self._call(lambda c: c.list_tools())
    def read_resource(self, uri):    return self._call(lambda c: c.read_resource(uri))
    def call_tool(self, name, args): return self._call(lambda c: c.call_tool(name, args))

    def stop(self):
        if self._stop and self.loop:
            self.loop.call_soon_threadsafe(self._stop.set)
        if self.thread:
            self.thread.join(timeout=5)
```

### 4.3 Agente com 1 server (01)

```python
def construir_runner(mcp_sync):
    resp = mcp_sync.list_tools()
    tools = _attr(resp, 'tools', default=[])
    runner = ToolRunner(system=SYSTEM, verbose=True)

    for tool in tools:
        schema_params = _attr(tool, 'input_schema', 'inputSchema', default={'type': 'object'})
        schema = {'type': 'function', 'function': {
            'name': tool.name,
            'description': _attr(tool, 'description', default='') or '',
            'parameters': schema_params,
        }}
        runner.registrar(schema, _make(tool.name, mcp_sync))

    # Tool sintética (resources não são tools no MCP)
    runner.registrar(TOOL_LER_RESOURCE, lambda uri: _texto(mcp_sync.read_resource(uri).contents))
    return runner
```

### 4.4 Agente com N servers (02)

```python
def construir_runner_multi(syncs: dict):
    """syncs: {'calculadora': MCPClientSync, 'projeto': MCPClientSync}"""
    runner = ToolRunner(system=SYSTEM, verbose=True)
    mapa = {}  # tool_name → (sync, label)

    for label, sync in syncs.items():
        for tool in sync.list_tools().tools:
            schema = _schema_openai(tool)
            runner.registrar(schema, _make(tool.name, sync))
            mapa[tool.name] = (sync, label)

    # ler_resource UNIFICADO: tenta cada server até achar
    def _ler_resource(uri):
        erros = []
        for label, sync in syncs.items():
            try:
                return _texto(sync.read_resource(uri).contents)
            except Exception as e:
                erros.append(f'{label}: {type(e).__name__}')
        return f"ERRO: '{uri}' não encontrado. Tentativas: {erros}"

    runner.registrar(TOOL_LER_RESOURCE, _ler_resource)
    mapa['ler_resource'] = (None, 'unificado')
    return runner, mapa
```

### 4.5 System prompt de "analista" (03)

```python
SYSTEM = """\
Você é um ANALISTA do curso "Especialista em IA". Sua tarefa é comparar módulos
lendo o AGENT_CONTEXT.md de cada um via MCP e sintetizando.

REGRAS CRÍTICAS:
- NÃO invente conteúdo. Leia via 'ler_resource' com URI (ex: agents://EAI_07).
- Leia TODOS os módulos pedidos ANTES de comparar. Faça as leituras em paralelo
  (mesma resposta) quando forem independentes.
- Cite o módulo sempre que mencionar conteúdo específico.
- Seja conciso: tabela comparativa + 1 parágrafo de diferença principal.
- Se um módulo não for encontrado, diga. NÃO invente.
- NÃO use 'somar' nem 'calcular'. Esta tarefa é sobre texto, não números.
"""
```

### 4.6 Descrição de tool sintética (ler_resource)

```python
TOOL_LER_RESOURCE = {
    'type': 'function',
    'function': {
        'name': 'ler_resource',
        'description': (
            'Lê um resource MCP pelo URI. Ex: "agents://EAI_07" (AGENT_CONTEXT do EAI_07), '
            '"agents://EAI_08", "agents://EAI_09/03_MCP", "info://curso".'
        ),
        'parameters': {
            'type': 'object',
            'properties': {'uri': {'type': 'string'}},
            'required': ['uri'],
        },
    },
}
```

### 4.7 Compat `_attr` (v1 camelCase / v2 snake_case)

```python
def _attr(obj, *nomes, default=None):
    for n in nomes:
        if hasattr(obj, n): return getattr(obj, n)
    return default

# Uso:
_attr(tool, 'input_schema', 'inputSchema')
_attr(resp, 'tools', default=[])
_attr(r, 'content', default=[])
```

---

## 5. NOTEBOOKS — CONTEXTO DETALHADO

### 5.1 `01_agente_com_mcp.ipynb`

**Objetivo**: agente com `ToolRunner` descobre tools de **1 MCP server** (`calculadora.py`) e itera.

**Scripts criados**: `agente_simples_mcp.py` (~180 linhas, self-contained — bridge + ToolRunner + 3 tools).

**Resultado validado** (DeepSeek + MCP v2):

| Teste | Tools | Iterações | Resultado | Tempo |
|---|---|---|---|---|
| 1 — simples (`2 + 3`) | `somar` | 2 | `5` | 30.07s |
| 2 — expressão (`(2**10) + (3*7)`) | `calcular` | 2 | `1045` | 29.08s |
| 3 — domínio (`N módulos × 20h`) | `ler_resource` → `calcular` | **3 (sequencial)** | `11` + `220` | 33.71s |

**Achados**:

1. **ToolRunner reusado sem mudanças** — o agente não sabe que as tools vêm via MCP.
2. **`list_tools()` → 3 tools**: `somar`, `calcular`, `ler_resource` (esta última sintética).
3. **Escolha dinâmica**: Teste 1 → `somar` (não `calcular`); Teste 2 → `calcular` (não 2× `somar`); Teste 3 → `ler_resource` + `calcular` (sequencial, dependência real).
4. **Sequencialização correta** (Teste 3): o agente reconheceu que `calcular` depende de `ler_resource` — **não tentou parallel**.
5. **`mode='auto'` implícito** — bridge funciona; `mode='stdio'` quebraria (anyio).
6. **~31s/teste** — overhead de 1-3 iterações LLM + ~15s de discovery `mode='auto'`.

**Armadilhas específicas**:
- `mode='stdio'` quebra o bridge (TimeoutError).
- `agente_simples_mcp.py` aponta para `03_MCP/mcp_servers/calculadora.py` — se mover o server, o path quebra.
- LLM pode "responder de memória" sem chamar tool (SYSTEM previne, mas é frágil).
- `ler_resource` é tool **sintética** — MCP separa tools de resources.

---

### 5.2 `02_multi_mcp_servers.ipynb`

**Objetivo**: agente orquestra **2 MCP servers** (`calculadora.py` + **`projeto_mcp.py`** novo).

**Scripts criados**:

- `projeto_mcp.py` (~110 linhas) — 2 tools (`contar_notebooks`, `buscar_agente_context`) + 1 resource (`projeto://status`)
- `agente_multi_mcp.py` (~200 linhas) — 2 bridges + `construir_runner_multi` + `ler_resource` unificado

**Resultado validado**:

| Execução | Tempo | Resultado |
|---|---|---|
| `projeto_mcp.py --check` | 9.1s | 32 notebooks em EAI_09 (5+13+4+2+8), 2 tools + 1 resource |
| Teste 1 — cross-server sequential | 35.0s | `contar_notebooks('EAI_09')` = 32 → `calcular('32*30/60')` = **16.0h** (3 iters) |
| Teste 2 — parallel cross-server | 30.95s | `[iter 1] 2 tool call(s)`: `ler_resource('info://curso')` + `contar_notebooks('EAI_09')` = **11 módulos, 32 notebooks** |

**Achados**:

1. **`projeto_mcp.py` conta 32 notebooks** (após disco limpo + 3 notebooks do `04_Agentes_MCP`).
2. **Cross-server sequential funcional** (Teste 1): `contar_notebooks` (projeto) → `calcular` (calculadora). O LLM não sabe que são servers diferentes.
3. **Parallel cross-server materializado** (Teste 2): `ler_resource` (calculadora) + `contar_notebooks` (projeto) em **1 iteração**. Exatamente o cenário ideal.
4. **Parallel é mais rápido** (contraintuitivo): Teste 2 (parallel, 2 iters) = 30.95s vs Teste 1 (sequential, 3 iters) = 35s. Menos iterações LLM > spawn extra.
5. **`buscar_agente_context` não foi chamado** — o LLM preferiu `ler_resource`. Redundante; candidata a remoção.
6. **`ler_resource` unificado resolveu** no server certo (`calculadora`) sem o LLM saber qual server tem `info://curso`.

**Armadilhas específicas**:
- N servers = N spawns = N × 15s (`mode='auto'`). 3 servers = ~45s.
- Colisão de nome de tool (2 servers com `calcular`) — não ocorreu, mas precisa prefixo/unificação.
- `ler_resource` unificado esconde erros (só retorna "não encontrado").
- Parallel real não existe — `ToolRunner` executa serialmente, mas o LLM **pediu** parallel.
- 2 subprocessos orphan se notebook travar.

---

### 5.3 `03_casos_de_uso_mcp.ipynb`

**Objetivo**: caso de uso **real** — pesquisa cross-módulo via `agents://`.

**Script criado**: `agente_pesquisa.py` (~160 linhas) — `SYSTEM` especializado em "analista de curso", com 3 exemplos de URI no `ler_resource`.

**Resultado validado**:

| Item | Valor |
|---|---|
| Tempo | 29.7s |
| Iterações | 2 |
| `[iter 1]` | **3 tool calls** — 3 `ler_resource` em **parallel** |
| URIs | `agents://EAI_07`, `agents://EAI_08`, `agents://EAI_09/03_MCP` |
| `[iter 2]` | Resposta final: tabela comparativa + parágrafo de diferença |
| `somar`/`calcular` | **Não chamados** (obedeceu ao SYSTEM) |

**Achados**:

1. **Parallel cross-módulo materializado** — 3 reads em 1 iteração.
2. **Síntese honesta com truncamento**: a resposta declarou explicitamente *"as leituras do EAI_07 e EAI_08 retornaram conteúdo truncado... A tabela acima reflete apenas o que foi efetivamente retornado"*. O LLM **não inventou** o que não viu.
3. **SYSTEM prompt bem-sucedido**: "NÃO use somar/calcular" foi obedecido; "leia TODOS os módulos ANTES de comparar" foi obedecido.
4. **`agents://EAI_09/03_MCP` explícito** — não `agents://EAI_09` (que faria fallback para o primeiro `AGENT_CONTEXT.md` do `rglob`, que seria `01_Fundamentos_Agentes`).
5. **Truncamento 2000 chars é limitante**: EAI_07 tem ~15KB, EAI_08 tem ~20KB. O agente viu só os primeiros 2000 de cada. Para "compare em detalhe", precisaria de (a) truncar maior, (b) paginar, ou (c) busca semântica (FAISS).

**Armadilhas específicas**:
- `agents://EAI_09` (root) **não existe** — fallback pega o primeiro `AGENT_CONTEXT.md` alfabeticamente. **Use caminho explícito**.
- `agents://EAI_07` funciona porque `EAI_07_GenAI_e_LLM/AGENT_CONTEXT.md` está em disco. Dependência de estado.
- Parallel reads dependem do LLM — se sequencializar (3 iters), não é bug.
- 3 × 2000 = 6000 chars no contexto. Com 10 módulos, 20k — LLM pode perder foco.
- `agents://` é leitura direta, não busca. Para "o que o curso diz sobre X?", use FAISS (`EAI_07/03_RAG`).

---

## 6. ERROS COMUNS / ARMADILHAS

### Bridge sync↔async

1. **`mode='stdio'` quebra o bridge.** `run_coroutine_threadsafe` de outro thread não é aceito pelo anyio task group em `'stdio'` → `TimeoutError` + `RuntimeWarning: coroutine was never awaited`. Use `mode='auto'` (default).

2. **`mode='auto'` custa ~15s/spawn.** N servers = N × 15s. Sem bridge (só `await` no `.py`), `mode='stdio'` cortaria para ~3s, mas perde o `ToolRunner`.

3. **`asyncio.run_coroutine_threadsafe` exige loop em outra thread.** Se você chamar do mesmo loop, deadlock. O `MCPClientSync` resolve: loop em thread dedicada, `_call` chamado da thread principal.

4. **`threading.Event` para sincronização.** `_ready` sinaliza "client aberto"; `_stop` sinaliza "fechar". Sem `_ready`, `start()` retorna antes do client estar pronto → `_call` falha.

5. **`thread.join(timeout=5)` no `stop()`.** Não espera para sempre — se travar, retorna. Subprocess pode ficar órfão.

### Agente + ToolRunner

6. **`ToolRunner` é reutilizado sem mudanças.** Aceita schemas (dicts) + funções (callables). A fonte (MCP vs hardcoded) é irrelevante. **Não reimplemente**.

7. **`list_tools()` a cada spawn.** O agente re-descobre tools toda execução. Se o server mudou (nova tool), próxima run vê. **Descoberta dinâmica**. Em produção, cachear com TTL.

8. **`_make(tool.name, sync)` — closure correta.** Captura `name` e `sync` por argumento. Se você usar `lambda: ...` sem argumentos no loop, cai em **late binding** — todos os wrappers apontam para o último `sync`.

9. **`ler_resource` como tool sintética.** MCP separa tools de resources. O LLM só vê tools no `ToolRunner`. Para o LLM poder ler resources, você envelopa `read_resource()` em uma tool. **Convenção do notebook**, não padrão MCP.

10. **System prompt frágil.** "NÃO calcule de cabeça" funciona, mas é frágil. Para forçar, valide pós-execução ou reforce com exemplos.

### Multi-server

11. **N servers = N spawns = N × 15s.** 3 servers = ~45s. Aceitável para didático, caro em produção.

12. **Colisão de nome de tool.** Se 2 servers têm `calcular`, o `ToolRunner` registra 2 schemas idênticos — LLM não sabe qual chamar. Prefixar (`calc__calcular`, `projeto__calcular`) ou unificar.

13. **`ler_resource` unificado esconde erros.** Retorna `ERRO: 'X' não encontrado` com lista de tentativas. Bom para o LLM, ruim para debug. Logging adicional ajuda.

14. **Parallel cross-server **não é parallel real**.** `ToolRunner` executa serialmente. O LLM pediu parallel (2 tool_calls em 1 iter), mas `MCPClientSync._call` bloqueia. Para parallel real, `asyncio.gather` no loop de cada sync — não implementado.

### Caso de uso (03)

15. **`agents://EAI_09` (root) não existe.** Fallback pega o primeiro `AGENT_CONTEXT.md` alfabeticamente (`01_Fundamentos_Agentes`). **Use caminho explícito** (`agents://EAI_09/03_MCP`) ou crie o root (Bloco 6).

16. **Truncamento em 2000 chars.** Suficiente para "o que cobre?", insuficiente para "compare em detalhe". Para análise profunda: buscar semanticamente (FAISS) ou paginar.

17. **Parallel reads dependem do LLM.** Se sequencializar, não é bug. A maioria dos LLMs modernos paraleliza quando independentes.

18. **3 reads × 2000 chars = 6000 chars no contexto.** Aceitável (DeepSeek 128k). Com 10 módulos, 20k — LLM pode perder foco.

19. **`agents://` é leitura, não busca.** Para "o que o curso diz sobre X?", use FAISS. Para "leia EAI_07 inteiro", use `agents://EAI_07`. Complementares.

### Paths e estado

20. **`parents[3]` assume estrutura fixa.** `04_Agentes_MCP/mcp_servers/*.py` → `parents[3]` = raiz do projetão. Mover o `.py` quebra. Em produção, env var `PROJETO_ROOT`.

21. **`CALCULADORA` aponta para `03_MCP/mcp_servers/calculadora.py`.** Se mover o `03`, o `04` quebra. Dependência de estado entre submódulos.

22. **Subprocess orphan.** Se notebook travar, `calculadora.py`/`projeto_mcp.py` fica órfão. Windows: Task Manager. Linux/Mac: `pkill -f mcp_servers`.

### Descobertas / recomendações

23. **`buscar_agente_context` é redundante.** LLM prefere `ler_resource` (descrição mais atrativa, 2000 chars vs 500). Candidata a remoção no `projeto_mcp.py`.

24. **`verbose=True` do `ToolRunner` é essencial didaticamente.** Mostra cada iteração. Em produção, `verbose=False` + logs estruturados.

25. **Temperature**: `ToolRunner` não aceita `temperature` nas chamadas de orquestração (usa default do provider). Para controle, ajustar `SYSTEM` (mais rígido/mais solto).

---

## 7. O QUE NÃO ESTÁ AQUI

| Tópico | Onde está |
|---|---|
| O que é MCP (teoria) | `EAI_09/03_MCP/01_introducao_mcp.ipynb` |
| Construir MCP server | `EAI_09/03_MCP/02_construindo_mcp_server.ipynb` |
| Client MCP puro (sem agente) | `EAI_09/03_MCP/03_consumindo_mcp_server.ipynb` |
| Segurança MCP (3 camadas) | `EAI_09/03_MCP/04_mcp_seguranca.ipynb` |
| Frameworks de agentes (LangGraph, CrewAI, MS AF) | `EAI_09/05_Frameworks_de_Agentes/` |
| Projeto Agente de Vendas | `EAI_09/Projetos/Agente_de_Vendas/` |
| ToolRunner (implementação) | `shared/tool_runner.py` |
| Multi-agente sem MCP (dispatch, cooperação, supervisor, debate) | `EAI_09/02_Agentes/multi_agent/` |
| RAG e embeddings | `EAI_07/03_RAG/` |
| Function calling básico | `EAI_08/01_LLM_Applications/` |

---

## 8. CONEXÕES COM OUTROS MÓDULOS

### Vem de

- **`03_MCP`** — o `calculadora.py` é reusado. O `MCPClientSync` (bridge) foi refinado no `03` e simplificado no `04`.
- **`02_Agentes/single_agent`** — o `ToolRunner` é o mesmo. `02_Agentes` mostrou tools hardcoded; `04` mostra tools via MCP.
- **`02_Agentes/multi_agent`** — o padrão "agente orquestra especialistas" do `04` é análogo ao "dispatch" e "supervisor" do `02`. A diferença: tools vêm de servers MCP.
- **`EAI_08/01_LLM_Applications`** — function calling nativo. MCP fica acima.
- **`EAI_08/06_Guardrails`** — defesa em profundidade. `04` usa allowlist/sanitização (do `03_MCP/04`).

### Vai para

- **`05_Frameworks_de_Agentes`** — os mesmos padrões (agente + tools, multi-server) em LangGraph, CrewAI, MS AF.
- **`Projetos/Agente_de_Vendas`** — pode usar MCP para tools de domínio (vendas, câmbio, etc.).

### Progressão dentro de `04_Agentes_MCP`

- `01` (1 server; 3 tools; escolha dinâmica) → `02` (2 servers; 5 tools; cross-server) → `03` (caso de uso real; parallel cross-módulo).

Cada notebook é **autocontido**, mas a progressão é pedagógica.

---

## 9. FAQ

**Q: Qual a diferença entre `03_MCP/03_consumindo_mcp_server` e `04_Agentes_MCP/01_agente_com_mcp`?**
A: `03` é **client puro**: você decide qual tool chamar, chama `call_tool()` explicitamente. `04` é **agente**: o LLM decide qual tool chamar, baseado na pergunta. O `ToolRunner` é o protagonista no `04`.

**Q: O `ToolRunner` precisa de mudanças para MCP?**
A: **Não.** Ele aceita schemas (dicts) + funções (callables). MCP fornece os schemas (`list_tools`) e as implementações (`call_tool` via bridge). O `ToolRunner` **não sabe** que é MCP.

**Q: Por que `mode='auto'` e não `mode='stdio'`?**
A: `stdio` corta ~12s de startup, mas **quebra o bridge** (anyio task group rejeita `run_coroutine_threadsafe` de outro thread). `auto` faz discovery HTTP (~15s), mas o bridge funciona. Trade-off: velocidade vs controle.

**Q: O que é `MCPClientSync`?**
A: Bridge entre `ToolRunner` (síncrono) e `Client.call_tool()` (async). Loop dedicado em thread, `run_coroutine_threadsafe` + `future.result()`. Permite `ToolRunner.perguntar()` chamar tools MCP sem reescrever o agente para async.

**Q: Posso ter 2 servers? 3? N?**
A: Sim. Cada server tem seu `MCPClientSync`. `construir_runner_multi` agrega `list_tools()` de todos em 1 catálogo. Custo: N × 15s de spawn. Para 3+, considere paralelizar os spawns (não implementado).

**Q: Como evitar colisão de nome de tool entre servers?**
A: 3 opções: (1) prefixar (`calc__calcular`, `projeto__contar`); (2) unificar (wrapper que tenta em cada server, como `ler_resource`); (3) descartar (escolher o melhor). No `02`, não houve colisão — mas `ler_resource` foi unificado.

**Q: `agents://EAI_09` funciona?**
A: **Não** (na versão atual). O `AGENT_CONTEXT.md` root do `EAI_09` não existe (Bloco 6). O template `{+caminho}` faz fallback: `rglob("AGENT_CONTEXT.md")` retorna o primeiro alfabeticamente (`01_Fundamentos_Agentes`). Use caminho explícito (`agents://EAI_09/03_MCP`).

**Q: Parallel tool calls funcionam via MCP?**
A: **Sim, com nuance.** O LLM pode pedir 2+ tools independentes na mesma iteração (parallel do ponto de vista do LLM). Mas `ToolRunner` executa **serialmente** (1 thread). O ganho é o LLM ver os 2 resultados juntos na próxima iteração. Para parallel **real**, `asyncio.gather` no loop de cada sync — não implementado.

**Q: `agents://` trunca em 2000 chars. Por quê?**
A: Decisão de design do `02_03_MCP` — evitar inflar o contexto. Suficiente para "o que cobre?", insuficiente para "compare em detalhe". Para análise profunda: (a) aumentar truncamento, (b) paginar, (c) FAISS.

**Q: O LLM pode resistir a prompt injection em MCP?**
A: **Pode, mas não é garantia.** DeepSeek resistiu no `03_MCP/04`. Mas depende de provider, versão, temperatura, sofisticação. Defesa do client (allowlist/sanitização) continua necessária.

**Q: O que é `buscar_agente_context`? Preciso dela?**
A: Tool do `projeto_mcp.py` que retorna 500 chars do `AGENT_CONTEXT.md`. **Redundante** com `ler_resource` (que retorna 2000). O LLM preferiu `ler_resource` nos testes. Candidata a remoção.

**Q: `projeto_mcp.py` e `calculadora.py` compartilham estado?**
A: **Não.** São processos separados, com seus próprios filesystems (o `projeto_mcp.py` lê `AGENT_CONTEXT.md` do projeto; o `calculadora.py` lê também, via `agents://`). O `MCPClientSync` mantém 2 conexões independentes.

**Q: Como debugar um agente MCP?**
A: 3 ferramentas: (1) `verbose=True` no `ToolRunner` (vê cada iteração); (2) `_check` do server (self-test isolado); (3) rodar o server isolado no terminal (`python calculadora.py` — ver `mcp.run()` bloqueando).

**Q: O `03` e o `04` compartilham código?**
A: **Sim, o `calculadora.py`** (do `03`). O `04` referencia via `CALCULADORA = _p / '...' / '03_MCP' / 'mcp_servers' / 'calculadora.py'`. O bridge `MCPClientSync` foi escrito de novo no `04` (mais compacto que no `03`) — poderia ser extraído para `shared/`, mas o handoff pediu para não criar nada em `shared/`.

**Q: Quando usar MCP vs tool hardcoded?**
A: **Hardcoded** quando: tool é específica do agente, sem reuso, simples. **MCP** quando: (1) tool é reusável por N agentes; (2) tool tem permissões/isolamento; (3) tools mudam com frequência (descoberta dinâmica); (4) integração com sistemas externos. O `04` é sobre o caso (1)-(3).

---

## 10. TAGS DE BUSCA

`#eai-09` `#04-agentes-mcp` `#agente-com-mcp` `#mcp-enabled-agent` `#toolrunner-mcp` `#bridge-sync-async` `#mcpclientsync` `#run-coroutine-threadsafe` `#multi-server` `#cross-server` `#parallel-cross-server` `#parallel-cross-module` `#catalog-aggregation` `#tool-to-server-map` `#ler-resource-unificado` `#tool-sintetica` `#descoberta-dinamica` `#mode-auto` `#mode-stdio` `#anyio-task-group` `#system-prompt-especializado` `#analista-de-curso` `#pesquisa-cross-modulo` `#agents-uri` `#truncamento-2000` `#buscar-agente-context` `#contar-notebooks` `#projeto-mcp` `#agente-simples-mcp` `#agente-multi-mcp` `#agente-pesquisa` `#sequential-vs-parallel` `#dependencia-entre-tools` `#llm-honesto-truncamento` `#caso-de-uso-real` `#hardcode-vs-runtime` `#discovery-vs-search`

---

**Versão**: 1.0 (3 notebooks validados)
**Módulo pai**: `EAI_09_Agentes_e_MCP`
**Submódulo**: `04_Agentes_MCP`
**Última atualização**: novembro 2026

---