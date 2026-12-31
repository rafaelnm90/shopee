"""
O aviso de preço do Buscador da Central de Achadinhos: embaixo de cada resposta dele (as três opções da busca ou o produto do
link colado) vai o botão Me avise se baixar 🔔. Quem toca entra na lista daqueles produtos por DIAS_DO_AVISO dias; o bot_mestre
confere o preço deles pela API de afiliado (conferir) e, quando um baixa de verdade, responde no tópico marcando a pessoa, com o
preço do dia da busca, o de agora e o link. Sem queda, nenhuma mensagem; e cada pessoa tem no máximo AVISOS_POR_PESSOA pedidos.
Quem já comprou sai da lista pelo Já comprei, pode parar 🔕, embaixo do aviso; quem saiu do grupo também sai dela.

Quem usa: o bot_mestre, na resposta do Buscador (guardar_resposta e teclado), na trava dos grupos (via_verde) e no agendador
(conferir). No banco, as tabelas respostas_do_buscador (os produtos de cada resposta, para o toque no botão saber de quais são) e
avisos_de_preco (quem pediu, de quais produtos e até quando). O nome de quem pediu fica só ali e sai com o pedido; no registro, só
contagens.
Decisão do Claude pela P449 1 (25/12/2026), da aula 352 do curso 25: DECISOES.md, Buscador de produtos.
"""
import html
import json
import logging
from datetime import datetime, timedelta

from aiogram import F, Router
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, ReplyParameters

import api_shopee
import db
import etiquetas_dos_links
import precos_vistos
import registro_processos
import rotinas
from fuso import fuso_horario
from utils import mencao_do_usuario

logger = logging.getLogger("Avisos_de_Preco")
router = Router()

BOTAO, CLIQUE = "Me avise se baixar 🔔", "aviso_de_preco"
BOTAO_DA_OFERTA, BOTAO_DE_PARAR, PARAR = "Ver a oferta 🛒", "Já comprei, pode parar 🔕", "aviso_de_preco_parar:"
DIAS_DO_AVISO, AVISOS_POR_PESSOA = 30, 5
DIAS_DA_RESPOSTA = 5                    # o Autoexcluir do grupo apaga cada mensagem com 4 dias: o botão some com ela
# Uns centavos não são queda: o preço de agora tem de estar pelo menos 5% e R$ 1 abaixo do que a pessoa viu.
QUEDA_MINIMA, REAIS_MINIMOS = 0.05, 1.0
PEDIDO = "aviso de preço: pedido"
AVISO = "aviso de preço: conferência"
NA_LISTA, JA_ESTAVA, LISTA_CHEIA, SEM_A_RESPOSTA = "na lista", "já estava na lista", "lista cheia", "resposta antiga"
PAROU, DE_OUTRA_PESSOA = "pediu para parar", "toque de outra pessoa"
RESPOSTAS = {
    NA_LISTA: f"Combinado! 🔔 Confiro o preço todo dia e te marco aqui se um deles baixar. Vale por {DIAS_DO_AVISO} dias.",
    JA_ESTAVA: "Você já está na lista desse pedido. Se baixar, eu te marco aqui 🔔",
    LISTA_CHEIA: f"Você já tem {AVISOS_POR_PESSOA} avisos ligados, o máximo. O mais antigo acaba sozinho em até {DIAS_DO_AVISO} dias.",
    SEM_A_RESPOSTA: "Essa resposta é antiga. Peça o produto de novo aqui no tópico e toque no botão da resposta nova.",
    PAROU: "Pronto, não aviso mais desse pedido 🔕",
    DE_OUTRA_PESSOA: "Esse aviso é de outra pessoa. Escreva o produto que você quer aqui no tópico e peça o seu 🔔"}


def _agora(agora=None):
    return agora or datetime.now(fuso_horario)


def _texto(quando):
    return quando.strftime("%Y-%m-%d %H:%M:%S")


