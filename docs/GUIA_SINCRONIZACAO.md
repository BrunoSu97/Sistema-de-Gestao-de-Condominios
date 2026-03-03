# Guia Completo de Sincronizacao

## Sumario

1. [Como Funciona a Sincronizacao](#como-funciona)
2. [Fluxo Completo de Dados](#fluxo-de-dados)
3. [Diferencas Windows vs Linux](#diferencas-plataformas)
4. [Problemas Comuns no Servidor](#problemas-servidor)
5. [Solucao: Corrigir Sincronizacao](#solucao)
6. [Checklist de Diagnostico](#checklist)

---

## Como Funciona a Sincronizacao

### Arquitetura do Sistema

```
+----------------------------------------------------------+
|  CAMADA 1: COLETA DE DADOS (app.py)                      |
|  - Busca codigos existentes no banco SQLite              |
|  - Faz requisicoes SOAP para API externa                 |
|  - Processa e limpa dados (enderecos, nomes, etc.)       |
|  - Salva em JSON, Excel e SQLite                         |
+----------------------------------------------------------+
                            |
+----------------------------------------------------------+
|  CAMADA 2: API REST (dashboard_api.py)                   |
|  - Endpoint POST /api/sincronizar                        |
|  - Executa app.py como subprocess                        |
|  - Retorna resultado via JSON                            |
+----------------------------------------------------------+
                            |
+----------------------------------------------------------+
|  CAMADA 3: PERSISTENCIA (condominios.db)                 |
|  - SQLite com 200+ condominios                           |
|  - Controle de edicoes manuais                           |
|  - Timestamps de sincronizacao                           |
+----------------------------------------------------------+
```

---

## Fluxo Completo de Dados

### Passo 1: Buscar Codigos de Condominios

**Arquivo:** `app.py`

```python
def get_condominios():
    """Busca codigos de condominios existentes no banco SQLite"""
    try:
        conn = sqlite3.connect('condominios.db')
        cursor = conn.cursor()
        cursor.execute('SELECT codigo FROM condominios ORDER BY codigo')
        codigos = [str(row[0]) for row in cursor.fetchall()]
        conn.close()

        # Se nao ha codigos no banco, usar uma lista inicial
        if not codigos:
            codigos = [str(i) for i in range(1, 301)]

        return codigos
```

**Ponto de atencao:** Se o banco estiver vazio, e importante ter um fallback com range completo para cobrir todos os condominios possiveis.

### Passo 2: Iterar e Coletar Dados da API

**Arquivo:** `app.py`

```python
for i, codigo_condominio in enumerate(codigos_condominios, 1):
    if i % 50 == 0 or i == len(codigos_condominios):
        print(f"[SYNC] Processando condominio {i}/{len(codigos_condominios)}")

    try:
        # Requisicao SOAP para API externa
        response = client.service.FichaCadastralCondo(
            condominio=int(codigo_condominio),
            usuario=os.getenv('USUARIO'),
            senha=os.getenv('SENHA'),
            chave=os.getenv('CHAVE')
        )
        # Processar dados, limpar enderecos, normalizar nomes...
    except Exception as e:
        continue  # Ignora erros e continua
```

**Credenciais necessarias no `.env`:**
```env
USUARIO=seu_usuario
SENHA=sua_senha
CHAVE=sua_chave
```

### Passo 3: Sincronizar com Banco de Dados

**Arquivo:** `app.py`

```python
def sincronizar_com_banco(dados_json):
    """Sincroniza dados do JSON com o banco SQLite"""
    conn = sqlite3.connect('condominios.db')
    cursor = conn.cursor()

    for codigo_str, dados in dados_json.items():
        codigo = int(codigo_str)
        condominio = dados['condominio']

        cursor.execute('SELECT * FROM condominios WHERE codigo = ?', (codigo,))
        registro_existe = cursor.fetchone()

        if not registro_existe:
            # INSERIR novo condominio
            cursor.execute('INSERT INTO condominios (...) VALUES (...)')
        else:
            # ATUALIZAR condominio existente
            # Respeitar edicoes manuais
            cursor.execute('UPDATE condominios SET ... WHERE codigo = ?')

    conn.commit()
```

### Passo 4: Endpoint de Sincronizacao via API

**Arquivo:** `dashboard_api.py`

```python
@app.route('/api/sincronizar', methods=['POST'])
def sincronizar_dados():
    """Executa a sincronizacao dos dados atraves do app.py"""

    current_dir = os.path.dirname(os.path.abspath(__file__))
    app_path = os.path.join(current_dir, 'app.py')

    process = subprocess.Popen(
        [sys.executable, app_path],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        shell=False,
        cwd=current_dir,
        env=os.environ.copy()
    )

    stdout, stderr = process.communicate(timeout=600)
```

---

## Diferencas Windows vs Linux

| Aspecto | Windows (Local) | Linux (Servidor) |
|---------|----------------|------------------|
| **Shell** | `shell=True` funciona | `shell=False` recomendado |
| **Path do Python** | `sys.executable` -> `python.exe` | `sys.executable` -> `/usr/bin/python3` |
| **Separador de Path** | `\` (backslash) | `/` (forward slash) |
| **Variaveis de Ambiente** | Arquivo `.env` na raiz | Container pode nao carregar `.env` |
| **Permissoes** | Geralmente sem restricoes | Pode ter restricoes de escrita no SQLite |
| **Banco SQLite** | Arquivo local direto | Pode estar em volume Docker |
| **Timeout** | Sem limitacoes | Container pode ter limite de CPU/memoria |

---

## Problemas Comuns no Servidor

### Problema 1: Banco de Dados Vazio ou Incompleto

**Sintoma:** Sincronizacao retorna poucos condominios

**Causa:** Funcao `get_condominios()` retorna lista limitada quando banco esta vazio

**Solucao:**
```python
# Usar range completo como fallback
if not codigos:
    codigos = [str(i) for i in range(1, 301)]
```

### Problema 2: Variaveis de Ambiente Nao Carregadas

**Sintoma:** Erro de autenticacao na API

**Solucao no docker-compose.yml:**
```yaml
services:
  app:
    environment:
      - USUARIO=${USUARIO}
      - SENHA=${SENHA}
      - CHAVE=${CHAVE}
    env_file:
      - .env
```

### Problema 3: Timeout Insuficiente

**Sintoma:** Sincronizacao e interrompida antes de terminar

**Calculo:**
- 200+ condominios x ~2 segundos por requisicao SOAP = ~400-500 segundos
- Timeout recomendado: **600 segundos (10 minutos)**

```python
stdout, stderr = process.communicate(timeout=600)
```

### Problema 4: shell=True no Linux

**Sintoma:** Processo nao inicia ou falha silenciosamente

**Solucao:**
```python
process = subprocess.Popen(
    [sys.executable, app_path],
    shell=False,  # Funciona em ambas plataformas
    env=os.environ.copy()
)
```

### Problema 5: Permissoes do Banco SQLite

**Sintoma:** Erro "database is locked" ou "unable to open database"

**Solucao:**
```bash
chmod 666 condominios.db
chmod 777 .  # Diretorio precisa permitir escrita
```

---

## Solucao: Corrigir Sincronizacao

### Docker Compose Recomendado

```yaml
version: '3.8'

services:
  condominios_app:
    build: .
    container_name: condominios_sistema
    ports:
      - "5333:5333"
    volumes:
      - ./condominios.db:/app/condominios.db
      - ./dados_condominios.json:/app/dados_condominios.json
    environment:
      - USUARIO=${USUARIO}
      - SENHA=${SENHA}
      - CHAVE=${CHAVE}
    env_file:
      - .env
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:5333/api/stats"]
      interval: 30s
      timeout: 10s
      retries: 3
```

### Dockerfile Recomendado

```dockerfile
FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \
    curl sqlite3 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN chmod +x *.py && \
    chmod 666 condominios.db || true

EXPOSE 5333

HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:5333/api/stats || exit 1

CMD ["python", "dashboard_api.py"]
```

---

## Checklist de Diagnostico

### Quando a sincronizacao nao funciona corretamente:

- [ ] **1. Verificar banco de dados**
  ```bash
  sqlite3 condominios.db "SELECT COUNT(*) FROM condominios;"
  ```

- [ ] **2. Verificar variaveis de ambiente**
  ```bash
  docker exec -it condominios_sistema env | grep -E 'USUARIO|SENHA|CHAVE'
  ```

- [ ] **3. Verificar logs do container**
  ```bash
  docker logs condominios_sistema --tail 100
  ```

- [ ] **4. Verificar timeout**
  ```bash
  docker exec -it condominios_sistema python app.py
  ```

- [ ] **5. Verificar permissoes**
  ```bash
  docker exec -it condominios_sistema ls -la condominios.db
  ```

- [ ] **6. Executar diagnostico**
  ```bash
  docker exec -it condominios_sistema python diagnostico_sync.py
  ```

---

## Teste Final

Apos aplicar as correcoes:

```bash
# 1. Reconstruir container
docker-compose down
docker-compose build --no-cache
docker-compose up -d

# 2. Executar diagnostico
docker exec -it condominios_sistema python diagnostico_sync.py

# 3. Testar sincronizacao manual
docker exec -it condominios_sistema python app.py

# 4. Verificar resultado
docker exec -it condominios_sistema sqlite3 condominios.db "SELECT COUNT(*) FROM condominios;"

# 5. Testar via API
curl -X POST http://localhost:5333/api/sincronizar

# 6. Verificar resultado final
curl http://localhost:5333/api/stats
```
