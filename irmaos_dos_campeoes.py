"""
Os irmãos dos campeões: outros produtos do mesmo tipo dos que já venderam pelos vídeos do Rafael.

Poucos produtos rendem quase toda a comissão dos vídeos, e quem compra um deles é o público daquele tipo de produto. A mesma categoria
da Shopee tem outros anúncios bons, que pagam o mesmo ou mais por venda. De DIAS_ENTRE_LEITURAS em DIAS_ENTRE_LEITURAS dias, na busca da
madrugada, a API de afiliado diz a loja e a categoria de cada campeão e o que há de bom nelas; a IA fica só com o que é do mesmo tipo e
do mesmo público; e os que mais prometem ficam guardados (produtos_para_a_busca). O videos_dos_campeoes procura vídeos deles nos grupos,
e o que não tem vídeo pode virar um comercial com a foto do anúncio (comercial_da_foto).

No banco (chave irmaos_dos_campeoes), os produtos. No registro e no log, só contagens.

    python3 irmaos_dos_campeoes.py sonda     mede agora: as contagens no log, e a lista num caso cifrado, para o Claude ver

Usado por: videos_dos_campeoes, comercial_da_foto e video_ia.yml (a sonda). Decisão do Claude pela P449 1 (26/12/2026):
DECISOES.md, Shopee Vídeo.
"""
import asyncio
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime, timedelta

import api_shopee
import db
import ofertas_exclusivas
from fuso import fuso_horario

CHAVE = "irmaos_dos_campeoes"
LIGADO = True
FORMATO = "%Y-%m-%d %H:%M:%S"
DIAS_ENTRE_LEITURAS = 3
CAMPEOES_OLHADOS, POR_CAMPEAO, POR_LOJA, PRODUTOS = 6, 8, 2, 24
# O irmão paga quase tanto quanto o campeão, ou mais, e não custa muito mais do que ele: quem compra é o mesmo público.
QUASE_TANTO, PAGA_NO_MINIMO, MAIS_CARO = 0.7, 4.0, 3.0
# Quanto o valor por venda pesa na ordem: o que paga o dobro do campeão conta até aqui, porque o mais caro vende menos.
TETO_DO_VALOR = 2.0
NA_LISTA_DA_IA = 40
O_MESMO_NOME = 0.6              # quanto das palavras em comum, entre dois que pagam igual, faz deles o mesmo produto em duas lojas
VEZES_DO_ANUNCIO, ESPERA_DO_ANUNCIO = 4, 3          # a API erra muitas consultas, e passa na seguinte (s, vezes a tentativa)

PROMPT_DO_TIPO = (
    'Um vídeo na Shopee Vídeo já vendeu este produto: "{nome}".\n'
    "Estes são outros anúncios da mesma categoria:\n{lista}\n"
    "Quais são o mesmo tipo de produto, para o mesmo público, a ponto de quem comprou o primeiro também querer ver? Outro modelo, outra "
    "marca ou outra cor do mesmo tipo vale. Não vale: acessório ou peça dele, outro tipo de produto, nem o de criança quando o primeiro é "
    "de adulto (ou o contrário).\n"
    'Responda só com um JSON: {{"do_mesmo_tipo": [os números da lista]}}')


def _agora(agora=None):
    return agora or datetime.now(fuso_horario)


def ler():
    return db.ler_config(CHAVE, {}) or {}


def guardados():
    """Os irmãos da última leitura, do que mais promete para o que menos."""
    return (ler().get("produtos") or []) if LIGADO else []


async def _anuncio_do_campeao(item):
    """O anúncio do campeão, com a loja e as categorias, ou None quando a API não o acha ou não responde."""
    for vez in range(VEZES_DO_ANUNCIO):
        anuncio = await api_shopee.oferta_com_a_loja(item)
        if anuncio:
            return anuncio
        await asyncio.sleep(ESPERA_DO_ANUNCIO * (vez + 1))
    return None


async def _do_mesmo_tipo(campeao, produtos):
    """Os produtos da lista que a IA diz serem do mesmo tipo e do mesmo público do campeão; None sem a resposta dela."""
    from api_gemini import gerar_texto_gemini    # aqui dentro: o Claude abre o pacote do olhar sem a chave da IA
    if not produtos:
        return []
    lista = "\n".join(f"{numero}. {produto['nome'][:100]}" for numero, produto in enumerate(produtos, 1))
    resposta = await gerar_texto_gemini(PROMPT_DO_TIPO.format(nome=campeao["nome"], lista=lista))
    achado = re.search(r"\{.*\}", resposta or "", re.S)
    try:
        numeros = json.loads(achado.group(0)).get("do_mesmo_tipo") if achado else None
    except ValueError:
        numeros = None
    if not isinstance(numeros, list):
        return None
    ditos = {int(numero) for numero in numeros if str(numero).strip().isdigit()}
    return [produto for numero, produto in enumerate(produtos, 1) if numero in ditos]


