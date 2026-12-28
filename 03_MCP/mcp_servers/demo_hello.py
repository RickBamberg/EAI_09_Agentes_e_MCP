
import sys

# ── Compatibilidade v1 / v2 ───────────────────────────────
# v2: MCPServer (mcp.server.MCPServer)
# v1: FastMCP (mcp.server.fastmcp.FastMCP)
try:
    from mcp.server import MCPServer
    _CLASSE = MCPServer
    _VERSAO = "v2 (MCPServer)"
except ImportError:
    from mcp.server.fastmcp import FastMCP
    _CLASSE = FastMCP
    _VERSAO = "v1 (FastMCP)"

mcp = _CLASSE("demo_hello")


@mcp.tool()
def somar(a: int, b: int) -> int:
    """Soma dois inteiros e retorna o resultado."""
    return a + b


if __name__ == "__main__":
    if "--check" in sys.argv:
        # Self-test: chama a tool diretamente, SEM MCP
        print(f"[MCP] Server demo_hello inicializado ({_VERSAO})")
        print("[MCP] Tools registradas: somar")
        print(f"[OK] somar(2, 3) = {somar(2, 3)}")
        print(f"[OK] somar(-5, 8) = {somar(-5, 8)}")
        print("[MCP] Pronto para aceitar clientes via mcp.run()")
    else:
        mcp.run()
