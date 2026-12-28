# Agentes: single, tool-using, planner e multi-agent

> Treze notebooks que transformam conceito em operação: agente individual (3), ferramentas ricas (3), planejamento com recuperação (3) e a família multi-agente (4). Cada um com números reais e armadilhas documentadas.

## O que você vai ver

| Camada | O que faz | Vem de onde |
|---|---|---|
| **Agente individual** | `ToolRunner` + 3 tools de domínio; parallel tool calls | `01_Fundamentos_Agentes/03` |
| **Ferramentas ricas** | Efeito colateral, busca TF-IDF, falha transitória | `EAI_08/01_LLM_Applications` |
| **Memória como tool** | `session_id` + JSON persistente; curto/longo prazo | `EAI_08/04_Memory` |
| **Contratos rígidos** | Pydantic in/out, `Decimal`, enum, nested | `EAI_08/02_Structured_Output` |
| **Seleção de tools** | 15 tools, descrição como router | `EAI_08/01_LLM_Applications` |
| **Tratamento de erros** | 6 tipos, retry na tool vs agente, tenacity | `EAI_08/06_Guardrails` |
| **Plano Pydantic** | `Plan` com DAG validado, execução topológica | `01_Fundamentos_Agentes/04` |
| **Execução monitorada** | Retry, timeout, checkpoint, trace | — |
| **Replanning** | LLM gera novo plano vs fallback determinístico | — |
| **Dispatch multi-agente** | Roteador one-shot + especialistas + síntese condicional | `single_agent/01` |
| **Cooperação** | Loop redator-revisor (chain / N fixo / convergir) | `multi_agent/01` |
| **Hierarquia** | Supervisor iterativo decide a cada passo | `multi_agent/01` |
| **Adversarial + colaborativo** | Juiz vs síntese conjunta; A/B anônimos | `multi_agent/02`, `multi_agent/03` |

## Setup

```bash
# Na raiz do projetão (que contém shared/):
pip install -r requirements.txt
```

Crie o `.env` na raiz:

```text
LLM_PROVIDER=deepseek
LLM_MODEL=deepseek-chat
DEEPSEEK_API_KEY=sk-...
LLM_STRIP_SAFETY=true
```

Providers: `deepseek` (padrão), `openai`, `anthropic`, `ollama`.

## Como usar

1. Siga a ordem das pastas: `single_agent/` → `tool_using_agent/` → `planner_agent/` → `multi_agent/`.
2. Dentro de cada pasta, na ordem numérica (01 → 02 → 03 → 04).
3. Rode o **Run All** em cada um. Números da tabela abaixo são de referência.
4. `verbose=True` é essencial em demos — mostra o loop do agente.

## Resultados validados

**Ambiente**: DeepSeek / `deepseek-chat`, novembro 2026.

| Notebook | Tempo real | Achado principal |
|---|---|---|
| `single_agent/01_agente_simples` | ~30s | Parallel tool calls: 3 tools em 1 iteração; contraste com ReAct sequencial |
| `single_agent/02_agente_com_ferramentas` | ~30s | Descrição previne erro (agente não chamou tool em data passada); parallel automático em tools independentes |
| `single_agent/03_agente_com_memoria` | ~50s | Memória como tool (closures); bug salvar vs buscar documentado + fix via prompt |
| `tool_using_agent/01_tool_using_agent` | ~20–40s | Pydantic in/out; `Decimal` com `quantize` (`"27.5000"` → `"27.50"`) |
| `tool_using_agent/02_selecao_de_ferramentas` | ~60–120s | Descrição = router (resolve lexical, não contrato). Delta 0/5 com Q2 instrutiva |
| `tool_using_agent/03_tratamento_de_erros_de_tools` | ~40–70s | 6 tipos de erro; tenacity (backoff 0.1+0.2); agente desiste em 503 (`tentativas=1`) |
| `planner_agent/01_planner_agent` | ~15–30s | `Plan` Pydantic + `validar_dag`; plano 4 steps → síntese R$ 6.100 |
| `planner_agent/02_plan_and_execute` | ~5s | Timeout 2s interrompe sleep 5s (tempo real 2.01s); checkpoint + resume |
| `planner_agent/03_replanning` | ~15–20s | Soft error + drop de escopo; fallback ~568× mais rápido que replan |
| `multi_agent/01_multi_agentes` | ~35–45s | Roteador 5/5 coerente; sintetizador resistiu a premissa falsa (2/2); `contar_notebooks` exigiu 2 fixes |
| `multi_agent/02_padroes_de_cooperacao` | ~45–55s | Revisor oscilante (aprovou 1764/2022, criticou 2193); cada v1 diferente; zigue-zague do loop N=2 |
| `multi_agent/03_supervisor_e_workers` | ~40–50s | Supervisor iterou 2/3/4 passos (esperado); custo real ≈ 2× `passos` |
| `multi_agent/04_debate_e_consenso` | ~55–60s | Juiz decidiu A (refutações específicas); consenso `convergiu=False` (overlap 0.222); volume ≠ qualidade |

