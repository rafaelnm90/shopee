"""Os vídeos novos dos produtos que já venderam pelos vídeos do Rafael (videos_dos_campeoes): a busca, a fila e a faxina."""
import asyncio
import os
import time
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as N

import pytest

import api_gemini
import assistente_shopee_video as asv
import comercial_da_foto
import db
import pack_de_videos as pack
import videos_da_epoca
import videos_dos_campeoes as campeoes
from conftest import consultar, inserir, rodar

AGORA = datetime(2026, 12, 23, 16, 0, tzinfo=campeoes.fuso_horario)
PACK, VIGIADO, PELO_NOME, PROIBIDO, MEU = -1001, -1002, -1003, -1004, -1005
GERAR_DE_VERDADE = api_gemini.gerar_texto_gemini          # a fixture base o troca


def _pedido(item, nome, unidades, comissao, data="2026-12-10", tipo="Shopee Video", status="COMPLETED"):
    return {"data": data, "status": status,
            "itens": [{"id": item, "nome": nome, "qtd": unidades, "comissao": comissao, "tipo": tipo}]}


@pytest.fixture(autouse=True)
def base(bm, monkeypatch):
    """As vendas de três produtos, os grupos do Rafael e a IA, a API e o Telegram de mentira."""
    feito = N(respostas={}, buscas='{"buscas": ["chinelo", "chinelo", "sandália"]}', usadas=set(), sem_anuncio=set(), ofertas=[],
              levam={}, nomes={}, presos=set(), fotos=[], sem_foto=set())

    async def sem_esperar(_s):
        return None

    async def como_veio(caminho, *_a):
        return caminho

    async def escreve(_prompt, imagens=None):
        feito.fotos.append(imagens)
        return feito.buscas

    async def oferta(item):
        feito.ofertas.append(item)
        return None if item in feito.sem_anuncio else {
            "itemId": item, "productLink": f"https://shopee.com.br/product/9/{item}", "priceMin": "100", "ratingStar": "4.9",
            "imageUrl": f"https://foto/{item}"}

    async def aberto(link):
        if link not in feito.levam:
            raise ConnectionError("caiu")
        return f"https://shopee.com.br/product/8/{feito.levam[link]}"

    async def anuncio(item):
        return {"link": "x", "nome": feito.nomes[item]} if item in feito.nomes else None

    def miolo(video):
        with open(video["arquivo"], encoding="utf-8") as arquivo:
            return arquivo.read()

    async def confere(arquivo, _campeao, foto, pelos_quadros=None):
        assert foto == b"foto"
        return feito.respostas.get(miolo({"arquivo": arquivo}), True)

    async def foto_do_anuncio(oferta):
        return None if oferta["itemId"] in feito.sem_foto else b"foto"

    async def sem_a_epoca(_client, _agora):
        return False                    # a busca dela tem os testes em test_videos_da_epoca.py

    async def sem_o_comercial(_agora):
        return False                    # ele tem os testes em test_comercial_da_foto.py
    monkeypatch.setattr(campeoes.asyncio, "sleep", sem_esperar)
    monkeypatch.setattr(campeoes, "verificar_e_otimizar_video", como_veio)
    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", escreve)
    monkeypatch.setattr(campeoes.api_shopee, "oferta_do_item", oferta)
    monkeypatch.setattr(campeoes.api_shopee, "porcento_no_video", lambda _oferta: 10)
    monkeypatch.setattr(campeoes.api_shopee, "link_para_converter", aberto)
    monkeypatch.setattr(campeoes.api_shopee, "anuncio_do_item", anuncio)
    monkeypatch.setattr(asv, "produtos_ja_postados", lambda agora=None: feito.presos)
    monkeypatch.setattr(campeoes, "_e_o_produto", confere)
    monkeypatch.setattr(campeoes, "_foto_do_anuncio", foto_do_anuncio)
    monkeypatch.setattr(videos_da_epoca, "do_dia", sem_a_epoca)
    monkeypatch.setattr(comercial_da_foto, "do_dia", sem_o_comercial)
    monkeypatch.setattr(asv, "_cabe_no_tempo", lambda arquivo: "comprido" not in miolo({"arquivo": arquivo}))
    monkeypatch.setattr(asv, "_assinatura_do", miolo)
    monkeypatch.setattr(asv, "_video_ja_usado", lambda assinatura: assinatura in feito.usadas)
    monkeypatch.setattr(pack, "_disco_em_uso", lambda: 25)
    db.salvar_config("banco_pedidos", {
        "a": _pedido("11", "Chinelo Adulto Confortável", 5, 20.0), "b": _pedido("22", "Capacete Preto", 2, 78.0),
        "c": _pedido("33", "Copo Térmico", 1, 90.0), "d": _pedido("44", "Tapete Felpudo", 9, 50.0, tipo="Social Medias"),
        "e": _pedido("55", "Mochila Azul", 4, 60.0, status="CANCELLED"), "f": _pedido("66", "Vaso", 4, 60.0, data="2026-08-01")})
    db.salvar_config(pack.CHAVE, {"grupo": str(PACK)})
    db.salvar_config("alvos_espiao", {"alvos": [str(VIGIADO), "@achados_legais", str(PROIBIDO), str(MEU)], "blacklist": [str(PROIBIDO)]})
    inserir("CREATE TABLE IF NOT EXISTS admins_grupos (chat_id TEXT, chat_nome TEXT)")
    inserir("INSERT INTO admins_grupos (chat_id, chat_nome) VALUES (?, 'O meu canal')", str(MEU))
    return feito


class _Post:
    """Um post de um grupo: o vídeo com o link da Shopee (ou sem), com o texto em que a busca do Telegram procura."""

    def __init__(self, ident, grupo=VIGIADO, texto="chinelo", link=True, horas=1, tamanho=1000, nome=None, protegido=False, miolo=None):
        self.id, self.chat_id, self.miolo = ident, grupo, miolo or f"vídeo {ident}"
        self.message = self.text = self.raw_text = f"{texto} https://s.shopee.com.br/p{ident}" if link else texto
        self.chat, self.video, self.file = N(title="Achados", username=nome, noforwards=protegido), object(), N(size=tamanho)
        self.entities = self.reply_markup = self.media = self.buttons = self.reply_to = None
        self.date = datetime.now(timezone.utc) - timedelta(hours=horas)

    async def download_media(self, file):
        if self.miolo == "quebra":
            raise ConnectionError("caiu")
        with open(file + ".mp4", "w", encoding="utf-8") as arquivo:
            arquivo.write(self.miolo)
        return file + ".mp4"


class _Conta:
    """A conta que procura; anota as buscas, para provar que ela só lê."""

    def __init__(self, *posts):
        self.posts, self.buscas = posts, []

    async def iter_messages(self, onde, search, filter, limit, wait_time):
        # Como o Telegram: o limite conta todos os posts que a busca acha, também os que não servem.
        assert type(filter).__name__ == "InputMessagesFilterVideo" and limit == campeoes.LIDOS_POR_BUSCA and wait_time
        self.buscas.append((onde, search))
        for post in [post for post in self.posts if onde in (None, post.chat_id) and search in post.text][:limit]:
            yield post


def _registros(processo=campeoes.PROCESSO_DO_VIDEO):
    with db.conexao() as con:
        return [linha[0] for linha in con.execute("SELECT resultado FROM registro_processos WHERE processo = ? ORDER BY rowid",
                                                  (processo,))]


def _guardado(ident, item="11", comissao=20.0, dia="2026-12-23", **campos):
    os.makedirs(campeoes.PASTA, exist_ok=True)
    caminho = os.path.join(campeoes.PASTA, f"{ident}.mp4")
    with open(caminho, "w", encoding="utf-8") as arquivo:
        arquivo.write(ident)
    video = {"id": ident, "item": item, "nome": "Chinelo Adulto", "unidades": 5, "comissao": comissao, "caminho_video": caminho,
             "link_original": f"https://shopee.com.br/product/9/{item}", "marca": ident, "assinatura": ident,
             "conferencia": campeoes.CONFERENCIA,
             "data_captura": f"{dia} 10:00:00", **campos}
    db.atualizar_config(campeoes.CHAVE, lambda dados: dados.setdefault("videos", []).append(video))
    return video


def test_campeao_e_o_que_vendeu_pelos_videos_dele_mais_de_uma_vez():
    assert [(c["nome"], c["unidades"], c["comissao"]) for c in campeoes.campeoes(AGORA)] == [
        ("Capacete Preto", 2, 78.0), ("Chinelo Adulto Confortável", 5, 20.0)]


def test_a_busca_guarda_o_video_do_campeao_com_o_link_do_anuncio_que_ja_vendeu(base):
    conta = _Conta(_Post(1, horas=1), _Post(2, PACK, horas=9), _Post(3, PELO_NOME, nome="Achados_Legais", horas=5),
                   _Post(4, MEU), _Post(5, PROIBIDO), _Post(6, -1009), _Post(7, link=False), _Post(8, protegido=True),
                   _Post(9, tamanho=pack.MAIOR_VIDEO + 1), _Post(10, texto="panela"))
    contas = rodar(campeoes.procurar(conta, AGORA))
    assert base.fotos == [[(b"foto", "image/jpeg")]] * 2            # a IA escreve as buscas vendo a marca na foto
    assert conta.buscas[:4] == [(PACK, "chinelo"), (None, "chinelo"), (PACK, "sandália"), (None, "sandália")]
    # O do pack antes, depois o mais novo; o capacete, que rendeu mais, é o primeiro, e o vídeo dele não fica também no chinelo.
    assert [(v["item"], v["msg_id"], v["link_original"]) for v in campeoes.guardados()] == [
        ("22", 2, "https://shopee.com.br/product/9/22"), ("22", 1, "https://shopee.com.br/product/9/22"),
        ("11", 3, "https://shopee.com.br/product/9/11")]
    assert contas == {"produtos": 2, "sem anúncio bom": 0, "sem a foto": 0, "já com vídeos": 0, "posts": 6,
                      "de outro anúncio": 0, "olhados": 5, "guardados": 3}
    assert _registros() == ["guardado", "guardado", "repetido", "repetido", "guardado"]
    assert [v["imagem"] for v in campeoes.guardados()] == ["https://foto/22", "https://foto/22", "https://foto/11"]
    do_pack, dos_grupos = campeoes.guardados()[:2]
    assert pack.so_do_rafael(f"viral:{do_pack['id']}") and not pack.eh_do_pack(dos_grupos["id"])
    assert campeoes.eh_de_campeao(f"viral:{do_pack['id']}") and campeoes.eh_de_campeao(dos_grupos["id"])
    assert campeoes.ja_vendeu(f"viral:{dos_grupos['id']}") == 2 and campeoes.ja_vendeu("viral:abc") == 0
    # O registro é lido num log público: só contagens e textos do código.
    assert not any(nome in str(consultar("SELECT GROUP_CONCAT(resultado || COALESCE(detalhe, '')) FROM registro_processos"))
                   for nome in ("Chinelo", "Capacete", "Achados", "sandália"))


