
import sys, os, asyncio, threading
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        try: _stream.reconfigure(encoding='utf-8', errors='replace')
        except Exception: pass

_p = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(_p))

from mcp.client import Client
from mcp import StdioServerParameters
from shared.tool_runner import ToolRunner

CALCULADORA = _p / 'EAI_09_Agentes_e_MCP' / '03_MCP' / 'mcp_servers' / 'calculadora.py'
PROJETO     = _p / 'EAI_09_Agentes_e_MCP' / '04_Agentes_MCP' / 'mcp_servers' / 'projeto_mcp.py'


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


# ── Bridge (idêntica ao 01) ───────────────────────────────
class MCPClientSync:
    def __init__(self, server_path, label=''):
        self.server_path = server_path
        self.label = label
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
                raise RuntimeError(f'MCP[{self.label}] falhou: {self._error}')
            raise RuntimeError(f'timeout MCP[{self.label}]')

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


# ── Agregação multi-server ────────────────────────────────
SYSTEM = """\
Você é um assistente técnico com tools de 2 servidores diferentes (o usuário não
precisa saber disso). Use-as quando precisar.

REGRAS:
- NÃO calcule de cabeça. Use 'somar' ou 'calcular'.
- Para estrutura do projeto (contagem de notebooks), use 'contar_notebooks'.
- Para ler dados do curso ou AGENT_CONTEXT, use 'ler_resource' com URI
  (ex: 'info://curso', 'agents://EAI_09/03_MCP', 'projeto://status')
  ou 'buscar_agente_context' com o módulo.
- Quando tiver a informação, responda sem chamar mais tools.
"""

TOOL_LER_RESOURCE = {
    'type': 'function',
    'function': {
        'name': 'ler_resource',
        'description': (
            'Lê um resource MCP pelo URI. Ex: "info://curso" (metadata do curso), '
            '"agents://EAI_09/03_MCP" (AGENT_CONTEXT), "projeto://status".'
        ),
        'parameters': {
            'type': 'object',
            'properties': {'uri': {'type': 'string'}},
            'required': ['uri'],
        },
    },
}


def construir_runner_multi(syncs: dict):
    """
    syncs: {'calculadora': MCPClientSync, 'projeto': MCPClientSync}
    Retorna (runner, nomes, mapa_nome_para_label)
    """
    runner = ToolRunner(system=SYSTEM, verbose=True)
    nomes = []
    mapa = {}  # tool_name → (sync, label)

    for label, sync in syncs.items():
        resp = sync.list_tools()
        tools = _attr(resp, 'tools', default=[])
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

            def _make(name, _sync):
                def wrapper(**kwargs):
                    r = _sync.call_tool(name, kwargs)
                    return _texto(_attr(r, 'content', default=[]))
                return wrapper

            runner.registrar(schema, _make(tool.name, sync))
            nomes.append(tool.name)
            mapa[tool.name] = (sync, label)

    # ler_resource UNIFICADO: tenta cada server até achar
    def _ler_resource(uri):
        erros = []
        for label, sync in syncs.items():
            try:
                r = sync.read_resource(uri)
                return _texto(_attr(r, 'contents', default=[]))
            except Exception as e:
                erros.append(f'{label}: {type(e).__name__}')
        return f"ERRO: resource '{uri}' não encontrado. Tentativas: {erros}"

    runner.registrar(TOOL_LER_RESOURCE, _ler_resource)
    nomes.append('ler_resource')
    mapa['ler_resource'] = (None, 'unificado')

    return runner, nomes, mapa


def main(pergunta):
    print(f"[AGENTE] pergunta: {pergunta}")
    print(f"[AGENTE] iniciando 2 MCP clients...")

    calc    = MCPClientSync(CALCULADORA, 'calculadora')
    projeto = MCPClientSync(PROJETO, 'projeto')

    calc.start()
    projeto.start()

    try:
        runner, nomes, mapa = construir_runner_multi({'calculadora': calc, 'projeto': projeto})
        print(f"[AGENTE] tools agregadas: {nomes}")
        print(f"[AGENTE] mapeamento tool → server:")
        for nome in nomes:
            sync, label = mapa[nome]
            print(f"  {nome:<26} → {label}")
        print()

        resposta = runner.perguntar(pergunta)

        print()
        print(f"[RESPOSTA FINAL]")
        print(resposta)

    finally:
        calc.stop()
        projeto.stop()
        print()
        print("[MCP] 2 clients desconectados")


if __name__ == '__main__':
    pergunta = sys.argv[1] if len(sys.argv) > 1 else 'Quantos notebooks em EAI_09?'
    try:
        main(pergunta)
    except Exception as e:
        print(f"[FATAL] {type(e).__name__}: {e}", file=sys.stderr)
        sys.exit(1)
