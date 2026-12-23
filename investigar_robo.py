#!/usr/bin/env python3
"""
Investiga no servidor por que o robô automático da Shopee Vídeo não acha o produto de um
vídeo ("o link não diz o produto do vídeo"). Para os vídeos que o robô pulou e para os
próximos da Fonte dos Vídeos do painel, segue o link como o robô segue e mostra só a
forma: por que tipos de página ele passou, se chegou a um produto ou a um vídeo (Ver
Produtos), se a API de afiliado devolve a oferta do produto e, nos próximos, se a busca
acha o mesmo produto pagando mais por venda (P33 e P58, sem a IA). No fim, as contagens.
Antes, cada tentativa das últimas 24 h que não deu certo, com a hora, o passo e a forma
do motivo (o texto fixo do código, com "…" no que muda de um vídeo para outro), e, por hora
dos 3 dias do registro, os produtos anexados, os que não ficaram depois do Feito e os erros
de sistema da Shopee na API de afiliado. E quantos dos próximos vídeos enchem a tela do celular
ou vão com faixas pretas (22/12/2026), só em contagens.

Usado pelo workflow investigar_robo.yml (só à mão). O log do Actions é público: nunca
imprime links, nomes de produto ou textos; só tipos de página, contagens e o motivo do
pulo quando ele é um texto fixo do código (sem nada do vídeo ou do produto).

    python3 investigar_robo.py [QUANTOS]   # os pulados e os QUANTOS próximos (padrão 15)
"""
import ast
import asyncio
import logging
import os
import re
import sys
from collections import Counter
from datetime import timedelta

import api_shopee
import assistente_shopee_video as assistente
import db
import estilos_da_edicao
import pack_de_videos
import videos

PADRAO_PROXIMOS = 15
# Quantos dos próximos vídeos têm a tela medida: cada um leva uns 2 s no servidor, e a tarefa tem 8 min para tudo.
VIDEOS_MEDIDOS = 60
PASTA = os.path.dirname(os.path.abspath(__file__))
# Onde nascem os motivos do robô (as Paradas dele e as respostas do postador).
ARQUIVOS_DOS_MOTIVOS = ("robo_shopee_video.py", "postador_shopee_video.py")


async def classificar(link):
    """(resultado em poucas palavras, tipos de página por onde o link passou)."""
    caminho = await api_shopee.seguir_link(link)
    tipos = [api_shopee.tipo_de_link(endereco) for endereco in caminho]
    destino = await api_shopee.link_para_converter(link)
    if api_shopee.eh_video(destino):
        return "link de vídeo (Ver Produtos)", tipos
    produto = api_shopee.produto_do_link(destino)
    if not produto:
        return f"não chega a um produto (parou em: {api_shopee.tipo_de_link(destino)})", tipos
    loja, item = re.search(r"/product/(\d+)/(\d+)", produto).groups()
    if await assistente._consultar_produto(loja, item):
        return "produto com oferta na API de afiliado", tipos
    return "produto SEM oferta na API de afiliado", tipos


async def comissao(link):
    """
    O que a troca pelo mesmo produto que paga mais (P33) acharia, sem a IA e sem o celular:
    quantos vieram na busca por maior comissão, quantos de nome e preço parecidos pagam mais
    por venda que o do link (P58) e quanto a mais por venda paga o melhor, em %. Só números:
    o valor em reais fica fora do log, que é público.
    """
    import robo_shopee_video as robo
    produtos, _ = await assistente.produtos_do_link(link)
    if not produtos:
        return "comissão: a API não diz o produto", False
    original = produtos[0]
    if not original["preco"]:
        return "comissão: a API não diz o preço do produto", False
    ofertas = await api_shopee.buscar_ofertas_shopee(robo.termo_da_busca(original["nome"]),
                                                     limite=robo.OFERTAS_NA_BUSCA, sort_type=5)
    sem_taxa = sum(1 for oferta in ofertas if not oferta.get("commissionRate"))
    antes = robo.valor_por_venda(original["preco"], original["comissao"])
    # Os de nome e preço que podem caber na faixa do mais barato (P284 1): os que pagam mais e os mais baratos; a
    # IA, que diz quais são o mesmo item, fica para o robô.
    parecidos = robo.candidatos_da_troca(original, ofertas)
    candidatos = [c for c in parecidos if c["valor"] > antes]
    baratos = sum(1 for c in parecidos if c["preco"] < original["preco"])
    texto = f"comissão: {len(ofertas)} na busca ({sem_taxa} sem a taxa), {baratos} parecido(s) mais barato(s)"
    if not candidatos:
        return f"{texto}, nenhum parecido pagando mais por venda", False
    ganho = f"+{(candidatos[0]['valor'] / antes - 1) * 100:.0f}% por venda" if antes else "o do link não paga comissão"
    return f"{texto}, {len(candidatos)} parecido(s) pagando mais por venda (o melhor: {ganho})", True


