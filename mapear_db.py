import sqlite3
import json

def mapear_banco():
    conn = sqlite3.connect('condominios.db')
    cursor = conn.cursor()

    # Buscar todas as tabelas
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tabelas = cursor.fetchall()

    mapeamento = {}

    print("=" * 80)
    print("MAPEAMENTO COMPLETO DO BANCO DE DADOS")
    print("=" * 80)

    for tabela in tabelas:
        nome_tabela = tabela[0]

        # Pular tabelas de sistema
        if nome_tabela == 'sqlite_sequence':
            continue

        print(f"\n{'=' * 80}")
        print(f"TABELA: {nome_tabela}")
        print("=" * 80)

        # Obter informações da estrutura
        cursor.execute(f"PRAGMA table_info({nome_tabela})")
        colunas = cursor.fetchall()

        mapeamento[nome_tabela] = []

        print(f"\n{'ID':<5} {'Campo':<30} {'Tipo':<15} {'Not Null':<10} {'Default':<15} {'PK':<5}")
        print("-" * 80)

        for col in colunas:
            col_info = {
                'id': col[0],
                'nome': col[1],
                'tipo': col[2],
                'not_null': bool(col[3]),
                'default': col[4],
                'primary_key': bool(col[5])
            }
            mapeamento[nome_tabela].append(col_info)

            print(f"{col[0]:<5} {col[1]:<30} {col[2]:<15} {col[3]:<10} {str(col[4]):<15} {col[5]:<5}")

        # Contar registros
        cursor.execute(f"SELECT COUNT(*) FROM {nome_tabela}")
        count = cursor.fetchone()[0]
        print(f"\nTotal de registros: {count}")

        # Mostrar exemplo de dados (primeiro registro)
        if count > 0:
            cursor.execute(f"SELECT * FROM {nome_tabela} LIMIT 1")
            exemplo = cursor.fetchone()
            print("\nExemplo de registro:")
            for i, col in enumerate(colunas):
                valor = exemplo[i] if exemplo[i] is not None else 'NULL'
                # Limitar tamanho de valores muito longos
                if isinstance(valor, str) and len(valor) > 50:
                    valor = valor[:47] + '...'
                print(f"  {col[1]}: {valor}")

    conn.close()

    # Salvar mapeamento em JSON
    with open('mapeamento_banco.json', 'w', encoding='utf-8') as f:
        json.dump(mapeamento, f, indent=2, ensure_ascii=False)

    print("\n" + "=" * 80)
    print("Mapeamento salvo em: mapeamento_banco.json")
    print("=" * 80)

if __name__ == "__main__":
    mapear_banco()
