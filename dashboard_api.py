from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
import sqlite3
import json
import hashlib
from datetime import datetime
import os
import subprocess
import sys
import re

app = Flask(__name__)
CORS(app)

# Configuração do banco de dados
DB_PATH = 'condominios.db'

def padronizar_endereco(endereco):
    """Padroniza endereços conforme especificações do usuário"""
    if not endereco:
        return endereco

    import re

    endereco = str(endereco).upper().strip()

    padrao_invertido = r'^(RUA|AV\.|AVENIDA|AL\.|ALAMEDA|PRAÇA|PRACA|TRAVESSA|LARGO|ESTRADA)\s+(\d+(?:/\d+)?)\s*-\s*(.+)$'
    match = re.match(padrao_invertido, endereco)
    if match:
        tipo_logradouro = match.group(1)
        numero = match.group(2)
        nome_rua = match.group(3).strip()
        nome_rua = re.sub(r'\s*-?\s*BLOC\s*-?\s*', ' ', nome_rua)
        nome_rua = re.sub(r'\s+', ' ', nome_rua).strip()
        endereco = f"{tipo_logradouro} {nome_rua} {numero}"

    endereco = re.sub(r'\bR\.\s*', 'RUA ', endereco)
    endereco = re.sub(r'\bR\b\s*', 'RUA ', endereco)
    endereco = re.sub(r'\bRUA\.\s*', 'RUA ', endereco)
    endereco = re.sub(r'\bAV\.\s*', 'AV. ', endereco)
    endereco = re.sub(r'\bAVENIDA\s*', 'AV. ', endereco)
    endereco = re.sub(r'\bAV\b\s*', 'AV. ', endereco)
    endereco = re.sub(r'\bAL\.\s*', 'AL. ', endereco)
    endereco = re.sub(r'\bALAMEDA\s*', 'AL. ', endereco)
    endereco = re.sub(r'\bPÇA\.\s*', 'PRAÇA ', endereco)
    endereco = re.sub(r'\bPRACA\s*', 'PRAÇA ', endereco)
    endereco = re.sub(r'\bPC\.\s*', 'PRAÇA ', endereco)
    endereco = re.sub(r'\bTRAV\.\s*', 'TRAVESSA ', endereco)
    endereco = re.sub(r'\bTV\.\s*', 'TRAVESSA ', endereco)
    endereco = re.sub(r'\bLG\.\s*', 'LARGO ', endereco)
    endereco = re.sub(r'\bESTR\.\s*', 'ESTRADA ', endereco)
    endereco = re.sub(r'\bEST\.\s*', 'ESTRADA ', endereco)
    endereco = re.sub(r',\s*(\d+)', r' \1', endereco)
    endereco = re.split(r'\s*–\s*', endereco)[0]
    endereco = re.split(r'\s*CEP:\s*', endereco)[0]
    endereco = re.split(r'\s*SÃO PAULO\s*', endereco)[0]
    endereco = endereco.rstrip(',').rstrip()

    parts = endereco.split(',')
    if len(parts) > 1:
        primeira_parte = parts[0].strip()
        if re.search(r'\d+', primeira_parte):
            segunda_parte = parts[1].strip()
            if not re.search(r'\d+', segunda_parte):
                endereco = primeira_parte

    bairros_para_remover = [
        'PINHEIROS', 'MOEMA', 'ITAIM BIBI', 'ITAIM', 'VILA OLIMPIA', 'VILA ANDRADE',
        'JARDIM EUROPA', 'JARDIM PAULISTA', 'VILA NOVA CONCEICAO', 'VILA NOVA CONCEIÇÃO',
        'ALTO DE PINHEIROS', 'CAMPO BELO', 'CERQUEIRA CÉSAR', 'CERQUEIRA CESAR',
        'JD DAS ACÁCIAS', 'JARDIM DAS ACÁCIAS', 'PARAISO', 'PARAÍSO',
        'VILA PROGREDIOR', 'VILA GUMERCINDO', 'VILA MARIANA', 'VILA EMA',
        'JARDIM PANORAMA', 'BARRA FUNDA', 'LIBERDADE', 'TATUAPÉ', 'TATUAPE',
        'MOOCA', 'SANTO AMARO', 'BROOKLIN', 'MORUMBI', 'REAL PARQUE'
    ]

    for bairro in bairros_para_remover:
        endereco = re.sub(f'\\s+{re.escape(bairro)}$', '', endereco)
        endereco = re.sub(f',\\s*{re.escape(bairro)}$', '', endereco)
        endereco = re.sub(f'(\\d+)\\s+{re.escape(bairro)}$', r'\\1', endereco)

    endereco = re.sub(r'RUA([A-ZÁÉÍÓÚÃÕÇ])', r'RUA \1', endereco)
    endereco = re.sub(r'AV\.([A-ZÁÉÍÓÚÃÕÇ])', r'AV. \1', endereco)
    endereco = re.sub(r'AV\.\s*\.', 'AV.', endereco)
    endereco = endereco.rstrip(',').rstrip()
    endereco = re.sub(r'\s+', ' ', endereco)
    return endereco.strip()

def limpar_dados_dashboard(valor, tipo_campo=None):
    """Limpa e padroniza dados para inserção no banco via dashboard"""
    if not valor or valor in ['NONE', 'None', 'null', '']:
        return None
    valor_limpo = str(valor).strip()
    if tipo_campo in ['nome', 'cidade', 'bairro', 'gerente', 'zelador', 'nome_sindico']:
        valor_limpo = valor_limpo.upper()
    if tipo_campo == 'endereco':
        valor_limpo = padronizar_endereco(valor_limpo)
    return valor_limpo

def gerar_codigo_gerente(nome_gerente):
    """Gera código simples para gerente (1, 2, 3, 4...)"""
    if not nome_gerente or not nome_gerente.strip():
        return None
    conn = get_db_connection()
    existing = conn.execute(
        'SELECT codigo_gerente FROM condominios WHERE gerente = ? AND codigo_gerente IS NOT NULL LIMIT 1',
        (nome_gerente,)
    ).fetchone()
    if existing:
        conn.close()
        return existing[0]
    max_codigo = conn.execute(
        'SELECT MAX(CAST(codigo_gerente AS INTEGER)) FROM condominios WHERE codigo_gerente IS NOT NULL AND CAST(codigo_gerente AS INTEGER) < 1000'
    ).fetchone()[0]
    conn.close()
    proximo_codigo = (max_codigo or 0) + 1
    return str(proximo_codigo)

