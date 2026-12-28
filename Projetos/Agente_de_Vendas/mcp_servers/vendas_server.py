"""
mcp_servers/vendas_server.py
Servidor MCP do Agente de Vendas.

Roda como processo independente, expondo as 3 ferramentas via protocolo MCP.

Modos:
    python mcp_servers/vendas_server.py            → stdio (default, para ser spawned)
    python mcp_servers/vendas_server.py --http     → HTTP/SSE em :9000

Uso típico (cliente MCP):
    from fastmcp import Client
    async with Client("python mcp_servers/vendas_server.py") as c:
        tools = await c.list_tools()
        res = await c.call_tool("sql_query", {"query": "SELECT ..."})
"""

import sys
import base64
from pathlib import Path

# ── Bootstrap canônico (encontra shared/ e a raiz do projetão) ──
BASE_DIR = Path(__file__).resolve().parent.parent
_p = BASE_DIR
while _p != _p.parent and not (_p / 'shared').is_dir():
    _p = _p.parent
sys.path.insert(0, str(_p))

import shared.bootstrap as bs
bs.setup()

# Adiciona o projeto ao path para importar agente.py
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from fastmcp import FastMCP, Image
import agente

# ── Servidor MCP ──
mcp = FastMCP("ServidorVendas")


@mcp.tool()
def sql_query(query: str) -> str:
    """Executa uma consulta SELECT no DBVendas.db e retorna tabela markdown.
    Use para perguntas analíticas sobre vendas, produtos, clientes e previsões."""
    return agente.sql_query(query)


@mcp.tool()
def gerar_grafico(
    query: str,
    tipo: str = 'bar',
    titulo: str = '',
    eixo_x: str = '',
    eixo_y: str = '',
    coluna_serie: str = '',
) -> Image:
    """Gera um gráfico (bar, barh, line, area, pizza) e o retorna como imagem PNG.
    Use para visualizações. NÃO chame sql_query antes."""
    res = agente.gerar_grafico(query, tipo, titulo, eixo_x, eixo_y, coluna_serie)
    if res.startswith('__GRAFICO__'):
        b64 = res[len('__GRAFICO__data:image/png;base64,'):]
        return Image(data=base64.b64decode(b64), format="png")
    raise ValueError(f"gerar_grafico falhou: {res}")


@mcp.tool()
def export_excel(
    query: str,
    nome_arquivo: str = 'relatorio',
    incluir_grafico: bool = True,
) -> str:
    """Exporta o resultado de uma query SELECT para .xlsx formatado.
    Use quando o usuário pedir para exportar, baixar ou salvar em Excel."""
    res = agente.export_excel(query, nome_arquivo, incluir_grafico)
    if res.startswith('__EXCEL__'):
        caminho, msg = res[len('__EXCEL__'):].split('||', 1)
        return f"{msg} (arquivo salvo em: {caminho})"
    raise ValueError(f"export_excel falhou: {res}")


if __name__ == '__main__':
    if '--http' in sys.argv:
        print("Servidor MCP iniciado em HTTP :9000")
        mcp.run(transport='sse', host='0.0.0.0', port=9000)
    else:
        # stdio: abre stdin/stdout e fica esperando JSON-RPC do cliente
        mcp.run()  # default transport = stdio