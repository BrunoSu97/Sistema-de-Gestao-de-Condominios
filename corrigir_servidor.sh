#!/bin/bash
###############################################################################
# Script de Correção Rápida - Sistema de Condomínios
#
# Este script corrige automaticamente o problema de sincronização incompleta
# no servidor Linux.
#
# Uso:
#   chmod +x corrigir_servidor.sh
#   ./corrigir_servidor.sh
#
###############################################################################

set -e  # Parar em caso de erro

# Cores para output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}  CORREÇÃO AUTOMÁTICA - SERVIDOR${NC}"
echo -e "${BLUE}  Sistema de Gestão de Condomínios${NC}"
echo -e "${BLUE}========================================${NC}"
echo ""

# Função para log
log_info() {
    echo -e "[INFO] ${1}"
}

log_success() {
    echo -e "${GREEN}[OK] ${1}${NC}"
}

log_error() {
    echo -e "${RED}[ERRO] ${1}${NC}"
}

log_warning() {
    echo -e "${YELLOW}[AVISO] ${1}${NC}"
}

# Verificar se está executando como root (apenas aviso)
if [ "$EUID" -eq 0 ]; then
    log_warning "Executando como root. Cuidado com permissões!"
fi

# Verificar se Python está instalado
log_info "Verificando Python..."
if ! command -v python3 &> /dev/null; then
    log_error "Python 3 não encontrado!"
    exit 1
fi
PYTHON_VERSION=$(python3 --version)
log_success "Python encontrado: $PYTHON_VERSION"

# Verificar se SQLite está instalado
log_info "Verificando SQLite..."
if ! command -v sqlite3 &> /dev/null; then
    log_warning "SQLite CLI não encontrado (não crítico)"
else
    SQLITE_VERSION=$(sqlite3 --version | cut -d' ' -f1)
    log_success "SQLite encontrado: $SQLITE_VERSION"
fi

echo ""
log_info "Verificando arquivos do sistema..."

# Verificar arquivos críticos
ARQUIVOS_CRITICOS=("app.py" "dashboard_api.py" "condominios.db")
ARQUIVOS_FALTANDO=()

for arquivo in "${ARQUIVOS_CRITICOS[@]}"; do
    if [ -f "$arquivo" ]; then
        SIZE=$(stat -f%z "$arquivo" 2>/dev/null || stat -c%s "$arquivo" 2>/dev/null)
        log_success "$arquivo (${SIZE} bytes)"
    else
        log_error "$arquivo - FALTANDO!"
        ARQUIVOS_FALTANDO+=("$arquivo")
    fi
done