def test_a_busca_passa_dos_posts_ja_olhados_e_dos_canais_dele(base, monkeypatch):
    # 01/01/2027: os 60 mais novos de cada busca já tinham sido olhados ou eram dos canais do Rafael, e nenhum campeão tinha post novo.
    monkeypatch.setattr(campeoes, "RESULTADOS", 2)
    monkeypatch.setattr(campeoes, "LIDOS_POR_BUSCA", 8)
    ja_olhados, dos_canais_dele = [_Post(n, horas=n) for n in (1, 2)], [_Post(n, MEU, horas=n) for n in (3, 4)]
    mais_velhos = [_Post(n, horas=n) for n in range(5, 10)]
    db.atualizar_config(campeoes.CHAVE, lambda dados: dados.update(vistos=[campeoes._marca_do_post(post, "11") for post in ja_olhados]))
    conta, liberados = _Conta(*ja_olhados, *dos_canais_dele, *mais_velhos), campeoes._liberados()

    def achados():
        vale_a_pena, de_outro = rodar(campeoes._posts(conta, {"id": "11", "nome": "Chinelo"}, b"foto", liberados))
        campeoes._ja_vistos(vale_a_pena, {"id": "11"})
        return [post.id for post in vale_a_pena + de_outro]
    assert achados() == [5, 6]                          # os RESULTADOS que servem, do mais novo ao mais velho
    assert achados() == [7, 8] and achados() == []      # na noite seguinte, os de antes; e a leitura para no LIDOS_POR_BUSCA


def test_o_repetido_nunca_ganha_o_nome_do_video_guardado(base, monkeypatch):
    # O número do nome é sorteado: o repetido, baixado no mesmo segundo com o mesmo número, saía do disco levando o guardado junto.
    sorteados = iter([1111, 1111, 1111, 2222, 1111, 3333])
    monkeypatch.setattr(campeoes.random, "randint", lambda _de, _ate: next(sorteados))
    monkeypatch.setattr(campeoes.time, "time", lambda: 1798414545.0)
    chinelo = {"id": "11", "nome": "Chinelo", "unidades": 5, "comissao": 20.0, "pedido": True}
    oferta = {"productLink": "https://shopee.com.br/product/9/11", "imageUrl": "https://foto/11"}
    assert rodar(campeoes._olhar(_Post(1), chinelo, oferta, b"foto", AGORA)) == campeoes.GUARDADO
    assert rodar(campeoes._olhar(_Post(1), chinelo, oferta, b"foto", AGORA)) == campeoes.REPETIDO
    assert rodar(campeoes._olhar(_Post(2), chinelo, oferta, b"foto", AGORA)) == campeoes.GUARDADO
    assert [video["id"].rsplit("_", 1)[1] for video in campeoes.guardados()] == ["1111", "3333"]


def test_o_post_que_leva_ao_mesmo_anuncio_e_olhado_antes(base, monkeypatch):
    base.levam = {"https://s.shopee.com.br/p5": "22", "https://s.shopee.com.br/p6": "11"}
    conta = _Conta(*[_Post(n, horas=n) for n in range(1, 7)], _Post(9, PACK, horas=50))
    def posts(item, *da_conta):
        campeao = {"id": item, "nome": "Chinelo"}
        olhar, de_outro = rodar(campeoes._posts(_Conta(*da_conta) if da_conta else conta, campeao, b"foto", campeoes._liberados()))
        assert de_outro == []           # sem o nome do anúncio, nenhum fica de fora
        return [p.id for p in olhar]
    assert posts("22") == [5, 9, 1, 2, 3, 4, 6]
    monkeypatch.setattr(campeoes, "LINKS_ABERTOS", 3)
    assert posts("11") == [9, 1, 2, 3, 4, 5, 6]
    # Os da busca mais certa, a da marca, vêm antes dos da busca geral, mesmo mais velhos e fora do pack.
    base.buscas = '{"buscas": ["chinelo cartago", "chinelo"]}'
    assert posts("33", _Post(1, horas=1), _Post(2, PACK, horas=2), _Post(3, texto="chinelo cartago", horas=90)) == [3, 2, 1]


CAPACETE = "Capacete Fw3 GT2 C/Narigueira Alta + Viseira Fumê ou Ebf Dragon"
CHINELO = "Chinelo Adulto Masculino Confortável Leve e Antiderrapante"


@pytest.mark.parametrize("nome, outro, serve", [
    (CAPACETE, "Capacete FW3 GT2 Fosco Viseira Fumê com Narigueira", True), (CAPACETE, "CAPACETE EBF DRAGON VISEIRA FUME", True),
    (CAPACETE, "Capacete Moto Aberto Liberty Viseira Cristal", False), (CAPACETE, "Capacete Bike Adulto", False),
    (CHINELO, "Chinelo Masculino Confortavel Antiderrapante", True), (CHINELO, "Chinelo Feminino Slide Nuvem", False),
    ("Kit Teclado e Mouse Gamer RGB Semi Mecânico 98 Teclas", "Kit Teclado Mouse Gamer Semi Mecanico 98 teclas Led", True),
    ("Kit Teclado e Mouse Gamer RGB Semi Mecânico 98 Teclas", "Mouse Sem Fio Recarregável", False),
    (CAPACETE, "", False), ("", "Chinelo", False)])
def test_o_nome_do_outro_anuncio_diz_se_pode_ser_o_mesmo_produto(nome, outro, serve):
    # A palavra do tipo do produto quase todos os achados têm: ela não conta.
    tipo = frozenset({"capacete", "chinelo"})
    assert (campeoes._parecido(nome, outro, tipo) >= campeoes.PARECIDO) is serve


def test_a_ia_olha_antes_o_video_de_anuncio_parecido_e_nao_olha_o_de_outro_produto(base, monkeypatch):
    # 23 e 24/12/2026: só pela ordem da busca, a IA olhou 32 vídeos, quase todos de outra marca, e um só era do campeão.
    monkeypatch.setattr(campeoes, "OLHADOS_POR_CAMPEAO", 4)
    db.salvar_config("banco_pedidos", {"b": _pedido("22", CAPACETE, 2, 78.0)})
    base.buscas = '{"buscas": ["capacete"]}'
    base.levam = {f"https://s.shopee.com.br/p{n}": str(100 + n) for n in range(1, 7)} | {"https://s.shopee.com.br/p9": "22"}
    base.nomes = {"101": "Capacete Moto Aberto Liberty Viseira", "102": "Capacete Bike Adulto", "103": "Capacete Moto San Marino",
                  "104": "CAPACETE EBF DRAGON VISEIRA FUME", "105": "Capacete FW3 GT2 Viseira Fumê Narigueira Dragon"}
    base.respostas = {f"vídeo {n}": False for n in range(20)}
    # O 6 leva a um produto que a API não acha; o 7, a um vídeo.
    conta = _Conta(*[_Post(n, texto="capacete", horas=n) for n in range(1, 8)], _Post(9, texto="capacete", horas=99))
    campeao = campeoes.campeoes(AGORA)[0]
    olhar, de_outro = rodar(campeoes._posts(conta, campeao, b"foto", campeoes._liberados()))
    assert [p.id for p in olhar] == [9, 5, 4, 6, 7] and [p.id for p in de_outro] == [1, 2, 3]
    contas = rodar(campeoes.procurar(conta, AGORA))
    assert contas["posts"] == 8 and contas["de outro anúncio"] == 3 and contas["olhados"] == campeoes.OLHADOS_POR_CAMPEAO
    # Na vez seguinte, os de outro produto não gastam nem o link, e os mais velhos têm a vez.
    olhar, de_outro = rodar(campeoes._posts(conta, campeao, b"foto", campeoes._liberados()))
    assert [p.id for p in olhar] == [7] and not de_outro


def test_o_campeao_sem_a_foto_do_anuncio_nao_e_procurado(base):
    base.sem_foto = {"22"}
    conta = _Conta(_Post(1))
    contas = rodar(campeoes.procurar(conta, AGORA))
    assert contas["sem a foto"] == 1 and contas["produtos"] == 1 and {v["item"] for v in campeoes.guardados()} == {"11"}


def test_so_fica_o_video_do_produto_e_o_que_a_ia_nao_respondeu_volta(base):
    base.respostas = {"vídeo 1": False, "vídeo 2": None, "vídeo 3": None}
    base.usadas = {"vídeo 4"}
    base.sem_anuncio = {"22"}
    conta = _Conta(_Post(1, horas=2), _Post(2, horas=3), _Post(3, horas=4), _Post(4, horas=5), _Post(5, horas=6, miolo="comprido"),
                   _Post(6, horas=7, miolo="quebra"), _Post(7, horas=8))
    contas = rodar(campeoes.procurar(conta, AGORA))
    # Dois seguidos sem resposta param a busca; o que veio junto e nem chegou à IA (já usado) não recomeça a conta.
    assert contas["sem anúncio bom"] == 1 and _registros() == ["outro produto no vídeo"] + ["sem resposta da IA"] * 2 + ["já usado"]
    assert not campeoes.guardados() and os.listdir(campeoes.PASTA) == []        # nada sobra no disco
    base.respostas = {}
    rodar(campeoes.procurar(conta, AGORA + timedelta(days=1)))
    # O de outro produto e o já usado não são olhados de novo.
    assert _registros()[4:] == ["guardado"] * 2 + ["fora do tempo da Shopee Vídeo", "não baixou"]
    db.atualizar_config(campeoes.CHAVE, lambda dados: dados.update(videos=[]))
    rodar(campeoes.procurar(conta, AGORA + timedelta(days=2)))
    assert _registros()[8:] == ["não baixou", "guardado"]


def test_o_campeao_com_videos_por_usar_nao_e_procurado_e_o_dia_tem_limite(base, monkeypatch):
    for numero in range(campeoes.GUARDADOS_POR_CAMPEAO):
        _guardado(f"campeao_{numero}", "22")
    conta = _Conta(*[_Post(n, horas=n) for n in range(1, 9)])
    assert rodar(campeoes.procurar(conta, AGORA))["já com vídeos"] == 1 and base.ofertas == ["11"]
    assert len(campeoes.guardados()) == campeoes.GUARDADOS_POR_CAMPEAO + campeoes.POR_CAMPEAO_NO_DIA
    monkeypatch.setattr(campeoes, "POR_DIA", 1)
    db.atualizar_config(campeoes.CHAVE, lambda dados: dados.update(videos=[], vistos=[]))
    assert rodar(campeoes.procurar(conta, AGORA))["guardados"] == 1