def gerar_codigo_sindico(nome_sindico):
    """Gera código simples para síndico (1001, 1002, 1003...)"""
    if not nome_sindico or not nome_sindico.strip():
        return None
    conn = get_db_connection()
    existing = conn.execute(
        'SELECT codigo_sindico FROM condominios WHERE nome_sindico = ? AND codigo_sindico IS NOT NULL LIMIT 1',
        (nome_sindico,)
    ).fetchone()
    if existing:
        conn.close()
        return existing[0]
    max_codigo = conn.execute(
        'SELECT MAX(CAST(codigo_sindico AS INTEGER)) FROM condominios WHERE codigo_sindico IS NOT NULL AND CAST(codigo_sindico AS INTEGER) >= 1000'
    ).fetchone()[0]
    conn.close()
    if max_codigo is None:
        proximo_codigo = 1001
    else:
        proximo_codigo = max_codigo + 1
    return str(proximo_codigo)

def get_db_connection():
    """Conecta ao banco de dados SQLite"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def format_condominio_data(condominio_row):
    """Formata os dados do condomínio com ordem específica"""
    if not condominio_row:
        return None
    data = dict(condominio_row)
    formatted_data = {
        'nome': data.get('nome'),
        'codigo': data.get('codigo'),
        'cnpj': data.get('cnpj'),
        'cep': data.get('cep'),
        'endereco': data.get('endereco'),
        'bairro': data.get('bairro'),
        'cidade': data.get('cidade'),
        'uf': data.get('uf'),
        'gerente': data.get('gerente'),
        'codigo_gerente': data.get('codigo_gerente'),
        'custo_impressao': data.get('custo_impressao'),
        'contem_folha': data.get('contem_folha'),
        'ccm': data.get('ccm'),
        'codigo_concessionaria': data.get('codigo_concessionaria'),
        'data_inicio_adm': data.get('data_inicio_adm'),
        'nome_sindico': data.get('nome_sindico'),
        'codigo_sindico': data.get('codigo_sindico'),
        'email_sindico': data.get('email_sindico'),
        'telefone_sindico': data.get('telefone_sindico'),
        'unidades': data.get('unidades'),
        'zelador': data.get('zelador'),
        'tel_zelador': data.get('tel_zelador'),
        'cel_zelador': data.get('cel_zelador'),
        'email_zelador': data.get('email_zelador'),
        'data_ultima_edicao_manual': data.get('data_ultima_edicao_manual'),
        'data_ultima_sync_api': data.get('data_ultima_sync_api'),
        'campos_editados_manualmente': data.get('campos_editados_manualmente')
    }
    return formatted_data

def detectar_campos_alterados(dados_novos, dados_atuais):
    """Detecta quais campos foram alterados na edição"""
    campos_alterados = []
    campos_monitoriados = [
        'nome', 'cnpj', 'cep', 'endereco', 'bairro', 'cidade', 'uf',
        'gerente', 'custo_impressao', 'contem_folha', 'ccm', 'codigo_concessionaria', 'data_inicio_adm',
        'nome_sindico', 'email_sindico', 'telefone_sindico',
        'unidades', 'zelador', 'tel_zelador', 'cel_zelador', 'email_zelador'
    ]
    for campo in campos_monitoriados:
        valor_novo = dados_novos.get(campo, '')
        valor_atual = dados_atuais.get(campo, '')
        if valor_novo is None:
            valor_novo = ''
        if valor_atual is None:
            valor_atual = ''
        valor_novo = str(valor_novo)
        valor_atual = str(valor_atual)
        if valor_novo != valor_atual:
            campos_alterados.append(campo)
    return campos_alterados

def registrar_edicao_manual(conn, codigo, campos_alterados):
    """Registra que uma edição manual foi feita"""
    if not campos_alterados:
        return
    agora = datetime.now().isoformat()
    campos_json = json.dumps(campos_alterados)
    conn.execute('''
        UPDATE condominios SET
            data_ultima_edicao_manual = ?,
            campos_editados_manualmente = ?
        WHERE codigo = ?
    ''', (agora, campos_json, codigo))

def init_db():
    """Inicializa o banco de dados se não existir"""
    if not os.path.exists(DB_PATH):
        conn = get_db_connection()
        conn.execute('''
            CREATE TABLE condominios (
                codigo INTEGER PRIMARY KEY,
                nome TEXT NOT NULL,
                cnpj TEXT,
                cep TEXT,
                endereco TEXT,
                numero TEXT,
                bairro TEXT,
                cidade TEXT,
                uf TEXT,
                gerente TEXT,
                custo_impressao REAL,
                contem_folha INTEGER,
                ccm TEXT,
                codigo_concessionaria TEXT,
                data_inicio_adm TEXT
            )
        ''')
        conn.commit()
        conn.close()
    else:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("PRAGMA table_info(condominios)")
        columns = [column[1] for column in cursor.fetchall()]
        if 'data_inicio_adm' not in columns:
            cursor.execute("ALTER TABLE condominios ADD COLUMN data_inicio_adm TEXT")
            conn.commit()
        if 'data_ultima_edicao_manual' not in columns:
            cursor.execute("ALTER TABLE condominios ADD COLUMN data_ultima_edicao_manual DATETIME")
            cursor.execute("ALTER TABLE condominios ADD COLUMN data_ultima_sync_api DATETIME")
            cursor.execute("ALTER TABLE condominios ADD COLUMN campos_editados_manualmente TEXT")
            conn.commit()
        conn.close()

@app.route('/')
def index():
    """Serve a página principal do sistema"""
    return send_from_directory('.', 'dashboard.html')

@app.route('/<path:filename>')
def serve_static(filename):
    """Serve arquivos estáticos"""
    return send_from_directory('.', filename)

# API ROUTES

@app.route('/api/condominios', methods=['GET'])
def get_condominios():
    """Lista todos os condomínios ou busca por filtros"""
    try:
        conn = get_db_connection()
        search = request.args.get('search', '')
        cidade = request.args.get('cidade', '')
        gerente = request.args.get('gerente', '')
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', 10))
        query = "SELECT * FROM condominios WHERE 1=1"
        params = []
        if search:
            query += " AND (codigo LIKE ? OR nome LIKE ? OR cnpj LIKE ? OR endereco LIKE ?)"
            search_param = f"%{search}%"
            params.extend([search_param, search_param, search_param, search_param])
        if cidade:
            query += " AND cidade LIKE ?"
            params.append(f"%{cidade}%")
        if gerente:
            query += " AND gerente LIKE ?"
            params.append(f"%{gerente}%")
        count_query = query.replace("SELECT *", "SELECT COUNT(*)")
        total = conn.execute(count_query, params).fetchone()[0]
        offset = (page - 1) * per_page
        query += f" ORDER BY codigo ASC LIMIT {per_page} OFFSET {offset}"
        condominios = conn.execute(query, params).fetchall()
        conn.close()
        result = []
        for condominio in condominios:
            result.append(format_condominio_data(condominio))
        return jsonify({
            'condominios': result,
            'total': total,
            'page': page,
            'per_page': per_page,
            'total_pages': (total + per_page - 1) // per_page
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/condominios/<int:codigo>', methods=['GET'])
def get_condominio(codigo):
    """Busca um condomínio específico pelo código"""
    try:
        conn = get_db_connection()
        condominio = conn.execute(
            'SELECT * FROM condominios WHERE codigo = ?', (codigo,)
        ).fetchone()
        conn.close()
        if condominio:
            return jsonify(format_condominio_data(condominio))
        else:
            return jsonify({'error': 'Condomínio não encontrado'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/condominios', methods=['POST'])
def create_condominio():
    """Cria um novo condomínio"""
    try:
        data = request.json
        if not data.get('nome'):
            return jsonify({'error': 'Nome é obrigatório'}), 400
        conn = get_db_connection()
        custo_impressao = data.get('custo_impressao', 0.0)
        if custo_impressao == '' or custo_impressao is None:
            custo_impressao = 0.0
        else:
            try:
                custo_impressao = float(custo_impressao)
            except (ValueError, TypeError):
                custo_impressao = 0.0
        contem_folha = data.get('contem_folha', 0)
        if contem_folha == '' or contem_folha is None:
            contem_folha = 0
        else:
            try:
                contem_folha = int(contem_folha)
            except (ValueError, TypeError):
                contem_folha = 0
        codigo_gerente = data.get('codigo_gerente') or gerar_codigo_gerente(data.get('gerente'))
        codigo_sindico = data.get('codigo_sindico') or gerar_codigo_sindico(data.get('nome_sindico'))
        unidades = data.get('unidades')
        if unidades == '' or unidades is None:
            unidades = None
        else:
            try:
                unidades = int(unidades)
            except (ValueError, TypeError):
                unidades = None
        nome_padronizado = limpar_dados_dashboard(data.get('nome'), 'nome')
        endereco_padronizado = limpar_dados_dashboard(data.get('endereco', ''), 'endereco')
        bairro_padronizado = limpar_dados_dashboard(data.get('bairro', ''), 'bairro')
        cidade_padronizada = limpar_dados_dashboard(data.get('cidade', ''), 'cidade')
        gerente_padronizado = limpar_dados_dashboard(data.get('gerente', ''), 'gerente')
        nome_sindico_padronizado = limpar_dados_dashboard(data.get('nome_sindico', ''), 'nome_sindico')
        zelador_padronizado = limpar_dados_dashboard(data.get('zelador', ''), 'zelador')
        cursor = conn.execute('''
            INSERT INTO condominios (
                nome, cnpj, cep, endereco, bairro, cidade, uf,
                gerente, codigo_gerente, custo_impressao, contem_folha, ccm, codigo_concessionaria, data_inicio_adm,
                nome_sindico, codigo_sindico, email_sindico, telefone_sindico,
                unidades, zelador, tel_zelador, cel_zelador, email_zelador
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            nome_padronizado,
            data.get('cnpj', ''),
            data.get('cep', ''),
            endereco_padronizado,
            bairro_padronizado,
            cidade_padronizada,
            data.get('uf', '').upper() if data.get('uf') else '',
            gerente_padronizado,
            codigo_gerente,
            custo_impressao,
            contem_folha,
            data.get('ccm', ''),
            data.get('codigo_concessionaria', ''),
            data.get('data_inicio_adm', ''),
            nome_sindico_padronizado,
            codigo_sindico,
            data.get('email_sindico', ''),
            data.get('telefone_sindico', ''),
            unidades,
            zelador_padronizado,
            data.get('tel_zelador', ''),
            data.get('cel_zelador', ''),
            data.get('email_zelador', '')
        ))
        codigo = cursor.lastrowid
        conn.commit()
        conn.close()
        return jsonify({'message': 'Condomínio criado com sucesso', 'codigo': codigo}), 201
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/condominios/<int:codigo>', methods=['PUT'])
def update_condominio(codigo):
    """Atualiza um condomínio existente"""
    try:
        data = request.json
        if not data.get('nome'):
            return jsonify({'error': 'Nome é obrigatório'}), 400
        conn = get_db_connection()
        existing = conn.execute(
            'SELECT * FROM condominios WHERE codigo = ?', (codigo,)
        ).fetchone()
        if not existing:
            conn.close()
            return jsonify({'error': 'Condomínio não encontrado'}), 404
        dados_atuais = format_condominio_data(existing)
        custo_impressao = data.get('custo_impressao', 0.0)
        if custo_impressao == '' or custo_impressao is None:
            custo_impressao = 0.0
        else:
            try:
                custo_impressao = float(custo_impressao)
            except (ValueError, TypeError):
                custo_impressao = 0.0
        contem_folha = data.get('contem_folha', 0)
        if contem_folha == '' or contem_folha is None:
            contem_folha = 0
        else:
            try:
                contem_folha = int(contem_folha)
            except (ValueError, TypeError):
                contem_folha = 0
        codigo_gerente = data.get('codigo_gerente') or gerar_codigo_gerente(data.get('gerente'))
        codigo_sindico = data.get('codigo_sindico') or gerar_codigo_sindico(data.get('nome_sindico'))
        unidades = data.get('unidades')
        if unidades == '' or unidades is None:
            unidades = None
        else:
            try:
                unidades = int(unidades)
            except (ValueError, TypeError):
                unidades = None
        dados_novos = {
            'nome': data.get('nome'),
            'cnpj': data.get('cnpj', ''),
            'cep': data.get('cep', ''),
            'endereco': data.get('endereco', ''),
            'bairro': data.get('bairro', ''),
            'cidade': data.get('cidade', ''),
            'uf': data.get('uf', ''),
            'gerente': data.get('gerente', ''),
            'custo_impressao': custo_impressao,
            'contem_folha': contem_folha,
            'ccm': data.get('ccm', ''),
            'codigo_concessionaria': data.get('codigo_concessionaria', ''),
            'data_inicio_adm': data.get('data_inicio_adm', ''),
            'nome_sindico': data.get('nome_sindico', ''),
            'email_sindico': data.get('email_sindico', ''),
            'telefone_sindico': data.get('telefone_sindico', ''),
            'unidades': unidades,
            'zelador': data.get('zelador', ''),
            'tel_zelador': data.get('tel_zelador', ''),
            'cel_zelador': data.get('cel_zelador', ''),
            'email_zelador': data.get('email_zelador', '')
        }
        campos_alterados = detectar_campos_alterados(dados_novos, dados_atuais)
        nome_padronizado = limpar_dados_dashboard(data.get('nome'), 'nome')
        endereco_padronizado = limpar_dados_dashboard(data.get('endereco', ''), 'endereco')
        bairro_padronizado = limpar_dados_dashboard(data.get('bairro', ''), 'bairro')
        cidade_padronizada = limpar_dados_dashboard(data.get('cidade', ''), 'cidade')
        gerente_padronizado = limpar_dados_dashboard(data.get('gerente', ''), 'gerente')
        nome_sindico_padronizado = limpar_dados_dashboard(data.get('nome_sindico', ''), 'nome_sindico')
        zelador_padronizado = limpar_dados_dashboard(data.get('zelador', ''), 'zelador')
        conn.execute('''
            UPDATE condominios SET
                nome = ?, cnpj = ?, cep = ?, endereco = ?,
                bairro = ?, cidade = ?, uf = ?, gerente = ?, codigo_gerente = ?,
                custo_impressao = ?, contem_folha = ?, ccm = ?, codigo_concessionaria = ?, data_inicio_adm = ?,
                nome_sindico = ?, codigo_sindico = ?, email_sindico = ?, telefone_sindico = ?,
                unidades = ?, zelador = ?, tel_zelador = ?, cel_zelador = ?, email_zelador = ?
            WHERE codigo = ?
        ''', (
            nome_padronizado,
            data.get('cnpj', ''),
            data.get('cep', ''),
            endereco_padronizado,
            bairro_padronizado,
            cidade_padronizada,
            data.get('uf', '').upper() if data.get('uf') else '',
            gerente_padronizado,
            codigo_gerente,
            custo_impressao,
            contem_folha,
            data.get('ccm', ''),
            data.get('codigo_concessionaria', ''),
            data.get('data_inicio_adm', ''),
            nome_sindico_padronizado,
            codigo_sindico,
            data.get('email_sindico', ''),
            data.get('telefone_sindico', ''),
            unidades,
            zelador_padronizado,
            data.get('tel_zelador', ''),
            data.get('cel_zelador', ''),
            data.get('email_zelador', ''),
            codigo
        ))
        if campos_alterados:
            registrar_edicao_manual(conn, codigo, campos_alterados)
        conn.commit()
        conn.close()
        return jsonify({'message': 'Condomínio atualizado com sucesso'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/condominios/<int:codigo>', methods=['DELETE'])
def delete_condominio(codigo):
    """Remove um condomínio"""
    try:
        conn = get_db_connection()
        existing = conn.execute(
            'SELECT codigo FROM condominios WHERE codigo = ?', (codigo,)
        ).fetchone()
        if not existing:
            conn.close()
            return jsonify({'error': 'Condomínio não encontrado'}), 404
        conn.execute('DELETE FROM condominios WHERE codigo = ?', (codigo,))
        conn.commit()
        conn.close()
        return jsonify({'message': 'Condomínio removido com sucesso'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/stats', methods=['GET'])
def get_stats():
    """Retorna estatísticas gerais dos condomínios"""
    try:
        conn = get_db_connection()
        total = conn.execute('SELECT COUNT(*) FROM condominios').fetchone()[0]
        cidades = conn.execute('''
            SELECT cidade, COUNT(*) as count
            FROM condominios
            WHERE cidade IS NOT NULL AND cidade != ''
            GROUP BY cidade
            ORDER BY count DESC
            LIMIT 5
        ''').fetchall()
        gerentes = conn.execute('''
            SELECT gerente, COUNT(*) as count
            FROM condominios
            WHERE gerente IS NOT NULL AND gerente != ''
            GROUP BY gerente
            ORDER BY count DESC
            LIMIT 5
        ''').fetchall()
        conn.close()
        return jsonify({
            'total_condominios': total,
            'cidades_top': [{'cidade': row[0], 'count': row[1]} for row in cidades],
            'gerentes_top': [{'gerente': row[0], 'count': row[1]} for row in gerentes]
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ========== ROTAS SIMPLIFICADAS PARA POSTMAN ==========

@app.route('/consultatodos', methods=['GET'])
def consulta_todos():
    """Consulta todos os condomínios - Rota simplificada para Postman"""
    try:
        conn = get_db_connection()
        condominios = conn.execute('SELECT * FROM condominios ORDER BY codigo ASC').fetchall()
        conn.close()
        result = []
        for condominio in condominios:
            result.append(format_condominio_data(condominio))
        return jsonify({
            'success': True,
            'message': f'{len(result)} condomínios encontrados',
            'total': len(result),
            'condominios': result
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/consulta/<int:codigo>', methods=['GET'])
def consulta_codigo(codigo):
    """Consulta condomínio específico por código"""
    try:
        conn = get_db_connection()
        condominio = conn.execute(
            'SELECT * FROM condominios WHERE codigo = ?', (codigo,)
        ).fetchone()
        conn.close()
        if condominio:
            return jsonify({
                'success': True,
                'message': 'Condomínio encontrado',
                'condominio': format_condominio_data(condominio)
            })
        else:
            return jsonify({'success': False, 'message': 'Condomínio não encontrado'}), 404
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/incluir', methods=['POST'])
def incluir_condominio():
    """Adiciona um novo condomínio"""
    try:
        data = request.json
        if not data or not data.get('nome'):
            return jsonify({'success': False, 'error': 'Nome é obrigatório'}), 400
        conn = get_db_connection()
        custo_impressao = data.get('custo_impressao', 0.0)
        if custo_impressao == '' or custo_impressao is None:
            custo_impressao = 0.0
        else:
            try:
                custo_impressao = float(custo_impressao)
            except (ValueError, TypeError):
                custo_impressao = 0.0
        contem_folha = data.get('contem_folha', 0)
        if contem_folha == '' or contem_folha is None:
            contem_folha = 0
        else:
            try:
                contem_folha = int(contem_folha)
            except (ValueError, TypeError):
                contem_folha = 0
        cursor = conn.execute('''
            INSERT INTO condominios (
                nome, cnpj, cep, endereco, bairro, cidade, uf,
                gerente, custo_impressao, contem_folha, ccm, codigo_concessionaria, data_inicio_adm
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            data.get('nome'),
            data.get('cnpj', ''),
            data.get('cep', ''),
            data.get('endereco', ''),
            data.get('bairro', ''),
            data.get('cidade', ''),
            data.get('uf', ''),
            data.get('gerente', ''),
            custo_impressao,
            contem_folha,
            data.get('ccm', ''),
            data.get('codigo_concessionaria', ''),
            data.get('data_inicio_adm', '')
        ))
        codigo = cursor.lastrowid
        conn.commit()
        conn.close()
        return jsonify({'success': True, 'message': 'Condomínio criado com sucesso', 'codigo': codigo}), 201
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/editar/<int:codigo>', methods=['PUT', 'POST'])
def editar_condominio(codigo):
    """Edita um condomínio específico"""
    try:
        data = request.json
        if not data or not data.get('nome'):
            return jsonify({'success': False, 'error': 'Nome é obrigatório'}), 400
        conn = get_db_connection()
        existing = conn.execute(
            'SELECT codigo FROM condominios WHERE codigo = ?', (codigo,)
        ).fetchone()
        if not existing:
            conn.close()
            return jsonify({'success': False, 'error': 'Condomínio não encontrado'}), 404
        custo_impressao = data.get('custo_impressao', 0.0)
        if custo_impressao == '' or custo_impressao is None:
            custo_impressao = 0.0
        else:
            try:
                custo_impressao = float(custo_impressao)
            except (ValueError, TypeError):
                custo_impressao = 0.0
        contem_folha = data.get('contem_folha', 0)
        if contem_folha == '' or contem_folha is None:
            contem_folha = 0
        else:
            try:
                contem_folha = int(contem_folha)
            except (ValueError, TypeError):
                contem_folha = 0
        conn.execute('''
            UPDATE condominios SET
                nome = ?, cnpj = ?, cep = ?, endereco = ?,
                bairro = ?, cidade = ?, uf = ?, gerente = ?,
                custo_impressao = ?, contem_folha = ?, ccm = ?, codigo_concessionaria = ?, data_inicio_adm = ?
            WHERE codigo = ?
        ''', (
            data.get('nome'),
            data.get('cnpj', ''),
            data.get('cep', ''),
            data.get('endereco', ''),
            data.get('bairro', ''),
            data.get('cidade', ''),
            data.get('uf', ''),
            data.get('gerente', ''),
            custo_impressao,
            contem_folha,
            data.get('ccm', ''),
            data.get('codigo_concessionaria', ''),
            data.get('data_inicio_adm', ''),
            codigo
        ))
        conn.commit()
        conn.close()
        return jsonify({'success': True, 'message': 'Condomínio atualizado com sucesso', 'codigo': codigo})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/delete/<int:codigo>', methods=['DELETE', 'POST'])
def deletar_condominio(codigo):
    """Remove um condomínio específico"""
    try:
        conn = get_db_connection()
        existing = conn.execute(
            'SELECT codigo, nome FROM condominios WHERE codigo = ?', (codigo,)
        ).fetchone()
        if not existing:
            conn.close()
            return jsonify({'success': False, 'error': 'Condomínio não encontrado'}), 404
        nome_condominio = existing[1]
        conn.execute('DELETE FROM condominios WHERE codigo = ?', (codigo,))
        conn.commit()
        conn.close()
        return jsonify({
            'success': True,
            'message': f'Condomínio "{nome_condominio}" (código {codigo}) removido com sucesso',
            'codigo_removido': codigo
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

# ========== ROTAS DE GERENCIAMENTO DE GERENTES ==========

@app.route('/api/gerentes', methods=['GET'])
def get_gerentes():
    """Lista todos os gerentes únicos com contagem de condomínios"""
    try:
        conn = get_db_connection()
        gerentes = conn.execute('''
            SELECT DISTINCT gerente, codigo_gerente, COUNT(*) as total
            FROM condominios
            WHERE gerente != ""
            GROUP BY gerente, codigo_gerente
            ORDER BY gerente
        ''').fetchall()
        conn.close()
        result = []
        for gerente in gerentes:
            result.append({
                'nome': gerente['gerente'],
                'codigo': gerente['codigo_gerente'],
                'total_condominios': gerente['total']
            })
        return jsonify({'success': True, 'gerentes': result, 'total_gerentes': len(result)})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/sindicos', methods=['GET'])
def get_sindicos():
    """Lista todos os síndicos únicos com contagem de condomínios"""
    try:
        conn = get_db_connection()
        sindicos = conn.execute('''
            SELECT DISTINCT nome_sindico, codigo_sindico, COUNT(*) as total
            FROM condominios
            WHERE nome_sindico != "" AND nome_sindico IS NOT NULL
            GROUP BY nome_sindico, codigo_sindico
            ORDER BY nome_sindico
        ''').fetchall()
        conn.close()
        result = []
        for sindico in sindicos:
            result.append({
                'nome': sindico['nome_sindico'],
                'codigo': sindico['codigo_sindico'],
                'total_condominios': sindico['total']
            })
        return jsonify({'success': True, 'sindicos': result, 'total_sindicos': len(result)})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/modificar-gerente', methods=['POST'])
def modificar_gerente():
    """Modifica o nome de um gerente em todos os condomínios (operação em massa)"""
    try:
        data = request.json
        if not data or not data.get('gerente_antigo') or not data.get('gerente_novo'):
            return jsonify({'error': 'Gerente antigo e novo são obrigatórios'}), 400
        gerente_antigo = data.get('gerente_antigo').strip()
        gerente_novo = data.get('gerente_novo').strip()
        if gerente_antigo == gerente_novo:
            return jsonify({'error': 'Gerente antigo e novo devem ser diferentes'}), 400
        conn = get_db_connection()
        count_result = conn.execute(
            'SELECT COUNT(*) FROM condominios WHERE gerente = ?', (gerente_antigo,)
        ).fetchone()
        if count_result[0] == 0:
            conn.close()
            return jsonify({'error': 'Nenhum condomínio encontrado com esse gerente'}), 404
        novo_codigo_gerente = gerar_codigo_gerente(gerente_novo)
        condominios_afetados = conn.execute(
            'SELECT codigo FROM condominios WHERE gerente = ?', (gerente_antigo,)
        ).fetchall()
        cursor = conn.execute(
            'UPDATE condominios SET gerente = ?, codigo_gerente = ? WHERE gerente = ?',
            (gerente_novo, novo_codigo_gerente, gerente_antigo)
        )
        registros_afetados = cursor.rowcount
        for condominio_row in condominios_afetados:
            codigo = condominio_row[0]
            registrar_edicao_manual(conn, codigo, ['gerente', 'codigo_gerente'])
        conn.commit()
        conn.close()
        return jsonify({
            'message': f'Gerente atualizado com sucesso em {registros_afetados} condomínio(s)',
            'gerente_antigo': gerente_antigo,
            'gerente_novo': gerente_novo,
            'novo_codigo_gerente': novo_codigo_gerente,
            'registros_afetados': registros_afetados
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ========== ROTAS DE BUSCA POR CÓDIGOS ==========

@app.route('/api/buscar-por-codigo-gerente/<codigo>', methods=['GET'])
def buscar_por_codigo_gerente(codigo):
    """Busca condomínios por código do gerente"""
    try:
        conn = get_db_connection()
        condominios = conn.execute(
            'SELECT * FROM condominios WHERE codigo_gerente = ?', (codigo,)
        ).fetchall()
        conn.close()
        result = []
        for condominio in condominios:
            result.append(format_condominio_data(condominio))
        return jsonify({'condominios': result, 'total': len(result), 'codigo_gerente': codigo})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/buscar-por-codigo-sindico/<codigo>', methods=['GET'])
def buscar_por_codigo_sindico(codigo):
    """Busca condomínios por código do síndico"""
    try:
        conn = get_db_connection()
        condominios = conn.execute(
            'SELECT * FROM condominios WHERE codigo_sindico = ?', (codigo,)
        ).fetchall()
        conn.close()
        result = []
        for condominio in condominios:
            result.append(format_condominio_data(condominio))
        return jsonify({'condominios': result, 'total': len(result), 'codigo_sindico': codigo})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/codigos-gerentes', methods=['GET'])
def get_codigos_gerentes():
    """Lista todos os códigos de gerentes únicos"""
    try:
        conn = get_db_connection()
        codigos = conn.execute('''
            SELECT DISTINCT gerente, codigo_gerente
            FROM condominios
            WHERE gerente IS NOT NULL AND gerente != '' AND codigo_gerente IS NOT NULL
            ORDER BY gerente
        ''').fetchall()
        conn.close()
        result = []
        for row in codigos:
            result.append({'nome': row['gerente'], 'codigo': row['codigo_gerente']})
        return jsonify({'gerentes': result, 'total': len(result)})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/codigos-sindicos', methods=['GET'])
def get_codigos_sindicos():
    """Lista todos os códigos de síndicos únicos"""
    try:
        conn = get_db_connection()
        codigos = conn.execute('''
            SELECT DISTINCT nome_sindico, codigo_sindico
            FROM condominios
            WHERE nome_sindico IS NOT NULL AND nome_sindico != '' AND codigo_sindico IS NOT NULL
            ORDER BY nome_sindico
        ''').fetchall()
        conn.close()
        result = []
        for row in codigos:
            result.append({'nome': row['nome_sindico'], 'codigo': row['codigo_sindico']})
        return jsonify({'sindicos': result, 'total': len(result)})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/sistema-codigos', methods=['GET'])
def get_sistema_codigos():
    """Explica o sistema de códigos usado na API"""
    return jsonify({
        'sistema_codigos': {
            'titulo': 'Sistema de Códigos Diferenciados',
            'descricao': 'Para evitar confusão, gerentes e síndicos usam faixas de códigos diferentes',
            'gerentes': {'faixa': '1 a 999', 'exemplo': [1, 2, 3, 4, 5], 'descricao': 'Códigos simples sequenciais'},
            'sindicos': {'faixa': '1000+', 'exemplo': [1001, 1002, 1003, 1004, 1005], 'descricao': 'Códigos começam sempre de 1001'},
            'identificacao': {'gerente': 'Se código < 1000 → É um gerente', 'sindico': 'Se código >= 1000 → É um síndico'},
            'consistencia': 'Mesmo nome sempre terá o mesmo código'
        }
    })

# ========== ROTA DE INFORMAÇÕES DA API ==========

@app.route('/endpoints', methods=['GET'])
def listar_endpoints():
    """Lista todos os endpoints disponíveis na API"""
    endpoints = {
        'api_info': {
            'name': 'API de Condomínios - Sistema de Gestão',
            'version': '1.0',
            'description': 'API para gerenciamento de condomínios com integração de concessionária'
        },
        'codigo_system': {
            'description': 'Sistema de códigos diferenciados',
            'gerentes': 'Códigos 1-999 (ex: 1, 2, 3...)',
            'sindicos': 'Códigos 1000+ (ex: 1001, 1002, 1003...)',
            'note': 'Diferenciação clara para evitar confusão entre gerentes e síndicos'
        },
        'endpoints': {
            'consultas': {
                'GET /consultatodos': 'Lista todos os condomínios',
                'GET /consulta/{codigo}': 'Consulta condomínio específico por código'
            },
            'crud': {
                'POST /incluir': 'Adiciona novo condomínio',
                'PUT /editar/{codigo}': 'Edita condomínio específico',
                'DELETE /delete/{codigo}': 'Remove condomínio específico'
            },
            'api_restful': {
                'GET /api/condominios': 'Lista condomínios com paginação e filtros',
                'GET /api/condominios/{codigo}': 'Busca condomínio específico',
                'POST /api/condominios': 'Cria novo condomínio',
                'PUT /api/condominios/{codigo}': 'Atualiza condomínio',
                'DELETE /api/condominios/{codigo}': 'Remove condomínio',
                'GET /api/stats': 'Estatísticas gerais'
            },
            'concessionaria': {
                'GET /api/concessionaria/dados': 'Lista dados da concessionária com filtros opcionais',
                'GET /api/concessionaria/condominio/{codigo}': 'Dados da concessionária de condomínio específico',
                'GET /api/concessionaria/stats': 'Estatísticas dos dados da concessionária',
                'POST /api/concessionaria/sincronizar': 'Executa nova coleta de dados da concessionária',
                'POST /api/concessionaria/mapear': 'Mapeia código da concessionária para condomínio'
            },
            'gerenciamento': {
                'GET /api/gerentes': 'Lista gerentes únicos com contagem',
                'POST /api/modificar-gerente': 'Modifica gerente em massa',
                'GET /api/sindicos': 'Lista síndicos únicos com contagem'
            },
            'busca_codigos': {
                'GET /api/buscar-por-codigo-gerente/{codigo}': 'Busca condomínios por código gerente',
                'GET /api/buscar-por-codigo-sindico/{codigo}': 'Busca condomínios por código síndico',
                'GET /api/codigos-gerentes': 'Lista códigos de gerentes',
                'GET /api/codigos-sindicos': 'Lista códigos de síndicos',
                'GET /api/sistema-codigos': 'Explica sistema de códigos'
            },
            'sincronizacao': {
                'POST /api/sincronizar': 'Sincroniza dados principais via app.py'
            },
            'utils': {
                'GET /endpoints': 'Lista todos os endpoints disponíveis',
                'GET /': 'Interface web do dashboard'
            }
        },
        'exemplos': {
            'incluir_condominio': {
                'url': 'POST /incluir',
                'body': {
                    'nome': 'Condomínio Exemplo',
                    'cnpj': 'XX.XXX.XXX/XXXX-XX',
                    'cep': '01234-567',
                    'endereco': 'RUA EXEMPLO 123',
                    'bairro': 'Centro',
                    'cidade': 'SÃO PAULO',
                    'uf': 'SP',
                    'gerente': 'Nome do Gerente',
                    'custo_impressao': 50.0,
                    'contem_folha': 1,
                    'ccm': '1234567',
                    'codigo_concessionaria': 'CON123'
                }
            },
            'buscar_dados_concessionaria': {
                'url': 'GET /api/concessionaria/condominio/0076',
                'description': 'Busca dados da concessionária para condomínio código 0076'
            },
            'mapear_concessionaria': {
                'url': 'POST /api/concessionaria/mapear',
                'body': {
                    'codigo_condominio': 123,
                    'codigo_concessionaria': '0123'
                }
            }
        },
        'integracao_concessionaria': {
            'description': 'Sistema integrado de dados da concessionária',
            'funcionalidades': [
                'Coleta automática de dados via web scraping',
                'Armazenamento em banco de dados SQLite',
                'Mapeamento com condomínios existentes',
                'Consulta por códigos da concessionária',
                'Estatísticas de dados coletados',
                'Sincronização sob demanda'
            ],
            'endpoints_principais': [
                'GET /api/concessionaria/stats - Visão geral dos dados',
                'GET /api/concessionaria/condominio/{codigo} - Dados específicos',
                'POST /api/concessionaria/sincronizar - Nova coleta'
            ]
        }
    }
    return jsonify(endpoints)

@app.route('/favicon.ico')
def favicon():
    """Serve um favicon básico para evitar erro 404"""
    return '', 204

# ========== ROTAS CONCESSIONÁRIA ==========

@app.route('/api/concessionaria/dados', methods=['GET'])
def get_dados_concessionaria():
    """Lista todos os dados da concessionária com filtros opcionais"""
    try:
        conn = get_db_connection()
        codigo_condominio = request.args.get('codigo_condominio', '')
        vencimento = request.args.get('vencimento', '')
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', 20))
        query = "SELECT * FROM dados_concessionaria WHERE 1=1"
        params = []
        if codigo_condominio:
            query += " AND codigo_condominio = ?"
            params.append(codigo_condominio)
        if vencimento:
            query += " AND vencimento LIKE ?"
            params.append(f"%{vencimento}%")
        count_query = query.replace("SELECT *", "SELECT COUNT(*)")
        total = conn.execute(count_query, params).fetchone()[0]
        offset = (page - 1) * per_page
        query += f" ORDER BY codigo_condominio, vencimento DESC LIMIT {per_page} OFFSET {offset}"
        dados = conn.execute(query, params).fetchall()
        conn.close()
        result = []
        for registro in dados:
            result.append({
                'id': registro['id'],
                'codigo_condominio': registro['codigo_condominio'],
                'vencimento': registro['vencimento'],
                'historico': registro['historico'],
                'linha_original': registro['linha_original'],
                'data_coleta': registro['data_coleta']
            })
        return jsonify({
            'dados_concessionaria': result,
            'total': total,
            'page': page,
            'per_page': per_page,
            'total_pages': (total + per_page - 1) // per_page
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/concessionaria/condominio/<codigo>', methods=['GET'])
def get_concessionaria_por_condominio(codigo):
    """Busca dados da concessionária de um condomínio específico"""
    try:
        conn = get_db_connection()
        dados_concessionaria = conn.execute(
            'SELECT * FROM dados_concessionaria WHERE codigo_condominio = ? ORDER BY vencimento DESC',
            (codigo,)
        ).fetchall()
        condominio = conn.execute(
            'SELECT codigo, nome, codigo_concessionaria FROM condominios WHERE codigo = ? OR codigo_concessionaria = ?',
            (codigo, codigo)
        ).fetchone()
        conn.close()
        result_concessionaria = []
        for registro in dados_concessionaria:
            result_concessionaria.append({
                'id': registro['id'],
                'codigo_condominio': registro['codigo_condominio'],
                'vencimento': registro['vencimento'],
                'historico': registro['historico'],
                'linha_original': registro['linha_original'],
                'data_coleta': registro['data_coleta']
            })
        condominio_info = None
        if condominio:
            condominio_info = {
                'codigo': condominio['codigo'],
                'nome': condominio['nome'],
                'codigo_concessionaria': condominio['codigo_concessionaria']
            }
        return jsonify({
            'codigo_consultado': codigo,
            'condominio': condominio_info,
            'dados_concessionaria': result_concessionaria,
            'total_registros': len(result_concessionaria)
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/concessionaria/stats', methods=['GET'])
def get_concessionaria_stats():
    """Retorna estatísticas dos dados da concessionária"""
    try:
        conn = get_db_connection()
        total_registros = conn.execute('SELECT COUNT(*) FROM dados_concessionaria').fetchone()[0]
        total_condominios_concessionaria = conn.execute(
            'SELECT COUNT(DISTINCT codigo_condominio) FROM dados_concessionaria'
        ).fetchone()[0]
        top_condominios = conn.execute('''
            SELECT dc.codigo_condominio, COUNT(*) as total_registros, c.nome
            FROM dados_concessionaria dc
            LEFT JOIN condominios c ON dc.codigo_condominio = c.codigo_concessionaria OR dc.codigo_condominio = CAST(c.codigo AS TEXT)
            GROUP BY dc.codigo_condominio
            ORDER BY total_registros DESC
            LIMIT 10
        ''').fetchall()
        registros_recentes = conn.execute('''
            SELECT COUNT(*) FROM dados_concessionaria
            WHERE DATE(data_coleta) >= DATE('now', '-30 days')
        ''').fetchone()[0]
        concessionaria_mapeados = conn.execute('''
            SELECT COUNT(DISTINCT dc.codigo_condominio)
            FROM dados_concessionaria dc
            INNER JOIN condominios c ON dc.codigo_condominio = c.codigo_concessionaria OR dc.codigo_condominio = CAST(c.codigo AS TEXT)
        ''').fetchone()[0]
        concessionaria_nao_mapeados = total_condominios_concessionaria - concessionaria_mapeados
        conn.close()
        top_list = []
        for row in top_condominios:
            top_list.append({
                'codigo_concessionaria': row[0],
                'total_registros': row[1],
                'nome_condominio': row[2] or 'Não mapeado'
            })
        return jsonify({
            'total_registros_concessionaria': total_registros,
            'total_condominios_concessionaria': total_condominios_concessionaria,
            'condominios_mapeados': concessionaria_mapeados,
            'condominios_nao_mapeados': concessionaria_nao_mapeados,
            'registros_ultimos_30_dias': registros_recentes,
            'top_condominios': top_list
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/concessionaria/sincronizar', methods=['POST'])
def sincronizar_dados_concessionaria():
    """Executa nova coleta de dados da concessionária"""
    try:
        import os
        scraper_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'scraper')
        scraper_path = os.path.join(scraper_dir, 'scraper.py')
        integrar_path = os.path.join(scraper_dir, 'integrar_concessionaria.py')
        if not os.path.exists(scraper_path):
            return jsonify({'success': False, 'message': f'Scraper não encontrado em: {scraper_path}'})
        if not os.path.exists(integrar_path):
            return jsonify({'success': False, 'message': f'Integrador não encontrado em: {integrar_path}'})
        print(f"[CONCESSIONARIA] Iniciando coleta de dados...")
        print(f"[CONCESSIONARIA] Executando scraper: {scraper_path}")
        process_scraper = subprocess.Popen([sys.executable, 'scraper.py'],
                                         stdout=subprocess.PIPE,
                                         stderr=subprocess.PIPE,
                                         text=True,
                                         shell=True,
                                         cwd=scraper_dir)
        try:
            stdout_scraper, stderr_scraper = process_scraper.communicate(timeout=600)
            if process_scraper.returncode != 0:
                return jsonify({
                    'success': False,
                    'message': 'Erro durante a coleta de dados',
                    'error': stderr_scraper[:1000] if stderr_scraper else 'Erro desconhecido'
                })
            print(f"[CONCESSIONARIA] Scraper concluído. Executando integração...")
            process_integrar = subprocess.Popen([sys.executable, 'integrar_concessionaria.py'],
                                              stdout=subprocess.PIPE,
                                              stderr=subprocess.PIPE,
                                              text=True,
                                              shell=True,
                                              cwd=scraper_dir)
            stdout_integrar, stderr_integrar = process_integrar.communicate(timeout=120)
            if process_integrar.returncode != 0:
                return jsonify({
                    'success': False,
                    'message': 'Erro durante a integração de dados',
                    'error': stderr_integrar[:1000] if stderr_integrar else 'Erro desconhecido'
                })
            print(f"[CONCESSIONARIA] Integração concluída com sucesso!")
            return jsonify({
                'success': True,
                'message': 'Sincronização da concessionária concluída com sucesso!',
                'scraper_output': stdout_scraper[-500:] if stdout_scraper else '',
                'integrar_output': stdout_integrar[-500:] if stdout_integrar else ''
            })
        except subprocess.TimeoutExpired:
            process_scraper.kill()
            print("[CONCESSIONARIA] Timeout! Processo cancelado")
            return jsonify({
                'success': False,
                'message': 'Sincronização demorou muito para executar (timeout 10 minutos)'
            })
    except Exception as e:
        print(f"[CONCESSIONARIA] Exceção: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'Erro ao iniciar sincronização: {str(e)}',
            'exception_type': type(e).__name__
        })

@app.route('/api/concessionaria/mapear', methods=['POST'])
def mapear_codigo_concessionaria():
    """Mapeia um código da concessionária para um condomínio específico"""
    try:
        data = request.json
        if not data or not data.get('codigo_condominio') or not data.get('codigo_concessionaria'):
            return jsonify({
                'success': False,
                'error': 'Código do condomínio e código da concessionária são obrigatórios'
            }), 400
        codigo_condominio = data.get('codigo_condominio')
        codigo_concessionaria = data.get('codigo_concessionaria')
        conn = get_db_connection()
        condominio = conn.execute(
            'SELECT codigo, nome FROM condominios WHERE codigo = ?',
            (codigo_condominio,)
        ).fetchone()
        if not condominio:
            conn.close()
            return jsonify({'success': False, 'error': 'Condomínio não encontrado'}), 404
        conn.execute(
            'UPDATE condominios SET codigo_concessionaria = ? WHERE codigo = ?',
            (codigo_concessionaria, codigo_condominio)
        )
        registrar_edicao_manual(conn, codigo_condominio, ['codigo_concessionaria'])
        conn.commit()
        conn.close()
        return jsonify({
            'success': True,
            'message': f'Código {codigo_concessionaria} mapeado para condomínio {condominio["nome"]} (código {codigo_condominio})'
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/sincronizar', methods=['POST'])
def sincronizar_dados():
    """Executa a sincronização dos dados através do app.py"""
    try:
        import os
        current_dir = os.path.dirname(os.path.abspath(__file__))
        app_path = os.path.join(current_dir, 'app.py')
        if not os.path.exists(app_path):
            return jsonify({'success': False, 'message': f'Arquivo app.py não encontrado em: {app_path}'})
        print(f"[SYNC] Iniciando sincronização via: {app_path}")
        process = subprocess.Popen([sys.executable, app_path],
                                 stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE,
                                 text=True,
                                 shell=True,
                                 cwd=current_dir)
        try:
            stdout, stderr = process.communicate(timeout=600)
            print(f"[SYNC] Processo finalizado com código: {process.returncode}")
            if process.returncode == 0:
                output_lines = [line for line in stdout.split('\n') if line.strip()]
                resumo_output = '\n'.join(output_lines[-10:])
                print(f"[SYNC] Sucesso! {len(output_lines)} linhas processadas")
                return jsonify({
                    'success': True,
                    'message': 'Sincronização concluída com sucesso!',
                    'output': resumo_output,
                    'details': f'Total de linhas processadas: {len(output_lines)}'
                })
            else:
                print(f"[SYNC] Erro! Código: {process.returncode}")
                print(f"[SYNC] STDERR: {stderr[:200]}")
                return jsonify({
                    'success': False,
                    'message': 'Erro durante a sincronização',
                    'error': stderr[:1000] if stderr else 'Nenhum erro específico',
                    'return_code': process.returncode,
                    'stdout': stdout[:1000] if stdout else 'Nenhuma saída'
                })
        except subprocess.TimeoutExpired:
            process.kill()
            print("[SYNC] Timeout! Processo cancelado")
            return jsonify({
                'success': False,
                'message': 'Sincronização demorou muito para executar (timeout 10 minutos)'
            })
    except Exception as e:
        print(f"[SYNC] Exceção: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'Erro ao iniciar sincronização: {str(e)}',
            'exception_type': type(e).__name__
        })

if __name__ == '__main__':
    init_db()
    print("[*] Servidor iniciando...")
    print("[*] Sistema disponivel em: http://localhost:5333")
    print("[*] API endpoints disponiveis em: http://localhost:5333/api/")
    print("[*] Rotas simplificadas para Postman:")
    print("    - GET  /consultatodos - Lista todos os condominios")
    print("    - GET  /consulta/{codigo} - Consulta condominio especifico")
    print("    - POST /incluir - Adiciona novo condominio")
    print("    - PUT  /editar/{codigo} - Edita condominio")
    print("    - DELETE /delete/{codigo} - Remove condominio")
    print("    - GET  /endpoints - Lista todos os endpoints")
    app.run(debug=True, host='0.0.0.0', port=5333)