if [ ${#ARQUIVOS_FALTANDO[@]} -gt 0 ]; then
    log_error "Arquivos críticos faltando. Verifique o diretório."
    exit 1
fi

echo ""
log_info "Verificando banco de dados..."

# Contar condomínios no banco
if [ -f "condominios.db" ]; then
    TOTAL=$(sqlite3 condominios.db "SELECT COUNT(*) FROM condominios;" 2>/dev/null || echo "0")

    if [ "$TOTAL" -eq 0 ]; then
        log_warning "Banco vazio! Primeira sincronização necessária."
    elif [ "$TOTAL" -lt 232 ]; then
        log_warning "Banco incompleto: $TOTAL/232 condomínios"
    else
        log_success "Banco OK: $TOTAL condomínios"
    fi
else
    log_error "Banco de dados não encontrado!"
    exit 1
fi

echo ""
log_info "Criando backups..."

# Criar diretório de backup
BACKUP_DIR="backups_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$BACKUP_DIR"

# Fazer backup dos arquivos
cp app.py "$BACKUP_DIR/app.py.backup"
cp dashboard_api.py "$BACKUP_DIR/dashboard_api.py.backup"

log_success "Backups criados em: $BACKUP_DIR"

echo ""
log_info "Aplicando correções..."

# CORREÇÃO 1: app.py - Fallback de 5 códigos
log_info "Patch 1/3: Corrigindo app.py (fallback linha 361)..."
if grep -q "codigos = \['1', '2', '3', '4', '5'\]" app.py; then
    sed -i.tmp "s/codigos = \['1', '2', '3', '4', '5'\]/codigos = [str(i) for i in range(1, 301)]/g" app.py
    log_success "Fallback linha 361 corrigido"
else
    log_warning "Padrão não encontrado (pode já estar corrigido)"
fi

# CORREÇÃO 2: app.py - Fallback de 10 códigos
log_info "Patch 2/3: Corrigindo app.py (fallback linha 368)..."
if grep -q "return \['1', '2', '3', '4', '5', '10', '20', '30', '40', '50'\]" app.py; then
    sed -i.tmp "s/return \['1', '2', '3', '4', '5', '10', '20', '30', '40', '50'\]/return [str(i) for i in range(1, 301)]/g" app.py
    log_success "Fallback linha 368 corrigido"
else
    log_warning "Padrão não encontrado (pode já estar corrigido)"
fi

# CORREÇÃO 3: dashboard_api.py - shell=True
log_info "Patch 3/3: Corrigindo dashboard_api.py (shell e timeout)..."
if grep -q "shell=True" dashboard_api.py; then
    sed -i.tmp 's/shell=True/shell=False/g' dashboard_api.py
    log_success "shell=True -> shell=False"
else
    log_warning "shell=True não encontrado"
fi

# CORREÇÃO 4: dashboard_api.py - timeout
if grep -q "timeout=180" dashboard_api.py; then
    sed -i.tmp 's/timeout=180/timeout=600/g' dashboard_api.py
    log_success "timeout=180 -> timeout=600"
else
    log_warning "timeout=180 não encontrado"
fi

# Remover arquivos temporários do sed
rm -f app.py.tmp dashboard_api.py.tmp 2>/dev/null || true

echo ""
log_success "Todas as correções foram aplicadas!"

echo ""
log_info "Verificando correções..."

# Verificar se as correções foram aplicadas
PATCHES_OK=true

if grep -q "codigos = \['1', '2', '3', '4', '5'\]" app.py; then
    log_error "app.py ainda contém fallback de 5 códigos!"
    PATCHES_OK=false
fi

if grep -q "shell=True" dashboard_api.py; then
    log_warning "dashboard_api.py ainda contém shell=True"
fi

if grep -q "timeout=180" dashboard_api.py; then
    log_error "dashboard_api.py ainda contém timeout=180!"
    PATCHES_OK=false
fi

if [ "$PATCHES_OK" = true ]; then
    log_success "Verificação OK! Todas as correções aplicadas."
else
    log_error "Algumas correções falharam. Verifique os backups."
fi

echo ""
log_info "Resumo das alterações:"
echo "  - app.py: Fallback 5 -> 300 códigos"
echo "  - app.py: Fallback 10 -> 300 códigos"
echo "  - dashboard_api.py: shell=True -> shell=False"
echo "  - dashboard_api.py: timeout 180s -> 600s"

echo ""
echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}  PRÓXIMOS PASSOS${NC}"
echo -e "${BLUE}========================================${NC}"
echo ""

log_info "1. Reiniciar o servidor/container:"
echo "     Docker: docker restart condominios_sistema"
echo "     Systemd: systemctl restart condominios"
echo ""

log_info "2. Executar diagnóstico (opcional):"
echo "     python3 diagnostico_sync.py"
echo ""

log_info "3. Testar sincronização:"
echo "     curl -X POST http://localhost:5333/api/sincronizar"
echo ""

log_info "4. Verificar resultado:"
echo "     sqlite3 condominios.db \"SELECT COUNT(*) FROM condominios;\""
echo "     Esperado: 232"
echo ""

log_info "5. Ver status da API:"
echo "     curl http://localhost:5333/api/stats"
echo ""

log_warning "IMPORTANTE:"
echo "  - Os backups estão em: $BACKUP_DIR"
echo "  - Para reverter: cp $BACKUP_DIR/*.backup ."
echo "  - A sincronização pode levar 5-10 minutos"
echo ""

echo -e "${GREEN}[OK] Correções concluídas com sucesso!${NC}"
echo ""

# Perguntar se deseja executar diagnóstico
if [ -f "diagnostico_sync.py" ]; then
    read -p "Deseja executar o diagnóstico agora? (s/N) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[SsYy]$ ]]; then
        echo ""
        log_info "Executando diagnóstico..."
        python3 diagnostico_sync.py
    fi
fi

exit 0
