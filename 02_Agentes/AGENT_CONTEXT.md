# AGENT_CONTEXT — EAI_09 / 02_Agentes

> **Propósito**: Contexto estruturado para o Assistente Técnico responder questões sobre este submódulo via RAG.
> **Última atualização**: novembro 2026
> **Versão**: 2.0 (single_agent + tool_using_agent + planner_agent + multi_agent)
> **Submódulo pai**: `EAI_09_Agentes_e_MCP`

---

## 1. RESUMO EXECUTIVO

`02_Agentes` é o coração operacional do EAI_09. Aplica os conceitos de `01_Fundamentos_Agentes` (ReAct, planejamento, reflexão) em **13notebooks de implementação** divididos em 4 subpastas:

- **`single_agent/`** (3 notebooks) — o agente individual em progressão: simples → com ferramentas ricas → com memória. Usa `ToolRunner` do `shared/` (function calling nativo).
- **`tool_using_agent/`** (3 notebooks) — aprofunda a camada de tools: **contratos ricos** (Pydantic in/out, Decimal, enum), **seleção** (N>10 tools com nomes parecidos) e **tratamento de erros** (6 tipos, retry na tool vs agente, tenacity).
- **`planner_agent/`** (3 notebooks) — orquestração explícita (não ReAct): **plano Pydantic** com DAG validado, **execução monitorada** com retry/timeout/checkpoint, **replanejamento** com fallback de tool.
- **`multi_agent/`** (4 notebooks) — a família de padrões multi-agente materializada: **dispatch** (roteador one-shot), **cooperação** (loop redator-revisor), **hierarquia** (supervisor iterativo) e **adversarial + colaborativo** (juiz vs consenso). Cada padrão resolve um tipo diferente de problema.

**Diferença em relação a `01_Fundamentos_Agentes`**: lá o foco era **entender o mecanismo** (ReAct desmontado, parser manual). Aqui o foco é **ferramenta de produção** (Pydantic, checkpoint, retry, fallback). É a transição de "como funciona" para "como operar".

**Achados transversais** (números reais, validados com DeepSeek em nov/2026):

| Categoria | Achado |
|---|---|
| **Parallel calls** | O `ToolRunner` já executa N tool calls por iteração quando independentes. Apareceu em `single_agent/01` (3 tools em 1 iter) e `single_agent/02` (2 tools). É mais eficiente que ReAct sequencial. |
| **Descrição previne erro** | `single_agent/02` (Demo 2): agente **não chamou** `agendar_reuniao` para data passada porque a descrição dizia "só futuras". Economizou 1 round-trip. |
| **Descrição como router** | `tool_using_agent/02`: descrição afiada resolve ambiguidade **lexical** (Q1, Q3, Q4, Q5), mas **não** lacuna de contrato (Q2). Delta de acerto 0/5, mas **estrutura** de erro consistente. |
| **Soft error** | `planner_agent/03`: tool que retorna `{"erro": ...}` **sem levantar** precisa ser tratada como falha. Materializou-se em validação. |
| **Drop de escopo** | `planner_agent/03` (Demo 2): LLM reduz o objetivo quando a solução fica impossível. `status="ok"` do executor ≠ goal atingido. |
| **Decimal + quantize** | `tool_using_agent/01`: `Decimal` preserva precisão excessiva (`"27.5000"`). **`quantize(Decimal("0.01"))` é obrigatório** em dinheiro. |
| **Memória como tool** | `single_agent/03`: agente decide quando salvar/buscar. Bug de confusão `salvar_fato` vs `buscar_fatos` foi corrigido via prompt, não código. |
| **Retry na tool vs agente** | `tool_using_agent/03`: retry de **transporte** (timeout, connection) deve ser **na tool** (tenacity). Retry pelo **agente** custa LLM calls. |
| **Sintetizador resiste a premissa falsa** | `multi_agent/01`: em 2/2 runs o sintetizador flagrou que a pergunta "dividir entre 5 submódulos" partia de premissa errada — não inventou resposta. Refina a armadilha 3 do catálogo (escopo menor que se pensava). |
| **Revisor oscilante** | `multi_agent/02`: mesmo SYSTEM prompt + `temperature=0.1`, aprovou v1 de 1764 e 2022 chars, criticou v1 de 2193 com 9 críticas. Sem limiar estável — a armadilha "revisor bonzinho" precisa ser reformulada. |
| **Convergência de fatos ≠ de recomendação** | `multi_agent/04`: as 2 sínteses do consenso reconheceram os mesmos trade-offs (fatos), mas mantiveram hierarquias opostas (recomendação). Overlap Jaccard 0.222 capta isso — mas a estrutura superficial engana. |

**Conexão com `multi_agent/`** (Chat B, a produzir): os 4 notebooks de multi-agente vão reusar o padrão de tools com Pydantic + ToolRunner deste submódulo. A seção 7 documenta o que fica para Chat B.

---

## 2. ESTRUTURA DE ARQUIVOS

```text
EAI_09_Agentes_e_MCP/
├── 02_Agentes/
│   ├── AGENT_CONTEXT.md                  ← este arquivo
│   ├── README.md
│   ├── single_agent/
│   │   ├── 01_agente_simples.ipynb
│   │   ├── 02_agente_com_ferramentas.ipynb
│   │   └── 03_agente_com_memoria.ipynb
│   ├── tool_using_agent/
│   │   ├── 01_tool_using_agent.ipynb
│   │   ├── 02_selecao_de_ferramentas.ipynb
│   │   └── 03_tratamento_de_erros_de_tools.ipynb
│   ├── planner_agent/
│   │   ├── 01_planner_agent.ipynb
│   │   ├── 02_plan_and_execute.ipynb
│   │   └── 03_replanning.ipynb
│   └── multi_agent/
│       ├── 01_multi_agentes.ipynb             (dispatch: router → especialistas)
│       ├── 02_padroes_de_cooperacao.ipynb     (loop: redator-revisor)
│       ├── 03_supervisor_e_workers.ipynb      (hierarquia: supervisor iterativo)
│       └── 04_debate_e_consenso.ipynb         (adversarial + colaborativo)
├── 01_Fundamentos_Agentes/               (pré-requisito)
├── 03_MCP/                               (Chat B)
├── 04_Agentes_MCP/                       (Chat B)
├── 05_Frameworks_de_Agentes/             (Chat B)
└── Projetos/Agente_de_Vendas/            (Chat B)
```

> **Nota**: Os 4 padrões multi-agente foram reordenados pedagogicamente (dispatch → loop → hierarquia → adversarial) para progressão didática. O mapeamento original do handoff era diferente — a ordem final é a que está no disco.

---

## 3. GLOSSÁRIO PT/EN

| Termo PT | Termo EN | Definição |
|---|---|---|
| Agente com ferramentas | Tool-using agent | Agente que usa tools para buscar dados/ações; `ToolRunner` do `shared/` |
| Agente planner | Planner agent | Agente que gera plano estruturado antes de executar; ≠ ReAct (passo a passo) |
| Contrato de tool | Tool contract | Descrição + schema JSON + implementação. É o que o LLM vê; descrição vaga → escolha errada |
| Parallel tool calls | Parallel tool calls | Múltiplas tool calls em **1 iteração** quando independentes; `ToolRunner` já suporta |
| Soft error | Soft error | Tool que retorna `{"erro": ...}` **sem levantar exceção**. Executor precisa detectar no conteúdo, não na ausência de exceção |
| Drop de escopo | Scope drop | LLM reduz o objetivo quando a solução fica impossível ("entrego o que dá") |
| Fallback de tool | Tool fallback | Substituir tool quebrada por equivalente (`cambio_quebrado` → `cambio_backup`). Determinístico, sem LLM |
| Replanejamento reativo | Reactive replanning | LLM gera novo plano quando step falha persistentemente. Contexto preservado. Custa 1 LLM call |
| Checkpoint | Checkpoint | JSON em disco com steps OK; permite retomada sem recomeçar |
| Plano Pydantic | Pydantic Plan | `Plan(steps: List[Step])` validado; rejeita antes de executar |
| DAG | DAG | Grafo dirigido acíclico; `depends_on` explícito; `validar_dag` detecta ciclo |
| Ordem topológica | Topological order | Dependências antes do step; imposta por Pydantic (ref a step posterior é rejeitada) |
| Executor monitorado | Monitored executor | Executor com retry/timeout/checkpoint/trace estruturado (vs simples do `01_planner_agent`) |
| Trace estruturado | Structured trace | Lista de dicts `{id, action, status, tempo_s, resultado/erro}` (vs `print`) |
| Session ID | Session ID | Chave de memória em `single_agent/03`; isola fatos por sessão |
| Memória como tool | Memory as tool | `salvar_fato`/`buscar_fatos`/`listar_fatos` como tools; agente decide quando usar |
| Decimal quantize | Quantize | `.quantize(Decimal("0.01"))` — força 2 casas em dinheiro. Sem isso, `Decimal` preserva excesso |
| `extra="forbid"` | Strict schema | Pydantic rejeita campo não declarado; obrigatório com LLM |
| `model_dump(mode="json")` | JSON dump | Serializa `Decimal` como string JSON; sem `mode="json"`, `json.dumps` quebra |
| TF-IDF | TF-IDF | Busca lexical com peso em `single_agent/02`; não captura sinônimos (diferente de embeddings) |
| `tenacity` | Tenacity | Lib de retry com backoff exponencial; padrão de produção para tool instável |
| Backoff exponencial | Exponential backoff | Espera 0.1s, 0.2s, 0.4s… entre retries; evita martelar API caída |
| `on_step_failure` | Step failure policy | `"abort"` (para tudo) ou `"continue"` (roda steps independentes restantes) |
| Contexto inicial | Initial context | `contexto_inicial` no executor do `02`; permite retomada em memória (não precisa de checkpoint) |
| Dispatch | Dispatch | Roteador classifica uma vez e escolhe especialistas. Padrão do `01_multi_agentes` |
| Roteador | Router | LLM que classifica pergunta e decide quais especialistas chamar (`temperature=0.0`) |
| Especialista | Specialist | Worker com persona + tools próprias; recebe tarefa específica |
| Worker | Worker | Subordinado a um supervisor; executa tarefa atômica e devolve resultado |
| Sintetizador | Synthesizer | LLM que combina resultados de 2+ especialistas em resposta única |
| Supervisor iterativo | Iterative supervisor | LLM que decide a cada passo: delegar (worker X, tarefa Y) ou finalizar |
| Chain one-shot | Chain one-shot | Cooperação de uma passada (redator → revisor → FIM, sem reescrita) |
| Loop iterativo | Iterative loop | N ciclos fixos de (criticar → reescrever); N controlado |
| Loop até convergir | Loop until convergence | Igual ao loop, mas para quando revisor responde `APROVADO` |
| Cooperação | Cooperation | Agentes complementares (um refina o outro); ≠ adversarial (opostos) |
| Adversarial | Adversarial | Agentes defendem posições opostas; juiz decide vencedor |
| Colaborativo / Consenso | Collaborative / Consensus | Agentes tentam sintetizar integrando o que o outro tem de válido |
| Jaccard | Jaccard index | `|A∩B| / |A∪B|` sobre conjuntos de tokens; mede overlap entre 2 textos |
| Handoff (conceitual) | Handoff | Cooperação sequencial sem feedback (A escreve intro, B o meio); documentado, não materializado |
| Contexto acumulado | Accumulated context | Saída de especialista 1..N-1 passada no prompt do especialista N (ToolRunner é stateless) |

