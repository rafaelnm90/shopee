"""
O aviso de preço do Buscador da Central de Achadinhos (avisos_de_preco): o botão embaixo da resposta, a lista de quem tocou, a
conferência do preço e a mensagem de quem pediu.
"""
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

import api_shopee
import avisos_de_preco as avisos
import db
import vendas
from conftest import rodar

AGORA = datetime(2026, 12, 26, 10, 23, tzinfo=avisos.fuso_horario)
GRUPO, MEMBRO = -100777, 4242


def _oferta(item, preco, nome="Air Fryer 4L", maximo=None, **mais):
    return {"itemId": item, "productName": nome, "priceMin": str(preco), "priceMax": str(maximo or preco), "ratingStar": "4.9",
            "sales": 1234, "productLink": f"https://shopee.com.br/product/1/{item}", **mais}


@pytest.fixture
def telegram(monkeypatch):
    """A API com os preços de agora (ofertas) e o Telegram, que guarda cada mensagem mandada."""
    estado = SimpleNamespace(ofertas={}, pedidos=[], mandadas=[], converte=True, recusa=False, fora=set())

    async def oferta_do_item(item):
        estado.pedidos.append(item)
        return estado.ofertas.get(item)

    async def converter(link, etiqueta):
        assert etiqueta == ["achadinhos", "aviso"]
        return "https://s.shopee.com.br/dele" if estado.converte else link

    class Bot:
        async def send_message(self, chat, texto, **opcoes):
            if estado.recusa:
                raise RuntimeError("Bad Request")
            estado.mandadas.append((chat, texto, opcoes))

        async def get_chat_member(self, chat, pessoa):
            if pessoa == 500:
                raise RuntimeError("Bad Request: o Telegram não respondeu")
            return SimpleNamespace(status="left" if pessoa in estado.fora else "member")
    estado.bot = Bot()
    monkeypatch.setattr(api_shopee, "oferta_do_item", oferta_do_item)
    monkeypatch.setattr(api_shopee, "converter_link_shopee", converter)
    return estado


def _pedido(mensagem=50, ofertas=(), pessoa=MEMBRO, em=None):
    """A busca de em (2 dias antes, sem ele), com o toque no botão no dia seguinte dela."""
    em = em or AGORA - timedelta(days=2)
    assert avisos.guardar_resposta(mensagem, avisos.itens_das(ofertas), em)
    return avisos.pedir(pessoa, "@maria", mensagem, em + timedelta(days=1))


def _conferir(telegram, agora=AGORA, **mais):
    return rodar(avisos.conferir(telegram.bot, GRUPO, agora=agora, **mais))


def test_quem_tocou_e_avisado_quando_um_dos_produtos_baixa(telegram):
    assert _pedido(ofertas=[_oferta(11, 200), _oferta(22, 100, "Panela elétrica <b>")]) == avisos.NA_LISTA
    telegram.ofertas = {"11": _oferta(11, 196), "22": _oferta(22, 80)}       # a 1ª caiu 2%: não é queda; a 2ª, 20%
    assert _conferir(telegram, detalhes_da_oferta=lambda oferta: "⭐ 4.9") == 1
    [(chat, texto, opcoes)] = telegram.mandadas
    assert chat == GRUPO and texto.startswith("🔔 @maria, baixou!") and "Panela elétrica &lt;b&gt;" in texto
    assert "De R$ 100,00 por <b>R$ 80,00</b>: 20% a menos do que no dia da busca, 24/12." in texto and "⭐ 4.9" in texto
    assert "https://s.shopee.com.br/dele" in texto and opcoes["reply_parameters"].message_id == 50
    # O mesmo preço não avisa de novo; uma queda nova, no dia seguinte, sim: conta do preço já avisado, e a mensagem diz o do dia da
    # busca, que é o que a pessoa viu quando pediu.
    amanha = AGORA + timedelta(days=1)
    assert _conferir(telegram, amanha) == 0
    telegram.ofertas["22"] = _oferta(22, 60)
    assert _conferir(telegram, amanha) == 1
    assert "De R$ 100,00 por <b>R$ 60,00</b>: 40% a menos do que no dia da busca, 24/12." in telegram.mandadas[-1][1]
    telegram.ofertas["22"] = _oferta(22, 40)
    assert _conferir(telegram, amanha) == 0                                   # no máximo um aviso por dia
    assert vendas.NOMES_DOS_CANAIS[vendas.canal("achadinhos-aviso")]


def test_sem_queda_de_verdade_ninguem_e_marcado(telegram):
    _pedido(ofertas=[_oferta(11, 12), _oferta(22, 100)])
    telegram.ofertas = {"11": _oferta(11, 11.2), "22": _oferta(22, 20, maximo=100)}    # 80 centavos; e o preço de um acessório
    assert _conferir(telegram) == 0
    telegram.ofertas = {}                                                      # a API não achou nenhum
    assert _conferir(telegram) == 0 and telegram.mandadas == []