def _que_servem(ofertas, campeao, anuncio, fora):
    """
    [(quanto promete, o produto)] dos anúncios bons, da mesma categoria mais certa do campeão, que pagam quase tanto quanto ele e não
    custam muito mais, do que mais promete para o que menos. Quanto promete: o que o campeão já rendeu, vezes quanto este paga a mais
    ou a menos do que ele (até TETO_DO_VALOR), vezes o peso dos vendidos do anúncio, como na escolha do robô.
    """
    import robo_shopee_video as robo    # ele importa o assistente, que importa o videos_dos_campeoes
    certa, preco = (anuncio.get("productCatIds") or [None])[-1], float(anuncio.get("priceMin") or 0)
    paga = robo.valor_por_venda(preco, api_shopee.porcento_no_video(anuncio))
    achados = {}
    for oferta in ofertas:
        servido = ofertas_exclusivas.o_que_serve(oferta)
        if not servido or not certa or certa not in (oferta.get("productCatIds") or []) or not paga:
            continue
        produto = servido[1]
        if (produto["id"] in fora or produto["valor"] < max(PAGA_NO_MINIMO, QUASE_TANTO * paga) or produto["preco"] > MAIS_CARO * preco):
            continue
        promete = campeao["comissao"] * min(produto["valor"] / paga, TETO_DO_VALOR) * robo.peso_dos_vendidos(produto["vendas"])
        achados.setdefault(produto["id"], (promete, dict(produto, irmao=campeao["unidades"], do_campeao=campeao["id"],
                                                         vendedor=oferta.get("shopName") or "")))
    return sorted(achados.values(), key=lambda par: -par[0])


async def os_de_cada_campeao(agora=None):
    """
    {id do campeão: [(quanto promete, o irmão)], até POR_CAMPEAO, com no máximo POR_LOJA de cada loja e sem o mesmo produto em duas},
    dos CAMPEOES_OLHADOS que mais renderam. Fica de fora o campeão sem o anúncio na API ou sem a resposta da IA.
    """
    import videos_dos_campeoes          # ele importa este módulo

    def repetido(produto, ficam):
        return any(outro["valor"] == produto["valor"] and videos_dos_campeoes._parecido(produto["nome"], outro["nome"]) >= O_MESMO_NOME
                   for _promete, outro in ficam)

    todos = videos_dos_campeoes.campeoes(agora)
    fora, lidos = {campeao["id"] for campeao in todos}, {}
    for campeao in todos[:CAMPEOES_OLHADOS]:
        anuncio = await _anuncio_do_campeao(campeao["id"])
        if not anuncio or not anuncio.get("productCatIds"):
            continue
        ofertas = (await api_shopee.ofertas_da_loja(anuncio["shopId"])
                   + await api_shopee.ofertas_da_categoria(anuncio["productCatIds"][-1]))
        servem = _que_servem(ofertas, campeao, anuncio, fora)[:NA_LISTA_DA_IA]
        do_tipo = await _do_mesmo_tipo(campeao, [produto for _promete, produto in servem])
        if do_tipo is None:
            continue
        ditos, das_lojas, ficam = {produto["id"] for produto in do_tipo}, Counter(), []
        for promete, produto in servem:
            if (produto["id"] in ditos and das_lojas[produto["vendedor"]] < POR_LOJA and len(ficam) < POR_CAMPEAO
                    and not repetido(produto, ficam)):
                das_lojas[produto["vendedor"]] += 1
                ficam.append((promete, produto))
        lidos[campeao["id"]] = ficam
    return lidos


async def produtos_para_a_busca(agora=None):
    """
    Os PRODUTOS que mais prometem, lidos de novo quando os guardados têm DIAS_ENTRE_LEITURAS dias. O campeão que não deu para ler fica
    com os irmãos de antes, e, sem nenhum lido, a leitura fica para a noite seguinte.
    """
    agora, estado, de_antes = _agora(agora), ler(), guardados()
    if not LIGADO or de_antes and estado["lido_em"][:10] > (agora - timedelta(days=DIAS_ENTRE_LEITURAS)).strftime("%Y-%m-%d"):
        return de_antes
    lidos = await os_de_cada_campeao(agora)
    if not lidos:
        return de_antes
    todos = {}
    for promete, produto in ([par for pares in lidos.values() for par in pares]
                             + [(produto["promete"], produto) for produto in de_antes if produto["do_campeao"] not in lidos]):
        todos.setdefault(produto["id"], dict(produto, promete=round(promete, 2)))
    produtos = sorted(todos.values(), key=lambda produto: -produto["promete"])[:PRODUTOS]
    db.atualizar_config(CHAVE, lambda dados: dados.update(produtos=produtos, campeoes=len(lidos), lido_em=agora.strftime(FORMATO)))
    return produtos


def sonda():
    """A medição, com as contagens no log e a lista dos anúncios num caso cifrado (casos_robo). Não grava nada."""
    import casos_robo
    lidos = asyncio.run(os_de_cada_campeao())
    for numero, pares in enumerate(lidos.values(), 1):
        valores = sorted(produto["valor"] for _promete, produto in pares)
        print(f"Campeão {numero}: {len(pares)} irmão(s)" + (f", de R$ {valores[0]:.0f} a R$ {valores[-1]:.0f} por venda" if valores else ""))
    print(f"Campeões lidos: {len(lidos)}; irmãos: {sum(map(len, lidos.values()))}")
    pasta = casos_robo.guardar(None, "irmaos", "sonda", "os irmãos dos campeões, para o Claude ver os produtos")
    if pasta:
        with open(os.path.join(pasta, "irmaos.json"), "w", encoding="utf-8") as arquivo:
            json.dump(lidos, arquivo, ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    if sys.argv[1:] != ["sonda"]:
        print(__doc__)
        sys.exit(2)
    sys.exit(sonda())
