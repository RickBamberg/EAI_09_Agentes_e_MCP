# AGENT_CONTEXT — EAI_09 / 01_Fundamentos_Agentes

> **Propósito**: Contexto estruturado para o Assistente Técnico responder questões sobre este submódulo via RAG.
> **Última atualização**: novembro 2026
> **Versão**: 1.0
> **Submódulo pai**: `EAI_09_Agentes_e_MCP`

---

## 1. RESUMO EXECUTIVO

`01_Fundamentos_Agentes` é o submódulo introdutório do EAI_09. Cobre 5 notebooks que vão da definição de agente até os três padrões fundamentais de raciocínio: **ReAct**, **planejamento/decomposição** e **reflexão/auto-crítica**. É pré-requisito conceitual para `02_Agentes/` (implementação de agentes single, tool-using e planner) e para todo o resto do módulo.

Os 5 notebooks são **novos** (não migrados). Foram desenhados para usar `shared.llm_factory.chat()` e `shared.tool_runner.ToolRunner` — sem frameworks externos (LangChain, CrewAI, etc.). Frameworks entram em `05_Frameworks_de_Agentes` (Chat B).

**Filosofia do submódulo**: cada conceito é demonstrável e mensurável. Nada de "o agente decide sozinho" sem mostrar o loop por dentro. Cada notebook produz **números reais** (tempo, testes passando, chamadas de LLM) — não slogans.

**Resultado mais importante**: o submódulo documenta **quatro bugs reais** que o DeepSeek/DeepSeek-Chat expôs durante a validação, todos catalogados na seção 6. São achados que normalmente não aparecem em tutorial — e que motivam o design de produção.

---

## 2. ESTRUTURA DE ARQUIVOS

EAI_09_Agentes_e_MCP/  
├── 01_Fundamentos_Agentes/  
│ ├── AGENT_CONTEXT.md ← este arquivo  
│ ├── README.md  
│ ├── 01_o_que_e_um_agente.ipynb  
│ ├── 02_agente_vs_workflow.ipynb  
│ ├── 03_padrao_react.ipynb  
│ ├── 04_planejamento_e_decomposicao.ipynb  
│ └── 05_reflexao_e_auto_critica.ipynb  
├── 02_Agentes/ (Chat A — em produção)  
├── 03_MCP/ (Chat B)  
├── 04_Agentes_MCP/ (Chat B)  
├── 05_Frameworks_de_Agentes/ (Chat B)  
└── Projetos/Agente_de_Vendas/ (Chat B)  


---

## 3. GLOSSÁRIO PT/EN

| Termo PT | Termo EN | Definição |
|---|---|---|
| Agente | Agent | Sistema onde o LLM decide o próximo passo dentro de um loop (≠ workflow, onde o código decide) |
| Workflow | Workflow | Pipeline determinístico: código decide a sequência de operações |
| Loop do agente | Agent loop | Ciclo `think → act → observe` repetido até o agente decidir que terminou |
| Padrão ReAct | ReAct pattern | Reasoning + Acting: raciocínio intercalado com ações, em formato textual `Thought/Action/Observation` |
| Function calling | Function calling | Protocolo estruturado (não textual) de chamada de ferramentas, com `tool_calls` no campo estruturado |
| Ferramenta | Tool | Função Python exposta ao LLM, com nome, descrição e schema de parâmetros |
| Orquestração | Orchestration | Camada que decide quando chamar LLM, quando executar tool, e quando parar |
| Plan-and-Execute | Plan-and-Execute | Padrão onde o LLM gera plano completo antes de executar; executor roda mecanicamente |
| Replanning | Replanning | Capacidade de regenerar o plano quando um passo falha (em `planner_agent/03`) |
| Tree-of-Thought | Tree-of-Thought (ToT) | Busca em árvore de planos/pensamentos; versão simplificada gera N planos e julga |
| Self-Refine | Self-Refine | Loop de crítica + refino sobre o mesmo artefato, sem memória entre tentativas |
| Reflexão | Reflexion | Loop com memória explícita de falhas passadas; nova tentativa vê a lição, não o código |
| LLM-judge | LLM-as-judge | LLM usado para avaliar output de outro LLM (com critérios definidos) |
| Jump the gun | Jump the gun | Bug do ReAct onde o LLM escreve `Action` e `Final Answer` na mesma resposta, inventando resultado |
| Loop por repetição | Repetition loop | Bug do ReAct onde o LLM repete uma action já executada, esquecendo a Observation |
| Scratchpad | Scratchpad | Buffer textual que acumula Thought/Action/Observation no padrão ReAct |
| Densidade demográfica | Population density | População / área — usada como tarefa-exemplo no `04` |
| Crítica estruturada | Structured critique | Crítica com 3 partes: qual falhou, por que, correção mínima (evita reescrita total) |
| Executabilidade | Executability | Propriedade de um plano de ser executável dadas as ferramentas disponíveis (≠ "plano bonito") |