def test_cada_produto_e_pedido_uma_vez_a_api(telegram):
    _pedido(50, [_oferta(11, 200)])
    _pedido(51, [_oferta(11, 200), _oferta(22, 90)], pessoa=77)
    telegram.ofertas = {"11": _oferta(11, 150)}
    assert _conferir(telegram, sem_som=True) == 2 and sorted(telegram.pedidos) == ["11", "22"]
    assert all(opcoes["disable_notification"] for _chat, _texto, opcoes in telegram.mandadas)


def test_o_mesmo_produto_em_dois_pedidos_da_pessoa_avisa_uma_vez(telegram):
    _pedido(50, [_oferta(11, 200)])
    _pedido(51, [_oferta(11, 210), _oferta(22, 90)])
    telegram.ofertas = {"11": _oferta(11, 150)}
    assert _conferir(telegram) == 1 and _conferir(telegram, AGORA + timedelta(days=1)) == 0
    telegram.ofertas["22"] = _oferta(22, 60)                                   # o outro produto do 2º pedido segue valendo
    assert _conferir(telegram, AGORA + timedelta(days=1)) == 1


def test_quem_ja_comprou_ou_saiu_do_grupo_sai_da_lista(telegram):
    _pedido(50, [_oferta(11, 200)])
    _pedido(51, [_oferta(11, 200)], pessoa=77)
    _pedido(52, [_oferta(11, 200)], pessoa=500)                                # sem a resposta do Telegram, a pessoa continua
    telegram.fora = {77}
    telegram.ofertas = {"11": _oferta(11, 150)}
    assert _conferir(telegram) == 2
    [[oferta], [parar]] = telegram.mandadas[0][2]["reply_markup"].inline_keyboard
    assert oferta.url == "https://s.shopee.com.br/dele" and parar.text == avisos.BOTAO_DE_PARAR
    assert [linha["pessoa"] for linha in avisos._ligados(AGORA)] == [MEMBRO, 500]
    # O botão só serve para quem pediu; tocado por ele, o pedido acaba e o botão sai da mensagem.
    de_outro, dele = _toque(parar.callback_data, pessoa=77), _toque(parar.callback_data)
    for toque in (de_outro, dele, _toque(avisos.PARAR + "x")):
        rodar(avisos.tocou_em_parar(toque))
    assert de_outro.respostas == [(avisos.RESPOSTAS[avisos.DE_OUTRA_PESSOA], True)] and de_outro.sem_botao == []
    assert dele.respostas == [(avisos.RESPOSTAS[avisos.PAROU], True)] and dele.sem_botao == [None]
    assert [linha["pessoa"] for linha in avisos._ligados(AGORA)] == [500]


def test_a_lista_de_cada_pessoa_tem_limite_e_acaba_sozinha(telegram):
    ofertas = [_oferta(11, 200)]
    assert [_pedido(50 + n, ofertas) for n in range(avisos.AVISOS_POR_PESSOA)] == [avisos.NA_LISTA] * avisos.AVISOS_POR_PESSOA
    assert avisos.pedir(MEMBRO, "@maria", 50, AGORA) == avisos.JA_ESTAVA
    assert _pedido(80, ofertas) == avisos.LISTA_CHEIA and _pedido(80, ofertas, pessoa=77) == avisos.NA_LISTA
    assert avisos.pedir(MEMBRO, "@maria", 999, AGORA + timedelta(days=60)) == avisos.SEM_A_RESPOSTA
    # Passado o prazo, o pedido (e o nome de quem pediu) sai do banco.
    telegram.ofertas = {"11": _oferta(11, 90)}
    assert _conferir(telegram, AGORA + timedelta(days=avisos.DIAS_DO_AVISO - 1, minutes=1)) == 0
    with db.conexao() as con:
        assert con.execute("SELECT COUNT(*) FROM avisos_de_preco").fetchone() == (0,)


def test_o_aviso_que_nao_sai_tenta_de_novo_na_conferencia_seguinte(telegram):
    _pedido(ofertas=[_oferta(11, 200)])
    telegram.ofertas = {"11": _oferta(11, 100)}
    telegram.converte = False
    assert _conferir(telegram) == 0
    telegram.converte, telegram.recusa = True, True
    assert _conferir(telegram) == 0
    telegram.recusa = False
    assert _conferir(telegram) == 1
    with db.conexao() as con:
        linhas = con.execute("SELECT resultado, detalhe FROM registro_processos WHERE processo = ? ORDER BY rowid",
                             (avisos.AVISO,)).fetchall()
    assert [resultado for resultado, _detalhe in linhas] == ["aviso que não saiu", "aviso que não saiu", "conferido"]
    assert linhas[-1][1] == "1 pedido(s); 1 produto(s) com preço; 1 aviso(s); 0 falha(s)"


def test_a_conferencia_da_0h_e_so_nas_datas_duplas():
    assert avisos.e_hora(AGORA) and avisos.e_hora(AGORA.replace(hour=20))
    assert not avisos.e_hora(AGORA.replace(hour=0))
    assert avisos.e_hora(datetime(2027, 1, 1, 0, 23, tzinfo=avisos.fuso_horario))