def _criar_tabelas(con):
    con.execute("CREATE TABLE IF NOT EXISTS respostas_do_buscador (mensagem INTEGER PRIMARY KEY, itens TEXT, em TEXT)")
    con.execute("CREATE TABLE IF NOT EXISTS avisos_de_preco (id INTEGER PRIMARY KEY AUTOINCREMENT, pessoa INTEGER, mencao TEXT, "
                "mensagem INTEGER, itens TEXT, em TEXT, ate TEXT, avisado TEXT)")


def teclado():
    """O botão de baixo da resposta do Buscador."""
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=BOTAO, callback_data=CLIQUE)]])


def itens_das(ofertas):
    """
    [{"item", "nome", "preco"}] das ofertas (os nodes da API) cujo preço dá para acompanhar: fica de fora a sem o id ou sem preço e
    a que só é barata por causa de um acessório (precos_vistos.preco_de_acessorio).
    """
    itens = {}
    for oferta in ofertas or ():
        preco = precos_vistos.preco_de_entrada(oferta)
        if oferta.get("itemId") and preco and not precos_vistos.preco_de_acessorio(oferta):
            itens[str(oferta["itemId"])] = {"item": str(oferta["itemId"]), "nome": str(oferta.get("productName") or "Produto")[:120],
                                            "preco": preco}
    return list(itens.values())


def guardar_resposta(mensagem, itens, agora=None):
    """Os produtos da resposta do Buscador, pelo id da mensagem dela. Sem o banco, a resposta vai do mesmo jeito, só sem o botão."""
    if not itens:
        return False
    agora = _agora(agora)
    try:
        with db.conexao() as con:
            _criar_tabelas(con)
            con.execute("INSERT OR REPLACE INTO respostas_do_buscador (mensagem, itens, em) VALUES (?, ?, ?)",
                        (mensagem, json.dumps(itens, ensure_ascii=False), _texto(agora)))
            con.execute("DELETE FROM respostas_do_buscador WHERE em < ?", (_texto(agora - timedelta(days=DIAS_DA_RESPOSTA)),))
        return True
    except Exception as e:
        logger.warning(f"⚠️ [Aviso de preço] A resposta não foi guardada: {type(e).__name__}")
        return False


def pedir(pessoa, mencao, mensagem, agora=None):
    """Põe a pessoa na lista dos produtos daquela resposta. O resultado fixo (uma das RESPOSTAS)."""
    agora = _agora(agora)
    with db.conexao() as con:
        _criar_tabelas(con)
        achada = con.execute("SELECT itens, em FROM respostas_do_buscador WHERE mensagem = ?", (mensagem,)).fetchone()
        ligados = [linha[0] for linha in con.execute("SELECT mensagem FROM avisos_de_preco WHERE pessoa = ? AND ate >= ?",
                                                     (pessoa, _texto(agora)))]
        if mensagem in ligados:
            return JA_ESTAVA
        if not achada:
            return SEM_A_RESPOSTA
        if len(ligados) >= AVISOS_POR_PESSOA:
            return LISTA_CHEIA
        # "em" é o dia da busca, o dos preços guardados; o prazo conta do toque.
        con.execute("INSERT INTO avisos_de_preco (pessoa, mencao, mensagem, itens, em, ate) VALUES (?, ?, ?, ?, ?, ?)",
                    (pessoa, mencao, mensagem, achada[0], achada[1], _texto(agora + timedelta(days=DIAS_DO_AVISO))))
    return NA_LISTA


def parar(pessoa, pedido):
    """Tira o pedido da lista, só para quem o fez. O resultado fixo (uma das RESPOSTAS)."""
    with db.conexao() as con:
        _criar_tabelas(con)
        dono = con.execute("SELECT pessoa FROM avisos_de_preco WHERE id = ?", (pedido,)).fetchone()
        if dono and dono[0] != pessoa:
            return DE_OUTRA_PESSOA
        con.execute("DELETE FROM avisos_de_preco WHERE id = ?", (pedido,))
    return PAROU


def via_verde(evento, clique, grupo):
    """A trava do bot_mestre deixa passar, no grupo do Buscador, o toque de qualquer pessoa nos botões do aviso de preço."""
    chat, dado = getattr(getattr(evento, "message", None), "chat", None), getattr(evento, "data", None) or ""
    return bool(clique) and (dado == CLIQUE or dado.startswith(PARAR)) and getattr(chat, "id", None) == grupo


