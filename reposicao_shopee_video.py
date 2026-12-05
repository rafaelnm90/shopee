"""
Os posts do robô da Shopee Vídeo que perderam o anúncio (P364 1).

Quando a loja apaga o anúncio (ou ele sai da API de afiliado), o post do robô fica sem produto para comprar. Uma vez
por dia, o bot_mestre confere pela API os produtos do vídeo dos posts do robô dos últimos DIAS_CONFERIDOS dias
(`conferir`): o que a API não acha, em duas consultas seguidas, é dado como sumido. Para cada sumido, o mesmo produto
em outra loja é procurado pelo nome do anúncio, entre os anúncios bons (nota 4,5 e 100 vendidos ou mais, P309 1), do
que paga mais por venda para o que paga menos, e o Rafael recebe no privado o aviso com o link do post e o do anúncio
achado, uma vez por produto. Os sumidos ficam guardados (CHAVE_DAS_REPOSICOES), com o anúncio achado, para o robô pôr
o mesmo produto num vídeo novo, nunca o mesmo vídeo (a parte do robô vem depois do curso, porque precisa do celular).
Só ids, horas e números no registro. Escolha do Rafael (04/12/2026, P364 1): DECISOES.md, Shopee Vídeo.
"""
import asyncio
import logging
import time
from datetime import datetime, timedelta

import api_shopee
import db
import registro_processos
from fuso import fuso_horario

logger = logging.getLogger(__name__)

CHAVE_DAS_REPOSICOES = "shopee_video_reposicoes"
PROCESSO_DA_CONFERENCIA = "reposição: conferência dos anúncios dos posts"
REGISTRO = "shopee_video"
DIAS_CONFERIDOS = 30
# A API que não acha o anúncio na 1ª consulta é perguntada de novo depois desta pausa: o sumido é o que ela não
# acha nas duas.
PAUSA_DA_CONFIRMACAO = 5
PAUSA_ENTRE_CONSULTAS = 0.5
OFERTAS_DA_BUSCA = 20
# Os sumidos do mesmo dia vão juntos ao privado, em mensagens de até este tamanho (o Telegram aceita 4096 letras).
TAMANHO_DO_AVISO = 3500
# A memória dos sumidos guarda cada um por estes dias (o mesmo anúncio não volta a um post tão velho).
DIAS_NA_MEMORIA = 90
# A hora da conferência do dia no bot_mestre (e, na subida depois dela, uma conferência atrasada, se o dia ainda não
# tem).
HORA_DA_CONFERENCIA = datetime.strptime("11:37", "%H:%M").time()


def agora_br(agora=None):
    return agora or datetime.now(fuso_horario)


def _momento(agora):
    return agora_br(agora).strftime("%Y-%m-%d %H:%M:%S")


def ja_conferiu_hoje(agora=None):
    """A conferência do dia já rodou?"""
    feita = (db.ler_config(CHAVE_DAS_REPOSICOES, {}) or {}).get("conferido_em") or ""
    return feita.startswith(agora_br(agora).strftime("%Y-%m-%d"))


def posts_para_conferir(agora=None):
    """
    Os posts do robô dos últimos DIAS_CONFERIDOS dias, com os produtos do vídeo de cada um: [{post, link_post,
    itens: [(item, nome)]}], sem os produtos a mais.
    """
    import robo_shopee_video as robo
    desde = (agora_br(agora) - timedelta(days=DIAS_CONFERIDOS)).strftime("%Y-%m-%d %H:%M:%S")
    posts = []
    for rascunho in robo.listar("postado"):
        if (rascunho.get("postado_em") or "") < desde:
            continue
        itens = [str(item) for item in robo._itens_do_post(rascunho) if str(item or "").isdigit()]
        nomes = list(rascunho.get("anuncios") or []) or list(rascunho.get("produtos") or [])
        if itens:
            posts.append({"post": rascunho["id"], "link_post": rascunho.get("link_post") or "",
                          "itens": [(item, nomes[posicao] if posicao < len(nomes) else (nomes[0] if nomes else ""))
                                    for posicao, item in enumerate(dict.fromkeys(itens))]})
    return posts


def anuncio_sumiu(item):
    """
    O anúncio do item sumiu da API de afiliado? True só quando ela não o acha em duas consultas seguidas; None quando
    a consulta não deu certo (a falha não conta como sumido).
    """
    for vez in range(2):
        a_venda = asyncio.run(api_shopee.produto_a_venda(None, item))
        if a_venda is None:
            return None
        if a_venda:
            return False
        if vez == 0:
            time.sleep(PAUSA_DA_CONFIRMACAO)
    return True


