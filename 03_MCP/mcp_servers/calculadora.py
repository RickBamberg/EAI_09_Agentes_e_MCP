
import sys, io, json, re, ast
from pathlib import Path

# ── Força UTF-8 no stdout/stderr (Windows: cp1252 default quebra acentos) ──
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        try:
            _stream.reconfigure(encoding='utf-8', errors='replace')
        except Exception:
            pass


# ── Compatibilidade v1 / v2 ───────────────────────────────
try:
    from mcp.server import MCPServer
    _CLASSE = MCPServer
    _VERSAO = "v2 (MCPServer)"
except ImportError:
    from mcp.server.fastmcp import FastMCP
    _CLASSE = FastMCP
    _VERSAO = "v1 (FastMCP)"

mcp = _CLASSE("calculadora")


# ── Helpers de parsing seguro ─────────────────────────────
_OPS = {
    ast.Add:      lambda a, b: a + b,
    ast.Sub:      lambda a, b: a - b,
    ast.Mult:     lambda a, b: a * b,
    ast.Div:      lambda a, b: a / b,
    ast.FloorDiv: lambda a, b: a // b,
    ast.Mod:      lambda a, b: a % b,
    ast.Pow:      lambda a, b: a ** b,
}


def _eval_seguro(expressao: str):
    arvore = ast.parse(expressao, mode="eval")
    return _eval_node(arvore)


def _eval_node(node):
    if isinstance(node, ast.Expression):
        return _eval_node(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        a = _eval_node(node.left)
        b = _eval_node(node.right)
        if isinstance(node.op, ast.Pow) and abs(b) > 1000:
            raise ValueError("expoente muito grande (máx 1000)")
        return _OPS[type(node.op)](a, b)
    raise ValueError(f"nó não permitido: {type(node).__name__}")


# ── Tools ─────────────────────────────────────────────────
@mcp.tool()
def somar(a: int, b: int) -> int:
    """Soma dois inteiros e retorna o resultado."""
    return a + b


@mcp.tool()
def calcular(expressao: str) -> str:
    """Avalia expressão aritmética com +, -, *, /, //, %, ** e parênteses.
    Retorna o resultado como string. Não usa eval() — AST validado nó a nó.
    Limita expoente a 1000 (evita DoS tipo 2 ** 10000000).
    """
    try:
        return str(_eval_seguro(expressao))
    except ZeroDivisionError:
        return f"ERRO: divisão por zero em {expressao!r}"
    except SyntaxError:
        return f"ERRO: sintaxe inválida em {expressao!r} (não é expressão)"
    except ValueError as e:
        return f"ERRO: {e}"
    except Exception as e:
        return f"ERRO inesperado: {type(e).__name__}: {e}"


# ── Resources ─────────────────────────────────────────────
@mcp.resource("info://curso")
def info_curso() -> str:
    """Metadados do curso (JSON estático)."""
    return json.dumps({
        "nome": "Especialista em IA",
        "modulos": 11,
        "versao": "2026.11",
        "temas": ["RAG", "fine-tuning", "agentes", "MCP"],
    }, ensure_ascii=False, indent=2)


@mcp.resource("agents://{+caminho}")
def agents_contexto(caminho: str) -> str:
    """Retorna AGENT_CONTEXT.md do caminho indicado."""
    if ".." in caminho or not re.fullmatch(r"[A-Za-z0-9_/]+", caminho):
        return f"ERRO: caminho inválido: {caminho!r}"

    partes = [p for p in caminho.split("/") if p]
    if not partes:
        return "ERRO: caminho vazio"

    raiz_projeto = Path(__file__).resolve().parents[3]

    if partes[0].startswith("EAI_"):
        candidatos = [p for p in raiz_projeto.iterdir()
                      if p.is_dir() and p.name.startswith(partes[0] + "_")]
        if not candidatos:
            return f"ERRO: módulo não encontrado: {partes[0]}"
        base = candidatos[0]
        resto = partes[1:]
    else:
        base = raiz_projeto / "EAI_09_Agentes_e_MCP"
        resto = partes

    alvo_dir = base.joinpath(*resto) if resto else base
    alvo = alvo_dir / "AGENT_CONTEXT.md"

    if alvo.exists():
        return alvo.read_text(encoding="utf-8")[:2000]

    if alvo_dir.is_dir():
        for ctx in sorted(alvo_dir.rglob("AGENT_CONTEXT.md")):
            return ctx.read_text(encoding="utf-8")[:2000]

    return (
        f"ERRO: nenhum AGENT_CONTEXT.md em {caminho}\n"
        f"  raiz_projeto: {raiz_projeto}\n"
        f"  base:         {base}\n"
        f"  alvo_dir:     {alvo_dir}\n"
        f"  alvo_md:      {alvo}"
    )


# ── Prompt ────────────────────────────────────────────────
@mcp.prompt()
def explicar_conceito(topico: str) -> str:
    """Gera prompt para explicar um conceito técnico para um aluno do curso."""
    return (
        f'Explique o conceito "{topico}" para um aluno técnico que já viu '
        f'RAG e fine-tuning no EAI_07.\n\n'
        f'Diretrizes:\n'
        f'- Defina o termo em 1 frase\n'
        f'- Dê 1 exemplo concreto (não genérico)\n'
        f'- Máximo 3 parágrafos\n'
    )


# ── Self-test ─────────────────────────────────────────────
if __name__ == "__main__":
    if "--check" in sys.argv:
        print(f"[MCP] Server calculadora inicializado ({_VERSAO})")

        print("[TOOLS] 2 registradas")
        print(f"[OK] somar(2, 3) = {somar(2, 3)}")
        print(f"[OK] somar(-5, 8) = {somar(-5, 8)}")
        print(f"[OK] calcular('2 + 3 * 4') = {calcular('2 + 3 * 4')}")
        print(f"[OK] calcular('2 ** 10') = {calcular('2 ** 10')}")
        print(f"[OK] calcular('3 / 0') = {calcular('3 / 0')}")
        print(f"[OK] calcular('import os') = {calcular('import os')}")
        print(f"[OK] calcular('().__class__') = {calcular('().__class__')}")
        print(f"[OK] calcular('2 ** 10000') = {calcular('2 ** 10000')}")

        print("[RESOURCES] 2 registrados")
        info = json.loads(info_curso())
        print(f"[OK] info://curso | nome={info['nome']} | modulos={info['modulos']}")
        ctx = agents_contexto("EAI_09/03_MCP")
        if ctx.startswith("ERRO"):
            print(f"[ERRO] agents://EAI_09/03_MCP | {ctx}")
        else:
            print(f"[OK] agents://EAI_09/03_MCP | {len(ctx)} chars | inicio: {ctx[:50]!r}")
        inval = agents_contexto("../../etc/passwd")
        print(f"[OK] agents://../../etc/passwd | {inval.splitlines()[0]}")

        print("[PROMPTS] 1 registrado")
        p = explicar_conceito("MCP")
        print(f"[OK] prompt explicar_conceito('MCP') | {len(p)} chars")

        print("[MCP] Pronto para aceitar clientes via mcp.run()")
    else:
        mcp.run()