def test_a_busca_do_dia_reveza_entre_os_campeoes(base, monkeypatch):
    # 23/12, 16h31: os 16 vídeos que a IA olha no dia acabaram nos 4 campeões que mais renderam, e os outros 6, um deles
    # com 89 unidades vendidas, não tiveram a vez.
    db.salvar_config("banco_pedidos", {str(n): _pedido(str(n), f"Produto {n}", 3, 100.0 - n) for n in range(10, 16)})
    monkeypatch.setattr(campeoes, "OLHADOS_POR_DIA", 2)
    monkeypatch.setattr(campeoes, "OLHADOS_POR_CAMPEAO", 1)

    def um_dia(dia):
        base.ofertas.clear()
        conta = _Conta(*[_Post(100 * dia + n) for n in range(3)])
        base.respostas.update({f"vídeo {100 * dia + n}": False for n in range(3)})
        rodar(campeoes.procurar(conta, AGORA + timedelta(days=dia)))
        return list(base.ofertas)

    assert [um_dia(dia) for dia in range(4)] == [["10", "11"], ["12", "13"], ["14", "15"], ["10", "11"]]
    # O que não tem o anúncio bom não gasta a IA, e a vez dele também passa; o que sai dos campeões sai da lista.
    base.sem_anuncio.add("12")
    assert um_dia(4) == ["12", "13", "14"]
    db.salvar_config("banco_pedidos", {"15": _pedido("15", "Produto 15", 3, 80.0)})
    um_dia(5)
    assert list(campeoes.ler()["procurados"]) == ["15"]


@pytest.mark.parametrize("resposta", ["", "não sei", '{"buscas": "chinelo"}', '{"buscas": [""]}'])
def test_sem_a_ia_a_busca_e_a_primeira_palavra_do_nome_e_a_escrita_vale_para_sempre(base, resposta):
    campeao = {"id": "11", "nome": "2 Chinelos Adulto"}
    base.buscas = resposta
    assert rodar(campeoes._buscas(campeao, b"foto")) == ["Chinelos"]
    base.buscas = '{"buscas": ["chinelo  nuvem", "chinelo nuvem", "chinelo"]}'
    assert rodar(campeoes._buscas(campeao, b"foto")) == ["chinelo nuvem", "chinelo"]
    base.buscas = '{"buscas": ["outra"]}'
    assert rodar(campeoes._buscas(campeao, b"foto")) == ["chinelo nuvem", "chinelo"]


def test_o_produto_que_parece_replica_nao_e_procurado(base, monkeypatch):
    """O logo que a IA lê na foto e o nome do anúncio não diz: o irmão, o exclusivo e o da época saem de vez; o campeão espera o Rafael."""
    import replicas
    base.buscas, tipos = '{"buscas": ["chinelo"], "marca": "Marca Famosa"}', {}

    async def quem_vende(item):
        return {"itemId": item, "shopType": tipos.get(item, [])}
    monkeypatch.setattr(campeoes.api_shopee, "quem_vende", quem_vende)
    campeao, irmao = {"id": "11", "nome": "Chinelo Adulto Leve"}, {"id": "12", "nome": "Chinelo Slide", "irmao": 300}
    assert rodar(campeoes._buscas(campeao, b"foto")) == [] == rodar(campeoes._buscas(irmao, b"foto"))
    assert replicas.fora().keys() == {"12"}
    # O da loja oficial, o que diz a marca e o que o Rafael pediu pelo link seguem.
    tipos["13"] = [replicas.LOJA_OFICIAL]
    assert rodar(campeoes._buscas({"id": "13", "nome": "Chinelo", "loja": "x"}, b"foto")) == ["chinelo"]
    assert rodar(campeoes._buscas({"id": "14", "nome": "Chinelo Famosa Leve", "loja": "x"}, b"foto")) == ["chinelo"]
    assert rodar(campeoes._buscas({"id": "15", "nome": "Chinelo", "pedido": True}, b"foto")) == ["chinelo"]


def test_o_campeao_fora_de_vez_sai_da_lista_e_da_fila(base, tmp_path):
    import replicas
    arquivo = tmp_path / "v.mp4"
    arquivo.write_text("v", encoding="utf-8")
    ids = [campeao["id"] for campeao in campeoes.campeoes(AGORA)]
    db.salvar_config(campeoes.CHAVE, {"videos": [{"id": f"campeao_{item}", "item": item, "caminho_video": str(arquivo),
                                                  "conferencia": campeoes.CONFERENCIA} for item in ids[:2]]})
    assert len(ids) >= 2 and [video["item"] for video in campeoes.guardados()] == ids[:2]
    replicas.tirar([ids[0]])
    assert [campeao["id"] for campeao in campeoes.campeoes(AGORA)] == ids[1:]
    assert [video["item"] for video in campeoes.guardados()] == ids[1:2]
    assert replicas.devolver([ids[0], "outro"]) == 1 and campeoes.campeoes(AGORA)[0]["id"] == ids[0]


def test_um_de_cada_campeao_vai_na_frente_da_fila_do_assistente(base, monkeypatch):
    monkeypatch.setattr(campeoes, "NA_FRENTE", 2)
    _guardado("campeao_1", "11", 20.0, "2026-12-20")
    _guardado("campeao_2", "11", 20.0, "2026-12-21")
    _guardado("campeao_3", "22", 78.0, "2026-12-01")
    _guardado("campeao_4", "77", 5.0)
    assert [v["id"] for v in campeoes.na_frente(AGORA)] == ["campeao_3", "campeao_2"]
    asv.registrar("viral:campeao_2", "enviado", agora=AGORA - timedelta(days=1), item="11")
    assert [v["id"] for v in campeoes.na_frente(AGORA)] == ["campeao_3", "campeao_4"]
    # Dois dias depois do último, o outro vídeo do mesmo produto entra; o usado, nunca mais.
    assert [v["id"] for v in campeoes.na_frente(AGORA + timedelta(days=2))] == ["campeao_3", "campeao_1"]
    asv.registrar("viral:campeao_3", "enviado", agora=AGORA - timedelta(days=9), item="22", amigo="5")
    assert "campeao_3" not in [v["id"] for v in campeoes.na_frente(AGORA)]
    # O produto que ainda não volta espera, sem gastar o vídeo.
    base.presos = {"77"}
    assert campeoes.na_frente(AGORA) == []


def test_com_os_pontos_da_suspensao_o_campeao_espera_eles_zerarem(monkeypatch):
    # 24/12/2026: com 8 pontos, o vídeo novo aparece para menos da metade das pessoas de antes, e eles zeram em 01/01.
    monkeypatch.setattr(campeoes, "LOJAS_NA_FRENTE", 1)
    _guardado("campeao_1", "11", 20.0)
    _guardado("exclusiva_1", "71", 32.66, loja="Loja do Tênis")
    fim_do_ano = datetime(2026, 12, 24, 19, 0, tzinfo=campeoes.fuso_horario)
    assert [v["id"] for v in campeoes.na_frente(fim_do_ano)] == ["campeao_1", "exclusiva_1"]
    db.salvar_config(campeoes.apelacoes.CHAVE_DA_SAUDE, {"saude_pontos": 8, "saude_lida_em": "2026-12-24 08:00:00"})
    assert [v["id"] for v in campeoes.na_frente(fim_do_ano)] == ["exclusiva_1"]
    # Longe do dia em que zeram, ele não espera; no dia 1º, volta sozinho, sem outra leitura da Saúde.
    assert [v["id"] for v in campeoes.na_frente(fim_do_ano - timedelta(days=10))] == ["campeao_1", "exclusiva_1"]
    assert "campeao_1" in [v["id"] for v in campeoes.na_frente(datetime(2027, 1, 1, 0, 5, tzinfo=campeoes.fuso_horario))]


def test_o_amigo_nao_recebe_o_video_do_campeao(tmp_path):
    novo = tmp_path / "temp_clone_1.mp4"
    novo.write_bytes(b"x")
    db.salvar_config("fila_clonagem", {"fila": [{"id": "1", "caminho_video": str(novo), "link_original": "https://s.shopee.com.br/a",
                                                 "data_captura": "2026-12-23 15:00:00", "chat_origem": "-1002"}]})
    _guardado("campeao_1", dia="2026-12-01")
    assert [c[0] for c in asv._candidatos("viral")] == ["viral:campeao_1", "viral:1"]
    assert [v["id"] for v in asv._proximos_videos("viral")] == ["viral:campeao_1", "viral:1"]
    assert [v["id"] for v in asv._proximos_videos("viral", para_outro=True)] == ["viral:1"]


def test_um_erro_nos_campeoes_nao_segura_a_fila(tmp_path, monkeypatch):
    novo = tmp_path / "temp_clone_1.mp4"
    novo.write_bytes(b"x")
    db.salvar_config("fila_clonagem", {"fila": [{"id": "1", "caminho_video": str(novo), "link_original": "https://s.shopee.com.br/a",
                                                 "data_captura": "2026-12-23 15:00:00", "chat_origem": "-1002"}]})
    _guardado("campeao_1")

    def cai(_desde):
        raise RuntimeError("banco")
    monkeypatch.setattr(asv, "itens_mandados", cai)
    assert [v["id"] for v in asv._proximos_videos("viral")] == ["viral:1"]


def test_a_mensagem_diz_quanto_o_campeao_ja_vendeu():
    escolha = {"entre": 5, "valor": 4.0, "vendas": 9000, "nota": 4.8, "campeao": True, "ja_vendeu": 305}
    assert "Também já vendeu 305 unidades pelos seus vídeos." in asv.linha_da_escolha(escolha)
    assert "nesta semana" in asv.linha_da_escolha(dict(escolha, ja_vendeu=0))


def _das_lojas(monkeypatch, *itens):
    """Os produtos das ofertas exclusivas da busca do dia: [(id, nome, valor por venda)]."""
    async def produtos(_agora):
        return [{"id": item, "nome": nome, "loja": "Loja do Tênis", "porcento": 16.5, "valor": valor} for item, nome, valor in itens]
    monkeypatch.setattr(campeoes.ofertas_exclusivas, "produtos_para_a_busca", produtos)


