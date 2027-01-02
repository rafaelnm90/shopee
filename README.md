# Casos das falhas do robô da Shopee Vídeo (cifrados)

Este ramo guarda o `casos.zip.cifrado` (o grande, em pedaços: `casos.zip.cifrado.00`,
`.01`...), montado pelo servidor dos robôs
(`casos_robo.py`) e gravado pelo workflow `casos_robo.yml`, e o nome do caso mais
novo da exportação (`ultimo_caso.txt`). Sem a chave do servidor, o arquivo não abre.
Depois de analisado, o workflow apaga o ramo e, no servidor, os casos até esse nome.