@router.callback_query(F.data == CLIQUE)
async def tocou(callback):
    """O toque no Me avise se baixar 🔔: a pessoa entra na lista e lê a resposta numa janelinha que só ela vê."""
    try:
        resultado = pedir(callback.from_user.id, mencao_do_usuario(callback.from_user), callback.message.message_id)
    except Exception as e:
        logger.error(f"❌ [Aviso de preço] O pedido não foi guardado: {type(e).__name__}")
        registro_processos.registrar("bot_mestre", PEDIDO, "não foi guardado", type(e).__name__, ok=False)
        await callback.answer("Não consegui guardar agora. Tente de novo daqui a pouco.", show_alert=True)
        return
    registro_processos.registrar("bot_mestre", PEDIDO, resultado, ok=resultado == NA_LISTA or None)
    await callback.answer(RESPOSTAS[resultado], show_alert=True)


@router.callback_query(F.data.startswith(PARAR))
async def tocou_em_parar(callback):
    """O Já comprei, pode parar 🔕 embaixo do aviso: quem pediu sai da lista, e o botão sai da mensagem."""
    pedido = callback.data[len(PARAR):]
    resultado = parar(callback.from_user.id, int(pedido) if pedido.isdigit() else 0)
    registro_processos.registrar("bot_mestre", PEDIDO, resultado, ok=None)
    await callback.answer(RESPOSTAS[resultado], show_alert=True)
    if resultado == PAROU:
        try:
            await callback.message.edit_reply_markup(reply_markup=None)
        except Exception as e:
            logger.info(f"[Aviso de preço] O botão ficou na mensagem: {type(e).__name__}")


# --- A conferência ---

def _reais(valor):
    return "R$ " + f"{valor:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")


def _a_queda(itens, ofertas):
    """
    (o item guardado, a oferta de agora) do produto que mais baixou, ou None quando nenhum baixou. Conta do preço do dia da busca
    ou, depois de um aviso, do preço já avisado ("ultimo"): só uma queda nova avisa de novo.
    """
    quedas = []
    for guardado in itens:
        oferta = ofertas.get(guardado["item"])
        agora = precos_vistos.preco_de_entrada(oferta) if oferta else None
        if not agora or precos_vistos.preco_de_acessorio(oferta):
            continue
        base = guardado.get("ultimo") or guardado["preco"]
        if base - agora >= max(REAIS_MINIMOS, base * QUEDA_MINIMA):
            quedas.append((1 - agora / base, guardado, oferta))
    maior = max(quedas, key=lambda queda: queda[0], default=None)
    return maior and maior[1:]


def texto_do_aviso(mencao, guardado, oferta, link, desde, detalhes=""):
    """A mensagem de quem pediu: o que baixou, de quanto (no dia da busca) para quanto, e o link."""
    antes, agora = guardado["preco"], precos_vistos.preco_de_entrada(oferta)
    linhas = [f"🔔 {mencao}, baixou!", "", f"📦 <a href='{link}'>{html.escape(guardado['nome'], quote=False)}</a>",
              f"De {_reais(antes)} por <b>{_reais(agora)}</b>: {round((1 - agora / antes) * 100)}% a menos do que no dia da busca, "
              f"{desde:%d/%m}."]
    return "\n".join(linhas + ([detalhes] if detalhes else []) + ["", "⏳ <i>Preço e estoque podem mudar.</i>"])


def _botoes_do_aviso(link, pedido):
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=BOTAO_DA_OFERTA, url=link)],
                                                 [InlineKeyboardButton(text=BOTAO_DE_PARAR, callback_data=f"{PARAR}{pedido}")]])


def _ligados(agora):
    with db.conexao(linhas_por_nome=True) as con:
        _criar_tabelas(con)
        con.execute("DELETE FROM avisos_de_preco WHERE ate < ?", (_texto(agora),))
        return [dict(linha, itens=json.loads(linha["itens"])) for linha in con.execute("SELECT * FROM avisos_de_preco ORDER BY id")]


