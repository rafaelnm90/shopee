"""Os vídeos dos produtos da próxima data do comércio (videos_da_epoca): a busca do dia, a vez na fila e a saída quando a data passa."""
import asyncio
import os
from datetime import datetime, timedelta
from types import SimpleNamespace as N

import pytest

import assistente_shopee_video as asv
import db
import epocas
import pack_de_videos as pack
import robo_shopee_video as robo
import videos_da_epoca as da_epoca
import videos_dos_campeoes as campeoes
from conftest import consultar, inserir, rodar

AGORA = datetime(2027, 1, 5, 4, 0, tzinfo=campeoes.fuso_horario)       # a Volta às Aulas a 27 dias, o Carnaval a 35
PACK, VIGIADO, MEU = -1001, -1002, -1005
DE_JANEIRO = ("Volta às Aulas", "Carnaval", "Verão")


@pytest.fixture(autouse=True)
def base(bm, monkeypatch):
    """Os grupos do Rafael, a API, a IA e o Telegram de mentira: cada post leva ao produto de número igual ao dele."""
    feito = N(ofertas={}, fora=set(), combinam=None, do_clima=set(), perguntas=[], usadas=set(), presos=set())

    async def sem_esperar(_s):
        return None

    async def como_veio(caminho, *_a):
        return caminho

    async def aberto(link):
        numero = link.rsplit("p", 1)[-1]
        if numero in feito.fora:
            raise ConnectionError("caiu")
        return f"https://shopee.com.br/product/8/{numero}"

    async def oferta(item):
        return feito.ofertas.get(item, _oferta(item))

    def pergunta(produtos, data, nome, chave, agora=None):
        feito.perguntas.append((nome, [p["item"] for p in produtos]))
        return {} if feito.combinam is None else {p["item"]: p["item"] in feito.combinam for p in produtos}

    def clima(produtos, agora=None):
        feito.perguntas.append(("clima", [p["item"] for p in produtos]))
        return {p["item"]: robo.A_FAVOR if p["item"] in feito.do_clima else robo.CONTRA for p in produtos}

    def miolo(video):
        with open(video["arquivo"], encoding="utf-8") as arquivo:
            return arquivo.read()

    async def nunca(*_a):
        raise AssertionError("a IA não olha o vídeo na busca da época")
    monkeypatch.setattr(da_epoca.asyncio, "sleep", sem_esperar)
    monkeypatch.setattr(campeoes, "verificar_e_otimizar_video", como_veio)
    monkeypatch.setattr(campeoes, "_e_o_produto", nunca)
    monkeypatch.setattr(campeoes.api_shopee, "link_para_converter", aberto)
    monkeypatch.setattr(campeoes.api_shopee, "oferta_do_item", oferta)
    monkeypatch.setattr(campeoes.api_shopee, "porcento_no_video", lambda _oferta: 10)
    monkeypatch.setattr(robo, "combinam_com_a_data", pergunta)
    monkeypatch.setattr(robo, "clima_dos_produtos", clima)
    monkeypatch.setattr(asv, "produtos_ja_postados", lambda agora=None: feito.presos)
    monkeypatch.setattr(asv, "_cabe_no_tempo", lambda arquivo: True)
    monkeypatch.setattr(asv, "_assinatura_do", miolo)
    monkeypatch.setattr(asv, "_video_ja_usado", lambda assinatura: assinatura in feito.usadas)
    monkeypatch.setattr(pack, "_disco_em_uso", lambda: 25)
    db.salvar_config(pack.CHAVE, {"grupo": str(PACK)})
    db.salvar_config("alvos_espiao", {"alvos": [str(VIGIADO), str(MEU)], "blacklist": []})
    inserir("CREATE TABLE IF NOT EXISTS admins_grupos (chat_id TEXT, chat_nome TEXT)")
    inserir("INSERT INTO admins_grupos (chat_id, chat_nome) VALUES (?, 'O meu canal')", str(MEU))
    return feito


def _oferta(item, preco="50", nota="4.9", vendas=500, maximo=None):
    return {"itemId": item, "productLink": f"https://shopee.com.br/product/9/{item}", "productName": f"Mochila {item}",
            "priceMin": preco, "priceMax": maximo or preco, "ratingStar": nota, "sales": vendas, "imageUrl": "https://foto"}