def test_os_produtos_das_ofertas_exclusivas_tem_a_vez_deles_na_busca(base, monkeypatch):
    # Pedido do Rafael de 24/12/2026: usar as ofertas exclusivas da conta dele quando houver o vídeo.
    monkeypatch.setattr(campeoes, "OLHADOS_POR_DIA", 1)
    monkeypatch.setattr(campeoes, "GUARDADOS_DAS_LOJAS", 1)
    db.atualizar_config(campeoes.CHAVE, lambda dados: dados.update(buscas={"22": ["capacete"], "71": ["tênis"]}))
    base.respostas = {"vídeo 1": False}
    # O 22 já é um campeão: não entra duas vezes.
    _das_lojas(monkeypatch, ("71", "Tênis Casual", 32.66), ("22", "Capacete Preto", 50.0))
    contas = rodar(campeoes.procurar(_Conta(_Post(1, texto="capacete"), _Post(2, PACK, texto="tênis")), AGORA))
    # Os campeões gastam os vídeos do dia deles, e os das lojas têm os deles.
    assert contas["olhados"] == 1 and contas["produtos"] == 1
    guardado = campeoes.guardados()[-1]
    assert guardado["item"] == "71" and guardado["loja"] == "Loja do Tênis" and guardado["link_original"].endswith("/71")
    ident = f"viral:{guardado['id']}"
    assert ident.startswith("viral:exclusiva_pack_") and pack.so_do_rafael(ident)
    assert campeoes.das_exclusivas(ident) and campeoes.so_do_rafael(ident) and not campeoes.eh_de_campeao(ident)
    assert campeoes.ja_vendeu(ident) == 0
    assert _registros(campeoes.PROCESSO_DAS_LOJAS) == ["feita"] and campeoes.ler()["contas_das_lojas"]["guardados"] == 1
    assert "Tênis" not in str(consultar("SELECT GROUP_CONCAT(resultado || COALESCE(detalhe, '')) FROM registro_processos"))
    # No dia seguinte, sem a API, os campeões são procurados do mesmo jeito.

    async def caiu(_agora):
        raise ConnectionError("caiu")
    monkeypatch.setattr(campeoes.ofertas_exclusivas, "produtos_para_a_busca", caiu)
    assert rodar(campeoes.procurar(_Conta(_Post(3)), AGORA + timedelta(days=1)))["olhados"] == 1
    assert _registros(campeoes.PROCESSO_DAS_LOJAS) == ["feita", "sem os produtos"]


def _irmaos(monkeypatch, *itens):
    """Os irmãos dos campeões da busca do dia: [(id, nome, valor por venda)]."""
    async def produtos(_agora):
        return [{"id": item, "nome": nome, "porcento": 17.5, "valor": valor, "preco": 60.0, "vendas": 1234, "irmao": 304, "do_campeao": "11"}
                for item, nome, valor in itens]
    monkeypatch.setattr(campeoes.irmaos_dos_campeoes, "produtos_para_a_busca", produtos)


def test_os_irmaos_dos_campeoes_vem_logo_depois_deles_na_busca(base, monkeypatch):
    # Decisão do Claude pela P449 1 (26/12/2026): dois produtos rendem quase toda a comissão dos vídeos, e há dezenas de anúncios bons
    # do mesmo tipo, que pagam o mesmo ou mais.
    monkeypatch.setattr(campeoes, "OLHADOS_POR_DIA", 1)
    db.atualizar_config(campeoes.CHAVE, lambda dados: dados.update(buscas={"22": ["capacete"], "61": ["papete"], "71": ["tênis"]}))
    base.respostas = {"vídeo 1": False}
    # O 11 já é campeão: não é procurado de novo como irmão; e o irmão não é procurado de novo entre os das lojas.
    _irmaos(monkeypatch, ("61", "Papete Masculina", 12.23), ("11", "Chinelo Adulto Confortável", 4.0))
    _das_lojas(monkeypatch, ("71", "Tênis Casual", 32.66), ("61", "Papete Masculina", 12.23))
    rodar(campeoes.procurar(_Conta(_Post(1, texto="capacete"), _Post(2, texto="papete"), _Post(3, texto="tênis")), AGORA))
    do_irmao, da_loja = campeoes.guardados()
    assert (do_irmao["item"], da_loja["item"]) == ("61", "71") and do_irmao["irmao"] == 304 and do_irmao["comissao"] == 12.23
    ident = f"viral:{do_irmao['id']}"
    assert ident.startswith("viral:irmao_") and campeoes.irmao_de(ident) == 304 and campeoes.irmao_de(f"viral:{da_loja['id']}") == 0
    assert campeoes.so_do_rafael(ident) and not campeoes.eh_de_campeao(ident) and not campeoes.das_exclusivas(ident)
    assert _registros(campeoes.PROCESSO_DOS_IRMAOS) == ["feita"] and campeoes.ler()["contas_dos_irmaos"]["guardados"] == 1
    assert "Papete" not in str(consultar("SELECT GROUP_CONCAT(resultado || COALESCE(detalhe, '')) FROM registro_processos"))
    assert set(campeoes.ler()["procurados"]) == {"22", "61", "71"}
    # Sem os irmãos, a busca dos outros segue.

    async def caiu(_agora):
        raise ConnectionError("caiu")
    monkeypatch.setattr(campeoes.irmaos_dos_campeoes, "produtos_para_a_busca", caiu)
    rodar(campeoes.procurar(_Conta(), AGORA + timedelta(days=1)))
    assert _registros(campeoes.PROCESSO_DOS_IRMAOS) == ["feita", "sem os produtos"]
    assert _registros(campeoes.PROCESSO_DAS_LOJAS) == ["feita", "feita"]


def test_dois_irmaos_vao_na_frente_depois_dos_campeoes_e_antes_das_lojas(monkeypatch):
    for numero, valor in ((1, 12.2), (2, 60.0), (3, 32.6)):
        _guardado(f"irmao_{numero}", f"6{numero}", valor, irmao=304)
    _guardado("irmao_comercial_4", "64", 50.0, irmao=22, comercial=True)
    _guardado("exclusiva_1", "71", 32.66, loja="Loja do Tênis")
    _guardado("comercial_5", "94", 5.0, comercial=True)
    _guardado("campeao_1", "11", 20.0)
    # O comercial feito com a foto do anúncio de um irmão conta entre os irmãos.
    assert [v["id"] for v in campeoes.na_frente(AGORA)] == ["campeao_1", "irmao_2", "irmao_comercial_4", "exclusiva_1", "comercial_5"]
    # Com os pontos perto de zerar, os campeões esperam, e os irmãos não.
    monkeypatch.setattr(campeoes.apelacoes, "falta_pouco_para_zerar", lambda agora=None: True)
    assert [v["id"] for v in campeoes.na_frente(AGORA)][:2] == ["irmao_2", "irmao_comercial_4"]
    ordem = [_opcao("viral:irmao_2", 60.0), _opcao("viral:campeao_1", 4.0)]
    assert [o["video"]["id"] for o in campeoes.com_o_do_dia(ordem, AGORA)] == ["viral:campeao_1", "viral:irmao_2"]
    assert [v["id"] for v in asv._proximos_videos("viral", para_outro=True)] == []


def _que_mais_pagam(monkeypatch, *itens):
    """Os produtos das lojas que mais pagam da busca do dia: [(id, nome, valor por venda)]."""
    pedidos = []

    async def produtos(agora):
        pedidos.append(agora)
        return [{"id": item, "nome": nome, "porcento": 57.5, "valor": valor, "vendas": 773, "pela_comissao": True}
                for item, nome, valor in itens]
    monkeypatch.setattr(campeoes.lojas_pela_comissao, "produtos_para_a_busca", produtos)
    return pedidos


def test_os_produtos_das_lojas_que_mais_pagam_sao_os_ultimos_da_busca(base, monkeypatch):
    # Decisão do Claude pela P449 1 (26/12/2026): num curso, a lista das lojas pela comissão; os anúncios bons delas pagam até dez vezes
    # o que os de sempre pagam.
    monkeypatch.setattr(campeoes, "OLHADOS_POR_DIA", 1)
    monkeypatch.setattr(campeoes, "GUARDADOS_DAS_LOJAS", 1)
    db.atualizar_config(campeoes.CHAVE, lambda dados: dados.update(buscas={"22": ["capacete"], "71": ["tênis"], "91": ["vestido"]}))
    base.respostas = {"vídeo 1": False}
    _das_lojas(monkeypatch, ("71", "Tênis Casual", 32.66))
    # O 71 já está entre os das Ofertas Exclusivas: não entra duas vezes.
    pedidos = _que_mais_pagam(monkeypatch, ("71", "Tênis Casual", 32.66), ("91", "Vestido Curto Rodado", 33.19))
    rodar(campeoes.procurar(_Conta(_Post(1, texto="capacete"), _Post(2, texto="tênis"), _Post(3, texto="vestido")), AGORA))
    das_exclusivas, da_comissao = campeoes.guardados()
    assert (das_exclusivas["item"], da_comissao["item"]) == ("71", "91") and pedidos == [AGORA]
    assert da_comissao["pela_comissao"] is True and "loja" not in da_comissao and da_comissao["comissao"] == 33.19
    ident = f"viral:{da_comissao['id']}"
    assert ident.startswith("viral:comissao_") and campeoes.das_que_mais_pagam(ident) and not campeoes.das_exclusivas(ident)
    assert campeoes.so_do_rafael(ident) and not campeoes.eh_de_campeao(ident)
    assert _registros(campeoes.PROCESSO_DA_COMISSAO) == ["feita"] and campeoes.ler()["contas_da_comissao"]["guardados"] == 1
    assert "Vestido" not in str(consultar("SELECT GROUP_CONCAT(resultado || COALESCE(detalhe, '')) FROM registro_processos"))
    # Sem a lista delas, as outras buscas já foram.

    async def caiu(_agora):
        raise ConnectionError("caiu")
    monkeypatch.setattr(campeoes.lojas_pela_comissao, "produtos_para_a_busca", caiu)
    # O que já foi procurado não perde o lugar na ordem da busca: a lista dele só é lida depois das outras.
    db.salvar_config(campeoes.lojas_pela_comissao.CHAVE, {"produtos": [{"id": "91", "valor": 33.19}], "lido_em": "2026-12-23 03:00:00"})
    rodar(campeoes.procurar(_Conta(), AGORA + timedelta(days=1)))
    assert _registros(campeoes.PROCESSO_DA_COMISSAO) == ["feita", "sem os produtos"] and "91" in campeoes.ler()["procurados"]