def _toque(dado=avisos.CLIQUE, chat=GRUPO, mensagem=50, pessoa=MEMBRO):
    respostas, sem_botao = [], []

    async def answer(texto, show_alert=False):
        respostas.append((texto, show_alert))

    async def edit_reply_markup(reply_markup):
        sem_botao.append(reply_markup)
    usuario = SimpleNamespace(id=pessoa, username=None, first_name="Maria <3")
    return SimpleNamespace(data=dado, from_user=usuario, answer=answer, respostas=respostas, sem_botao=sem_botao,
                           message=SimpleNamespace(message_id=mensagem, chat=SimpleNamespace(id=chat, type="supergroup"),
                                                   edit_reply_markup=edit_reply_markup))


def test_o_toque_de_qualquer_membro_passa_pela_trava_so_no_grupo_do_buscador(bm):
    passou = []

    async def handler(evento, dados):
        passou.append(evento)
    trava = bm.BloqueioAdminMiddleware()
    parar = avisos.PARAR + "7"
    for dado, chat in ((avisos.CLIQUE, bm.BUSCA_GRUPO_ID), (parar, bm.BUSCA_GRUPO_ID), (avisos.CLIQUE, GRUPO), (parar, GRUPO),
                       ("outro_botao", bm.BUSCA_GRUPO_ID), (None, bm.BUSCA_GRUPO_ID)):
        rodar(trava(handler, _toque(dado, chat=chat), {}))
    assert [(toque.data, toque.message.chat.id) for toque in passou] == [(avisos.CLIQUE, bm.BUSCA_GRUPO_ID), (parar, bm.BUSCA_GRUPO_ID)]


def test_o_toque_responde_so_para_quem_tocou():
    avisos.guardar_resposta(50, avisos.itens_das([_oferta(11, 200)]))
    toque = _toque()
    rodar(avisos.tocou(toque))
    rodar(avisos.tocou(toque))
    velho = _toque(mensagem=7)
    rodar(avisos.tocou(velho))
    assert toque.respostas == [(avisos.RESPOSTAS[avisos.NA_LISTA], True), (avisos.RESPOSTAS[avisos.JA_ESTAVA], True)]
    assert velho.respostas == [(avisos.RESPOSTAS[avisos.SEM_A_RESPOSTA], True)]
    assert all(len(texto) <= 200 for texto in avisos.RESPOSTAS.values())       # o limite da janelinha do Telegram
    with db.conexao() as con:
        assert con.execute("SELECT mencao FROM avisos_de_preco").fetchall() == [("<a href='tg://user?id=4242'>Maria &lt;3</a>",)]


def test_a_resposta_da_busca_leva_o_botao_com_os_tres_produtos(bm, monkeypatch, Msg):
    enviadas = []

    class DoGrupo(Msg):
        async def reply(self, texto, **opcoes):
            resposta = Msg(texto, saidas=self.saidas)
            resposta.message_id = 321

            async def edit_text(texto, **opcoes):
                enviadas.append((texto, opcoes.get("reply_markup")))
            resposta.edit_text = edit_text
            return resposta

    async def buscar(termo, **opcoes):
        return [_oferta(n, 100 + n, f"Produto {n}", priceDiscountRate=n) for n in range(1, 8)]

    async def converter(link, etiqueta):
        return "https://s.shopee.com.br/dele"
    monkeypatch.setattr(bm, "buscar_ofertas_shopee", buscar)
    monkeypatch.setattr(bm, "converter_link_shopee", converter)
    monkeypatch.setattr(bm, "agendar_painel_busca", lambda *a, **k: None)
    bm._iniciar_tabela_buscas()
    rodar(bm.buscador_produtos(DoGrupo("air fryer 4 litros", user_id=MEMBRO)))
    [(_texto, teclado)] = enviadas
    assert [botao.callback_data for linha in teclado.inline_keyboard for botao in linha] == [avisos.CLIQUE]
    with db.conexao() as con:
        [(mensagem, itens)] = con.execute("SELECT mensagem, itens FROM respostas_do_buscador").fetchall()
    assert mensagem == 321 and len(avisos.json.loads(itens)) == 3


def test_o_painel_convida_a_pedir_antes_da_data_dupla_no_mesmo_lugar(bm):
    def texto(dia, mes, ano=2026):
        return bm.texto_do_painel_busca(datetime(ano, mes, dia, 12, tzinfo=bm.fuso_horario))
    assert texto(24, 12) == bm.TEXTO_PAINEL_BUSCA                               # 8 dias antes do 1.1
    assert texto(25, 12).startswith("🛒 <b>O 1.1 está chegando.</b>") and texto(31, 12) == texto(25, 12)
    assert texto(1, 1, 2027) == bm.TEXTO_PAINEL_BUSCA                           # na data, o preço já é o dela
    assert avisos.BOTAO.removesuffix(" 🔔") in bm.TEXTO_PAINEL_BUSCA and len(texto(25, 12)) < 4096
