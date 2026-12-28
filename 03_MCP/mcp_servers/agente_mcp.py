
import sys, os, asyncio, threading, json
from pathlib import Path

# ── UTF-8 no stdout (Windows) ─────────────────────────────
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        try:
            _stream.reconfigure(encoding='utf-8', errors='replace')
        except Exception:
            pass

_p = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(_p))

from mcp.client import Client
from mcp import StdioServerParameters
from shared.tool_runner import ToolRunner

SERVER = str(Path(__file__).parent / 'calculadora.py')


def _attr(obj, *nomes, default=None):
    """Retorna o primeiro atributo disponível. Tolera v1 (camelCase) e v2 (snake_case)."""
    for n in nomes:
        if hasattr(obj, n):
            return getattr(obj, n)
    return default


# ── Ponte síncrono ↔ async ────────────────────────────────
class MCPClientSync:
    def __init__(self, server_path: str):
        self.server_path = server_path
        self.loop = None
        self.thread = None
        self.client = None
        self._ready = threading.Event()
        self._stop = None
        self._error = None

    def start(self, timeout: float = 20.0):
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
        params = StdioServerParameters(command=sys.executable, args=[self.server_path])
        async with Client(params) as client:
            self.client = client
            self._stop = asyncio.Event()
            self._ready.set()
            await self._stop.wait()

    def _call(self, coro_factory, timeout: float = 30.0):
        async def _wrap():
            return await coro_factory(self.client)
        future = asyncio.run_coroutine_threadsafe(_wrap(), self.loop)
        return future.result(timeout=timeout)

    def list_tools(self):              return self._call(lambda c: c.list_tools())
    def list_resources(self):          return self._call(lambda c: c.list_resources())
    def read_resource(self, uri):      return self._call(lambda c: c.read_resource(uri))
    def call_tool(self, name, args):   return self._call(lambda c: c.call_tool(name, args))

    def stop(self):
        if self._stop and self.loop:
            self.loop.call_soon_threadsafe(self._stop.set)
        if self.thread:
            self.thread.join(timeout=5)


# ── Helpers ───────────────────────────────────────────────
def _texto_content(content_list):
    partes = []
    for c in (content_list or []):
        t = _attr(c, 'text')
        if t is not None:
            partes.append(t); continue
        b = _attr(c, 'blob')
        if b is not None:
            partes.append(f'[binary: {len(b)} bytes]'); continue
        partes.append(str(c))
    return '\n'.join(partes) if partes else '(sem conteúdo)'


def _texto_resource(contents_list):
    return _texto_content(contents_list)


# ── Constrói ToolRunner a partir de MCP ───────────────────
def construir_toolrunner(mcp_sync, system):
    resp = mcp_sync.list_tools()
    tools = _attr(resp, 'tools', default=[])

    runner = ToolRunner(system=system, verbose=True)
    nomes = []

    for tool in tools:
        # v2: input_schema; v1: inputSchema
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

        def _make_wrapper(name):
            def wrapper(**kwargs):
                result = mcp_sync.call_tool(name, kwargs)
                return _texto_content(_attr(result, 'content', default=[]))
            return wrapper

        runner.registrar(schema, _make_wrapper(tool.name))
        nomes.append(tool.name)

    # Tool sintética: ler_resource
    def _ler_resource(uri):
        r = mcp_sync.read_resource(uri)
        return _texto_resource(_attr(r, 'contents', default=[]))

    runner.registrar({
        'type': 'function',
        'function': {
            'name': 'ler_resource',
            'description': 'Lê um resource MCP pelo URI. Ex: "info://curso", "agents://EAI_09/03_MCP".',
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

    mcp_sync = MCPClientSync(SERVER)
    mcp_sync.start()

    try:
        runner, nomes = construir_toolrunner(
            mcp_sync,
            system=(
                'Você é um assistente técnico. Use as tools disponíveis para responder.\n'
                '- NÃO calcule de cabeça — use somar ou calcular.\n'
                '- Para ler dados estruturados do curso, use ler_resource com URI (ex: info://curso).\n'
                '- Quando tiver informação suficiente, responda sem chamar mais tools.'
            ),
        )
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
