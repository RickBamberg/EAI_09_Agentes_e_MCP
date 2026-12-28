
import sys, json, re
from pathlib import Path

# UTF-8 no stdout
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        try: _stream.reconfigure(encoding='utf-8', errors='replace')
        except Exception: pass

# ── Compat v1 / v2 ────────────────────────────────────────
try:
    from mcp.server import MCPServer
    _CLASSE = MCPServer
    _VERSAO = "v2 (MCPServer)"
except ImportError:
    from mcp.server.fastmcp import FastMCP
    _CLASSE = FastMCP
    _VERSAO = "v1 (FastMCP)"

mcp = _CLASSE("projeto")


# ── Tools ─────────────────────────────────────────────────
@mcp.tool()
def contar_notebooks(modulo: str = 'EAI_09') -> str:
    """Conta notebooks .ipynb no módulo EAI indicado (aceita prefixo:
    'EAI_09' casa 'EAI_09_Agentes_e_MCP'). Agrupa por submódulo.
    Ignora .ipynb_checkpoints.
    """
    raiz_projeto = Path(__file__).resolve().parents[3]

    # Match exato OU prefixo (EAI_09 -> EAI_09_Agentes_e_MCP)
    raiz = None
    if (raiz_projeto / modulo).is_dir():
        raiz = raiz_projeto / modulo
    else:
        for p in sorted(raiz_projeto.iterdir()):
            if p.is_dir() and p.name.startswith(modulo + '_'):
                raiz = p
                break

    if raiz is None:
        return f"ERRO: módulo não encontrado: {modulo}"

    ignorar = {'.git', 'venv', '.venv', '__pycache__', '.ipynb_checkpoints'}
    submodulos = {}
    total = 0

    for nb in raiz.rglob('*.ipynb'):
        rel = nb.relative_to(raiz)
        if any(part in ignorar for part in rel.parts):
            continue
        sub = rel.parts[0] if len(rel.parts) > 1 else '(raiz)'
        submodulos[sub] = submodulos.get(sub, 0) + 1
        total += 1

    if total == 0:
        return f"Nenhum notebook em {raiz.name}."

    linhas = [f"Total: {total} notebooks em {raiz.name}"]
    for sub, count in sorted(submodulos.items()):
        linhas.append(f"  - {sub}: {count}")
    return '\n'.join(linhas)


@mcp.tool()
def buscar_agente_context(modulo: str) -> str:
    """Retorna os primeiros 500 chars do AGENT_CONTEXT.md do módulo indicado.
    Aceita: 'EAI_09' (raiz do módulo) ou 'EAI_09/03_MCP' (submódulo).
    """
    if '..' in modulo or not re.fullmatch(r'[A-Za-z0-9_/]+', modulo):
        return f"ERRO: caminho inválido: {modulo!r}"

    partes = [p for p in modulo.split('/') if p]
    if not partes:
        return "ERRO: caminho vazio"

    raiz_projeto = Path(__file__).resolve().parents[3]

    if partes[0].startswith('EAI_'):
        candidatos = [p for p in raiz_projeto.iterdir()
                      if p.is_dir() and p.name.startswith(partes[0] + '_')]
        if not candidatos:
            return f"ERRO: módulo não encontrado: {partes[0]}"
        base = candidatos[0]
        resto = partes[1:]
    else:
        base = raiz_projeto / 'EAI_09_Agentes_e_MCP'
        resto = partes

    alvo_dir = base.joinpath(*resto) if resto else base
    alvo = alvo_dir / 'AGENT_CONTEXT.md'

    if alvo.exists():
        return alvo.read_text(encoding='utf-8')[:500]
    if alvo_dir.is_dir():
        for ctx in sorted(alvo_dir.rglob('AGENT_CONTEXT.md')):
            return ctx.read_text(encoding='utf-8')[:500]
    return f"ERRO: AGENT_CONTEXT.md não encontrado em {modulo}"


# ── Resource ──────────────────────────────────────────────
@mcp.resource("projeto://status")
def status() -> str:
    """Metadados do projeto (JSON estático)."""
    return json.dumps({
        'versao': '2026.11',
        'modulos': 11,
        'total_notebooks_eai_09': 23,
        'temas': ['RAG', 'fine-tuning', 'agentes', 'MCP', 'frameworks'],
    }, ensure_ascii=False, indent=2)


# ── Self-test ─────────────────────────────────────────────
if __name__ == "__main__":
    if "--check" in sys.argv:
        print(f"[MCP] Server projeto inicializado ({_VERSAO})")
        print("[TOOLS] 2: contar_notebooks, buscar_agente_context")
        print("[RESOURCES] 1: projeto://status")
        print()

        print("[OK] contar_notebooks('EAI_09'):")
        print(contar_notebooks('EAI_09'))
        print()
        print("[OK] buscar_agente_context('EAI_09/03_MCP') (primeiros 200 chars):")
        ctx = buscar_agente_context('EAI_09/03_MCP')
        print(ctx[:200] + ('...' if len(ctx) > 200 else ''))
        print()
        info = json.loads(status())
        print(f"[OK] projeto://status | versao={info['versao']}, modulos={info['modulos']}")
        print()
        print("[MCP] Pronto para aceitar clientes via mcp.run()")
    else:
        mcp.run()
