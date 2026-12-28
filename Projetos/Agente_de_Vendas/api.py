"""
api.py — API FastAPI do Agente de Vendas
Porta: 8001 (Flask continua em 5000)

Autenticação: API Key no header  X-API-Key: <chave>
Chaves configuradas em .env:  API_KEYS=chave1,chave2,chave3

Endpoints:
  POST /pergunta          — envia pergunta, retorna resposta completa
  GET  /historico         — últimas N requisições
  GET  /excel/{arquivo}   — baixa arquivo Excel gerado
  GET  /status            — healthcheck
  GET  /docs              — Swagger UI (automático)
  GET  /redoc             — ReDoc (automático)
"""

import os
import time
import sqlite3
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, Header, HTTPException, Depends
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field
from dotenv import load_dotenv

import agente

# ─────────────────────────────────────────────────────────────
# CONFIGURAÇÃO
# ─────────────────────────────────────────────────────────────

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Busca o .env subindo os diretórios até encontrá-lo (robusto independente do nível)
def _encontrar_dotenv(inicio: str, nome='.env', max_niveis: int = 6) -> str:
    pasta = inicio
    for _ in range(max_niveis):
        candidato = os.path.join(pasta, nome)
        if os.path.isfile(candidato):
            return candidato
        pasta = os.path.dirname(pasta)
    return ''

_dotenv_path = _encontrar_dotenv(BASE_DIR)
load_dotenv(_dotenv_path)

# Debug de startup — mostra qual .env foi carregado e o valor de API_KEYS
print(f'\n📂 .env carregado de: {_dotenv_path or "NÃO ENCONTRADO"}')

# API Keys válidas — lidas do .env como lista separada por vírgula
# Exemplo no .env:  API_KEYS=minha-chave-secreta,outra-chave
_raw_keys = os.getenv('API_KEYS', '')
print(f'🔑 API_KEYS lida: {repr(_raw_keys)}')
API_KEYS_VALIDAS: set[str] = {k.strip() for k in _raw_keys.split(',') if k.strip()}
print(f'🔑 Keys válidas: {API_KEYS_VALIDAS}\n')

# Se não houver keys configuradas, gera uma temporária e avisa
if not API_KEYS_VALIDAS:
    import secrets
    _temp_key = 'dev-' + secrets.token_hex(16)
    API_KEYS_VALIDAS.add(_temp_key)
    print(f'\n⚠️  Nenhuma API_KEYS no .env. Usando chave temporária:')
    print(f'   X-API-Key: {_temp_key}\n')

# Cliente LLM
llm = OpenAI(
    api_key=os.getenv('DEEPSEEK_API_KEY'),
    base_url='https://api.deepseek.com'
)
LLM_MODEL = os.getenv('LLM_MODEL', 'deepseek-chat')

# Sessões em memória (mesmo padrão do Flask)
sessoes: dict[str, list] = {}

# ─────────────────────────────────────────────────────────────
# APP FASTAPI
# ─────────────────────────────────────────────────────────────

app = FastAPI(
    title='Agente de Vendas — API',
    description=(
        'API para consultas em linguagem natural ao banco DBVendas.db. '
        'Suporta perguntas analíticas, geração de gráficos (base64) e '
        'exportação de Excel. Autenticação via header **X-API-Key**.'
    ),
    version='1.0.0',
    contact={'name': 'Carlos Henrique', 'email': 'rick.bamberg@gmail.com'},
)

# ─────────────────────────────────────────────────────────────
# AUTENTICAÇÃO
# ─────────────────────────────────────────────────────────────

def verificar_api_key(x_api_key: str = Header(..., description='Chave de acesso à API')):
    """Dependency: valida o header X-API-Key."""
    if x_api_key not in API_KEYS_VALIDAS:
        raise HTTPException(
            status_code=401,
            detail='API Key inválida ou ausente. Envie X-API-Key no header.'
        )
    return x_api_key