class _Post:
    def __init__(self, ident, texto="mochila", grupo=VIGIADO, dias=20, link=True):
        self.id, self.chat_id = ident, grupo
        self.message = self.text = self.raw_text = f"{texto} https://s.shopee.com.br/p{ident}" if link else texto
        self.chat, self.video, self.file = N(title="Achados", username=None, noforwards=False), object(), N(size=1000)
        self.entities = self.reply_markup = self.media = self.buttons = self.reply_to = None
        self.noforwards, self.date = False, AGORA - timedelta(days=dias)

    async def download_media(self, file):
        with open(file + ".mp4", "w", encoding="utf-8") as arquivo:
            arquivo.write(f"vídeo {self.id}")
        return file + ".mp4"


class _Conta:
    """A conta que procura; como o Telegram, só devolve o que é de antes da data pedida."""

    def __init__(self, *posts):
        self.posts, self.buscas = posts, []

    async def iter_messages(self, onde, search, filter, limit, offset_date, wait_time):
        # Como o Telegram: o limite conta todos os posts que a busca acha, também os que não servem.
        assert onde is None and type(filter).__name__ == "InputMessagesFilterVideo" and limit == campeoes.LIDOS_POR_BUSCA and wait_time
        self.buscas.append(search)
        for post in [post for post in self.posts if search in post.text and post.date < offset_date][:limit]:
            yield post


def _registros(processo=da_epoca.PROCESSO):
    with db.conexao() as con:
        return con.execute("SELECT resultado, detalhe FROM registro_processos WHERE processo = ? ORDER BY rowid", (processo,)).fetchall()


def test_a_busca_guarda_o_video_do_produto_da_data_com_o_link_do_anuncio(base):
    base.combinam = {"1", "3", "5"}
    base.ofertas = {"3": _oferta("3", preco="90", vendas=5000)}
    conta = _Conta(_Post(1), _Post(2), _Post(3, "estojo", PACK), _Post(4, dias=3), _Post(5, "fantasia"), _Post(6, grupo=MEU),
                   _Post(7, link=False), _Post(8, "panela"))
    assert rodar(da_epoca.do_dia(conta, AGORA))
    assert conta.buscas == [palavra for nome in DE_JANEIRO for palavra in epocas.nas_legendas(nome)]
    # O desta semana (4) o Espião já trouxe. O que mais vale na escolha entra antes.
    assert [(v["item"], v["epoca"], v["ate"], v["comissao"]) for v in campeoes.guardados()] == [
        ("3", "Volta às Aulas", "2027-01-29", 20.25), ("1", "Volta às Aulas", "2027-01-29", 7.5), ("5", "Carnaval", "2027-02-06", 7.5)]
    assert base.perguntas == [("Volta às Aulas", ["3", "1", "2"]), ("Carnaval", ["5"])]
    do_pack, do_grupo = campeoes.guardados()[:2]
    assert do_pack["link_original"].endswith("/product/9/3") and pack.so_do_rafael(f"viral:{do_pack['id']}")
    ident = f"viral:{do_grupo['id']}"
    assert ident.startswith("viral:epoca_") and campeoes.so_do_rafael(ident) and not pack.eh_do_pack(ident)
    assert not campeoes.eh_de_campeao(ident) and campeoes.ja_vendeu(ident) == 0
    assert _registros() == [
        ("feita", "Volta às Aulas: 3 posts, 3 links, 3 anúncio bom, 2 da data, 2 guardados, 2 por usar"),
        ("feita", "Carnaval: 1 posts, 1 links, 1 anúncio bom, 1 da data, 1 guardados, 1 por usar"),
        ("feita", "Verão: 0 posts, 0 links, 0 anúncio bom, 0 da data, 0 guardados, 0 por usar")]
    assert "Mochila" not in str(consultar("SELECT GROUP_CONCAT(resultado || COALESCE(detalhe, '')) FROM registro_processos"))