---

## 4. PADRÕES DO SUBMÓDULO

### 4.1 Setup canônico (todos os 9 notebooks)

```python
import sys, os, json, re, time
from pathlib import Path
from typing import List, Optional, Any

_p = Path.cwd().resolve()
while _p != _p.parent and not (_p / 'shared').is_dir():
    _p = _p.parent
sys.path.insert(0, str(_p))

import shared.bootstrap as bs
bs.setup()

from dotenv import load_dotenv
load_dotenv(bs.get_project_root() / '.env')

from shared.llm_factory import chat, get_provider_info
from shared.tool_runner import ToolRunner

_info = get_provider_info()
print(f"Provider: {_info['provider']}  Modelo: {_info['model']}  Strip: {_info['strip_safety']}")
```

### 4.2 Tool com schema OpenAI + ToolRunner

```python
def calcular(expressao: str) -> dict:
    permitidos = set("0123456789+-*/(). %")
    if not all(c in permitidos for c in expressao):
        return {"erro": f"caracteres inválidos: {expressao!r}"}
    return {"resultado": eval(expressao, {"__builtins__": {}}, {})}

TOOL_CALCULAR = {
    "type": "function",
    "function": {
        "name": "calcular",
        "description": "Avalia expressão aritmética. Use para QUALQUER cálculo — não calcule de cabeça.",
        "parameters": {
            "type": "object",
            "properties": {"expressao": {"type": "string"}},
            "required": ["expressao"],
        },
    },
}

agente = ToolRunner(system=SYSTEM, verbose=True)
agente.registrar(TOOL_CALCULAR, calcular)
resposta = agente.perguntar("Quanto é 47**37?")
```

### 4.3 Tool com Pydantic in/out + Decimal (`tool_using_agent/01`)

```python
from decimal import Decimal
from pydantic import BaseModel, Field, ConfigDict

class Frete(BaseModel):
    model_config = ConfigDict(extra="forbid")
    cep: str
    peso_kg: Decimal
    expresso: bool
    prazo_dias: int
    valor: Decimal

def calcular_frete(cep: str, peso_kg: float, expresso: bool = False) -> dict:
    inp = FreteInput(cep=cep, peso_kg=Decimal(str(peso_kg)), expresso=expresso)
    base = Decimal("25.00") if inp.expresso else Decimal("10.00")
    excedente = max(Decimal("0"), inp.peso_kg - Decimal("1.00"))
    # ── quantize é OBRIGATÓRIO em dinheiro ──
    valor = (base + excedente * Decimal("5.00")).quantize(Decimal("0.01"))
    frete = Frete(cep=inp.cep, peso_kg=inp.peso_kg, expresso=inp.expresso,
                  prazo_dias=2 if inp.expresso else 7, valor=valor)
    return frete.model_dump(mode="json")  # Decimal → string JSON
```

### 4.4 Memória como tool via closure (`single_agent/03`)

```python
def criar_ferramentas_memoria(session_id: str):
    def salvar_fato(chave: str, valor: str) -> dict:
        dados = _carregar_sessoes()
        # dedup por chave, append/update, persistir
        ...

    def buscar_fatos(query: str) -> dict:
        # keyword match nos fatos da sessão
        ...

    return salvar_fato, buscar_fatos

salvar, buscar = criar_ferramentas_memoria("sessao_alpha")
agente.registrar(TOOL_SALVAR, salvar)
agente.registrar(TOOL_BUSCAR, buscar)
```

**Por que closure**: o `ToolRunner` chama `funcao(**args)` — sem contexto. `session_id` precisa estar bindado à função. Closure resolve sem poluir o schema.

### 4.5 Executor com detecção de soft error (`planner_agent/03`)

```python
def executar_plano_monitorado(plan, max_attempts=1, timeout_s=30.0,
                              on_step_failure="abort", contexto_inicial=None):
    contexto = dict(contexto_inicial or {})
    for step in plan.steps:
        resultado = _invocar(step.action, args)
        # ── SOFT ERROR: tool executou mas retornou erro ──
        if isinstance(resultado, dict) and "erro" in resultado:
            raise RuntimeError(f"soft error: {resultado['erro']}")
        contexto[step.id] = resultado
```

### 4.6 Replanejamento com contexto preservado (`planner_agent/03`)

```python
def replanejar(goal, contexto, falha_step, tools_quebradas):
    prompt = PROMPT_REPLAN.format(
        goal=goal,
        contexto_str=json.dumps(contexto),
        falha_action=falha_step["action"],
        falha_erro=falha_step["erro"],
        tools_quebradas=", ".join(tools_quebradas),
        fallback_str=", ".join(f"{k}→{v}" for k, v in FALLBACK_MAP.items()),
    )
    return Plan(**json.loads(repair_json(chat(prompt, temperature=0.0))))
```

**Regras críticas no prompt**: IDs ≥ 100 (não colidir), "gere APENAS steps que faltam", "use assinatura EXATA das tools".

### 4.7 Fallback de tool determinístico (`planner_agent/03`)

```python
def executar_com_fallback(plan, fallback_map, **kwargs):
    contexto = {}
    plano_atual = plan
    while True:
        r = executar_plano_monitorado(plano_atual, contexto_inicial=contexto, **kwargs)
        contexto.update(r["contexto"])
        if r["status"] == "ok":
            return r
        falha = [t for t in r["trace"] if t["status"] in ("falhou", "timeout")][-1]
        if falha["action"] not in fallback_map:
            return {"status": "sem_fallback", ...}
        nova_action = fallback_map[falha["action"]]
        plano_atual = Plan(steps=[
            Step(id=s.id, action=nova_action if s.id == falha["id"] else s.action,
                 input=s.input, depends_on=s.depends_on)
            for s in plano_atual.steps
        ])
```

### 4.8 Dispatch: roteador one-shot + especialistas + síntese condicional (`01_multi_agentes`)

```python
def rotear(pergunta):
    texto = chat(pergunta, system=SYSTEM_ROTEADOR, temperature=0.0)
    try:
        d = json.loads(json_repair.repair_json(texto))
    except Exception:
        d = {'tipo': 'simples', 'especialistas': ['pesquisa'], 'justificativa': 'fallback'}
    return d

def executar_pipeline(pergunta):
    decisao = rotear(pergunta)
    resultados = {}
    contexto = ''
    for nome in decisao['especialistas']:
        agente = ESPECIALISTAS[nome]()   # ToolRunner por especialista
        pergunta_ctx = pergunta + (f'\n\nContexto: {contexto}' if contexto else '')
        resultados[nome] = agente.perguntar(pergunta_ctx)
        contexto += f'\n[{nome}]: {resultados[nome]}'
    if len(resultados) == 1:
        return list(resultados.values())[0]
    return sintetizar(pergunta, resultados)
```

