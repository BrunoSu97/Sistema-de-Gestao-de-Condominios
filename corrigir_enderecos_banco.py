"""
Script para corrigir endereços existentes no banco de dados
Aplica a padronização em todos os registros
"""
import sqlite3
import re
from datetime import datetime

def padronizar_endereco(endereco):
    """Padroniza endereços conforme especificações"""
    if not endereco:
        return endereco

    # Converter para maiúsculo
    endereco = str(endereco).upper().strip()

    # CORREÇÃO: Reorganizar endereços no formato "TIPO NUMERO - NOME" para "TIPO NOME NUMERO"
    padrao_invertido = r'^(RUA|AV\.|AVENIDA|AL\.|ALAMEDA|PRAÇA|PRACA|TRAVESSA|LARGO|ESTRADA)\s+(\d+(?:/\d+)?)\s*-\s*(.+)$'
    match = re.match(padrao_invertido, endereco)
    if match:
        tipo_logradouro = match.group(1)
        numero = match.group(2)
        nome_rua = match.group(3).strip()

        # Remover "BLOC" ou outros complementos
        nome_rua = re.sub(r'\s*-?\s*BLOC\s*-?\s*', ' ', nome_rua)
        nome_rua = re.sub(r'\s+', ' ', nome_rua).strip()

        # Reorganizar no formato correto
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

    # Remover vírgulas entre endereço e número
    endereco = re.sub(r',\s*(\d+)', r' \1', endereco)

    # Remover informações extras
    endereco = re.split(r'\s*–\s*', endereco)[0]
    endereco = re.split(r'\s*CEP:\s*', endereco)[0]
    endereco = re.split(r'\s*SÃO PAULO\s*', endereco)[0]
    endereco = endereco.rstrip(',').rstrip()

    # Remover bairro após vírgula
    parts = endereco.split(',')
    if len(parts) > 1:
        primeira_parte = parts[0].strip()
        if re.search(r'\d+', primeira_parte):
            segunda_parte = parts[1].strip()
            if not re.search(r'\d+', segunda_parte):
                endereco = primeira_parte

    # Remover bairros específicos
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

    # Corrigir logradouros colados
    endereco = re.sub(r'RUA([A-ZÁÉÍÓÚÃÕÇ])', r'RUA \1', endereco)
    endereco = re.sub(r'AV\.([A-ZÁÉÍÓÚÃÕÇ])', r'AV. \1', endereco)
    endereco = re.sub(r'AV\.\s*\.', 'AV.', endereco)

    # Limpeza final
    endereco = endereco.rstrip(',').rstrip()
    endereco = re.sub(r'\s+', ' ', endereco)

    return endereco.strip()


def corrigir_enderecos_banco():
    """Corrige todos os endereços no banco de dados"""
    print("="*80)
    print("CORREÇÃO DE ENDEREÇOS NO BANCO DE DADOS")
    print("="*80)
    print()

    conn = sqlite3.connect('condominios.db')
    cursor = conn.cursor()

    # Buscar todos os endereços
    cursor.execute('SELECT codigo, endereco FROM condominios WHERE endereco IS NOT NULL AND endereco != ""')
    registros = cursor.fetchall()

    total_registros = len(registros)
    registros_alterados = 0

    print(f"Total de registros a processar: {total_registros}")
    print()

    # Processar cada registro
    for codigo, endereco_original in registros:
        endereco_corrigido = padronizar_endereco(endereco_original)

        # Verificar se houve mudança
        if endereco_original != endereco_corrigido:
            registros_alterados += 1

            # Mostrar primeiras 20 correções
            if registros_alterados <= 20:
                print(f"Codigo {codigo}:")
                print(f"  ANTES:  {endereco_original}")
                print(f"  DEPOIS: {endereco_corrigido}")
                print()

            # Atualizar no banco
            cursor.execute('''
                UPDATE condominios
                SET endereco = ?,
                    data_ultima_sync_api = ?
                WHERE codigo = ?
            ''', (endereco_corrigido, datetime.now().isoformat(), codigo))

    # Commit das alterações
    conn.commit()
    conn.close()

    print("="*80)
    print(f"RESUMO:")
    print(f"  Total processados: {total_registros}")
    print(f"  Total alterados: {registros_alterados}")
    print(f"  Sem alteração: {total_registros - registros_alterados}")
    print("="*80)
    print()
    print("Correção concluída com sucesso!")


if __name__ == '__main__':
    try:
        resposta = input("Deseja corrigir todos os endereços no banco? (s/n): ")
        if resposta.lower() in ['s', 'sim', 'y', 'yes']:
            corrigir_enderecos_banco()
        else:
            print("Operação cancelada.")
    except Exception as e:
        print(f"Erro: {e}")