def test_o_video_da_loja_que_mais_paga_divide_a_vez_com_os_das_exclusivas(monkeypatch):
    _guardado("exclusiva_1", "71", 32.66, loja="Loja do Tênis")
    _guardado("comissao_1", "91", 33.19, pela_comissao=True)
    _guardado("comissao_2", "92", 27.9, pela_comissao=True)
    _guardado("comissao_comercial_3", "93", 41.0, pela_comissao=True, comercial=True)
    _guardado("comercial_4", "94", 5.0, comercial=True)
    _guardado("campeao_1", "11", 20.0)
    # As duas de maior valor entre todas as das lojas, também o comercial; o do produto em alta segue à parte.
    assert [v["id"] for v in campeoes.na_frente(AGORA)] == ["campeao_1", "comissao_comercial_3", "comissao_1", "comercial_4"]
    ordem = [_opcao("viral:comissao_1", 33.19), _opcao("viral:campeao_1", 4.0)]
    assert [o["video"]["id"] for o in campeoes.com_o_do_dia(ordem, AGORA)] == ["viral:campeao_1", "viral:comissao_1"]
    assert [v["id"] for v in asv._proximos_videos("viral", para_outro=True)] == []


def test_a_busca_das_lojas_espera_quando_a_ia_nao_responde(base, monkeypatch):
    base.respostas = {f"vídeo {n}": None for n in range(9)}
    _das_lojas(monkeypatch, ("71", "Tênis Casual", 32.66))
    pedidos = _que_mais_pagam(monkeypatch, ("91", "Vestido", 33.19))
    rodar(campeoes.procurar(_Conta(*[_Post(n, horas=n) for n in range(4)]), AGORA))
    assert _registros(campeoes.PROCESSO_DAS_LOJAS) == [] and base.ofertas == ["22"] and not pedidos


def test_o_video_das_ofertas_exclusivas_vai_depois_dos_campeoes_e_nunca_e_o_do_dia(monkeypatch):
    monkeypatch.setattr(campeoes, "LOJAS_NA_FRENTE", 1)
    _guardado("exclusiva_1", "71", 32.66, loja="Loja do Tênis")
    _guardado("exclusiva_2", "72", 40.0, loja="Loja do Tênis")
    _guardado("campeao_1", "11", 20.0)
    assert [v["id"] for v in campeoes.na_frente(AGORA)] == ["campeao_1", "exclusiva_2"]
    ordem = [_opcao("viral:exclusiva_2", 40.0), _opcao("viral:campeao_1", 4.0)]
    assert [o["video"]["id"] for o in campeoes.com_o_do_dia(ordem, AGORA)] == ["viral:campeao_1", "viral:exclusiva_2"]
    # O dele que já foi hoje não tira a vez do campeão do dia.
    asv.registrar("viral:exclusiva_1", "enviado", agora=AGORA - timedelta(hours=1), item="71")
    assert campeoes.com_o_do_dia(ordem, AGORA)[0]["video"]["id"] == "viral:campeao_1"
    # O amigo não o recebe: a comissão maior é só da conta do Rafael.
    assert [v["id"] for v in asv._proximos_videos("viral", para_outro=True)] == []


def test_o_comercial_feito_com_a_foto_entra_na_fila_um_por_vez():
    # Pedido do Rafael de 25/12/2026: um vídeo para o produto que paga bem e não tem vídeo pronto nos grupos.
    _guardado("comercial_1", "81", 50.0, comercial=True)
    assert "🎬 <b>Comerciais:</b> 1 na fila, feito com a foto do anúncio" in campeoes.linha_do_painel()
    _guardado("comercial_2", "82", 60.0, comercial=True)
    _guardado("exclusiva_comercial_3", "71", 32.66, loja="Loja do Tênis", comercial=True)
    _guardado("campeao_1", "11", 20.0)
    # O da loja que convidou vai na vez delas; o do produto em alta, um só, por último.
    assert [v["id"] for v in campeoes.na_frente(AGORA)] == ["campeao_1", "exclusiva_comercial_3", "comercial_2"]
    assert "3 na fila, feitos com as fotos dos anúncios" in campeoes.linha_do_painel()
    ordem = [_opcao("viral:comercial_2", 60.0), _opcao("viral:campeao_1", 4.0)]
    assert [o["video"]["id"] for o in campeoes.com_o_do_dia(ordem, AGORA)] == ["viral:campeao_1", "viral:comercial_2"]
    assert campeoes.eh_comercial("viral:exclusiva_comercial_3") and not campeoes.eh_comercial("viral:campeao_1")
    assert campeoes.so_do_rafael("viral:comercial_2") and not campeoes.das_exclusivas("viral:comercial_2")
    assert [v["id"] for v in asv._proximos_videos("viral", para_outro=True)] == []


def test_o_comercial_do_campeao_vale_como_um_video_dele(monkeypatch):
    # O dia 1º chega com um vídeo novo de cada campeão, mesmo sem nenhum nos grupos; o achado neles, com o produto em uso, vai antes.
    _guardado("campeao_comercial_1", "11", 1000.0, dia="2026-12-24", comercial=True, campeao=True)
    _guardado("campeao_comercial_2", "22", 800.0, dia="2026-12-24", comercial=True, campeao=True)
    _guardado("campeao_3", "11", 1000.0)
    _guardado("comercial_4", "81", 50.0, comercial=True)
    assert [v["id"] for v in campeoes.na_frente(AGORA)] == ["campeao_3", "campeao_comercial_2", "comercial_4"]
    ordem = [_opcao("viral:comercial_4", 60.0), _opcao("viral:campeao_comercial_2", 4.0)]
    primeiro = campeoes.com_o_do_dia(ordem, AGORA)[0]
    assert primeiro["video"]["id"] == "viral:campeao_comercial_2" and primeiro["do_dia"]
    campeoes._guardar(feita_em="2026-12-23 03:10:00")
    painel = campeoes.linha_do_painel()
    assert "3 vídeo(s) novo(s)" in painel and "ou feitos com a foto do anúncio (2)." in painel
    assert "<b>Comerciais:</b> 1 na fila" in painel
    # Nos últimos dias antes de os pontos zerarem, os campeões esperam, os dois tipos.
    monkeypatch.setattr(campeoes.apelacoes, "falta_pouco_para_zerar", lambda agora=None: True)
    assert [v["id"] for v in campeoes.na_frente(AGORA)] == ["comercial_4"]


def test_o_comercial_do_dia_vem_depois_das_buscas(monkeypatch):
    vez = []

    async def procura(_client, _agora):
        vez.append("campeões")

    async def do_dia(_agora):
        vez.append("comercial")
        return True
    monkeypatch.setattr(campeoes, "procurar", procura)
    monkeypatch.setattr(comercial_da_foto, "do_dia", do_dia)
    assert rodar(campeoes.olhada(None, AGORA)) and vez == ["campeões", "comercial"]
    monkeypatch.setattr(pack, "_disco_em_uso", lambda: pack.DISCO_CHEIO)
    assert not rodar(campeoes.olhada(None, AGORA)) and len(vez) == 2


def test_a_mensagem_diz_que_o_video_e_um_comercial_feito_por_mim():
    import robo_shopee_video as robo
    escolha = {"entre": 10, "valor": 32.66, "vendas": 121, "nota": 4.9, "exclusiva": True, "comercial": True}
    assert "montei com a foto do anúncio, sem o Flow, porque não há vídeo deste produto" in asv.linha_de_onde_veio("viral:comercial_1_2",
                                                                                                                  escolha)
    video = {"id": "viral:comercial_1_2", "valor": 32.66, "vendas": 121, "nota": 4.9}
    assert "montei este com a foto do anúncio, sem o Flow" in robo.de_onde_veio_o_video(video, "viral")
    assert "com a foto" not in robo.de_onde_veio_o_video(dict(video, id="viral:campeao_1_2"), "viral")
    # O do campeão não diz que não há vídeo dele: há os que já venderam.
    assert "Não há vídeo novo dele nos grupos" in robo.de_onde_veio_o_video(dict(video, id="viral:campeao_comercial_1_2"), "viral")
    assert "não há vídeo novo dele nos grupos" in asv.linha_de_onde_veio(
        "viral:campeao_comercial_1_2", dict(escolha, exclusiva=False, do_dia=True, ja_vendeu=304))


def _opcao(ident, valor):
    return {"video": {"id": ident}, "valor": valor, "pontos": valor}


def test_um_por_dia_o_video_do_campeao_ganha_a_escolha():
    # 23/12/2026: a air fryer, R$ 26 por venda e nenhuma pelos vídeos dele, foi no lugar do chinelo que já vendeu 304.
    _guardado("campeao_1", "11", 20.0)
    _guardado("campeao_2", "22", 78.0)
    ordem = [_opcao("viral:9", 26.0), _opcao("viral:campeao_1", 4.0), _opcao("viral:campeao_2", 3.0), _opcao("viral:8", 2.5)]
    hoje = campeoes.com_o_do_dia(ordem, AGORA)
    assert [o["video"]["id"] for o in hoje] == ["viral:campeao_2", "viral:9", "viral:campeao_1", "viral:8"]
    assert hoje[0]["do_dia"] and not any(o.get("do_dia") for o in hoje[1:]) and "do_dia" not in ordem[2]
    assert campeoes.com_o_do_dia([ordem[0], ordem[3]], AGORA) == [ordem[0], ordem[3]] and campeoes.com_o_do_dia([], AGORA) == []
    # Um já foi hoje, mesmo trocado por outro: os outros do dia seguem o que paga e vende mais. Amanhã, um de novo.
    asv.registrar("viral:campeao_2", "trocado", agora=AGORA - timedelta(hours=3), item="22")
    assert campeoes.com_o_do_dia(ordem, AGORA) == ordem
    assert campeoes.com_o_do_dia(ordem, AGORA + timedelta(days=1))[0]["video"]["id"] == "viral:campeao_2"


def test_o_campeao_que_o_robo_ja_usou_hoje_tambem_conta_e_o_erro_nao_segura_a_escolha(monkeypatch):
    _guardado("campeao_1")
    ordem = [_opcao("viral:9", 26.0), _opcao("viral:campeao_1", 4.0)]
    inserir("CREATE TABLE IF NOT EXISTS shopee_video_rascunhos (id_video TEXT, criado_em TEXT)")
    inserir("INSERT INTO shopee_video_rascunhos (id_video, criado_em) VALUES ('viral:campeao_7', ?)", f"{AGORA:%Y-%m-%d} 08:00:00")
    assert campeoes.com_o_do_dia(ordem, AGORA) == ordem

    def cai(_agora):
        raise RuntimeError("banco")
    monkeypatch.setattr(campeoes, "_um_ja_foi_hoje", cai)
    assert campeoes.com_o_do_dia(ordem, AGORA) == ordem


