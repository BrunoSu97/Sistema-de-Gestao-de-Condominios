#!/usr/bin/env python3
"""
Script de diagnóstico para identificar problemas de sincronização
Sistema de Gestão de Condomínios

Uso:
    python diagnostico_sync.py

    # No container Docker:
    docker exec -it condominios_sistema python diagnostico_sync.py
"""
import os
import sys
import sqlite3
import platform
import json
from datetime import datetime

def print_header(title):
    """Imprime cabeçalho formatado"""
    print("\n" + "="*80)
    print(f"  {title}")
    print("="*80)

def print_section(number, title):
    """Imprime seção numerada"""
    print(f"\n{number}. {title}")
    print("-" * 80)

def check_icon(condition):
    """Retorna ícone baseado na condição"""
    return "[OK]" if condition else "[ERRO]"

def main():
    print_header("DIAGNÓSTICO DE SINCRONIZAÇÃO - Sistema de Condomínios")
    print(f"Data/Hora: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    problemas_encontrados = []
    avisos = []

    # ========== 1. INFORMAÇÕES DO SISTEMA ==========
    print_section(1, "Informações do Sistema")

    sistema = platform.system()
    print(f"   Plataforma: {sistema} {platform.release()}")
    print(f"   Arquitetura: {platform.machine()}")
    print(f"   Python: {sys.version.split()[0]}")
    print(f"   Executável Python: {sys.executable}")
    print(f"   Diretório atual: {os.getcwd()}")

    if sistema != "Linux" and sistema != "Windows":
        avisos.append(f"Sistema operacional incomum: {sistema}")

    # ========== 2. VERIFICAÇÃO DE ARQUIVOS CRÍTICOS ==========
    print_section(2, "Arquivos Críticos")

    arquivos_criticos = {
        'app.py': 'Script principal de sincronização',
        'dashboard_api.py': 'API REST do sistema',
        'condominios.db': 'Banco de dados SQLite',
        '.env': 'Variáveis de ambiente (credenciais)',
        'dados_condominios.json': 'Cache JSON dos dados',
        'corretor_ortografico.py': 'Módulo de correções'
    }

    arquivos_faltando = []

    for arquivo, descricao in arquivos_criticos.items():
        existe = os.path.exists(arquivo)
        icon = check_icon(existe)

        if existe:
            size = os.path.getsize(arquivo)
            size_str = f"{size:,} bytes"
            if size > 1024*1024:
                size_str = f"{size/(1024*1024):.2f} MB"
            elif size > 1024:
                size_str = f"{size/1024:.2f} KB"

            print(f"   {icon} {arquivo:30s} - {size_str:12s} - {descricao}")

            # Verificar se arquivo está vazio
            if size == 0:
                avisos.append(f"Arquivo vazio: {arquivo}")
        else:
            print(f"   {icon} {arquivo:30s} - FALTANDO! - {descricao}")
            arquivos_faltando.append(arquivo)
            problemas_encontrados.append(f"Arquivo crítico ausente: {arquivo}")

    # ========== 3. VARIÁVEIS DE AMBIENTE ==========
    print_section(3, "Variáveis de Ambiente")

    # Tentar carregar .env
    try:
        from dotenv import load_dotenv
        load_dotenv()
        print("   [OK] Módulo 'dotenv' carregado")
    except ImportError:
        print("   [AVISO] Módulo 'dotenv' não instalado (usando apenas variáveis do sistema)")
        avisos.append("Módulo 'dotenv' não instalado")

    variaveis_criticas = {
        'USUARIO': 'Usuário da API [SISTEMA_ADM]',
        'SENHA': 'Senha da API [SISTEMA_ADM]',
        'CHAVE': 'Chave de autenticação [SISTEMA_ADM]'
    }

    variaveis_faltando = []

    for var, descricao in variaveis_criticas.items():
        valor = os.getenv(var)

        if valor:
            # Ocultar senha completa
            if 'SENHA' in var.upper():
                valor_exibir = '*' * min(len(valor), 20)
            else:
                # Mostrar apenas início
                valor_exibir = f"{valor[:15]}..." if len(valor) > 15 else valor

            print(f"   [OK] {var:20s} = {valor_exibir:30s} - {descricao}")
        else:
            print(f"   [ERRO] {var:20s} = NÃO DEFINIDA - {descricao}")
            variaveis_faltando.append(var)
            problemas_encontrados.append(f"Variável de ambiente ausente: {var}")

    # Variáveis opcionais (scraping)
    print("\n   Variáveis Opcionais (Web Scraping):")
    variaveis_opcionais = ['SCRAPER_USUARIO', 'SCRAPER_SENHA']
    for var in variaveis_opcionais:
        valor = os.getenv(var)
        icon = check_icon(valor is not None)
        status = "DEFINIDA" if valor else "NÃO DEFINIDA"
        print(f"   {icon} {var:20s} = {status}")

    # ========== 4. BANCO DE DADOS SQLite ==========
    print_section(4, "Banco de Dados SQLite")

    db_ok = False
    total_condominios = 0

    try:
        if not os.path.exists('condominios.db'):
            print("   [ERRO] Banco de dados não encontrado!")
            problemas_encontrados.append("Banco de dados SQLite não existe")
        else:
            conn = sqlite3.connect('condominios.db')
            cursor = conn.cursor()

            # Contar total de condomínios
            cursor.execute('SELECT COUNT(*) FROM condominios')
            total_condominios = cursor.fetchone()[0]
            print(f"   Total de condomínios: {total_condominios}")

            if total_condominios == 0:
                print("   [AVISO] Banco vazio! Nenhum condomínio cadastrado.")
                avisos.append("Banco de dados vazio - primeira sincronização usará fallback")
            elif total_condominios < 232:
                print(f"   [AVISO] Esperado 232 condomínios, encontrado {total_condominios}")
                avisos.append(f"Banco incompleto: {total_condominios}/232 condomínios")
            else:
                print(f"   [OK] Total de condomínios OK ({total_condominios} >= 232)")

            # Mostrar alguns códigos
            cursor.execute('SELECT codigo FROM condominios ORDER BY codigo LIMIT 10')
            primeiros = [str(row[0]) for row in cursor.fetchall()]
            if primeiros:
                print(f"   Primeiros códigos: {', '.join(primeiros)}")

            cursor.execute('SELECT codigo FROM condominios ORDER BY codigo DESC LIMIT 5')
            ultimos = [str(row[0]) for row in cursor.fetchall()[::-1]]
            if ultimos:
                print(f"   Últimos códigos: {', '.join(ultimos)}")

            # Verificar estrutura da tabela
            cursor.execute("PRAGMA table_info(condominios)")
            colunas = cursor.fetchall()
            print(f"   Total de colunas: {len(colunas)}")

            # Verificar colunas críticas
            nomes_colunas = [col[1] for col in colunas]
            colunas_esperadas = [
                'codigo', 'nome', 'cnpj', 'endereco', 'bairro', 'cep',
                'cidade', 'uf', 'gerente', 'data_ultima_sync_api'
            ]

            colunas_faltando = [col for col in colunas_esperadas if col not in nomes_colunas]
            if colunas_faltando:
                print(f"   [AVISO] Colunas faltando: {', '.join(colunas_faltando)}")
                avisos.append(f"Colunas ausentes no banco: {', '.join(colunas_faltando)}")
            else:
                print(f"   [OK] Estrutura da tabela OK")

            # Verificar última sincronização
            cursor.execute('''
                SELECT COUNT(*) FROM condominios
                WHERE data_ultima_sync_api IS NOT NULL
            ''')
            com_sync = cursor.fetchone()[0]

            if com_sync > 0:
                cursor.execute('''
                    SELECT data_ultima_sync_api
                    FROM condominios
                    WHERE data_ultima_sync_api IS NOT NULL
                    ORDER BY data_ultima_sync_api DESC
                    LIMIT 1
                ''')
                ultima_sync = cursor.fetchone()[0]
                print(f"   Última sincronização: {ultima_sync}")
                print(f"   Registros sincronizados: {com_sync}/{total_condominios}")
            else:
                print(f"   [AVISO] Nenhum registro sincronizado ainda")

            conn.close()
            db_ok = True
            print("   [OK] Banco de dados OK")

    except sqlite3.Error as e:
        print(f"   [ERRO] ERRO no banco: {e}")
        problemas_encontrados.append(f"Erro no SQLite: {str(e)}")
    except Exception as e:
        print(f"   [ERRO] ERRO inesperado: {e}")
        problemas_encontrados.append(f"Erro ao verificar banco: {str(e)}")

    # ========== 5. MÓDULOS PYTHON NECESSÁRIOS ==========
    print_section(5, "Módulos Python Necessários")

    modulos_necessarios = {
        'flask': 'Framework web para API',
        'flask_cors': 'CORS para API',
        'zeep': 'Cliente SOAP para API [SISTEMA_ADM]',
        'pandas': 'Manipulação de dados e Excel',
        'openpyxl': 'Leitura/escrita de arquivos Excel',
        'dotenv': 'Carregar variáveis de ambiente',
        'requests': 'Requisições HTTP',
        'sqlite3': 'Banco de dados (built-in)',
        'json': 'Manipulação JSON (built-in)',
        'datetime': 'Manipulação de datas (built-in)'
    }

    modulos_faltando = []

    for modulo, descricao in modulos_necessarios.items():
        try:
            if modulo == 'dotenv':
                __import__('dotenv')
            elif modulo == 'flask_cors':
                __import__('flask_cors')
            else:
                __import__(modulo)
            print(f"   [OK] {modulo:20s} - {descricao}")
        except ImportError:
            print(f"   [ERRO] {modulo:20s} - FALTANDO! - {descricao}")
            modulos_faltando.append(modulo)
            problemas_encontrados.append(f"Módulo Python ausente: {modulo}")

    # ========== 6. TESTE DE CONEXÃO COM API ==========
    print_section(6, "Teste de Conexão - API [SISTEMA_ADM]")

    api_ok = False

    try:
        print("   Carregando cliente SOAP...")
        from zeep import Client, Settings
        from zeep.transports import Transport
        import requests

        session = requests.Session()
        session.headers.update({
            'Accept-Encoding': 'gzip, deflate',
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })

        transport = Transport(session=session)
        settings = Settings(strict=False, xml_huge_tree=True, xsd_ignore_sequence_order=True)

        wsdl_url = 'https://api.sistema-adm.exemplo.com/ws/wsDocumentos.asmx?WSDL'
        print(f"   URL WSDL: {wsdl_url}")

        client = Client(wsdl=wsdl_url, transport=transport, settings=settings)
        print(f"   [OK] Cliente SOAP criado com sucesso")
        print(f"   Métodos disponíveis: {len(client.service._operations)}")

        # Listar alguns métodos
        metodos = list(client.service._operations.keys())[:5]
        print(f"   Exemplos de métodos: {', '.join(metodos)}")

        # Testar autenticação se credenciais estiverem disponíveis
        usuario = os.getenv('USUARIO')
        senha = os.getenv('SENHA')
        chave = os.getenv('CHAVE')

        if usuario and senha and chave:
            print("\n   Testando autenticação com condomínio código 1...")
            try:
                response = client.service.FichaCadastralCondo(
                    condominio=1,
                    usuario=usuario,
                    senha=senha,
                    chave=chave
                )
                print("   [OK] Autenticação bem-sucedida!")
                print("   [OK] Requisição de teste retornou dados")
                api_ok = True
            except Exception as e:
                erro_str = str(e)
                print(f"   [ERRO] Falha na autenticação: {erro_str[:100]}")
                problemas_encontrados.append(f"Falha na API: {erro_str[:50]}")
        else:
            print("   [AVISO] Credenciais ausentes - não foi possível testar autenticação")
            avisos.append("Não foi possível testar autenticação (credenciais ausentes)")

    except ImportError as e:
        print(f"   [ERRO] Biblioteca necessária não instalada: {e}")
        problemas_encontrados.append("Biblioteca SOAP (zeep) não instalada")
    except Exception as e:
        print(f"   [ERRO] Erro ao conectar com API: {str(e)[:100]}")
        problemas_encontrados.append(f"Erro de conexão com API: {str(e)[:50]}")

    # ========== 7. VERIFICAÇÃO DO ARQUIVO JSON DE CACHE ==========
    print_section(7, "Arquivo JSON de Cache")

    if os.path.exists('dados_condominios.json'):
        try:
            with open('dados_condominios.json', 'r') as f:
                dados_json = json.load(f)

            total_json = len(dados_json)
            print(f"   [OK] Arquivo JSON carregado com sucesso")
            print(f"   Total de condomínios no cache: {total_json}")

            if total_json == 0:
                avisos.append("Cache JSON vazio")
            elif total_json < 232:
                avisos.append(f"Cache JSON incompleto: {total_json}/232")
            else:
                print(f"   [OK] Cache JSON completo ({total_json} >= 232)")

            # Verificar estrutura de um registro
            if total_json > 0:
                primeiro_codigo = list(dados_json.keys())[0]
                primeiro_registro = dados_json[primeiro_codigo]

                if 'condominio' in primeiro_registro:
                    campos = list(primeiro_registro['condominio'].keys())
                    print(f"   Campos disponíveis: {len(campos)}")
                    print(f"   Exemplos: {', '.join(campos[:5])}")
                else:
                    avisos.append("Estrutura do JSON não padrão")

        except json.JSONDecodeError as e:
            print(f"   [ERRO] Erro ao ler JSON: {e}")
            problemas_encontrados.append("JSON corrompido ou mal formatado")
        except Exception as e:
            print(f"   [ERRO] Erro: {e}")
    else:
        print("   [AVISO] Arquivo JSON não encontrado (será criado na primeira sincronização)")

    # ========== 8. VERIFICAÇÃO DE PERMISSÕES ==========
    print_section(8, "Permissões de Arquivos")

    arquivos_verificar_permissao = ['condominios.db', 'dados_condominios.json', '.']

    for arquivo in arquivos_verificar_permissao:
        if os.path.exists(arquivo):
            try:
                pode_ler = os.access(arquivo, os.R_OK)
                pode_escrever = os.access(arquivo, os.W_OK)

                status_leitura = "[OK]" if pode_ler else "[ERRO]"
                status_escrita = "[OK]" if pode_escrever else "[ERRO]"

                print(f"   {arquivo:30s} - Leitura: {status_leitura} | Escrita: {status_escrita}")

                if not pode_escrever:
                    problemas_encontrados.append(f"Sem permissão de escrita: {arquivo}")

            except Exception as e:
                print(f"   {arquivo:30s} - Erro ao verificar: {e}")

    # ========== 9. ANÁLISE DA FUNÇÃO get_condominios() ==========
    print_section(9, "Análise do Código de Sincronização")

    if os.path.exists('app.py'):
        try:
            with open('app.py', 'r', encoding='utf-8') as f:
                conteudo = f.read()

            # Verificar se tem fallback problemático
            if "codigos = ['1', '2', '3', '4', '5']" in conteudo:
                print("   [AVISO] ALERTA: Fallback para apenas 5 códigos detectado!")
                print("      Linha problemática encontrada em get_condominios()")
                print("      Isso pode explicar por que apenas 5 condomínios são sincronizados!")
                avisos.append("Fallback de 5 códigos detectado - pode causar sincronização parcial")
            else:
                print("   [OK] Fallback problemático não encontrado")

            # Verificar timeout em dashboard_api.py
            if os.path.exists('dashboard_api.py'):
                with open('dashboard_api.py', 'r', encoding='utf-8') as f:
                    conteudo_api = f.read()

                if 'timeout=180' in conteudo_api:
                    print("   [AVISO] Timeout de 180s (3 min) pode ser insuficiente")
                    print("      Recomendado: 600s (10 min) para 232 condomínios")
                    avisos.append("Timeout pode ser insuficiente (180s)")
                elif 'timeout=600' in conteudo_api:
                    print("   [OK] Timeout adequado (600s)")

                if 'shell=True' in conteudo_api:
                    if sistema == 'Linux':
                        print("   [AVISO] shell=True no Linux pode causar problemas")
                        avisos.append("shell=True pode ser problemático no Linux")
                    else:
                        print("   [INFO] shell=True detectado (OK no Windows)")

        except Exception as e:
            print(f"   [ERRO] Erro ao analisar código: {e}")

    # ========== RESUMO FINAL ==========
    print_header("RESUMO DO DIAGNÓSTICO")

    print("\nESTATÍSTICAS:")
    print(f"   Total de condomínios no banco: {total_condominios}")
    print(f"   Arquivos críticos faltando: {len(arquivos_faltando)}")
    print(f"   Variáveis de ambiente faltando: {len(variaveis_faltando)}")
    print(f"   Módulos Python faltando: {len(modulos_faltando)}")
    print(f"   Problemas encontrados: {len(problemas_encontrados)}")
    print(f"   Avisos: {len(avisos)}")

    # Status geral
    print("\nSTATUS GERAL:")

    if len(problemas_encontrados) == 0:
        if len(avisos) == 0:
            print("   [OK] TUDO OK! Sistema pronto para sincronizar.")
        else:
            print("   [AVISO] Alguns avisos foram encontrados:")
            for aviso in avisos[:5]:
                print(f"      - {aviso}")
    else:
        print("   [ERRO] PROBLEMAS CRÍTICOS ENCONTRADOS:")
        for problema in problemas_encontrados[:10]:
            print(f"      - {problema}")

    # Próximos passos
    print("\nPRÓXIMOS PASSOS:")

    if len(problemas_encontrados) > 0:
        print("   1. Corrija os problemas críticos listados acima")
        print("   2. Execute novamente este diagnóstico")
        print("   3. Após resolver todos os problemas, teste a sincronização")
    elif total_condominios == 0:
        print("   1. Banco vazio detectado - primeira sincronização")
        print("   2. Verifique o fallback em app.py para garantir lista completa")
        print("   3. Execute: python app.py")
        print("   4. Aguarde conclusão (5-10 minutos)")
    elif total_condominios < 232:
        print("   1. Banco incompleto - execute sincronização completa")
        print("   2. Comando: python app.py")
        print("   3. Ou via API: POST /api/sincronizar")
    else:
        print("   1. Sistema OK - pronto para uso")
        print("   2. Para sincronizar: POST /api/sincronizar")
        print("   3. Ou manualmente: python app.py")

    print("\n" + "="*80)
    print("Diagnóstico concluído!")
    print("="*80)

    # Código de saída
    if len(problemas_encontrados) > 0:
        sys.exit(1)  # Erro
    else:
        sys.exit(0)  # Sucesso

if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n[AVISO] Diagnóstico interrompido pelo usuário")
        sys.exit(2)
    except Exception as e:
        print(f"\n\n[ERRO FATAL] {e}")
        import traceback
        traceback.print_exc()
        sys.exit(3)