**Regras**: `temperature=0.0` no roteador; `síntese só se >1 especialista`; `fallback para ['pesquisa']` se JSON inválido.

### 4.9 Cooperação: chain vs loop vs convergir (`02_padroes_de_cooperacao`)

```python
# Chain (baseline) — 2 chamadas, v1 nunca revisado
v1 = redator(topico)
criticas = revisor(v1)

# Loop N fixo — 2N+1 chamadas, força N ciclos
v = redator(topico)
for _ in range(n_rounds):
    v = redator(topico, texto_anterior=v, criticas_anteriores=revisor(v))

# Convergir — para na 1ª aprovação
v = redator(topico)
for _ in range(max_rounds):
    crit = revisor(v)
    if crit.strip().upper().startswith('APROVADO'):
        break
    v = redator(topico, texto_anterior=v, criticas_anteriores=crit)
```

**Regras**: `temperature=0.3` no redator, `0.1` no revisor; `max_rounds` obrigatório; `parse_criticas` aceita `APROVADO` **só se for 1ª palavra e não houver lista numerada** depois.

### 4.10 Hierarquia: supervisor iterativo (`03_supervisor_e_workers`)

```python
for passo in range(1, max_passos + 1):
    decisao = decidir_proximo_passo(pergunta, historico)   # JSON: delegar | finalizar
    if decisao['acao'] == 'finalizar':
        return decisao['resposta']
    resultado = WORKERS[decisao['worker']](decisao['tarefa'])
    historico.append({'worker': ..., 'tarefa': ..., 'resultado': resultado})
```

**Regras**: `temperature=0.0` no supervisor; histórico formatado no prompt a cada passo; `_formatar_historico` trunca em 400 chars; cap `max_passos=6`; parser 3 camadas (`json.loads` → `json_repair` → fallback).

### 4.11 Adversarial + colaborativo (`04_debate_e_consenso`)

```python
# Adversarial: N rodadas + juiz decide (A/B anônimos)
for rodada in range(1, N+1):
    historico.append({'posicao': 'A', 'argumento': debatedor('A', historico)})
    historico.append({'posicao': 'B', 'argumento': debatedor('B', historico)})
veredicto = juiz(historico)   # {"vencedor": "A"|"B"|"empate", "justificativa": ...}

# Consenso: N-1 rodadas + 2 sínteses, sem juiz
for rodada in range(1, N):
    # debatedores com protocolo='consenso' (instrução: integrar o válido do outro)
    ...
sintese_a = sintetizador(historico, posicao='A')
sintese_b = sintetizador(historico, posicao='B')
convergiu = jaccard_tokens(sintese_a, sintese_b) >= 0.30
```

**Regras**: debatedores são os mesmos nos dois protocolos — o que muda é a **instrução da rodada** (refutar vs integrar) e o **encerramento** (juiz vs síntese). Juiz recebe debatedores como A/B sem saber qual é pró/contra.

---

## 5. NOTEBOOKS — CONTEXTO DETALHADO

### 5.1 `single_agent/01_agente_simples.ipynb`

**Conceito**: primeiro agente com `ToolRunner`. 3 tools de domínio + 3 testes.

**Ferramentas**:

- `calcular(expressao)` — expressão Python-safe com `sqrt`, `log`, `sin`, `cos`, `pi`, `e`.
- `data_hora_atual(formato)` — data/hora atual.
- `consultar_curso(pergunta, modulo)` — busca por keyword nos `AGENT_CONTEXT.md` do projeto.

**Resultados validados** (DeepSeek, nov/2026):

| Teste | Tool calls | Iterações | Resultado |
|---|---|---|---|
| 1 — Cálculo (`sqrt(1764)**2/7`) | 1 (`calcular`) | 2 | 252.0 ✓ |
| 2 — Consulta (EAI_07 RAG avançado) | 6 (3 + 3) | 3 | Trechos reais do `EAI_07/AGENT_CONTEXT.md` ✓ |
| 3 — Encadeamento | 3 em 1 iter | 2 | Data + explicação + 76 MB ✓ |

**Achado**: parallel tool calls já funcionam. `[iter 1] 3 tool call(s)` — o `ToolRunner` suporta, e o DeepSeek usa bem. Mais eficiente que ReAct sequencial (que faria 3 iterações).

**Tempo total**: ~30s (5–6 chamadas de LLM).

**Armadilhas específicas**:

- `consultar_curso` é keyword, não semântica. Perguntas sinônimas ("acurácia" vs "accuracy") falham.
- `verbose=True` é essencial para ver o loop.

---

### 5.2 `single_agent/02_agente_com_ferramentas.ipynb`

**Conceito**: 5 tools com naturezas diferentes — pura, efeito colateral, busca, falha transitória. Descrição previne erro.

**Ferramentas**:

- `calcular`, `data_hora_atual` (do 01)
- `agendar_reuniao(data, hora, titulo)` — efeito colateral (escreve `data/agendamentos.json`), valida data futura + formato.
- `buscar_documentacao(query, top_k)` — TF-IDF nos `AGENT_CONTEXT.md`, cosine similarity.
- `consultar_api_externa(endpoint)` — falha na 1ª tentativa de cada endpoint (determinístico).

**Resultados validados** (DeepSeek, nov/2026):

| Item | Valor |
|---|---|
| Módulos indexados (TF-IDF) | 11 (EAI_00 a EAI_10) |
| Chunks | 5.737 |
| Teste 2 (data passada) | agente NÃO chamou a tool — respondeu direto |
| Teste 6 (agendar + dólar) | 2 tool calls em 1 iter (parallel) |

**Achado central**: descrição previne erro. `agendar_reuniao` com descrição "só datas FUTURAS" fez o agente não tentar agendar no passado — economizou 1 round-trip. E quando as tools eram independentes, o agente as executou em paralelo.

**Tempo total**: ~30s.

**Armadilhas específicas**:

- `buscar_documentacao` via TF-IDF não captura sinônimos. "accuracy" ≠ "acurácia".
- `data/agendamentos.json` acumula entre execuções. Rerodar o Teste 1 duplica agendamentos.
- Cache TF-IDF fica stale se um `AGENT_CONTEXT.md` for criado depois. Reinicie o kernel.

---

### 5.3 `single_agent/03_agente_com_memoria.ipynb`

**Conceito**: 2 camadas de memória — curto prazo (histórico na instância) + longo prazo (JSON por `session_id`). Memória como tool (agente decide).

**Ferramentas** (via closure de `session_id`):

- `salvar_fato(chave, valor)` — dedup por chave, append/update.
- `buscar_fatos(query)` — keyword match nos fatos da sessão.
- `listar_fatos()` — lista todos.

**Persistência**: `data/historico/sessoes.json` com chave `session_id`.

**Resultados validados** (DeepSeek, nov/2026):

| Demo | Resultado |
|---|---|
| 1 (sessão alpha aprende) | 3 fatos salvos: `nome=Maria`, `cidade=Recife`, `linguagem_preferida=Python` |
| 2 (retomada) | Recupera os 3 via `buscar_fatos` ✓ |
| 3 (sessão beta) | Isolamento OK — agente responde "não sei" |
| 4 (curto + longo prazo) | Bug documentado: no turno C ("Quem é meu chefe?"), agente chamou `salvar_fato` em vez de `buscar_fatos`. Fix via prompt → rerodado OK |

**Achado central**: memória é tool, não camada mágica. O agente decide quando salvar/buscar. Bug de confusão salvar vs buscar foi corrigido via prompt, não código:

> "SALVAR (quando usuário REVELA) → `salvar_fato` / BUSCAR (quando usuário PERGUNTA) → `buscar_fatos`. Salvar é escrever; buscar é ler."

**Tempo total**: ~50s.

**Armadilhas específicas**:

- `buscar_fatos` é keyword, não semântica. "Onde moro?" não casa com `cidade=Recife` se não tiver overlap lexical.
- JSON concorrente → race condition. Em produção, SQLite.
- PII em JSON — criptografe em produção.

---

### 5.4 `tool_using_agent/01_tool_using_agent.ipynb`

**Conceito**: contratos ricos — Pydantic in/out, Decimal, enum, nested. A tool não devolve `{"status": "ok"}`, devolve modelo validado.

**Modelos Pydantic**: `Produto`, `Cliente`, `ItemPedido`, `Pedido`, `Frete` — todos com `extra="forbid"`.

**Ferramentas**:

- `buscar_produtos(categoria: enum, preco_max: Decimal, ordenar_por: enum) -> List[Produto]`
- `criar_pedido(cliente: Cliente, itens: List[ItemPedido]) -> Pedido`
- `calcular_frete(cep, peso_kg: Decimal, expresso: bool) -> Frete`

**Resultados validados** (DeepSeek, nov/2026):

