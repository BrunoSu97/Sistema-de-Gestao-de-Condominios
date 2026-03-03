# Arquitetura do Sistema

## Visao Geral

O sistema segue uma arquitetura em camadas, onde cada componente tem responsabilidade bem definida.

```
+-------------------------------------------------------------------+
|                        FONTES DE DADOS                             |
|                                                                    |
|   +------------------+              +-------------------+          |
|   |   ERP Externo    |              | Sistema Web       |          |
|   |   (API SOAP)     |              | (Concessionaria)  |          |
|   +--------+---------+              +--------+----------+          |
|            |                                 |                     |
|         WSDL/SOAP                      Selenium/HTTP               |
+-------------------------------------------------------------------+
             |                                 |
             v                                 v
+-------------------------------------------------------------------+
|                     CAMADA DE COLETA                               |
|                                                                    |
|   +------------------+              +-------------------+          |
|   |     app.py       |              | scraper/          |          |
|   | Motor de Sync    |              | scraper.py        |          |
|   |                  |              |                   |          |
|   | - Conexao SOAP   |              | - Login auto      |          |
|   | - Iteracao       |              | - Navegacao       |          |
|   | - Tratamento err |              | - Paginacao       |          |
|   +--------+---------+              | - Extracao dados  |          |
|            |                        +--------+----------+          |
+-------------------------------------------------------------------+
             |                                 |
             v                                 v
+-------------------------------------------------------------------+
|                  CAMADA DE PROCESSAMENTO                           |
|                                                                    |
|   +---------------------+    +------------------------+           |
|   | corrigir_encoding() |    | corretor_ortografico   |           |
|   | Unicode -> UTF-8    |    | .py                    |           |
|   +---------------------+    | - Cidades brasileiras  |           |
|                              | - Bairros              |           |
|   +---------------------+    | - Nomes proprios       |           |
|   | padronizar_endereco |    +------------------------+           |
|   | ()                  |                                          |
|   | - 40+ regras regex  |    +------------------------+           |
|   | - Abreviacoes       |    | limpar_campo_texto()   |           |
|   | - Formatos BR       |    | - Strip/Upper          |           |
|   +---------------------+    | - Remover duplicatas   |           |
|                              +------------------------+           |
+-------------------------------------------------------------------+
             |
             v
+-------------------------------------------------------------------+
|                   CAMADA DE PERSISTENCIA                           |
|                                                                    |
|   +------------------+  +---------------+  +----------------+     |
|   | condominios.db   |  | dados.json    |  | dados.xlsx     |     |
|   | (SQLite)         |  | (Backup JSON) |  | (Relatorios)   |     |
|   |                  |  +---------------+  +----------------+     |
|   | Tabelas:         |                                            |
|   | - condominios    |  Campos (26+):                             |
|   | - dados_concecc. |  codigo, nome, endereco, bairro,           |
|   |                  |  cidade, cep, cnpj, sindico, gerente,      |
|   | Controle:        |  telefone, email, unidades, blocos,        |
|   | - edicoes_manuais|  vagas, elevadores, areas, conselheiros,   |
|   | - timestamps     |  data_sync, campos_editados_manual...      |
|   +--------+---------+                                            |
+-------------------------------------------------------------------+
             |
             v
+-------------------------------------------------------------------+
|                     CAMADA DE API                                  |
|                                                                    |
|   +----------------------------------------------------------+   |
|   |                  dashboard_api.py                         |   |
|   |                  Flask REST API                           |   |
|   |                                                          |   |
|   |  Endpoints:                                              |   |
|   |  GET  /api/condominios         - Listar (paginado)      |   |
|   |  GET  /api/condominios/<id>    - Detalhes               |   |
|   |  POST /api/condominios         - Criar                  |   |
|   |  PUT  /api/condominios/<id>    - Atualizar              |   |
|   |  DELETE /api/condominios/<id>  - Remover                |   |
|   |  GET  /api/buscar?q=           - Busca textual          |   |
|   |  GET  /api/stats               - Estatisticas           |   |
|   |  POST /api/sincronizar         - Trigger sync           |   |
|   |  POST /api/login               - Autenticacao           |   |
|   |  GET  /api/concessionaria      - Dados concessionaria   |   |
|   |                                                          |   |
|   |  Middleware:                                             |   |
|   |  - CORS habilitado                                      |   |
|   |  - Autenticacao SHA-256                                  |   |
|   |  - Padronizacao automatica de enderecos                  |   |
|   +----------------------------------------------------------+   |
|                            |                                      |
|                       porta 5333                                  |
+-------------------------------------------------------------------+
             |
             v
+-------------------------------------------------------------------+
|                     CONSUMIDORES                                   |
|                                                                    |
|   +------------------+    +-------------------+                   |
|   | Dashboard Web    |    | Postman / curl    |                   |
|   | (Frontend)       |    | (Testes/Debug)    |                   |
|   +------------------+    +-------------------+                   |
+-------------------------------------------------------------------+


+-------------------------------------------------------------------+
|                  FERRAMENTAS DEVOPS                                |
|                                                                    |
|   +---------------------+    +-------------------------+          |
|   | diagnostico_sync.py |    | aplicar_patches.py      |          |
|   | - Saude do sistema  |    | - Correcoes automaticas |          |
|   | - Conectividade API |    | - Dry-run mode          |          |
|   | - Integridade banco |    | - Backup automatico     |          |
|   | - Variaveis env     |    | - Verificacao pos-patch |          |
|   +---------------------+    +-------------------------+          |
|                                                                    |
|   +---------------------+    +-------------------------+          |
|   | corrigir_servidor.sh|    | mapear_db.py            |          |
|   | - Correcao Linux    |    | - Introspeccao schema   |          |
|   | - Permissoes        |    | - Contagem registros    |          |
|   | - Docker restart    |    | - Exporta mapeamento    |          |
|   +---------------------+    +-------------------------+          |
+-------------------------------------------------------------------+
```

