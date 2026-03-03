import re

class CorretorOrtografico:
    def __init__(self):
        # Dicionário de correções para cidades
        self.correcoes_cidades = {
            'S?O PAULO': 'SÃO PAULO',
            'SAO PAULO': 'SÃO PAULO',
            'SãO PAULO': 'SÃO PAULO',
            'sao paulo': 'SÃO PAULO',
            'são paulo': 'SÃO PAULO',
            'SAO BERNARDO': 'SÃO BERNARDO DO CAMPO',
            'SãO BERNARDO DO CAMPO': 'SÃO BERNARDO DO CAMPO',
            'SÃO BERNADO': 'SÃO BERNARDO DO CAMPO',
            'SAO BERNARDO DO CAMPO': 'SÃO BERNARDO DO CAMPO',
            'SãO CAETANO DO SUL': 'SÃO CAETANO DO SUL',
            'SAO CAETANO DO SUL': 'SÃO CAETANO DO SUL',
            'TABOãO DA SERRA': 'TABOÃO DA SERRA',
            'TABOAO DA SERRA': 'TABOÃO DA SERRA',
            'SANTO ANDRE': 'SANTO ANDRÉ',
            'MAUA': 'MAUÁ',
        }

        # Correções para campos de texto (nomes, endereços, etc.)
        self.correcoes_texto = {
            'PRACA': 'PRAÇA',
            'PLACA': 'PLAÇA',
            'DE ALMEIDA': "D'ALMEIDA",
            'JOSE': 'JOSÉ',
            'JOAO': 'JOÃO',
            'ANTONIO': 'ANTÔNIO',
            'PAULO': 'PAULO',
            'AVENIDA': 'AVENIDA',
            'RUA': 'RUA',
            'ALAMEDA': 'ALAMEDA',
        }

        # Correções específicas para nomes de gerentes
        # Nota: nomes substituídos por exemplos genéricos para o portfolio
        self.correcoes_gerentes = {
            # Exemplos de correções comuns em nomes brasileiros
            "EXEMPLO PLACA": "EXEMPLO PLAÇA",
            "EXEMPLO PLAčA": "EXEMPLO PLAÇA",
            "EXEMPLO DE ALMEIDA": "EXEMPLO D'ALMEIDA",
            "EXEMPLO DALMEIDA": "EXEMPLO D'ALMEIDA",
            "EXEMPLO D ALMEIDA": "EXEMPLO D'ALMEIDA",
        }

        # Padrões de normalização para gerentes (regex)
        self.padroes_gerentes = [
            # Corrigir D'ALMEIDA em suas variações
            (r'\bD\s+ALMEIDA\b', "D'ALMEIDA"),
            (r'\bDE\s+ALMEIDA\b', "D'ALMEIDA"),
            (r'\bDALMEIDA\b', "D'ALMEIDA"),
            # Remover aspas desnecessárias no final
            (r"'$", ""),
            # Corrigir PLAÇA
            (r'\bPLACA\b', "PLAÇA"),
            (r'\bPLAčA\b', "PLAÇA"),
        ]

    def corrigir_cidade(self, cidade):
        """Corrige o nome da cidade"""
        if not cidade:
            return cidade

        cidade_upper = cidade.upper().strip()
        return self.correcoes_cidades.get(cidade_upper, cidade.upper())

    def corrigir_texto(self, texto):
        """Corrige texto geral (nomes, endereços, etc.)"""
        if not texto:
            return texto

        # Remover aspas simples desnecessárias no final e início
        texto_corrigido = str(texto).strip().strip("'\"")

        # Aplicar correções específicas
        for erro, correcao in self.correcoes_texto.items():
            # Usando regex para substituir palavras completas
            pattern = r'\b' + re.escape(erro) + r'\b'
            texto_corrigido = re.sub(pattern, correcao, texto_corrigido, flags=re.IGNORECASE)

        return texto_corrigido.strip()

    def corrigir_gerente(self, nome_gerente):
        """Corrige especificamente nomes de gerentes"""
        if not nome_gerente:
            return nome_gerente

        # Primeiro, limpeza básica
        nome_limpo = str(nome_gerente).strip().strip("'\"")

        # Verificar correções específicas de gerentes primeiro
        nome_upper = nome_limpo.upper()
        for erro, correcao in self.correcoes_gerentes.items():
            if erro.upper() == nome_upper:
                return correcao

        # Aplicar padrões de normalização usando regex
        nome_corrigido = nome_upper
        for padrao, substituto in self.padroes_gerentes:
            nome_corrigido = re.sub(padrao, substituto, nome_corrigido, flags=re.IGNORECASE)

        # Aplicar correções gerais de texto
        nome_corrigido = self.corrigir_texto(nome_corrigido)

        # Limpeza final
        nome_corrigido = re.sub(r'\s+', ' ', nome_corrigido)  # Múltiplos espaços
        nome_corrigido = nome_corrigido.strip()

        return nome_corrigido

    def corrigir_condominio(self, condominio_data):
        """Corrige todos os campos de um condomínio"""
        if isinstance(condominio_data, dict):
            # Para dados em formato dict (API)
            if 'cidade' in condominio_data:
                condominio_data['cidade'] = self.corrigir_cidade(condominio_data['cidade'])
            if 'nome' in condominio_data:
                condominio_data['nome'] = self.corrigir_texto(condominio_data['nome'])
            if 'endereco' in condominio_data:
                condominio_data['endereco'] = self.corrigir_texto(condominio_data['endereco'])
            if 'bairro' in condominio_data:
                condominio_data['bairro'] = self.corrigir_texto(condominio_data['bairro'])
            if 'gerente' in condominio_data:
                condominio_data['gerente'] = self.corrigir_texto(condominio_data['gerente'])

        return condominio_data