---

## 4. PADRÕES DO SUBMÓDULO

### 4.1 Setup canônico (todos os 5 notebooks)

```python
import sys, os, json, re, time
from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any, Tuple

_p = Path.cwd().resolve()
while _p != _p.parent and not (_p / 'shared').is_dir():
    _p = _p.parent
sys.path.insert(0, str(_p))

import shared.bootstrap as bs
bs.setup()

from dotenv import load_dotenv
load_dotenv(bs.get_project_root() / '.env')

from shared.llm_factory import chat, chat_stream, get_provider_info
_info = get_provider_info()
print(f"Provider: {_info['provider']}  Modelo: {_info['model']}  Strip: {_info['strip_safety']}")
```

### 4.2 Agente mínimo com ToolRunner (01)

```python
from shared.tool_runner import ToolRunner

def calcular(expressao: str) -> dict:
    permitidos = set("0123456789+-*/(). %")
    if not all(c in permitidos for c in expressao):
        return {"erro": f"Caracteres inválidos: {expressao!r}"}
    return {"resultado": eval(expressao, {"__builtins__": {}}, {})}

TOOL_CALCULAR = {
    "type": "function",
    "function": {
        "name": "calcular",
        "description": "Avalia expressão aritmética. Aceita + - * / ( ) . %.",
        "parameters": {
            "type": "object",
            "properties": {"expressao": {"type": "string"}},
            "required": ["expressao"],
        },
    },
}

runner = ToolRunner(system="Você é um agente que resolve tarefas.", verbose=True)
runner.registrar(TOOL_CALCULAR, calcular)
resposta = runner.perguntar("Quanto é 47 elevado a 37?")
```

### 4.3 Loop ReAct completo (03)

```python
def loop_react(pergunta: str, max_iter: int = 8, verbose: bool = True) -> dict:
    historico = ""
    trace = []
    chamadas_anteriores: Dict[Tuple[str, str], str] = {}

    for i in range(max_iter):
        prompt = montar_prompt(pergunta, historico)
        resposta = chat(prompt, temperature=0.0)
        parsed = parse_react(resposta)

        # Action tem prioridade sobre Final Answer (evita jump the gun)
        if parsed["action"] and parsed["action_input"]:
            chave = (parsed["action"], parsed["action_input"])

            # Detecção de repetição (evita loop)
            if chave in chamadas_anteriores:
                obs = f"[JÁ EXECUTADO] Resultado anterior: {chamadas_anteriores[chave]}. NÃO repita."
            else:
                obs = json.dumps(TOOLS[parsed["action"]](parsed["action_input"]), ensure_ascii=False)
                chamadas_anteriores[chave] = obs

            historico += f"\n{resposta.strip()}\nObservation: {obs}"
            continue

        if parsed["final_answer"]:
            return {"final_answer": parsed["final_answer"], "trace": trace, "n_iter": i+1}

        return {"erro": "malformed", "raw": resposta, "trace": trace, "n_iter": i+1}

    return {"erro": "max_iter", "trace": trace, "n_iter": max_iter}
```

### 4.4 Parser ReAct (03)

```python
RE_THOUGHT   = re.compile(r"Thought:\s*(.+?)(?=\n(?:Action|Final Answer):|$)", re.DOTALL)
RE_ACTION    = re.compile(r"(?:^|\n)Action:\s*(\w+)")
RE_ACTION_IN = re.compile(r"(?:^|\n)Action Input:\s*([^\n]+)")
RE_FINAL     = re.compile(r"Final Answer:\s*(.+?)$", re.DOTALL)

def parse_react(texto: str) -> dict:
    idx = texto.find("Thought:")
    texto = texto[idx:] if idx >= 0 else texto
    return {
        "thought":      (RE_THOUGHT.search(texto)   or [None, None])[1],
        "action":       (RE_ACTION.search(texto)    or [None, None])[1],
        "action_input": (RE_ACTION_IN.search(texto) or [None, None])[1],
        "final_answer": (RE_FINAL.search(texto)     or [None, None])[1],
    }
```

