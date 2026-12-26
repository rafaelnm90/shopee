"""
O comercial do Google Flow feito a partir de um storyboard, como no Reel que o Rafael mandou (25/12/2026, 3h33): uma imagem só com
as cenas de um ensaio de marca do produto e, dela, o vídeo. "Em vez daquele script dele, pode ser o nosso, ou até misturar com o
script dele, porque o vídeo final dele ficou legal."

Do Reel vêm as cenas (o produto inteiro, dois detalhes de perto, as mãos, o uso na vida real e o plano final) e a imagem única, que
prende o mesmo produto, a mesma pessoa e a mesma luz em todas. Do nosso, quem aparece é quem usa o produto, com ele no corpo quando
é de vestir (flow.quem_usa_o_produto), e o locutor diz o que é o produto e a vantagem que se vê.

O storyboard é feito no modo Imagem do Flow, sem crédito, com a foto do anúncio de referência; a IA o confere quadro a quadro com a
foto, e ele é refeito uma vez. Só com ele certo o vídeo é gerado. A amostra vai só ao privado do Rafael (flow_shopee_video.py amostra
--tv --storyboard); o produto dela é o que paga e vende mais entre os das lojas das Ofertas Exclusivas e, depois, os em alta, também o
que a foto não deixa virar comercial no servidor (comercial_da_foto), como a roupa vestida; com --mesmo, o da amostra anterior, para as
duas ficarem lado a lado. No robô, ele é um dos roteiros sorteados (roteiros_do_flow, com STORYBOARD_NO_SORTEIO); sem o storyboard
certo, o vídeo sai pela foto do anúncio, com o roteiro de sempre.

Usado por: flow_shopee_video. Pedido do Rafael: DECISOES.md, Shopee Vídeo.
"""
import asyncio
import os

import casos_robo
import ofertas_exclusivas
import postador_shopee_video as ps

QUADROS = 6
TENTATIVAS = 2
PRODUTOS_OLHADOS = 12                       # cada um custa um pedido à IA
PALAVRAS_DO_QUADRO, PALAVRAS_DO_PLANO = 20, 8
LETRAS_DO_PLANO = 60
DO_PRODUTO = ("link", "nome", "item", "valor", "origem", "estilo", "prompt", "cena")     # o que passa de uma amostra à outra
SEM_QUEM, SEM_AS_CENAS = "a IA não disse quem usa o produto", "a IA não escreveu as cenas"
SEM_A_FOTO = "a foto de referência não apareceu na galeria do celular"

# As cenas do Reel, em ordem, no produto que se veste e no resto.
CENAS_NO_CORPO = (
    "1, a pessoa de corpo inteiro com ele no corpo, na cena mais bonita; 2, de perto, um detalhe dele no corpo (o tecido, a "
    "costura, o decote, o fecho); 3, de perto, outro detalhe, de outro lugar dele; 4, a pessoa andando ou virando devagar, com o "
    "caimento à vista; 5, a mesma pessoa com ele num momento simples do dia a dia; 6, o plano final, de corpo inteiro")
CENAS_DO_PRODUTO = (
    "1, o produto inteiro, sozinho, na cena mais bonita; 2, um detalhe dele bem de perto (o acabamento, o material, o fecho); 3, "
    "outro detalhe, de outro lugar dele; 4, as mãos mostrando uma coisa que ele faz de verdade; 5, {quem} usando o produto na vida "
    "real; 6, o plano final, com ele inteiro, sozinho, apoiado numa superfície")
