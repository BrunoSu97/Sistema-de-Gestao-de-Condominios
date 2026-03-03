import json
import pandas as pd
import os
import sqlite3
from datetime import datetime
from zeep import Client, helpers, Settings
from zeep.transports import Transport
from dotenv import load_dotenv
import requests
from corretor_ortografico import CorretorOrtografico

load_dotenv()

# Inicializar corretor ortográfico
corretor = CorretorOrtografico()

# Funções para sincronização com banco de dados
def corrigir_encoding(texto):
    """Corrige caracteres Unicode para caracteres especiais"""
    if not texto or not isinstance(texto, str):
        return texto

    return texto.replace('\\u00c7', 'ç').replace('\\u00c3', 'ã').replace('\\u00e7', 'ç') \
                .replace('\\u00e1', 'á').replace('\\u00e9', 'é').replace('\\u00ed', 'í') \
                .replace('\\u00f3', 'ó').replace('\\u00fa', 'ú').replace('\\u00e0', 'à') \
                .replace('\\u00ea', 'ê').replace('\\u00f4', 'ô').replace('\\u00e2', 'â') \
                .replace('\\u00fc', 'ü').replace('\\u00c1', 'Á').replace('\\u00c9', 'É') \
                .replace('\\u00cd', 'Í').replace('\\u00d3', 'Ó').replace('\\u00da', 'Ú') \
                .replace('\\u00c0', 'À').replace('\\u00ca', 'Ê').replace('\\u00d4', 'Ô') \
                .replace('\\u00c2', 'Â').replace('\u00c7', 'ç').replace('\u00c3', 'ã').strip()

def padronizar_endereco(endereco):
    """Padroniza endereços conforme especificações do usuário"""
    if not endereco:
        return endereco

    import re

    # Converter para maiúsculo
    endereco = str(endereco).upper().strip()

    # CORREÇÃO: Reorganizar endereços no formato "TIPO NUMERO - NOME" para "TIPO NOME NUMERO"
    # Exemplo: "RUA 380 - ITACEMA" → "RUA ITACEMA 380"
    padrao_invertido = r'^(RUA|AV\.|AVENIDA|AL\.|ALAMEDA|PRAÇA|PRACA|TRAVESSA|LARGO|ESTRADA)\s+(\d+(?:/\d+)?)\s*-\s*(.+)$'
    match = re.match(padrao_invertido, endereco)
    if match:
        tipo_logradouro = match.group(1)
        numero = match.group(2)
        nome_rua = match.group(3).strip()
        nome_rua = re.sub(r'\s*-?\s*BLOC\s*-?\s*', ' ', nome_rua)
        nome_rua = re.sub(r'\s+', ' ', nome_rua).strip()
        endereco = f"{tipo_logradouro} {nome_rua} {numero}"

    # Padronizar abreviações de logradouros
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

def normalizar_gerente(nome_gerente):
    """Normaliza nome de gerente para evitar duplicações por variações ortográficas"""
    if not nome_gerente:
        return None

    nome = str(nome_gerente).strip().upper()

    correcoes_encoding = {
        chr(199): 'Ç',
        '�': 'Ç',
        'PLAčA': 'PLAÇA',
        'PLACA': 'PLAÇA',
        'D ALMEIDA': "D'ALMEIDA",
        'DE ALMEIDA': "D'ALMEIDA",
        'DALMEIDA': "D'ALMEIDA"
    }

    for erro, correcao in correcoes_encoding.items():
        nome = nome.replace(erro, correcao)

    nome = nome.strip("'\"")
    import re
    nome = re.sub(r'\s+', ' ', nome)
    nome = corretor.corrigir_gerente(nome)
    return nome.strip()

def limpar_dados(valor, tipo_campo=None):
    """Limpa, valida e corrige ortograficamente os dados para inserção no banco"""
    if not valor or valor in ['NONE', 'None', 'null', '']:
        return None

    valor_limpo = corrigir_encoding(str(valor).strip())

    if tipo_campo in ['nome', 'cidade', 'bairro', 'gerente', 'zelador', 'nome_sindico']:
        valor_limpo = valor_limpo.upper()

    if tipo_campo == 'endereco':
        valor_limpo = padronizar_endereco(valor_limpo)

    if tipo_campo == 'cidade':
        valor_limpo = corretor.corrigir_cidade(valor_limpo)
    elif tipo_campo == 'gerente':
        valor_limpo = normalizar_gerente(valor_limpo)
    elif tipo_campo in ['nome', 'bairro']:
        valor_limpo = corretor.corrigir_texto(valor_limpo)

    return valor_limpo