### 4.5 Plan-and-Execute (04)

```python
RE_REF = re.compile(r'\$(\d+)\.(\w+)')

def resolver_referencias(expr: str, contexto: Dict[int, dict]) -> str:
    def _sub(m):
        step_id = int(m.group(1))
        field   = m.group(2)
        if step_id not in contexto:
            raise ValueError(f"step {step_id} ainda não executado")
        val = contexto[step_id].get(field)
        if val is None:
            raise ValueError(f"campo '{field}' ausente no step {step_id}")
        return str(val)
    return RE_REF.sub(_sub, expr)

def executar_plano(plano: dict, verbose: bool = True) -> dict:
    contexto: Dict[int, dict] = {}
    trace: List[dict] = []
    for step in plano["steps"]:
        resolved = resolver_referencias(str(step["input"]), contexto)
        resultado = TOOLS[step["action"]](resolved) if step["action"] in TOOLS else {"erro": "tool inexistente"}
        contexto[step["id"]] = resultado
        trace.append({"id": step["id"], "action": step["action"], "input": resolved, "resultado": resultado})
    return {"contexto": contexto, "trace": trace}
```

### 4.6 Self-Refine / Reflexion (05)

```python
# Self-Refine: crítica vê o código atual (faz diff)
def self_refine(problema: str, max_iter: int = 3) -> dict:
    codigo = _extrair_codigo(chat(problema, temperature=0.0))
    for i in range(1, max_iter + 1):
        teste = executar_testes(codigo)
        if teste["passaram"] == teste["total"]:
            break
        critica = chat(PROMPT_CRITICA.format(problema=problema, codigo=codigo,
                                              resumo=resumo_testes(teste)), temperature=0.0)
        codigo = _extrair_codigo(chat(prompt_refino, temperature=0.0))
    return {"codigo": codigo, "teste": teste}

# Reflexion: reflexão vê o código, próxima tentativa vê só a lição
def reflexion(problema: str, max_iter: int = 3) -> dict:
    memoria: List[str] = []
    for i in range(1, max_iter + 1):
        prompt = problema if not memoria else f"{problema}\n\nReflexões:\n" + "\n".join(memoria)
        codigo = _extrair_codigo(chat(prompt, temperature=0.0))
        teste = executar_testes(codigo)
        if teste["passaram"] == teste["total"]:
            break
        reflexao = chat(PROMPT_REFLEXAO.format(problema=problema, n=i, codigo=codigo,
                                                resumo=resumo_testes(teste)), temperature=0.0)
        memoria.append(reflexao.strip())
    return {"codigo": codigo, "teste": teste, "memoria": memoria}
```

---

## 5. NOTEBOOKS — CONTEXTO DETALHADO

### 5.1 `01_o_que_e_um_agente.ipynb`

**Conceito:** diferença entre workflow (código decide) e agente (LLM decide). Condições mínimas para ser agente: (1) loop, (2) LLM decide.

**Estrutura:** LLM puro → falha em precisão → agente mínimo com `calcular` + `contar_caractere` → loop visível via `verbose=True`.

**Resultados validados (DeepSeek, dez/2026):**

| Métrica	| Valor | 
|---|---|
| LLM puro, `47**37`	| 80 dígitos (inventado — o correto tem 62) | 
| LLM puro, contagem de `'a'` em `'abracadabra'`	| 5 (acertou — valor trivial)   | 
| Agente com calcular, 47**37	| `73726012172171197797121788497772307620990118320641353655221487` (correto)  | 
| Iterações do loop	| 2 (tool → resposta final), por pergunta   | 
| Tempo total	| ~21s (5 chamadas ao LLM)  | 

**Armadilhas específicas:**

* `3**47` acerta por memorização — não use para demonstrar "LLM não sabe calcular". Use números incomuns (`47**37`).