PEDIDO_DAS_CENAS = (
    "Você é diretor de arte de ensaios de marca. A imagem é a foto oficial do anúncio de \"{nome}\", vendido na Shopee, no Brasil. "
    "Monte o storyboard de um comercial de 8 segundos, em pé, com {quantos} quadros, na ordem do vídeo: {cenas}.{pessoa}\n"
    "Só entra o que a foto mostra ou o que é certo num produto assim: na dúvida sobre uma parte ou uma função dele, escolha outra "
    "cena. Nada de água, fogo, queda, teste de força, comida, criança, outro produto, marca ou texto. Todos os quadros no mesmo "
    "lugar, ou em dois lugares vizinhos, com a mesma luz e as mesmas cores. Responda só com um JSON, sem nada antes ou depois:\n"
    '{{"luz": "...", "quadros": ["...", "..."], "planos": ["...", "..."], "fala": "...", "cena": "..."}}\n'
    "- luz: em inglês, o lugar, a luz e as cores do comercial inteiro, até 14 palavras.\n"
    "- quadros: {quantos} frases em inglês, uma por quadro, até {do_quadro} palavras cada: de que distância e o que se vê.\n"
    "- planos: os mesmos {quantos} quadros, em inglês, até {do_plano} palavras cada, com o movimento da câmera.\n"
    "- fala: o que o locutor fala, em português do Brasil, 2 frases curtas com até {da_fala} palavras ao todo: o que é o produto, "
    "com o nome que as pessoas usam, com a vantagem que se vê nele, e a chamada para comprar.{sem_vazio} Sem marca, sem preço, sem "
    "dizer que vai acabar e sem prometer o que o produto não faz.\n"
    "- cena: uma frase em português que conta o comercial, para o Rafael."
)
IMAGEM = (
    "Storyboard sheet of a premium brand commercial for the product in the reference image: one single vertical image split into "
    "exactly {quantos} photorealistic panels, 2 columns by 3 rows, all the same size, separated by thin white lines. Every panel is "
    "a frame of the same commercial, shot on a cinema camera: {luz}. {pessoa}Panels, from left to right, top to bottom: {quadros}. "
    "In every panel the product looks exactly like in the reference image: same shape, colors, materials, seams, details and "
    "proportions{no_corpo}. No text, no numbers, no captions, no logo and no watermark."
)
A_MESMA_PESSOA = ("The same person in every panel that shows someone: {pessoa}, invented, looking like a real person and not like "
                  "anyone famous. ")
NO_CORPO = ", always worn on the body the way it is meant to be worn, never held in the hands and never on a hanger"
VIDEO = (
    "Premium vertical TV commercial, photorealistic, shot on a cinema camera. The reference image is its storyboard, {quantos} "
    "panels, left to right, top to bottom: each panel is one full-screen shot, in that order, with clean cuts: {planos}. Never show "
    "the grid, the white lines or a split screen. The product is identical in every shot{no_corpo}.{pessoa} An off-screen Brazilian "
    "announcer says calmly, from the 1st to the 6th second: \"{fala}\" Soft commercial music, no subtitles, no text, no logo. "
    "{diccao}"
)
NO_CORPO_NO_VIDEO, DE_BOCA_FECHADA = ", always worn, never on a hanger", " Same person in every shot, lips closed, never speaking."
CONFERENCIA = (
    "A 1ª imagem é um storyboard feito por IA, uma imagem só com vários quadros, de um comercial do produto da 2ª, a foto do "
    "anúncio. Olhe quadro por quadro e compare só o que se vê. {detalhes}{pessoa} Responda só com um JSON, sem mais nada: "
    '{{"quadros": quantos quadros o storyboard tem, "mesmo_produto": true ou false (em todos os quadros em que ele aparece, é o '
    'mesmo da foto: forma, cores, partes e detalhes), "mesma_pessoa": true ou false{da_pessoa}, "diferencas": "em português, curto, '
    'o que mudou e em que quadro; vazio se nada", "defeitos": "em português, curto, defeitos visíveis, como mãos, dedos, rosto, '
    'letras ou objeto solto no ar, e em que quadro; vazio se nada"}}'
)


def _flow():
    import flow_shopee_video     # ele importa este módulo
    return flow_shopee_video


def _numa_linha(valor, palavras=0):
    """O texto numa linha, sem ponto no fim, com até essas palavras (0: todas)."""
    texto = " ".join(str(valor or "").split())
    return " ".join(texto.split()[:palavras or None]).rstrip(" .,;:")