def mesmo_produto_em_outra_loja(nome, fora):
    """
    O anúncio bom (nota 4,5 e 100 vendidos ou mais) que paga mais por venda entre os da busca pelo nome do anúncio
    sumido, sem ele (fora: o item): {item, nome, link, valor}; None sem nenhum.
    """
    import robo_shopee_video as robo
    termo = robo.termo_da_busca(nome or "")
    if not termo:
        return None
    try:
        ofertas = asyncio.run(api_shopee.buscar_ofertas_shopee(termo, limite=OFERTAS_DA_BUSCA, sort_type=1))
    except Exception as e:
        logger.warning(f"⚠️ [Reposição] A busca do mesmo produto deu erro: {type(e).__name__}")
        return None
    notas = {str(oferta.get("itemId") or ""): oferta for oferta in ofertas or []}
    for candidato in robo.candidatos_do_achado(ofertas or [], fora=str(fora)):
        oferta = notas.get(candidato["item"]) or {}
        try:
            nota = float(oferta.get("ratingStar") or 0)
        except (TypeError, ValueError):
            nota = 0.0
        if robo.anuncio_bom(nota, candidato["vendas"]):
            return {"item": candidato["item"], "nome": candidato["nome"], "link": candidato["link"],
                    "valor": candidato["valor"]}
    return None


CABECALHO_DO_AVISO = ("📦 Post da Shopee Vídeo sem produto: o anúncio saiu do ar (a loja apagou ou ele saiu da API de "
                      "afiliado). Depois do curso, o robô põe o mesmo produto num vídeo novo, nunca o mesmo vídeo "
                      "(P364 1).")


def bloco_do_sumido(nome, link_post, novo):
    """O pedaço do aviso de um post que perdeu o anúncio, com o mesmo produto em outra loja quando achado."""
    linhas = [f"Produto: {nome or 'sem o nome guardado'}"]
    if link_post:
        linhas.append(f"Post: {link_post}")
    if novo:
        linhas.append(f"O mesmo produto em outra loja (pelo nome do anúncio, nota 4,5 e 100 vendidos ou mais): "
                      f"{novo['nome']}\n{novo['link']}")
    else:
        linhas.append("Não achei o mesmo produto em outra loja com nota 4,5 e 100 vendidos ou mais.")
    return "\n".join(linhas)


def avisos_dos_sumidos(novos):
    """Os avisos ao Rafael dos sumidos do dia ([(nome, link_post, novo)]), juntos, até TAMANHO_DO_AVISO letras cada."""
    avisos, atual = [], CABECALHO_DO_AVISO
    for nome, link_post, novo in novos:
        bloco = bloco_do_sumido(nome, link_post, novo)
        if atual != CABECALHO_DO_AVISO and len(atual) + 2 + len(bloco) > TAMANHO_DO_AVISO:
            avisos.append(atual)
            atual = CABECALHO_DO_AVISO
        atual += "\n\n" + bloco
    if atual != CABECALHO_DO_AVISO:
        avisos.append(atual)
    return avisos


def anotar_o_erro(erro):
    """A conferência do dia que deu erro, no registro, só com o tipo do erro."""
    registro_processos.registrar(REGISTRO, PROCESSO_DA_CONFERENCIA, f"erro ({type(erro).__name__})", ok=False)


def conferir(agora=None, avisar=None):
    """
    A conferência do dia: os produtos do vídeo dos posts dos últimos DIAS_CONFERIDOS dias pela API; cada sumido novo
    ganha a procura do mesmo produto em outra loja e o aviso ao Rafael, e fica guardado. Devolve quantos sumidos novos.
    """
    if avisar is None:
        import robo_shopee_video as robo
        avisar = robo.avisar
    momento = _momento(agora)
    guardado = db.ler_config(CHAVE_DAS_REPOSICOES, {}) or {}
    sumidos = dict(guardado.get("sumidos") or {})
    posts = posts_para_conferir(agora)
    conferidos, falhas, novos = 0, 0, []
    for post in posts:
        for item, nome in post["itens"]:
            if item in sumidos:
                continue
            sumiu = anuncio_sumiu(item)
            time.sleep(PAUSA_ENTRE_CONSULTAS)
            if sumiu is None:
                falhas += 1
                continue
            conferidos += 1
            if sumiu:
                novo = mesmo_produto_em_outra_loja(nome, item)
                sumidos[item] = {"post": post["post"], "visto_em": momento, "nome": nome, "novo": novo}
                novos.append((nome, post["link_post"], novo))

    limite = (agora_br(agora) - timedelta(days=DIAS_NA_MEMORIA)).strftime("%Y-%m-%d %H:%M:%S")

    def guardar(dados):
        juntos = {**(dados.get("sumidos") or {}), **sumidos}
        dados["sumidos"] = {item: sumido for item, sumido in juntos.items() if (sumido.get("visto_em") or "") >= limite}
        dados["conferido_em"] = momento

    with db.conexao() as conexao:
        conexao.execute("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    db.atualizar_config(CHAVE_DAS_REPOSICOES, guardar)
    for aviso in avisos_dos_sumidos(novos):
        avisar(aviso)
    achados = sum(1 for _, _, novo in novos if novo)
    registro_processos.registrar(REGISTRO, PROCESSO_DA_CONFERENCIA,
                                 "com post sem o anúncio" if novos else "todos os anúncios no ar",
                                 f"{len(posts)} post(s), {conferidos} anúncio(s) conferido(s), {falhas} sem resposta da "
                                 f"API; {len(novos)} sem o anúncio, {achados} com o mesmo produto em outra loja",
                                 ok=True, agora=agora)
    return len(novos)