* O loop para quando o LLM não devolve tool call — não há sinal estrutural explícito.

* `verbose=True` é o que permite ver o loop acontecendo.

---

### 5.2 `02_agente_vs_workflow.ipynb`

**Conceito:** mesma tarefa (analisar review de produto) em duas abordagens. Workflow = 3 tool calls fixas. Agente = o LLM decide quais tools usar por input.

**Estrutura:** 3 inputs (positivo, negativo, trivial "`ok`") × 3 rodadas × 2 abordagens = 18 execuções. Benchmark agregado no final.

**Resultados validados (DeepSeek, dez/2026):**

| Input	| Workflow (tools/tempo)	| Agente (tools/tempo)	| Delta   |
|---|---|---|---| 
| 1 (positivo)	| 3.00 / 6.81s	| 3.00 / 10.54s	| +55% (agente mais lento)  | 
| 2 (negativo)	| 3.00 / 5.55s	| 3.00 / 10.55s	| +90% (agente mais lento)  | 
| 3 ("`ok`")	| 3.00 / 5.58s	| 0.33 / 3.67s	| −34% (agente pulou etapa) | 

**Achado central:** o agente aprendeu a pular etapa no input trivial (0.33 tools em média, desvio 0.47 — variabilidade real), mas só quando o input não exige todas as tools. Nos inputs "reais", o agente é mais lento e mais caro para resultado idêntico.

**Descoberta técnica:** o `ToolRunner` do `shared/` não aceita temperature — as chamadas de orquestração rodam com o default do provider (~1.0). Por isso `0.33 ± 0.47` e não 0.00.

**Armadilhas específicas:**

* `chamadas_tool` não é custo total do agente — o `ToolRunner` faz ~2 chamadas de orquestração por run que não passam por `chat()`.

* Descrição de tool é contrato — "Use SÓ quando…" é o que faz o agente pular etapa.

* Workflow primeiro; agente só quando há variabilidade real de passos.

---

### 5.3 `03_padrao_react.ipynb`

**Conceito:** padrão ReAct desmontado — Thought / Action / Observation como três campos explícitos, parser regex, sem `ToolRunner`. Comparação com function calling no final.

**Estrutura:** pergunta encadeada (densidade demográfica) que exige 3 tool calls (2 consultas + 1 cálculo). Parser regex. Loop explícito. Comparação com `ToolRunner`.

**Resultados validados (DeepSeek, dez/2026):**

| Aspecto	| Valor | 
|---|---|
| Iterações ReAct	| 4 | 
| Trace	| consultar_pais → consultar_pais → calcular → Final Answer | 
| Resposta final	| `2.02` (correto)    | 
| Tempo ReAct	| 7.77s | 
| Tempo `ToolRunner`	| 3.80s (mesmo resultado, 3 tool calls em 2 iterações)  | 
| Prompt base	| 1901 chars (~475 tokens)  | 

**Bugs documentados (ambos expostos pelo DeepSeek na validação):**

1. Jump the gun (iteração 1 na primeira validação) — o LLM escreveu `Action:` e Final `Answer: 7.50` na mesma resposta, sem esperar Observation. `7.50` foi inventado. Fix: se `action` estiver presente, executar mesmo assim e ignorar `Final Answer`. C13 revisado faz isso.

2. Loop por repetição (iters 4–5 na segunda validação) — o LLM esqueceu que já tinha consultado `Ruritânia` e repetiu a consulta. Fix duplo: (a) prompt com "releia Observations antes de agir"; (b) orquestrador mantém (`action, action_input`) → observation e injeta hint textual em vez de reexecutar.

**Armadilhas específicas:**

* Regex é contrato, não tolerância.

* Few-shot com a pergunta-alvo contamina (memoriza trace).

* ReAct é a técnica de 2023–2024; function calling é o padrão de 2024–2025. ReAct sobrevive como técnica de raciocínio (chain-of-thought com tools).

**Observation:** no output do LLM é bug — só o orquestrador escreve Observation.

---

### 5.4 `04_planejamento_e_decomposicao.ipynb`

**Conceito:** três padrões de agente — ReAct (já visto), Plan-and-Execute (plano estruturado antes de agir), Tree-of-Thought simplificado (N planos, judge escolhe). Mesma tarefa (densidade de 3 países) nos três.