def escrever_as_cenas(nome, foto, pessoa=None, no_corpo=False):
    """
    As cenas do comercial, escritas pela IA com a foto do anúncio (os bytes): {"luz", "quadros", "planos", "fala", "cena"}; None sem
    a resposta dela ou com quadros de menos. pessoa: quem aparece (flow.sortear_a_pessoa), None quando ninguém. no_corpo: o produto
    vai no corpo dela em todos.
    """
    flow = _flow()
    cenas = CENAS_NO_CORPO if no_corpo else CENAS_DO_PRODUTO.format(quem="a pessoa" if pessoa else "as mãos de alguém")
    quem = f" A pessoa, a mesma em todos: {pessoa['descricao']}." if pessoa else " Ninguém aparece, só as mãos."
    pedido = PEDIDO_DAS_CENAS.format(nome=nome, quantos=QUADROS, cenas=cenas, pessoa=quem, do_quadro=PALAVRAS_DO_QUADRO,
                                     do_plano=PALAVRAS_DO_PLANO, da_fala=flow.PALAVRAS_DO_LOCUTOR_CURTO,
                                     sem_vazio=flow._FALA_QUE_DIZ_ALGO)
    for vez in range(2):
        try:
            texto = asyncio.run(flow.api_gemini.gerar_texto_gemini(pedido + (flow.DE_NOVO_SEM_FRASE_VAZIA if vez else ""),
                                                                   imagens=[(foto, "image/jpeg")]))
        except Exception:
            texto = None
        dados = ps._json_da_ia(texto)
        if not isinstance(dados, dict):
            return None
        quadros, planos = ([_numa_linha(q, n) for q in dados.get(campo) or [] if _numa_linha(q)][:QUADROS]
                           for campo, n in (("quadros", PALAVRAS_DO_QUADRO + 5), ("planos", PALAVRAS_DO_PLANO + 2)))
        feitas = {"luz": _numa_linha(dados.get("luz"), 18), "quadros": quadros, "planos": planos,
                  "fala": " ".join(str(dados.get("fala") or "").split())[:200], "cena": _numa_linha(dados.get("cena"))[:300]}
        if len(quadros) < QUADROS or len(planos) < QUADROS or not feitas["luz"] or not feitas["fala"]:
            return None
        if not flow.fala_vazia(feitas["fala"]):
            break
    return feitas


def pedido_da_imagem(cenas, pessoa=None, no_corpo=False):
    """O pedido do storyboard, em inglês, para o modo Imagem do Flow."""
    quadros = "; ".join(f"{n}) {quadro}" for n, quadro in enumerate(cenas["quadros"], 1))
    return IMAGEM.format(quantos=QUADROS, luz=cenas["luz"], quadros=quadros, no_corpo=NO_CORPO if no_corpo else "",
                         pessoa=A_MESMA_PESSOA.format(pessoa=pessoa["ingles"]) if pessoa else "")


def pedido_do_video(cenas, pessoa=None, no_corpo=False):
    """O pedido do vídeo pelo storyboard, dentro das letras que o pedido ao Flow guarda: os planos encolhem, a fala nunca."""
    flow, letras = _flow(), LETRAS_DO_PLANO
    while True:
        planos = "; ".join(f"{n}) {plano if len(plano) <= letras else plano[:letras].rsplit(' ', 1)[0]}"
                           for n, plano in enumerate(cenas["planos"], 1))
        pedido = VIDEO.format(quantos=QUADROS, planos=planos, fala=cenas["fala"], diccao=flow.DICCAO_CLARA,
                              no_corpo=NO_CORPO_NO_VIDEO if no_corpo else "", pessoa=DE_BOCA_FECHADA if pessoa else "")
        if len(pedido) <= flow.LETRAS_DO_PROMPT or letras <= 15:
            return pedido[:flow.LETRAS_DO_PROMPT]
        letras -= 5


def conferir(storyboard, foto, pessoa=None, no_corpo=False):
    """
    A IA olha o storyboard (o arquivo) ao lado da foto do anúncio: {"mesmo", "pessoa" (True quando ninguém devia aparecer),
    "quadros", "diferencas", "defeitos"}, com None no que ela não respondeu.
    """
    flow = _flow()
    quem = (f" A pessoa pedida: {pessoa['descricao']}." if pessoa else " Só as mãos de alguém podem aparecer.")
    # A mulher da amostra saiu igual à da foto do anúncio, e o Rafael deixou (25/12/2026, 20h14): o que não pode é trocar de um quadro
    # para o outro, nem ser quem não usa o produto.
    da_pessoa = (" (quem aparece é a mesma pessoa em todos e combina com a pedida, ou é a da foto do anúncio"
                 + (", sempre com o produto no corpo, nunca com ele na mão ou no cabide)" if no_corpo else ")")
                 if pessoa else " (nenhum rosto aparece)")
    pedido = CONFERENCIA.format(detalhes=ps.DETALHES_QUE_A_IA_MUDA, pessoa=quem, da_pessoa=da_pessoa)
    try:
        imagens = []
        for caminho in (storyboard, foto):
            with open(caminho, "rb") as arquivo:
                imagens.append((flow.jpeg_sem_metadados(arquivo.read()), "image/jpeg"))
        texto = asyncio.run(flow.api_gemini.gerar_texto_gemini(pedido, imagens=imagens))
    except Exception:
        texto = None
    visto, dados = flow.ler_conferencia(texto), ps._json_da_ia(texto)
    dados = dados if isinstance(dados, dict) else {}
    certa, quantos = dados.get("mesma_pessoa"), dados.get("quadros")
    return dict(visto, pessoa=certa if isinstance(certa, bool) else None, quadros=quantos if isinstance(quantos, int) else None)