def links_das_fontes():
    """id do vídeo → link, de todas as fontes (os pulados podem ser de uma fonte antiga)."""
    links = {}
    for fonte in assistente.FONTES:
        try:
            for id_video, _, link, _ in assistente._candidatos(fonte):
                links[id_video] = link
        except Exception as e:
            print(f"   fonte {fonte}: não deu para ler ({type(e).__name__})")
    return links


def textos_fixos():
    """
    Os textos escritos inteiros no código do robô e do postador (fora os pedaços de
    f-string, que levam o nome do produto). Motivo igual a um deles é texto público do
    repositório e pode sair no log.
    """
    textos = set()
    for arquivo in ARQUIVOS_DOS_MOTIVOS:
        with open(os.path.join(PASTA, arquivo), encoding="utf-8") as f:
            arvore = ast.parse(f.read())
        de_f_string = {id(parte) for no in ast.walk(arvore) if isinstance(no, ast.JoinedStr) for parte in no.values}
        textos |= {no.value for no in ast.walk(arvore)
                   if isinstance(no, ast.Constant) and isinstance(no.value, str) and id(no) not in de_f_string}
    return textos


def moldes_fixos():
    """
    As frases montadas no código do robô e do postador (f-strings), como (regex, molde): o
    molde é o texto fixo com "…" no lugar do que muda, e a regex reconhece um motivo
    montado por ela. As de texto fixo mais longo primeiro: dizem mais do motivo.
    """
    moldes = []
    for arquivo in ARQUIVOS_DOS_MOTIVOS:
        with open(os.path.join(PASTA, arquivo), encoding="utf-8") as f:
            arvore = ast.parse(f.read())
        for no in ast.walk(arvore):
            if not isinstance(no, ast.JoinedStr):
                continue
            partes = [parte.value if isinstance(parte, ast.Constant) else None for parte in no.values]
            fixo = "".join(parte for parte in partes if parte)
            if len(fixo) < 12:
                continue
            regex = "".join(re.escape(parte) if parte is not None else ".+?" for parte in partes)
            moldes.append((len(fixo), re.compile(regex + "$", re.S),
                           "".join(parte if parte is not None else "…" for parte in partes)))
    return [(regex, molde) for _, regex, molde in sorted(moldes, key=lambda m: -m[0])]


def forma_do_motivo(motivo, fixos, moldes):
    """O motivo como pode sair no log: inteiro se é texto fixo do código; senão o molde que o montou; senão ""."""
    if not motivo or motivo in fixos:
        return motivo or ""
    return next((molde for regex, molde in moldes if regex.match(motivo)), "")


# Os resultados que deram certo (o resto entra na lista do que não deu).
DERAM_CERTO = ("salvo", "postado", "apagado", "treino ok", "saúde lida", "respondido", "comentado", "descurtido")


def tentativas_que_nao_deram_certo():
    """(hora, ação, resultado, passo, forma do motivo) das últimas 24 h, da mais velha para a mais nova."""
    import robo_shopee_video as robo   # aqui dentro: o robô traz a IA e o celular junto
    desde = robo._momento(robo.agora_br() - timedelta(hours=24))
    with db.conexao() as con:
        try:
            linhas = con.execute(
                "SELECT momento, acao, resultado, passo, motivo FROM shopee_video_tentativas WHERE momento >= ? "
                f"AND resultado NOT IN ({','.join('?' * len(DERAM_CERTO))}) ORDER BY momento",
                (desde, *DERAM_CERTO)).fetchall()
        except Exception:
            return []
    fixos, moldes = textos_fixos(), moldes_fixos()
    return [(momento[5:16], acao, resultado, passo or "outro", forma_do_motivo(motivo, fixos, moldes))
            for momento, acao, resultado, passo, motivo in linhas]