| Item | Valor |
|---|---|
| Pydantic | 2.12.5 |
| Sanity check [1] | 2 eletrônicos < R$ 500, `preco` como string `"299.90"` |
| Sanity check [3] | Pedido com `total="749.70"` (2×299.90 + 149.90) |
| Sanity check [4] | CPF inválido → `string_pattern_mismatch` |
| Sanity check [6] | Frete 1.5kg expresso → `"27.50"` após patch de quantize |
| Teste 1 (enum) | `categoria="eletronicos"`, `ordenar_por="preco"` ✓ |
| Teste 2 (nested) | Objeto nested montado corretamente ✓ |
| Teste 4 (categoria inválida) | Agente não chamou a tool, informou categorias válidas ✓ |

**Achado central**: `Decimal` preserva precisão excessiva. Sem `.quantize(Decimal("0.01"))`, o frete saiu `"27.5000"` (4 casas). Quantize é obrigatório em dinheiro. Materializado em validação e corrigido.

**Tempo total**: ~20–40s.

**Armadilhas específicas**:

- `float` para dinheiro → `0.1+0.2 = 0.30000000000000004`. `Decimal(str(...))` desde a fonte.
- `extra="forbid"` é obrigatório — sem isso, LLM manda campo a mais.
- `model_dump(mode="json")` é obrigatório — `Decimal` não é serializável por `json.dumps` sem `mode="json"`.
- Pydantic valida shape, não semântica. `produto_id=99` passa (int≥1); validação de catálogo é na tool.

---

### 5.5 `tool_using_agent/02_selecao_de_ferramentas.ipynb`

**Conceito**: como o agente escolhe a tool quando há 15 opções com nomes parecidos. Descrição = router.

**15 tools em 5 pares confusos**: `buscar_voos`/`consultar_status_voo`, `buscar_hoteis`/`consultar_reserva_hotel`, `consultar_pagamento`/`estornar_pagamento`, `fazer_checkin`/`consultar_checkin`, `consultar_clima_destino`/`consultar_cambio` + 5 avulsas.

**Benchmark**: 5 perguntas ambíguas, config A (vaga) vs B (afiada).

**Resultados validados** (DeepSeek, nov/2026):

| Config | Acertos | Tempo |
|---|---|---|
| A (vaga) | 4/5 | 15.16s |
| B (afiada) | 4/5 | 18.07s |
| **Delta** | **0** | — |

**Achado central**: delta 0 não é fracasso, é o esperado para Q2. As duas configurações erraram a mesma pergunta (Q2: "Quanto custa despachar uma mala extra de 8kg") do mesmo jeito: chamaram `consultar_bagagem` em vez de `adicionar_bagagem`.

**Por que Q2 falha nas duas**: a pergunta é consulta ("quanto custa"), mas a única tool que retorna custo é `adicionar_bagagem` — que executa a adição. `consultar_bagagem` só retorna franquia. Descrição afiada não resolve lacuna de contrato — precisaria de uma tool `consultar_custo_bagagem`.

**Duas lições**:

1. Descrição é router — resolve ambiguidade lexical (Q1, Q3, Q4, Q5).
2. Descrição não é band-aid — não resolve lacuna de contrato (Q2).

**Tempo total**: ~60–120s.

**Armadilhas específicas**:

- Benchmark de 5 perguntas é indicativo, não conclusivo.
- Gold label pode estar errado — Q2 do notebook testa a lacuna, não a escolha.
- Tool errada não falha — `cancelar_voo` executaria para pergunta de hotel. Erro silencioso.

---

### 5.6 `tool_using_agent/03_tratamento_de_erros_de_tools.ipynb`

**Conceito**: 6 tipos de erro e onde tratar cada um.

| # | Tipo | Onde tratar |
|---|---|---|
| 1 | Timeout / connection | Tool (tenacity) |
| 2 | Exceção Python | Agente (`ToolRunner` captura → `{"erro": ...}`) |
| 3 | Retorno vazio `{}` | Agente ("não encontrado", não inventa) |
| 4 | Shape inconsistente | Tool (normalizar) ou agente (ler dois shapes) |
| 5 | Indisponível persistente (503) | Agente (desistir, informar) |
| 6 | Aleatório / intermitente | Tool (retry com backoff) |

**Resultados validados** (DeepSeek, nov/2026):

| Demo | Resultado |
|---|---|
| 1 (timeout) | `[iter 1] timeout` → `[iter 2] retry` → sucesso ✓ |
| 2 (exceção) | `ValueError` capturado → agente não insistiu ✓ |
| 3 (vazio) | `{}` → agente não inventou ✓ |
| 4 (shape inconsistente) | leu `temp_c` E `temperatura` — melhor que o esperado ✓✓ |
| 5 (503) | `[tentativas da tool: 1]` — agente desistiu ✓ |
| 6b (tenacity) | 1 falha em 5 após 3 tentativas, 0.30s (backoff 0.1+0.2) ✓ |

**Achado central**: `ToolRunner` já captura exceções. `except Exception as e: {"erro": str(e)}` — o agente nunca vê exceção crua. Isso permite que o agente decida pelo conteúdo do erro ("Timeout" vs "503" vs "CPF inválido").

**Tempo total**: ~40–70s.

**Armadilhas específicas**:

- Retry em exceção errada piora (`ValueError` não resolve com retry).
- `tenacity` sem `reraise=True` → retorna `None` silenciosamente (bug sutil).
- `random.seed(42)` para reproduzibilidade; em produção, falha real.

---

### 5.7 `planner_agent/01_planner_agent.ipynb`

**Conceito**: transformar "plano" de dict solto em contrato Pydantic com `depends_on` explícito. Validação antes de executar.

**Modelos**: `Step` (`id`, `action`, `input`, `depends_on`, `purpose`) e `Plan` (`goal`, `steps`), ambos com `extra="forbid"`.

**Validação**:

- `Plan._validar_schema` (Pydantic) — IDs únicos, `depends_on` só anteriores, refs `$N.campo` só anteriores.
- `validar_dag()` (DFS) — ciclos (defense-in-depth).

**Ferramentas (4)**: `consultar_clima`, `consultar_custo_passagem`, `consultar_custo_hotel`, `consultar_requisitos_visto`.

**Resultados validados** (DeepSeek, nov/2026):

| Demo | Resultado |
|---|---|
| 1 (plano válido) | 4 steps independentes, execução OK, síntese R$ 6.100 (cabe em 15.000) |
| 2 (ciclo) | `validar_dag` detecta `Ciclo: 1 -> 2 -> 1` ✓ |
| 3 (ref inexistente) | Pydantic rejeita `$5.campo` ✓ |
| 4 (IDs duplicados) | Pydantic rejeita `[1]` ✓ |

**Achado**: `input` como `str` força JSON serializado para tools multi-param (`'{"origem": "Recife", "destino": "Lisboa"}'`). LLM inicialmente gerou lista — o `field_validator(mode="before")` serializa automaticamente. Defesa em profundidade.

**Tempo total**: ~15–30s.

**Armadilhas específicas**:

- Pydantic não detecta ciclos nativamente — a validação de refs topológicas cobre.
- `model_construct` bypassa validadores — só para testes (Demo 2).
- Plano válido ≠ plano bom — validação é estrutural, não semântica.

---

### 5.8 `planner_agent/02_plan_and_execute.ipynb`

**Conceito**: executor monitorado — retry, timeout, checkpoint, `on_step_failure`, trace estruturado.

**Adições ao 01**:

- `max_attempts` (retry por step).
- `timeout_s` (via `ThreadPoolExecutor`).
- `on_step_failure="abort"|"continue"`.
- `checkpoint_path` (JSON em `data/execucoes/`).
- `resume_from` (retomada).
- `contexto_inicial` (retomada em memória).
- `trace` como `List[dict]` (não `print`).

**Ferramentas novas**: `consultar_cambio_instavel` (falha 1ª), `consultar_historico_lento` (trava 5s).

**Resultados validados** (DeepSeek, nov/2026):

| Demo | Resultado |
|---|---|
| 1 (normal) | 4/4 OK, R$ 6.100, `status="ok"` |
| 2 (retry) | Step 2 `tentativas=2` (`ConnectionError` → OK) ✓ |
| 3 (timeout) | Step 2 `timeout`, tempo real 2.01s (sleep 5s interrompido) ✓✓ |
| 4 pass 1 | Steps 1, 2 OK; step 3 falha; checkpoint `{1, 2}` ✓ |
| 4 pass 2 | Pula 1, 2; step 3 OK (2ª global); step 4 OK ✓ |

**Achado**: `ThreadPoolExecutor` NÃO mata a thread no timeout — só para de esperar. Para `time.sleep` OK (eventualmente termina). Para `requests` travada, thread fica presa. Em produção, use processo.

**Tempo total**: ~5s.

**Armadilhas específicas**:

- `on_step_failure="continue"` cria buraco no contexto — steps posteriores não têm o dado que faltou.
- Retry sem backoff martela API caída. Em produção, `tenacity`.
- Checkpoint JSON não serializa `Decimal`/`datetime` — tools devem retornar primitivos.
- `resume_from` não valida consistência plano×checkpoint — se plano mudou, pode pular step errado.

---

### 5.9 `planner_agent/03_replanning.ipynb`

**Conceito**: quando retry não resolve (tool persistentemente quebrada), o plano precisa mudar. 2 estratégias — replanejamento reativo (LLM) vs fallback de tool (determinístico).