def test_so_entra_o_anuncio_bom_que_paga_o_minimo_e_ainda_volta(base):
    base.combinam = {str(n) for n in range(1, 10)}
    base.ofertas = {"1": _oferta("1", nota="4.2"), "2": _oferta("2", vendas=20), "3": _oferta("3", preco="9"), "4": None,
                    "5": _oferta("5", preco="20", maximo="90")}
    base.fora, base.presos, base.usadas = {"6"}, {"7"}, {"vídeo 8"}
    rodar(da_epoca._de_uma_data(_Conta(*[_Post(n) for n in range(1, 10)]), *epocas.epocas_da_busca(AGORA)[0], campeoes._liberados(), AGORA))
    assert [v["item"] for v in campeoes.guardados()] == ["9"] and base.perguntas == [("Volta às Aulas", ["8", "9"])]
    assert _registros(da_epoca.PROCESSO_DO_VIDEO) == [("já usado", "Volta às Aulas"), ("guardado", "Volta às Aulas")]


def test_o_post_ja_olhado_nao_gasta_o_link_de_novo_e_sem_a_ia_os_bons_voltam(base):
    data, nome = epocas.epocas_da_busca(AGORA)[0]
    conta = _Conta(_Post(1), _Post(2, dias=30))
    base.ofertas = {"2": None}

    def um_dia():
        return rodar(da_epoca._de_uma_data(conta, data, nome, campeoes._liberados(), AGORA))
    assert um_dia()["da data"] == 0 and not campeoes.guardados()            # a IA não respondeu
    base.combinam = {"1"}
    assert um_dia() == {"posts": 1, "links": 1, "anúncio bom": 1, "da data": 1, "guardados": 1, "por usar": 1}
    assert um_dia()["posts"] == 0


def test_a_busca_da_epoca_cortada_por_um_reinicio_volta_no_mesmo_dia(monkeypatch):
    vezes = []

    async def de_uma_data(_client, _data, nome, _liberados, _agora):
        vezes.append(nome)
        if len(vezes) == 1:
            raise asyncio.CancelledError
        return {"guardados": 0}
    monkeypatch.setattr(da_epoca, "_de_uma_data", de_uma_data)
    with pytest.raises(asyncio.CancelledError):
        rodar(da_epoca.do_dia(None, AGORA))
    assert rodar(da_epoca.do_dia(None, AGORA + timedelta(minutes=30))) and vezes == ["Volta às Aulas", *DE_JANEIRO]
    assert not rodar(da_epoca.do_dia(None, AGORA + timedelta(hours=1)))
    # O dia guardado antes de o fim ser anotado conta como feito.
    db.atualizar_config(campeoes.CHAVE, lambda dados: dados.pop("acabada_da_epoca"))
    assert not rodar(da_epoca.do_dia(None, AGORA + timedelta(hours=2))) and len(vezes) == 4


def test_o_limite_do_dia_e_o_dos_guardados(base, monkeypatch):
    base.combinam = {str(n) for n in range(40)}
    data, nome = epocas.epocas_da_busca(AGORA)[0]
    conta = _Conta(*[_Post(n, dias=10 + n) for n in range(1, 30)])
    vezes = [rodar(da_epoca._de_uma_data(conta, data, nome, campeoes._liberados(), AGORA + timedelta(hours=n))) for n in range(4)]
    assert [vez["guardados"] for vez in vezes] == [da_epoca.POR_DIA, da_epoca.POR_DIA, 0, 0]
    assert vezes[-1]["por usar"] == da_epoca.GUARDADOS and vezes[-1]["links"] == 0
    assert len({v["item"] for v in campeoes.guardados()}) == da_epoca.GUARDADOS                # um vídeo por produto


