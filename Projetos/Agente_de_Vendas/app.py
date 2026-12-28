"""
app.py — Servidor Flask do Agente de Vendas
Interface chatbot com registro de requisições em SQLite e arquivo de log.
"""

import os
import sqlite3
import time
from datetime import datetime
from flask import Flask, request, jsonify, render_template, send_file
from dotenv import load_dotenv
import agente

# ─────────────────────────────────────────────────────────────
# CONFIGURAÇÃO
# ─────────────────────────────────────────────────────────────

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

def _encontrar_dotenv(inicio: str, nome='.env', max_niveis: int = 6) -> str:
    """Sobe diretórios até encontrar .env (robusto após migração EAI_07 → EAI_09)."""
    pasta = inicio
    for _ in range(max_niveis):
        candidato = os.path.join(pasta, nome)
        if os.path.isfile(candidato):
            return candidato
        pasta = os.path.dirname(pasta)
    return ''

_dotenv_path = _encontrar_dotenv(BASE_DIR)
load_dotenv(_dotenv_path)

app = Flask(__name__)
app.secret_key = os.urandom(24)

LLM_MODEL = os.getenv('LLM_MODEL', 'deepseek-chat')

REG_DB = os.path.join(BASE_DIR, 'logs', 'requisicoes.db')

# ─────────────────────────────────────────────────────────────
# BANCO DE REGISTRO DE REQUISIÇÕES
# ─────────────────────────────────────────────────────────────

def init_registro_db():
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

def registrar_requisicao(sessao_id: str, pergunta: str, resultado: dict, duracao_ms: int):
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
# SESSÕES EM MEMÓRIA
# ─────────────────────────────────────────────────────────────

sessoes: dict[str, list] = {}

# ─────────────────────────────────────────────────────────────
# ROTAS
# ─────────────────────────────────────────────────────────────

@app.route('/')
def index():
    return render_template('index.html')


@app.route('/chat', methods=['POST'])
def chat():
    data = request.get_json()
    pergunta  = data.get('pergunta', '').strip()
    sessao_id = data.get('sessao_id', 'default')

    if not pergunta:
        return jsonify({'erro': 'Pergunta vazia'}), 400

    historico = sessoes.get(sessao_id, [])

    t0 = time.time()
    try:
        resultado = agente.responder(
            pergunta=pergunta,
            historico=historico,
        )
    except Exception as e:
        return jsonify({'erro': str(e)}), 500

    duracao_ms = int((time.time() - t0) * 1000)

    #historico.append({'role': 'user',      'content': pergunta})
    #historico.append({'role': 'assistant', 'content': resultado['texto']})
    #sessoes[sessao_id] = historico[-40:]

    sessoes[sessao_id] = resultado['historico'][-40:]

    registrar_requisicao(sessao_id, pergunta, resultado, duracao_ms)

    return jsonify({
        'texto':      resultado['texto'],
        'grafico':    resultado['grafico'],
        'excel':      os.path.basename(resultado['excel']) if resultado['excel'] else None,
        'iteracoes':  resultado['iteracoes'],
        'tools':      resultado['tools_usadas'],
        'duracao_ms': duracao_ms,
    })


@app.route('/limpar', methods=['POST'])
def limpar():
    data = request.get_json()
    sessao_id = data.get('sessao_id', 'default')
    sessoes.pop(sessao_id, None)
    return jsonify({'ok': True})


@app.route('/download/<nome_arquivo>')
def download(nome_arquivo):
    # Segurança: bloquear path traversal
    if '..' in nome_arquivo or '/' in nome_arquivo or '\\' in nome_arquivo:
        return jsonify({'erro': 'Nome de arquivo inválido'}), 400
    caminho = os.path.join(BASE_DIR, 'outputs', nome_arquivo)
    if os.path.exists(caminho):
        return send_file(caminho, as_attachment=True)
    return jsonify({'erro': 'Arquivo não encontrado'}), 404


@app.route('/historico')
def historico():
    with sqlite3.connect(REG_DB) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("""
            SELECT id, sessao_id, timestamp, pergunta, resposta,
                   tem_grafico, tem_excel, tools_usadas, iteracoes, duracao_ms
            FROM requisicoes ORDER BY id DESC LIMIT 50
        """).fetchall()
    return jsonify([dict(r) for r in rows])


@app.route('/status')
def status():
    try:
        with agente.get_connection() as conn:
            n = conn.execute('SELECT COUNT(*) FROM vendas').fetchone()[0]
        return jsonify({
            'ok': True, 'modelo': LLM_MODEL,
            'vendas': n, 'db_path': agente.DB_PATH,
        })
    except Exception as e:
        return jsonify({'ok': False, 'erro': str(e)}), 500


# ─────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────

if __name__ == '__main__':
    init_registro_db()
    print(f'📂 .env carregado de: {_dotenv_path or "NÃO ENCONTRADO"}')
    print(f'✅ Banco de dados : {agente.DB_PATH}')
    print(f'✅ Modelo LLM     : {LLM_MODEL}')
    print(f'✅ Registro req.  : {REG_DB}')
    print(f'🚀 Iniciando Flask em http://localhost:5000')
    app.run(debug=True, port=5000, use_reloader=False)