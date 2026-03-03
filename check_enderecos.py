import sqlite3
import re

conn = sqlite3.connect('condominios.db')
cursor = conn.cursor()

# Contar endereços com formato antigo (TIPO NUMERO - NOME)
padrao_antigo = r'^(RUA|AV\.|AVENIDA|AL\.|ALAMEDA|PRAÇA|PRACA|TRAVESSA|LARGO|ESTRADA)\s+(\d+(?:/\d+)?)\s*-\s*(.+)$'

cursor.execute('SELECT codigo, endereco FROM condominios WHERE endereco IS NOT NULL AND endereco != ""')
registros = cursor.fetchall()

total_geral = len(registros)
total_incorreto = 0
exemplos_incorretos = []

for codigo, endereco in registros:
    if re.match(padrao_antigo, endereco.upper()):
        total_incorreto += 1
        if len(exemplos_incorretos) < 5:
            exemplos_incorretos.append(f"  Código {codigo}: {endereco}")

conn.close()

print("="*80)
print("ANÁLISE DE ENDEREÇOS NO BANCO DE DADOS")
print("="*80)
print(f"Total de endereços no banco: {total_geral}")
print(f"Endereços com formato antigo (precisam correção): {total_incorreto}")
if total_geral > 0:
    percentual = (total_incorreto/total_geral*100)
    print(f"Percentual que precisa correção: {percentual:.1f}%")
print("="*80)

if exemplos_incorretos:
    print("\nExemplos de endereços que serão corrigidos:")
    for exemplo in exemplos_incorretos:
        print(exemplo)
    print("="*80)

if total_incorreto > 0:
    print(f"\nRecomendação: Execute o script corrigir_enderecos_banco.py para corrigir {total_incorreto} endereço(s)")
else:
    print("\nTodos os endereços já estão no formato correto!")