def test_a_busca_roda_uma_vez_por_dia_e_uma_data_que_cai_nao_segura_a_outra(base, monkeypatch):
    base.combinam = {"5"}

    async def dos_campeoes(_client, _agora):
        return None
    monkeypatch.setattr(campeoes, "procurar", dos_campeoes)

    class Cai(_Conta):
        async def iter_messages(self, onde, search, **resto):
            if search == "mochila":
                raise ConnectionError("caiu")
            async for post in super().iter_messages(onde, search, **resto):
                yield post
    conta = Cai(_Post(5, "fantasia"))
    assert not rodar(campeoes.olhada(conta, AGORA.replace(hour=campeoes.HORA_DA_BUSCA - 1)))
    assert rodar(campeoes.olhada(conta, AGORA)) and not rodar(campeoes.olhada(conta, AGORA + timedelta(hours=1)))
    assert [resultado for resultado, _detalhe in _registros()] == ["não terminou", "feita", "feita"]
    assert [v["epoca"] for v in campeoes.guardados()] == ["Carnaval"]


def test_longe_de_qualquer_data_a_busca_e_so_a_do_clima(base):
    # Pedido do Rafael (30/12/2026): na primavera, a sunga já vai na fila, "antes do calor".
    base.do_clima = {"1", "3"}
    novembro = datetime(2026, 11, 5, 4, 0, tzinfo=campeoes.fuso_horario)
    posts = [_Post(1, "sunga"), _Post(2, "sunga"), _Post(3, "ventilador")]
    for post in posts:
        post.date = novembro - timedelta(days=20)
    base.ofertas = {"3": _oferta("3", preco="90", vendas=5000)}
    conta = _Conta(*posts)
    assert epocas.epocas_da_busca(novembro) == [] and rodar(da_epoca.do_dia(conta, novembro))
    assert conta.buscas == epocas.nas_legendas("Primavera") and base.perguntas == [("clima", ["3", "1", "2"])]
    # O vídeo da estação vale até o fim dela, e o do clima contrário fica de fora.
    assert [(v["item"], v["epoca"], v["ate"]) for v in campeoes.guardados()] == [
        ("3", "Primavera", "2026-12-20"), ("1", "Primavera", "2026-12-20")]
    assert [v["item"] for v in campeoes.na_frente(novembro)] == ["3"]                      # um deles vai na frente da fila
    assert da_epoca.linha_do_painel(campeoes.por_usar(), novembro).startswith("🌤️ <b>O clima de agora (primavera):</b>")


def _guardado(ident, item, epoca=None, comissao=10.0, dia="2027-01-05", **campos):
    os.makedirs(campeoes.PASTA, exist_ok=True)
    caminho = os.path.join(campeoes.PASTA, f"{ident}.mp4")
    with open(caminho, "w", encoding="utf-8") as arquivo:
        arquivo.write(ident)
    video = {"id": ident, "item": item, "nome": "Mochila", "unidades": 0, "comissao": comissao, "caminho_video": caminho,
             "link_original": f"https://shopee.com.br/product/9/{item}", "marca": ident, "assinatura": ident,
             "conferencia": campeoes.CONFERENCIA, "data_captura": f"{dia} 04:00:00", **({"epoca": epoca} if epoca else {}), **campos}
    db.atualizar_config(campeoes.CHAVE, lambda dados: dados.setdefault("videos", []).append(video))


def test_os_da_data_que_a_escolha_prefere_vao_na_frente_e_os_da_outra_esperam():
    for n, (epoca, vale) in enumerate([("Volta às Aulas", 5.0), ("Volta às Aulas", 9.0), ("Volta às Aulas", 7.0), ("Carnaval", 50.0)]):
        _guardado(f"epoca_{n}", str(n), epoca, vale)
    for n in range(5):
        _guardado(f"campeao_{n}", f"1{n}", comissao=20.0 - n)
        _guardado(f"exclusiva_{n}", f"2{n}", comissao=30.0 - n, loja="Loja")
    na_fila = [v["id"] for v in campeoes.na_frente(AGORA)]
    assert na_fila == ["epoca_1", "epoca_2", "campeao_0", "campeao_1", "campeao_2", "campeao_3", "exclusiva_0", "exclusiva_1"]
    assert len(na_fila) == campeoes.NO_COMECO
    # Os irmãos dos campeões vêm antes dos produtos das lojas.
    _guardado("irmao_1", "31", comissao=12.0, irmao=304)
    assert [v["id"] for v in campeoes.na_frente(AGORA)][-2:] == ["irmao_1", "exclusiva_0"]
    # Antes de 02/01, a preferência ainda não é da Volta às Aulas; em 30/01, já é do Carnaval.
    assert "epoca_1" not in [v["id"] for v in campeoes.na_frente(datetime(2026, 12, 31, 9, 0, tzinfo=campeoes.fuso_horario))]
    assert campeoes.na_frente(datetime(2027, 1, 30, 9, 0, tzinfo=campeoes.fuso_horario))[0]["id"] == "epoca_3"
    # O campeão do dia é sempre um que já vendeu.
    ordem = [{"video": {"id": f"viral:{ident}"}} for ident in ("epoca_3", "campeao_4")]
    assert campeoes.com_o_do_dia(ordem, AGORA)[0]["video"]["id"] == "viral:campeao_4"


