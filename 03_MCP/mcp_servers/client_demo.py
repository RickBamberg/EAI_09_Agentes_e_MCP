
import sys, asyncio
from pathlib import Path
from mcp.client import Client
from mcp import StdioServerParameters

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, 'reconfigure'):
        try: _stream.reconfigure(encoding='utf-8', errors='replace')
        except Exception: pass

SERVER = str(Path(__file__).parent / 'calculadora.py')


def _attr(obj, *nomes, default=None):
    for n in nomes:
        if hasattr(obj, n): return getattr(obj, n)
    return default


def _texto_content(content_list):
    partes = []
    for c in (content_list or []):
        t = _attr(c, 'text')
        if t is not None: partes.append(t); continue
        b = _attr(c, 'blob')
        if b is not None: partes.append(f'[binary: {len(b)} bytes]'); continue
        partes.append(str(c))
    return '\n'.join(partes) if partes else '(sem conteúdo)'


async def main():
    params = StdioServerParameters(command=sys.executable, args=[SERVER])

    async with Client(params) as client:
        print(f"[MCP] Client conectado")
        print(f"[MCP] server_info: {_attr(client, 'server_info')}")
        print()

        tools_resp = await client.list_tools()
        tools = _attr(tools_resp, 'tools', default=[])
        print(f"[TOOLS] {[t.name for t in tools]}")
        for t in tools:
            print(f"  - {t.name}: {(_attr(t, 'description', default='') or '')[:60]}")
        print()

        print("[CALL] somar(2, 3)")
        r1 = await client.call_tool('somar', {'a': 2, 'b': 3})
        print(f"  is_error={_attr(r1, 'is_error', 'isError', default='?')}  |  {_texto_content(_attr(r1, 'content', default=[]))}")

        print("[CALL] calcular('2 ** 10')")
        r2 = await client.call_tool('calcular', {'expressao': '2 ** 10'})
        print(f"  {_texto_content(_attr(r2, 'content', default=[]))}")

        print("[CALL] calcular('import os')")
        r3 = await client.call_tool('calcular', {'expressao': 'import os'})
        print(f"  {_texto_content(_attr(r3, 'content', default=[]))}")
        print()

        recursos = await client.list_resources()
        res_list = _attr(recursos, 'resources', default=[])
        print(f"[RESOURCES concretos] {[_attr(r, 'uri') for r in res_list]}")

        templates = await client.list_resource_templates()
        tpl_list = _attr(templates, 'resourceTemplates', 'resource_templates', default=[])
        print(f"[RESOURCE TEMPLATES] {[_attr(t, 'uriTemplate', 'uri_template') for t in tpl_list]}")
        print()

        print("[READ] info://curso")
        info_r = await client.read_resource('info://curso')
        txt = _texto_content(_attr(info_r, 'contents', default=[]))
        try:
            obj = __import__('json').loads(txt)
            print(f"  nome={obj.get('nome')}, modulos={obj.get('modulos')}")
        except Exception:
            print(f"  (nao parseavel) {txt[:100]}")

        print("[READ] agents://EAI_09/03_MCP  (via template {+caminho})")
        ctx = await client.read_resource('agents://EAI_09/03_MCP')
        txt_ctx = _texto_content(_attr(ctx, 'contents', default=[]))
        print(f"  {len(txt_ctx)} chars, inicio: {txt_ctx[:60]!r}")
        print()

        prompts = await client.list_prompts()
        p_list = _attr(prompts, 'prompts', default=[])
        print(f"[PROMPTS] {[p.name for p in p_list]}")

    print()
    print("[MCP] Client desconectado")


if __name__ == '__main__':
    try:
        asyncio.run(main())
    except Exception as e:
        print(f"[FATAL] {type(e).__name__}: {e}", file=sys.stderr)
        sys.exit(1)
