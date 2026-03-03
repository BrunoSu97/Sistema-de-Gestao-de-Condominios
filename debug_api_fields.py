import json
import os
from zeep import Client, helpers, Settings
from zeep.transports import Transport
from dotenv import load_dotenv
import requests

load_dotenv()

# Configurar transport
session = requests.Session()
session.headers.update({
    'Accept-Encoding': 'gzip, deflate',
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
})

transport = Transport(session=session)
settings = Settings(strict=False, xml_huge_tree=True, xsd_ignore_sequence_order=True)

wsdl = 'https://api.sistema-adm.exemplo.com/ws/wsDocumentos.asmx?WSDL'
client = Client(wsdl=wsdl, transport=transport, settings=settings)

# Testar um condomínio específico para ver todos os campos
print("DEBUG: Testando campos da API para condominio codigo 6...")

try:
    response = client.service.FichaCadastralCondo(
        condominio=6,
        usuario=os.getenv('USUARIO'),
        senha=os.getenv('SENHA'),
        chave=os.getenv('CHAVE')
    )

    response_serializable = helpers.serialize_object(response)

    print("\nESTRUTURA COMPLETA DA RESPOSTA:")
    print("=" * 50)

    if "_value_1" in response_serializable and isinstance(response_serializable["_value_1"], dict):
        for item in response_serializable["_value_1"].get("_value_1", []):
            if "Condominio" in item:
                condo = item["Condominio"]
                print("\nCAMPOS DO CONDOMINIO:")
                print("-" * 30)
                for key, value in condo.items():
                    print(f"'{key}': {repr(value)}")

                # Verificar especificamente campos relacionados a número/endereço
                print("\nCAMPOS RELACIONADOS A ENDERECO/NUMERO:")
                print("-" * 40)
                endereco_fields = ['numero', 'Numero', 'NUMERO', 'nro', 'Nro', 'NRO',
                                 'logradouro', 'endereco', 'address', 'num', 'Num', 'NUM']
                for field in endereco_fields:
                    if field in condo:
                        print(f"ENCONTRADO '{field}': {repr(condo[field])}")

            if "Conselheiros" in item:
                conselheiro = item["Conselheiros"]
                print(f"\nCAMPOS DO CONSELHEIRO:")
                print("-" * 30)
                for key, value in conselheiro.items():
                    print(f"'{key}': {repr(value)}")

except Exception as e:
    print(f"ERRO: {e}")

print("\nDebug concluido!")