def test_o_video_da_epoca_sai_quando_a_preferencia_acaba():
    _guardado("epoca_1", "1", "Volta às Aulas", ate="2027-01-29")
    _guardado("epoca_2", "2", "Volta às Aulas", ate="2027-01-29")
    _guardado("campeao_1", "3")
    campeoes.faxina(datetime(2027, 1, 29, 23, 0, tzinfo=campeoes.fuso_horario))
    assert len(campeoes.guardados()) == 3
    asv.registrar("viral:epoca_2", "enviado", agora=datetime(2027, 1, 29, 12, 0), item="2")
    campeoes.faxina(datetime(2027, 1, 30, 0, 5, tzinfo=campeoes.fuso_horario))
    assert [v["id"] for v in campeoes.guardados()] == ["epoca_2", "campeao_1"]          # a edição ainda pode precisar do usado


def test_o_painel_e_o_pacote_do_claude_dizem_as_datas(base):
    assert da_epoca.linha_do_painel([], AGORA) == ""
    base.combinam = {"1"}
    rodar(da_epoca.do_dia(_Conta(_Post(1)), AGORA))
    assert da_epoca.linha_do_painel(campeoes.por_usar(), AGORA) == (
        "📅 <b>Datas que vêm aí:</b> procuro vídeos dos produtos delas todo dia: Volta às Aulas (01/02), 1 na fila, para postar de "
        "02/01 a 29/01; Carnaval (09/02), 0 na fila, para postar de 10/01 a 06/02.\n🌤️ <b>O clima de agora (verão):</b> procuro também "
        "o que ele faz vender mais, 0 na fila. Uma madrugada sim e outra não, faço também um vídeo com a foto do anúncio (Volta às "
        "Aulas ou Verão).")
    texto = "\n".join(da_epoca.para_o_claude(campeoes.por_usar()))
    assert "## A época: Volta às Aulas: 1 posts, 1 links" in texto and "- Mochila 1 | Volta às Aulas | vale 7.50 na escolha" in texto
    # Os da época não contam como campeões na Fonte dos Vídeos.
    campeoes._guardar(feita_em="2027-01-05 03:10:00")
    assert "🏆 <b>Campeões:</b> 0 vídeo(s)" in campeoes.linha_do_painel()


# --- O comercial com a foto do anúncio (comercial_da_foto) ---

def test_o_comercial_e_da_data_mais_perto_que_ainda_da_tempo_de_vender_ou_da_estacao():
    def nomes(*dia):
        return [nome for _data, nome in da_epoca.datas_do_comercial(datetime(*dia, 4, tzinfo=campeoes.fuso_horario))]
    # Em 28/12, o Ano Novo está a 4 dias, e o vídeo dele não venderia mais; a Volta às Aulas (01/02), a 35.
    assert nomes(2026, 12, 28) == nomes(2027, 1, 22) == ["Volta às Aulas", "Verão"]
    assert nomes(2027, 1, 23) == ["Carnaval", "Verão"]                  # a Volta às Aulas a 9 dias
    assert nomes(2026, 9, 1) == ["Inverno"]                             # o Dia das Crianças a 41
    assert nomes(2026, 9, 15) == ["Dia das Crianças"]                   # o inverno acaba em 6 dias