**Achados transversais**: parallel tool calls (já suportados pelo `ToolRunner`), descrição como contrato (previne erro e roteia), soft error (tool retorna `{"erro": ...}` sem exceção), drop de escopo (`status="ok"` ≠ goal atingido), `Decimal` + `quantize` (obrigatório em dinheiro), **sintetizador resiste a premissa falsa** (multi_agent/01), **revisor oscilante** (multi_agent/02), **convergência de fatos ≠ de recomendação** (multi_agent/04).

## Armadilhas conhecidas

1. **`temperature=0` reduz variabilidade, não elimina.** O `ToolRunner` não aceita `temperature` nas chamadas de orquestração — usa default do provider (~1.0). Nunca dependa de reprodutibilidade bit-a-bit.
2. **Descrição é contrato, não documentação.** "Busca voos." (vaga) → escolha errada. "Busca voos PARA COMPRA. NÃO use para status — use `consultar_status_voo`." (afiada) → funciona. Descrição afiada é obrigatória com N>5 tools.
3. **Soft error**: tool que retorna `{"erro": ...}` sem exceção. Executor precisa checar conteúdo, não só ausência de exceção. Sem isso, `status="ok"` falso. Materializado em `planner_agent/03`.
4. **`Decimal` sem `quantize` → 4 casas.** `.quantize(Decimal("0.01"))` é obrigatório em dinheiro. Materializado em `tool_using_agent/01`.
5. **Drop de escopo**: LLM reduz objetivo. `status="ok"` do executor ≠ goal atingido. Validação de cobertura via LLM-judge. Materializado em `planner_agent/03` (Demo 2).
6. **Nunca reimplemente `ToolRunner`.** `shared/tool_runner` trata DSML, aliases, exceções e parallel calls. Reimplementar quebra consistência.
7. **Revisor é oscilante, não "bonzinho".** Mesmo SYSTEM + `temperature=0.1`, aprova textos de tamanhos similares de forma inconsistente. Materializado em `multi_agent/02`.
8. **Cada padrão gera v1 diferente.** `temperature>0` no gerador → pipelines não partem do mesmo texto. Para comparação controlada, gere v1 uma vez e reutilize. Materializado em `multi_agent/02`.
9. **Supervisor pode responder de memória.** Se SYSTEM não proibir, decide `finalizar` no passo 1 com resposta inventada. Sempre inclua "NÃO responda de memória" + exemplos. Materializado em `multi_agent/03`.
10. **`convergiu=False` no consenso não é fracasso.** Significa "posições mantidas" — esperado em tema genuinamente controverso. Overlap Jaccard é **indicador**, não veredito. Materializado em `multi_agent/04`.

## Próximos passos

- **`03_MCP/`** (Chat B) — Model Context Protocol; os agentes deste submódulo viram clientes MCP.
- **`04_Agentes_MCP/`** (Chat B) — tools expostas via MCP.
- **`05_Frameworks_de_Agentes/`** (Chat B) — LangGraph, CrewAI, Microsoft Agent Framework (implementam os mesmos padrões com libs externas).
- **`Projetos/Agente_de_Vendas/`** (Chat B) — projeto integrador.

---

**Módulo**: `EAI_09_Agentes_e_MCP`
**Submódulo**: `02_Agentes`
**Versão**: 2.0 (single_agent + tool_using_agent + planner_agent + multi_agent)