**Ferramentas novas**: `consultar_cambio_quebrado` (SEMPRE falha), `consultar_cambio_backup` (sucede, exceto `disabled=True`).

**Resultados validados** (DeepSeek, nov/2026):

| Demo | Resultado |
|---|---|
| 1 (replan) | `cambio_quebrado` falha → replan gera `cambio_backup` + visto → sucesso, 1 replan |
| 2 (esgotado) | `disabled=True` → replan 1: backup; replan 2: LLM reduz escopo (só visto) → `status="ok"` mas câmbio ausente |
| 3 (fallback) | Substituto determinístico, 0 LLM calls, sucesso |
| 4 (comparativo) | Replan ~2.80s vs Fallback ~0.00s → ~568× mais rápido |

**Achados centrais**:

1. **Soft error** — tool que retorna `{"erro": ...}` sem exceção precisa ser tratada como falha. Materializou-se: `consultar_requisitos_visto("Lisboa, Portugal")` retornou `{"erro": ...}` mas executor marcou `ok`. Fix: checar conteúdo após invocar.
2. **LLM comete erro de parâmetro** — passou `"Lisboa, Portugal"` para tool que espera `"Portugal"`. Prompt com assinatura EXATA mitiga.
3. **Drop de escopo** — quando solução fica impossível, LLM reduz o objetivo ("entrego o que dá") em vez de reportar `impossivel`. `status="ok"` do executor ≠ goal atingido. Materializou-se no Demo 2.

**Tempo total**: ~15–20s.

**Armadilhas específicas**:

- Replan sem contexto regenera tudo — passe contexto explicitamente + "gere apenas o que falta".
- IDs do replan precisam ser novos (≥ 100).
- Fallback só substitui `action`, não muda estrutura.
- `max_replanejamentos` sem cap = loop infinito.
- `ok-parcial` é diferente de `ok` — executor diz "steps do plano rodaram", não "goal atingido". Validação de cobertura via LLM-judge é a mitigação (não implementada aqui).

### 5.10 `multi_agent/01_multi_agentes.ipynb` — Dispatch

**Conceito**: roteador decide **uma vez** quais especialistas chamar; especialistas executam com tools próprias; sintetizador combina se >1.

**Ferramentas** (uma por especialista):

- `consultar_curso` → especialista `pesquisa` (keyword nos AGENT_CONTEXT)
- `calcular` → especialista `matematica` (expressão Python-safe)
- `contar_notebooks` → especialista `projeto` (conta `.ipynb` por submódulo)

**Resultados validados** (DeepSeek, nov/2026):

| Teste | Roteador | Workers | Tempo |
|---|---|---|---|
| 1 — `log10(1000) + sqrt(81)` | simples / `matematica` | 2 parallel calls (log10, sqrt) → combina → 12.0 | 6.37s |
| 2 — contar EAI_09 | simples / `projeto` | 1 call → 25 notebooks | 5.55s |
| 3 — RAG no EAI_07 | simples / `pesquisa` | 4 calls em 2 iters → trechos reais | 10.36s |
| 4 — contar + média por 5 | composto / `projeto, matematica` | 2 workers + síntese | 11.93s |
| Mapa de 5 perguntas | 5/5 coerente (3 simples, 2 composto) | — | — |

**Achados**:

1. **Roteador 5/5 coerente** com `temperature=0.0` — inclusive separou simples vs composto em pergunta mista.
2. **Parallel tool calls** herdadas do ToolRunner (matemática chamou 2 em paralelo).
3. **Sintetizador resiste a premissa falsa** (2/2): em vez de inventar "média de 4.8 com 25 notebooks" para pergunta que pedia "dividir entre 5 submódulos", flagrou que só existem 2 submódulos numerados.
4. **`contar_notebooks` precisou de 2 fixes**: (a) filtro de `.ipynb_checkpoints` em **qualquer nível** do path, (b) prefix-match (`EAI_09` casa `EAI_09_Agentes_e_MCP`). Ambos materializaram "descrição = contrato".

**Tempo total**: ~35-45s (4 pipelines + mapa).

**Armadilhas específicas**:

- Roteador pode classificar `composto` o que era `simples` (1 call extra de síntese). O contrário é pior: `simples` o que precisava de 2 → resposta parcial sem aviso.
- Sintetizador **pode adicionar análise não solicitada** (apontou "02_Agentes concentra 46%" sem ser pedido). Útil em uso real, mas conteúdo a mais.
- `contar_notebooks` conta o que está no disco — notebooks faltantes não entram.

---

### 5.11 `multi_agent/02_padroes_de_cooperacao.ipynb` — Loop

**Conceito**: 3 padrões de cooperação com o mesmo cenário (redator + revisor sobre "Como funciona o padrão ReAct?"). O que muda é o **protocolo de encerramento**.

**Estrutura**:

- `chain_one_shot(topico)` → redator v1 → revisor critica → **FIM**
- `loop_iterativo(topico, n)` → N ciclos de (revisor → redator)
- `loop_ate_convergir(topico, max)` → igual, mas quebra em `APROVADO`

**Resultados validados** (DeepSeek, nov/2026):

| Padrão | v1 | v_final | Δ% | Revisor | LLM | Tempo |
|---|---|---|---|---|---|---|
| Chain | 1764 | 1764 | 0% | **APROVADO** | 2 | 13.92s |
| Loop N=2 | 2193 | 2887 | +31.6% | **criticou** (9 no total) | 5 | 22.65s |
| Convergir | 2022 | 2022 | 0% | **APROVADO** (rodada 1) | 2 | 6.54s |

**Achados**:

1. **Revisor é oscilante, não "bonzinho".** Mesmo SYSTEM + `temperature=0.1`: aprovou 1764 e 2022, criticou 2193. Sem limiar estável — a armadilha "revisor bonzinho aprova tudo" **não** descreve o comportamento real.
2. **Cada padrão gera v1 DIFERENTE** (1764 / 2193 / 2022). `temperature=0.3` no redator → não isola "mesmo texto × 3 estratégias".
3. **Loop N=2 fez zigue-zague**: 2193 → 2159 (encolheu, podou gordura) → 2887 (expandiu, elaborou). O `+31.6%` final esconde a história.
4. **Convergir pode ser 2× mais barato** que loop N fixo (2 vs 5 chamadas) — **se** o revisor aprovar cedo. O que aconteceu aqui.
5. **`APROVADO` do revisor ≠ qualidade.** O mesmo v1 aprovado no chain seria criticado no loop N=2. Veredictos opostos dependendo do pipeline.

**Tempo total**: ~45-55s (3 pipelines no mesmo tópico).

**Armadilhas específicas**:

- `parse_criticas` só aceita `APROVADO` legítimo se for 1ª palavra **e** não houver lista numerada depois. Senão trata como críticas (lista disfarçada).
- `loop_iterativo` **não quebra** em aprovação (proposital — força N ciclos).
- `max_rounds` no convergir é obrigatório; `aprovado_em=None` se bater no cap **não é bug**.

---

### 5.12 `multi_agent/03_supervisor_e_workers.ipynb` — Hierarquia

**Conceito**: supervisor **decide a cada passo** (delegar ou finalizar), vendo o resultado do worker anterior. Diferente do dispatch (roteador decide tudo antes).

**Workers** (3 arquiteturas):

- `projeto` — ToolRunner + `contar_notebooks`
- `matematica` — ToolRunner + `calcular`
- `pesquisa` — `chat()` puro (worker conceitual, sem tool)

**Resultados validados** (DeepSeek, nov/2026):

| Teste | Passos | Workers | Tempo | Finalizou |
|---|---|---|---|---|
| 1 — contar | 2 | `[projeto]` | 13.44s | ✓ |
| 2 — contar + carga horária | 3 | `[projeto, matematica]` | 11.76s | ✓ |
| 3 — contar + carga + ReAct | 4 | `[projeto, matematica, pesquisa]` | 17.26s | ✓ |

**Raciocínios reais do supervisor** (Teste 2):

- Passo 1: "Preciso do dado de contagem de notebooks antes de calcular a carga horária" → `delegar projeto`
- Passo 2: "Já temos a contagem de 25; agora preciso do cálculo" → `delegar matematica`
- Passo 3: "Já tenho contagem e carga" → `finalizar`

**Achados**:

1. **Ordem esperada em 3/3 testes.** Raciocínio progressivo coerente — não houve auto-correção porque a ordem lógica era óbvia. Teste real de robustez seria pergunta com ordem ambígua.
2. **Custo real ≥ passos.** `passos` conta decisões do supervisor; cada worker faz 1-3 chamadas LLM **não contabilizadas**. No Teste 2: 3 passos ≈ 7 chamadas reais.
3. **Dispatch vs supervisor no mesmo pedido**: custo ~igual (6 vs 7 chamadas). Ganho do supervisor é **flexibilidade** (parar cedo, mudar ordem), não economia.
4. **Tensão do SYSTEM_SUPERVISOR ≠ problema.** "Não responda de memória" + "não delegue 2× pro mesmo worker" + "tarefas auto-contidas" foi seguido à risca nas 3 execuções.

**Tempo total**: ~40-50s (3 testes + tabela).

