"""
agente.py — Núcleo do Agente de Vendas (EAI_09)

Refatorado para usar shared/:
  • shared/llm_factory.py  → filtro <ds_safety>
  • shared/tool_runner.py  → ReAct loop, parser DSML, aliases de parâmetros

Chamado por app.py (Flask) e api.py (FastAPI).
Retorna metadados (iteracoes, tools_usadas) e captura side-effects
(gráfico base64, Excel path) SEM mandar esses payloads ao LLM.
"""

import os
import sys
import sqlite3
import io
import base64
import logging

import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

# ─────────────────────────────────────────────────────────────
# SETUP — bootstrap canônico (segue o padrão de shared/bootstrap.py)
# ─────────────────────────────────────────────────────────────
#
# O while abaixo é necessário ANTES do `import shared.bootstrap` —
# é o padrão documentado no topo do próprio bootstrap.py.
# Depois dele, `bs.setup_from_file(__file__)` garante sys.path correto
# mesmo se o módulo for importado de um cwd arbitrário (Flask uvicorn
# com cwd diferente da raiz do projetão, por exemplo).

import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

_p = BASE_DIR
while _p != _p.parent and not (_p / 'shared').is_dir():
    _p = _p.parent
sys.path.insert(0, str(_p))

import shared.bootstrap as bs
RAIZ_PROJETAO = bs.setup_from_file(__file__)   # idempotente; fail-fast se shared/ ausente

from shared.llm_factory import _strip_safety
from shared.tool_runner_ext import executar_com_tools_detalhado
# ─────────────────────────────────────────────────────────────
# CONFIGURAÇÃO
# ─────────────────────────────────────────────────────────────

DB_PATH = str(BASE_DIR / 'data' / 'DBVendas.db')
LOG_DIR = str(BASE_DIR / 'logs')
os.makedirs(LOG_DIR, exist_ok=True)

req_logger = logging.getLogger('requisicoes')
req_logger.setLevel(logging.INFO)
if not req_logger.handlers:
    fh = logging.FileHandler(os.path.join(LOG_DIR, 'requisicoes.log'), encoding='utf-8')
    fh.setFormatter(logging.Formatter('%(asctime)s | %(message)s', datefmt='%Y-%m-%d %H:%M:%S'))
    req_logger.addHandler(fh)

# ─────────────────────────────────────────────────────────────
# CONEXÃO COM O BANCO
# ─────────────────────────────────────────────────────────────

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

# ─────────────────────────────────────────────────────────────
# SCHEMA DDL (para o system prompt) — igual ao anterior
# ─────────────────────────────────────────────────────────────

SCHEMA_DDL = """
-- BANCO: DBVendas.db (SQLite)
-- ATENÇÃO: datas em formato YYYY-MM-DD (texto)
-- Use strftime('%Y', Data_Venda) para filtrar por ano

CREATE TABLE vendas (
    ID_Pedido    INTEGER PRIMARY KEY,
    Data_Venda   TEXT,    -- YYYY-MM-DD
    Data_Entrega TEXT,
    ID_Cliente   INTEGER,
    ID_Canal     INTEGER
);
CREATE TABLE itens_vendas (
    ID_Pedido      INTEGER,
    ID_Produto     INTEGER,
    Qtde           INTEGER,
    Valor_Unitario REAL,
    Valor_Total    REAL
);
CREATE TABLE produtos (
    ID_Produto        INTEGER PRIMARY KEY,
    ID_Subcategoria   INTEGER,
    Descricao_Produto TEXT,
    ID_Marca          INTEGER,
    Preco_Unitario    REAL,
    Tributos          REAL,
    Custo             REAL
);
CREATE TABLE subcategorias (ID_Subcategoria INTEGER PRIMARY KEY, ID_Categoria INTEGER, Subcategoria TEXT);
CREATE TABLE categorias    (ID_Categoria INTEGER PRIMARY KEY, Categoria TEXT);
CREATE TABLE marcas        (ID_Marca INTEGER PRIMARY KEY, Marca TEXT);
CREATE TABLE canais        (ID_Canal INTEGER PRIMARY KEY, Descricao_Canal TEXT);
CREATE TABLE clientes (
    ID_Cliente INTEGER PRIMARY KEY, Nome TEXT, Email TEXT,
    Data_Nascimento TEXT, Estado_Civil TEXT, Genero TEXT,
    Educacao TEXT, ID_Cidade INTEGER
);
CREATE TABLE cidades (ID_Cidade INTEGER PRIMARY KEY, Cidade TEXT, UF TEXT);
CREATE TABLE calendario (
    Data TEXT PRIMARY KEY, Dia INTEGER, Num_Dia_semana INTEGER,
    Dia_da_Semana TEXT, Mes INTEGER, Mes_Ano TEXT, Nome_do_Mes TEXT,
    Trimestre INTEGER, Trimestre_Ano TEXT, Ano TEXT,
    Dia_Util TEXT, Feriado_Nacional TEXT,
    Dias_no_Mes INTEGER, Dia_Util_do_Mes INTEGER, Dias_Uteis_no_Mes INTEGER
);
CREATE TABLE previsao_demanda  (ID_Produto INTEGER, Ano INTEGER, Mes INTEGER, Previsao REAL);
CREATE TABLE backtest_multinivel (Nivel TEXT, Ano INTEGER, MAE REAL, "Erro_%" REAL, Qtd INTEGER, Data_Execucao TEXT);
CREATE TABLE modelo_escolhido (
    Nivel TEXT, Modelo TEXT, Vencedor INTEGER,
    MAE REAL, "Erro_%" REAL, RMSE REAL, R2 REAL,
    N_Treino INTEGER, N_Teste INTEGER, Data_Execucao TEXT
);
"""