def na_amostra(d, atual):
    """O storyboard da amostra (_fazer); sem ele, nada é gerado, e o porquê fica nela. Devolve a amostra."""
    flow = _flow()
    return _fazer(d, atual, flow.marcar_amostra, flow.amostra_guardada, "amostra", "Amostra", pela_foto=False)


def na_producao(d, atual):
    """O storyboard do vídeo de IA do robô (_fazer); sem ele, o vídeo sai pela foto do anúncio. Devolve o andamento."""
    flow = _flow()
    return _fazer(d, atual, flow.guardar_producao, flow.producao, f"producao_{atual['data']}", "Vídeo de IA", pela_foto=True)


def _fazer(d, atual, guardar_no, ler, prefixo, rotulo, pela_foto):
    """
    O storyboard, com a trava do celular na mão, antes do Gerar do vídeo: quem usa o produto, as cenas, a imagem no modo Imagem (sem
    crédito) e a conferência da IA, refeita uma vez. Valendo, o andamento passa a ter a "foto_do_video" e o pedido do vídeo.
    guardar_no e ler: onde ele fica; prefixo: o começo do nome do arquivo; pela_foto: sem o storyboard, o vídeo sai pela foto do
    anúncio. Devolve o andamento. SemCreditos sobe: sem os do vídeo, nem a imagem é feita.
    """
    flow = _flow()

    def sem(motivo, conferencia=None):
        return flow._sem_a_imagem(motivo, "", conferencia, guardar_no, ler, rotulo, pela_foto=pela_foto)
    with open(atual["foto"], "rb") as arquivo:
        foto = flow.jpeg_sem_metadados(arquivo.read())
    quem = flow.quem_usa_o_produto(atual.get("nome", ""), foto, so_o_produto=True)
    if not quem:
        return sem(SEM_QUEM)
    alguem = quem["quem"] != flow.NENHUM_PERSONAGEM
    pessoa = flow.sortear_a_pessoa(sexo="" if quem["quem"] == flow.QUALQUER_UM else quem["quem"]) if alguem else None
    no_corpo = bool(alguem and quem["veste"])
    cenas = escrever_as_cenas(atual.get("nome", ""), foto, pessoa, no_corpo)
    if not cenas:
        return sem(SEM_AS_CENAS)
    print(f"{rotulo}: {QUADROS} cenas escritas ({'com a pessoa sorteada' if pessoa else 'só o produto'}); o storyboard antes do vídeo")
    storyboard = os.path.join(flow.PASTA, f"{prefixo}_storyboard.jpg")
    na_galeria = flow.foto_na_galeria(d, atual["foto"], "_referencia")
    if not na_galeria:
        return sem(SEM_A_FOTO)
    visto, feitas, vale = None, 0, False
    try:
        flow.abrir_o_projeto(d, saldo_minimo=atual["custo"])
        while feitas < TENTATIVAS and not vale:
            feitas += 1
            flow.gerar_a_imagem(d, pedido_da_imagem(cenas, pessoa, no_corpo), storyboard, com_foto=True)
            visto = conferir(storyboard, atual["foto"], pessoa, no_corpo)
            vale = visto["mesmo"] is True and visto["pessoa"] is True and visto["quadros"] == QUADROS
            print(f"{rotulo}: storyboard {feitas} feito; a IA conferiu: {flow.ROTULOS_DA_CONFERENCIA[visto['mesmo']]}; "
                  f"{visto['quadros'] if visto['quadros'] is not None else '?'} quadro(s)")
    except flow.SemCreditos:
        raise
    except flow.Parada as e:
        casos_robo.guardar(d, "video de IA", "parou", f"storyboard: {e}", passo="flow storyboard")
        return sem(f"o Flow parou no storyboard: {e}", visto)
    finally:
        flow.tirar_da_galeria(d, na_galeria)
    if not vale:
        return sem(f"a IA não confirmou o storyboard em {feitas} imagens", visto)
    guardar_no(foto_do_video=storyboard, prompt=pedido_do_video(cenas, pessoa, no_corpo), fala=cenas["fala"], cena=cenas["cena"],
               imagem={"estado": "feita", "storyboard": QUADROS, "tentativas": feitas, "conferencia": visto, "em": flow.agora(),
                       **({"pessoa": pessoa["descricao"]} if pessoa else {})})
    print(f"{rotulo}: o storyboard vale ({feitas} imagem(ns)); o vídeo sai dele")
    return ler()


