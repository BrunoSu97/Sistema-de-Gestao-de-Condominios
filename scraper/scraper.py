"""
Script para coleta de dados do sistema administrativo
Acessa o site, faz login e coleta informações da tabela de contas a pagar
"""

import os
import time
import json
import re
from datetime import datetime, date
import calendar
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.keys import Keys
from dotenv import load_dotenv

class WebScraper:
    def __init__(self):
        # Carregar variáveis do arquivo .env
        load_dotenv()

        self.usuario = os.getenv('SCRAPER_USUARIO')
        self.senha = os.getenv('SCRAPER_SENHA')

        if not self.usuario or not self.senha:
            raise ValueError("Credenciais não encontradas no arquivo .env")

        # URLs e XPaths (configuráveis por ambiente)
        self.login_url = os.getenv('SCRAPER_LOGIN_URL', 'https://sistema-adm.exemplo.com/login')
        self.usuario_xpath = '//*[@id="goLogin_idusuario"]'
        self.senha_xpath = '//*[@id="goLogin_idpassword"]'
        self.btn_login_xpath = '//*[@id="goLogin_btnEntrar"]'

        # Configurar Chrome
        self.driver = None
        self.wait = None

    def extrair_codigo_concessionaria(self, historico_completo):
        """Extrai apenas o código numérico que está após 'CÓD' no histórico"""
        try:
            # Padrões regex para encontrar o código após CÓD
            padroes = [
                r'CÓD[.\s]*(\d+)',  # CÓD seguido de espaços/pontos e números
                r'COD[.\s]*(\d+)',  # COD (sem acento) seguido de espaços/pontos e números
            ]

            for padrao in padroes:
                match = re.search(padrao, historico_completo)
                if match:
                    return match.group(1)  # Retorna apenas os números

            # Se não encontrar nenhum padrão, retornar o histórico original
            return historico_completo

        except Exception as e:
            print(f"  [AVISO] Erro ao extrair código: {e}")
            return historico_completo

    def iniciar_chrome(self):
        """Inicializa o navegador Chrome"""
        try:
            chrome_options = Options()
            # Remover comentário da linha abaixo para executar em modo headless (sem interface)
            # chrome_options.add_argument("--headless")
            chrome_options.add_argument("--no-sandbox")
            chrome_options.add_argument("--disable-dev-shm-usage")
            chrome_options.add_argument("--disable-blink-features=AutomationControlled")
            chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
            chrome_options.add_experimental_option('useAutomationExtension', False)

            self.driver = webdriver.Chrome(options=chrome_options)
            self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
            self.wait = WebDriverWait(self.driver, 10)

            print("[OK] Chrome iniciado com sucesso")
            return True

        except Exception as e:
            print(f"[ERRO] Erro ao iniciar Chrome: {e}")
            return False

    def fazer_login(self):
        """Acessa o site e faz login"""
        try:
            print(f"[WEB] Acessando: {self.login_url}")
            self.driver.get(self.login_url)

            # Aguardar página carregar
            time.sleep(3)

            # Localizar e preencher campo usuário
            print("[LOGIN] Preenchendo usuário...")
            campo_usuario = self.wait.until(
                EC.presence_of_element_located((By.XPATH, self.usuario_xpath))
            )
            campo_usuario.clear()
            campo_usuario.send_keys(self.usuario)

            # Localizar e preencher campo senha
            print("[LOGIN] Preenchendo senha...")
            campo_senha = self.driver.find_element(By.XPATH, self.senha_xpath)
            campo_senha.clear()
            campo_senha.send_keys(self.senha)

            # Clicar no botão de login
            print("[LOGIN] Fazendo login...")
            btn_login = self.driver.find_element(By.XPATH, self.btn_login_xpath)
            btn_login.click()

            # Aguardar redirecionamento/carregamento
            time.sleep(5)

            # Verificar se login foi bem-sucedido
            current_url = self.driver.current_url
            if "login" not in current_url.lower():
                print("[OK] Login realizado com sucesso!")
                return True
            else:
                print("[ERRO] Falha no login - verifique as credenciais")
                return False

        except Exception as e:
            print(f"[ERRO] Erro durante o login: {e}")
            return False

    def configurar_filtros(self):
        """Configura os filtros na página após o login"""
        try:
            print("[CONFIG] Configurando filtros...")

            # Aguardar página carregar completamente
            time.sleep(3)

            # 1. Configurar Condomínio Inicial
            print("[CONFIG] Configurando condomínio inicial...")
            campo_cond_inicial = self.wait.until(
                EC.presence_of_element_located((By.XPATH, '//*[@id="txtCondominioInicial"]'))
            )
            campo_cond_inicial.click()
            campo_cond_inicial.clear()
            time.sleep(0.5)
            campo_cond_inicial.send_keys(Keys.CONTROL + "a")
            campo_cond_inicial.send_keys(Keys.DELETE)
            time.sleep(0.5)
            campo_cond_inicial.send_keys("1")

            # 2. Configurar Condomínio Final
            print("[CONFIG] Configurando condomínio final...")
            campo_cond_final = self.driver.find_element(By.XPATH, '//*[@id="txtCondominioFinal"]')
            campo_cond_final.click()
            campo_cond_final.clear()
            time.sleep(0.5)
            campo_cond_final.send_keys(Keys.CONTROL + "a")
            campo_cond_final.send_keys(Keys.DELETE)
            time.sleep(0.5)
            campo_cond_final.send_keys("9999")

            # 3. Configurar datas do mês atual
            today = date.today()
            primeiro_dia = date(today.year, today.month, 1).strftime("%d/%m/%Y")
            ultimo_dia = date(today.year, today.month, calendar.monthrange(today.year, today.month)[1]).strftime("%d/%m/%Y")

            print(f"[CONFIG] Configurando período: {primeiro_dia} até {ultimo_dia}")

            # Vencimento inicial
            campo_data_inicial = self.driver.find_element(By.XPATH, '//*[@id="txtDataInicial_dateInput"]')
            campo_data_inicial.clear()
            campo_data_inicial.send_keys(primeiro_dia)

            # Vencimento final
            campo_data_final = self.driver.find_element(By.XPATH, '//*[@id="txtDataFinal_dateInput"]')
            campo_data_final.clear()
            campo_data_final.send_keys(ultimo_dia)

            # 4. Configurar Histórico (filtro por concessionária)
            print("[CONFIG] Configurando histórico...")
            campo_historico = self.driver.find_element(By.XPATH, '//*[@id="txtHistoricoFiltro"]')
            campo_historico.clear()
            campo_historico.send_keys("CONCESSIONARIA")

            # 5. Selecionar "Projetados"
            print("[CONFIG] Selecionando 'Projetados'...")
            radio_projetados = self.driver.find_element(By.XPATH, '//*[@id="rblSituacao_1"]')
            radio_projetados.click()

            # Pequena pausa antes de filtrar
            time.sleep(1)

            # 6. Clicar em Filtrar
            print("[FILTRO] Aplicando filtros...")
            btn_filtrar = self.driver.find_element(By.XPATH, '//*[@id="imgFiltrar"]')
            btn_filtrar.click()

            # Aguardar tabela aparecer
            print("[AGUARDANDO] Aguardando tabela carregar...")
            try:
                WebDriverWait(self.driver, 30).until(
                    EC.presence_of_element_located((By.XPATH, '//*[@id="rgContasPagar"]'))
                )
                print("[OK] Tabela carregada com sucesso!")
            except Exception:
                print("[AVISO] Timeout aguardando tabela. Tentando continuar...")
                time.sleep(5)

            print("[OK] Filtros configurados com sucesso!")
            return True

        except Exception as e:
            print(f"[ERRO] Erro ao configurar filtros: {e}")
            return False

    def coletar_dados_tabela(self):
        """Coleta dados da tabela de contas a pagar com paginação"""
        try:
            print("[COLETA] Coletando dados da tabela com paginação...")

            # Estrutura para organizar dados por condomínio
            dados_condominios = {}
            total_registros = 0
            pagina_atual = 1
            primeira_linha_anterior = None

            while True:
                print(f"\n[PAGINA] Processando página {pagina_atual}...")

                # Aguardar tabela estar presente e com dados
                tabela = None
                linhas = []

                for tentativa in range(6):
                    try:
                        tabela = self.driver.find_element(By.XPATH, '//*[@id="rgContasPagar"]')
                        tbody = tabela.find_element(By.TAG_NAME, "tbody")
                        linhas = tbody.find_elements(By.TAG_NAME, "tr")

                        if len(linhas) > 0:
                            primeira_linha = linhas[0]
                            celulas = primeira_linha.find_elements(By.TAG_NAME, "td")
                            if len(celulas) >= 19:
                                print(f"[OK] Tabela carregada com {len(linhas)} linhas!")
                                break

                        print(f"  [AGUARDANDO] Tentativa {tentativa + 1}/6 - Aguardando dados...")
                        time.sleep(5)

                    except Exception:
                        print(f"  [AGUARDANDO] Tentativa {tentativa + 1}/6 - Aguardando tabela...")
                        time.sleep(5)

                if not linhas:
                    print("[ERRO] Tabela não carregou com dados válidos")
                    break

                # Verificar se é a mesma página
                primeira_linha_atual = self.obter_identificador_primeira_linha(linhas[0])

                if pagina_atual == 1:
                    print(f"  [INFO] Primeira página - processando {len(linhas)} linhas")
                else:
                    if primeira_linha_anterior == primeira_linha_atual:
                        linhas_diferentes = 0
                        total_linhas_comparadas = min(10, len(linhas))

                        for i in range(total_linhas_comparadas):
                            try:
                                id_atual = self.obter_identificador_primeira_linha(linhas[i])
                                if id_atual and id_atual != primeira_linha_anterior:
                                    linhas_diferentes += 1
                            except:
                                continue

                        if linhas_diferentes < 3:
                            print(f"  [FIM] Apenas {linhas_diferentes} linhas diferentes - finalizando coleta")
                            break
                    else:
                        print(f"  [OK] Nova página detectada - processando {len(linhas)} linhas")

                primeira_linha_anterior = primeira_linha_atual

                # Processar cada linha da tabela
                registros_pagina = 0
                for i, linha in enumerate(linhas, 1):
                    try:
                        celulas = linha.find_elements(By.TAG_NAME, "td")

                        if len(celulas) >= 19:
                            vencimento = celulas[5].text.strip()
                            condominio = celulas[8].text.strip()

                            # Para o histórico, buscar o atributo title do span
                            try:
                                span_historico = celulas[17].find_element(By.TAG_NAME, "span")
                                historico_completo = span_historico.get_attribute("title")
                                if not historico_completo:
                                    historico_completo = celulas[17].text.strip()
                            except:
                                historico_completo = celulas[17].text.strip()

                            # Extrair apenas o código numérico do histórico
                            historico = self.extrair_codigo_concessionaria(historico_completo)

                            if condominio and vencimento:
                                if condominio not in dados_condominios:
                                    dados_condominios[condominio] = {
                                        "condominio": condominio,
                                        "registros": []
                                    }

                                # Verificar duplicatas
                                ja_existe = any(
                                    reg["vencimento"] == vencimento and reg["historico"] == historico
                                    for reg in dados_condominios[condominio]["registros"]
                                )

                                if not ja_existe:
                                    registro = {
                                        "vencimento": vencimento,
                                        "historico": historico,
                                        "linha": total_registros + 1
                                    }

                                    dados_condominios[condominio]["registros"].append(registro)
                                    total_registros += 1
                                    registros_pagina += 1

                    except Exception as e:
                        print(f"  [AVISO] Erro ao processar linha {i} da página {pagina_atual}: {e}")
                        continue

                print(f"  [OK] Página {pagina_atual}: {registros_pagina} novos registros coletados")

                # Tentar ir para a próxima página
                if not self.ir_proxima_pagina():
                    print("[FIM] Não foi possível avançar para próxima página - finalizando")
                    break

                pagina_atual += 1
                print(f"  [AGUARDANDO] Aguardando carregamento da próxima página...")
                time.sleep(5)

            print(f"\n[OK] Coleta finalizada!")
            print(f"[INFO] Total de páginas processadas: {pagina_atual}")
            print(f"[INFO] Total de registros coletados: {total_registros}")
            print(f"[INFO] Total de condomínios encontrados: {len(dados_condominios)}")

            # Salvar dados em JSON
            self.salvar_dados_json(dados_condominios)

            return True

        except Exception as e:
            print(f"[ERRO] Erro ao coletar dados da tabela: {e}")
            return False

    def obter_identificador_primeira_linha(self, linha):
        """Obtém um identificador único da primeira linha para comparação"""
        try:
            celulas = linha.find_elements(By.TAG_NAME, "td")
            if len(celulas) >= 19:
                vencimento = celulas[5].text.strip()
                condominio = celulas[8].text.strip()
                return f"{condominio}_{vencimento}"
            return None
        except:
            return None

    def aguardar_mudanca_pagina(self, id_antes, timeout=30):
        """Aguarda até que a página realmente mude após clicar na paginação"""
        try:
            inicio = time.time()
            while time.time() - inicio < timeout:
                try:
                    time.sleep(2)
                    linhas_atuais = self.driver.find_elements(By.XPATH, '//*[@id="rgContasPagar"]//tbody//tr')

                    if linhas_atuais:
                        id_atual = self.obter_identificador_primeira_linha(linhas_atuais[0])
                        if id_atual != id_antes:
                            time.sleep(2)
                            return True

                except Exception:
                    continue

            return False

        except Exception:
            return False

    def ir_proxima_pagina(self):
        """Tenta ir para a próxima página clicando no botão de próxima página"""
        try:
            # Lista de seletores para o botão de próxima página
            seletores_botao = [
                '//span[@class="grid-paginate" and @title="Avançar uma página"]',
                '//span[@class="grid-paginate"]',
                '//span[contains(@title, "Avançar")]',
                '//*[@title="Avançar uma página"]'
            ]

            botao_proxima = None

            for seletor in seletores_botao:
                try:
                    elementos = self.driver.find_elements(By.XPATH, seletor)
                    if elementos:
                        for elemento in elementos:
                            if elemento.is_displayed():
                                botao_proxima = elemento
                                break
                        if botao_proxima:
                            break
                except:
                    continue

            if not botao_proxima:
                return False

            # Verificar se está habilitado
            botao_classes = botao_proxima.get_attribute('class') or ''

            if ('disabled' in botao_classes.lower() or
                'inactive' in botao_classes.lower() or
                not botao_proxima.is_displayed() or
                not botao_proxima.is_enabled()):
                return False

            # Obter identificador antes do clique
            try:
                primeira_linha_antes = self.driver.find_elements(By.XPATH, '//*[@id="rgContasPagar"]//tbody//tr')[0]
                id_antes = self.obter_identificador_primeira_linha(primeira_linha_antes)
            except:
                id_antes = None

            # Estratégia 1: Clique normal
            try:
                self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", botao_proxima)
                time.sleep(1)
                botao_proxima.click()

                if self.aguardar_mudanca_pagina(id_antes):
                    return True
            except Exception:
                pass

            # Estratégia 2: Clique via JavaScript
            try:
                self.driver.execute_script("arguments[0].click();", botao_proxima)
                if self.aguardar_mudanca_pagina(id_antes):
                    return True
            except Exception:
                pass

            # Estratégia 3: Input interno
            try:
                input_interno = botao_proxima.find_element(By.TAG_NAME, "input")
                if input_interno:
                    self.driver.execute_script("arguments[0].click();", input_interno)
                    if self.aguardar_mudanca_pagina(id_antes):
                        return True
            except Exception:
                pass

            return False

        except Exception:
            return False

    def salvar_dados_json(self, dados):
        """Salva os dados coletados em um arquivo JSON"""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            nome_arquivo = f"dados_concessionaria_{timestamp}.json"
            caminho_arquivo = os.path.join(os.path.dirname(__file__), nome_arquivo)

            dados_para_salvar = {
                "timestamp": datetime.now().isoformat()
            }

            for codigo, dados_cond in dados.items():
                dados_para_salvar[codigo] = dados_cond["registros"]

            with open(caminho_arquivo, 'w', encoding='utf-8') as arquivo:
                json.dump(dados_para_salvar, arquivo, indent=2, ensure_ascii=False)

            print(f"[SALVO] Dados salvos em: {nome_arquivo}")
            print(f"[INFO] Caminho completo: {caminho_arquivo}")

            # Mostrar resumo por condomínio
            print("\n[RESUMO] Resumo por condomínio:")
            total_registros = 0
            for codigo, registros in sorted(dados_para_salvar.items()):
                if codigo != "timestamp":
                    qtd_registros = len(registros)
                    total_registros += qtd_registros
                    print(f"  Condomínio {codigo}: {qtd_registros} registros")

            print(f"\n[TOTAL] Total geral: {total_registros} registros em {len(dados)} condomínios")

            return True

        except Exception as e:
            print(f"[ERRO] Erro ao salvar dados: {e}")
            return False

    def fechar_navegador(self):
        """Fecha o navegador"""
        if self.driver:
            self.driver.quit()
            print("[OK] Navegador fechado")

    def executar(self):
        """Executa todo o processo"""
        try:
            print("[INICIO] Iniciando automação de coleta...")

            if not self.iniciar_chrome():
                return False

            if not self.fazer_login():
                return False

            if not self.configurar_filtros():
                return False

            if not self.coletar_dados_tabela():
                return False

            print("[OK] Processo concluído com sucesso!")
            print("[FIM] Fechando navegador...")

            return True

        except KeyboardInterrupt:
            print("[PARADO] Processo interrompido pelo usuário")
            return False

        except Exception as e:
            print(f"[ERRO] Erro geral: {e}")
            return False

        finally:
            self.fechar_navegador()

if __name__ == "__main__":
    scraper = WebScraper()
    scraper.executar()