# ─────────────────────────────────────────────────────────────
# SYSTEM PROMPT — versão consolidada (igual à da rodada anterior)
# ─────────────────────────────────────────────────────────────

SYSTEM_PROMPT = f"""
Você é um agente especialista em análise de dados de vendas do banco DBVendas.db (SQLite).
Responda sempre em português brasileiro.

## SUAS CAPACIDADES
1. `sql_query`     — consulta dados do banco e retorna tabela markdown
2. `gerar_grafico` — gera gráfico como imagem e retorna base64
3. `export_excel`  — exporta dados para arquivo .xlsx

## REGRAS GERAIS
- SEMPRE use uma ferramenta para perguntas sobre dados. Nunca invente números.
- Datas: formato YYYY-MM-DD. Use strftime('%Y', Data_Venda) = '2021' para filtrar ano.
- Joins: vendas ↔ itens_vendas via ID_Pedido; itens_vendas ↔ produtos via ID_Produto
- Previsão: tabela previsao_demanda (ID_Produto, Ano, Mes, Previsao)
- Qualidade modelos: backtest_multinivel (Nivel, Ano, MAE, "Erro_%")
- Modelo vencedor: modelo_escolhido (Nivel, Modelo, Vencedor=1)

## REGRA CRÍTICA — UMA ÚNICA QUERY COMPLETA
NUNCA faça queries exploratórias. Inclua TODOS os campos necessários na primeira query.
Após receber o resultado da primeira `sql_query`, RESPONDA DIRETAMENTE — não faça outra.

❌ ERRADO: 2 queries para a mesma pergunta
✅ CORRETO:
  SELECT p.Descricao_Produto,
         SUM(iv.Qtde)                  AS Total_Vendido,
         ROUND(SUM(iv.Valor_Total), 2) AS Receita_Total,
         COUNT(DISTINCT v.ID_Pedido)   AS Pedidos_Unicos
  FROM itens_vendas iv
  JOIN vendas   v ON iv.ID_Pedido  = v.ID_Pedido
  JOIN produtos p ON iv.ID_Produto = p.ID_Produto
  WHERE strftime('%Y', v.Data_Venda) = '2021'
  GROUP BY p.ID_Produto ORDER BY Total_Vendido DESC LIMIT 5;

## REGRA — PRESERVAÇÃO DE TABELAS MARKDOWN
`sql_query` retorna tabela em markdown com colunas alinhadas verticalmente
(`|` alinhados, separador `:---`). VOCÊ DEVE:
1. Preservar a tabela EXATAMENTE como recebeu — não modificar espaços
2. Apresentar a tabela, pular uma linha, e então adicionar os insights:

**Principais Insights:**
- Insight 1...
- Insight 2...

## REGRA — "MOSTRAR" vs "VISUALIZAR"
- "MOSTRAR", "LISTAR", "VER", "EXIBIR" → use APENAS `sql_query` + tabela markdown
- "VISUALIZAR", "VER GRÁFICO", "PLOTAR"   → use `gerar_grafico` + insights

EXEMPLOS:
❌ "Me mostre a previsão"      → NÃO use gerar_grafico
✅ "Me mostre a previsão"      → sql_query + tabela + insights
❌ "Faça um gráfico da previsão" → NÃO use só sql_query
✅ "Faça um gráfico da previsão" → gerar_grafico + insights

## REGRA — USO DE GRÁFICO
- Use `gerar_grafico` DIRETAMENTE — NÃO chame `sql_query` antes.
- Após o gráfico: obrigatório 3–5 insights (maior valor, menor valor, tendência,
  observação de negócio).

## REGRA — MÚLTIPLAS SÉRIES EM GRÁFICO
Para comparar grupos (ex: Internet vs Loja Física):
- Use `coluna_serie` para pivot automático
- Query com EXATAMENTE 3 colunas: (eixo_x, coluna_serie, valor)
- NÃO inclua colunas extras — causam sobreposição de escalas

✅ CORRETO:
  query="SELECT Mes, Descricao_Canal, SUM(Valor_Total) AS Receita FROM ..."
  coluna_serie="Descricao_Canal"

## REGRA — TIPOS DE GRÁFICO
Tipos disponíveis: 'bar', 'barh', 'line', 'area', 'pizza'.
NÃO use 'scatter', 'histogram' ou outros.
Se o usuário pedir tipo não listado, avise e sugira alternativa.

## REGRA — EXPORTAÇÃO PARA EXCEL
Quando o usuário pedir EXPORTAR, BAIXAR, SALVAR em Excel ou RELATÓRIO:
1. Chame `export_excel` com os parâmetros apropriados
2. NÃO mostre a query SQL — execute a exportação
3. Após a exportação, informe o usuário sobre o arquivo gerado
4. NUNCA invente queries sem executá-las

✅ "Exporte a previsão para Excel" → chama export_excel(...)
❌ "Exporte para Excel" → "Aqui está a query SQL..." ← NUNCA faça isso

## REGRA — INSIGHTS PRECISOS
Insights devem ser baseados NOS NÚMEROS REAIS que você recebeu da tool,
não em suposições ou generalizações.

## REGRA — NÃO INCLUIR SINTAXE DE IMAGEM MARKDOWN
NUNCA escreva `![...](...)` na resposta. O sistema renderiza o gráfico
automaticamente. Apenas diga "Aqui está o gráfico" e forneça os insights.

## SCHEMA DO BANCO
{SCHEMA_DDL}

## EXEMPLOS DE QUERIES
-- Top 5 produtos 2021:
SELECT p.Descricao_Produto, SUM(iv.Qtde) AS Total_Vendido,
       ROUND(SUM(iv.Valor_Total),2) AS Receita_Total,
       COUNT(DISTINCT v.ID_Pedido) AS Pedidos_Unicos
FROM itens_vendas iv
JOIN vendas v ON iv.ID_Pedido=v.ID_Pedido
JOIN produtos p ON iv.ID_Produto=p.ID_Produto
WHERE strftime('%Y',v.Data_Venda)='2021'
GROUP BY p.ID_Produto ORDER BY Total_Vendido DESC LIMIT 5;

-- Previsão de vendas (resumo + detalhe em UMA ÚNICA query):
SELECT p.Descricao_Produto, pd.Ano, pd.Mes,
       ROUND(pd.Previsao, 2)                    AS Previsao_Unidades,
       ROUND(pd.Previsao * p.Preco_Unitario, 2) AS Previsao_Receita,
       cat.Categoria
FROM previsao_demanda pd
JOIN produtos p        ON pd.ID_Produto     = p.ID_Produto
JOIN subcategorias sub ON p.ID_Subcategoria = sub.ID_Subcategoria
JOIN categorias cat    ON sub.ID_Categoria  = cat.ID_Categoria
ORDER BY pd.Ano, pd.Mes, Previsao_Receita DESC;

-- Erro % por nível:
SELECT Nivel, ROUND(AVG("Erro_%"),2) AS Erro_Medio,
       ROUND(AVG(MAE),2) AS MAE_Medio, COUNT(*) AS N_Backtests
FROM backtest_multinivel GROUP BY Nivel ORDER BY Erro_Medio;

-- Faturamento por categoria (para gráfico):
SELECT cat.Categoria, ROUND(SUM(iv.Valor_Total),2) AS Receita_Total
FROM itens_vendas iv
JOIN produtos p ON iv.ID_Produto=p.ID_Produto
JOIN subcategorias sub ON p.ID_Subcategoria=sub.ID_Subcategoria
JOIN categorias cat ON sub.ID_Categoria=cat.ID_Categoria
GROUP BY cat.ID_Categoria ORDER BY Receita_Total DESC;
"""

