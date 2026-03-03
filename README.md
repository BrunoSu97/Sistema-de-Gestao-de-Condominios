# Sistema de Gestao de Condominios

![Python](https://img.shields.io/badge/Python-3.11+-blue?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-2.0+-green?logo=flask&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-3-003B57?logo=sqlite&logoColor=white)
![Selenium](https://img.shields.io/badge/Selenium-4.15-43B02A?logo=selenium&logoColor=white)

Sistema completo para gestao de dados cadastrais de condominios, integrando API SOAP, REST API, web scraping e banco de dados SQLite. O sistema sincroniza dados de um ERP externo, padroniza enderecos, corrige ortografia e disponibiliza tudo via dashboard API.

---

## Funcionalidades

### Sincronizacao SOAP (app.py)
- Integracao com API SOAP (WSDL) para coleta de fichas cadastrais
- Processamento de 200+ condominios com tratamento de erros individual
- Pipeline de limpeza de dados: encoding Unicode, normalizacao de enderecos, correcao ortografica
- Protecao de edicoes manuais - campos editados pelo usuario nao sao sobrescritos pela API
- Exportacao para JSON, Excel e SQLite

### API REST (dashboard_api.py)
- 15+ endpoints RESTful com Flask
- CRUD completo de condominios com validacao
- Paginacao, filtros e busca textual
- Autenticacao por hash SHA-256
- Padronizacao automatica de enderecos (40+ regras regex)
- Integracao com dados de concessionaria (rota dedicada)
- Endpoint de sincronizacao via subprocess
- Estatisticas e metricas do banco

### Web Scraper (scraper/)
- Scraping com Selenium para coleta de dados complementares
- Navegacao automatizada com tratamento de paginacao
- Multiplas estrategias de clique (JavaScript, ActionChains, scroll)
- Exportacao de dados para JSON com timestamps
- Tratamento robusto de erros e timeouts

### Ferramentas de Apoio
- **Corretor ortografico** - Correcao automatica de nomes de cidades e bairros brasileiros
- **Padronizador de enderecos** - 40+ regras regex para formatos brasileiros (RUA, AV., AL., etc.)
- **Diagnostico do sistema** - Verificacao completa de saude (banco, API, env, dependencias)
- **Sistema de patches** - Aplicacao automatizada de correcoes com dry-run e backup
- **Introspeccao de banco** - Mapeamento automatico de schema e dados

---

## Arquitetura

```
                        +------------------+
                        |   ERP Externo    |
                        |   (API SOAP)     |
                        +--------+---------+
                                 |
                          WSDL / SOAP
                                 |
                        +--------v---------+
                        |     app.py       |
                        | Motor de Sync    |
                        | - Coleta dados   |
                        | - Limpa/padroniza|
                        | - Protege edicoes|
                        +--------+---------+
                                 |
              +------------------+------------------+
              |                  |                  |
     +--------v------+  +-------v-------+  +-------v--------+
     | condominios.db|  | dados.json    |  | dados.xlsx     |
     | (SQLite)      |  | (Backup)      |  | (Relatorios)   |
     +--------+------+  +---------------+  +----------------+
              |
     +--------v---------+     +-------------------+
     | dashboard_api.py |     |    scraper/       |
     | API REST Flask   |     | Web Scraper       |
     | - CRUD           |     | - Selenium        |
     | - Busca/Filtros  |     | - Dados extras    |
     | - Auth SHA-256   |     +-------------------+
     | - Sync trigger   |
     | - Estatisticas   |
     +--------+---------+
              |
     +--------v---------+
     |   Dashboard      |
     |   (Frontend)     |
     +------------------+
```

---

## Tecnologias

| Componente | Tecnologia |
|-----------|------------|
| Linguagem | Python 3.11+ |
| API SOAP | Zeep (cliente WSDL) |
| API REST | Flask + Flask-CORS |
| Banco de Dados | SQLite3 |
| Web Scraping | Selenium + WebDriver Manager |
| Dados | Pandas, OpenPyXL |
| Config | python-dotenv |
| Deploy | Docker, Linux (compativel Windows) |

---

## Instalacao

### Pre-requisitos
- Python 3.11 ou superior
- pip

### Setup

```bash
# Clonar o repositorio
git clone https://github.com/seu-usuario/sistema-gestao-condominios.git
cd sistema-gestao-condominios

# Criar ambiente virtual
python -m venv venv
source venv/bin/activate  # Linux/Mac
# ou
venv\Scripts\activate     # Windows

# Instalar dependencias
pip install -r requirements.txt

# Configurar variaveis de ambiente
cp .env.example .env
# Editar .env com suas credenciais
```

### Configuracao do Scraper (opcional)

```bash
cd scraper/
pip install -r requirements.txt
cp .env.example .env
# Editar .env com credenciais do scraper
```

---

## Uso

### Executar sincronizacao SOAP

```bash
python app.py
```

Saida esperada:
```
[SYNC] Iniciando sincronizacao...
[SYNC] Processando condominio 50/232
[SYNC] Processando condominio 100/232
...
[SYNC] Concluido! 232 condominios processados.
[SYNC] Inseridos: 5 | Atualizados: 227 | Erros: 0
```

### Iniciar API REST

```bash
python dashboard_api.py
```

A API fica disponivel em `http://localhost:5333`

### Principais Endpoints

| Metodo | Rota | Descricao |
|--------|------|-----------|
| GET | `/api/condominios` | Lista com paginacao e filtros |
| GET | `/api/condominios/<id>` | Detalhes de um condominio |
| POST | `/api/condominios` | Criar novo condominio |
| PUT | `/api/condominios/<id>` | Atualizar condominio |
| DELETE | `/api/condominios/<id>` | Remover condominio |
| GET | `/api/buscar?q=termo` | Busca textual |
| GET | `/api/stats` | Estatisticas do banco |
| POST | `/api/sincronizar` | Disparar sincronizacao SOAP |
| POST | `/api/login` | Autenticacao (SHA-256) |
| GET | `/api/concessionaria` | Dados da concessionaria |
| POST | `/api/concessionaria/importar` | Importar dados da concessionaria |

### Exemplos de requisicao

```bash
# Listar condominios com paginacao
curl http://localhost:5333/api/condominios?page=1&per_page=20

# Buscar por nome
curl http://localhost:5333/api/buscar?q=residencial

# Estatisticas
curl http://localhost:5333/api/stats

# Sincronizar dados da API SOAP
curl -X POST http://localhost:5333/api/sincronizar
```

### Executar Scraper

```bash
cd scraper/
python scraper.py
```

### Ferramentas de diagnostico

```bash
# Diagnostico completo do sistema
python diagnostico_sync.py

# Mapear schema do banco
python mapear_db.py

# Verificar enderecos
python check_enderecos.py

# Aplicar patches (com dry-run)
python aplicar_patches.py --dry-run
```

---

## Estrutura do Projeto

```
.
├── app.py                     # Motor de sincronizacao SOAP
├── dashboard_api.py           # API REST Flask (15+ endpoints)
├── corretor_ortografico.py    # Correcao ortografica PT-BR
├── corrigir_enderecos_banco.py # Padronizacao de enderecos em lote
├── check_enderecos.py         # Validacao de formatos de endereco
├── mapear_db.py               # Introspeccao do schema SQLite
├── debug_api_fields.py        # Debug de campos da API SOAP
├── diagnostico_sync.py        # Diagnostico completo do sistema
├── aplicar_patches.py         # Sistema automatizado de patches
├── corrigir_servidor.sh       # Script de correcao para Linux
├── requirements.txt           # Dependencias Python
├── .env.example               # Template de variaveis de ambiente
├── .gitignore
│
├── scraper/                   # Modulo de web scraping
│   ├── scraper.py             # Scraper Selenium
│   ├── requirements.txt       # Dependencias do scraper
│   └── .env.example           # Template de credenciais
│
└── docs/                      # Documentacao tecnica
    ├── ARQUITETURA.md         # Diagrama de arquitetura detalhado
    ├── GUIA_SINCRONIZACAO.md  # Guia de sincronizacao e troubleshooting
    └── PATCHES.md             # Documentacao do sistema de patches
```

---

## Destaques Tecnicos

- **Protecao de edicoes manuais**: O sistema rastreia campos editados manualmente e os preserva durante sincronizacoes automaticas, evitando perda de dados curados por humanos.

- **Pipeline de limpeza de dados**: Cadeia de processamento com correcao de encoding Unicode, normalizacao de enderecos brasileiros (40+ regras regex) e correcao ortografica de cidades/bairros.

- **Compatibilidade cross-platform**: Funciona em Windows (desenvolvimento) e Linux/Docker (producao) com deteccao automatica de plataforma.

- **Sistema de patches com dry-run**: Aplicacao de correcoes automatizadas com modo de teste, backup automatico e verificacao pos-aplicacao.

- **Diagnostico integrado**: Ferramenta que verifica todas as dependencias, conectividade com API, integridade do banco, variaveis de ambiente e permissoes do sistema.

---

## Licenca

Este projeto e disponibilizado como portfolio. O codigo demonstra padroes e habilidades de desenvolvimento.
Dados sensiveis, credenciais e informacoes de clientes foram removidos.