**Armadilhas específicas**:

- Supervisor pode responder de memória se prompt não proibir (o SYSTEM proíbe, mas é frágil).
- Worker sem tool (pesquisa) alucina se tarefa é factual — supervisor deve delegar dados para `projeto`/`matematica`.
- `_formatar_historico` trunca em **400 chars** — se worker retornar dado crítico no final, supervisor não vê.
- `passos` **subestima** custo real (workers fazem chamadas internas invisíveis).

---

### 5.13 `multi_agent/04_debate_e_consenso.ipynb` — Adversarial + Colaborativo

**Conceito**: dois debatedores (A=pró-RAG, B=pró-fine-tuning) sobre "RAG vs fine-tuning para Q&A de domínio?". **Mesmos debatedores**, dois protocolos de encerramento.

**Estrutura**:

- `debate_com_juiz(pergunta, n)` → N rodadas adversarial + juiz decide (`A`/`B`/`empate`)
- `debate_com_consenso(pergunta, max)` → N-1 rodadas colaborativas + 2 sínteses + Jaccard

**Resultados validados** (DeepSeek, nov/2026):

| Padrão | Chamadas | Tempo | Resultado |
|---|---|---|---|
| Adversarial (juiz) | 5 | 27.13s | **A venceu**. Justificativa 407 chars citando refutações específicas |
| Colaborativo (consenso) | 6 | 28.30s | **convergiu=False** (overlap=0.222). 2 sínteses 2465/2445 chars |

**Achados**:

