# Fundamentos de Agentes

> Cinco notebooks que vão da definição de agente até os três padrões de raciocínio que sustentam todo agente moderno: ReAct, planejamento/decomposição e reflexão. Cada conceito é mensurável — tempos reais, testes passando, chamadas de LLM.

## O que você vai ver

| Camada | O que faz | Vem de onde |
|---|---|---|
| Definição | Agente vs workflow: LLM decide vs código decide | Conceito novo + `EAI_08/03_Workflows/04` |
| Loop do agente | `think → act → observe` com `ToolRunner` | `EAI_08/01_LLM_Applications` |
| Padrão ReAct | `Thought/Action/Observation` em texto, parser regex | Yao et al. (2022) |
| Planejamento | Plan-and-Execute, Tree-of-Thought | Wei et al., Yao et al. |
| Reflexão | Self-Refine, Reflexion | Madaan et al., Shinn et al. |
| Tarefa verificável | `validar_cpf` com 5 testes | Domínio do projeto |

## Setup

```bash
# Na raiz do projetão (que contém shared/):
pip install -r requirements.txt
```

`.env` na raiz do projetão:  

LLM_PROVIDER=deepseek  
LLM_MODEL=deepseek-chat  
DEEPSEEK_API_KEY=sk-...  
LLM_STRIP_SAFETY=true  

Providers suportados: `deepseek` (padrão), `openai`, `anthropic`, `ollama`. Ver `shared/llm_factory.py`.

## Como usar o notebook

1. Abra o Jupyter na pasta `01_Fundamentos_Agentes/`.

2. Siga na ordem: `01` → `02` → `03` → `04` → `05`.

3. Rode o Run All em cada um. Os tempos e números da tabela abaixo são referência — podem variar levemente com a versão do provider.

4. Se algum falhar, veja a seção "Armadilhas conhecidas" do notebook — a maioria dos erros é de formato do LLM, e a mensagem indica o que fazer.

## Resultados validados

Ambiente de validação: `DeepSeek` / `deepseek-chat`, novembro 2026.

| Notebook	| Tempo real	| Achado principal  | 
|---|---|---|
| `01_o_que_e_um_agente`	| ~21s	| LLM puro inventou 80 dígitos para `47**37`; agente com calcular acertou os 62 dígitos corretos  | 
| `02_agente_vs_workflow`	| ~2–3 min	| Agente pulou etapa em "`ok`" (`0.33 ± 0.47 tools`) e ficou +55–90% mais lento nos inputs reais — resultado idêntico ao workflow   | 
| `03_padrao_react`	| ~15s	| ReAct: 4 iterações, 7,77s. `ToolRunner`: 3,80s. Dois bugs do ReAct documentados: jump the gun (iter 1 inventou 7.50) e loop por repetição (iters 4–5 repetiram `consultar_pais("Ruritânia"))` | 
| `04_planejamento_e_decomposicao`	| ~22s	| P&E: 2 chamadas, 14,87s, correto. ToT: 3 chamadas, 7,79s, falhou — judge escolheu plano "mais conciso" que usava `max()`, tool inexistente  | 
| `05_reflexao_e_auto_critica` | ~25–50s | Baseline 8/8, mas **Self-Refine iter 1 deu 6/8** (mesmo `temperature=0`) — prova empírica de que o LLM não é determinístico. Reflexão recuperou em 1 iteração, mas custou 3× (13,62s vs 4,19s). **Reflexão é seguro contra variabilidade, não upgrade de capacidade.** |

**Achado transversal:** o `DeepSeek-Chat` expôs quatro bugs reais durante a validação (jump the gun, loop por repetição, judge de ToT, memória de reflexão) que normalmente não aparecem em tutoriais. Todos estão documentados no `AGENT_CONTEXT.md`, seção 6.

## Armadilhas conhecidas

1. **`temperature=0` reduz variabilidade, não elimina**. O notebook `02` mostra isso com número: agente deu `0.33 ± 0.47` tools no input trivial mesmo com `temperature=0` nas tools (porque a orquestração usa o default do provider).

2. **Jump the gun é o bug mais comum do ReAct.** O LLM escreve `Action`: e `Final Answer:` na mesma resposta, inventando resultado. O notebook `03` mostra o caso concreto (`Final Answer`: `7.50` sem consulta). O orquestrador revisado executa a `action` mesmo assim, ignorando o `Final Answer`.

3. **Loop por repetição é o segundo bug mais comum.** O LLM esquece Observations anteriores e repete `consultar_pais("Ruritânia")` duas vezes seguidas. Fix: prompt + detecção de repetição no orquestrador.

4. **ToT sem validação de executabilidade falha**. O notebook 04 mostra: judge escolheu plano "mais conciso" que usava `max()`, função não suportada. Plano falhou. Em produção, valide contra as ferramentas antes de executar.

5. **`temperature=0` não é determinístico — prova empírica no `05`.** A mesma chamada `chat(PROBLEMA, temperature=0.0)` deu 8/8 (baseline) e 6/8 (Self-Refine iter 1) no `05`. O conteúdo do código varia entre chamadas. **Reflexão é o seguro contra essa variabilidade** — custa 3× e paga quando a tentativa 1 falha. Não é upgrade de capacidade; é mitigação de risco.

6. **`exec` de código gerado por LLM é perigoso em produção.** `05` usa `exec` local (OK para notebook). Em produção, sandbox obrigatório (subprocesso, Docker, Firecracker).

## Próximos passos

* `02_Agentes/single_agent/` — agente simples, com ferramentas, com memória.

* `02_Agentes/tool_using_agent/` — seleção de ferramentas, tratamento de erros.

* `02_Agentes/planner_agent/` — planner, plan-and-execute, replanning (a solução para o plano rígido do 04).

* `02_Agentes/multi_agent/` (Chat B) — cooperação, supervisor, debate.

* `03_MCP/` (Chat B) — protocolo de contexto.

* `04_Agentes_MCP/` (Chat B) — agentes com MCP.

* `05_Frameworks_de_Agentes/` (Chat B) — LangGraph, CrewAI, Microsoft Agent Framework.

---

**Módulo:** `EAI_09_Agentes_e_MCP`
**Submódulo:** `01_Fundamentos_Agentes`
**Versão:** `1.0`

---