def _buscas(monkeypatch, por_palavra):
    """A busca de ofertas da API de mentira. Devolve as palavras pedidas."""
    pedidas = []

    async def buscar(palavra, limite=10):
        pedidas.append(palavra)
        return por_palavra.get(palavra, [])
    monkeypatch.setattr(da_epoca.api_shopee, "buscar_ofertas_shopee", buscar)
    return pedidas


def _para_o_comercial(*fora, ja_foram=()):
    async def todos():
        return [produto async for produto in da_epoca.para_o_comercial(da_epoca.datas_do_comercial(AGORA)[0], set(fora), ja_foram)]
    return rodar(todos())


def test_o_comercial_da_data_vai_ao_anuncio_bom_que_cabe_no_bolso_e_sem_personagem(monkeypatch):
    # 27/12/2026: das 288 ofertas de Volta às Aulas, as que mais pagavam eram kits de R$ 450 e mochilas de personagem.
    pedidas = _buscas(monkeypatch, {"mochila escolar": [
        _oferta("1", "40"), _oferta("2", "90"), _oferta("3", "459"), dict(_oferta("4", "99"), productName="Mochila de Rodinhas Minnie"),
        _oferta("5", "95", nota="4.1"), _oferta("6", "80", vendas=30), dict(_oferta("7", "70"), imageUrl=""), _oferta("8", "85"),
        _oferta("9", "10")]})
    achados = _para_o_comercial("8")
    assert [produto["item"] for produto in achados] == ["2", "1"]          # o 8 já foi; o 9 paga menos de R$ 2 por venda
    assert achados[0] == {
        "item": "2", "nome": "Mochila 2", "link": "https://shopee.com.br/product/9/2", "imagem": "https://foto", "nota": 4.9,
        "vendas": 500, "valor": 9.0, "comissao": achados[0]["comissao"], "epoca": "Volta às Aulas", "ate": "2027-01-29",
        "busca": "mochila escolar"}
    assert achados[0]["comissao"] > achados[1]["comissao"] > 0 and pedidas == epocas.na_shopee("Volta às Aulas")


def test_a_palavra_que_mais_vale_vem_antes_e_perde_a_vez_a_cada_comercial_que_ganha(base, monkeypatch):
    palavras = epocas.na_shopee("Volta às Aulas")
    monkeypatch.setattr(da_epoca, "FOTOS_DA_PALAVRA", 4)
    monkeypatch.setattr(da_epoca, "FOTOS_DA_NOITE", 8)
    precos = {"mochila escolar": 100, "lancheira térmica": 80, "caderno inteligente": 30}
    pedidas = _buscas(monkeypatch, {palavra: [_oferta(f"{palavras.index(palavra)}{n}", str(preco - n)) for n in range(10)]
                                    for palavra, preco in precos.items()})
    achados = _para_o_comercial()
    assert [produto["busca"] for produto in achados] == ["mochila escolar"] * 4 + ["lancheira térmica"] * 4      # o limite da noite
    assert achados[0]["item"] == "00" and pedidas == palavras

    def primeira(*ja_foram):
        return _para_o_comercial(ja_foram=ja_foram)[0]["busca"]
    assert primeira("mochila escolar") == "lancheira térmica"
    assert primeira("mochila escolar", "lancheira térmica") == "mochila escolar"
    # O caderno paga menos de um terço: a vez dele vem depois de umas três de cada um dos outros.
    assert primeira(*["mochila escolar", "lancheira térmica"] * 3) == "caderno inteligente"


def test_o_que_a_busca_traz_e_nao_e_da_data_fica_de_fora_pelo_nome(base, monkeypatch):
    # 27/12/2026: a busca por "caderno inteligente" trazia um livro de receitas como o que mais valia.
    _buscas(monkeypatch, {"caderno inteligente": [dict(_oferta("1", "90"), productName="Livro de Receitas Inteligente"), _oferta("2", "40")]})
    base.combinam = {"2"}
    assert [produto["item"] for produto in _para_o_comercial()] == ["2"] and base.perguntas == [("Volta às Aulas", ["1", "2"])]
    base.combinam = None                                    # sem a resposta da IA, vão todos: a foto ainda passa por ela
    assert [produto["item"] for produto in _para_o_comercial()] == ["1", "2"]