# ─────────────────────────────────────────────────────────────
# MODELOS PYDANTIC (request / response)
# ─────────────────────────────────────────────────────────────

class PerguntaRequest(BaseModel):
    pergunta: str = Field(
        ...,
        min_length=3,
        max_length=1000,
        description='Pergunta em linguagem natural sobre os dados de vendas',
        examples=['Quais os 5 produtos mais vendidos em 2021?']
    )
    sessao_id: Optional[str] = Field(
        default='default',
        description=(
            'Identificador da sessão para manter histórico de conversa. '
            'Use o mesmo sessao_id em perguntas de acompanhamento. '
            'Sessões diferentes têm históricos independentes.'
        ),
        examples=['cliente-app-001']
    )
    max_iter: Optional[int] = Field(
        default=8,
        ge=1,
        le=15,
        description='Máximo de iterações do loop ReAct (padrão: 8)'
    )

    model_config = {
        'json_schema_extra': {
            'examples': [
                {
                    'pergunta': 'Quais os 5 produtos mais vendidos em 2021?',
                    'sessao_id': 'minha-sessao-001',
                    'max_iter': 8
                }
            ]
        }
    }


class PerguntaResponse(BaseModel):
    pergunta: str = Field(description='Pergunta original enviada')
    sessao_id: str = Field(description='ID da sessão usada')
    texto: str = Field(description='Resposta do agente em Markdown')
    grafico: Optional[str] = Field(
        default=None,
        description=(
            'Imagem do gráfico como data URI base64 (data:image/png;base64,...). '
            'Presente apenas quando a pergunta gera um gráfico. '
            'Para renderizar: <img src="[grafico]"> em HTML.'
        )
    )
    excel_arquivo: Optional[str] = Field(
        default=None,
        description=(
            'Nome do arquivo Excel gerado (sem caminho). '
            'Para baixar: GET /excel/{excel_arquivo} com a mesma API Key.'
        )
    )
    tools_usadas: list[str] = Field(description='Ferramentas chamadas pelo agente')
    iteracoes: int = Field(description='Número de chamadas ao LLM')
    duracao_ms: int = Field(description='Tempo de processamento em milissegundos')
    timestamp: str = Field(description='Data/hora da requisição (ISO 8601)')

    model_config = {
        'json_schema_extra': {
            'examples': [
                {
                    'pergunta': 'Quais os 5 produtos mais vendidos em 2021?',
                    'sessao_id': 'minha-sessao-001',
                    'texto': '**Os 5 produtos mais vendidos em 2021:**\n\n1. Macbook Air...',
                    'grafico': None,
                    'excel_arquivo': None,
                    'tools_usadas': ['sql_query'],
                    'iteracoes': 2,
                    'duracao_ms': 1840,
                    'timestamp': '2026-04-19T10:30:00'
                }
            ]
        }
    }


class HistoricoItem(BaseModel):
    id: int
    sessao_id: str
    timestamp: str
    pergunta: str
    resposta: str
    tem_grafico: bool
    tem_excel: bool
    tools_usadas: str
    iteracoes: int
    duracao_ms: int


class StatusResponse(BaseModel):
    ok: bool
    modelo: str
    vendas: int
    db_path: str
    api_version: str


class LimparResponse(BaseModel):
    ok: bool
    sessao_id: str
    mensagem: str


# ─────────────────────────────────────────────────────────────
# REGISTRO DE REQUISIÇÕES (reutiliza o mesmo banco do Flask)
# ─────────────────────────────────────────────────────────────

REG_DB = os.path.join(BASE_DIR, 'logs', 'requisicoes.db')