def o_da_anterior(anterior):
    """
    O produto da amostra anterior do Flow, para as duas ficarem lado a lado (o vestido da P470 1): os campos dela e a "foto" do
    anúncio (os bytes), sem perguntar nada à IA; None sem a amostra ou sem a foto dela no servidor.
    """
    if not (anterior.get("link") and anterior.get("nome") and anterior.get("item") and anterior.get("prompt")):
        return None
    try:
        with open(anterior["foto"], "rb") as arquivo:
            foto = arquivo.read()
    except (KeyError, OSError):
        return None
    return dict({campo: anterior.get(campo) for campo in DO_PRODUTO}, foto=foto)


async def _o_campeao(posicao, agora):
    """
    [O campeão dessa posição] (de 1 em diante) entre os que ainda têm um anúncio bom, do que mais rendeu para o que menos, e, depois
    deles, os irmãos (videos_dos_campeoes e irmaos_dos_campeoes); [] sem ele.
    """
    import irmaos_dos_campeoes   # ele e o videos_dos_campeoes importam o robô, que importa este módulo
    import videos_dos_campeoes
    quantos = 0
    async for produto in videos_dos_campeoes.para_o_comercial(agora, set()):
        quantos += 1
        if quantos == posicao:
            return [dict(produto, origem="os campeões dos vídeos")]
    return [dict(irmao, item=irmao["id"], origem="os irmãos dos campeões")
            for irmao in irmaos_dos_campeoes.guardados()[posicao - quantos - 1:][:1]]


def escolher(fora=(), serve=None, campeao=0, variacao=None):
    """
    O produto da amostra: o 1º, na ordem das lojas das Ofertas Exclusivas e depois dos em alta, que a IA diz que serve e que a IA de
    vídeo não muda (sem letras nem marca no corpo dele): o pedido de flow.pedido_para_o_anuncio com "item", "valor", "origem" e
    "posicao", ou None. serve(pedido): só o produto que passa por ela (a amostra do espelho, flow.se_mostra_no_espelho). campeao: só o
    campeão dessa posição (_o_campeao), que pode ganhar vários vídeos; variacao: o roteiro do pedido (roteiros_do_flow).
    """
    import comercial_da_foto     # ele importa o recorte e o desenho, que o robô não usa
    import robo_shopee_video as robo
    flow, agora = _flow(), ofertas_exclusivas._agora()
    if campeao:
        fora, produtos = set(), asyncio.run(_o_campeao(campeao, agora))
    else:
        fora = {str(item) for item in fora} | set(robo.produtos_que_nao_voltam(agora))
        produtos = [dict(produto, item=produto["id"], origem="os das suas Ofertas Exclusivas")
                    for produto in asyncio.run(ofertas_exclusivas.anuncios_bons(agora, comercial_da_foto.POR_LOJA,
                                                                                comercial_da_foto.DAS_LOJAS))]
        produtos += [dict(produto, origem="os em alta da Shopee") for produto in comercial_da_foto._em_alta(agora, fora)]
    olhados = 0
    for produto in produtos:
        if str(produto["item"]) in fora or not produto.get("imagem"):
            continue
        if olhados >= PRODUTOS_OLHADOS:
            break
        olhados += 1
        pedido, _serve = flow.pedido_para_o_anuncio(produto["link"], produto["nome"], comercial_da_foto._foto(produto["imagem"]),
                                                    propaganda=True, **({"variacao": variacao} if variacao else {}))
        if pedido and (not serve or serve(pedido)):
            return dict(pedido, item=str(produto["item"]), valor=produto["valor"], origem=produto["origem"], posicao=campeao or olhados)
    return None