def test_o_rafael_recebe_o_do_campeao_antes_e_depois_o_que_paga_mais(tmp_path, monkeypatch):
    novo = tmp_path / "temp_clone_1.mp4"
    novo.write_bytes(b"x")
    db.salvar_config("fila_clonagem", {"fila": [{"id": "1", "caminho_video": str(novo), "link_original": "https://s.shopee.com.br/air",
                                                 "data_captura": "2026-12-23 15:00:00", "chat_origem": "-1002"}]})
    _guardado("campeao_1", "11", 20.0)
    ofertas = {"air": {"item": "99", "preco": 332.99, "comissao": 8.0, "vendas": 277, "nota": 4.9},
               "11": {"item": "11", "preco": 29.9, "comissao": 13.5, "vendas": 9269, "nota": 4.8}}

    async def produtos_do_link(link):
        return [dict(ofertas[link.rsplit("/", 1)[-1]], nome="Produto")], link
    monkeypatch.setattr(asv, "produtos_do_link", produtos_do_link)
    asv._ofertas_vistas.clear()
    ordem = rodar(asv.na_ordem_do_valor("viral", AGORA))
    assert [v["id"] for v in ordem] == ["viral:campeao_1", "viral:1"]
    assert "já vendeu 5 unidades pelos seus vídeos: uns R$ 4,04 por venda" in asv.linha_da_escolha(ordem[0]["escolha"])
    assert "Escolhido entre os próximos 2 vídeos" in asv.linha_da_escolha(ordem[1]["escolha"])
    asv.registrar("viral:campeao_9", "enviado", agora=AGORA, item="77")
    assert [v["id"] for v in rodar(asv.na_ordem_do_valor("viral", AGORA))] == ["viral:1", "viral:campeao_1"]
    with db.conexao() as con:
        rotulos = [linha[0] for linha in con.execute("SELECT resultado FROM registro_processos WHERE processo = ? ORDER BY rowid",
                                                     (asv.PROCESSO_DA_ESCOLHA,))]
    assert rotulos == [asv.O_CAMPEAO_DO_DIA, asv.O_QUE_PAGA_MAIS]


def test_a_mensagem_do_campeao_do_dia_diz_por_que_ele_veio():
    escolha = {"entre": 10, "valor": 4.04, "vendas": 9269, "nota": 4.8, "campeao": True, "ja_vendeu": 304, "do_dia": True}
    assert asv.linha_da_escolha(escolha) == ("💰 Vídeo novo de um produto que já vendeu 304 unidades pelos seus vídeos: uns R$ 4,04 "
                                             "por venda, 9.269 vendidos, nota 4,8.\n")
    assert "Também combina com a data que vem aí (Natal)." in asv.linha_da_escolha(dict(escolha, epoca="Natal"))


def test_a_faxina_tira_o_velho_o_usado_e_o_que_sobrou():
    _guardado("campeao_velho", dia="2026-11-20")
    _guardado("campeao_usado")
    _guardado("campeao_novo")
    asv.registrar("viral:campeao_usado", "enviado", agora=AGORA, item="11")
    sobra = os.path.join(campeoes.PASTA, "campeao_sobra.mp4")
    with open(sobra, "w", encoding="utf-8") as arquivo:
        arquivo.write("x")
    os.utime(sobra, (time.time() - 7200, time.time() - 7200))
    campeoes.faxina(AGORA)
    assert sorted(os.listdir(campeoes.PASTA)) == ["campeao_novo.mp4", "campeao_usado.mp4"]     # a edição ainda pode precisar do usado
    campeoes.faxina(AGORA + timedelta(days=campeoes.DIAS_DO_USADO, hours=1))
    assert os.listdir(campeoes.PASTA) == ["campeao_novo.mp4"]


def test_a_busca_roda_uma_vez_por_dia_e_a_que_cai_espera_o_dia_seguinte(monkeypatch):
    vezes = []

    async def procura(_client, agora):
        vezes.append(agora)
        if len(vezes) == 1:
            raise ConnectionError("caiu")
        campeoes._guardar(feita_em=agora.strftime(campeoes.FORMATO), contas={"guardados": 0})
    monkeypatch.setattr(campeoes, "procurar", procura)
    assert not rodar(campeoes.olhada(None, AGORA.replace(hour=campeoes.HORA_DA_BUSCA - 1)))
    assert rodar(campeoes.olhada(None, AGORA)) and not rodar(campeoes.olhada(None, AGORA + timedelta(hours=1)))
    assert _registros(campeoes.PROCESSO_DA_BUSCA) == ["não terminou"] and campeoes.linha_do_painel() == ""
    assert rodar(campeoes.olhada(None, AGORA + timedelta(days=1))) and len(vezes) == 2
    monkeypatch.setattr(pack, "_disco_em_uso", lambda: pack.DISCO_CHEIO)
    assert not rodar(campeoes.olhada(None, AGORA + timedelta(days=2)))


def test_a_busca_cortada_por_um_reinicio_volta_no_mesmo_dia(monkeypatch):
    """Em 26/12/2026, o deploy das 3h08 cortou a busca do dia, e ela só voltaria no dia seguinte."""
    vezes, corta = [], [True] * 9

    async def procura(_client, agora):
        vezes.append(agora)
        if corta.pop(0):
            raise asyncio.CancelledError          # como o systemd parando o robô: nem o erro fica anotado
        campeoes._guardar(feita_em=agora.strftime(campeoes.FORMATO), contas={"guardados": 0})
    monkeypatch.setattr(campeoes, "procurar", procura)
    for vez in range(campeoes.VEZES_NO_DIA):
        with pytest.raises(asyncio.CancelledError):
            rodar(campeoes.olhada(None, AGORA + timedelta(minutes=30 * vez)))
    # Cortada tantas vezes, ela espera o dia seguinte, em que volta a contar do começo.
    assert not rodar(campeoes.olhada(None, AGORA + timedelta(hours=3))) and len(vezes) == campeoes.VEZES_NO_DIA
    corta[:] = [True, False]
    amanha = AGORA + timedelta(days=1)
    with pytest.raises(asyncio.CancelledError):
        rodar(campeoes.olhada(None, amanha))
    assert rodar(campeoes.olhada(None, amanha + timedelta(minutes=30))) and not rodar(campeoes.olhada(None, amanha + timedelta(hours=1)))
    assert len(vezes) == campeoes.VEZES_NO_DIA + 2


def test_a_busca_de_antes_da_anotacao_do_fim_vale_pela_hora_em_que_acabou(monkeypatch):
    async def procura(_client, agora):
        campeoes._guardar(feita_em=agora.strftime(campeoes.FORMATO))
    monkeypatch.setattr(campeoes, "procurar", procura)
    de_hoje = {"dia": "2026-12-23", "conferencia": campeoes.CONFERENCIA}
    db.salvar_config(campeoes.CHAVE, dict(de_hoje, feita_em="2026-12-23 03:09:00"))
    assert not rodar(campeoes.olhada(None, AGORA))
    db.salvar_config(campeoes.CHAVE, dict(de_hoje, feita_em="2026-12-22 03:09:00"))        # a de hoje não acabou
    assert rodar(campeoes.olhada(None, AGORA)) and not rodar(campeoes.olhada(None, AGORA + timedelta(hours=1)))


def test_o_painel_e_o_pacote_do_claude_mostram_os_campeoes(monkeypatch):
    assert campeoes.para_o_claude() == ""
    rodar(campeoes.procurar(_Conta(_Post(1)), datetime.now(campeoes.fuso_horario)))
    assert "🏆 <b>Campeões:</b> 1 vídeo(s) novo(s)" in campeoes.linha_do_painel()
    assert "Eles vão na frente da fila." in campeoes.linha_do_painel()
    with monkeypatch.context() as com_pontos:
        com_pontos.setattr(campeoes.apelacoes, "falta_pouco_para_zerar", lambda agora=None: True)
        com_pontos.setattr(campeoes.apelacoes, "quando_zeram", lambda agora=None: "01/01")
        assert "Eles esperam o dia 01/01" in campeoes.linha_do_painel()
    texto = campeoes.para_o_claude()
    assert "- Capacete Preto | 2 vendidas | buscas: chinelo, sandália | por usar: 1 (um na frente da fila)" in texto
    assert "- Chinelo Adulto Confortável | 5 vendidas | buscas: chinelo, sandália | por usar: 0\n" in texto
    db.salvar_config(campeoes.ofertas_exclusivas.CHAVE, {
        "lojas": [{"nome": "Loja do Tênis", "comissao": 16.5, "ate": "", "ativa": True}], "lido_em": "2026-12-24 08:10:00",
        "produtos": [{"id": "71", "nome": "Tênis Casual", "loja": "Loja do Tênis", "porcento": 16.5, "valor": 32.66}]})
    texto = campeoes.para_o_claude()
    assert "## As ofertas exclusivas: 1 loja(s), a tela lida em 2026-12-24 08:10:00" in texto
    assert "- Tênis Casual | Loja do Tênis, 16.5%, R$ 32.66 por venda | buscas: nenhuma | por usar: 0" in texto
    assert "lojas que mais pagam" not in texto
    db.salvar_config(campeoes.lojas_pela_comissao.CHAVE, {"lojas": 120, "lido_em": "2026-12-27 03:20:00", "produtos": [
        {"id": "91", "nome": "Vestido Curto", "porcento": 57.5, "valor": 33.19, "vendas": 773}]})
    texto = campeoes.para_o_claude()
    assert "## As lojas que mais pagam: 120 olhada(s) em 2026-12-27 03:20:00" in texto
    assert "- Vestido Curto | 57.5%, R$ 33.19 por venda, 773 vendidos | buscas: nenhuma | por usar: 0" in texto
    assert "irmãos" not in texto and "Irmãos" not in campeoes.linha_do_painel()
    db.salvar_config(campeoes.irmaos_dos_campeoes.CHAVE, {"campeoes": 6, "lido_em": "2026-12-27 03:05:00", "produtos": [
        {"id": "61", "nome": "Papete Masculina", "porcento": 17.5, "valor": 12.23, "preco": 69.9, "vendas": 1234, "irmao": 304,
         "do_campeao": "11"}]})
    texto = campeoes.para_o_claude()
    assert "## Os irmãos dos campeões, lidos em 2026-12-27 03:05:00 (de 6 campeões)" in texto
    assert ("- Papete Masculina | 17.5%, R$ 12.23 por venda, R$ 69.90, 1234 vendidos, irmão do 11 | buscas: nenhuma | por usar: 0") in texto
    assert ("🧬 <b>Irmãos dos campeões:</b> procuro também vídeos de 1 produtos do mesmo tipo dos que já venderam pelos seus vídeos, que "
            "pagam de R$ 12,23 a R$ 12,23 por venda: 0 na fila.") in campeoes.linha_do_painel()