def anexar_e_erros_da_api(dias=3):
    """
    Por hora dos últimos dias (o registro guarda 3), só nas horas com algum deles: quantos produtos
    o robô anexou pelo Adicionar (o Feito tocado), quantos não ficaram na tela final depois do Feito
    e quantas buscas da API de afiliado deram o erro de sistema da Shopee (as salvas pela nova
    tentativa e as negadas por ele): [(hora, anexados, não ficaram, erros da API)]. Em 09/11, os 4
    produtos seguidos que não ficaram foram na mesma hora desses erros: separa a falha da Shopee
    naquela hora da do app.
    """
    import registro_processos
    import robo_shopee_video as robo   # aqui dentro: o robô traz a IA e o celular junto
    desde = robo._momento(robo.agora_br() - timedelta(days=dias))
    horas = {}

    def somar(momento, posicao):
        hora = f"{momento[8:10]}/{momento[5:7]} {momento[11:13]}h"
        horas.setdefault((momento[:13], hora), [0, 0, 0])[posicao] += 1

    for momento, _processo, resultado, _detalhe, _origem in registro_processos.sequencia(
            robo.REGISTRO, "anexar o produto", desde):
        if resultado == "anexado":
            somar(momento, 0)
        elif resultado.startswith("não ficou"):
            somar(momento, 1)
    erros = (registro_processos.sequencia(api_shopee.ROBO_DO_REGISTRO, api_shopee.PROCESSO_DO_ERRO_DE_SISTEMA, desde)
             + registro_processos.sequencia(api_shopee.ROBO_DO_REGISTRO, api_shopee.PROCESSO_DA_BUSCA_NEGADA, desde,
                                            resultado=api_shopee.RESULTADO_DO_ERRO_DE_SISTEMA))
    for linha in erros:
        somar(linha[0], 2)
    return [(hora, *contas) for (_ordem, hora), contas in sorted(horas.items())]


def pulados():
    """
    (id do vídeo, passo em que parou, motivo) dos vídeos que o robô pulou. O passo é o
    rótulo fixo do histórico do robô (robo_shopee_video.passo_do_motivo); o motivo vem só
    quando é um texto fixo do código (textos_fixos), senão "", porque pode ter o nome do
    produto.
    """
    import robo_shopee_video as robo   # aqui dentro: o robô traz a IA e o celular junto
    with db.conexao() as con:
        try:
            linhas = con.execute("SELECT id_video, motivo FROM shopee_video_rascunhos WHERE estado = 'pulado' "
                                 "ORDER BY id DESC").fetchall()
        except Exception:
            return []
    fixos = textos_fixos()
    return [(id_video, robo.passo_do_motivo(motivo) or "sem motivo", motivo if motivo in fixos else "")
            for id_video, motivo in linhas]


def proximos(quantos):
    """Os próximos vídeos da fonte do painel que nem o assistente mandou nem o robô usou."""
    fonte = (db.ler_config("shopee_video", {}) or {}).get("fonte", assistente.FONTE_PADRAO)
    escolhidos = [link for _, arquivo, link, _ in assistente.candidatos_nao_usados(fonte) if link and arquivo]
    return fonte, escolhidos[:quantos]


def forma_da_tela(caminho):
    """Como o vídeo aparece no celular, em pé (9:16): enchendo a tela ou com faixas pretas, e por quê."""
    medidas = videos.imagem_sem_as_bordas(caminho, timeout=30)
    if not medidas:
        return "sem dar para ler"
    largura, altura, x, y, ate_x, ate_y = medidas

    def cheia(l, a):
        return a > 0 and abs(l / a * 16 / 9 - 1) <= estilos_da_edicao.PERTO_DA_TELA
    if cheia(ate_x - x, ate_y - y):
        return "enche a tela"
    if cheia(largura, altura):
        return "faixas pretas que já vêm no vídeo"
    return "faixas pretas da edição: quadrado ou deitado" if largura >= altura else "faixas pretas da edição: em pé, fora do 9:16"


