
import sys, os, asyncio, threading
from pathlib import Path

# UTF-8 no stdout (Windows)
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        try: _stream.reconfigure(encoding='utf-8', errors='replace')
        except Exception: pass

# Importa shared/ (ToolRunner, chat)
_p = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(_p))

from mcp.client import Client
from mcp import StdioServerParameters
from shared.tool_runner import ToolRunner

# calculadora.py está no 03_MCP
CALCULADORA = _p / 'EAI_09_Agentes_e_MCP' / '03_MCP' / 'mcp_servers' / 'calculadora.py'


def _attr(obj, *nomes, default=None):
    for n in nomes:
        if hasattr(obj, n): return getattr(obj, n)
    return default


def _texto(content_list):
    partes = []
    for c in (content_list or []):
        t = _attr(c, 'text')
        if t is not None: partes.append(t)
        else: partes.append(str(c))
    return '\n'.join(partes) if partes else '(sem conteúdo)'


# ── Bridge sync↔async (compacto do 03) ────────────────────
class MCPClientSync:
    def __init__(self, server_path):
        self.server_path = server_path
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
                raise RuntimeError(f'MCP start falhou: {self._error}')
            raise RuntimeError('timeout esperando MCP Client')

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
        async with Client(params) as client:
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


# ── Constrói ToolRunner a partir de MCP ───────────────────
SYSTEM = """\
Você é um assistente técnico com acesso a tools. Use-as quando precisar.

REGRAS:
- NÃO calcule de cabeça. Use sempre 'somar' ou 'calcular'.
- Para ler dados do curso (metadata, AGENT_CONTEXT), use 'ler_resource' com URI.
  Exemplos: 'info://curso', 'agents://EAI_09/03_MCP'.
- Quando tiver a informação, responda sem chamar mais tools.
"""


def construir_runner(mcp_sync):
    resp = mcp_sync.list_tools()
    tools = _attr(resp, 'tools', default=[])

    runner = ToolRunner(system=SYSTEM, verbose=True)
    nomes = []

    for tool in tools:
        schema_params = _attr(tool, 'input_schema', 'inputSchema',
                              default={'type': 'object', 'properties': {}})
        schema = {
            'type': 'function',
            'function': {
                'name': tool.name,
                'description': _attr(tool, 'description', default='') or '',
                'parameters': schema_params,
            },
        }

        def _make(name):
            def wrapper(**kwargs):
                r = mcp_sync.call_tool(name, kwargs)
                return _texto(_attr(r, 'content', default=[]))
            return wrapper

        runner.registrar(schema, _make(tool.name))
        nomes.append(tool.name)

    # Tool sintética: ler_resource (resources MCP não são tools, então expomos)
    def _ler_resource(uri):
        r = mcp_sync.read_resource(uri)
        return _texto(_attr(r, 'contents', default=[]))

    runner.registrar({
        'type': 'function',
        'function': {
            'name': 'ler_resource',
            'description': (
                'Lê um resource MCP pelo URI. Ex: "info://curso" (metadata do curso), '
                '"agents://EAI_09/03_MCP" (AGENT_CONTEXT do módulo).'
            ),
            'parameters': {
                'type': 'object',
                'properties': {'uri': {'type': 'string'}},
                'required': ['uri'],
            },
        },
    }, _ler_resource)
    nomes.append('ler_resource')

    return runner, nomes


# ── Main ──────────────────────────────────────────────────
def main(pergunta):
    print(f"[AGENTE] pergunta: {pergunta}")
    print(f"[AGENTE] iniciando MCP client...")

    mcp_sync = MCPClientSync(CALCULADORA)
    mcp_sync.start()

    try:
        runner, nomes = construir_runner(mcp_sync)
        print(f"[AGENTE] tools registradas: {nomes}")
        print()

        resposta = runner.perguntar(pergunta)

        print()
        print(f"[RESPOSTA FINAL]")
        print(resposta)

    finally:
        mcp_sync.stop()
        print()
        print("[MCP] Client desconectado")


if __name__ == '__main__':
    pergunta = sys.argv[1] if len(sys.argv) > 1 else 'Quanto é 2 + 3?'
    try:
        main(pergunta)
    except Exception as e:
        print(f"[FATAL] {type(e).__name__}: {e}", file=sys.stderr)
        sys.exit(1)