def test_o_grupo_do_pack_so_vale_com_ele_liberado(monkeypatch):
    assert str(PACK) in campeoes._liberados() and str(PROIBIDO) not in campeoes._liberados() and str(MEU) not in campeoes._liberados()
    db.salvar_config(pack.CHAVE, {"grupo": str(PACK), "porque": pack.PROIBE})
    assert str(PACK) not in campeoes._liberados()
    conta = _Conta(_Post(1, PACK))
    assert rodar(campeoes.procurar(conta, AGORA))["posts"] == 0 and all(onde is None for onde, _busca in conta.buscas)


def test_o_anuncio_ruim_ou_que_paga_pouco_nao_e_procurado(monkeypatch):
    bom = {"productLink": "https://shopee.com.br/product/9/1", "priceMin": "100", "ratingStar": "4.9"}
    assert campeoes._anuncio_serve(bom)
    for ruim in (None, {}, dict(bom, productLink=""), dict(bom, ratingStar="4.2"), dict(bom, priceMin="9.99"), dict(bom, priceMin="x")):
        assert not campeoes._anuncio_serve(ruim)


def test_a_ia_compara_o_video_com_a_foto_do_anuncio_e_nao_so_com_o_nome(monkeypatch):
    # 23/12/2026: só com o nome ("chinelo", "capacete"), a IA aceitou sandálias de outras marcas e outro modelo de capacete.
    monkeypatch.undo()
    pedidos, respostas = [], []

    async def ia(arquivo, prompt, imagens=None):
        pedidos.append((arquivo, prompt, imagens))
        return respostas[len(pedidos) - 1]
    monkeypatch.setattr(api_gemini, "analisar_video_gemini", ia)
    # Antes, só os quadros dele: o vídeo que não abre segue para a conferência inteira.
    monkeypatch.setattr(campeoes, "_alguns_quadros", lambda _arquivo: [])

    def conferir(*da_ia, foto=b"foto"):
        pedidos.clear()
        respostas[:] = da_ia
        return rodar(campeoes._e_o_produto("v.mp4", {"nome": "Chinelo Confortável"}, foto))
    sim, nao = '{"diferencas": "nenhuma", "confere": true}', '{"diferencas": "outra marca", "confere": false}'
    assert conferir(sim, sim) is True and len(pedidos) == 2
    arquivo, prompt, imagens = pedidos[0]
    assert arquivo == "v.mp4" and imagens == [(b"foto", "image/jpeg", "A foto do anúncio")]
    assert '"Chinelo Confortável"' in prompt and "da mesma marca e do mesmo modelo" in prompt and "{" not in prompt.split("ordem: ")[0]
    assert conferir(nao) is False and conferir(sim, nao) is False
    assert conferir(None) is None and conferir(sim, "não sei") is None and conferir('{"confere": "talvez"}') is None
    assert conferir(sim, sim, foto=None) is None and not pedidos          # sem a foto, nada é confirmado


def test_o_video_guardado_pela_conferencia_de_antes_sai_e_a_busca_roda_de_novo(monkeypatch):
    _guardado("campeao_1", conferencia=None)
    _guardado("campeao_2", conferencia=None)
    asv.registrar("viral:campeao_2", "enviado", agora=AGORA, item="11")
    db.atualizar_config(campeoes.CHAVE, lambda dados: dados.update(dia="2026-12-23", vistos=["-1002:1:22"], buscas={"11": ["chinelo"]}))
    assert campeoes.guardados() == [] and campeoes.na_frente(AGORA) == []
    vistos = []

    async def procura(_client, _agora):
        vistos.append(campeoes.ler()["vistos"])
        assert campeoes.ler()["buscas"] == {}
    monkeypatch.setattr(campeoes, "procurar", procura)
    assert rodar(campeoes.olhada(None, AGORA)) and vistos == [[]]
    assert os.listdir(campeoes.PASTA) == ["campeao_2.mp4"]                 # a edição do já mandado ainda pode precisar dele
    assert not rodar(campeoes.olhada(None, AGORA + timedelta(hours=1)))
    db.atualizar_config(campeoes.CHAVE, lambda dados: dados.update(vistos=["a"]))
    assert rodar(campeoes.olhada(None, AGORA + timedelta(days=1))) and vistos == [[], ["a"]]


def test_sem_a_foto_do_anuncio_nada_e_guardado(monkeypatch):
    import postador_shopee_video as ps
    monkeypatch.undo()

    def caiu(_endereco):
        raise OSError("caiu")
    monkeypatch.setattr(ps, "baixar_foto", caiu)
    assert rodar(campeoes._foto_do_anuncio({"imageUrl": "https://foto"})) is None


# --- O vídeo de um produto que ele pede pelo link (video_do_produto) ---

DO_PEDIDO = {"item": "88", "nome": "Chinelo do link", "valor": 7.5}


def test_o_produto_pedido_ganha_o_video_que_ja_existe_nos_grupos(base):
    # Pedido do Rafael de 25/12/2026, 3h40: antes de fazer um vídeo, vale o que alguém já gravou do mesmo produto.
    base.respostas = {"vídeo 1": False}
    conta = _Conta(_Post(1, horas=1), _Post(2, horas=2), _Post(3, horas=3), _Post(4, grupo=PROIBIDO))
    video = rodar(campeoes.procurar_um(conta, DO_PEDIDO, AGORA))
    assert video["id"].startswith("pedido_") and video["item"] == "88" and video["link_original"].endswith("/product/9/88")
    assert open(video["caminho_video"], encoding="utf-8").read() == "vídeo 2"
    # Ele vai só ao pedido: não entra na fila dos horários nem conta como o de um campeão, e ninguém mais o recebe.
    assert campeoes.na_frente(AGORA) == [] and not campeoes.eh_de_campeao(video["id"]) and campeoes.so_do_rafael(f"viral:{video['id']}")
    assert consultar("SELECT resultado, detalhe FROM registro_processos WHERE processo = ?", campeoes.PROCESSO_DO_PEDIDO) == (
        campeoes.GUARDADO, "3 post(s), 0 de outro anúncio, em 0 s; 1 outro produto no vídeo, 2 guardado")
    # O mesmo produto pedido de novo, antes de o vídeo ser usado, volta na hora, sem outra busca: qualquer um dos dois que a IA
    # confirmou ao mesmo tempo serve.
    buscas = len(conta.buscas)
    assert rodar(campeoes.procurar_um(conta, DO_PEDIDO, AGORA))["item"] == "88" and len(conta.buscas) == buscas


def test_sem_video_nos_grupos_o_pedido_nao_ganha_um_errado(base):
    base.respostas = {f"vídeo {n}": False for n in range(1, 9)}
    conta = _Conta(*[_Post(n, horas=n) for n in range(1, 9)])
    assert rodar(campeoes.procurar_um(conta, DO_PEDIDO, AGORA)) is None and not campeoes.por_usar()
    detalhe = consultar("SELECT detalhe FROM registro_processos WHERE processo = ?", campeoes.PROCESSO_DO_PEDIDO)[0]
    assert detalhe.endswith(f"{campeoes.OLHADOS_DO_PEDIDO} outro produto no vídeo")
    # A IA sem cota para a busca, e, sem a foto do anúncio, ela nem começa.
    base.respostas = {f"vídeo {n}": None for n in range(1, 9)}
    assert rodar(campeoes.procurar_um(conta, dict(DO_PEDIDO, item="89"), AGORA)) is None
    detalhe = consultar("SELECT detalhe FROM registro_processos WHERE processo = ? ORDER BY rowid DESC", campeoes.PROCESSO_DO_PEDIDO)[0]
    assert detalhe.endswith(f"{campeoes.DE_CADA_VEZ} sem resposta da IA")
    base.sem_foto = {"90"}
    assert rodar(campeoes.procurar_um(conta, dict(DO_PEDIDO, item="90"), AGORA)) is None


def test_a_busca_interrompida_diz_no_registro_ate_onde_foi(base, monkeypatch):
    # 25/12/2026: a busca do produto pedido passou dos 5 minutos duas vezes, e o registro só dizia que ela demorou.
    async def olhar(post, *_a):
        if post.id > campeoes.DE_CADA_VEZ:
            raise asyncio.CancelledError
        return campeoes.OUTRO_PRODUTO
    monkeypatch.setattr(campeoes, "_olhar", olhar)
    conta = _Conta(*[_Post(n, horas=n) for n in range(1, 7)])
    with pytest.raises(asyncio.CancelledError):
        rodar(campeoes.procurar_um(conta, DO_PEDIDO, AGORA))
    assert consultar("SELECT resultado, detalhe FROM registro_processos WHERE processo = ?", campeoes.PROCESSO_DO_PEDIDO) == (
        "interrompida", f"6 post(s), 0 de outro anúncio, em 0 s; {campeoes.DE_CADA_VEZ} outro produto no vídeo")

    async def nada_do_telegram(*_a):
        raise asyncio.CancelledError
    monkeypatch.setattr(campeoes, "_posts", nada_do_telegram)
    with pytest.raises(asyncio.CancelledError):
        rodar(campeoes.procurar_um(conta, dict(DO_PEDIDO, item="91"), AGORA))
    assert consultar("SELECT detalhe FROM registro_processos WHERE processo = ? ORDER BY rowid DESC", campeoes.PROCESSO_DO_PEDIDO) == (
        "procurando no Telegram",)