def _proximos_no_disco():
    """[(id, arquivo)] dos próximos vídeos da fonte que ainda estão no disco."""
    fonte = (db.ler_config("shopee_video", {}) or {}).get("fonte", assistente.FONTE_PADRAO)
    return [(ident, arquivo) for ident, arquivo, link, _ in assistente.candidatos_nao_usados(fonte)
            if link and arquivo and os.path.isfile(arquivo)]


def telas_dos_proximos(quantos=VIDEOS_MEDIDOS):
    """{forma da tela: quantos} dos próximos vídeos da fonte que ainda estão no disco."""
    return Counter(forma_da_tela(arquivo) for _ident, arquivo in _proximos_no_disco()[:quantos])


async def tamanhos_dos_proximos():
    """
    {(de onde veio, o lado menor em pixels): quantos} dos vídeos da fonte que estão no disco: a edição sai em 720 (P369 1),
    e só o vídeo que vem maior que isso ganharia nitidez em 1080.
    """
    contagem = Counter()
    for ident, arquivo in _proximos_no_disco():
        largura, altura = await videos.dimensoes(arquivo, timeout=20)
        contagem["do pack" if pack_de_videos.eh_do_pack(ident) else "dos grupos", min(largura or 0, altura or 0)] += 1
    return contagem


async def investigar(quantos):
    contagem = Counter()
    ruins = tentativas_que_nao_deram_certo()
    print(f"== Tentativas das últimas 24 h que não deram certo: {len(ruins)}")
    for quando, acao, resultado, passo, forma in ruins:
        print(f"   {quando} {acao} → {resultado} em {passo}" + (f": {forma}" if forma else ""))
    print("== Anexar × erro de sistema da Shopee na API (3 dias, por hora: anexados | não ficaram depois do Feito "
          "| erros da API)")
    for hora, anexados, nao_ficaram, erros in anexar_e_erros_da_api():
        print(f"   {hora}: {anexados} | {nao_ficaram} | {erros}")
    links = links_das_fontes()
    lista = pulados()
    print(f"== Vídeos que o robô pulou: {len(lista)}")
    for i, (id_video, passo, fixo) in enumerate(lista, 1):
        motivo = f"parou em {passo}" + (f" ({fixo})" if fixo else "")
        link = links.get(id_video)
        if not link:
            print(f"   {i}. motivo: {motivo} | o vídeo já saiu da fonte")
            continue
        resultado, tipos = await classificar(link)
        contagem[f"pulado ({motivo}): {resultado}"] += 1
        print(f"   {i}. motivo: {motivo} | caminho: {' → '.join(tipos)} | {resultado}")

    fonte, links_proximos = proximos(quantos)
    print(f"== Próximos {len(links_proximos)} vídeos da fonte ({fonte})")
    for i, link in enumerate(links_proximos, 1):
        resultado, tipos = await classificar(link)
        contagem[f"próximo: {resultado}"] += 1
        extra = ""
        if resultado == "produto com oferta na API de afiliado":
            extra, achou = await comissao(link)
            contagem["próximo: há o mesmo produto pagando mais por venda" if achou
                     else "próximo: nenhum pagando mais por venda"] += 1
            extra = f" | {extra}"
        print(f"   {i}. caminho: {' → '.join(tipos)} | {resultado}{extra}")

    telas = telas_dos_proximos()
    print(f"== A tela dos próximos {sum(telas.values())} vídeos da fonte")
    for forma, n in telas.most_common():
        print(f"   {n} × {forma}")
    print("== O tamanho dos vídeos da fonte (o lado menor, em pixels)")
    for (de_onde, lado), n in sorted((await tamanhos_dos_proximos()).items()):
        print(f"   {n} × {lado or 'não abriu'} {de_onde}")

    print("== Contagem")
    for resultado, n in sorted(contagem.items()):
        print(f"   {n} × {resultado}")


def main(argumentos):
    if len(argumentos) > 1 or (argumentos and not argumentos[0].isdigit()):
        print(__doc__)
        return 2
    # Os módulos logam links e nomes; aqui o log é público, e o resultado sai pelos prints.
    logging.disable(logging.CRITICAL)
    try:
        asyncio.run(investigar(int(argumentos[0]) if argumentos else PADRAO_PROXIMOS))
    finally:
        logging.disable(logging.NOTSET)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
