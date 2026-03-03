# Patches para Aplicar no Servidor

Correcoes especificas para o servidor Linux para resolver problemas de sincronizacao.

---

## Patch 1: Corrigir app.py - Funcao get_condominios()

**Arquivo:** `app.py`
**Problema:** Quando o banco esta vazio, retorna apenas poucos codigos de teste

### Codigo Problematico:

```python
def get_condominios():
    """Busca codigos de condominios existentes no banco SQLite"""
    try:
        conn = sqlite3.connect('condominios.db')
        cursor = conn.cursor()
        cursor.execute('SELECT codigo FROM condominios ORDER BY codigo')
        codigos = [str(row[0]) for row in cursor.fetchall()]
        conn.close()

        if not codigos:
            codigos = ['1', '2', '3', '4', '5']  # Apenas 5 codigos!

        return codigos
    except Exception as e:
        print(f"[ERRO] Erro ao buscar codigos do banco: {e}")
        return ['1', '2', '3', '4', '5', '10', '20', '30', '40', '50']  # Apenas 10!
```

### Codigo Corrigido:

```python
def get_condominios():
    """Busca codigos de condominios existentes no banco SQLite"""
    try:
        conn = sqlite3.connect('condominios.db')
        cursor = conn.cursor()
        cursor.execute('SELECT codigo FROM condominios ORDER BY codigo')
        codigos = [str(row[0]) for row in cursor.fetchall()]
        conn.close()

        # CORRIGIDO: Se nao ha codigos, usar range completo
        if not codigos:
            print("[AVISO] Banco vazio! Usando range completo de codigos (1-300)...")
            codigos = [str(i) for i in range(1, 301)]

        print(f"[INFO] Total de codigos a sincronizar: {len(codigos)}")
        return codigos
    except Exception as e:
        print(f"[ERRO] Erro ao buscar codigos do banco: {e}")
        print("[FALLBACK] Usando range completo de codigos (1-300)...")
        return [str(i) for i in range(1, 301)]
```

---

## Patch 2: Corrigir dashboard_api.py - Timeout e shell=True

**Arquivo:** `dashboard_api.py`
**Problemas:**
1. Timeout de 180s insuficiente (precisa de ~600s para 200+ condominios)
2. `shell=True` problematico no Linux

### Codigo Problematico:

```python
process = subprocess.Popen([sys.executable, app_path],
                         stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE,
                         text=True,
                         shell=True,         # Problematico no Linux
                         cwd=current_dir)

stdout, stderr = process.communicate(timeout=180)  # 3 minutos - insuficiente
```

### Codigo Corrigido:

```python
process = subprocess.Popen(
    [sys.executable, app_path],
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
    shell=False,              # Funciona em Windows e Linux
    cwd=current_dir,
    env=os.environ.copy()     # Garantir variaveis de ambiente
)

# Timeout de 600s (10 minutos)
# Calculo: 200+ condominios x 2s por requisicao = ~400s + margem
stdout, stderr = process.communicate(timeout=600)
```

---

## Patch 3: Adicionar Logs Detalhados em app.py

**Adicionar ao loop principal:**

```python
for i, codigo_condominio in enumerate(codigos_condominios, 1):
    # Logs detalhados
    if i % 50 == 0 or i == len(codigos_condominios):
        print(f"[SYNC] Processando condominio {i}/{len(codigos_condominios)}")

    if i % 10 == 0:
        print(f"[PROGRESSO] {i}/{len(codigos_condominios)} concluidos "
              f"({(i/len(codigos_condominios)*100):.1f}%)")
```

---

## Patch 4: Verificar Variaveis de Ambiente

**Script de verificacao: `check_env.sh`**

```bash
#!/bin/bash
echo "=== Verificando Variaveis de Ambiente ==="

[ -z "$USUARIO" ] && echo "[ERRO] USUARIO nao definida" || echo "[OK] USUARIO: ${USUARIO:0:10}..."
[ -z "$SENHA" ] && echo "[ERRO] SENHA nao definida" || echo "[OK] SENHA: ********"
[ -z "$CHAVE" ] && echo "[ERRO] CHAVE nao definida" || echo "[OK] CHAVE: ${CHAVE:0:10}..."

echo ""
echo "=== Verificando Arquivos ==="
[ -f "condominios.db" ] && echo "[OK] condominios.db existe" || echo "[ERRO] condominios.db nao existe"
[ -f ".env" ] && echo "[OK] .env existe" || echo "[ERRO] .env nao existe"
[ -f "app.py" ] && echo "[OK] app.py existe" || echo "[ERRO] app.py nao existe"

echo ""
echo "=== Banco SQLite ==="
sqlite3 condominios.db "SELECT COUNT(*) as total FROM condominios;" 2>/dev/null || echo "[ERRO] Erro ao acessar banco"
```

---

## Resumo das Alteracoes

| Arquivo | Alteracao | Prioridade |
|---------|-----------|------------|
| `app.py` | Fallback de poucos codigos para range completo (1-300) | CRITICA |
| `dashboard_api.py` | `shell=True` -> `shell=False` | CRITICA |
| `dashboard_api.py` | `timeout=180` -> `timeout=600` | CRITICA |
| `dashboard_api.py` | Adicionar `env=os.environ.copy()` | IMPORTANTE |
| `app.py` | Adicionar logs detalhados de progresso | OPCIONAL |

---

## Instrucoes de Aplicacao

### Opcao 1: Edicao Manual

```bash
# 1. Conectar no servidor
ssh usuario@servidor

# 2. Entrar no container
docker exec -it condominios_sistema bash

# 3. Fazer backup dos arquivos
cp app.py app.py.backup
cp dashboard_api.py dashboard_api.py.backup

# 4. Editar e aplicar patches
nano app.py           # Aplicar Patch 1
nano dashboard_api.py # Aplicar Patch 2

# 5. Reiniciar container
exit
docker restart condominios_sistema

# 6. Testar
curl -X POST http://localhost:5333/api/sincronizar
```

### Opcao 2: Script Automatico

```bash
#!/bin/bash
echo "Aplicando patches no sistema..."

# Backup com timestamp
cp app.py app.py.backup.$(date +%Y%m%d_%H%M%S)
cp dashboard_api.py dashboard_api.py.backup.$(date +%Y%m%d_%H%M%S)

# Patch 1: app.py - fallback de codigos
sed -i "s/codigos = \['1', '2', '3', '4', '5'\]/codigos = [str(i) for i in range(1, 301)]/g" app.py

# Patch 2: dashboard_api.py - shell e timeout
sed -i 's/shell=True/shell=False/g' dashboard_api.py
sed -i 's/timeout=180/timeout=600/g' dashboard_api.py

echo "Patches aplicados! Backups salvos em: *.backup.*"
```

---

## Verificacao Pos-Patch

```bash
# 1. Executar diagnostico
docker exec -it condominios_sistema python diagnostico_sync.py

# 2. Testar sincronizacao manual
docker exec -it condominios_sistema python app.py

# 3. Verificar resultado
docker exec -it condominios_sistema sqlite3 condominios.db "SELECT COUNT(*) FROM condominios;"

# 4. Testar via API
curl -X POST http://localhost:5333/api/sincronizar
```

---

## Rollback

Se algo der errado:

```bash
# Restaurar backups
cp app.py.backup app.py
cp dashboard_api.py.backup dashboard_api.py

# Reiniciar container
docker restart condominios_sistema
```