def test_o_video_que_mostra_outro_produto_para_nos_quadros(monkeypatch):
    # A maioria dos posts achados é de outro produto, e o vídeo inteiro demora a subir para a IA: seis quadros bastam para esses.
    monkeypatch.undo()
    pedidos, resposta, vistos = [], {}, []

    async def pelos_quadros(texto, imagens=None):
        pedidos.append((texto, imagens))
        return resposta["quadros"]

    async def inteiro(arquivo, _prompt, imagens=None):
        vistos.append(arquivo)
        return resposta["inteiro"]
    resposta["inteiro"] = '{"confere": true}'
    sorteio, registros = [campeoes.CONFERE_OS_QUADROS], []
    monkeypatch.setattr(campeoes.random, "random", lambda: sorteio[0])
    monkeypatch.setattr(campeoes.registro_processos, "registrar",
                        lambda _robo, processo, resultado, *_a, ok=None: registros.append((processo, resultado, ok)))
    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", pelos_quadros)
    monkeypatch.setattr(api_gemini, "analisar_video_gemini", inteiro)
    monkeypatch.setattr(campeoes, "_alguns_quadros", lambda _arquivo: [b"q1", b"q2"])

    def conferir(da_ia, **do_campeao):
        vistos.clear()
        resposta["quadros"] = da_ia
        return rodar(campeoes._e_o_produto("v.mp4", {"nome": "Chinelo Confortável", **do_campeao}, b"foto"))
    outro = '{"produto_do_video": "uma panela", "pode_ser": false}'
    assert conferir(outro) is False and not vistos
    texto, imagens = pedidos[0]
    assert '"Chinelo Confortável"' in texto and "Na dúvida, true" in texto and [dados for dados, _tipo in imagens] == [b"foto", b"q1", b"q2"]
    # O sim, a dúvida e a falta de resposta seguem para o vídeo inteiro, que é quem confirma.
    for da_ia in ('{"pode_ser": true}', "não sei", None, '{"pode_ser": "talvez"}'):
        assert conferir(da_ia) is True and len(vistos) == campeoes.VEZES_DA_IA
    # Parte dos que param nos quadros vai também ao vídeo inteiro, e o registro conta se eles acertaram; o do pedido do
    # Rafael, que está esperando, não.
    sorteio[0] = 0.0
    assert conferir(outro, pedido=True) is False and not vistos and not registros
    assert conferir(outro) is True and len(vistos) == campeoes.VEZES_DA_IA
    resposta["inteiro"] = '{"confere": false}'
    assert conferir(outro) is False and len(vistos) == 1
    resposta["inteiro"] = None
    assert conferir(outro) is None
    assert registros == [(campeoes.PROCESSO_DOS_QUADROS, campeoes.QUADROS_ERRADOS, False),
                         (campeoes.PROCESSO_DOS_QUADROS, campeoes.QUADROS_CERTOS, True)]


def test_a_olhada_de_ate_quatro_videos_vai_num_pedido_so(monkeypatch):
    # Um pedido para cada vídeo gastou, em 27/12/2026, 65 da cota grátis do dia, e a busca guardou um.
    monkeypatch.undo()
    pedidos, resposta = [], []

    async def pelos_quadros(texto, imagens=None):
        pedidos.append((texto, [dados for dados, _tipo in imagens]))
        return resposta[-1]
    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", pelos_quadros)
    monkeypatch.setattr(campeoes, "_folha", lambda arquivo: None if "nao_abre" in arquivo else arquivo.encode())

    def olhar(*arquivos, da_ia):
        resposta.append(da_ia)
        return rodar(campeoes._podem_ser(list(arquivos), {"nome": "Chinelo Confortável"}, b"foto"))
    # O que não abre fica de fora do pedido e segue para o vídeo inteiro; a resposta é achada pelo número, em qualquer ordem.
    fora_de_ordem = ('{"videos": [{"video": 3, "produto_do_video": "uma panela", "pode_ser": false}, {"video": 1, "pode_ser": false}, '
                     '{"video": 2, "pode_ser": true}]}')
    assert olhar("a", "nao_abre", "b", "c", da_ia=fora_de_ordem) == [False, True, True, False]
    texto, imagens = pedidos[0]
    assert len(pedidos) == 1 and imagens == [b"foto", b"a", b"b", b"c"]
    assert '"Chinelo Confortável"' in texto and "Cada uma das outras 3 imagens" in texto and "dúvida, true" in texto
    assert '{"videos": [{"video": 1,' in texto
    # Sem a resposta, ou com uma torta, todos seguem para o vídeo inteiro, que é quem confirma.
    for da_ia in (None, "não sei", '{"videos": "nenhum"}', '{"videos": [false, {"video": 9, "pode_ser": false}, {"video": 2, "pode_ser": "não"}]}'):
        assert olhar("a", "b", da_ia=da_ia) == [True, True]
    # Um vídeo só vai como antes, com os quadros separados.
    monkeypatch.setattr(campeoes, "_alguns_quadros", lambda _arquivo: [b"q1", b"q2"])
    assert olhar("a", da_ia='{"pode_ser": false}') == [False] and pedidos[-1][1] == [b"foto", b"q1", b"q2"]
    quantos = len(pedidos)
    assert olhar("nao_abre", "nao_abre_2", da_ia=None) == [True, True] and len(pedidos) == quantos


def test_a_folha_da_olhada_tem_os_quadros_em_ordem(monkeypatch):
    import io

    from PIL import Image
    monkeypatch.undo()
    cores = [(200, 0, 0), (0, 200, 0), (0, 0, 200), (200, 200, 0), (0, 200, 200), (200, 0, 200)]

    def quadro(cor):
        guardado = io.BytesIO()
        Image.new("RGB", (40, 70), cor).save(guardado, "JPEG", quality=95)
        return guardado.getvalue()
    monkeypatch.setattr(campeoes, "_alguns_quadros", lambda arquivo: [quadro(cor) for cor in cores] if arquivo else [])
    folha = Image.open(io.BytesIO(campeoes._folha("v.mp4")))
    assert folha.size == (120, 140) and campeoes._folha("") is None
    for n, cor in enumerate(cores):
        visto = folha.getpixel((n % 3 * 40 + 20, n // 3 * 70 + 35))
        assert all(abs(a - b) < 25 for a, b in zip(visto, cor)), (n, visto, cor)


def test_a_busca_do_dia_olha_os_posts_de_quatro_em_quatro(base, monkeypatch):
    juntos = []

    async def podem(arquivos, _campeao, _foto):
        juntos.append(len(arquivos))
        return [False] * len(arquivos)
    monkeypatch.setattr(campeoes, "_podem_ser", podem)
    base.sem_anuncio = {"22"}
    base.respostas = {f"vídeo {n}": False for n in range(1, 12)}
    conta = _Conta(*[_Post(n, horas=n) for n in range(1, 12)])
    contas = rodar(campeoes.procurar(conta, AGORA))
    assert juntos == [4, 4] and contas["olhados"] == campeoes.OLHADOS_POR_CAMPEAO == 8
    # O limite do dia corta a olhada no meio, e o que não foi olhado volta no dia seguinte.
    juntos.clear()
    db.atualizar_config(campeoes.CHAVE, lambda dados: dados.update(vistos=[]))
    monkeypatch.setattr(campeoes, "OLHADOS_POR_DIA", 6)
    assert rodar(campeoes.procurar(conta, AGORA))["olhados"] == 6 and juntos == [4, 2]
    juntos.clear()
    assert rodar(campeoes.procurar(conta, AGORA))["olhados"] == 5 and juntos == [4, 1]


def test_guardados_os_que_cabem_os_outros_da_mesma_olhada_voltam_outro_dia(base):
    base.sem_anuncio = {"22"}
    # O 2º é o mesmo vídeo do 1º, noutro post: um só fica guardado, também na mesma olhada.
    conta = _Conta(_Post(1, horas=1), _Post(2, horas=2, miolo="vídeo 1"), _Post(3, horas=3), _Post(4, horas=4))
    contas = rodar(campeoes.procurar(conta, AGORA))
    assert _registros() == ["guardado", "repetido", "guardado"] and contas["olhados"] == 3 and contas["guardados"] == 2
    assert len(os.listdir(campeoes.PASTA)) == 2                                  # o que não teve lugar sai do disco
    db.atualizar_config(campeoes.CHAVE, lambda dados: dados.update(videos=[]))
    rodar(campeoes.procurar(conta, AGORA + timedelta(days=1)))
    assert _registros()[3:] == ["guardado"]                                      # o 4, que não conta como visto


def test_a_busca_sem_a_cota_da_ia_volta_quando_ela_vira(base, monkeypatch):
    # A busca das 3h usa o que sobrou da cota da véspera: no dia em que não sobra nada, ela ficava para o dia seguinte.
    cota = ["429 RESOURCE_EXHAUSTED GenerateRequestsPerDayPerProjectPerModel-FreeTier"]

    def responder(model, contents, config=None):
        if cota[0]:
            raise RuntimeError(cota[0])
        return N(text="ok")
    cliente = N(models=N(generate_content=responder))
    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", GERAR_DE_VERDADE)
    monkeypatch.setattr(api_gemini, "_novo_cliente", lambda _chave: cliente)
    monkeypatch.setattr(api_gemini, "client_genai", cliente)
    monkeypatch.setattr(api_gemini, "segundos_ate_virada_da_cota", lambda: 2 * 3600 + 5 * 60)
    api_gemini.guardar_chave_gratis("chave-de-teste")
    rodadas = []

    async def procurar(_client, agora):
        rodadas.append((agora.strftime("%H:%M"), await api_gemini.gerar_texto_gemini("p")))
    monkeypatch.setattr(campeoes, "procurar", procurar)
    tres_horas = AGORA.replace(hour=3, minute=0)

    def as_(hora, minuto, dia=0):
        return rodar(campeoes._a_busca_do_dia(None, tres_horas.replace(hour=hora, minute=minuto) + timedelta(days=dia)))
    assert as_(3, 0) is True and rodadas == [("03:00", None)]
    assert campeoes.ler()["volta_em"][11:16] == "05:15" and _registros(campeoes.PROCESSO_DA_BUSCA) == [campeoes.SEM_COTA]
    assert as_(3, 30) is False and as_(5, 0) is False and len(rodadas) == 1
    cota[0] = ""
    monkeypatch.setattr(api_gemini, "_fora_ate", {})
    db.salvar_config(api_gemini.CHAVE_DA_PAUSA, {})
    assert as_(5, 20) is True and rodadas[1:] == [("05:20", "ok")] and as_(5, 50) is False
    # No dia seguinte ela volta às 3h; se a cota nova também acaba, para por ali.
    cota[0] = "429 RESOURCE_EXHAUSTED PerDay"
    assert as_(3, 0, dia=1) is True and as_(5, 20, dia=1) is True and as_(6, 0, dia=1) is False
    assert [resposta for _hora, resposta in rodadas] == [None, "ok", None, None]


def test_os_quadros_da_olhada_vem_do_video_inteiro(tmp_path):
    import shutil
    import subprocess
    if not shutil.which("ffmpeg"):
        pytest.skip("sem o ffmpeg")
    video = str(tmp_path / "v.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=duration=3:size=320x568:rate=10", "-pix_fmt", "yuv420p", video],
                   check=True)
    feitos = campeoes._alguns_quadros(video)
    assert len(feitos) == campeoes.QUADROS_DA_OLHADA and all(quadro.startswith(b"\xff\xd8") for quadro in feitos)
    assert len(set(feitos)) == len(feitos) and campeoes._alguns_quadros(str(tmp_path / "nao_ha.mp4")) == []