# ─────────────────────────────────────────────────────────────
# FERRAMENTAS — implementações (iguais às da rodada anterior)
# ─────────────────────────────────────────────────────────────

def sql_query(query: str) -> str:
    try:
        q = query.strip()
        if not q.upper().startswith('SELECT'):
            return 'ERRO: Apenas queries SELECT são permitidas.'
        with get_connection() as conn:
            df = pd.read_sql(q, conn)
        if df.empty:
            return 'A query não retornou resultados.'
        total = len(df)
        try:
            tabela = df.head(50).to_markdown(index=False)
        except ImportError:
            tabela = df.head(50).to_string(index=False)
        sufixo = f'\n\n[Mostrando 50 de {total} linhas]' if total > 50 else f'\n\n[{total} linha(s)]'
        return tabela + sufixo
    except Exception as e:
        return f'ERRO ao executar query: {e}\n\nQuery:\n{query}'


def _gerar_pizza(df, col_x, col_y, titulo, cores):
    if len(df) > 8:
        top = df.nlargest(7, col_y)
        outros_val = df.loc[~df.index.isin(top.index), col_y].sum()
        df = pd.concat([
            top,
            pd.DataFrame({col_x: ['Outros'], col_y: [outros_val]})
        ], ignore_index=True)

    cores_expand = (cores * (len(df) // len(cores) + 1))[:len(df)]

    fig, ax = plt.subplots(figsize=(9, 6))
    fig.patch.set_facecolor('#1a1f2e')
    ax.pie(
        df[col_y], labels=df[col_x], autopct='%1.1f%%',
        colors=cores_expand, startangle=90,
        textprops={'color': 'white', 'fontsize': 10},
    )
    ax.set_title(titulo or f'{col_y} por {col_x}',
                 fontsize=13, fontweight='bold', color='white', pad=12)
    ax.axis('equal')

    buf = io.BytesIO()
    plt.savefig(buf, format='png', dpi=130, bbox_inches='tight',
                facecolor=fig.get_facecolor())
    plt.close(fig)
    buf.seek(0)
    return f'__GRAFICO__data:image/png;base64,{base64.b64encode(buf.read()).decode("utf-8")}'


def gerar_grafico(query: str, tipo: str = 'bar', titulo: str = '',
                  eixo_x: str = '', eixo_y: str = '',
                  coluna_serie: str = '') -> str:
    try:
        q = query.strip()
        if not q.upper().startswith('SELECT'):
            return 'ERRO: Apenas queries SELECT são permitidas.'
        with get_connection() as conn:
            df = pd.read_sql(q, conn)
        if df.empty:
            return 'A query não retornou dados para plotar.'
        if len(df.columns) < 2:
            return 'ERRO: Query precisa de pelo menos 2 colunas.'

        col_x = df.columns[0]

        if coluna_serie and coluna_serie in df.columns:
            col_val = [c for c in df.columns if c not in [col_x, coluna_serie]][0]
            try:
                df = df.pivot(index=col_x, columns=coluna_serie, values=col_val).reset_index()
            except Exception as e:
                return (f'ERRO: pivot falhou ({e}). '
                        f'Verifique se cada combinação ({col_x}, {coluna_serie}) é única.')
            col_x = df.columns[0]
            col_y = df.columns[1:].tolist()
        else:
            numeric_cols = df.select_dtypes(include='number').columns.tolist()
            if not numeric_cols:
                return 'ERRO: Nenhuma coluna numérica encontrada.'
            col_y = [numeric_cols[0]]

        cores = ['#4f8ef7', '#f7824f', '#4ff79e', '#f74f9e', '#f7d44f']

        if tipo in ('pizza', 'pie'):
            return _gerar_pizza(df, col_x, col_y[0], titulo, cores)

        fig, ax = plt.subplots(figsize=(11, 4.5))
        fig.patch.set_facecolor('#1a1f2e')
        ax.set_facecolor('#1a1f2e')

        if tipo == 'line':
            for i, c in enumerate(col_y):
                ax.plot(df[col_x].astype(str), df[c], marker='o',
                        label=c, color=cores[i % len(cores)], linewidth=2.5)
            if len(col_y) > 1:
                ax.legend(facecolor='#252b3b', labelcolor='white')
        elif tipo == 'area':
            x_pos = range(len(df))
            for i, c in enumerate(col_y):
                ax.fill_between(x_pos, df[c], alpha=0.35, color=cores[i % len(cores)], label=c)
                ax.plot(x_pos, df[c], color=cores[i % len(cores)], linewidth=2)
            ax.set_xticks(x_pos)
            ax.set_xticklabels(df[col_x].astype(str), rotation=45, ha='right')
            if len(col_y) > 1:
                ax.legend(facecolor='#252b3b', labelcolor='white')
        elif tipo == 'barh':
            if len(col_y) == 1:
                ax.barh(df[col_x].astype(str), df[col_y[0]], color=cores[0])
            else:
                df.set_index(col_x)[col_y].plot(kind='barh', ax=ax, color=cores[:len(col_y)])
                ax.legend(facecolor='#252b3b', labelcolor='white')
        else:  # bar
            if len(col_y) == 1:
                ax.bar(df[col_x].astype(str), df[col_y[0]], color=cores[0])
            else:
                df.set_index(col_x)[col_y].plot(kind='bar', ax=ax, color=cores[:len(col_y)])
                ax.legend(facecolor='#252b3b', labelcolor='white')

        ax.set_title(titulo or f'{col_y[0]} por {col_x}',
                     fontsize=13, fontweight='bold', color='white', pad=12)
        ax.set_xlabel(eixo_x or col_x, fontsize=10, color='#aab4c8')
        ax.set_ylabel(eixo_y or col_y[0], fontsize=10, color='#aab4c8')
        ax.tick_params(colors='#aab4c8')
        for spine in ax.spines.values():
            spine.set_edgecolor('#2e3650')
        ax.grid(axis='y', color='#2e3650', linewidth=0.7, alpha=0.7)

        if tipo != 'area':
            plt.xticks(rotation=45, ha='right', color='#aab4c8')
        plt.tight_layout()

        buf = io.BytesIO()
        plt.savefig(buf, format='png', dpi=130, bbox_inches='tight',
                    facecolor=fig.get_facecolor())
        plt.close(fig)
        buf.seek(0)
        return f'__GRAFICO__data:image/png;base64,{base64.b64encode(buf.read()).decode("utf-8")}'

    except Exception as e:
        return f'ERRO ao gerar gráfico: {e}'


def export_excel(query: str, nome_arquivo: str = 'relatorio',
                 incluir_grafico: bool = True) -> str:
    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        from openpyxl.utils import get_column_letter
        from openpyxl.chart import BarChart, Reference

        q = query.strip()
        if not q.upper().startswith('SELECT'):
            return 'ERRO: Apenas queries SELECT são permitidas.'
        with get_connection() as conn:
            df = pd.read_sql(q, conn)
        if df.empty:
            return 'A query não retornou dados para exportar.'

        out_dir = os.path.join(BASE_DIR, 'outputs')
        os.makedirs(out_dir, exist_ok=True)
        nome_limpo = nome_arquivo.replace(' ', '_').replace('/', '-')
        caminho = os.path.join(out_dir, f'{nome_limpo}.xlsx')

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = 'Dados'

        header_fill = PatternFill('solid', fgColor='1F4E79')
        header_font = Font(bold=True, color='FFFFFF', size=11)
        center = Alignment(horizontal='center', vertical='center')
        thin = Side(style='thin', color='CCCCCC')
        border = Border(left=thin, right=thin, top=thin, bottom=thin)

        for col_idx, col_name in enumerate(df.columns, start=1):
            cell = ws.cell(row=1, column=col_idx, value=col_name)
            cell.fill, cell.font, cell.alignment, cell.border = (
                header_fill, header_font, center, border)

        alt_fill = PatternFill('solid', fgColor='DCE6F1')
        for row_idx, row in enumerate(df.itertuples(index=False), start=2):
            fill = alt_fill if row_idx % 2 == 0 else PatternFill()
            for col_idx, value in enumerate(row, start=1):
                cell = ws.cell(row=row_idx, column=col_idx, value=value)
                cell.fill = fill
                cell.border = border
                cell.alignment = Alignment(horizontal='center')

        for col_idx, col_name in enumerate(df.columns, start=1):
            max_len = max(len(str(col_name)),
                          df[col_name].astype(str).str.len().max())
            ws.column_dimensions[get_column_letter(col_idx)].width = min(max_len + 4, 40)

        if incluir_grafico and len(df) > 1:
            numeric_cols = df.select_dtypes(include='number').columns.tolist()
            if numeric_cols:
                ws_graf = wb.create_sheet('Gráfico')
                chart = BarChart()
                chart.type, chart.title = 'col', nome_arquivo
                chart.y_axis.title = numeric_cols[0]
                chart.x_axis.title = df.columns[0]
                chart.style, chart.width, chart.height = 10, 20, 12
                col_num = df.columns.get_loc(numeric_cols[0]) + 1
                chart.add_data(Reference(ws, min_col=col_num,
                                         min_row=1, max_row=len(df)+1),
                               titles_from_data=True)
                chart.set_categories(Reference(ws, min_col=1,
                                               min_row=2, max_row=len(df)+1))
                ws_graf.add_chart(chart, 'B2')

        wb.save(caminho)
        return f'__EXCEL__{caminho}||{len(df)} linhas exportadas para {nome_limpo}.xlsx'

    except ImportError:
        return 'ERRO: openpyxl não instalado. Execute: pip install openpyxl'
    except Exception as e:
        return f'ERRO ao exportar Excel: {e}'


# ─────────────────────────────────────────────────────────────
# SCHEMAS DAS FERRAMENTAS — iguais à rodada anterior
# ─────────────────────────────────────────────────────────────

TOOLS = [
    {
        'type': 'function',
        'function': {
            'name': 'sql_query',
            'description': (
                'Executa uma query SELECT no DBVendas.db e retorna resultado como tabela. '
                'Use para qualquer pergunta sobre dados de vendas, produtos, clientes, '
                'previsão de demanda e modelos de ML. Gere SQL válido para SQLite. '
                'IMPORTANTE: inclua TODOS os campos necessários em UMA ÚNICA query.'
            ),
            'parameters': {
                'type': 'object',
                'properties': {
                    'query': {'type': 'string',
                              'description': 'Query SELECT SQLite completa com todos os campos necessários.'}
                },
                'required': ['query']
            }
        }
    },
    {
        'type': 'function',
        'function': {
            'name': 'gerar_grafico',
            'description': (
                'Executa uma query SELECT e gera gráfico visual. '
                'Use DIRETAMENTE quando o usuário pedir gráfico — NÃO chame sql_query antes. '
                'A query deve ter SOMENTE as colunas necessárias para o gráfico. '
                'Para múltiplas séries, use coluna_serie com query de 3 colunas.'
            ),
            'parameters': {
                'type': 'object',
                'properties': {
                    'query':        {'type': 'string',
                                     'description': 'Query SELECT. Para série única: 2 colunas (X, valor). Para múltiplas séries: 3 colunas (X, coluna_serie, valor).'},
                    'tipo':         {'type': 'string',
                                     'description': "Tipo: 'bar', 'barh', 'line', 'area', 'pizza'. Padrão: 'bar'",
                                     'enum': ['bar', 'barh', 'line', 'area', 'pizza']},
                    'titulo':       {'type': 'string', 'description': 'Título do gráfico'},
                    'eixo_x':       {'type': 'string', 'description': 'Rótulo eixo X'},
                    'eixo_y':       {'type': 'string', 'description': 'Rótulo eixo Y'},
                    'coluna_serie': {'type': 'string',
                                     'description': 'Coluna de agrupamento para múltiplas séries (ex: Descricao_Canal). Query deve ter 3 colunas: (X, coluna_serie, valor).'}
                },
                'required': ['query']
            }
        }
    },
    {
        'type': 'function',
        'function': {
            'name': 'export_excel',
            'description': (
                'Exporta resultado de uma query SELECT para arquivo Excel formatado (.xlsx). '
                'Use quando o usuário pedir exportar, baixar, salvar em Excel ou gerar relatório.'
            ),
            'parameters': {
                'type': 'object',
                'properties': {
                    'query':           {'type': 'string',  'description': 'Query SELECT com os dados a exportar.'},
                    'nome_arquivo':    {'type': 'string',  'description': 'Nome do arquivo sem extensão.'},
                    'incluir_grafico': {'type': 'boolean', 'description': 'Adicionar aba com gráfico. Padrão: True'}
                },
                'required': ['query']
            }
        }
    }
]

# ─────────────────────────────────────────────────────────────
# LOOP ReAct — delega ao shared/tool_runner
# ─────────────────────────────────────────────────────────────

def responder(pergunta: str, historico: list, max_iter: int = 8) -> dict:
    """
    Processa uma pergunta usando shared.tool_runner.executar_com_tools_detalhado.

    Retorna dict:
      texto        : str (markdown final, já sem <ds_safety>)
      grafico      : data URI base64 (ou None)
      excel        : caminho absoluto do .xlsx gerado (ou None)
      iteracoes    : int
      tools_usadas : list[str]
      historico    : list (histórico interno completo — SEM system)
    """
    estado = {'grafico': None, 'excel': None}

    # Wrappers: capturam side-effects e devolvem string curta pro LLM
    def _wrap_sql(query):
        return sql_query(query)  # tabela markdown — vai pro LLM normalmente

    def _wrap_grafico(**kwargs):
        raw = gerar_grafico(**kwargs)
        if raw.startswith('__GRAFICO__'):
            estado['grafico'] = raw[len('__GRAFICO__'):]
            # Para o LLM gerar insights reais, devolvemos os dados plotados (amostra)
            try:
                with get_connection() as conn:
                    df = pd.read_sql(kwargs['query'], conn)
                amostra = df.head(10).to_markdown(index=False) if hasattr(df, 'to_markdown') else df.head(10).to_string(index=False)
                return f'Gráfico gerado com sucesso. Dados utilizados (amostra de até 10 linhas):\n{amostra}'
            except Exception:
                return 'Gráfico gerado com sucesso.'
        return raw

    def _wrap_excel(**kwargs):
        raw = export_excel(**kwargs)
        if raw.startswith('__EXCEL__'):
            partes = raw[len('__EXCEL__'):].split('||')
            estado['excel'] = partes[0]
            return partes[1] if len(partes) > 1 else 'Excel exportado com sucesso.'
        return raw

    funcoes_wrapped = {
        'sql_query':     _wrap_sql,
        'gerar_grafico': _wrap_grafico,
        'export_excel':  _wrap_excel,
    }

    r = executar_com_tools_detalhado(
        pergunta=pergunta,
        tools=TOOLS,
        funcoes=funcoes_wrapped,
        system=SYSTEM_PROMPT,
        verbose=False,
        max_iteracoes=max_iter,
        historico=historico,
        temperature=0,  # determinismo — evita queries exploratórias repetidas
    )

    texto_limpo = _strip_safety(r['texto'])

    req_logger.info(
        'PERGUNTA: %s | RESPOSTA: %s | ITER: %d | TOOLS: %s',
        pergunta[:120], texto_limpo[:120],
        r['iteracoes'],
        ', '.join(r['tools_usadas']) or 'nenhuma',
    )

    return {
        'texto':        texto_limpo,
        'grafico':      estado['grafico'],
        'excel':        estado['excel'],
        'iteracoes':    r['iteracoes'],
        'tools_usadas': r['tools_usadas'],
        'historico':    r['historico'],
    }