---

## Fluxo de Sincronizacao

```
1. INICIO
   |
2. Carregar credenciais (.env)
   |
3. Conectar API SOAP (WSDL)
   |
4. Buscar codigos de condominios do banco
   |
5. Para cada condominio:
   |   |
   |   5a. Requisicao SOAP -> FichaCadastralCondo(codigo)
   |   |
   |   5b. Serializar resposta XML -> dict Python
   |   |
   |   5c. Pipeline de limpeza:
   |   |    - corrigir_encoding()
   |   |    - limpar_campo_texto()
   |   |    - padronizar_endereco()
   |   |    - corretor.corrigir()
   |   |
   |   5d. Verificar edicoes manuais
   |   |    - Se campo foi editado manualmente -> preservar valor manual
   |   |    - Se campo nao foi editado -> atualizar com API
   |   |
   |   5e. INSERT ou UPDATE no SQLite
   |
6. Exportar JSON (backup)
   |
7. Exportar Excel (relatorios)
   |
8. FIM - Resumo: inseridos / atualizados / erros
```

---

## Protecao de Edicoes Manuais

Mecanismo central do sistema que evita que sincronizacoes automaticas sobrescrevam dados curados manualmente:

```
                  API SOAP retorna novo valor
                          |
                          v
              +---------------------------+
              | Campo foi editado         |
              | manualmente?              |
              +---------------------------+
              |                           |
             SIM                         NAO
              |                           |
              v                           v
   +-------------------+      +-------------------+
   | PRESERVAR valor   |      | ATUALIZAR com     |
   | manual do banco   |      | valor da API      |
   +-------------------+      +-------------------+
```

O controle e feito por:
- Coluna `campos_editados_manual` (JSON) - lista de campos editados pelo usuario
- Timestamp `ultima_edicao_manual` - data da ultima edicao
- Na atualizacao via API, cada campo e verificado individualmente

---

## Banco de Dados

### Tabela: condominios

| Campo | Tipo | Descricao |
|-------|------|-----------|
| id | INTEGER PK | Chave primaria auto-increment |
| codigo | INTEGER UNIQUE | Codigo do condominio no ERP |
| nome | TEXT | Nome do condominio |
| endereco | TEXT | Endereco padronizado |
| bairro | TEXT | Bairro |
| cidade | TEXT | Cidade |
| cep | TEXT | CEP |
| cnpj | TEXT | CNPJ do condominio |
| sindico | TEXT | Nome do sindico |
| gerente | TEXT | Nome do gerente |
| telefone | TEXT | Telefone de contato |
| email | TEXT | Email de contato |
| unidades | INTEGER | Numero de unidades |
| blocos | INTEGER | Numero de blocos |
| vagas | INTEGER | Vagas de garagem |
| elevadores | INTEGER | Numero de elevadores |
| areas_comuns | TEXT | Descricao das areas comuns |
| conselheiros | TEXT | Nomes dos conselheiros |
| data_sync | TEXT | Timestamp da ultima sincronizacao |
| campos_editados_manual | TEXT | JSON com lista de campos editados |
| ultima_edicao_manual | TEXT | Timestamp da ultima edicao manual |
| ... | ... | Outros campos cadastrais |

### Tabela: dados_concessionaria

| Campo | Tipo | Descricao |
|-------|------|-----------|
| id | INTEGER PK | Chave primaria |
| codigo_condominio | INTEGER | FK para condominios.codigo |
| codigo_concessionaria | TEXT | Codigo no sistema da concessionaria |
| dados_json | TEXT | Dados coletados via scraper |
| data_importacao | TEXT | Timestamp da importacao |