**Estrutura:** P&E gera plano JSON com referências `$N.field`; executor mecânico (zero LLM); síntese final. ToT gera 3 planos, julga, executa o melhor.

**Resultados validados (DeepSeek, dez/2026):**

| Padrão	| LLM calls	| Resultado	| Tempo | 
|---|---|---|---|
| ReAct (03, referência)	| ~4	| Correto	| 7.77s | 
| Plan-and-Execute	| 2	| Correto (Ruritânia ~70,83 hab/km²)	| 14,87s    | 
| ToT simplificado	| 3	| Falhou — judge escolheu plano inexecutável	| 7,79s | 

**Achado central (ToT):** o judge escolheu o Plano C ("mais conciso, 4 steps") em vez do A (7 steps, executável). O Plano C tentou `max(8500000/120000, ...)` dentro de `calcular(...)` — e calcular só aceita `+ - * / ( ) . %`. O step 4 falhou, síntese reportou erro.

**Lições que o output real demonstrou:**

1. Judge avalia texto, não executabilidade. Plano "mais bonito" não é plano executável. Em produção, validar contra as ferramentas antes de executar.

2. Plano deve coletar; síntese deve julgar. P&E funcionou porque o plano só coleta dados — a comparação fica na síntese. ToT falhou porque o Plano C tentou fazer a comparação dentro do plano, esbarrando em tool que não existe.

3. "Mais conciso" ≠ "melhor". 4 steps inexecutável é pior que 7 steps executável.

4. Latência do planner importa. Planner do P&E demorou 13s para gerar 6 steps em JSON. Tempo total 14,87s > ReAct 7,77s. Custo não é só "número de chamadas".

**Armadilhas específicas:**

