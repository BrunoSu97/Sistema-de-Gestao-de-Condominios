#!/usr/bin/env python3
"""
Script para aplicar patches automaticamente no sistema
Corrige problemas de sincronização incompleta no servidor

Uso:
    python aplicar_patches.py [--dry-run] [--backup-dir DIR]

    --dry-run: Mostra o que seria alterado sem modificar arquivos
    --backup-dir: Diretório para salvar backups (padrão: ./backups)
"""
import os
import sys
import shutil
import argparse
from datetime import datetime
import re


class PatchApplier:
    def __init__(self, dry_run=False, backup_dir='backups'):
        self.dry_run = dry_run
        self.backup_dir = backup_dir
        self.patches_aplicados = []
        self.erros = []

        # Criar diretório de backup
        if not dry_run:
            os.makedirs(backup_dir, exist_ok=True)

    def log(self, message, level='INFO'):
        """Log formatado"""
        icons = {
            'INFO': '[INFO]',
            'SUCCESS': '[OK]',
            'WARNING': '[AVISO]',
            'ERROR': '[ERRO]',
            'PATCH': '[PATCH]'
        }
        icon = icons.get(level, '  ')
        print(f"{icon} {message}")

    def backup_file(self, filepath):
        """Cria backup de um arquivo"""
        if self.dry_run:
            self.log(f"[DRY-RUN] Backup de {filepath}", 'INFO')
            return True

        try:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = os.path.basename(filepath)
            backup_path = os.path.join(self.backup_dir, f"{filename}.backup.{timestamp}")

            shutil.copy2(filepath, backup_path)
            self.log(f"Backup criado: {backup_path}", 'SUCCESS')
            return True
        except Exception as e:
            self.log(f"Erro ao criar backup de {filepath}: {e}", 'ERROR')
            self.erros.append(f"Backup falhou: {filepath}")
            return False

    def patch_app_py_get_condominios(self):
        """PATCH 1: Corrige função get_condominios() em app.py"""
        self.log("Aplicando PATCH 1: app.py - get_condominios()", 'PATCH')

        filepath = 'app.py'

        if not os.path.exists(filepath):
            self.log(f"Arquivo {filepath} não encontrado", 'ERROR')
            self.erros.append(f"Arquivo não encontrado: {filepath}")
            return False

        # Fazer backup
        if not self.backup_file(filepath):
            return False

        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                content = f.read()

            # SUBSTITUIÇÃO 1: Fallback na linha 361
            pattern1 = r"codigos = \['1', '2', '3', '4', '5'\]  # Códigos iniciais para teste"
            replacement1 = "codigos = [str(i) for i in range(1, 301)]  # Range completo de códigos"

            if pattern1 in content:
                if self.dry_run:
                    self.log(f"[DRY-RUN] Substituiria: {pattern1[:50]}...", 'INFO')
                else:
                    content = content.replace(pattern1, replacement1)
                    self.log("Substituição 1/2 aplicada (linha ~361)", 'SUCCESS')
                    self.patches_aplicados.append("app.py: Fallback linha 361 corrigido")
            else:
                self.log("Padrão 1 não encontrado (pode já estar corrigido)", 'WARNING')

            # SUBSTITUIÇÃO 2: Fallback no except (linha ~368)
            pattern2 = r"return \['1', '2', '3', '4', '5', '10', '20', '30', '40', '50'\]"
            replacement2 = "return [str(i) for i in range(1, 301)]"

            if pattern2 in content:
                if self.dry_run:
                    self.log(f"[DRY-RUN] Substituiria: {pattern2[:50]}...", 'INFO')
                else:
                    content = content.replace(pattern2, replacement2)
                    self.log("Substituição 2/2 aplicada (linha ~368)", 'SUCCESS')
                    self.patches_aplicados.append("app.py: Fallback linha 368 corrigido")
            else:
                self.log("Padrão 2 não encontrado (pode já estar corrigido)", 'WARNING')

            # Adicionar logs melhorados
            pattern3 = r"if not codigos:\s*\n\s*codigos = \[str\(i\) for i in range\(1, 301\)\]"
            if re.search(pattern3, content):
                insert_text = '\n        print("[INFO] Banco vazio! Usando range completo de códigos (1-300)...")'
                content = re.sub(
                    r"(if not codigos:\s*\n\s*codigos = \[str\(i\) for i in range\(1, 301\)\])",
                    r"\1" + insert_text,
                    content
                )
                self.log("Logs melhorados adicionados", 'SUCCESS')

            # Adicionar log de total de códigos
            pattern4 = r"return codigos"
            if "print(f\"[INFO] Total de códigos a sincronizar: {len(codigos)}\")" not in content:
                content = re.sub(
                    r"(\s+)(return codigos)",
                    r'\1print(f"[INFO] Total de códigos a sincronizar: {len(codigos)}")\n\1\2',
                    content
                )
                self.log("Log de total adicionado", 'SUCCESS')

            # Salvar arquivo
            if not self.dry_run:
                with open(filepath, 'w', encoding='utf-8') as f:
                    f.write(content)
                self.log(f"Arquivo {filepath} atualizado com sucesso", 'SUCCESS')

            return True

        except Exception as e:
            self.log(f"Erro ao aplicar patch em {filepath}: {e}", 'ERROR')
            self.erros.append(f"Patch falhou: {filepath}")
            return False

    def patch_dashboard_api_timeout_shell(self):
        """PATCH 2: Corrige timeout e shell=True em dashboard_api.py"""
        self.log("Aplicando PATCH 2: dashboard_api.py - timeout e shell", 'PATCH')

        filepath = 'dashboard_api.py'

        if not os.path.exists(filepath):
            self.log(f"Arquivo {filepath} não encontrado", 'ERROR')
            self.erros.append(f"Arquivo não encontrado: {filepath}")
            return False

        # Fazer backup
        if not self.backup_file(filepath):
            return False

        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                content = f.read()

            modificado = False

            # SUBSTITUIÇÃO 1: shell=True -> shell=False
            if 'shell=True' in content:
                if self.dry_run:
                    self.log("[DRY-RUN] Substituiria: shell=True -> shell=False", 'INFO')
                else:
                    content = re.sub(
                        r"(process = subprocess\.Popen\([^)]*?)shell=True",
                        r"\1shell=False",
                        content
                    )
                    self.log("shell=True -> shell=False aplicado", 'SUCCESS')
                    self.patches_aplicados.append("dashboard_api.py: shell=False")
                    modificado = True
            else:
                self.log("shell=True não encontrado (pode já estar corrigido)", 'WARNING')

            # SUBSTITUIÇÃO 2: timeout=180 -> timeout=600
            if 'timeout=180' in content:
                if self.dry_run:
                    self.log("[DRY-RUN] Substituiria: timeout=180 -> timeout=600", 'INFO')
                else:
                    content = content.replace('timeout=180', 'timeout=600')
                    self.log("timeout=180 -> timeout=600 aplicado", 'SUCCESS')
                    self.patches_aplicados.append("dashboard_api.py: timeout=600")
                    modificado = True
            else:
                self.log("timeout=180 não encontrado (pode já estar corrigido)", 'WARNING')

            # SUBSTITUIÇÃO 3: Adicionar env=os.environ.copy() se não existir
            if 'env=os.environ.copy()' not in content:
                if self.dry_run:
                    self.log("[DRY-RUN] Adicionaria: env=os.environ.copy()", 'INFO')
                else:
                    content = re.sub(
                        r"(cwd=current_dir)([\),])",
                        r"\1,\n            env=os.environ.copy()\2",
                        content
                    )
                    self.log("env=os.environ.copy() adicionado", 'SUCCESS')
                    self.patches_aplicados.append("dashboard_api.py: env vars")
                    modificado = True
            else:
                self.log("env=os.environ.copy() já existe", 'INFO')

            # Salvar arquivo
            if not self.dry_run and modificado:
                with open(filepath, 'w', encoding='utf-8') as f:
                    f.write(content)
                self.log(f"Arquivo {filepath} atualizado com sucesso", 'SUCCESS')

            return True

        except Exception as e:
            self.log(f"Erro ao aplicar patch em {filepath}: {e}", 'ERROR')
            self.erros.append(f"Patch falhou: {filepath}")
            return False

    def verificar_patches(self):
        """Verifica se os patches já foram aplicados"""
        self.log("Verificando estado atual dos arquivos...", 'INFO')

        issues = []

        # Verificar app.py
        if os.path.exists('app.py'):
            with open('app.py', 'r', encoding='utf-8') as f:
                content = f.read()

            if "codigos = ['1', '2', '3', '4', '5']" in content:
                issues.append("app.py: Fallback de 5 códigos encontrado (linha ~361)")

            if "return ['1', '2', '3', '4', '5', '10', '20', '30', '40', '50']" in content:
                issues.append("app.py: Fallback de 10 códigos encontrado (linha ~368)")

        # Verificar dashboard_api.py
        if os.path.exists('dashboard_api.py'):
            with open('dashboard_api.py', 'r', encoding='utf-8') as f:
                content = f.read()

            if 'timeout=180' in content:
                issues.append("dashboard_api.py: Timeout de 180s encontrado")

            if 'shell=True' in content and 'subprocess.Popen' in content:
                issues.append("dashboard_api.py: shell=True encontrado")

        if issues:
            self.log("Problemas encontrados:", 'WARNING')
            for issue in issues:
                self.log(f"  - {issue}", 'WARNING')
            return False
        else:
            self.log("Nenhum problema encontrado! Patches já aplicados.", 'SUCCESS')
            return True

    def aplicar_todos_patches(self):
        """Aplica todos os patches"""
        self.log("="*80, 'INFO')
        self.log("APLICADOR DE PATCHES - Sistema de Condomínios", 'INFO')
        self.log("="*80, 'INFO')

        if self.dry_run:
            self.log("MODO DRY-RUN: Nenhum arquivo será modificado", 'WARNING')

        # Verificar estado atual
        print()
        if self.verificar_patches():
            self.log("Sistema já está corrigido!", 'SUCCESS')
            return True

        print()
        self.log("Iniciando aplicação de patches...", 'INFO')
        print()

        # Aplicar patches
        success = True

        if not self.patch_app_py_get_condominios():
            success = False

        print()

        if not self.patch_dashboard_api_timeout_shell():
            success = False

        # Resumo
        print()
        self.log("="*80, 'INFO')
        self.log("RESUMO", 'INFO')
        self.log("="*80, 'INFO')

        if self.patches_aplicados:
            self.log(f"Patches aplicados com sucesso: {len(self.patches_aplicados)}", 'SUCCESS')
            for patch in self.patches_aplicados:
                self.log(f"  [OK] {patch}", 'SUCCESS')
        else:
            self.log("Nenhum patch foi aplicado", 'WARNING')

        if self.erros:
            self.log(f"Erros encontrados: {len(self.erros)}", 'ERROR')
            for erro in self.erros:
                self.log(f"  [ERRO] {erro}", 'ERROR')

        if not self.dry_run:
            print()
            self.log(f"Backups salvos em: {os.path.abspath(self.backup_dir)}", 'INFO')

        print()
        if success and not self.dry_run:
            self.log("PRÓXIMOS PASSOS:", 'INFO')
            self.log("  1. Reinicie o servidor/container", 'INFO')
            self.log("  2. Execute: python diagnostico_sync.py", 'INFO')
            self.log("  3. Teste a sincronização: POST /api/sincronizar", 'INFO')
        elif success and self.dry_run:
            self.log("Execute novamente SEM --dry-run para aplicar as mudanças", 'INFO')

        return success


def main():
    parser = argparse.ArgumentParser(
        description='Aplica patches para corrigir sincronização incompleta'
    )
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Mostra o que seria alterado sem modificar arquivos'
    )
    parser.add_argument(
        '--backup-dir',
        default='backups',
        help='Diretório para salvar backups (padrão: ./backups)'
    )
    parser.add_argument(
        '--check-only',
        action='store_true',
        help='Apenas verifica se patches são necessários'
    )

    args = parser.parse_args()

    applier = PatchApplier(dry_run=args.dry_run, backup_dir=args.backup_dir)

    if args.check_only:
        if applier.verificar_patches():
            sys.exit(0)
        else:
            sys.exit(1)
    else:
        success = applier.aplicar_todos_patches()
        sys.exit(0 if success else 1)


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n[AVISO] Operação cancelada pelo usuário")
        sys.exit(2)
    except Exception as e:
        print(f"\n\n[ERRO FATAL] {e}")
        import traceback
        traceback.print_exc()
        sys.exit(3)