def sincronizar_com_banco(dados_json):
    """Sincroniza dados do JSON com o banco SQLite usando dados da API"""
    try:
        print("\n[SYNC] Sincronizando com banco de dados...")

        conn = sqlite3.connect('condominios.db')
        cursor = conn.cursor()

        total_processados = 0
        total_atualizados = 0
        total_inseridos = 0
        relatorio_alteracoes = []

        for codigo_str, dados in dados_json.items():
            if not dados.get('condominio'):
                continue

            codigo = int(codigo_str)
            condominio = dados['condominio']
            total_processados += 1

            cursor.execute('SELECT * FROM condominios WHERE codigo = ?', (codigo,))
            registro_existe = cursor.fetchone()

            dados_limpos = {
                'nome': limpar_dados(condominio.get('nome'), 'nome'),
                'cnpj': limpar_dados(condominio.get('cnpj')),
                'endereco': limpar_dados(condominio.get('endereco'), 'endereco'),
                'bairro': limpar_dados(condominio.get('bairro'), 'bairro'),
                'cep': limpar_dados(condominio.get('cep')),
                'cidade': limpar_dados(condominio.get('cidade'), 'cidade'),
                'uf': limpar_dados(condominio.get('estado')),
                'gerente': limpar_dados(condominio.get('gerente'), 'gerente'),
                'data_inicio_adm': condominio.get('data_inicio_adm'),
                'unidades': int(condominio.get('unidades')) if condominio.get('unidades') and str(condominio.get('unidades')).isdigit() else None,
                'zelador': limpar_dados(condominio.get('zelador'), 'nome'),
                'tel_zelador': limpar_dados(condominio.get('tel_zelador')),
                'cel_zelador': limpar_dados(condominio.get('cel_zelador')),
                'email_zelador': limpar_dados(condominio.get('email_zelador'))
            }

            nome_sindico = condominio.get('nome_sindico')
            email_sindico = condominio.get('email_sindico')
            telefone_sindico = condominio.get('tel_comercial_sindico')

            nome_sindico = limpar_dados(nome_sindico, 'nome_sindico') if nome_sindico else None
            email_sindico = str(email_sindico).strip() if email_sindico else None
            telefone_sindico = str(telefone_sindico).strip() if telefone_sindico else None

            dados_limpos.update({
                'nome_sindico': nome_sindico,
                'email_sindico': email_sindico,
                'telefone_sindico': telefone_sindico
            })

            if not registro_existe:
                agora = datetime.now().isoformat()
                cursor.execute('''
                    INSERT INTO condominios (codigo, nome, cnpj, endereco, bairro, cep, cidade, uf, gerente, data_inicio_adm, nome_sindico, email_sindico, telefone_sindico, unidades, zelador, tel_zelador, cel_zelador, email_zelador, data_ultima_sync_api)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (codigo, dados_limpos['nome'], dados_limpos['cnpj'], dados_limpos['endereco'], dados_limpos['bairro'], dados_limpos['cep'], dados_limpos['cidade'], dados_limpos['uf'], dados_limpos['gerente'], dados_limpos['data_inicio_adm'], dados_limpos['nome_sindico'], dados_limpos['email_sindico'], dados_limpos['telefone_sindico'], dados_limpos['unidades'], dados_limpos['zelador'], dados_limpos['tel_zelador'], dados_limpos['cel_zelador'], dados_limpos['email_zelador'], agora))
                total_inseridos += 1
            else:
                data_ultima_edicao = registro_existe[len(registro_existe) - 3]
                data_ultima_sync = registro_existe[len(registro_existe) - 2]
                campos_editados_json = registro_existe[len(registro_existe) - 1]

                colunas_banco = ['codigo', 'nome', 'cnpj', 'cep', 'endereco', 'bairro', 'cidade', 'uf',
                               'gerente', 'codigo_gerente', 'custo_impressao', 'contem_folha', 'ccm', 'codigo_concessionaria',
                               'data_inicio_adm', 'nome_sindico', 'codigo_sindico', 'email_sindico', 'telefone_sindico',
                               'unidades', 'zelador', 'tel_zelador', 'cel_zelador', 'email_zelador',
                               'data_ultima_edicao_manual', 'data_ultima_sync_api', 'campos_editados_manualmente']
                registro_atual = dict(zip(colunas_banco, registro_existe))

                campos_protegidos = []
                if campos_editados_json:
                    try:
                        campos_protegidos = json.loads(campos_editados_json)
                    except (json.JSONDecodeError, TypeError):
                        campos_protegidos = []

                proteger_edicoes = False
                if data_ultima_edicao and data_ultima_sync:
                    try:
                        dt_edicao = datetime.fromisoformat(data_ultima_edicao)
                        dt_sync = datetime.fromisoformat(data_ultima_sync)
                        proteger_edicoes = dt_edicao > dt_sync
                    except (ValueError, TypeError):
                        proteger_edicoes = False
                elif data_ultima_edicao:
                    proteger_edicoes = True

                atualizacoes = []
                valores = []

                campos_db = ['nome', 'cnpj', 'endereco', 'bairro', 'cep', 'cidade', 'uf', 'gerente', 'data_inicio_adm', 'nome_sindico', 'email_sindico', 'telefone_sindico', 'unidades', 'zelador', 'tel_zelador', 'cel_zelador', 'email_zelador']
                for campo in campos_db:
                    valor_novo = dados_limpos[campo]
                    valor_atual = registro_atual.get(campo)

                    if proteger_edicoes and campo in campos_protegidos and campo != 'endereco':
                        continue

                    if valor_novo != valor_atual:
                        atualizacoes.append(f"{campo} = ?")
                        valores.append(valor_novo)

                if atualizacoes:
                    atualizacoes.append("data_ultima_sync_api = ?")
                    valores.append(datetime.now().isoformat())
                    valores.append(codigo)
                    cursor.execute(f"UPDATE condominios SET {', '.join(atualizacoes)} WHERE codigo = ?", valores)
                    total_atualizados += 1

                    relatorio_alteracoes.append({
                        'codigo': codigo,
                        'nome': dados_limpos['nome'],
                        'campos_alterados': len(atualizacoes) - 1,
                        'campos_protegidos': len(campos_protegidos) if proteger_edicoes else 0
                    })

        conn.commit()
        conn.close()

        print(f"\n[OK] Banco sincronizado: {total_inseridos} novos, {total_atualizados} atualizados")

    except Exception as e:
        print(f"[ERRO] Erro na sincronização com banco: {e}")

def get_condominios():
    """Busca códigos de condomínios existentes no banco SQLite"""
    try:
        conn = sqlite3.connect('condominios.db')
        cursor = conn.cursor()
        cursor.execute('SELECT codigo FROM condominios ORDER BY codigo')
        codigos = [str(row[0]) for row in cursor.fetchall()]
        conn.close()

        if not codigos:
            codigos = ['1', '2', '3', '4', '5']  # Códigos iniciais para teste

        return codigos
    except Exception as e:
        print(f"[ERRO] Erro ao buscar códigos do banco: {e}")
        return ['1', '2', '3', '4', '5', '10', '20', '30', '40', '50']

def make_serializable(obj):
    stack = [obj]
    while stack:
        current = stack.pop()
        if isinstance(current, dict):
            for key, value in current.items():
                if isinstance(value, (dict, list)):
                    stack.append(value)
                elif key == 'email' or key == 'email_sindico':
                    current[key] = str(value) if value is not None and str(value).strip() else value
                else:
                    try:
                        json.dumps(value)
                    except (TypeError, ValueError):
                        current[key] = str(value).upper() if value is not None and str(value).strip() else value
        elif isinstance(current, list):
            for index, value in enumerate(current):
                if isinstance(value, (dict, list)):
                    stack.append(value)
                else:
                    try:
                        json.dumps(value)
                    except (TypeError, ValueError):
                        current[index] = str(value).upper() if value is not None and str(value).strip() else value

# Configurar transport com session personalizada
session = requests.Session()
session.headers.update({
    'Accept-Encoding': 'gzip, deflate',
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
})

transport = Transport(session=session)
settings = Settings(strict=False, xml_huge_tree=True, xsd_ignore_sequence_order=True)

wsdl = 'https://api.sistema-adm.exemplo.com/ws/wsDocumentos.asmx?WSDL'
client = Client(wsdl=wsdl, transport=transport, settings=settings)

arquivo_json = 'dados_condominios.json'
arquivo_excel = 'dados_condominios.xlsx'

try:
    codigos_condominios = get_condominios()
    print(f"[OK] Obtidos {len(codigos_condominios)} códigos de condomínios do banco de dados")
except Exception as e:
    print(f"[ERRO] Erro ao buscar códigos: {e}")
    codigos_condominios = ['1', '2', '3']

print("\n" + "="*80)
print("SISTEMA DE COLETA DE DADOS ATIVADO")
print("="*80)
print("API [SISTEMA_ADM]: Fonte única de dados via SOAP")
print("Banco SQLite: Cache local + edicoes manuais")
print("="*80)

dados_existentes_json = {}
if os.path.exists(arquivo_json):
    with open(arquivo_json, 'r') as f:
        dados_existentes_json = json.load(f)

dados_atualizados_json = dados_existentes_json.copy()

print(f"Processando {len(codigos_condominios)} condomínios...")

for i, codigo_condominio in enumerate(codigos_condominios, 1):
    if i % 50 == 0 or i == len(codigos_condominios):
        print(f"[SYNC] Processando condomínio {i}/{len(codigos_condominios)}")

    try:
        response = client.service.FichaCadastralCondo(
            condominio=int(codigo_condominio),
            usuario=os.getenv('USUARIO'),
            senha=os.getenv('SENHA'),
            chave=os.getenv('CHAVE')
        )

        response_serializable = helpers.serialize_object(response)
        make_serializable(response_serializable)

        dados_condo = {}
        sindico_info = {}

        if "_value_1" in response_serializable and isinstance(response_serializable["_value_1"], dict):
            for item in response_serializable["_value_1"].get("_value_1", []):
                if "Condominio" in item:
                    condo = item["Condominio"]
                    logradouro = str(condo.get('logradouro', '')).strip()
                    endereco_complemento = str(condo.get('endereco', '')).strip()
                    numero = str(condo.get("nro_end", "")).strip()

                    if numero and numero != 'None' and numero != '':
                        if logradouro:
                            endereco_completo = f"{logradouro}, {numero}"
                            if endereco_complemento and endereco_complemento != 'None':
                                endereco_completo += f" - {endereco_complemento}"
                        else:
                            endereco_completo = f"Número {numero}"
                            if endereco_complemento and endereco_complemento != 'None':
                                endereco_completo += f" - {endereco_complemento}"
                    else:
                        endereco_completo = f"{logradouro} {endereco_complemento}".strip()

                    dados_condo = {
                        "codigo": condo.get("codigo"),
                        "nome": limpar_dados(condo.get("nome", ""), 'nome'),
                        "cnpj": limpar_dados(condo.get("cnpj", "")),
                        "endereco": limpar_dados(endereco_completo, 'endereco'),
                        "bairro": limpar_dados(condo.get("bairro", ""), 'bairro'),
                        "cep": limpar_dados(condo.get("cep", "")),
                        "numero": numero.upper() if numero else "",
                        "cidade": limpar_dados(condo.get("cidade", ""), 'cidade'),
                        "estado": str(condo.get("estado", "")).upper(),
                        "gerente": limpar_dados(condo.get("gerente", ""), 'gerente'),
                        "data_inicio_adm": condo.get("Data_inicio_adm") or condo.get("data_inicio_adm") or condo.get("dt_inicio_adm"),
                        "unidades": condo.get("Unidades") or condo.get("unidades") or condo.get("num_unidades"),
                        "zelador": limpar_dados(condo.get("Zelador") or condo.get("zelador") or condo.get("nome_zelador", ""), 'nome'),
                        "tel_zelador": condo.get("Tel_Zelador") or condo.get("tel_zelador") or condo.get("telefone_zelador"),
                        "cel_zelador": condo.get("Cel_Zelador") or condo.get("cel_zelador") or condo.get("celular_zelador"),
                        "email_zelador": condo.get("Email_Zelador") or condo.get("email_zelador") or condo.get("email_zelador")
                    }

                if "Conselheiros" in item:
                    conselheiro = item["Conselheiros"]
                    cargo = str(conselheiro.get("cargo", "")).strip().lower()
                    if "sindic" in cargo or "presidente" in cargo:
                        sindico_info = {
                            "nome_sindico": limpar_dados(conselheiro.get("nome", ""), 'nome_sindico'),
                            "email_sindico": str(conselheiro.get("email", "")),
                            "tel_comercial_sindico": str(conselheiro.get("tel_comercial", "") or
                                                        conselheiro.get("tel_residencial", "") or
                                                        conselheiro.get("celular", "")).strip()
                        }

        dados_atualizados_json[str(codigo_condominio)] = {
            "condominio": {**dados_condo, **sindico_info}
        }

    except Exception as e:
        if i % 50 == 0:
            print(f"[ERRO] Erro ao processar condomínio {codigo_condominio}: {e}")
        continue

print(f"\n[SYNC] Salvando arquivos JSON e Excel...")
with open(arquivo_json, 'w') as f:
    json.dump(dados_atualizados_json, f, ensure_ascii=True, indent=4)

df = pd.DataFrame([dados["condominio"] for dados in dados_atualizados_json.values()])
df.to_excel(arquivo_excel, index=False)

print(f"\n[SYNC] Sincronizando com banco usando apenas API [SISTEMA_ADM]...")
print(f"[SYNC] • API [SISTEMA_ADM]: {len(dados_atualizados_json)} condomínios com dados completos")

sincronizar_com_banco(dados_atualizados_json)

print(f"\n[SUCESSO] Processamento concluido!")
print(f"Dados processados: {len(dados_atualizados_json)} condominios")
print(f"Fonte de dados: API [SISTEMA_ADM] via SOAP")
print(f"Dados completos: Nome, endereço, CEP, bairro, síndico, zelador, etc.")