* Plano rígido não se recupera de falha (replanning vem em `planner_agent/03)`.

* Referências `$N.field` são frágeis a schema drift.

* `json_repair` conserta sintaxe, não schema.

* Planner pode omitir passos — validar plano antes de executar.

* "Mais LLM calls" ≠ "melhor" (ToT 3 calls falhou; P&E 2 calls acertou).

---

### 5.5 `05_reflexao_e_auto_critica.ipynb`

**Conceito**: **Self-Refine** (gerar → criticar → revisar, sem memória) vs **Reflexion** (tentativa → reflexão sobre o erro → nova tentativa com memória). Aplicado a tarefa verificável: parser `avaliar(expr)` com **precedência NÃO-standard** (`+`/`-` têm precedência MAIOR que `*`/`/`; `^` é potência right-assoc; unário `-` tem precedência MAIOR que `^`).

**Estrutura**: baseline 1-shot → Self-Refine (até 3 iterações) → Reflexion (até 3 tentativas com memória) → comparação.

**Testes (8)**: precedência trocada (`2 + 3 * 4 = 20`); `2 * 3 + 4 = 14`; left-assoc de `+`/`-`; right-assoc de `^` (`2^3^2 = 512`); unário precedência alta (`-2^2 = 4`); média `@` (`2@4@6 = 4.5`); parênteses; operador pendente → `ValueError`.

**Resultados validados (DeepSeek, dez/2026)** — **execução de referência com achado pedagógico central**:

| Abordagem | Testes | Iterações | LLM calls | Tempo |
|---|---|---|---|---|
| Baseline 1-shot | **8/8** | 1 | 1 | 4,19s |
| Self-Refine | **8/8** (iter 1 veio **6/8**) | 2 | 3 | 13,62s |
| Reflexion | **8/8** | 1 | 1 | 4,81s |

**Achado central — `temperature=0` não é determinístico, com prova empírica**: a mesma chamada `chat(PROBLEMA, temperature=0.0)` deu **8/8 (baseline)** e **6/8 (Self-Refine iter 1)**. O conteúdo do código varia entre chamadas. Essa é a armadilha #1 documentada em todos os notebooks, agora materializada no output.

**Reflexão como seguro, não upgrade**: o baseline já atingiu o teto (8/8), então reflexão não melhorou a qualidade final. Mas pegou uma tentativa 6/8 (que o baseline, por variabilidade, não pegou) e recuperou em 1 iteração. **Reflexão custa 3× (tempo e calls) e paga só quando a tentativa 1 falha** — é seguro contra variabilidade, não upgrade de capacidade.

**Histórico de iteração da tarefa (importante para o design do notebook)**:

1. **Primeira tentativa — `validar_cpf` (5 testes)**: baseline **5/5**. DeepSeek conhece a fórmula do dígito verificador e a regra "todos dígitos iguais". Reflexão não teve espaço. **Descartada.**
2. **Segunda tentativa — `romano_para_int`/`int_para_romano` (7 testes)**: baseline **7/7**. DeepSeek conhece romanos de cor (canônicos, subtração, range 1–3999). Reflexão não teve espaço. **Descartada.**
3. **Terceira tentativa — `avaliar` com precedência trocada (8 testes)**: baseline **8/8**, mas o Self-Refine iter 1 deu **6/8**. **Aceita.** A variabilidade apareceu porque a tarefa força o modelo a **abandonar o reflexo de Python** — precedência de operadores é um conhecimento "de córtex" que o modelo reproduz mesmo lendo spec.

**Lição de design**: para ver reflexão em ação, a tarefa precisa ter **espaço para o modelo errar**. Tarefas "de cor" (CPF, romanos) não têm — todas as chamadas dão o mesmo resultado. Tarefas que **contradizem reflexos** (precedência trocada, sintaxe alienígena) têm.

**Armadilhas específicas**:

- `exec` de código gerado por LLM é perigoso em produção — sandbox obrigatório (subprocesso, Docker, Firecracker).
- Reflexão pode **piorar** o resultado se a tentativa 2 tem menos testes que a 1.
- Em tarefa não verificável (redação), reflexão é chute — prefira LLM-judge com rubrica (`EAI_08/06_Guardrails`).
- Tarefa fácil demais invalida o notebook — o baseline tem que ter espaço para falhar.
- `temperature=0` não garante reprodutibilidade — a variabilidade é o motor de reflexão.

---

## 6. ERROS COMUNS / ARMADILHAS

1. `temperature=0` reduz variabilidade, não elimina. Aparece em todos os 5 notebooks. No `02`, o agente deu `0.33 ± 0.47` tools mesmo com `temperature=0` nas tools (porque a orquestração usa o default do provider). Nunca dependa de reprodutibilidade bit-a-bit.

2. Jump the gun (ReAct) — o LLM escreve `Action:` e `Final Answer:` na mesma resposta, inventando resultado antes de ver Observation. Exemplo concreto: `Final Answer:` 7.50 sem nenhuma consulta. Fix no orquestrador: se `action` presente, executar e ignorar `Final Answer`. Prompt reforçado ajuda, mas não confie.

3. Loop por repetição (ReAct) — o LLM esquece Observations anteriores e repete uma action já executada. Exemplo concreto: `consultar_pais("Ruritânia")` duas vezes seguidas. Fix duplo: prompt ("releia Observations") + orquestrador (`(action, input) → observation`, hint textual em repetição).

4. Judge de ToT avalia texto, não executabilidade — o judge escolheu plano "mais conciso" que usava `max()`, função não suportada pela tool `calcular`. Plano falhou. Em produção, validar contra ferramentas antes de executar.

5. "Mais LLM calls" ≠ "melhor" — ToT (3 chamadas) falhou; P&E (2 chamadas) acertou. No 02, agente com 3 tools foi mais lento que workflow com 3 tools fixas. Custo cresce com chamadas; benefício, não necessariamente.

6. Plano deve coletar; síntese deve julgar — misturar as duas responsabilidades esbarra em tools inexistentes. P&E funcionou porque plano só coleta; ToT falhou porque plano tentou "resolver tudo".

7. Reflexão em tarefa não verificável é chute — sem teste automatizado, "melhorar" é subjetivo. Reflexão pode piorar. Use só com sinal objetivo de sucesso (testes, validação, ground truth) ou LLM-judge com rubrica.

8. `exec` de código gerado por LLM é perigoso em produção — neste módulo é OK (sandbox local), mas em produção use subprocesso isolado ou sandbox (Docker, Firecracker). Nunca `exec` direto em servidor.

9. `<ds_safety>` do DeepSeek — já filtrado por `chat()` no `shared/llm_factory`. Não trate manualmente.

10. Nunca reimplemente `ToolRunner` — `shared.tool_runner` trata `DSML` do DeepSeek, aliases de parâmetros e converte exceção em `{"erro": ...}`. Reimplementar quebra consistência com `EAI_08`.

11. `json_repair` conserta sintaxe, não schema — se o LLM inventar chave "`sentimento_geral`" em vez de "sentimento", o parse passa e o campo some. Para schema rígido, use Pydantic com `extra="forbid"` (`EAI_08/01_LLM_Applications`).

12. Descrição de tool é contrato — "Use SÓ quando…" é o que faz o agente pular etapa. Descrição vaga → agente chama por reflexo → overhead sem benefício.

13. `verbose=True` é para desenvolvimento — em produção, desligue. `print` de cada iteração polui logs e adiciona overhead.

14. LLM memoriza números comuns — `3**47` acerta por memorização. Use `47**37` (ou outro valor incomum) para testar capacidade aritmética real.

---

## 7. O QUE NÃO ESTÁ AQUI

| Tópico	| Onde está | 
|---|---|
| Implementação de agentes single/tool-using/planner	| `EAI_09/02_Agentes/`    | 
| Multi-agente (cooperação, supervisor, debate)	| `EAI_09/02_Agentes/multi_agent/` (Chat B)   | 
| MCP (Model Context Protocol)	| `EAI_09/03_MCP/` (Chat B)   | 
| Agentes + MCP	| `EAI_09/04_Agentes_MCP/` (Chat B)   | 
| Frameworks (LangGraph, CrewAI, Microsoft Agent Framework)	| `EAI_09/05_Frameworks_de_Agentes/` (Chat B) | 
| Projeto Agente de Vendas	| `EAI_09/Projetos/Agente_de_Vendas/` (Chat B)    | 
| Function calling básico + ToolRunner	| `EAI_08/01_LLM_Applications/`   | 
| Workflow vs agente (visão de engenharia)	| `EAI_08/03_Workflows/04_workflows_vs_agentes.ipynb` | 
| Orquestração + supervisor	| `EAI_08/05_Orchestration/`  | 
| Guardrails de tools	| `EAI_08/06_Guardrails/` | 
| LLM-judge com rubrica	| `EAI_08/06_Guardrails/` | 
| RAG e fine-tuning	| `EAI_07/`   | 

---

## 8. CONEXÕES COM OUTROS MÓDULOS

**Vem de:**

* `EAI_07` — fundamentos de LLM (embeddings, RAG, fine-tuning)

* `EAI_08/01_LLM_Applications` → function calling + `ToolRunner`

* `EAI_08/03_Workflows/04_workflows_vs_agentes` → contraste workflow vs agente

* `EAI_08/05_Orchestration` → orquestração e supervisor

* `EAI_08/06_Guardrails` → guardrails e LLM-judge

**Vai para (dentro de EAI_09):**

* `02_Agentes/single_agent/` → agente simples, com ferramentas, com memória

* `02_Agentes/tool_using_agent/` → seleção de ferramentas, tratamento de erros

* `02_Agentes/planner_agent/` → planner, plan-and-execute, replanning (a solução para o problema do 04)

* `02_Agentes/multi_agent/` (Chat B) → cooperação, supervisor, debate

* `03_MCP/` (Chat B) → protocolo de contexto

* `04_Agentes_MCP/` (Chat B) → agentes com MCP

* `05_Frameworks_de_Agentes/` (Chat B) → LangGraph, CrewAI, Microsoft AF

**Conexão temática:**

* O conceito de ReAct (03) é base para `02_Agentes/tool_using_agent/`.

* O problema do 04 (plano rígido sem replanejamento) é resolvido em `02_Agentes/planner_agent/03_replanning`.

* A reflexão (`05`) é base para `multi_agent` (debate = reflexão entre agentes) e para o projeto de vendas (auto-crítica de proposta).


---

## 9. FAQ

**Q: Qual a diferença prática entre agente e workflow?**
A: Workflow = código decide a sequência. Agente = LLM decide dentro de um loop. Agente custa mais (overhead de orquestração) e é menos previsível. Compensa só quando a variabilidade de passos é real. Workflow primeiro.

**Q: Preciso usar `ToolRunner` ou posso implementar ReAct manualmente?**
A: Use `ToolRunner` em produção (function calling nativo, robusto). O ReAct manual (`03`) é para entender o padrão — não é recomendado em produção por causa dos bugs documentados (jump the gun, loop por repetição, parser frágil).

**Q: O que é "jump the gun" e por que importa?**
A: Bug do ReAct onde o LLM escreve Action e `Final Answer` na mesma resposta, inventando resultado sem chamar tool. No notebook 03, o LLM respondeu `7.50` (inventado; o correto é `2.02`) sem executar a tool. Fix obrigatório no orquestrador: se action presente, sempre executar e ignorar Final Answer.

**Q: Por que o ToT falhou no notebook 04?**
A: O judge escolheu o plano "mais conciso" (4 steps) que usava `max()` — função não suportada pela tool `calcular`. O plano era inexecutável. Lição: judge avalia texto, não executabilidade. Em produção, validar plano contra as ferramentas antes de executar.

**Q: Reflexão realmente melhora o resultado?**
A: Só quando há sinal objetivo de sucesso (teste automatizado, validação, ground truth). Em tarefas abertas (redação), reflexão pode piorar — o modelo "revisa" sem sinal claro, e a iteração vira ruído.

**Q: Qual a diferença entre Self-Refine e Reflexion?**
A: Self-Refine: crítica vê o código atual (faz diff incremental). Reflexion: reflexão vê o código, mas a próxima tentativa vê só a lição (memória de falhas). Reflexion força generalização; Self-Refine tende a patch incremental.

**Q: Por que `temperature=0` não garante reprodutibilidade?**
A: Reduz variabilidade, não elimina. No 02, o agente deu `0.33 ± 0.47` tools no input trivial mesmo com temperature=0 nas tools — porque a orquestração (ToolRunner) usa o default do provider (~1.0). Nunca dependa de reprodutibilidade `bit-a-bit`.

**Q: Qual `max_iter` usar em ReAct?**
A: Depende do número esperado de steps. Para uma tarefa de 4 iterações (3 tools + final), `max_iter=6` é razoável. Para tarefas mais longas, aumente — mas sempre com cap rígido. Sem `max_iter`, loop infinito queima tokens até o provider cortar.

**Q: Por que o `04` chama `planner_agent/03` (replanning) como solução?**
A: Porque o problema do `04` é que o plano é rígido: se um passo falha, os seguintes quebram em cascata. Replanning regenera o plano quando um passo falha, combinando resiliência (do ReAct) com custo baixo (do P&E). O 04 demonstra o problema; `planner_agent/03` demonstra a solução.

**Q: O que fazer se o baseline do 05 der 5/5 de primeira?**
A: A tarefa é fácil demais — reflexão não tem espaço para mostrar valor. Trocar por tarefa com mais edge cases: `validar_cnpj`, `converter_numero_romano`, `parsear_expressao_matematica`. Reflexão só é instrutiva quando há falha real na primeira tentativa.

**Q: Como testar código gerado por LLM com segurança?**
A: `exec` em sandbox local é OK para notebook (código pequeno, sem I/O). Em produção: subprocesso isolado, Docker, Firecracker, ou execução em ambiente sem rede/filesystem. Nunca exec direto em servidor com acesso a recursos.

**Q: Por que `47**37` e não `3**47` no notebook 01?**
A: `3**47` é recorrente em benchmarks — o LLM acerta por memorização, não por cálculo. `47**37` é base/expoente incomum, força o modelo a tentar calcular de fato. A primeira validação acertou `3**47`; com `47**37`, o LLM inventou 80 dígitos (o correto tem 62).

---

## 10. TAGS DE BUSCA

`#eai-09 #01-fundamentos-agentes #submodulo-fundamentos-agentes #agente #agent #workflow #react #plan-and-execute #tree-of-thought #tot #self-refine #reflexion #auto-critica #tool-calling #function-calling #toolrunner #jump-the-gun #loop-por-repeticao #orquestracao #planner #densidade-demografica #validar-cpf #exec-de-codigo #sandbox #llm-judge #temperatura #shared-llm-factory`

---

**Versão:** `1.0`
**Módulo pai:** `EAI_09_Agentes_e_MCP`
**Submódulo:** `01_Fundamentos_Agentes`
**Última atualização:** `novembro 2026`

---