1. **`convergiu=False` correto — mas a leitura engana.** As 2 sínteses **convergiram nos fatos** (ambas reconhecem fragmentação de contexto e rastreabilidade como trade-offs reais) **mas divergiram na recomendação**: A propõe RAG primário + engenharia de retrieval; B propõe fine-tuning núcleo + citação por cima. Overlap 0.222 capta isso — mas a estrutura superficial ("Ambos os lados têm méritos") engana quem lê rápido.
2. **Juiz justificou com precisão específica.** "B não respondeu de forma convincente ao problema de versões desatualizadas e à necessidade de auditoria, tratando-os como meramente operacionais." Não genérico.
3. **Volume ≠ qualidade.** B escreveu ~30% mais chars, perdeu. Confirma intuição mas materializa o achado.
4. **Tensão de prompt NÃO explodiu** (armadilha #8 prevista). No consenso, debatedores conseguiram integrar mesmo com SYSTEM adversarial — a instrução da rodada **sobrepõe** o SYSTEM permanente sem conflito. Frases como "B tem razão em um ponto que vale incorporar" sem contradição.
5. **Nenhuma alucinação de número.** Ambos usaram "geralmente", "na maioria" — SYSTEM proibindo número específico funcionou.

**Tempo total**: ~55-60s (2 protocolos no mesmo tópico).

**Armadilhas específicas**:

- Juiz pode ter viés de posição (A sempre argumenta primeiro). Rodar de novo com B→A se a decisão importar.
- Overlap Jaccard `0.30` é threshold empírico — **indicador**, não veredicto. Síntese de fatos similares com recomendações opostas = overlap baixo (correto); síntese eco = overlap >0.8 (suspeito).
- `convergiu=False` **não é fracasso** — significa "posições mantidas", que é **esperado** em tema genuinamente controverso.

---

## 6. ERROS COMUNS / ARMADILHAS

1. **`temperature=0` reduz variabilidade, não elimina.** Aparece em todos os 9 notebooks. `ToolRunner` não aceita `temperature` nas chamadas de orquestração (usa default do provider). Nunca dependa de reprodutibilidade bit-a-bit.
2. **Soft error**: tool retorna `{"erro": ...}` sem exceção. Executor precisa checar o conteúdo, não só a ausência de exceção. Sem isso, `status="ok"` falso. Materializado em `planner_agent/03`.
3. **Drop de escopo**: LLM reduz objetivo. Quando solução fica impossível, LLM gera plano menor em vez de reportar `impossivel`. `status="ok"` ≠ goal atingido. Mitigação: LLM-judge com goal + contexto final.
4. **`Decimal` sem `quantize` → 4 casas.** `.quantize(Decimal("0.01"))` é obrigatório em dinheiro. Materializado em `tool_using_agent/01` (`"27.5000"`).
5. **`model_dump(mode="json")` obrigatório para `Decimal`.** Sem `mode="json"`, `json.dumps` quebra com `TypeError`.
6. **`float` para dinheiro = bug.** `float(0.1) + float(0.2) = 0.30000000000000004`. Use `Decimal(str(...))` desde a fonte.
7. **Descrição de tool é contrato, não documentação.** "Busca voos." (vaga) vs "Busca voos PARA COMPRA. NÃO use para status — use `consultar_status_voo`." (afiada). A segunda funciona; a primeira não.
8. **Descrição é router, não band-aid.** Resolve ambiguidade lexical. NÃO resolve lacuna de contrato (tool errada). Para lacuna, precisa de tool nova (`consultar_custo_bagagem`).
9. **Confusão `salvar_fato` vs `buscar_fatos`.** Agente usa a tool de escrita para responder pergunta. Mitigação: distinguir no prompt ("revela → salvar; pergunta → buscar"). Materializado em `single_agent/03`.
10. **Retry em exceção errada piora.** `ValueError` (CPF inválido) não resolve com retry — só gasta tempo. Use `retry_if_exception_type(ConnectionError)` (específico).
11. **Retry na tool vs agente.** Transporte (timeout, connection) → tool (tenacity). Domínio (input inválido) → agente (reporta). Cada retry do agente custa 1 LLM call.
12. **`ThreadPoolExecutor` NÃO mata thread no timeout.** Só para de esperar. Thread continua rodando. Em produção, use processo (`ProcessPoolExecutor` ou `subprocess`) para kill real.
13. **`on_step_failure="continue"` cria buraco no contexto.** Steps posteriores não têm o dado que faltou. Use só quando são independentes do que falhou.
14. **Replan sem contexto regenera tudo.** Passe contexto explicitamente + "gere APENAS o que falta". IDs ≥ 100 para não colidir.
15. **`max_replanejamentos` sem cap = loop infinito.** O cap força desistência e reporte.
16. **Checkpoint JSON não serializa `Decimal`/`datetime`.** Tools devem retornar primitivos ou `model_dump(mode="json")`.
17. **JSON concorrente = race condition.** `single_agent/03` usa JSON com `json.dump`. Em produção com múltiplos usuários, SQLite.
18. **TF-IDF não captura sinônimos.** "accuracy" ≠ "acurácia". Para busca semântica, embeddings (FAISS).
19. **`consultar_curso` / `buscar_documentacao` são keyword, não semântica.** Perguntas sinônimas falham.
20. **Parallel tool calls só acontecem quando independentes.** O LLM decide. Se há dependência (resultado de A → input de B), sequencializa. Não force.
21. **Nunca reimplemente `ToolRunner`.** `shared/tool_runner` trata DSML do DeepSeek, aliases (`diretorio` → `caminho`), exceções. Reimplementar quebra consistência com EAI_08.
22. **`<ds_safety>` do DeepSeek já é filtrado por `chat()`.** Não trate manualmente.
23. **`extra="forbid"` é obrigatório com LLM.** Sem isso, o LLM pode mandar campo a mais, e o schema não é contrato.
24. **Pydantic valida shape, não semântica.** `produto_id=99` passa (int≥1). Validação de catálogo, estoque, CEP real → na tool.
25. **`model_construct` bypassa validadores.** Útil para testes; nunca em produção.
26. **Roteador one-shot não vê resultado antes de decidir.** Se ele classificar errado (`simples` quando era `composto`), o pipeline entrega resposta parcial sem aviso. `composto` demais só custa 1 call extra de síntese; `simples` demais é silencioso. Pior caso.
27. **Sintetizador pode adicionar análise não solicitada.** Em `multi_agent/01` ele apontou "02_Agentes concentra 46% dos notebooks" sem ser pedido. Útil em produção, mas é conteúdo a mais — em contexto regulado, pode violar escopo.
28. **`contar_notebooks` precisa filtrar `.ipynb_checkpoints` em QUALQUER nível** e usar prefix-match (`EAI_09` casa `EAI_09_Agentes_e_MCP`). Bug real: `rglob` sem filtro infla total em 2×. Materializado em `multi_agent/01`.
29. **Revisor é oscilante, não "bonzinho".** `multi_agent/02`: mesmo SYSTEM + `temperature=0.1`, aprovou 1764 e 2022 chars, criticou 2193. A armadilha "revisor aprova tudo" está errada — o problema é **falta de limiar estável**.
30. **Cada padrão gera v1 DIFERENTE.** `temperature>0` no gerador → os pipelines não partem do mesmo texto. Para comparação controlada, gere v1 **uma vez** e reutilize. Materializado em `multi_agent/02` (1764 / 2193 / 2022 chars).
31. **Loop N fixo faz zigue-zague.** `multi_agent/02`: v1 (2193) → v2 (2159, encolheu ao podar gordura) → v3 (2887, re-expandiu). `Δ% final` esconde a história.
32. **Supervisor pode responder de memória.** Se SYSTEM_SUPERVISOR não proibir, o LLM decide `finalizar` no passo 1 com resposta inventada. Regra "NÃO responda de memória" no prompt é necessária, mas frágil — valide com exemplos.
33. **Worker sem tool alucina em dado factual.** `pesquisa` (chat puro) inventa número se supervisor delegar "quantos notebooks?". Worker sem tool é para **explicação**, não **dado**.
34. **`passos` do supervisor subestima custo real.** Workers fazem 1-3 chamadas LLM internas **não contabilizadas**. No Teste 2 de `multi_agent/03`: 3 passos ≈ 7 chamadas reais.
35. **Juiz tem viés de posição.** Em `multi_agent/04`, A sempre argumenta primeiro em todas as rodadas. Se a decisão importar, alterne ordem (B→A em rodadas ímpares) ou rode 3× e use voto majoritário.
36. **Overlap Jaccard é métrica grosseira.** `0.30` é threshold empírico. Duas sínteses com mesmas palavras-chave ("RAG", "fine-tuning") podem ter overlap alto **sem concordarem**. Leia as sínteses antes de confiar no `convergiu`.
37. **`convergiu=False` não é fracasso.** Significa "posições distintas mantidas" — esperado em tema genuinamente controverso. Forçar consenso onde não há = perder o trade-off.
38. **Consenso pode virar eco.** Se `overlap > 0.8`, as sínteses provavelmente dizem a mesma coisa — debatedores viraram eco, o debate não agregou. Reformule prompt ou aumente `max_rounds`.
39. **Tensão entre SYSTEM adversarial e protocolo consenso.** `multi_agent/04` previa que debatedor ficaria confuso ("não concorde" + "integre"). **Não aconteceu** — a instrução da rodada sobrepõe o SYSTEM sem conflito. Achado positivo, mas se funcionar mal no seu provider, reformule o SYSTEM para versão colaborativa.
40. **Volume de argumento ≠ qualidade.** Em `multi_agent/04`, B escreveu ~30% mais chars, perdeu. Juiz avaliou coerência, não comprimento. Não confunda "argumento longo" com "argumento bom".

---

## 7. O QUE NÃO ESTÁ AQUI

| Tópico | Onde está |
|---|---|
| MCP (Model Context Protocol) | `EAI_09/03_MCP/` (Chat B) |
| Agentes + MCP | `EAI_09/04_Agentes_MCP/` (Chat B) |
| Frameworks (LangGraph, CrewAI, Microsoft AF) | `EAI_09/05_Frameworks_de_Agentes/` (Chat B) |
| Projeto Agente de Vendas | `EAI_09/Projetos/Agente_de_Vendas/` (Chat B) |
| ReAct manual (parser regex, sem `ToolRunner`) | `EAI_09/01_Fundamentos_Agentes/03_padrao_react.ipynb` |
| Plan-and-Execute exploratório (dict solto, sem Pydantic) | `EAI_09/01_Fundamentos_Agentes/04_planejamento_e_decomposicao.ipynb` |
| Self-Refine / Reflexion | `EAI_09/01_Fundamentos_Agentes/05_reflexao_e_auto_critica.ipynb` |
| Function calling básico + `ToolRunner` | `EAI_08/01_LLM_Applications/` |
| Workflow vs agente (visão de engenharia) | `EAI_08/03_Workflows/04_workflows_vs_agentes.ipynb` |
| Orquestração + supervisor (determinístico) | `EAI_08/05_Orchestration/` |
| Guardrails de tools | `EAI_08/06_Guardrails/` |
| LLM-judge com rubrica | `EAI_08/06_Guardrails/` |
| RAG e embeddings | `EAI_07/03_RAG/` |
| Memória em pipelines determinísticos | `EAI_08/04_Memory/` |

---

## 8. CONEXÕES COM OUTROS MÓDULOS

### Vem de

- **EAI_07** — embeddings, RAG, fine-tuning (base conceitual para `buscar_documentacao`).
- **EAI_07/03_RAG** — FAISS, índice vetorial (para integração futura com `buscar_documentacao`).
- **EAI_08/01_LLM_Applications** — function calling + `ToolRunner` (base para todos os notebooks).
- **EAI_08/03_Workflows/04** — workflow vs agente (contraste conceitual).
- **EAI_08/04_Memory** — memória em pipelines (base para `single_agent/03`).
- **EAI_08/05_Orchestration** — supervisor e gate (base para planner).
- **EAI_08/06_Guardrails** — LLM-judge e rubrica (base para validação de plano).
- **EAI_09/01_Fundamentos_Agentes** — ReAct, plan, reflexão (base conceitual dos 9 notebooks).
- **`01_Fundamentos_Agentes/04_planejamento_e_decomposicao`** — base conceitual para dispatch (roteador decide plano) e hierarquia (supervisor itera).

### Vai para (dentro de EAI_09)

- **`02_Agentes/multi_agent/`** (concluído) — dispatch, cooperação, hierarquia, adversarial. Reusa ToolRunner + `chat()` + padrões de tools deste submódulo.
- **`03_MCP/`** (Chat B) — protocolo de contexto; os agentes deste submódulo viram clientes MCP.
- **`04_Agentes_MCP/`** (Chat B) — agentes com tools expostas via MCP.
- **`05_Frameworks_de_Agentes/`** (Chat B) — LangGraph, CrewAI, Microsoft Agent Framework (que implementam os mesmos padrões com libs externas).
- **`Projetos/Agente_de_Vendas/`** (Chat B) — projeto integrador, usa tools + memória + planner deste submódulo.

### Progressão dentro do `02_Agentes`

- `single_agent/` → `tool_using_agent/` → `planner_agent/` (progressão de complexidade).
- `single_agent/01` (tools simples) → `single_agent/02` (tools com efeito) → `single_agent/03` (memória como tool).
- `tool_using_agent/01` (contratos) → `tool_using_agent/02` (seleção) → `tool_using_agent/03` (erros).
- `planner_agent/01` (validação) → `planner_agent/02` (execução) → `planner_agent/03` (recuperação).
- `multi_agent/01` (dispatch) → `multi_agent/02` (cooperação) → `multi_agent/03` (hierarquia) → `multi_agent/04` (adversarial). Cada padrão resolve um tipo diferente de problema: especialidade separada → refino iterativo → coordenação dinâmica → decisão controversa.

---

## 9. FAQ

**Q: Qual a diferença entre `single_agent/01` e `01_Fundamentos_Agentes/03_padrao_react`?**
A: `01_Fundamentos_Agentes/03` desmonta o loop ReAct (parser regex, Thought/Action/Observation como texto). `single_agent/01` usa `ToolRunner` (function calling nativo, produção). O mecanismo é o mesmo; a abstração é diferente. O do Fundamentos é didático; este é operacional.

**Q: Por que `02_Agentes` usa `ToolRunner` em vez de ReAct manual?**
A: `ToolRunner` trata DSML do DeepSeek, aliases de parâmetros, exceções e — importante — parallel tool calls. ReAct manual é frágil (jump the gun, loop por repetição — documentados em `01_Fundamentos_Agentes/03`). Em produção, function calling nativo é o padrão 2024-2025.

**Q: `single_agent/02` tem 5 tools. `tool_using_agent/02` tem 15. Qual o limite prático?**
A: 15 é o limite onde "seleção" começa a doer. Acima disso: namespacing (`hotel__cancelar` vs `voo__cancelar`), tool routing (LLM separado classifica intenção) ou embeddings de descrição (pré-filtrar top-3 por similaridade). Cada tool extra é 1 sinal a mais para o LLM confundir.

**Q: O que é "soft error" e por que importa?**
A: Tool que retorna `{"erro": ...}` sem levantar exceção. Do ponto de vista do executor, "executou sem exceção" — mas o resultado é erro. Se o executor não checa o conteúdo, marca `status="ok"` falsamente. Materializado em `planner_agent/03`: `consultar_requisitos_visto("Lisboa, Portugal")` retornou `{"erro": ...}` mas foi marcado `ok`. Fix: após invocar a tool, se `isinstance(resultado, dict) and "erro" in resultado`, tratar como falha.

**Q: O que é "drop de escopo" e por que é perigoso?**
A: LLM reduz o objetivo quando a solução fica impossível ("entrego o que dá" em vez de reportar `impossivel`). Materializado em `planner_agent/03` (Demo 2): objetivo era "clima, câmbio e visto"; LLM abandonou câmbio e gerou plano só com visto; executor reportou `status="ok"`. O sistema "funcionou" mas o objetivo não foi atingido. Sintoma: `status="ok"` + contexto final faltando partes do goal. Mitigação: validar cobertura via LLM-judge após execução. Em produção, `status="ok"` do executor ≠ goal atingido.

**Q: Qual a diferença entre replanejamento e fallback?**
A: Replanejamento: LLM gera novo plano (pode mudar estrutura). Custa 1 LLM call por falha (~2.8s). Fallback: substitui `action` de um step específico (determinístico). Zero LLM. Em `planner_agent/03` Demo 4: fallback foi ~568× mais rápido para o mesmo problema. Regra: se você sabe o substituto, use fallback; se não sabe, replan.

**Q: Como decidir entre retry na tool vs retry no agente?**
A: Retry de transporte (timeout, connection) → tool (tenacity, backoff). Retry de domínio (input inválido) → agente (reporta ao usuário, não repete). Cada retry do agente custa 1 LLM call (~1–3s). Cada retry da tool é interno (sem LLM). Sempre prefira tool para transporte.

**Q: `temperature=0` não deveria dar resultados determinísticos?**
A: Não. `temperature=0` reduz variabilidade, não elimina. O `ToolRunner` nem aceita `temperature` nas chamadas de orquestração (usa default do provider ~1.0). Por isso `single_agent/02` deu 0.33 ± 0.47 tools em input trivial. Nunca dependa de reprodutibilidade bit-a-bit.

**Q: Por que `plan_and_execute` tem `max_attempts` se `tenacity` já faz retry?**
A: `tenacity` é dentro da tool (transporte). `max_attempts` é no executor (resiliência de plano). São camadas diferentes: `tenacity` resolve API instável; `max_attempts` resolve step que falha por timeout de execução (não de transporte). Em produção, use os dois: `tenacity` na tool (3 tentativas com backoff) + `max_attempts` no executor (2 tentativas por step). Não confunda.

**Q: Quando usar checkpoint?**
A: Quando execução é longa (>30s) ou crítica (não pode recomeçar). Checkpoint salva contexto após cada step OK; retomada pula steps OK. Custo: I/O de JSON a cada step. Para plano de 4 steps rápidos, não vale (overhead > benefício). Para plano de 20 steps com tools I/O-bound, vale muito.

**Q: Por que `planner_agent/02` usa `ThreadPoolExecutor` para timeout em vez de `asyncio`?**
A: `asyncio` exige que a tool seja `async` — todas as tools do submódulo são síncronas. `ThreadPoolExecutor` funciona com síncrono (a thread "roda em background"). Limitação: a thread não é morta no timeout — só para de esperar. Para `time.sleep`, OK (eventualmente termina). Para `requests` travada, thread fica presa. Em produção, use processo (`ProcessPoolExecutor`) para kill real, ou `httpx` com timeout nativo no transporte.

**Q: Como integrar o `buscar_documentacao` do `single_agent/02` (TF-IDF) com o FAISS do EAI_07?**
A: O `single_agent/02` deixa comentado como trocar (2 linhas). A interface `buscar_documentacao(query, top_k) -> {"fonte": ..., "resultados": [...]}` é estável — o agente não percebe a troca. TF-IDF é para notebook (não depende de índice FAISS); FAISS é para produção (captura sinônimos). O `EAI_07/03_RAG` tem o `IndiceVetorial` com `buscar()`. Basta substituir.

**Q: Por que `single_agent/03` usa JSON em vez de SQLite para memória?**
A: Legibilidade e auditabilidade (notebook didático). Em produção com múltiplos usuários, JSON concorrente tem race condition (`json.dump` do usuário A no meio do `json.load` do B → corrupção). SQLite (ou Postgres) resolve com transação. A estrutura (`session_id`, fatos, timestamps) é a mesma.

**Q: Por que `tool_using_agent/01` usa `extra="forbid"` em todos os modelos?**
A: Sem `extra="forbid"`, Pydantic aceita campo a mais. O LLM pode mandar `{"categoria": "eletronicos", "extra": 1}` e o schema não é contrato. Pior: a tool pode devolver campo não declarado e o LLM inventa uso. Com `extra="forbid"`, o schema é estrito — qualquer desvio é `ValidationError`. Obrigatório com LLM.

**Q: Qual a diferença entre dispatch, cooperação, hierarquia e adversarial?**
A: **Dispatch** = roteador decide 1× quem responde; especialistas independentes. **Cooperação** = loop redator-revisor; complementares, um refina o outro. **Hierarquia** = supervisor decide N× com base no resultado anterior; workers subordinados. **Adversarial** = A e B defendem posições opostas; juiz ou síntese encerra. Cada um resolve um tipo diferente: especialidade separada → refino → coordenação dinâmica → decisão controversa.

**Q: Quando usar dispatch vs supervisor?**
A: Dispatch quando a **decisão é previsível a priori** (pergunta tem especialidade clara). Supervisor quando o **número de workers varia** — pode precisar de 1, 2 ou 3 dependendo do que voltar. Custo é ~igual em pedidos lineares; supervisor ganha quando a coordenação dinâmica importa, perde em casos simples (2 chamadas vs 4+).

**Q: Por que o sintetizador não inventou quando faltou dado em `multi_agent/01`?**
A: Em 2 runs, o sintetizador recebeu pergunta com premissa falsa ("dividir entre 5 submódulos") e os especialistas retornaram só 2 numerados. Em vez de fabricar resposta, ele flagrou a inconsistência. Isso **refina** a armadilha 3 do catálogo: sintetizador suaviza em **dado conflitante** entre especialistas, mas é honesto em **dado ausente ou premissa falsa**.

**Q: Por que cada padrão em `multi_agent/02` gera um v1 diferente?**
A: `redator()` usa `temperature=0.3` e começa do zero em cada pipeline. Os 3 v1's medidos (1764 / 2193 / 2022 chars) são 3 textos diferentes sobre o mesmo tópico. Consequência: o experimento **não** isola "mesmo texto × 3 estratégias"; mede "3 textos similares × 3 estratégias". Para comparação controlada, gere v1 **uma vez** e passe o mesmo draft para os 3.

**Q: Como o supervisor sabe qual worker chamar em cada passo?**
A: O `SYSTEM_SUPERVISOR` lista os 3 workers com suas áreas e o histórico formatado no prompt. O LLM lê "já tenho contagem; falta cálculo" e decide `delegar matematica`. A decisão é **estatística** — pode errar (delegar projeto 2× para mesma tarefa), mas o `max_passos` e o "não delegue 2× pro mesmo worker" mitigam.

**Q: Por que o debate consenso não convergiu (overlap 0.222)?**
A: As 2 sínteses **convergiram nos fatos** (ambas reconhecem fragmentação de contexto e rastreabilidade como trade-offs reais), mas **divergiram na recomendação**: A propõe RAG primário + engenharia de retrieval; B propõe fine-tuning núcleo + citação por cima. Overlap Jaccard capta o vocabulário (comum) mas 0.222 < 0.30 threshold → `convergiu=False`. **Não é bug**: tema genuinamente controverso, síntese dupla é o resultado esperado.

**Q: `convergiu=False` é bug?**
A: Não. Significa "posições distintas mantidas após N rodadas". Em temas genuinamente controversos ("RAG vs fine-tuning"), isso é **esperado** — não force consenso onde não há. `convergiu=True` só faz sentido em temas onde há espaço para síntese (ex.: "qual linguagem para projeto X" pode convergir em "depende, use Y para Z").

**Q: Como medir se o debate agregou?**
A: 3 sinais: (1) os debatedores citaram **pontos específicos do outro** (não genéricos); (2) as 2 sínteses **diferem** substancialmente (overlap < 0.8) mas reconhecem os mesmos fatos; (3) a recomendação final é **mais rica** que a posição inicial de A ou B isolada. Se nenhum dos 3, o debate virou eco.

---

## 10. TAGS DE BUSCA

`#eai-09` `#02-agentes` `#submodulo-agentes` `#single-agent` `#tool-using-agent` `#planner-agent` `#toolrunner` `#function-calling` `#parallel-tool-calls` `#descricao-de-tool` `#tool-router` `#pydantic` `#extra-forbid` `#decimal` `#quantize` `#model-dump` `#tf-idf` `#busca-semantica` `#memoria` `#session-id` `#memoria-como-tool` `#salvar-vs-buscar` `#soft-error` `#drop-de-escopo` `#retry` `#tenacity` `#backoff-exponencial` `#timeout` `#threadpool-executor` `#checkpoint` `#resume` `#on-step-failure` `#plan-and-execute` `#replanning` `#fallback-de-tool` `#dag` `#depends-on` `#ordem-topologica` `#validar-dag` `#llm-judge` `#cobertura-de-objetivo` `#tool-fallback` `#erros-de-tool` `#6-tipos-de-erro` `#503` `#retorno-vazio` `#shape-inconsistente`
`#multi-agent` `#multi-agente` `#dispatch` `#roteador` `#especialista` `#sintetizador` `#supervisor` `#worker` `#cooperacao` `#chain-one-shot` `#loop-iterativo` `#convergencia` `#redator` `#revisor` `#adversarial` `#consenso` `#debate` `#juiz` `#jaccard` `#overlap` `#revisor-oscilante` `#premissa-falsa` `#convergencia-de-fatos` `#agent-family` `#contexto-acumulado` `#handoff-conceitual`

---

**Versão**: 1.0 (single_agent + tool_using_agent + planner_agent; multi_agent fica para Chat B)
**Módulo pai**: `EAI_09_Agentes_e_MCP`
**Submódulo**: `02_Agentes`
**Última atualização**: novembro 2026
**Versão**: 2.0 (single_agent + tool_using_agent + planner_agent + multi_agent)