def _init_db():
    os.makedirs(os.path.dirname(REG_DB), exist_ok=True)
    with sqlite3.connect(REG_DB) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS requisicoes (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                sessao_id     TEXT,
                timestamp     TEXT,
                pergunta      TEXT,
                resposta      TEXT,
                tem_grafico   INTEGER DEFAULT 0,
                tem_excel     INTEGER DEFAULT 0,
                tools_usadas  TEXT,
                iteracoes     INTEGER,
                duracao_ms    INTEGER
            )
        """)
        conn.commit()

def _registrar(sessao_id: str, pergunta: str, resultado: dict, duracao_ms: int):
    with sqlite3.connect(REG_DB) as conn:
        conn.execute("""
            INSERT INTO requisicoes
              (sessao_id, timestamp, pergunta, resposta,
               tem_grafico, tem_excel, tools_usadas, iteracoes, duracao_ms)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            sessao_id,
            datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            pergunta,
            resultado['texto'][:500],
            1 if resultado['grafico'] else 0,
            1 if resultado['excel']   else 0,
            ', '.join(resultado['tools_usadas']) or 'nenhuma',
            resultado['iteracoes'],
            duracao_ms,
        ))
        conn.commit()

# ─────────────────────────────────────────────────────────────
# ENDPOINTS
# ─────────────────────────────────────────────────────────────

@app.post(
    '/pergunta',
    response_model=PerguntaResponse,
    summary='Enviar pergunta ao agente',
    description=(
        'Envia uma pergunta em linguagem natural e recebe a resposta completa do agente. '
        'O agente pode chamar ferramentas internamente (sql_query, gerar_grafico, export_excel) '
        'antes de formular a resposta final. '
        'Use o mesmo `sessao_id` em perguntas de acompanhamento para manter contexto.'
    ),
    tags=['Agente'],
)
async def fazer_pergunta(
    body: PerguntaRequest,
    _key: str = Depends(verificar_api_key),
):
    sessao_id = body.sessao_id or 'default'
    historico = sessoes.get(sessao_id, [])

    t0 = time.time()
    try:
        resultado = agente.responder(
            pergunta=body.pergunta,
            historico=historico,
            max_iter=body.max_iter,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f'Erro no agente: {str(e)}')

    duracao_ms = int((time.time() - t0) * 1000)

    # Atualizar histórico da sessão
    #historico.append({'role': 'user',      'content': body.pergunta})
    #historico.append({'role': 'assistant', 'content': resultado['texto']})
    #sessoes[sessao_id] = historico[-40:]

    sessoes[sessao_id] = resultado['historico'][-40:]

    # Registrar no banco compartilhado com o Flask
    _registrar(sessao_id, body.pergunta, resultado, duracao_ms)

    # Extrair nome do arquivo Excel (sem caminho completo)
    excel_nome = None
    if resultado['excel']:
        excel_nome = os.path.basename(resultado['excel'])

    return PerguntaResponse(
        pergunta=body.pergunta,
        sessao_id=sessao_id,
        texto=resultado['texto'],
        grafico=resultado['grafico'],       # data URI base64 ou None
        excel_arquivo=excel_nome,           # só o nome; download via /excel/{arquivo}
        tools_usadas=resultado['tools_usadas'],
        iteracoes=resultado['iteracoes'],
        duracao_ms=duracao_ms,
        timestamp=datetime.now().isoformat(timespec='seconds'),
    )


@app.get(
    '/excel/{arquivo}',
    summary='Baixar arquivo Excel gerado',
    description=(
        'Baixa um arquivo Excel exportado pelo agente. '
        'O nome do arquivo é retornado no campo `excel_arquivo` da resposta de `/pergunta`.'
    ),
    tags=['Arquivos'],
)
async def baixar_excel(
    arquivo: str,
    _key: str = Depends(verificar_api_key),
):
    # Segurança: bloquear path traversal
    if '..' in arquivo or '/' in arquivo or '\\' in arquivo:
        raise HTTPException(status_code=400, detail='Nome de arquivo inválido.')

    caminho = os.path.join(BASE_DIR, 'outputs', arquivo)
    if not os.path.exists(caminho):
        raise HTTPException(
            status_code=404,
            detail=f'Arquivo "{arquivo}" não encontrado. Verifique se a pergunta de exportação foi executada.'
        )
    return FileResponse(
        path=caminho,
        filename=arquivo,
        media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )


@app.get(
    '/historico',
    response_model=list[HistoricoItem],
    summary='Listar histórico de requisições',
    description='Retorna as últimas N requisições registradas (padrão: 50). Compartilhado com a interface Flask.',
    tags=['Histórico'],
)
async def listar_historico(
    limite: int = 50,
    sessao_id: Optional[str] = None,
    _key: str = Depends(verificar_api_key),
):
    with sqlite3.connect(REG_DB) as conn:
        conn.row_factory = sqlite3.Row
        if sessao_id:
            rows = conn.execute("""
                SELECT id, sessao_id, timestamp, pergunta, resposta,
                       tem_grafico, tem_excel, tools_usadas, iteracoes, duracao_ms
                FROM requisicoes WHERE sessao_id = ?
                ORDER BY id DESC LIMIT ?
            """, (sessao_id, limite)).fetchall()
        else:
            rows = conn.execute("""
                SELECT id, sessao_id, timestamp, pergunta, resposta,
                       tem_grafico, tem_excel, tools_usadas, iteracoes, duracao_ms
                FROM requisicoes
                ORDER BY id DESC LIMIT ?
            """, (limite,)).fetchall()

    return [
        HistoricoItem(
            id=r['id'],
            sessao_id=r['sessao_id'],
            timestamp=r['timestamp'],
            pergunta=r['pergunta'],
            resposta=r['resposta'],
            tem_grafico=bool(r['tem_grafico']),
            tem_excel=bool(r['tem_excel']),
            tools_usadas=r['tools_usadas'],
            iteracoes=r['iteracoes'],
            duracao_ms=r['duracao_ms'],
        )
        for r in rows
    ]


@app.post(
    '/limpar/{sessao_id}',
    response_model=LimparResponse,
    summary='Limpar histórico de conversa',
    description='Remove o histórico de mensagens de uma sessão da memória. Não afeta o banco de registro.',
    tags=['Sessão'],
)
async def limpar_sessao(
    sessao_id: str,
    _key: str = Depends(verificar_api_key),
):
    removido = sessoes.pop(sessao_id, None)
    return LimparResponse(
        ok=True,
        sessao_id=sessao_id,
        mensagem=f'Sessão "{sessao_id}" limpa.' if removido else f'Sessão "{sessao_id}" não existia.'
    )


@app.get(
    '/status',
    response_model=StatusResponse,
    summary='Verificar status da API',
    description='Healthcheck: verifica conectividade com o banco e retorna informações do ambiente.',
    tags=['Sistema'],
)
async def status(_key: str = Depends(verificar_api_key)):
    try:
        with agente.get_connection() as conn:
            n = conn.execute('SELECT COUNT(*) FROM vendas').fetchone()[0]
        return StatusResponse(
            ok=True,
            modelo=LLM_MODEL,
            vendas=n,
            db_path=agente.DB_PATH,
            api_version='1.0.0',
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f'Erro ao conectar ao banco: {str(e)}')


# ─────────────────────────────────────────────────────────────
# STARTUP
# ─────────────────────────────────────────────────────────────

@app.on_event('startup')
async def startup():
    _init_db()
    print(f'✅ API Agente de Vendas iniciada')
    print(f'   Banco     : {agente.DB_PATH}')
    print(f'   Modelo    : {LLM_MODEL}')
    print(f'   Keys      : {len(API_KEYS_VALIDAS)} configurada(s)')
    print(f'   Docs      : http://localhost:8001/docs')
    print(f'   ReDoc     : http://localhost:8001/redoc')


# ─────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────

if __name__ == '__main__':
    import uvicorn
    uvicorn.run('api:app', host='0.0.0.0', port=8001, reload=False)