async def _ofertas_de(avisos):
    """{item: a oferta de agora} de cada produto acompanhado, cada um pedido uma vez à API; o que ela não acha fica de fora."""
    ofertas = {}
    for item in {guardado["item"] for aviso in avisos for guardado in aviso["itens"]}:
        oferta = await api_shopee.oferta_do_item(item)
        if oferta:
            ofertas[item] = oferta
    return ofertas


async def _saiu_do_grupo(bot, grupo, pessoa):
    """True só quando o Telegram diz que a pessoa não está mais no grupo; sem a resposta dele, ela continua na lista."""
    try:
        return getattr(await bot.get_chat_member(grupo, pessoa), "status", None) in ("left", "kicked")
    except Exception:
        return False


def _anotar_o_aviso(avisos, aviso, item, preco, agora):
    """O preço avisado passa a ser o de comparar, também nos outros pedidos da mesma pessoa com o mesmo produto."""
    aviso["avisado"] = _texto(agora)
    with db.conexao() as con:
        for pedido in avisos:
            iguais = [guardado for guardado in pedido["itens"] if guardado["item"] == item and pedido["pessoa"] == aviso["pessoa"]]
            for guardado in iguais:
                guardado["ultimo"] = preco
            if iguais:
                con.execute("UPDATE avisos_de_preco SET itens = ?, avisado = ? WHERE id = ?",
                            (json.dumps(pedido["itens"], ensure_ascii=False), pedido["avisado"], pedido["id"]))


async def conferir(bot, grupo, detalhes_da_oferta=None, agora=None, sem_som=False):
    """
    Confere o preço de agora dos produtos de cada pedido ligado e avisa quem pediu, no máximo uma vez por dia por pedido, do que mais
    baixou. detalhes_da_oferta: a linha da nota e dos vendidos, a mesma do Buscador. Devolve quantos avisos saíram.
    """
    agora = _agora(agora)
    avisos = _ligados(agora)
    if not avisos:
        return 0
    ofertas, enviados, falhas = await _ofertas_de(avisos), 0, 0
    for aviso in avisos:
        if (aviso["avisado"] or "")[:10] == agora.strftime("%Y-%m-%d"):
            continue
        achada = _a_queda(aviso["itens"], ofertas)
        if not achada:
            continue
        guardado, oferta = achada
        if await _saiu_do_grupo(bot, grupo, aviso["pessoa"]):
            with db.conexao() as con:
                con.execute("DELETE FROM avisos_de_preco WHERE id = ?", (aviso["id"],))
            continue
        link = await api_shopee.converter_link_shopee(
            oferta.get("productLink"), [api_shopee.ETIQUETA_ACHADINHOS, etiquetas_dos_links.AVISO])
        if not link or link == oferta.get("productLink"):
            falhas += 1
            continue
        texto = texto_do_aviso(aviso["mencao"], guardado, oferta, link, datetime.strptime(aviso["em"], "%Y-%m-%d %H:%M:%S"),
                               detalhes_da_oferta(oferta) if detalhes_da_oferta else "")
        try:
            await bot.send_message(grupo, texto, parse_mode="HTML", disable_web_page_preview=True, disable_notification=sem_som,
                                   reply_parameters=ReplyParameters(message_id=aviso["mensagem"], allow_sending_without_reply=True),
                                   reply_markup=_botoes_do_aviso(link, aviso["id"]))
        except Exception as e:
            logger.warning(f"⚠️ [Aviso de preço] O aviso não saiu: {type(e).__name__}")
            falhas += 1
            continue
        enviados += 1
        _anotar_o_aviso(avisos, aviso, guardado["item"], precos_vistos.preco_de_entrada(oferta), agora)
    registro_processos.registrar("bot_mestre", AVISO, "conferido" if not falhas else "aviso que não saiu",
                                 f"{len(avisos)} pedido(s); {len(ofertas)} produto(s) com preço; {enviados} aviso(s); {falhas} falha(s)",
                                 ok=not falhas)
    return enviados


def e_hora(agora=None):
    """De manhã e à noite, todo dia; e logo depois da 0h, só nas datas duplas, quando os preços da data entram."""
    agora = _agora(agora)
    return agora.hour != 0 or bool(rotinas.data_dupla(agora.date()))
