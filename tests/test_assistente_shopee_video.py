"""Modo assistente da Shopee Vídeo: quando mandar, qual vídeo, texto da IA, produtos e a mensagem do privado."""
import html
import json
import os
import re
import tempfile
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

import assistente_shopee_video as asv
import edicao_video
from conftest import consultar, inserir, rodar
from fuso import fuso_horario

CONFIG = {"pausado": False, "limite_min": 5, "limite_max": 5, "inicio": 13, "fim": 22}


# A conferência do produto de verdade: a do conftest (produto_conferido_no_assistente) sempre confere.
CONFERIR_DE_VERDADE = asv._o_produto_confere


@pytest.fixture(autouse=True)
def tabela_de_configuracoes():
    # No servidor, quem cria é o bot_mestre ao subir; o assistente roda dentro dele.
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")


@pytest.fixture(autouse=True)
def sem_ia_de_texto(monkeypatch):
    """Os testes rodam sem rede: o pedido de texto à IA (o nome dos produtos no vídeo, P265 1) volta sem resposta."""
    async def sem_resposta(prompt, imagens=None):
        return None

    monkeypatch.setattr(asv.api_gemini, "gerar_texto_gemini", sem_resposta)


def _junta(etiqueta):
    """As etiquetas do link numa só, como a Shopee as devolve ("grupoamigos-video")."""
    return etiqueta if isinstance(etiqueta, str) else "-".join(etiqueta)


def _as(hora, dia=5):
    h, m = map(int, hora.split(":"))
    return datetime(2026, 10, dia, h, m, tzinfo=fuso_horario)


# --- Quando mandar ---

def test_plano_espalha_os_horarios_pela_janela_e_e_fixo_no_dia():
    horarios = asv.planejar(CONFIG, "2026-10-05")
    assert len(horarios) == 5 and horarios == sorted(horarios)
    assert all("13:00" <= h < "22:00" for h in horarios)
    assert asv.planejar(CONFIG, "2026-10-05") == horarios
    assert asv.planejar(CONFIG, "2026-10-06") != horarios


def test_plano_do_dia_todo_nao_passa_da_meia_noite():
    horarios = asv.planejar({**CONFIG, "inicio": 0, "fim": 24, "limite_min": 50, "limite_max": 50}, "2026-10-05")
    assert len(horarios) == 50 and all("00:00" <= h <= "23:59" for h in horarios)


def _postei(*quando, amigo=""):
    """Vídeos mandados que ele marcou com o Postei ✅ em quando ("AAAA-MM-DD HH:MM")."""
    for n, momento in enumerate(quando):
        asv.registrar(f"{amigo}{momento}{n}", "enviado", agora=_as("13:00"), amigo=amigo)
        with asv.db.conexao() as con:
            con.execute("UPDATE shopee_video_enviados SET postado_em = ? WHERE id_unico = ?",
                        (f"{momento}:00", f"{amigo}{momento}{n}"))


def test_os_horarios_ficam_perto_da_hora_em_que_ele_costuma_postar():
    # 22/12/2026: ele posta em 11 min o vídeo que chega das 17h às 20h e, 3 h depois, o das 14h às 17h.
    dias = [f"2026-10-{dia:02d}" for dia in range(5, 25)]

    def na_faixa():
        todos = [h for dia in dias for h in asv.planejar(CONFIG, dia)]
        assert all("13:00" <= h < "22:00" for h in todos) and len(todos) == 100
        return sum("16:30" <= h < "20:00" for h in todos)

    _postei("2026-10-01 17:40", "2026-10-02 18:10", "2026-10-02 18:30", "2026-10-03 19:20", amigo="7")
    por_igual = na_faixa()                              # o Postei de um amigo não diz a hora dele
    _postei("2026-10-01 17:40", "2026-10-02 18:10", "2026-10-02 18:30", "2026-10-03 19:20")
    assert na_faixa() == por_igual                      # 4 na janela ainda não dizem o costume
    _postei("2026-10-03 09:10", "2026-10-03 10:00")     # fora da janela do painel, não contam
    assert na_faixa() == por_igual
    plano = asv.planejar(CONFIG, "2026-10-04")
    _postei("2026-10-04 19:05")
    assert asv.planejar(CONFIG, "2026-10-04") == plano  # o Postei do próprio dia não muda o plano dele
    assert 30 <= por_igual <= 45 and na_faixa() >= por_igual + 20
    assert any(h < "15:00" for dia in dias for h in asv.planejar(CONFIG, dia))    # e a janela inteira continua valendo


def test_o_registro_diz_como_os_horarios_do_dia_foram_feitos():
    asv.estado_do_dia(CONFIG, _as("08:00"))
    resultado, detalhe = consultar("SELECT resultado, detalhe FROM registro_processos WHERE processo = ?",
                                   asv.PROCESSO_DOS_HORARIOS)
    assert resultado == "por igual na janela" and detalhe.count(":") == 5


def test_manda_um_por_horario_vencido_e_nunca_dois_de_uma_vez():
    primeiro, segundo = asv.planejar(CONFIG, "2026-10-05")[:2]
    antes = f"{primeiro[:2]}:{int(primeiro[3:]) - 1:02d}" if primeiro[3:] != "00" else "13:00"
    assert asv.decidir_envio(CONFIG, _as(antes)) is None
    assert asv.decidir_envio(CONFIG, _as(primeiro)) == _as(primeiro)
    assert asv.decidir_envio(CONFIG, _as(primeiro)) is None                 # o mesmo horário não repete
    ultimo = asv.planejar(CONFIG, "2026-10-05")[-1]
    assert asv.decidir_envio(CONFIG, _as("23:00")) == _as(ultimo)            # quatro vencidos: um envio só, o último
    assert asv.decidir_envio(CONFIG, _as("23:30")) is None
    assert segundo > primeiro


def test_o_video_automatico_e_preparado_1_hora_antes_para_a_edicao_do_claude(monkeypatch):
    # Mensagem do Rafael de 24/12/2026: os vídeos automáticos dele com a edição do Claude quando houver crédito. Com o
    # Claude podendo ser chamado, o vídeo é preparado 1 hora antes do horário; sem ele, na hora, como antes.
    import db
    hora = asv.espera.ADIANTO
    primeiro = _as(asv.planejar(CONFIG, "2026-10-05")[0])
    assert asv.decidir_envio(CONFIG, primeiro - hora - timedelta(minutes=1), adianto=hora) is None
    assert asv.decidir_envio(CONFIG, primeiro - hora, adianto=hora) == primeiro
    assert asv.decidir_envio(CONFIG, primeiro, adianto=hora) is None         # preparado antes, não repete na hora
    # Perto da meia-noite, a hora que falta passa do dia: os horários de hoje já estão todos vencidos.
    ultimo = _as(asv.planejar(CONFIG, "2026-10-05")[-1])
    assert asv.decidir_envio(CONFIG, _as("23:30"), adianto=hora) == ultimo
    db.salvar_config("shopee_video", {"edicao_ligada": True})
    monkeypatch.setattr(asv.espera, "pode_esperar", lambda: True)
    assert asv.adianto_do_claude("autorais") == hora
    monkeypatch.setattr(asv.espera, "pode_esperar", lambda: False)
    assert not asv.adianto_do_claude("autorais")


def test_pausado_pula_os_horarios_e_retomar_nao_solta_tudo():
    pausado = {**CONFIG, "pausado": True}
    assert asv.decidir_envio(pausado, _as("21:00")) is None
    assert asv.decidir_envio(CONFIG, _as("21:00")) is None                   # retomou: nada acumulado
    ultimo = asv.planejar(CONFIG, "2026-10-05")[-1]
    if ultimo > "21:00":
        assert asv.decidir_envio(CONFIG, _as(ultimo)) == _as(ultimo)


def test_dia_novo_tem_plano_novo():
    asv.decidir_envio(CONFIG, _as("23:00"))
    estado = asv.estado_do_dia(CONFIG, _as("10:00", dia=6))
    assert estado["data"] == "2026-10-06" and estado["feitos"] == 0


# --- Qual vídeo ---

def _fila(*itens):
    inserir("CREATE TABLE IF NOT EXISTS fila_autorais (id_unico TEXT PRIMARY KEY, legenda TEXT, "
            "caminho_arquivo TEXT, data_captura TEXT)")
    for id_unico, legenda, arquivo, data in itens:
        if arquivo and not arquivo.startswith("sumiu"):
            with open(arquivo, "wb") as f:
                f.write(b"video")
        inserir("INSERT INTO fila_autorais VALUES (?, ?, ?, ?)", id_unico, legenda, arquivo, data)


LEGENDA = "<b>Garrafa Térmica 🧊</b>\n\n🔗 <b>Link do Produto:</b>\nhttps://s.shopee.com.br/abc\n\n<i>#Casa</i>"


def test_proximo_video_e_o_mais_novo_com_arquivo_e_link_ainda_nao_mandado():
    assert asv.proximo_video() is None
    _fila(("velho", LEGENDA, "archive/velho.mp4", "2026-10-01 10:00"),
          ("sem_arquivo", LEGENDA, "sumiu.mp4", "2026-10-04 10:00"),
          ("sem_link", "<b>X</b> sem link", "archive/sem_link.mp4", "2026-10-03 10:00"),
          ("novo", LEGENDA, "archive/novo.mp4", "2026-10-02 10:00"))
    video = asv.proximo_video()
    assert video == {"id": "novo", "arquivo": "archive/novo.mp4", "link": "https://s.shopee.com.br/abc",
                     "nome": "Garrafa Térmica 🧊"}
    asv.registrar("novo", "enviado")
    assert asv.proximo_video()["id"] == "velho"
    asv.registrar("velho", "violacao", "marca")
    assert asv.proximo_video() is None


def test_conta_so_os_mandados_de_hoje():
    asv.registrar("a", "enviado", agora=_as("14:00"))
    asv.registrar("b", "violacao", "x", agora=_as("15:00"))
    asv.registrar("c", "enviado", agora=_as("14:00", dia=4))
    assert asv.enviados_hoje(_as("20:00")) == 1


# --- Texto da IA ---

def test_prompt_leva_as_regras_do_gem_e_as_diretrizes():
    prompt = asv.montar_prompt("Garrafa Térmica")
    assert "entre 130 e 150 caracteres" in prompt and "entre 400 e 450 caracteres" in prompt
    assert "Stanley" in prompt and "violacao" in prompt
    assert "Garrafa Térmica" in prompt
    assert "**Integridade.**" in prompt and "Só entram os produtos que o criador vinculou" in prompt


def test_o_titulo_pede_as_palavras_da_busca_no_nome_e_nas_hashtags_sem_marca():
    # Escolha do Rafael (29/11/2026, P341): a IA escolhe as palavras que o comprador busca, sem copiar o nome do post,
    # e as hashtags seguem as regras de marca de sempre. O resto do título fica como antes.
    for prompt in (asv.montar_prompt("Potes de vidro"), asv.montar_prompt(leves=True),
                   asv.montar_prompt("Potes de vidro", cupom="o frete grátis do vídeo")):
        assert asv.BUSCA_NO_TITULO in prompt
        titulo, pedido = prompt.index('"titulo": o Título'), prompt.index("Escolha as palavras")
        assert titulo < pedido < prompt.index('"comentario": uma')
        assert "entre 130 e 150 caracteres" in prompt and "Stanley" in prompt
    busca = asv.BUSCA_NO_TITULO
    assert "as palavras certas que o comprador digita para achar este produto" in busca
    assert "pelo que o vídeo mostra" in busca and "só ajuda a identificar o produto" in busca
    for regra in ("marca", "logo", "personagem", "nome de loja", "termo genérico"):
        assert regra in busca
    # 26/12/2026: um liquidificador foi com #utilidades, #oferta e #shopee, e os vestidos, com #estilo e #elegancia.
    for vazia in ("#estilo", "#elegancia", "#utilidades", "#oferta", "#shopee"):
        assert vazia in busca[busca.index("serve para qualquer produto"):]
    assert "{" not in busca and "}" not in busca


def test_le_o_json_da_ia_mesmo_com_texto_em_volta():
    texto = ('```json\n{"violacao": false, "motivo": "", "titulo": "Garrafa Térmica 🧊 #garrafa", '
             '"comentario": "Mantém gelado o dia todo #casa"}\n```')
    assert asv.ler_resposta(texto) == {"violacao": False, "motivo": "", "feito_por_ia": False, "sinal_ia": "",
                                       "bebida_alcoolica": False, "em_uso": None, "rosto": None, "logo": None, "mostra": "",
                                       "titulo": "Garrafa Térmica 🧊 #garrafa",
                                       "comentario": "Mantém gelado o dia todo #casa"}
    assert asv.ler_resposta("não sei") is None
    assert asv.ler_resposta("{quebrado") is None
    assert asv.ler_resposta('{"violacao": true, "motivo": "marca no vídeo"}')["violacao"] is True
    # Rótulo de IA (escolha do Rafael, 24/10, P8): só o true de verdade liga; "talvez" fica desligado.
    ia = asv.ler_resposta('{"feito_por_ia": true, "sinal_ia": "avatar falando com voz sintética", "titulo": "x"}')
    assert ia["feito_por_ia"] is True and ia["sinal_ia"] == "avatar falando com voz sintética"
    assert asv.ler_resposta('{"feito_por_ia": "talvez", "titulo": "x"}')["feito_por_ia"] is False
    assert "feito_por_ia" in asv.montar_prompt() and "na dúvida, false" in asv.montar_prompt()
    # Visto em 24/10: produto "artificial" no nome não faz o vídeo filmado ser de IA.
    assert "nunca o nome do produto" in asv.montar_prompt()


def test_titulo_comprido_perde_palavras_do_fim_sem_cortar_no_meio():
    titulo = "Garrafa Térmica 🧊 " + " ".join(f"#hashtag{i}" for i in range(30))
    encaixado = asv.encaixar_titulo(titulo)
    assert asv.tamanho_no_app(encaixado) <= 150 and titulo.startswith(encaixado)
    assert titulo[len(encaixado)] == " "
    assert asv.encaixar_titulo("curto   demais") == "curto demais"


def test_titulo_conta_como_o_contador_do_app_com_emoji_valendo_2():
    # No Motorola (23/10), "Teste 💡 ok 👗 fim ✨" (18 caracteres) apareceu como 20/150: um
    # título de 150 com emojis desses passava do limite do campo da legenda.
    assert asv.tamanho_no_app("Teste 💡 ok 👗 fim ✨") == 20
    titulo = "Luminária 💡 de Mesa 👗 " + "palavra " * 30
    encaixado = asv.encaixar_titulo(titulo)
    assert len(encaixado) < 150 and asv.tamanho_no_app(encaixado) <= 150
    assert titulo.startswith(encaixado) and titulo[len(encaixado)] == " "
    assert asv.tamanho_no_app(asv.encaixar_titulo("💡" * 100)) == 150


# --- Produtos ---

def test_ordem_dos_produtos_menor_preco_e_no_empate_maior_comissao():
    produtos = [{"nome": "A", "preco": 30.0, "comissao": 5.0}, {"nome": "B", "preco": 20.0, "comissao": 1.0},
                {"nome": "C", "preco": 30.0, "comissao": 9.0}]
    assert [p["nome"] for p in asv.ordenar_produtos(produtos)] == ["B", "C", "A"]


def test_produtos_de_um_link_de_produto_vem_da_api(monkeypatch):
    async def converter(link):
        return "https://shopee.com.br/opaanlp/11/22"

    async def consultar(loja, item):
        assert (loja, item) == ("11", "22")
        return {"nome": "Garrafa", "preco": 19.9, "comissao": 8.0}

    monkeypatch.setattr(asv.api_shopee, "link_para_converter", converter)
    monkeypatch.setattr(asv, "_consultar_produto", consultar)
    produtos, link = rodar(asv.produtos_do_link("https://s.shopee.com.br/abc"))
    # O item vai junto: o vídeo mandado guarda o produto, e o Postei ✅ o conta como postado (P166 1).
    assert produtos == [{"nome": "Garrafa", "preco": 19.9, "comissao": 8.0, "item": "22"}]
    assert link == "https://s.shopee.com.br/abc"


def test_link_de_video_nao_tem_produtos_na_api(monkeypatch):
    async def converter(link):
        return "https://sv.shopee.com.br/share-video/abc?share_obj=1"

    async def consultar(loja, item):
        raise AssertionError("não devia consultar")

    monkeypatch.setattr(asv.api_shopee, "link_para_converter", converter)
    monkeypatch.setattr(asv, "_consultar_produto", consultar)
    assert rodar(asv.produtos_do_link("https://s.shopee.com.br/v")) == ([], "https://s.shopee.com.br/v")


# --- Mensagem ---

TEXTOS = {"violacao": False, "motivo": "", "titulo": "Copo <Térmico> 🧊 #copo", "comentario": "Gelado & bom #casa"}


def test_o_video_feito_por_ia_lembra_do_rotulo_nos_passos():
    # 23/12/2026: um vídeo de grupo feito por IA chegaria a ele sem dizer nada do rótulo, que a Shopee cobra (P8).
    produtos = [{"nome": "Copo", "preco": 30.0, "comissao": 10.0}]
    rotulo = "ligue o Rótulo de conteúdo gerado por IA"
    assert rotulo not in asv.montar_mensagem(TEXTOS, produtos, "https://s")
    de_ia = asv.montar_mensagem(dict(TEXTOS, feito_por_ia=True), produtos, "https://s")
    assert "🤖 <b>Vídeo feito por IA:</b>" in de_ia and de_ia.count(rotulo) == 1
    narrado = asv.montar_mensagem(dict(TEXTOS, feito_por_ia=True), produtos, "https://s", narrado=True)
    assert "🎙️ <b>Narração por voz de IA:</b>" in narrado and narrado.count(rotulo) == 1
    assert "🤖" in asv.montar_mensagem(dict(TEXTOS, feito_por_ia=True), produtos, "https://s", amigo="Ana")


def test_mensagem_com_produto_tem_titulo_e_comentario_para_copiar():
    texto = asv.montar_mensagem(TEXTOS, [{"nome": "Copo & Tampa", "preco": 19.9, "comissao": 8.0}],
                                "https://s.shopee.com.br/abc")
    assert "<code>Copo &lt;Térmico&gt; 🧊 #copo</code>" in texto
    assert "<code>Gelado &amp; bom #casa</code>" in texto
    assert "Copo &amp; Tampa: R$ 19,90, comissão 8%" in texto
    assert "https://s.shopee.com.br/abc" in texto and "Postar vídeo" in texto
    assert "Minhas Curtidas" in texto and "busque pelo nome" not in texto
    assert len(texto) <= 4096


def test_mensagem_vem_em_passos_com_o_produto_antes_da_postagem():
    # Salvar o vídeo e depois favoritar: abrir o link do produto no meio da postagem faz
    # a Shopee perder o que já foi feito.
    for produtos in ([{"nome": "Copo", "preco": 19.9, "comissao": 8.0}], []):
        texto = asv.montar_mensagem(TEXTOS, produtos, "https://s.shopee.com.br/abc")
        passos = ["1️⃣ <b>Salve o vídeo", "2️⃣ <b>Favorite", "https://s.shopee.com.br/abc", "3️⃣ <b>Poste",
                  "<code>Copo &lt;Térmico", "Minhas Curtidas", "4️⃣ <b>Depois de postar", "<code>Gelado"]
        posicoes = [texto.index(p) for p in passos]
        assert posicoes == sorted(posicoes), produtos


def test_mensagem_de_video_manda_ver_os_produtos_do_criador():
    texto = asv.montar_mensagem(TEXTOS, [], "https://s.shopee.com.br/v")
    assert "os que o criador vinculou" in texto and "menor preço primeiro" in texto


def test_mensagem_lembra_de_desligar_a_reutilizacao_no_privado_e_no_grupo():
    # P409 1: o app abre a chave Permitir a reutilização ligada, e quem posta à mão a desliga antes do Postar,
    # como o robô faz nos posts dele (P408 1). O lembrete fica entre o passo de postar e o comentário.
    for amigo in ("", "<a href='tg://user?id=1'>Ana</a>"):
        texto = asv.montar_mensagem(TEXTOS, [{"nome": "Copo", "preco": 19.9, "comissao": 8.0}],
                                    "https://s.shopee.com.br/abc", amigo=amigo)
        assert asv.LEMBRETE_DA_REUTILIZACAO in texto, amigo
        assert (texto.index("3️⃣ <b>Poste") < texto.index("Permitir a reutilização")
                < texto.index("4️⃣ <b>Depois de postar")), amigo


def test_mensagem_mostra_o_titulo_curto():
    curto = asv.montar_mensagem(TEXTOS, [], "https://s.shopee.com.br/v")
    # O tamanho como o contador do app (o 🧊 vale 2), para bater com o x/150 da legenda.
    assert f"({asv.tamanho_no_app(TEXTOS['titulo'])} caracteres, abaixo de {asv.TITULO_MIN} ⚠️;" in curto
    certo = asv.montar_mensagem({**TEXTOS, "titulo": "x" * asv.TITULO_MIN}, [], "https://s.shopee.com.br/v")
    assert f"({asv.TITULO_MIN} caracteres;" in certo and "abaixo de" not in certo


# --- O título e o anúncio do produto ---

@pytest.mark.parametrize("titulo, anuncio, certo", [
    # Vistos em 21/12/2026, nas mensagens com os passos: os dois anúncios são de vestido longo.
    ("Vestido Midi Elegante com Babados e Manga Franzida ✨👗 #vestido #vestidomidi #vestidoelegante",
     "Vestido Feminino Longo Mullet Assimétrico Babados Manga Curta Flare",
     "Vestido Longo Elegante com Babados e Manga Franzida ✨👗 #vestido #vestidolongo #vestidoelegante"),
    ("Vestido Midi Elegante 👗 #vestido #vestidomidi #vestidos #VestidoMidi #estilo", "Vestido Longo Feminino Fenda",
     "Vestido Longo Elegante 👗 #vestido #vestidolongo #vestidos #estilo"),
    ("Saia midi plissada, manga curta #saiamidi", "Saia Longa, Plissada", "Saia longa plissada, manga curta #saialonga"),
    # O comprimento da manga e o do cabo não são o da roupa, e o anúncio que diz dois não escolhe nenhum.
    ("Vestido Midi #vestidomidi", "Vestido Midi Manga Longa", "Vestido Midi #vestidomidi"),
    ("Vestido Midi #vestidomidi", "Vestido Longo ou Midi", "Vestido Midi #vestidomidi"),
    ("Mini Processador #miniprocessador", "Mini Processador Cabo Longo", "Mini Processador #miniprocessador"),
    ("Vestido Midi", "Vestido de Festa", "Vestido Midi"), ("Copo", "", "Copo")])
def test_o_comprimento_da_roupa_no_titulo_e_o_do_anuncio(titulo, anuncio, certo):
    assert asv.com_o_comprimento_do_anuncio(titulo, anuncio) == certo


def test_hashtag_repetida_sai_do_titulo():
    assert asv.sem_hashtag_repetida("Copo 🥤 #copo #Copo #térmico #termico #copos") == "Copo 🥤 #copo #térmico #copos"


@pytest.mark.parametrize("titulo, anuncio, certo", [
    # 23/12/2026: o título da air fryer foi com "Eletrica".
    ("Fritadeira Eletrica Digital 🍳 #airfryer #eletrica", "", "Fritadeira Elétrica Digital 🍳 #airfryer #eletrica"),
    ("SANDALIA com No e oculos, da marmore 👡 #sandalia", "", "SANDÁLIA com No e óculos, da mármore 👡 #sandalia"),
    # 24/12/2026: o do livro foi com "Financas", e o anúncio não tinha a palavra.
    ("Livro de Financas Pessoais 📚 #financas", "Livro Edição de 20 Anos", "Livro de Finanças Pessoais 📚 #financas"),
    ("Garrafa de Aco Inox, Mascara e Cafe", "", "Garrafa de Aço Inox, Máscara e Café"),
    # O anúncio ensina a palavra que a lista não tem; a curta (e, para, no) nunca muda por causa dele.
    ("Pinca de Sobrancelha e Espelho #pinca", "Pinça de Sobrancelha é Aço", "Pinça de Sobrancelha e Espelho #pinca"),
    ("Pratica e Bonita, a la carte", "Kit Lã", "Pratica e Bonita, a la carte"),
    ("Relógio Térmico 🕰️ #relogio", "Relogio", "Relógio Térmico 🕰️ #relogio"), ("", "x", ""), (None, "", "")])
def test_o_nome_do_titulo_vai_com_o_acento(titulo, anuncio, certo):
    assert asv.com_os_acentos(titulo, anuncio) == certo


@pytest.mark.parametrize("titulo, anuncio, certo", [
    # 26/12/2026: "#piscinaesinfatil" numa piscina, com a certa já no título; e "#diadasmaes" em dezembro.
    ("Piscina Inflável Infantil com Cobertura 🌊 #piscina #piscinainfantil #piscinaesinfatil #verao", "Piscina Cogumelo 45L",
     "Piscina Inflável Infantil com Cobertura 🌊 #piscina #piscinainfantil #verao"),
    ("Biquíni Cortininha com Bojo 👙 #biquini #diadasmaes #praia #halloween", "", "Biquíni Cortininha com Bojo 👙 #biquini #praia"),
    ("Ventilador Dobrável com Controle 🌬️ #ventiladordobravle #casa", "", "Ventilador Dobrável com Controle 🌬️ #ventiladordobravel #casa"),
    # A de uma data perto fica, e a do produto que é dela também.
    ("Taça de Cristal 🥂 #anonovo #reveillon #volta", "", "Taça de Cristal 🥂 #anonovo #reveillon #volta"),
    ("Fantasia de Coelho 🐰 #pascoa #fantasia", "Fantasia Infantil Coelho da Páscoa", "Fantasia de Coelho 🐰 #pascoa #fantasia"),
    # O plural, o feminino, a palavra de ligação e a outra palavra parecida não são erro.
    ("Sapato e Tênis Feminino 👟 #sapatenis #tenisfeminina #sapatosfemininos #sapatosdetenis #modafeminina", "",
     "Sapato e Tênis Feminino 👟 #sapatenis #tenisfeminina #sapatosfemininos #sapatosdetenis #modafeminina"),
    ("Copo 500ml #copo500ml #natalia #naturalidade", "", "Copo 500ml #copo500ml #natalia #naturalidade"), ("", "", "")])
def test_a_hashtag_errada_ou_de_uma_data_longe_nao_vai_no_titulo(titulo, anuncio, certo):
    assert asv.com_as_hashtags_certas(titulo, anuncio, datetime(2026, 12, 26, 12, 0)) == certo


def test_o_titulo_da_ia_passa_pela_conferencia_das_hashtags(monkeypatch):
    async def analisar(arquivo, pedido):
        assert '"mostra"' in pedido
        return ('{"titulo": "Ventilador Dobrável com Controle 🌬️ #ventiladordobravle #casa", "comentario": "Leve já", '
                '"mostra": "ventilador de pé que\\n dobra ao meio, com controle"}')
    monkeypatch.setattr(asv.api_gemini, "analisar_video_gemini", analisar)
    textos = rodar(asv.gerar_textos("v.mp4", "Ventilador Portátil De Mão"))
    assert textos["titulo"] == "Ventilador Dobrável com Controle 🌬️ #ventiladordobravel #casa"
    assert textos["mostra"] == "ventilador de pé que dobra ao meio, com controle"
    assert consultar("SELECT resultado, detalhe FROM registro_processos WHERE processo = ?", asv.PROCESSO_DAS_HASHTAGS) == (
        "corrigidas", "0 de data longe, 1 escrita(s) errado")
    assert asv.ler_resposta('{"titulo": "x"}')["mostra"] == "" and len(asv.ler_resposta('{"mostra": "' + "a" * 900 + '"}')["mostra"]) == 200


def test_o_comentario_para_colar_sabe_o_que_o_video_mostra(monkeypatch):
    # 26/12/2026: um ventilador de pé que dobra ganhou "cabe na bolsa", pelo "portátil de mão" do anúncio.
    import interacoes_shopee_video as interacoes
    pedidos = []

    async def gerar_proprio(produto="", titulo="", anteriores=(), **mais):
        pedidos.append(mais)
        return "Dobra e guarda em qualquer canto!"
    monkeypatch.setattr(interacoes, "gerar_proprio", gerar_proprio)
    rodar(asv.comentario_curto("Ventilador Portátil De Mão", "Ventilador", mostra="ventilador de pé que dobra ao meio"))
    rodar(asv.comentario_curto("Ventilador Portátil De Mão", "Ventilador"))
    assert pedidos == [{"mostra": "ventilador de pé que dobra ao meio"}, {}]


def test_o_titulo_que_a_ia_escreve_ja_vem_com_o_acento_e_do_mesmo_tamanho():
    textos = asv.ler_resposta('{"titulo": "Caixa Termica Portatil 🥤 #caixatermica #cooler", "comentario": "Leve já"}')
    assert textos["titulo"] == "Caixa Térmica Portátil 🥤 #caixatermica #cooler"
    assert all(asv._sem_acento(certa) == sem and certa != sem and certa == asv.unicodedata.normalize("NFC", certa)
               and len(certa) == len(sem) for sem, certa in asv.COM_ACENTO.items())
    assert asv.ler_resposta('{"titulo": "Copo #copo #copo"}')["titulo"] == "Copo #copo"


def test_o_anuncio_do_produto_vai_no_pedido_do_titulo(monkeypatch):
    pedidos = []

    async def ia(arquivo, pedido):
        pedidos.append(pedido)
        return json.dumps({"titulo": "Vestido Midi 👗 #vestidomidi " + "x" * 110, "comentario": "c"})
    monkeypatch.setattr(asv.api_gemini, "analisar_video_gemini", ia)
    textos = rodar(asv.textos_do_video("v.mp4", "Vestido lindo", anuncio="Vestido  Longo de Festa"))
    assert textos["titulo"].startswith("Vestido Longo 👗 #vestidolongo")
    assert "é este anúncio da Shopee: \"Vestido Longo de Festa\"" in pedidos[0] and "nenhuma repetida" in pedidos[0]
    assert "este anúncio da Shopee" not in asv.montar_prompt("Vestido lindo")
    assert consultar("SELECT COUNT(*) FROM registro_processos WHERE processo = ?", asv.PROCESSO_DO_TITULO)[0] >= 1


def test_na_hora_o_comentario_e_escrito_junto_com_a_edicao(monkeypatch):
    # O comentário para colar esperava o fim da edição e atrasava o vídeo pedido na hora (P447 1).
    import threading

    import edicao_video
    escrito, ordem, anuncios = threading.Event(), [], []
    bot = _com_edicao(monkeypatch, [], [])

    async def textos_do_video(arquivo, nome="", anuncio="", **_k):
        anuncios.append(anuncio)
        return dict(TEXTOS)

    async def comentario_curto(produto, titulo, cupom="", com_minimo=None, mostra=""):
        ordem.append("comentário")
        escrito.set()
        return "Esse vale a pena!"

    def editar_para_postar(video, foto, destino, produto="", avisos=False, **_opcoes):
        ordem.append("junto" if escrito.wait(3) else "sozinha")
        with open(destino, "wb") as arquivo:
            arquivo.write(b"editado")
        return "", edicao_video.COM_LEGENDAS, ""

    monkeypatch.setattr(asv, "textos_do_video", textos_do_video)
    monkeypatch.setattr(asv, "comentario_curto", comentario_curto)
    monkeypatch.setattr(edicao_video, "editar_para_postar", editar_para_postar)
    _fila(("novo", LEGENDA, "archive/novo.mp4", "2026-10-02 10:00"))
    assert rodar(asv.preparar_e_enviar(bot, 42, na_hora=True)) == asv.MANDADO_NO_PRIVADO
    assert ordem == ["comentário", "junto"] and anuncios == ["Garrafa"]         # e nem é pedido de novo no fim
    assert "Esse vale a pena!" in bot.mensagens[-1][1]


# --- Título fora do tamanho ---

def _respostas(monkeypatch, *respostas):
    chamadas = []

    async def gerar(arquivo, nome="", leves=False, **_k):
        chamadas.append(arquivo)
        return respostas[len(chamadas) - 1]

    monkeypatch.setattr(asv, "gerar_textos", gerar)
    return chamadas


def _com_titulo(tamanho, **extra):
    return {**TEXTOS, "titulo": "t" * tamanho, **extra}


def test_titulo_no_tamanho_pede_a_ia_uma_vez_so(monkeypatch):
    chamadas = _respostas(monkeypatch, _com_titulo(asv.TITULO_MIN))
    assert rodar(asv.textos_do_video("v.mp4"))["titulo"] == "t" * asv.TITULO_MIN
    assert len(chamadas) == 1


def test_titulo_curto_pede_de_novo_e_fica_com_o_mais_longo(monkeypatch):
    chamadas = _respostas(monkeypatch, _com_titulo(115), _com_titulo(140))
    assert len(rodar(asv.textos_do_video("v.mp4"))["titulo"]) == 140 and len(chamadas) == 2

    _respostas(monkeypatch, _com_titulo(120), _com_titulo(100))
    assert len(rodar(asv.textos_do_video("v.mp4"))["titulo"]) == 120

    _respostas(monkeypatch, _com_titulo(120), None)                       # a IA não respondeu de novo
    assert len(rodar(asv.textos_do_video("v.mp4"))["titulo"]) == 120


TAGS_DO_CABELO = "#cabelo #cuidadoscapilares #kitcapilar"
TITULO_COMPRIDO = "Kit completo para cuidar do cabelo em casa, com shampoo, máscara e tônico na mesma caixa. "


def test_titulo_que_promete_e_pedido_de_novo(monkeypatch):
    # O vídeo de um kit de cabelo, na amostra de 24/12/2026: "Meu cabelo parou de cair no banho" na tela. O título é o texto do post.
    def com(titulo):
        return dict(_com_titulo(0), titulo=titulo)
    promete = com(f"{TITULO_COMPRIDO}Faz o cabelo crescer! {TAGS_DO_CABELO}")
    serve = com(f"{TITULO_COMPRIDO}Olha que caixa linda! {TAGS_DO_CABELO}")
    assert asv.tamanho_no_app(promete["titulo"]) >= asv.TITULO_MIN
    chamadas = _respostas(monkeypatch, promete, serve)
    assert rodar(asv.textos_do_video("v.mp4", "Kit Capilar"))["titulo"] == serve["titulo"] and len(chamadas) == 2
    # Prometendo de novo, a frase da promessa sai, e o resto do título fica.
    _respostas(monkeypatch, promete, promete)
    assert rodar(asv.textos_do_video("v.mp4", "Kit Capilar"))["titulo"] == f"{TITULO_COMPRIDO}{TAGS_DO_CABELO}"
    # O que o produto faz pelo nome dele não é promessa: vai na 1ª.
    chamadas = _respostas(monkeypatch, com("Massageador de pescoço que massageia de verdade " + "a" * asv.TITULO_MIN))
    rodar(asv.textos_do_video("v.mp4", "Massageador de Pescoço"))
    assert len(chamadas) == 1
    with asv.db.conexao() as con:
        anotados = [linha[0] for linha in con.execute("SELECT resultado FROM registro_processos WHERE processo = ? ORDER BY rowid",
                                                      (asv.PROCESSO_DA_PROMESSA_NO_TITULO,))]
    assert anotados == ["outro título", "a frase da promessa saiu"]
    assert asv.sem_a_promessa(f"Faz o cabelo crescer {TAGS_DO_CABELO}") == f"Faz o cabelo crescer {TAGS_DO_CABELO}"


def test_titulo_curto_com_violacao_na_segunda_resposta_pula(monkeypatch):
    _respostas(monkeypatch, _com_titulo(115), _com_titulo(100, violacao=True, motivo="marca"))
    assert rodar(asv.textos_do_video("v.mp4"))["violacao"] is True


def test_violacao_ou_ia_sem_resposta_nao_pede_de_novo(monkeypatch):
    for primeira in (None, _com_titulo(50, violacao=True)):
        chamadas = _respostas(monkeypatch, primeira)
        assert rodar(asv.textos_do_video("v.mp4")) == primeira and len(chamadas) == 1


RECUSADO = ("Todos os modelos da cascata falharam → gemini-x: VAZIO "
            "(block_reason=<BlockedReason.PROHIBITED_CONTENT: 'PROHIBITED_CONTENT'>)")


def test_recusado_pelo_conteudo_pede_de_novo_com_as_regras_em_palavras_leves(monkeypatch):
    # Escolha do Rafael (P28): o Google recusou o título de vídeos comuns por causa das palavras
    # fortes das diretrizes; só nessa hora, mais um pedido com as mesmas regras em palavras leves.
    pedidos = []
    respostas = iter([None, _com_titulo(asv.TITULO_MIN)])

    async def gerar(arquivo, nome="", leves=False, **_k):
        pedidos.append(leves)
        resposta = next(respostas)
        asv.api_gemini.ULTIMO_ERRO_IA = None if resposta else RECUSADO
        return resposta

    monkeypatch.setattr(asv, "gerar_textos", gerar)
    monkeypatch.setattr(asv.api_gemini, "ULTIMA_RECUSA", {"codigos": ["PROHIBITED_CONTENT"], "categorias": []})
    textos = rodar(asv.textos_do_video("v.mp4"))
    assert pedidos == [False, True] and textos["regras_leves"] is True
    assert asv.ULTIMA_RECUSA == {"codigos": ["PROHIBITED_CONTENT"], "categorias": [], "leves": "passou"}

    # Recusado de novo: sem texto, e o motivo do Google continua para quem pediu.
    pedidos = []

    async def recusa_sempre(arquivo, nome="", leves=False, **_k):
        pedidos.append(leves)
        asv.api_gemini.ULTIMO_ERRO_IA = RECUSADO
        return None

    monkeypatch.setattr(asv, "gerar_textos", recusa_sempre)
    assert rodar(asv.textos_do_video("v.mp4")) is None and pedidos == [False, True]
    assert asv.recusado_pelo_conteudo() and asv.ULTIMA_RECUSA["leves"] == "recusado de novo"

    # Sem recusa do Google, nada para avisar.
    _respostas(monkeypatch, _com_titulo(asv.TITULO_MIN))
    rodar(asv.textos_do_video("v.mp4"))
    assert asv.ULTIMA_RECUSA is None


def test_aviso_da_recusa_diz_o_produto_o_que_o_google_disse_e_o_pedido_leve():
    texto = asv.texto_da_recusa({"codigos": ["PROHIBITED_CONTENT"], "leves": "passou",
                                 "categorias": [("HARM_CATEGORY_SEXUALLY_EXPLICIT", "MEDIUM")]}, "Máscara de Cílios")
    assert "Produto: Máscara de Cílios" in texto and "conteúdo proibido (o Google não diz qual parte)" in texto
    assert "sexual (médio)" in texto and "passou ✅" in texto
    texto = asv.texto_da_recusa({"codigos": [], "leves": "sem resposta"})
    assert "não identificado" in texto and "sem código" in texto and "Categorias" not in texto
    assert "não respondeu" in texto


def test_regras_em_palavras_leves_sao_as_mesmas_sem_as_palavras_fortes():
    normal, leves = asv.ler_diretrizes(), asv.ler_diretrizes(leves=True)
    fortes = ("nud", "sex", "infantil", "menor", "íntim", "fetiche", "suicíd", "automutila", "abuso",
              "terroris", "violênc", "mortos", "ferid")
    assert [f for f in fortes if f in normal.casefold()]
    assert not [f for f in fortes if f in leves.casefold()]
    regras = re.compile(r"^\s*(\d+)\. \*\*", re.M)
    assert regras.findall(leves) == regras.findall(normal) and len(regras.findall(normal)) == 15
    assert asv.ler_diretrizes(leves=True) in asv.montar_prompt(leves=True)
    assert normal in asv.montar_prompt()


def test_a_lista_dos_produtos_proibidos_vai_no_pedido_do_titulo_e_a_quem_escolhe_o_produto():
    # A Política de Produtos Proibidos e Restritos na Shopee Video (Central de Ajuda do Afiliado, lida em 23/12/2026):
    # a IA que vê cada vídeo recebe a lista nas diretrizes, e a escolha do produto do vídeo de IA, numa linha só.
    pedido, lista = " ".join(asv.montar_prompt().split()), asv.produtos_proibidos()
    for produto in ("planta de verdade", "isqueiro", "canivete", "câmera ou gravador escondidos", "lente de contato",
                    "remédio, também o de venda livre", "caixa misteriosa", "livro ou curso digital"):
        assert produto in pedido and produto in lista
    # Só o produto vendido conta, e o que só lembra um deles pode ir.
    assert "Vale para o produto vendido no vídeo, e não para o que aparece em volta dele" in pedido
    assert "O que só lembra um deles pode ir (a planta artificial" in pedido
    assert "\n" not in lista and "**" not in lista and ".;" not in lista and lista.count(";") > 20


# --- Envio ---

class Bot:
    def __init__(self):
        self.mensagens, self.videos = [], []

    async def send_message(self, chat_id, text, **kw):
        self.mensagens.append((chat_id, text))

    async def send_video(self, chat_id, video, **kw):
        self.videos.append((chat_id, os.path.basename(video.path)))


def _preparar(monkeypatch, textos):
    async def gerar(arquivo, nome="", leves=False, **_k):
        return textos

    async def produtos(link):
        return [{"nome": "Garrafa", "preco": 19.9, "comissao": 8.0}], link

    monkeypatch.setattr(asv, "gerar_textos", gerar)
    monkeypatch.setattr(asv, "produtos_do_link", produtos)
    _fila(("novo", LEGENDA, "archive/novo.mp4", "2026-10-02 10:00"))


def test_envio_manda_video_e_mensagem_e_registra(monkeypatch):
    _preparar(monkeypatch, TEXTOS)
    bot = Bot()
    assert rodar(asv.preparar_e_enviar(bot, 42, _as("14:00"))) == "postagem mandada no seu privado"
    assert bot.videos == [(42, "novo.mp4")] and "Postagem pronta" in bot.mensagens[0][1]
    assert "2️⃣ <b>Favorite o produto" in bot.mensagens[0][1]
    assert asv.enviados_hoje(_as("15:00")) == 1 and asv.proximo_video() is None


def test_violacao_pula_o_video_e_diz_o_motivo(monkeypatch):
    _preparar(monkeypatch, {**TEXTOS, "violacao": True, "motivo": "marca d'água do TikTok"})
    bot = Bot()
    assert "não há vídeo" in rodar(asv.preparar_e_enviar(bot, 42))
    assert bot.videos == [] and "violação" in bot.mensagens[0][1] and "marca d&#x27;água do TikTok" in bot.mensagens[0][1]
    assert asv.proximo_video() is None and asv.enviados_hoje() == 0


@pytest.mark.parametrize("logo", ["loja", "criador", "app"])
def test_o_video_com_o_logo_de_outro_por_cima_fica_de_lado_e_vai_o_proximo(monkeypatch, logo):
    # 24/12/2026: com 8 pontos na conta, uma punição a mais deixa o Rafael 7 dias sem postar.
    _preparar(monkeypatch, TEXTOS)
    respostas = {"com_logo.mp4": {**TEXTOS, "logo": logo}}

    async def gerar(arquivo, nome="", leves=False, **_k):
        return dict(respostas.get(os.path.basename(arquivo), TEXTOS))
    monkeypatch.setattr(asv, "gerar_textos", gerar)
    _fila(("limpo", LEGENDA, "archive/limpo.mp4", "2026-12-02 09:00"),
          ("logo", LEGENDA, "archive/com_logo.mp4", "2026-12-02 11:00"))
    bot = Bot()
    monkeypatch.setattr(asv.apelacoes, "FONTES_PROPRIAS", ())
    assert rodar(asv.preparar_e_enviar(bot, 42)) == "postagem mandada no seu privado"
    assert [nome for _para, nome in bot.videos] == ["limpo.mp4"] and len(bot.mensagens) == 1
    assert consultar("SELECT status, motivo FROM shopee_video_enviados WHERE id_unico = 'logo'") == (
        "logo_por_cima", asv.LOGOS_POR_CIMA[logo])
    assert consultar("SELECT COUNT(*), MAX(ok) FROM registro_processos WHERE processo = 'assistente: envio' "
                     "AND resultado = ?", asv.COM_LOGO) == (1, None)


@pytest.mark.parametrize("da_festa", [{"titulo": "Pote de Vidro Papai Noel 🎅 #pote"},
                                      {"mostra": "impressora de etiquetas entre presentes de Natal"}])
def test_o_video_de_uma_festa_que_passou_fica_de_lado_menos_o_que_ele_pediu(monkeypatch, da_festa):
    # Os potes de Natal quase foram ao grupo dos amigos em 28/12/2026: o anúncio só dizia "Pote de Vidro". E a impressora de etiquetas da
    # Volta às Aulas vinha com a cena cheia de enfeites.
    _preparar(monkeypatch, TEXTOS)

    async def gerar(arquivo, nome="", leves=False, **_k):
        return {**TEXTOS, **da_festa} if arquivo.endswith("natal.mp4") else dict(TEXTOS)
    monkeypatch.setattr(asv, "gerar_textos", gerar)
    depois = datetime(2026, 12, 28, 8, 0, tzinfo=asv.fuso_horario)
    _fila(("limpo", LEGENDA, "archive/limpo.mp4", "2026-12-27 09:00"), ("natal", LEGENDA, "archive/natal.mp4", "2026-12-27 11:00"))
    bot = Bot()
    assert rodar(asv.preparar_e_enviar(bot, 42, agora=depois)) == "postagem mandada no seu privado"
    assert [nome for _para, nome in bot.videos] == ["limpo.mp4"]
    assert consultar("SELECT status, motivo FROM shopee_video_enviados WHERE id_unico = 'natal'") == ("de_outra_festa", "Natal")
    assert asv.DE_OUTRA_FESTA in asv.DE_LADO and asv.DE_OUTRA_FESTA in asv.DO_PROPRIO_VIDEO
    # O produto que ele pediu pelo link vai assim mesmo.
    guardado = {"id": "pedido_1", "caminho_video": "archive/natal.mp4", "link_original": "https://s.shopee.com.br/xyz",
                "nome": "Pote de Vidro"}
    assert rodar(asv.enviar_este(bot, 42, guardado, {"valor": 5.0}, agora=depois)) == asv.MANDADO_NO_PRIVADO


def test_nos_videos_do_proprio_rafael_o_logo_por_cima_pode_ser_o_dele():
    assert asv.logo_que_tira({"logo": "criador"}, "autorais") == "" == asv.logo_que_tira({"logo": ""}, "viral")
    assert asv.logo_que_tira(None, "viral") == "" == asv.logo_que_tira({"logo": None}, "viral")
    assert asv.logo_que_tira({"logo": "criador"}, "viral") == "@ ou nome do criador"


def test_depois_da_violacao_vai_o_proximo_video_no_mesmo_horario(monkeypatch):
    # Antes, o horário acabava no aviso da violação, e o Rafael ficava sem vídeo nele.
    _preparar(monkeypatch, TEXTOS)

    async def gerar(arquivo, nome="", leves=False, **_k):
        return {**TEXTOS, "violacao": os.path.basename(arquivo) == "ruim.mp4", "motivo": "arma"}
    monkeypatch.setattr(asv, "gerar_textos", gerar)
    _fila(("bom", LEGENDA, "archive/bom.mp4", "2026-12-02 09:00"), ("ruim", LEGENDA, "archive/ruim.mp4", "2026-12-02 11:00"))
    bot = Bot()
    assert rodar(asv.preparar_e_enviar(bot, 42)) == "postagem mandada no seu privado"
    assert [nome for _para, nome in bot.videos] == ["bom.mp4"]
    assert "violação" in bot.mensagens[0][1] and "Postagem pronta" in bot.mensagens[1][1]


def test_ia_sem_resposta_pula_o_video_sem_mandar(monkeypatch):
    _preparar(monkeypatch, None)
    bot = Bot()
    assert "a IA não gerou" in rodar(asv.preparar_e_enviar(bot, 42))
    assert bot.videos == [] and bot.mensagens == [] and asv.proximo_video() is None


def test_sem_video_avisa_e_nao_chama_a_ia(monkeypatch):
    async def gerar(arquivo, nome="", leves=False, **_k):
        raise AssertionError("não devia chamar a IA")

    monkeypatch.setattr(asv, "gerar_textos", gerar)
    assert "não há vídeo" in rodar(asv.preparar_e_enviar(Bot(), 42))


def test_video_que_da_erro_e_pulado_para_nao_travar_a_fila(monkeypatch):
    _preparar(monkeypatch, TEXTOS)

    class BotQueRecusa(Bot):
        async def send_video(self, chat_id, video, **kw):
            raise RuntimeError("arquivo grande demais")

    with pytest.raises(RuntimeError):
        rodar(asv.preparar_e_enviar(BotQueRecusa(), 42))
    assert asv.proximo_video() is None


# --- Só vídeo editado (P40) ---

LEGENDA_VIDEO = LEGENDA.replace("https://s.shopee.com.br/abc", "https://s.shopee.com.br/video")


def _com_edicao(monkeypatch, conteudos, ias, editados=None):
    """
    Edição ligada, com a edição e a foto de mentira; o link de vídeo não traz produto (sem
    foto). editados recebe (foto, produto, avisos) de cada edição.
    """
    import db
    import edicao_video
    import postador_shopee_video as ps
    db.salvar_config("shopee_video", {"edicao_ligada": True})

    async def gerar(arquivo, nome="", leves=False, **_k):
        ias.append(arquivo)
        return TEXTOS

    async def produtos(link):
        if "video" in link:
            return [], link
        return [{"nome": "Garrafa", "preco": 19.9, "comissao": 8.0, "imagem": "https://cf.shopee.com.br/g"}], link

    editados = [] if editados is None else editados

    def editar_para_postar(video, foto, destino, produto="", avisos=False, **_opcoes):
        editados.append((foto, produto, avisos))
        if not foto:
            return "a foto do anúncio não veio", edicao_video.SO_COM_O_EDITOR_1, ""
        with open(destino, "wb") as arquivo:
            arquivo.write(b"capa com os avisos" if avisos else b"editado com " + foto)
        return "", edicao_video.COM_LEGENDAS + (edicao_video.COM_OS_AVISOS if avisos else ""), ""

    class BotQueLe(Bot):
        async def send_video(self, chat_id, video, **kw):
            with open(video.path, "rb") as arquivo:
                conteudos.append(arquivo.read())
            await super().send_video(chat_id, video, **kw)

    monkeypatch.setattr(asv, "gerar_textos", gerar)
    monkeypatch.setattr(asv, "produtos_do_link", produtos)
    monkeypatch.setattr(ps, "baixar_foto", lambda endereco: b"foto")
    monkeypatch.setattr(edicao_video, "editar_para_postar", editar_para_postar)
    return BotQueLe()


def test_com_a_edicao_ligada_o_assistente_manda_o_video_editado(monkeypatch):
    # Pedidos do Rafael (25/10, P40): na Shopee Vídeo, só vídeo editado, também no assistente;
    # (28/10, P50) com o Editor 2, como nos rascunhos do robô: as legendas com o nome, a vantagem
    # e a chamada para o produto (sem o preço, P80).
    conteudos, ias, editados = [], [], []
    bot = _com_edicao(monkeypatch, conteudos, ias, editados)
    _fila(("novo", LEGENDA, "archive/novo.mp4", "2026-10-02 10:00"))
    assert rodar(asv.preparar_e_enviar(bot, 42)) == "postagem mandada no seu privado"
    assert conteudos == [b"editado com foto"] and "Postagem pronta" in bot.mensagens[0][1]
    assert editados == [(b"foto", "Garrafa", False)]
    assert consultar("SELECT resultado, ok FROM registro_processos WHERE processo = 'edição do vídeo: assistente'") \
        == (edicao_video.COM_LEGENDAS, 1)
    # A IA assiste ao vídeo original, sem a foto e a seta por cima.
    assert set(ias) == {"archive/novo.mp4"}


def test_com_a_edicao_ligada_o_som_e_conferido_no_video_que_vai(monkeypatch):
    # Escolha do Rafael (28/10, P55): o vídeo editado já leva a música de fundo; o lembrete da
    # música da Shopee (P48) só vem quando o vídeo que vai ainda está sem som.
    conteudos, ias = [], []
    bot = _com_edicao(monkeypatch, conteudos, ias)
    conferidos = []
    monkeypatch.setattr(asv.videos, "mudo", lambda caminho, timeout=120: conferidos.append(caminho) or False)
    _fila(("novo", LEGENDA, "archive/novo.mp4", "2026-10-02 10:00"))
    assert rodar(asv.preparar_e_enviar(bot, 42)) == "postagem mandada no seu privado"
    assert len(conferidos) == 1 and conferidos[0] != "archive/novo.mp4"
    assert "Vídeo sem som" not in bot.mensagens[-1][1]


def test_sem_o_editor_2_o_assistente_manda_com_o_editor_1_e_o_registro_anota(monkeypatch):
    # Escolha do Rafael (28/10, P51): se o Editor 2 não sai, o vídeo vai com o Editor 1, sem
    # legendas; o registro anota (como falha, para o checkup ver).
    conteudos, ias = [], []
    bot = _com_edicao(monkeypatch, conteudos, ias)

    def editar_para_postar(video, foto, destino, produto="", avisos=False, **_opcoes):
        with open(destino, "wb") as arquivo:
            arquivo.write(b"editor 1")
        return "", edicao_video.SO_COM_O_EDITOR_1, "o Editor 2 não saiu: o ffmpeg falhou"
    monkeypatch.setattr(edicao_video, "editar_para_postar", editar_para_postar)
    _fila(("novo", LEGENDA, "archive/novo.mp4", "2026-10-02 10:00"))
    assert rodar(asv.preparar_e_enviar(bot, 42)) == "postagem mandada no seu privado"
    assert conteudos == [b"editor 1"]
    assert consultar("SELECT resultado, detalhe, ok FROM registro_processos "
                     "WHERE processo = 'edição do vídeo: assistente'") == (
        edicao_video.SO_COM_O_EDITOR_1, "o Editor 2 não saiu: o ffmpeg falhou", 0)


def _sem_a_escolha_pelo_valor(monkeypatch):
    """O caminho de quando nenhum dos próximos tem oferta: vai o mais novo da fonte, um por um."""
    async def sem_ordem(*_a, **_k):
        return []
    monkeypatch.setattr(asv, "na_ordem_do_valor", sem_ordem)


def _ofertas_da_fila(monkeypatch, ofertas):
    """A fila com um vídeo por oferta, do mais novo ao mais velho, e a API com a oferta de cada um. Devolve os links pedidos."""
    pedidos = []

    async def produtos(link):
        pedidos.append(link)
        oferta = ofertas[link.rsplit("/", 1)[-1]]
        return ([{"nome": f"Produto {oferta['item']}", "imagem": "https://cf.shopee.com.br/g", **oferta}] if oferta
                else []), link

    monkeypatch.setattr(asv, "produtos_do_link", produtos)
    _fila(*((nome, LEGENDA.replace("/abc", f"/{nome}"), f"archive/{nome}.mp4", f"2026-10-02 {23 - n:02d}:00")
            for n, nome in enumerate(ofertas)))
    return pedidos


def test_o_rafael_recebe_primeiro_o_que_paga_e_vende_mais_como_no_robo(monkeypatch):
    # 22/12/2026, pela P449 1: com o celular só no curso (P448 3), quem posta é o Rafael, e o assistente mandava o mais
    # novo da fila. Agora vai o que o robô escolheria: o valor por venda vezes o peso dos vendidos, com a nota boa antes.
    import registro_processos as rp
    conteudos, ias = [], []
    bot = _com_edicao(monkeypatch, conteudos, ias)
    pedidos = _ofertas_da_fila(monkeypatch, {
        "barato": {"item": "1", "preco": 10.0, "comissao": 5.0, "vendas": 9000, "nota": 4.9},      # R$ 0,50 por venda
        "sem_nota": {"item": "2", "preco": 100.0, "comissao": 10.0, "vendas": 5000, "nota": 3.9},  # R$ 10, nota baixa
        "poucos": {"item": "3", "preco": 50.0, "comissao": 8.0, "vendas": 50, "nota": 4.8},        # R$ 4 x 1
        "video": None,                                                                              # link de vídeo
        "campeao": {"item": "4", "preco": 30.0, "comissao": 10.0, "vendas": 2000, "nota": 4.7}})   # R$ 3 x 3
    foram = []
    for _ in range(4):
        antes = len(bot.mensagens)
        assert rodar(asv.preparar_e_enviar(bot, 42)) == "postagem mandada no seu privado"
        foram.append(consultar("SELECT item FROM shopee_video_enviados WHERE status = 'enviado' "
                               "ORDER BY rowid DESC LIMIT 1")[0])
        passos = str(bot.mensagens[antes:])
        if len(foram) == 1:
            assert ("Escolhido entre os próximos 4 vídeos por pagar e vender mais: uns R$ 3,00 por venda, 2.000 "
                    "vendidos, nota 4,7.") in passos
    assert foram == ["4", "3", "2", "1"]
    # A oferta de cada link é pedida uma vez para a escolha (e mais uma no preparo do que vai).
    assert pedidos.count("https://s.shopee.com.br/video") == 1
    escolhas = rp.sequencia("shopee_video", asv.PROCESSO_DA_ESCOLHA, "2000-01-01 00:00:00")
    assert escolhas[0][2:4] == (asv.O_QUE_PAGA_MAIS, "o 5º de 5 olhado(s); 4 com oferta, 1 abaixo do mínimo; vale 3x")


def test_quando_nenhum_paga_bem_vai_o_que_paga_mais_e_os_passos_dizem():
    escolha = {"valor": 1.5, "vendas": 1234, "nota": 4.8, "entre": 6, "pouco": True}
    assert asv.linha_da_escolha(escolha) == ("💰 Entre os próximos 6 vídeos, nenhum paga bem; este é o que paga mais: uns "
                                             "R$ 1,50 por venda, 1.234 vendidos, nota 4,8.\n")
    assert "Também é um dos que mais cresceram na semana na Shopee Vídeo." in asv.linha_da_escolha(
        dict(escolha, pouco=False, tendencia=True))
    a_mais = asv.linha_da_escolha(dict(escolha, pouco=False, nota=0, epoca="Natal", mais_vendido=True, cupom=True))
    assert a_mais.endswith("1.234 vendidos. Também combina com a data que vem aí (Natal) e está entre os mais vendidos da "
                           "semana e dá para usar o cupom do vídeo.\n")
    assert asv.linha_da_escolha(dict(escolha, pouco=False, campeao=True)).endswith(
        "nota 4,8. Também já vendeu pelos seus vídeos nesta semana.\n")
    # Sem comparação (o único da fila ou o mais novo por falta de oferta), nenhuma linha.
    assert asv.linha_da_escolha(None) == asv.linha_da_escolha(dict(escolha, entre=1)) == ""


def test_a_mensagem_do_produto_caro_diz_que_a_escolha_descontou_os_pedidos_que_caem():
    # P473 1 (26/12/2026): o valor dito é o cheio, e a frase explica por que o caro não passou na frente só pelo preço.
    escolha = {"valor": 33.0, "preco": 320.0, "vendas": 1234, "nota": 4.8, "entre": 6}
    assert asv.linha_da_escolha(escolha) == (
        "💰 Escolhido entre os próximos 6 vídeos por pagar e vender mais: uns R$ 33,00 por venda, 1.234 vendidos, nota 4,8. Nesse preço, "
        "uns 6 de cada 10 pedidos são cancelados ou ficam sem pagar, e já descontei isso na escolha.\n")
    assert "cancelados" not in asv.linha_da_escolha(dict(escolha, preco=120.0))


def test_a_mensagem_diz_de_onde_o_video_veio():
    # 25/12/2026, 19h08: "Eu te perguntei pq esse do chineloq eu mandei foi gerado lá né? Mas não era no estilo de vídeo q o meu prompt
    # entregava". O chinelo tinha sido montado com a foto do anúncio, e a mensagem que voltou dos não postados não dizia.
    da_foto = "📍 <b>De onde veio:</b> montei com a foto {}, sem o Flow, porque não há vídeo {} nos grupos.\n"
    assert asv.linha_de_onde_veio("viral:comercial_1_2") == da_foto.format("do anúncio", "deste produto")
    assert asv.linha_de_onde_veio("viral:campeao_comercial_1", {"ja_vendeu": 304}) == da_foto.format("do anúncio", "novo dele")
    assert asv.linha_de_onde_veio("pedido_1", {"da_foto": "que você mandou"}) == da_foto.format("que você mandou", "deste produto")
    for ident, onde in (("viral:clone_1", "dos grupos"), ("viral:pack_12", "do pack de vídeos"), ("autorais:3", "dos seus Autorais"),
                        ("principal:4", "do Canal Afiliados"), ("publico:5", "do Grupo Público"), ("viral:campeao_7", "dos grupos")):
        assert asv.linha_de_onde_veio(ident) == f"📍 <b>De onde veio:</b> {onde}, com a nossa edição.\n"
    # Só no privado, logo embaixo do título; no grupo dos amigos, não.
    passos = asv.montar_mensagem(TEXTOS, [], "https://s.shopee.com.br/abc", id_unico="viral:comercial_1_2")
    assert passos.split("\n")[1] == da_foto.format("do anúncio", "deste produto").strip()
    assert "De onde veio" not in asv.montar_mensagem(TEXTOS, [], "https://s.shopee.com.br/abc", id_unico="viral:1", amigo="Ana")


def test_a_escolha_que_demora_nao_segura_o_video(monkeypatch):
    import registro_processos as rp
    bot = _com_edicao(monkeypatch, [], [])
    oferta = {"item": "1", "preco": 30.0, "comissao": 10.0, "vendas": 2000, "nota": 4.7}
    _ofertas_da_fila(monkeypatch, {"novo": oferta, "velho": dict(oferta, item="2", preco=300.0)})
    certa = asv._opcoes_da_escolha

    async def lenta(*pedido):
        await asv.asyncio.sleep(5)
        return await certa(*pedido)

    monkeypatch.setattr(asv, "_opcoes_da_escolha", lenta)
    monkeypatch.setattr(asv, "ESPERA_DA_ESCOLHA", 0.01)
    assert rodar(asv.preparar_e_enviar(bot, 42)) == "postagem mandada no seu privado"
    assert consultar("SELECT item FROM shopee_video_enviados WHERE status = 'enviado'") == ("1",)
    assert rp.sequencia("shopee_video", asv.PROCESSO_DA_ESCOLHA, "2000-01-01 00:00:00")[-1][2:4] == (
        asv.O_MAIS_NOVO, "a API demorou")


def test_a_ia_que_demora_nao_tira_a_escolha_pelo_valor(monkeypatch):
    # De 27 a 31/12/2026, a escolha caiu no mais novo em 7 das 16 vezes: a pergunta à IA sobre a época passava do tempo dela.
    import time
    import registro_processos as rp
    import robo_shopee_video as robo
    bot = _com_edicao(monkeypatch, [], [])
    oferta = {"item": "1", "preco": 30.0, "comissao": 10.0, "vendas": 2000, "nota": 4.7}
    _ofertas_da_fila(monkeypatch, {"novo": oferta, "velho": dict(oferta, item="2", preco=300.0)})
    perguntas = []

    def devagar(produtos, agora=None, so_guardadas=False):
        perguntas.append(so_guardadas)
        time.sleep(0 if so_guardadas else 0.5)
        return set()
    monkeypatch.setattr(robo, "so_da_festa_que_passou", devagar)
    monkeypatch.setattr(asv, "ESPERA_DOS_BONUS", 0.05)
    assert rodar(asv.preparar_e_enviar(bot, 42)) == "postagem mandada no seu privado"
    assert consultar("SELECT item FROM shopee_video_enviados WHERE status = 'enviado'") == ("2",)
    resultado, detalhe = rp.sequencia("shopee_video", asv.PROCESSO_DA_ESCOLHA, "2000-01-01 00:00:00")[-1][2:4]
    assert resultado == asv.O_QUE_PAGA_MAIS and detalhe.endswith(asv.SEM_A_IA_A_TEMPO) and perguntas[:2] == [False, True]


def test_o_produto_dos_ultimos_7_dias_so_espera_e_nao_sai_da_fonte(monkeypatch):
    # Antes, o vídeo de lado por isso saía da fonte do assistente de vez; agora a escolha só passa por ele, e ele pode ir
    # depois dos 7 dias (P307).
    bot = _com_edicao(monkeypatch, [], [])
    oferta = {"preco": 30.0, "comissao": 10.0, "vendas": 2000, "nota": 4.7}
    _ofertas_da_fila(monkeypatch, {"repetido": dict(oferta, item="22", preco=90.0), "outro": dict(oferta, item="33")})
    asv.registrar("antes", "enviado", "", item="22")
    asv.marcar_postado(asv.chave_do_envio("antes"))
    assert rodar(asv.preparar_e_enviar(bot, 42)) == "postagem mandada no seu privado"
    assert consultar("SELECT COUNT(*) FROM shopee_video_enviados WHERE status = 'ja_postado'") == (0,)
    assert asv.proximo_video()["id"] == "repetido"


def test_o_que_nao_sai_editado_fica_de_lado_e_vai_o_proximo_sem_gastar_a_ia(monkeypatch):
    _sem_a_escolha_pelo_valor(monkeypatch)
    conteudos, ias = [], []
    bot = _com_edicao(monkeypatch, conteudos, ias)
    _fila(("produto", LEGENDA, "archive/produto.mp4", "2026-10-02 09:00"),
          ("video", LEGENDA_VIDEO, "archive/video.mp4", "2026-10-02 10:00"))
    assert rodar(asv.preparar_e_enviar(bot, 42)) == "postagem mandada no seu privado"
    assert conteudos == [b"editado com foto"] and set(ias) == {"archive/produto.mp4"}
    # O de link de vídeo (sem uma foto só) ficou de lado e não volta ao assistente, mas continua na fonte do robô,
    # que abre o link de vídeo pelo Ver Produtos (P277 1: só o mandado não vai a mais ninguém).
    assert asv.proximo_video() is None and asv.enviados_hoje() == 1
    with asv.db.conexao() as con:
        assert asv.fora_da_fonte_do_robo(con) == {"produto"}
    # Sem o celular, o link de vídeo não tem a foto do anúncio: de lado, sem contar como falha
    # (28/10: o checkup cobrava 9 falhas assim) e sem tentar a edição.
    assert consultar("SELECT ok FROM registro_processos WHERE processo = 'assistente: envio' AND resultado = ?",
                     asv.SEM_PRODUTO_NO_LINK) == (None,)
    assert consultar("SELECT COUNT(*) FROM registro_processos WHERE processo = 'edição do vídeo: assistente' "
                     "AND detalhe = 'a foto do anúncio não veio'") == (0,)


def test_produto_ja_postado_fica_de_lado_e_vai_o_proximo_da_fonte(monkeypatch):
    # Escolha do Rafael (06/11, P167 1): o assistente confere o produto como o robô (P166 1). O já
    # postado (pelo robô ou marcado com Postei ✅) fica de lado, sem gastar a edição nem a IA.
    import robo_shopee_video as robo
    _sem_a_escolha_pelo_valor(monkeypatch)
    conteudos, ias = [], []
    bot = _com_edicao(monkeypatch, conteudos, ias)

    async def produtos(link):
        item = {"repetido": "22", "dorobo": "44"}.get(link.rsplit("/", 1)[-1], "33")
        return [{"nome": "Garrafa", "preco": 19.9, "comissao": 8.0, "imagem": "https://cf.shopee.com.br/g",
                 "item": item}], link

    monkeypatch.setattr(asv, "produtos_do_link", produtos)
    _fila(("novo", LEGENDA, "archive/novo.mp4", "2026-10-02 09:00"),
          ("dorobo", LEGENDA.replace("/abc", "/dorobo"), "archive/dorobo.mp4", "2026-10-02 10:00"),
          ("repetido", LEGENDA.replace("/abc", "/repetido"), "archive/repetido.mp4", "2026-10-02 11:00"))
    asv.registrar("antes", "enviado", "", item="22")
    asv.marcar_postado(asv.chave_do_envio("antes"))
    postado = robo.criar("video:9", None)
    robo.atualizar(postado, estado="postado", itens_do_video=["44"])
    assert asv.produtos_ja_postados() == {"22", "44"}
    assert rodar(asv.preparar_e_enviar(bot, 42)) == "postagem mandada no seu privado"
    assert set(ias) == {"archive/novo.mp4"} and len(conteudos) == 1
    assert consultar("SELECT COUNT(*) FROM shopee_video_enviados WHERE status = 'ja_postado' AND motivo = ?",
                     asv.JA_POSTADO) == (2,)
    assert consultar("SELECT COUNT(*), MAX(ok) FROM registro_processos WHERE processo = 'assistente: envio' "
                     "AND resultado = ?", asv.JA_POSTADO) == (2, None)
    # O registro diz onde estava o produto de cada vídeo de lado, como no robô.
    linhas = robo.registro_processos.sequencia("shopee_video", robo.PROCESSO_DO_JA_POSTADO, "2000-01-01 00:00:00")
    assert sorted((r[2], r[3]) for r in linhas) == sorted([(robo.ONDE_JA_FOI["postado"], "assistente"),
                                                         (robo.POSTEI_NO_ASSISTENTE, "assistente")])
    # O vídeo de lado não volta.
    assert asv.proximo_video() is None


def test_produto_postado_ha_7_dias_volta_no_assistente(monkeypatch):
    # P307: o produto marcado com Postei ✅ há 7 dias ou mais volta em outro vídeo; a 6 dias, ainda não.
    from datetime import datetime
    conteudos, ias = [], []
    bot = _com_edicao(monkeypatch, conteudos, ias)

    async def produtos(link):
        return [{"nome": "Garrafa", "preco": 19.9, "comissao": 8.0, "imagem": "https://cf.shopee.com.br/g",
                 "item": "22"}], link

    monkeypatch.setattr(asv, "produtos_do_link", produtos)
    _fila(("repetido", LEGENDA, "archive/repetido.mp4", "2026-10-02 11:00"))
    asv.registrar("antes", "enviado", "", datetime(2026, 11, 1, 10, 0, tzinfo=asv.fuso_horario), item="22")
    asv.marcar_postado(asv.chave_do_envio("antes"), datetime(2026, 11, 1, 10, 0, tzinfo=asv.fuso_horario))
    assert asv.produtos_ja_postados(datetime(2026, 11, 7, 10, 0, tzinfo=asv.fuso_horario)) == {"22"}
    agora = datetime(2026, 11, 8, 10, 1, tzinfo=asv.fuso_horario)
    assert rodar(asv.preparar_e_enviar(bot, 42, agora)) == "postagem mandada no seu privado"
    assert set(ias) == {"archive/repetido.mp4"} and len(conteudos) == 1


def test_produto_campeao_volta_antes_no_assistente(monkeypatch):
    # P323 1: o produto marcado com Postei ✅ há 2 dias, com venda pelos vídeos, volta em outro vídeo antes dos 7 dias,
    # como no robô, e o registro diz que o campeão voltou.
    import robo_shopee_video as robo
    import vendas
    conteudos, ias = [], []
    bot = _com_edicao(monkeypatch, conteudos, ias)

    async def produtos(link):
        return [{"nome": "Garrafa", "preco": 19.9, "comissao": 8.0, "imagem": "https://cf.shopee.com.br/g",
                 "item": "22"}], link

    monkeypatch.setattr(asv, "produtos_do_link", produtos)
    _fila(("repetido", LEGENDA, "archive/repetido.mp4", "2026-10-02 11:00"))
    antes = datetime(2026, 11, 6, 10, 0, tzinfo=asv.fuso_horario)
    asv.registrar("antes", "enviado", "", antes, item="22")
    asv.marcar_postado(asv.chave_do_envio("antes"), antes)
    agora = datetime(2026, 11, 8, 10, 1, tzinfo=asv.fuso_horario)
    assert asv.produtos_ja_postados(agora) == {"22"}
    asv.db.salvar_config("banco_pedidos", {"p1": {"data": "2026-11-07", "status": "COMPLETED", "itens": [
        {"id": "22", "qtd": 1, "tipo": vendas.ORIGEM_DO_VIDEO}]}})
    assert asv.produtos_ja_postados(agora) == set()
    assert rodar(asv.preparar_e_enviar(bot, 42, agora)) == "postagem mandada no seu privado"
    assert set(ias) == {"archive/repetido.mp4"} and len(conteudos) == 1
    assert consultar("SELECT resultado, detalhe FROM registro_processos WHERE processo = ?",
                     robo.PROCESSO_DO_CAMPEAO) == ("de volta", "assistente; 1 vendido(s) e 1 vídeo(s) em 7 dias")


def test_ia_anota_se_o_produto_aparece_em_uso_ou_parado_e_o_postado_entra_na_comparacao(monkeypatch):
    # P374 1 (11/12/2026): no mesmo pedido do título, a IA diz se o vídeo mostra o produto em uso ou parado; o vídeo
    # mandado ao Rafael guarda a marca, sem mudar a escolha, e o marcado com Postei ✅ entra na comparação das vendas
    # da análise de segunda. O do grupo dos amigos e o sem a resposta da IA ficam fora dela.
    assert asv.ler_resposta('{"em_uso": true, "titulo": "x"}')["em_uso"] is True
    assert asv.ler_resposta('{"em_uso": false, "titulo": "x"}')["em_uso"] is False
    assert asv.ler_resposta('{"em_uso": "talvez", "titulo": "x"}')["em_uso"] is None
    assert asv.ler_resposta('{"titulo": "x"}')["em_uso"] is None
    assert [asv.marca_do_em_uso({"em_uso": v}) for v in (True, False, None)] == [asv.EM_USO, asv.PARADO, ""]
    assert asv.marca_do_em_uso(None) == ""
    assert '"em_uso": false' in asv.montar_prompt() and "não muda o título nem o comentário" in asv.montar_prompt()
    conteudos, ias = [], []
    bot = _com_edicao(monkeypatch, conteudos, ias)

    async def gerar(arquivo, nome="", leves=False, **_k):
        ias.append(arquivo)
        return dict(TEXTOS, em_uso=True, rosto=False)

    async def produtos(link):
        return [{"nome": "Garrafa", "preco": 19.9, "comissao": 8.0, "imagem": "https://cf.shopee.com.br/g",
                 "item": "22"}], link

    monkeypatch.setattr(asv, "gerar_textos", gerar)
    monkeypatch.setattr(asv, "produtos_do_link", produtos)
    _fila(("garrafa", LEGENDA, "archive/garrafa.mp4", "2026-10-02 11:00"))
    agora = datetime(2026, 11, 8, 10, 1, tzinfo=asv.fuso_horario)
    assert rodar(asv.preparar_e_enviar(bot, 42, agora)) == "postagem mandada no seu privado"
    assert consultar("SELECT em_uso FROM shopee_video_enviados WHERE id_unico = 'garrafa'") == (asv.EM_USO,)
    assert asv.postados_pelo_em_uso() == []
    asv.marcar_postado(asv.chave_do_envio("garrafa"), agora)
    assert asv.postados_pelo_em_uso() == [("2026-11-08", asv.EM_USO, ["22"])]
    # O rosto de alguém no vídeo é anotado do mesmo jeito (22/12/2026), também com a marca guardada na espera do Claude.
    assert '"rosto": false' in asv.montar_prompt()
    assert [asv.ler_resposta(f'{{"rosto": {v}, "titulo": "x"}}')["rosto"] for v in ("true", '"talvez"')] == [True, None]
    assert [asv.marca_do_rosto({"rosto": v}) for v in (True, False, None)] == [asv.COM_ROSTO, asv.SEM_ROSTO, ""]
    assert asv.postados_pelo_rosto() == [("2026-11-08", asv.SEM_ROSTO, ["22"])]
    asv.registrar("do_amigo", "enviado", "", agora, item="23", amigo="7", em_uso=asv.PARADO, rosto=asv.COM_ROSTO)
    asv.registrar("sem_ia", "enviado", "", agora, item="24")
    for ident in ("do_amigo", "sem_ia"):
        asv.marcar_postado(asv.chave_do_envio(ident), agora)
    assert asv.postados_pelo_em_uso() == [("2026-11-08", asv.EM_USO, ["22"])]
    assert asv.postados_pelo_rosto() == [("2026-11-08", asv.SEM_ROSTO, ["22"])]


def test_o_mesmo_video_nunca_vai_de_novo_nem_noutro_arquivo(monkeypatch):
    # P307: o vídeo que o robô ou o assistente já usou fica de lado pela assinatura da imagem, mesmo noutro arquivo e
    # com outro id na fonte, e vai o próximo; o mandado guarda a dele.
    import robo_shopee_video as robo
    conteudos, ias = [], []
    bot = _com_edicao(monkeypatch, conteudos, ias)
    copo, garrafa = "12.0;" + ";".join(["f0f0f0f0f0f0f0f0"] * 4), "30.0;" + ";".join(["0f0f0f0f0f0f0f0f"] * 4)
    assinaturas = {"copia.mp4": copo, "novo.mp4": garrafa}
    monkeypatch.setattr(robo.videos, "assinatura_do_video", lambda arquivo: assinaturas[os.path.basename(arquivo)])
    _fila(("novo", LEGENDA, "archive/novo.mp4", "2026-10-02 09:00"),
          ("copia", LEGENDA, "archive/copia.mp4", "2026-10-02 11:00"))
    postado = robo.criar("video:9", None)
    robo.atualizar(postado, estado="postado", assinatura=copo)
    assert rodar(asv.preparar_e_enviar(bot, 42)) == "postagem mandada no seu privado"
    assert set(ias) == {"archive/novo.mp4"} and len(conteudos) == 1
    assert consultar("SELECT status, motivo FROM shopee_video_enviados WHERE id_unico = 'copia'") == (
        "mesmo_video", asv.MESMO_VIDEO)
    assert consultar("SELECT assinatura FROM shopee_video_enviados WHERE id_unico = 'novo'") == (garrafa,)
    assert consultar("SELECT COUNT(*), MAX(ok) FROM registro_processos WHERE processo = 'assistente: envio' "
                     "AND resultado = ?", asv.MESMO_VIDEO) == (1, None)
    # O mandado aqui também não volta para o robô.
    assert asv.assinaturas_mandadas() == [garrafa] and robo.video_ja_usado(garrafa)


def test_o_video_fora_do_tempo_da_shopee_video_da_lugar_ao_proximo(monkeypatch):
    # Central de Ajuda do Afiliado, lida em 22/12/2026: de 3 segundos a 1 minuto, já com a capa da edição.
    conteudos, ias = [], []
    bot = _com_edicao(monkeypatch, conteudos, ias)
    tempos = {"longo.mp4": 59.0, "curto.mp4": 1.0, "certo.mp4": 58.5}
    monkeypatch.setattr(asv.videos, "duracao", lambda arquivo, timeout=30: tempos.get(os.path.basename(arquivo), 0.0))
    _fila(("certo", LEGENDA, "archive/certo.mp4", "2026-10-02 09:00"),
          ("curto", LEGENDA, "archive/curto.mp4", "2026-10-02 10:00"),
          ("longo", LEGENDA, "archive/longo.mp4", "2026-10-02 11:00"))
    assert rodar(asv.preparar_e_enviar(bot, 42)) == "postagem mandada no seu privado"
    assert set(ias) == {"archive/certo.mp4"}                                   # os outros nem chegam à IA
    for ident in ("longo", "curto"):
        assert consultar("SELECT status, motivo FROM shopee_video_enviados WHERE id_unico = ?", ident) == (
            "fora_do_tempo", asv.FORA_DO_TEMPO)
    assert asv.FORA_DO_TEMPO in asv.SEM_CUSTO and asv.FORA_DO_TEMPO in asv.DE_LADO
    assert asv.videos.cabe_na_shopee_video("archive/que_nao_da_para_medir.mp4")


@pytest.mark.parametrize("na_hora", [False, True])
def test_o_video_de_outro_produto_da_lugar_ao_proximo(monkeypatch, na_hora):
    # 22/12/2026: 4 punições num dia deixaram as visualizações em um terço, e o vídeo que ia ao Rafael não passava pela
    # conferência dos rascunhos do robô. No do horário, ela vem antes da edição; no pedido na hora, junto com ela.
    conteudos, ias, editados, conferidos = [], [], [], []
    bot = _com_edicao(monkeypatch, conteudos, ias)
    editar = asv._editar

    def editar_anotando(video, *resto, **mais):
        editados.append(video["id"])
        return editar(video, *resto, **mais)

    async def conferir(video):
        conferidos.append(video["id"])
        return video["id"] == "certo"
    monkeypatch.setattr(asv, "_editar", editar_anotando)
    monkeypatch.setattr(asv, "_o_produto_confere", conferir)
    _fila(("certo", LEGENDA, "archive/certo.mp4", "2026-10-02 09:00"),
          ("outro", LEGENDA, "archive/outro.mp4", "2026-10-02 11:00"))
    assert rodar(asv.preparar_e_enviar(bot, 42, na_hora=na_hora)) == "postagem mandada no seu privado"
    assert conferidos == ["outro", "certo"] and len(conteudos) == 1
    assert editados == (["outro", "certo"] if na_hora else ["certo"])
    assert consultar("SELECT status, motivo FROM shopee_video_enviados WHERE id_unico = 'outro'") == (
        asv.STATUS_OUTRO_PRODUTO, asv.OUTRO_PRODUTO)
    assert consultar("SELECT COUNT(*), MAX(ok) FROM registro_processos WHERE processo = 'assistente: envio' "
                     "AND resultado = ?", asv.OUTRO_PRODUTO) == (1, None)
    # Ele não volta ao assistente, mas o robô ainda pode achar o produto certo dele (P158 2).
    assert asv.proximo_video() is None and asv.OUTRO_PRODUTO in asv.DE_LADO
    with asv.db.conexao() as con:
        assert asv.fora_da_fonte_do_robo(con) == {"certo"}
    assert asv.CONFERIDO in bot.mensagens[-1][1]


@pytest.mark.parametrize("como, calma", [
    ({"horario": datetime(2026, 12, 28, 18, 0)}, "CALMA_DO_HORARIO"), ({"na_hora": True}, ""), ({}, "")])
def test_so_o_video_que_nao_e_para_ja_espera_a_nitidez(monkeypatch, como, calma):
    # Pedido do Rafael (27/12/2026, 21h15): o do horário é preparado 1 h antes, e o vídeo fraco ganha a nitidez; o pedido na hora vai já.
    bot, tempos, editar = _com_edicao(monkeypatch, [], []), [], asv._editar

    def editar_anotando(*resto, com_calma=0, **mais):
        tempos.append(com_calma)
        return editar(*resto, **mais)
    monkeypatch.setattr(asv, "_editar", editar_anotando)
    _fila(("certo", LEGENDA, "archive/certo.mp4", "2026-10-02 09:00"))
    rodar(asv.preparar_e_enviar(bot, 42, **como))
    assert tempos == [getattr(asv, calma) if calma else 0] and asv.CALMA_DO_HORARIO < asv.espera.ADIANTO.total_seconds() / 2


def test_o_video_feito_por_ia_com_um_detalhe_diferente_do_anuncio_fica_de_lado(monkeypatch):
    # 26/12/2026: o tênis punido era feito por IA pelo criador, com a língua e a etiqueta trocadas. A página da Shopee sobre vídeos de IA
    # diz que a troca pequena já faz dele um Produto Irrelevante: os quadros são comparados com a foto do anúncio, e vai o próximo.
    import checkup
    import postador_shopee_video as ps
    bot, comparados = _com_edicao(monkeypatch, [], []), []
    por_video = {"trocado": (True, ["a língua do tênis"]), "igual": (True, []), "filmado": (False, ["nem é olhado"])}

    async def gerar(arquivo, nome="", leves=False, **_k):
        return dict(TEXTOS, feito_por_ia=por_video[os.path.basename(arquivo)[:-4]][0])

    async def comparar(quadros, foto, nome):
        comparados.append(quadros[0])
        return {"iguais": ["a sola"], "diferentes": por_video[quadros[0]][1]}
    monkeypatch.setattr(asv, "gerar_textos", gerar)
    monkeypatch.setattr(asv.apelacoes, "quadros_do_video", lambda arquivo, editado: [] if editado else [os.path.basename(arquivo)[:-4]])
    monkeypatch.setattr(asv.apelacoes, "comparar", comparar)
    monkeypatch.setattr(ps, "foto_do_produto", lambda video: b"foto")
    _fila(("filmado", LEGENDA, "archive/filmado.mp4", "2026-10-02 08:00"), ("igual", LEGENDA, "archive/igual.mp4", "2026-10-02 09:00"),
          ("trocado", LEGENDA, "archive/trocado.mp4", "2026-10-02 11:00"))
    for _ in range(2):
        assert rodar(asv.preparar_e_enviar(bot, 42)) == "postagem mandada no seu privado"
    assert consultar("SELECT status, motivo FROM shopee_video_enviados WHERE id_unico = 'trocado'") == (
        asv.STATUS_OUTRO_PRODUTO, asv.DETALHE_TROCADO)
    assert consultar("SELECT COUNT(*) FROM shopee_video_enviados WHERE status = 'enviado'") == (2,)
    assert comparados == ["trocado", "igual"]                                   # o filmado não gasta a IA
    assert consultar("SELECT COUNT(*), MAX(ok) FROM registro_processos WHERE processo = ?", asv.PROCESSO_DO_DE_IA) == (2, None)
    assert checkup.classificado("shopee_video", asv.PROCESSO_DO_DE_IA)
    # No que volta dos não postados, ele chega ao Claude como outro produto, com o que a IA viu.
    async def preparar(_bot, _admin, video, *_resto):
        video["vistos"].append("a língua do tênis")
        return asv.DETALHE_TROCADO
    monkeypatch.setattr(asv, "_preparar_e_enviar", preparar)
    volta = rodar(asv.refazer_este(None, 1, {"chave": "c1", "passos": {"link": "x"}}, "cru.mp4", "pronto.mp4"))
    assert volta == (asv.OUTRO_PRODUTO, {"a_ia_viu": "a língua do tênis"})


def test_sem_a_resposta_da_ia_o_video_vai_com_o_aviso_para_conferir(monkeypatch):
    bot = _com_edicao(monkeypatch, [], [])

    async def sem_resposta(_video):
        return None
    monkeypatch.setattr(asv, "_o_produto_confere", sem_resposta)
    _fila(("v1", LEGENDA, "archive/v1.mp4", "2026-10-02 09:00"))
    assert rodar(asv.preparar_e_enviar(bot, 42)) == "postagem mandada no seu privado"
    assert asv.SEM_CONFERIR in bot.mensagens[-1][1]


@pytest.mark.parametrize("do_robo, resultado, anotado", [
    ((True, "a IA confere 2 vezes com a foto do anúncio: o produto do link é o do vídeo"), True, None),
    ((False, "a IA viu outro produto no vídeo (1ª vez)"), False, "outro produto no vídeo"),
    ((False, "a IA não respondeu à conferência (1ª vez): parado"), None, "sem resposta da IA"),
    (OSError("sem rede"), None, "sem resposta da IA")])
def test_a_conferencia_e_a_mesma_dos_rascunhos_do_robo(monkeypatch, do_robo, resultado, anotado):
    import postador_shopee_video as ps
    pedidos = []

    def confere(video, vistos=None, avisar=True, capa=None):
        pedidos.append((video, avisar))
        if isinstance(do_robo, Exception):
            raise do_robo
        return do_robo
    monkeypatch.setattr(ps, "ia_confere_produto", confere)
    assert ps.MOTIVO_OUTRO_PRODUTO == "a IA viu outro produto no vídeo"
    assert rodar(CONFERIR_DE_VERDADE({"id": "v1", "link": "x"})) is resultado
    assert pedidos == [({"id": "v1", "link": "x"}, False)]                      # sem o aviso no privado do robô
    anotados = consultar("SELECT COUNT(*), MAX(resultado) FROM registro_processos WHERE processo = ?",
                         asv.PROCESSO_DA_CONFERENCIA) if anotado else (0, None)
    assert anotados == ((1, anotado) if anotado else (0, None))


def test_o_video_que_volta_diz_o_que_a_ia_viu_e_o_que_o_claude_conferiu_passa_pelo_desempate(monkeypatch, tmp_path):
    # 26/12/2026: o recusado dos que o Rafael não postou chega ao Claude com o porquê; o que ele diz ser o mesmo só vai se nada nos
    # quadros diferir da foto do anúncio.
    import postador_shopee_video as ps
    pedidos, frases = [], []

    def confere(video, vistos=None, avisar=True, capa=None):
        pedidos.append(video["id"])
        vistos.append("a alça é outra")
        return False, ps.MOTIVO_OUTRO_PRODUTO + " (1ª vez)"

    async def preparar(_bot, _admin, video, *_resto):
        frases.append(video["frase"])
        if not await CONFERIR_DE_VERDADE(video):
            return asv.OUTRO_PRODUTO
        video["de_volta"](video["arquivo"], {"titulo": "Bolsa"})
        return asv.DE_VOLTA
    monkeypatch.setattr(ps, "ia_confere_produto", confere)
    monkeypatch.setattr(asv, "_preparar_e_enviar", preparar)
    (tmp_path / "cru.mp4").write_text("cru", encoding="utf-8")
    video = {"chave": "c1", "passos": {"link": "x"}}
    refazer = lambda: rodar(asv.refazer_este(None, 1, video, str(tmp_path / "cru.mp4"), str(tmp_path / "pronto.mp4")))
    assert refazer() == (asv.OUTRO_PRODUTO, {"a_ia_viu": "a alça é outra"}) and pedidos == ["volta_c1"]
    video["passos"].update(confere=True, frase="Achei na Shopee a bolsa que vira mochila")
    comparacoes, quadros = [{"iguais": ["azul"], "diferentes": []}, {"iguais": ["azul"], "diferentes": ["a alça", "o fecho"]}, {}], [b"q"]

    async def comparar(imagens, foto, nome):
        assert (imagens, foto) == ([b"q"], b"foto")
        return comparacoes.pop(0)
    monkeypatch.setattr(asv.apelacoes, "quadros_do_video", lambda arquivo, editado: [] if editado else list(quadros))
    monkeypatch.setattr(asv.apelacoes, "comparar", comparar)
    monkeypatch.setattr(ps, "foto_do_produto", lambda video: b"foto")
    assert refazer() == (asv.DE_VOLTA, {"titulo": "Bolsa"}) and pedidos == ["volta_c1"]
    assert frases == ["", "Achei na Shopee a bolsa que vira mochila"]           # a que o Claude escolheu
    assert refazer() == (asv.OUTRO_PRODUTO, {"a_ia_viu": "a alça; o fecho"})
    # Sem a resposta da comparação ou sem os quadros, a dúvida da IA continua valendo.
    assert refazer() == (asv.OUTRO_PRODUTO, {"a_ia_viu": asv.SEM_O_DESEMPATE})
    quadros.clear()
    assert refazer() == (asv.OUTRO_PRODUTO, {"a_ia_viu": asv.SEM_O_DESEMPATE}) and pedidos == ["volta_c1"]
    import checkup
    assert checkup.classificado("shopee_video", asv.PROCESSO_DO_DESEMPATE)


def test_a_comparacao_que_a_conferencia_ja_fez_vale_para_o_feito_por_ia(monkeypatch):
    # 01/01/2027: a conferência do produto passou a comparar os quadros com a foto; o feito por IA não gasta outro pedido igual, e o que
    # mudou de link (o produto certo achado depois) é comparado com a foto do anúncio novo.
    import postador_shopee_video as ps
    pedidos = []

    async def comparar(quadros, foto, nome):
        assert asv.api_gemini._melhores.get() is not None                        # os modelos bons antes dos leves
        pedidos.append(foto)
        return {"iguais": ["a sola"], "diferentes": []}
    monkeypatch.setattr(asv.apelacoes, "quadros_do_video", lambda arquivo, editado: [b"q"])
    monkeypatch.setattr(asv.apelacoes, "comparar", comparar)
    monkeypatch.setattr(ps, "foto_do_produto", lambda video: video["link"].encode())
    video = {"arquivo": "v.mp4", "link": "antes", "comparacao": {"link": "antes", "iguais": ["a cor"], "diferentes": ["a alça"]}}
    assert rodar(asv.detalhe_trocado_pela_ia(video, {"feito_por_ia": True})) == "a alça" and pedidos == []
    video["link"] = "achado"
    assert rodar(asv.detalhe_trocado_pela_ia(video, {"feito_por_ia": True})) == "" and pedidos == [b"achado"]


def test_o_logo_por_cima_do_video_so_e_contado_uma_vez_por_video(monkeypatch):
    # 22/12/2026: o vídeo das 18h52 tinha o logo de uma loja o tempo todo; só medindo, para decidir com números.
    curto = '{"titulo": "Copo #copo", "comentario": "Amei", "logo": "%s"}'
    respostas = [curto % "loja", curto % "loja"]

    async def ia(_arquivo, pedido, imagens=None):
        assert '"logo": o que está escrito ou desenhado por cima do vídeo' in pedido
        return respostas.pop(0)
    monkeypatch.setattr(asv.api_gemini, "analisar_video_gemini", ia)
    textos = rodar(asv.textos_do_video("v.mp4", "Copo"))                       # o título curto é pedido 2 vezes
    assert textos["logo"] == "loja" and respostas == []
    assert consultar("SELECT COUNT(*), MAX(resultado), MAX(ok) FROM registro_processos WHERE processo = ?",
                     asv.PROCESSO_DO_LOGO) == (1, "logo ou nome de loja", None)
    import checkup
    assert checkup.classificado("shopee_video", asv.PROCESSO_DO_LOGO)
    for resposta, logo in (('"logo": ""', ""), ('"logo": "tiktok"', None), ('"logo": true', None), ('"rosto": false', None)):
        assert asv.ler_resposta('{"titulo": "Copo", %s}' % resposta)["logo"] == logo


@pytest.mark.parametrize("no_arquivo, da_ia, feito, registro", [
    (b"..jumb c2pa claim_generator_info digitalSourceType/trainedAlgorithmicMedia..", "false", True, "pela marca no arquivo"),
    (b"..AIGC..{'Label':'1','ContentProducer':'x'}..", "true", True, "pela marca no arquivo"),
    (b"..c2pa digitalSourceType/digitalCapture..", "false", False, "sem sinal"),           # a câmera também assina o arquivo
    (b"..nada..", "true", True, "pelo que a IA viu")])
def test_a_marca_de_ia_no_arquivo_vale_mais_que_o_que_a_ia_viu(monkeypatch, tmp_path, no_arquivo, da_ia, feito, registro):
    # 23/12/2026: 4 dos 122 vídeos da fila traziam a marca, e a IA que olha a imagem deu como filmado um deles.
    video = tmp_path / "v.mp4"
    video.write_bytes(no_arquivo)

    async def ia(_arquivo, _pedido, imagens=None):
        return '{"titulo": "%s", "comentario": "Amei", "feito_por_ia": %s}' % ("Copo #copo " * 12, da_ia)
    monkeypatch.setattr(asv.api_gemini, "analisar_video_gemini", ia)
    textos = rodar(asv.textos_do_video(str(video), "Copo"))
    assert textos["feito_por_ia"] is feito and bool(textos["sinal_ia"]) == (registro == "pela marca no arquivo")
    assert consultar("SELECT COUNT(*), MAX(resultado), MAX(ok) FROM registro_processos WHERE processo = ?",
                     asv.PROCESSO_DO_FEITO_POR_IA) == (1, registro, None)
    import checkup
    assert checkup.classificado("shopee_video", asv.PROCESSO_DO_FEITO_POR_IA)


def test_sem_os_textos_ou_sem_o_arquivo_a_marca_de_ia_nao_atrapalha():
    assert asv.com_a_marca_de_ia(None, "nao_existe.mp4") is None
    textos = {"feito_por_ia": False, "sinal_ia": ""}
    assert asv.com_a_marca_de_ia(textos, "nao_existe.mp4") == {"feito_por_ia": False, "sinal_ia": ""}


def test_nenhum_editado_avisa_sem_mandar_nada(monkeypatch):
    conteudos, ias = [], []
    bot = _com_edicao(monkeypatch, conteudos, ias)
    _fila(*[(f"v{i}", LEGENDA_VIDEO, f"archive/v{i}.mp4", f"2026-10-02 1{i}:00") for i in range(6)])
    resultado = rodar(asv.preparar_e_enviar(bot, 42))
    assert resultado.startswith(f"nenhum dos {asv.VIDEOS_POR_ENVIO} próximos vídeos deu para mandar")
    assert conteudos == [] and ias == [] and bot.mensagens == []
    # Tentou só VIDEOS_POR_ENVIO numa vez; o 6º fica para o próximo horário.
    assert asv.proximo_video()["id"] == "v0"


# --- Fontes ---

def _arquivo(caminho):
    with open(caminho, "wb") as f:
        f.write(b"video")
    return caminho


def test_viral_usa_a_fila_do_espiao_com_o_link_original():
    import db
    db.salvar_config("fila_clonagem", {"fila": [
        {"id": "c1", "caminho_video": _arquivo("temp/c1.mp4"), "link_original": "https://s.shopee.com.br/v1",
         "data_captura": "2026-10-05 09:00:00"},
        {"id": "c2", "caminho_video": "temp/sumiu.mp4", "link_original": "https://s.shopee.com.br/v2",
         "data_captura": "2026-10-05 10:00:00"},
    ]})
    video = asv.proximo_video("viral")
    assert video == {"id": "viral:c1", "arquivo": "temp/c1.mp4", "link": "https://s.shopee.com.br/v1", "nome": ""}
    asv.registrar("viral:c1", "enviado")
    assert asv.proximo_video("viral") is None


def test_viral_deixa_de_fora_o_que_veio_do_canal_afiliados_e_o_video_que_o_robo_levou_ao_canal():
    # Vídeo do Rafael (30/10, 22:28): o vídeo que o robô posta vai ao Canal Afiliados, o Espião
    # traz o canal para a fila do Viral, e o robô pegava de volta o que tinha postado (o loop).
    import db
    import pedidos_do_canal

    def _video(caminho, conteudo):
        with open(caminho, "wb") as f:
            f.write(conteudo)
        return caminho

    postado = _video("temp/postado.mp4", b"o video que o robo postou")
    pedidos_do_canal.pedir(1, postado, "https://sv.shopee.com.br/share-video/abc", [])
    db.salvar_config("fila_clonagem", {"fila": [
        {"id": "do_canal", "chat_origem": pedidos_do_canal.CANAL, "caminho_video": _video("temp/c1.mp4", b"outro"),
         "link_original": "https://br.shp.ee/post", "data_captura": "2026-10-30 21:52:00"},
        {"id": "espelhado", "chat_origem": "-1001", "caminho_video": _video("temp/c2.mp4", b"o video que o robo postou"),
         "link_original": "https://s.shopee.com.br/v2", "data_captura": "2026-10-30 21:51:00"},
        {"id": "de_fora", "chat_origem": "-1002", "caminho_video": _video("temp/c3.mp4", b"de um criador"),
         "link_original": "https://s.shopee.com.br/v3", "data_captura": "2026-10-30 21:00:00"},
    ]})
    # O do canal nem entra na lista; o mesmo arquivo do robô, vindo de outro grupo, fica de fora na escolha.
    assert [c[0] for c in asv.candidatos_nao_usados("viral")] == ["viral:espelhado", "viral:de_fora"]
    assert asv.proximo_video("viral")["id"] == "viral:de_fora"


def test_viral_deixa_de_fora_o_item_cujo_arquivo_e_de_outro_clone():
    # 07/11, 15:57 e 16:11 (o Rafael: "vc está comparando 2 vídeos diferentes"): o Espião salvava o
    # vídeo com o primeiro nome livre ("temp_clone_ (N)"). O vídeo do clone de 06/11 14:50 foi postado
    # no Viral e saiu do disco, o clone de 07/11 11:13 pegou o mesmo nome, e o item antigo, que fica na
    # fila até o fim do dia, apontava para o vídeo novo: o robô juntou o link de um com o arquivo do outro.
    import db
    antigo, novo = 1793987407, 1794060832
    caminho = _arquivo("temp/temp_clone_ (17).mp4")
    os.utime(caminho, (novo - 5, novo - 5))                      # escrito na captura do clone novo
    proprio = _arquivo("temp/temp_clone_clone_1794079659_9443.mp4")   # o id no nome: o arquivo é dele
    db.salvar_config("fila_clonagem", {"fila": [
        {"id": f"clone_{antigo}_2982", "caminho_video": caminho, "link_original": "https://br.shp.ee/antigo",
         "data_captura": "2026-11-06 14:50:07"},
        {"id": f"clone_{novo}_5595", "caminho_video": caminho, "link_original": "https://s.shopee.com.br/novo",
         "data_captura": "2026-11-07 11:13:52"},
        {"id": "clone_1794079659_9443", "caminho_video": proprio, "link_original": "https://s.shopee.com.br/outro",
         "data_captura": "2026-11-07 16:27:39"},
    ]})
    assert [c[0] for c in asv.candidatos_nao_usados("viral")] == [
        "viral:clone_1794079659_9443", f"viral:clone_{novo}_5595"]
    assert not asv.arquivo_do_proprio_clone({"id": f"clone_{antigo}_2982", "caminho_video": caminho})
    # Sem a hora no id, ou sem o arquivo, não há o que comparar.
    assert asv.arquivo_do_proprio_clone({"id": "c1", "caminho_video": caminho})
    assert asv.arquivo_do_proprio_clone({"id": f"clone_{antigo}_2982", "caminho_video": "temp/sumiu.mp4"})


def test_canal_afiliados_pula_imagem_e_usa_a_legenda():
    inserir("CREATE TABLE fila_postagens (id INTEGER PRIMARY KEY AUTOINCREMENT, id_unico TEXT UNIQUE, "
            "caminho_video TEXT, legenda TEXT)")
    inserir("INSERT INTO fila_postagens (id_unico, caminho_video, legenda) VALUES (?, ?, ?)",
            "p1", _arquivo("temp/p1.mp4"), LEGENDA)
    inserir("INSERT INTO fila_postagens (id_unico, caminho_video, legenda) VALUES (?, ?, ?)",
            "p2", _arquivo("temp/p2.jpg"), LEGENDA)
    video = asv.proximo_video("principal")
    assert video["id"] == "principal:p1" and video["nome"] == "Garrafa Térmica 🧊"


def test_grupo_publico_e_ids_de_fontes_diferentes_nao_colidem():
    inserir("CREATE TABLE fila_publico (id_unico TEXT PRIMARY KEY, legenda TEXT, caminho_arquivo TEXT, "
            "data_captura TEXT)")
    inserir("INSERT INTO fila_publico VALUES (?, ?, ?, ?)", "x1", LEGENDA, _arquivo("temp/x1.mp4"), "2026-10-05")
    _fila(("x1", LEGENDA, "archive/x1.mp4", "2026-10-05 10:00"))
    asv.registrar("x1", "enviado")                                         # o Autoral x1 já foi
    assert asv.proximo_video("publico")["id"] == "publico:x1"
    assert asv.proximo_video("autorais") is None


def test_fonte_sem_fila_ou_desconhecida_nao_quebra():
    assert asv.proximo_video("principal") is None                          # tabela nem existe
    _fila(("a1", LEGENDA, "archive/a1.mp4", "2026-10-05 10:00"))
    assert asv.proximo_video("inventada")["id"] == "a1"                    # cai no padrão (Autorais)


def test_sem_video_diz_qual_fonte_esta_vazia():
    assert "Viral (Espião) 🕵️" in rodar(asv.preparar_e_enviar(Bot(), 42, fonte="viral"))



# --- Bebida alcoólica e airsoft (e-mail da Shopee de 26/10/2026) ---

def test_bebida_alcoolica_tem_os_avisos_no_fim_do_titulo_dentro_dos_150():
    # Escolha do Rafael (P43): o robô põe os avisos; no app o título é a legenda, de 150.
    titulo = "Kit Cerveja Artesanal 🍺 " + " ".join(f"#cerveja{i}" for i in range(20))
    resposta = json.dumps({"violacao": False, "bebida_alcoolica": True, "titulo": titulo, "comentario": "c"})
    textos = asv.ler_resposta(resposta)
    assert textos["bebida_alcoolica"] is True
    assert textos["titulo"].startswith("Kit Cerveja Artesanal 🍺 #cerveja0")
    assert textos["titulo"].endswith("Produto destinado a adultos. Consumo proibido para menores de 18 anos. "
                                     "Beba com moderação.")
    assert asv.TITULO_MAX - 12 <= asv.tamanho_no_app(textos["titulo"]) <= asv.TITULO_MAX
    # Sem bebida alcoólica (ou na dúvida, sem o true), o título fica como sempre.
    for valor in (False, "true", None):
        textos = asv.ler_resposta(json.dumps({"bebida_alcoolica": valor, "titulo": titulo}))
        assert textos["bebida_alcoolica"] is False and asv.TEXTO_DOS_AVISOS not in textos["titulo"]


def test_regras_novas_de_bebida_alcoolica_e_airsoft_no_resumo_e_no_pedido():
    diretrizes = asv.ler_diretrizes()
    assert "bebida alcoólica\n   (venda ou consumo)" not in diretrizes and "Airsoft" in diretrizes
    for aviso in asv.AVISOS_DE_ALCOOL:
        assert aviso in " ".join(diretrizes.split())
    prompt = asv.montar_prompt()
    assert '"bebida_alcoolica": false' in prompt and "Bebida alcoólica sozinha não é violação" in prompt


def test_mensagem_da_bebida_alcoolica_pede_para_deixar_a_capa_e_os_avisos():
    texto = asv.montar_mensagem({**TEXTOS, "bebida_alcoolica": True}, [], "https://s.shopee.com.br/abc")
    assert "🔞 <b>Bebida alcoólica:</b>" in texto and "Deixe a capa no 1º quadro" in texto
    assert "🔞" not in asv.montar_mensagem(TEXTOS, [], "https://s.shopee.com.br/abc")


def test_bebida_alcoolica_vai_editada_com_os_avisos_na_capa(monkeypatch):
    # O caminho da P43, que volta quando a página oficial trouxer a regra nova (P111).
    monkeypatch.setattr(asv, "BEBIDA_EM_ESPERA", False)
    conteudos, ias, editados = [], [], []
    bot = _com_edicao(monkeypatch, conteudos, ias, editados)

    async def gerar(arquivo, nome="", leves=False, **_k):
        ias.append(arquivo)
        return {**TEXTOS, "bebida_alcoolica": True}
    monkeypatch.setattr(asv, "gerar_textos", gerar)
    _fila(("cerveja", LEGENDA, "archive/cerveja.mp4", "2026-10-02 10:00"))
    assert rodar(asv.preparar_e_enviar(bot, 42)) == "postagem mandada no seu privado"
    assert [e[-1] for e in editados] == [False, True] and conteudos == [b"capa com os avisos"]
    assert consultar("SELECT resultado FROM registro_processos WHERE processo = 'edição do vídeo: assistente' "
                     "ORDER BY rowid DESC LIMIT 1") == (edicao_video.COM_LEGENDAS + edicao_video.COM_OS_AVISOS,)


def test_bebida_alcoolica_sem_a_edicao_fica_de_lado_e_vai_o_proximo(monkeypatch):
    # Sem a edição não há como pôr os avisos na capa: o vídeo de bebida alcoólica fica de lado
    # (o caminho da P43, que volta quando a página oficial trouxer a regra nova, P111).
    monkeypatch.setattr(asv, "BEBIDA_EM_ESPERA", False)
    ias = []

    async def gerar(arquivo, nome="", leves=False, **_k):
        ias.append(arquivo)
        return {**TEXTOS, "bebida_alcoolica": "cerveja" in arquivo}

    async def produtos(link):
        return [], link
    monkeypatch.setattr(asv, "gerar_textos", gerar)
    monkeypatch.setattr(asv, "produtos_do_link", produtos)
    bot = Bot()
    # O mais novo (a cerveja) vem primeiro, fica de lado, e o copo vai na mesma hora.
    _fila(("copo", LEGENDA, "archive/copo.mp4", "2026-10-02 09:00"),
          ("cerveja", LEGENDA, "archive/cerveja.mp4", "2026-10-02 10:00"))
    assert rodar(asv.preparar_e_enviar(bot, 42)) == "postagem mandada no seu privado"
    assert bot.videos == [(42, "copo.mp4")] and asv.proximo_video() is None


def test_bebida_alcoolica_em_espera_fica_de_lado_e_vai_o_proximo(monkeypatch):
    # Escolha do Rafael (31/10, P111): a página oficial das diretrizes da Shopee Vídeo ainda
    # proíbe divulgar bebida alcoólica; até ela trazer a regra nova, o vídeo de bebida
    # alcoólica fica de lado, mesmo com a edição ligada, e vai o próximo.
    assert asv.BEBIDA_EM_ESPERA
    conteudos, ias, editados = [], [], []
    bot = _com_edicao(monkeypatch, conteudos, ias, editados)

    async def gerar(arquivo, nome="", leves=False, **_k):
        ias.append(arquivo)
        return {**TEXTOS, "bebida_alcoolica": "cerveja" in arquivo}
    monkeypatch.setattr(asv, "gerar_textos", gerar)
    _fila(("copo", LEGENDA, "archive/copo.mp4", "2026-10-02 09:00"),
          ("cerveja", LEGENDA, "archive/cerveja.mp4", "2026-10-02 10:00"))
    assert rodar(asv.preparar_e_enviar(bot, 42)) == "postagem mandada no seu privado"
    # A cerveja não ganha a capa dos avisos: só o copo vai, editado sem os avisos.
    assert list(dict.fromkeys(os.path.basename(arquivo) for arquivo in ias)) == ["cerveja.mp4", "copo.mp4"]
    assert all(not avisos for _foto, _produto, avisos in editados) and b"capa com os avisos" not in conteudos
    assert consultar("SELECT status, motivo FROM shopee_video_enviados WHERE id_unico = 'cerveja'") == (
        "bebida_em_espera", asv.MOTIVO_BEBIDA_EM_ESPERA)
    assert consultar("SELECT resultado, ok FROM registro_processos WHERE processo = 'assistente: envio' "
                     "ORDER BY rowid LIMIT 1") == (asv.SEM_BEBIDA, None)


def test_bebida_em_espera_so_com_o_true_da_ia_e_a_espera_ligada(monkeypatch):
    assert asv.bebida_em_espera({"bebida_alcoolica": True})
    for textos in ({"bebida_alcoolica": False}, {"bebida_alcoolica": "true"}, {}, None):
        assert not asv.bebida_em_espera(textos)
    monkeypatch.setattr(asv, "BEBIDA_EM_ESPERA", False)
    assert not asv.bebida_em_espera({"bebida_alcoolica": True})


def test_resumo_das_diretrizes_segue_a_pagina_oficial_e_a_politica_de_relevancia():
    # P111 (31/10): o resumo que a IA recebe ganhou os detalhes da página oficial e a regra dos
    # produtos irrelevantes da Política de Relevância de Produto (o vídeo do Rafael de 31/10).
    diretrizes = " ".join(asv.ler_diretrizes().split())
    for trecho in ("beijo erótico", "print de conversa sem autorização", "procedimento estético que dá aflição",
                   "fingir ser a loja oficial da marca", "logo ou tela de outro app",
                   "título, capa ou descrição que prometem", "por 3, 7 ou 30 dias ou para sempre",
                   "Com mais da metade dos produtos do vídeo irrelevantes, o vídeo é excluído e a conta ganha 1 ponto",
                   "com menos, só os links irrelevantes saem", "em espera desde 31/10/2026"):
        assert trecho in diretrizes, trecho
    assert "15 e 30 dias" not in diretrizes


def test_video_mudo_pede_musica_da_shopee_na_postagem(monkeypatch):
    # Escolha do Rafael (P48, 27/10): o vídeo sem som ganha uma música da Shopee na hora de
    # postar; no modo assistente, quem põe é ele, e a mensagem lembra.
    texto = asv.montar_mensagem(TEXTOS, [], "https://s.shopee.com.br/abc", mudo=True)
    assert "🔇 <b>Vídeo sem som:</b>" in texto and "Adicionar Música" in texto
    assert texto.index("Vídeo sem som") < texto.index("Título")
    assert "🔇" not in asv.montar_mensagem(TEXTOS, [], "https://s.shopee.com.br/abc")
    _preparar(monkeypatch, TEXTOS)
    conferidos = []

    def mudo(caminho, timeout=120):
        conferidos.append(os.path.basename(caminho))
        return True
    monkeypatch.setattr(asv.videos, "mudo", mudo)
    bot = Bot()
    assert rodar(asv.preparar_e_enviar(bot, 42)) == "postagem mandada no seu privado"
    assert conferidos == ["novo.mp4"] and "Vídeo sem som" in bot.mensagens[-1][1]


def test_envios_do_dia_seguem_a_escada_dos_pontos():
    # Escolha do Rafael (03/11, P145): o teto pelos pontos de penalidade vale também para o modo assistente.
    import apelacoes_shopee_video as apelacoes
    import db
    config = {"limite_min": 4, "limite_max": 6, "inicio": 9, "fim": 21}
    db.salvar_config(apelacoes.CHAVE_DA_SAUDE, {"saude_pontos": 9, "saude_lida_em": "2026-11-03 10:00:00"})
    assert asv.quantos_hoje(config, "2026-11-10") == 2 and len(asv.planejar(config, "2026-11-10")) == 2
    db.salvar_config(apelacoes.CHAVE_DA_SAUDE, {"saude_pontos": 2, "saude_lida_em": "2026-11-03 10:00:00"})
    assert 4 <= asv.quantos_hoje(config, "2026-11-10") <= 6


def test_o_plano_do_dia_segue_os_pontos_que_mudam_de_degrau_no_meio_dele():
    # Em 02/01/2027 a conta volta: com os pontos zerando só depois da leitura de 1º/01, o plano da meia-noite sairia com o
    # teto de 2, e a leitura da manhã só valeria no dia seguinte. O degrau novo refaz o de hoje, sem acumular o que passou.
    import apelacoes_shopee_video as apelacoes
    import db
    config = {"limite_min": 8, "limite_max": 12, "inicio": 8, "fim": 22}

    def as_(hora):
        return datetime.strptime(f"2027-01-02 {hora}", "%Y-%m-%d %H:%M").replace(tzinfo=fuso_horario)
    db.salvar_config(apelacoes.CHAVE_DA_SAUDE, {"saude_pontos": 9, "saude_lida_em": "2027-01-01 08:00:00"})
    assert len(asv.estado_do_dia(config, as_("00:05"))["horarios"]) == 2
    # Os mesmos pontos, ou outros no mesmo degrau: o plano fica.
    db.salvar_config(apelacoes.CHAVE_DA_SAUDE, {"saude_pontos": 10, "saude_lida_em": "2027-01-02 04:20:00"})
    assert len(asv.estado_do_dia(config, as_("04:25"))["horarios"]) == 2
    db.salvar_config(apelacoes.CHAVE_DA_SAUDE, {"saude_pontos": 0, "saude_lida_em": "2027-01-02 12:00:00"})
    estado = asv.estado_do_dia(config, as_("12:05"))
    assert 8 <= len(estado["horarios"]) <= 12 and estado["pontos"] == 0
    assert estado["feitos"] == sum(h <= "12:05" for h in estado["horarios"]) > 0
    assert asv.decidir_envio({**config, "pausado": False}, as_("12:06")) is None or estado["horarios"][estado["feitos"]] == "12:06"
    assert asv.estado_do_dia(config, as_("12:10"))["horarios"] == estado["horarios"]
    # O plano de antes desta regra, sem os pontos guardados, segue como está até o dia mudar.
    db.salvar_config(asv.CHAVE_DIA, {"data": "2027-01-02", "horarios": ["09:00"], "feitos": 1})
    assert asv.estado_do_dia(config, as_("12:15"))["horarios"] == ["09:00"]


# --- Postei ✅ (P156 1) ---

class BotComBotao(Bot):
    def __init__(self):
        super().__init__()
        self.botoes = []

    async def send_message(self, chat_id, text, **kw):
        await super().send_message(chat_id, text, **kw)
        self.botoes.append(kw.get("reply_markup"))


def test_video_mandado_cobrindo_o_robo_tem_o_postei_e_conta_no_plano_dele(monkeypatch):
    # Escolha do Rafael (05/11, P156 1): sem o celular, o assistente cobre o robô no privado; cada
    # vídeo ganha o Postei ✅, e o que ele marca conta no plano do dia do robô.
    _preparar(monkeypatch, TEXTOS)
    bot = BotComBotao()
    assert rodar(asv.preparar_e_enviar(bot, 42, _as("14:00"), cobrindo=True)) == "postagem mandada no seu privado"
    [teclado] = bot.botoes
    [botao] = teclado.inline_keyboard[-1]
    chave = asv.chave_do_envio("novo")
    assert botao.text == "Postei ✅" and botao.callback_data == asv.CALLBACK_POSTEI + chave
    assert len(botao.callback_data.encode()) <= 64
    texto = bot.mensagens[0][1]
    assert "5️⃣ <b>Postou?</b> Toque em <b>Postei ✅</b>" in texto and "conta no plano de hoje" in texto
    assert texto.index("4️⃣") < texto.index("5️⃣")
    assert asv.sem_postei_cobrindo_o_robo("2026-10-05") == 1 and asv.postados_cobrindo_o_robo("2026-10-05") == []
    assert asv.marcar_postado(chave, _as("14:30")) == (asv.MARCADO, True)
    assert asv.marcar_postado(chave, _as("14:40")) == (asv.JA_MARCADO, True)
    assert asv.marcar_postado("0" * 16, _as("14:40")) == (asv.NAO_ACHADO, False)
    assert consultar("SELECT cobrindo, postado_em FROM shopee_video_enviados WHERE id_unico = 'novo'") == (
        "1", "2026-10-05 14:30:00")
    assert asv.postados_cobrindo_o_robo("2026-10-05") == ["novo"] and asv.postados_cobrindo_o_robo("2026-10-06") == []
    assert asv.sem_postei_cobrindo_o_robo("2026-10-05") == 0


def _rotulos(teclado):
    """{rótulo do botão: o link, o texto que ele copia ou "toque"} dos botões, na ordem."""
    return {b.text: b.url or (b.copy_text.text if b.copy_text else "toque")
            for linha in (teclado.inline_keyboard if teclado else []) for b in linha}


def test_os_passos_vem_com_os_botoes_de_abrir_e_de_copiar(monkeypatch):
    # 22/12/2026 (P449 1): postar à mão com menos toques. Embaixo dos passos, um botão abre o produto para favoritar, um
    # copia cada texto e, no privado do Rafael, o Postei ✅ no fim; o link do botão é o mesmo dos passos.
    _preparar(monkeypatch, TEXTOS)

    async def nomes(lista, titulo=""):
        return {nome: "Garrafa que Mantém Gelado 🧊" for nome in lista}

    monkeypatch.setattr(asv, "nomes_no_video", nomes)
    bot = BotComBotao()
    assert rodar(asv.preparar_e_enviar(bot, 42, _as("14:00"))) == asv.MANDADO_NO_PRIVADO
    botoes, passos = _rotulos(bot.botoes[0]), bot.mensagens[0][1]
    assert list(botoes) == ["❤️ Abrir o produto", "Mandar outro ⏭️", "📋 Copiar o título", "🏷️ Copiar o nome do produto",
                            "💬 Copiar o comentário", "Postei ✅"]
    # A dica da estratégia que ele mandou em 16/12, com o botão que traz outro vídeo no lugar.
    assert passos.index("toque no coração") < passos.index("Vídeos em Destaque") < passos.index("3️⃣")
    assert f"🔗 {botoes['❤️ Abrir o produto']}\n" in passos and "Os botões embaixo" in passos
    assert botoes["📋 Copiar o título"] == TEXTOS["titulo"]
    assert botoes["🏷️ Copiar o nome do produto"] == "Garrafa que Mantém Gelado 🧊"
    assert f"<code>{html.escape(botoes['💬 Copiar o comentário'])}</code>" in passos


def test_no_grupo_os_botoes_levam_o_link_do_grupo_e_nao_tem_o_postei(monkeypatch):
    _preparar_do_amigo(monkeypatch)

    async def converter(link, etiqueta, avisar_falha=True):
        return f"https://s.shopee.com.br/{_junta(etiqueta)}-{link.rsplit('/', 1)[-1]}"

    monkeypatch.setattr(asv.api_shopee, "converter_link_shopee", converter)
    bot = BotDoGrupo()
    assert rodar(asv.preparar_para_o_amigo(bot, 42, AMIGO, _as("14:00"))) == asv.MANDADO_AO_AMIGO
    video, passos = bot.envios
    botoes = _rotulos(passos["botoes"])
    assert video["botoes"] is None and "Postei ✅" not in botoes and "Mandar outro ⏭️" not in botoes
    assert "Vídeos em Destaque" not in passos["conteudo"]
    assert botoes["❤️ Abrir o produto"] == "https://s.shopee.com.br/grupoamigos-video-abc"
    assert botoes["📋 Copiar o título"] == TEXTOS["titulo"]


def test_o_texto_que_nao_cabe_no_botao_de_copiar_fica_so_na_mensagem():
    # O Telegram recusa a mensagem inteira com um botão de copiar de mais de 256 letras.
    levam = {"link": "https://s.shopee.com.br/x", "titulo": "a" * 256, "comentario": "b" * 257, "nome": ""}
    assert list(_rotulos(asv.botoes_da_postagem(levam))) == ["❤️ Abrir o produto", "📋 Copiar o título"]
    # O envio guardado antes dos botões vai só com o Postei ✅; sem nada para pôr, nenhum teclado.
    assert list(_rotulos(asv.botoes_da_postagem(None, "novo"))) == ["Postei ✅"]
    assert asv.botoes_da_postagem({}) is None


def test_video_mandado_com_o_robo_no_ar_tem_o_postei_mas_nao_conta_no_plano_dele(monkeypatch):
    _preparar(monkeypatch, TEXTOS)
    bot = BotComBotao()
    assert rodar(asv.preparar_e_enviar(bot, 42, _as("14:00"))) == "postagem mandada no seu privado"
    assert bot.botoes[0].inline_keyboard[-1][0].text == "Postei ✅"
    assert "5️⃣ <b>Postou?</b>" in bot.mensagens[0][1] and "conta no plano" not in bot.mensagens[0][1]
    assert asv.marcar_postado(asv.chave_do_envio("novo"), _as("14:30")) == (asv.MARCADO, False)
    assert asv.postados_cobrindo_o_robo("2026-10-05") == [] and asv.sem_postei_cobrindo_o_robo("2026-10-05") == 0


def test_tabela_dos_enviados_de_antes_ganha_as_colunas_do_postei():
    # No servidor a tabela já existe com as 4 colunas de antes, e o robô também grava nela.
    inserir("CREATE TABLE shopee_video_enviados (id_unico TEXT PRIMARY KEY, enviado_em TEXT, status TEXT, motivo TEXT)")
    inserir("INSERT INTO shopee_video_enviados VALUES ('velho', '2026-10-01 10:00:00', 'enviado', '')")
    asv.registrar("novo", "enviado", "", _as("14:00"), cobrindo=True)
    asv.registrar("do_robo", "robo", "rascunho do robô", _as("14:05"))
    assert consultar("SELECT cobrindo FROM shopee_video_enviados WHERE id_unico = 'novo'") == ("1",)
    assert consultar("SELECT status, cobrindo FROM shopee_video_enviados WHERE id_unico = 'do_robo'") == ("robo", "")
    assert asv.marcar_postado(asv.chave_do_envio("velho"), _as("15:00")) == (asv.MARCADO, False)
    assert asv.marcar_postado(asv.chave_do_envio("do_robo"), _as("15:00")) == (asv.NAO_ACHADO, False)


def test_video_mandado_guarda_o_produto_e_o_postei_o_conta_como_postado():
    # Escolha do Rafael (06/11, P166 1): o robô não repete o produto que o Rafael postou pelo
    # assistente; o envio guarda o número do produto, e só o marcado com Postei ✅ conta.
    from datetime import datetime
    agora = datetime(2026, 11, 5, 10, 0, tzinfo=asv.fuso_horario)
    asv.registrar("v1", "enviado", "", agora, item="123")
    asv.registrar("v2", "enviado", "", agora, item="456")
    asv.registrar("v3", "enviado", "", agora)
    assert asv.itens_postados() == []
    assert asv.marcar_postado(asv.chave_do_envio("v1"), agora)[0] == asv.MARCADO
    assert asv.marcar_postado(asv.chave_do_envio("v3"), agora)[0] == asv.MARCADO
    assert asv.itens_postados() == ["123"]
    # Com desde, só os marcados dali em diante: os 7 dias em que o produto não volta (P307).
    assert asv.itens_postados("2026-11-05 10:00:00") == ["123"] and asv.itens_postados("2026-11-05 10:00:01") == []


# --- O nome de cada produto no vídeo (P265 1) ---

def test_nomes_da_ia_passam_pela_regua():
    # Vídeos do Rafael das 15:26 e 15:27 (21/11): o nome do cartão do produto, curto, sem marca (diretriz 7) e sem
    # promoção (diretriz 14). O que não passa, ou repete o nome de outro, fica com o do anúncio.
    nomes = ["Caneca Personagem X Presente Geek Nerd Colecionável", "Garrafa Térmica Marca Y 1L",
             "Kit Panelas Antiaderente 5 Peças", "Fone Bluetooth Sem Fio", "Escova Secadora 3 em 1"]
    resposta = "Aqui está: " + json.dumps([
        {"n": 1, "nome": "Caneca Geek Colecionável para Presente ☕", "tirados": ["Personagem X"]},
        {"n": 2, "nome": "Garrafa Térmica Marca Y que Mantém Gelado", "tirados": ["Marca Y"]},
        {"n": 3, "nome": "Kit de Panelas com Frete Grátis 🍳", "tirados": []},
        {"n": 4, "nome": "Fone 🎧", "tirados": []},
        {"n": 5, "nome": "Caneca Geek Colecionável para Presente ☕", "tirados": []},
        {"n": 9, "nome": "Produto que não está na lista", "tirados": []},
    ], ensure_ascii=False)
    assert asv.ler_os_nomes(resposta, nomes) == {nomes[0]: "Caneca Geek Colecionável para Presente ☕"}
    assert asv.ler_os_nomes("sem a lista", nomes) == {} and asv.ler_os_nomes(None, nomes) == {}


def test_nome_comprido_demais_fica_de_fora():
    # O nome tem de caber no cartão do vídeo: até LETRAS_MAXIMAS_DO_NOME no contador da Shopee (o emoji vale 2).
    assert asv.nome_valido("Garrafa Térmica que Mantém Gelado 🧊")
    assert not asv.nome_valido("Garrafa Térmica de Inox Que Mantém Gelado o Dia Inteiro 🧊")
    assert not asv.nome_valido("Garrafa Térmica #promo Gelada 🧊")


def test_nomes_no_video_pede_uma_vez_so_para_a_lista(monkeypatch):
    pedidos = []

    async def gerar(prompt, imagens=None):
        pedidos.append(prompt)
        return json.dumps([{"n": 1, "nome": "Caneca Geek Colecionável para Presente ☕", "tirados": []},
                           {"n": 2, "nome": "Garrafa Térmica que Mantém Gelado 🧊", "tirados": []}],
                          ensure_ascii=False)

    monkeypatch.setattr(asv.api_gemini, "gerar_texto_gemini", gerar)
    # O mesmo anúncio duas vezes e o nome vazio não vão ao pedido.
    nomes = rodar(asv.nomes_no_video(["Caneca A", "Garrafa B", "Caneca A", ""]))
    assert nomes == {"Caneca A": "Caneca Geek Colecionável para Presente ☕",
                     "Garrafa B": "Garrafa Térmica que Mantém Gelado 🧊"}
    assert len(pedidos) == 1 and "1. Caneca A\n2. Garrafa B" in pedidos[0]
    assert "diretriz 7" in pedidos[0] and "diretriz 14" in pedidos[0] and "Fiel ao anúncio" in pedidos[0]


def test_o_nome_do_cartao_chama_o_produto_como_o_titulo_do_video(monkeypatch):
    # 31/12/2026, um vídeo do grupo dos amigos: o título dizia "Spray Fixador de Maquiagem", e o cartão, "Primer Facial".
    pedidos = []

    async def gerar(prompt, imagens=None):
        pedidos.append(prompt)
        return json.dumps([{"n": 1, "nome": "Spray Fixador de Maquiagem ✨", "tirados": []}], ensure_ascii=False)

    monkeypatch.setattr(asv.api_gemini, "gerar_texto_gemini", gerar)
    anuncio = "Primer Facial Disfarça Poros Longa Duração"
    titulo = 'Spray fixador de maquiagem que "segura" até o fim da festa #maquiagem #beleza'
    assert rodar(asv.nomes_no_video([anuncio], titulo=titulo)) == {anuncio: "Spray Fixador de Maquiagem ✨"}
    # Só a frase do título vai ao pedido, sem as hashtags e sem as aspas dela, que fechariam as do pedido.
    assert 'com este título, já conferido com a imagem: "Spray fixador de maquiagem que segura até o fim da festa".' in pedidos[0]
    assert "#maquiagem" not in pedidos[0] and "{" not in pedidos[0].split("Produtos:")[1]
    # Sem o título (a vitrine), o pedido é o de antes.
    rodar(asv.nomes_no_video([anuncio]))
    assert "com este título" not in pedidos[1] and "lojas diferentes.\n\nResponda SOMENTE" in pedidos[1]


def test_o_titulo_que_falhou_nao_deixa_o_produto_sem_nome():
    import asyncio

    async def de(resultado):
        async def escreve():
            if isinstance(resultado, Exception):
                raise resultado
            return resultado
        tarefa = asyncio.ensure_future(escreve())
        dito = await asv._titulo_escrito(tarefa)
        tarefa.exception()
        return dito
    assert rodar(de({"titulo": "Mop que torce sozinho"})) == "Mop que torce sozinho"
    assert rodar(de(None)) == rodar(de({})) == rodar(de(RuntimeError("sem a IA"))) == ""


def test_sem_resposta_da_ia_cada_produto_fica_com_o_do_anuncio():
    assert rodar(asv.nomes_no_video(["Caneca A"])) == {} and rodar(asv.nomes_no_video([])) == {}


def test_mensagem_traz_o_nome_de_cada_produto_para_colar():
    # O assistente manda o nome junto, para o Rafael colar em Nome do produto, na janela do Adicionar (P265 1).
    produtos = [{"nome": "Caneca A", "preco": 19.9, "comissao": 8.0},
                {"nome": "Garrafa B", "preco": 29.9, "comissao": 5.0}]
    texto = asv.montar_mensagem(TEXTOS, produtos, "https://s.shopee.com.br/abc",
                                nomes={"Caneca A": "Caneca Geek & Presente ☕"})
    assert "🏷️ <b>Nome no vídeo:</b>" in texto
    assert "1. <code>Caneca Geek &amp; Presente ☕</code>\n2. fica o nome do anúncio" in texto
    # No passo de postar: depois do título e antes do comentário.
    assert texto.index("<code>Copo &lt;Térmico") < texto.index("Nome no vídeo") < texto.index("4️⃣")
    um = asv.montar_mensagem(TEXTOS, produtos[:1], "https://s.shopee.com.br/abc",
                             nomes={"Caneca A": "Caneca Geek de Presente ☕"})
    assert "\n<code>Caneca Geek de Presente ☕</code>\n" in um
    assert "Nome no vídeo" not in asv.montar_mensagem(TEXTOS, produtos, "https://s.shopee.com.br/abc")


def test_envio_manda_o_nome_da_ia_para_colar(monkeypatch):
    _preparar(monkeypatch, TEXTOS)

    async def gerar(prompt, imagens=None):
        return '[{"n": 1, "nome": "Garrafa Térmica que Mantém Gelado 🧊", "tirados": []}]'

    monkeypatch.setattr(asv.api_gemini, "gerar_texto_gemini", gerar)
    bot = Bot()
    assert rodar(asv.preparar_e_enviar(bot, 42, _as("14:00"))) == "postagem mandada no seu privado"
    assert "<code>Garrafa Térmica que Mantém Gelado 🧊</code>" in bot.mensagens[0][1]


# --- Grupo dos amigos (P271 2 a P277 1) ---

class BotDoGrupo:
    """O bot falso do grupo dos amigos: guarda cada envio com o destino e a mensagem a que responde."""

    def __init__(self):
        self.envios, self.proximo = [], 100

    def _guardar(self, tipo, chat_id, conteudo, kw):
        self.proximo += 1
        resposta = kw.get("reply_parameters")
        self.envios.append({"tipo": tipo, "chat": chat_id, "conteudo": conteudo, "id": self.proximo,
                            "responde_a": getattr(resposta, "message_id", None), "botoes": kw.get("reply_markup")})
        return SimpleNamespace(message_id=self.proximo)

    async def send_message(self, chat_id, text, **kw):
        return self._guardar("mensagem", chat_id, text, kw)

    async def send_video(self, chat_id, video, **kw):
        return self._guardar("video", chat_id, kw.get("caption", ""), kw)


AMIGO = {"id": 7, "mencao": "@ana_teste", "grupo": -1001, "responder_a": 55}
LEGENDA_2 = LEGENDA.replace("https://s.shopee.com.br/abc", "https://s.shopee.com.br/def")


def _preparar_do_amigo(monkeypatch, textos=TEXTOS):
    """
    Dois vídeos na fonte, cada um com um produto (o do link abc é o 11, o do def é o 22). O link convertido sai sem a
    rede: https://s.shopee.com.br/rafa-ETIQUETA/o fim do link da fonte.
    """
    async def gerar(arquivo, nome="", leves=False, **_k):
        return textos

    async def produtos(link):
        item = "11" if link.endswith("abc") else "22"
        return [{"nome": "Garrafa", "preco": 19.9, "comissao": 8.0, "item": item}], link

    async def converter(link, etiqueta):
        return f"https://s.shopee.com.br/rafa-{_junta(etiqueta)}/{link.rsplit('/', 1)[-1]}"

    monkeypatch.setattr(asv, "gerar_textos", gerar)
    monkeypatch.setattr(asv, "produtos_do_link", produtos)
    monkeypatch.setattr(asv.api_shopee, "converter_link_shopee", converter)
    _fila(("novo", LEGENDA, "archive/novo.mp4", "2026-10-02 10:00"),
          ("velho", LEGENDA_2, "archive/velho.mp4", "2026-10-01 10:00"))


def test_amigo_recebe_no_grupo_em_resposta_ao_pedido_e_o_video_nao_vai_a_mais_ninguem(monkeypatch):
    # Decisão do Rafael (P272 2 e P277 1): o vídeo vai no grupo, em resposta à mensagem do pedido, com os passos em
    # resposta ao vídeo e sem o Postei ✅, que é do plano dele; cada vídeo vai a uma pessoa só (P271 2).
    _preparar_do_amigo(monkeypatch)
    bot = BotDoGrupo()
    assert rodar(asv.preparar_para_o_amigo(bot, 42, AMIGO, _as("14:00"))) == asv.MANDADO_AO_AMIGO
    video, passos = bot.envios
    assert video["tipo"] == "video" and video["chat"] == -1001 and video["responde_a"] == 55
    assert "@ana_teste" in video["conteudo"]
    assert passos["chat"] == -1001 and passos["responde_a"] == video["id"] and "Postei ✅" not in _rotulos(passos["botoes"])
    assert passos["conteudo"].startswith("🎬 @ana_teste, a sua postagem para a Shopee Vídeo está pronta")
    assert "4️⃣" in passos["conteudo"] and "5️⃣" not in passos["conteudo"] and "Postei" not in passos["conteudo"]
    assert consultar("SELECT status, item, amigo FROM shopee_video_enviados WHERE id_unico = 'novo'") == (
        "enviado", "11", "7")
    # O vídeo não volta para ninguém (nem para o Rafael), e o do amigo não conta no plano do dia do assistente.
    assert asv.proximo_video()["id"] == "velho" and asv.enviados_hoje(_as("15:00")) == 0
    assert asv.enviados_aos_amigos(_as("15:00")) == (1, 1) and asv.itens_do_amigo(7) == {"11"}
    assert asv.itens_postados() == []
    # A mensagem do Rafael continua com o Postei ✅.
    assert "5️⃣ <b>Postou?</b>" in asv.montar_mensagem(TEXTOS, [], "https://s.shopee.com.br/abc")


def test_pedido_do_rafael_no_grupo_vai_ao_privado_com_o_postei_e_ao_grupo(monkeypatch):
    # P281 1: o vídeo que o Rafael pede pelo botão do grupo é preparado como o Enviar 1 Agora e vai ao privado, com o
    # Postei ✅, e o mesmo vídeo ao grupo, em resposta ao pedido, com os passos sem o Postei ✅. Fica anotado como dele
    # (sem amigo): o produto conta para não repetir para ele (P166 1).
    _preparar_do_amigo(monkeypatch)
    bot = BotDoGrupo()
    rafael = {"id": 42, "mencao": "@rafa_teste", "grupo": -1001, "responder_a": 77}
    assert rodar(asv.preparar_e_enviar(bot, 42, _as("14:00"), no_grupo=rafael)) == asv.MANDADO_NO_PRIVADO
    video, passos, no_grupo, passos_no_grupo = bot.envios
    assert (video["tipo"], video["chat"], passos["chat"]) == ("video", 42, 42)
    assert "Postei ✅" in _rotulos(passos["botoes"]) and "5️⃣ <b>Postou?</b>" in passos["conteudo"]
    assert (no_grupo["tipo"], no_grupo["chat"], no_grupo["responde_a"]) == ("video", -1001, 77)
    assert "@rafa_teste" in no_grupo["conteudo"]
    assert passos_no_grupo["responde_a"] == no_grupo["id"] and "Postei ✅" not in _rotulos(passos_no_grupo["botoes"])
    assert passos_no_grupo["conteudo"].startswith("🎬 @rafa_teste, a sua postagem") and \
        "Postei" not in passos_no_grupo["conteudo"]
    assert consultar("SELECT status, item, amigo FROM shopee_video_enviados WHERE id_unico = 'novo'") == (
        "enviado", "11", "")
    # Pelo privado (o Enviar 1 Agora), só no privado.
    bot = BotDoGrupo()
    assert rodar(asv.preparar_e_enviar(bot, 42, _as("14:05"))) == asv.MANDADO_NO_PRIVADO
    assert {envio["chat"] for envio in bot.envios} == {42}


def test_o_video_sem_fala_do_rafael_vai_narrado_e_os_passos_lembram_do_rotulo_de_ia(monkeypatch):
    # Escolha do Rafael (03/12, P355 1): metade dos vídeos sem fala vai com a narração na voz de mulher, também no modo
    # assistente; a voz é sintética, e os passos lembram de ligar o Rótulo de conteúdo gerado por IA (P8). O vídeo de um
    # amigo do grupo também, por sorteio, fora da medição (P447 1).
    import db
    import edicao_video
    import postador_shopee_video as ps
    db.salvar_config("shopee_video", {"edicao_ligada": True})
    narrados, editados, medidos = [], [], []

    def narrar_para_postar(video, nome, destino, sorteada=False):
        narrados.append((video, nome, sorteada))
        with open(destino, "wb") as arquivo:
            arquivo.write(b"narrado")
        return asv.narracao.COM_A_VOZ

    def editar_para_postar(video, foto, destino, produto="", avisos=False, medir_a_abertura=False, **_opcoes):
        medidos.append(medir_a_abertura)
        conteudo = None
        if os.path.exists(video):
            with open(video, "rb") as arquivo:
                conteudo = arquivo.read()
        editados.append((video, conteudo))
        with open(destino, "wb") as arquivo:
            arquivo.write(b"editado")
        return "", edicao_video.COM_LEGENDAS, ""

    async def produtos(link):
        item = "11" if link.endswith("abc") else "22"
        return [{"nome": "Garrafa", "preco": 19.9, "comissao": 8.0, "imagem": "https://cf.shopee.com.br/g",
                 "item": item}], link

    async def converter(link, etiqueta):
        return f"https://s.shopee.com.br/rafa-{_junta(etiqueta)}/{link.rsplit('/', 1)[-1]}"

    async def gerar(arquivo, nome="", leves=False, **_k):
        return TEXTOS

    monkeypatch.setattr(asv, "gerar_textos", gerar)
    monkeypatch.setattr(asv, "produtos_do_link", produtos)
    monkeypatch.setattr(ps, "baixar_foto", lambda endereco: b"foto")
    monkeypatch.setattr(edicao_video, "editar_para_postar", editar_para_postar)
    monkeypatch.setattr(asv.narracao, "narrar_para_postar", narrar_para_postar)
    monkeypatch.setattr(asv.api_shopee, "converter_link_shopee", converter)
    _fila(("novo", LEGENDA, "archive/novo.mp4", "2026-10-02 10:00"),
          ("velho", LEGENDA_2, "archive/velho.mp4", "2026-10-01 10:00"))
    bot = BotDoGrupo()
    assert rodar(asv.preparar_e_enviar(bot, 42, _as("14:00"))) == asv.MANDADO_NO_PRIVADO
    assert narrados == [("archive/novo.mp4", "Garrafa", False)]
    # A edição recebe o vídeo narrado, que sai do disco depois dela.
    assert editados[0][1] == b"narrado" and editados[0][0].endswith("_narrado.mp4")
    assert not os.path.exists(editados[0][0])
    assert "ligue o Rótulo de conteúdo gerado por IA" in bot.envios[-1]["conteudo"]
    # A vez da voz fica no vídeo mandado, para a comparação das vendas (P443 1).
    assert consultar("SELECT narracao FROM shopee_video_enviados WHERE id_unico = 'novo'") == ("voz",)
    # O do amigo vai narrado quando o sorteio dá a voz, com o lembrete do Rótulo de IA nos passos, e fora da medição.
    assert rodar(asv.preparar_para_o_amigo(bot, 42, AMIGO, _as("14:05"))) == asv.MANDADO_AO_AMIGO
    assert narrados[1:] == [("archive/velho.mp4", "Garrafa", True)] and editados[-1][1] == b"narrado"
    assert consultar("SELECT narracao FROM shopee_video_enviados WHERE id_unico = 'velho'") == ("",)
    assert "ligue o Rótulo de conteúdo gerado por IA" in bot.envios[-1]["conteudo"]
    assert "Rótulo de conteúdo gerado por IA" not in asv.montar_mensagem(TEXTOS, [], "https://s.shopee.com.br/abc")
    # A frase do começo na fórmula (P390 1): o vídeo do Rafael entra na medição, e o do grupo dos amigos, não.
    assert medidos == [True, False]


def test_o_video_do_rafael_com_alguem_falando_e_a_musica_abafando_vai_separado(monkeypatch):
    # Escolha do Rafael (10/12, P371 1): no modo assistente, o vídeo em que alguém fala por cima de uma música que
    # abafa a fala vai com a fala separada e a música bem baixa, sem o lembrete do Rótulo de IA (a voz é a do vídeo).
    # O do grupo dos amigos também, desde 27/12/2026 ("Se pudesse ser igual, ficaria legal, né?").
    import db
    import edicao_video
    import postador_shopee_video as ps
    db.salvar_config("shopee_video", {"edicao_ligada": True})
    separados, editados = [], []

    def separar_para_postar(video, destino):
        separados.append(video)
        with open(destino, "wb") as arquivo:
            arquivo.write(b"separado")
        return asv.separacao.SEPARADO

    def editar_para_postar(video, foto, destino, produto="", avisos=False, **_opcoes):
        conteudo = None
        if os.path.exists(video):
            with open(video, "rb") as arquivo:
                conteudo = arquivo.read()
        editados.append((video, conteudo))
        with open(destino, "wb") as arquivo:
            arquivo.write(b"editado")
        return "", edicao_video.COM_LEGENDAS, ""

    async def produtos(link):
        item = "11" if link.endswith("abc") else "22"
        return [{"nome": "Garrafa", "preco": 19.9, "comissao": 8.0, "imagem": "https://cf.shopee.com.br/g",
                 "item": item}], link

    async def converter(link, etiqueta):
        return f"https://s.shopee.com.br/rafa-{_junta(etiqueta)}/{link.rsplit('/', 1)[-1]}"

    async def gerar(arquivo, nome="", leves=False, **_k):
        return TEXTOS

    monkeypatch.setattr(asv, "gerar_textos", gerar)
    monkeypatch.setattr(asv, "produtos_do_link", produtos)
    monkeypatch.setattr(ps, "baixar_foto", lambda endereco: b"foto")
    monkeypatch.setattr(edicao_video, "editar_para_postar", editar_para_postar)
    monkeypatch.setattr(asv.narracao, "narrar_para_postar", lambda video, nome, destino, **_opcoes: "")
    monkeypatch.setattr(asv.separacao, "separar_para_postar", separar_para_postar)
    monkeypatch.setattr(asv.api_shopee, "converter_link_shopee", converter)
    _fila(("novo", LEGENDA, "archive/novo.mp4", "2026-10-02 10:00"),
          ("velho", LEGENDA_2, "archive/velho.mp4", "2026-10-01 10:00"))
    bot = BotDoGrupo()
    assert rodar(asv.preparar_e_enviar(bot, 42, _as("14:00"))) == asv.MANDADO_NO_PRIVADO
    assert separados == ["archive/novo.mp4"]
    # A edição recebe o vídeo separado, que sai do disco depois dela.
    assert editados[0][1] == b"separado" and editados[0][0].endswith("_separado.mp4")
    assert not os.path.exists(editados[0][0])
    assert "Rótulo de conteúdo gerado por IA" not in bot.envios[-1]["conteudo"]
    # O do grupo dos amigos também.
    assert rodar(asv.preparar_para_o_amigo(bot, 42, AMIGO, _as("14:05"))) == asv.MANDADO_AO_AMIGO
    assert separados == ["archive/novo.mp4", "archive/velho.mp4"] and editados[-1][1] == b"separado"

def test_comentario_para_colar_fala_do_cupom_do_video_so_com_ele():
    # Escolha do Rafael (26/11, P314 1): com o cupom do vídeo valendo, o pedido do comentário diz o cupom e o que não
    # prometer; sem ele, o pedido fica como antes.
    import robo_shopee_video as robo
    com = asv.montar_prompt("Garrafa", cupom=robo.CUPOM_DO_VIDEO)
    assert "Hoje quem compra pelo vídeo pode usar " + robo.CUPOM_DO_VIDEO in com
    assert "sem prometer mais do que ele diz" in com and "o título segue como acima" in com
    assert "Hoje quem compra pelo vídeo" not in asv.montar_prompt("Garrafa")
    assert asv.montar_prompt("Garrafa").count("É proibido usar") == 1


def test_assistente_e_grupo_dos_amigos_com_o_cupom_do_video_na_chamada_e_no_comentario(monkeypatch):
    # Escolha do Rafael (26/11, P314 1): enquanto o cupom do vídeo vale (a leitura do dia do robô em Meus Cupons), o
    # vídeo editado do assistente e o do grupo dos amigos levam o cupom na chamada, o comentário para colar fala dele,
    # e o registro diz se a IA falou; sem ele valendo, tudo como antes.
    import db
    import edicao_video
    import postador_shopee_video as ps
    import robo_shopee_video as robo
    db.salvar_config("shopee_video", {"edicao_ligada": True})
    pedidos, edicoes = [], []

    async def gerar(arquivo, nome="", leves=False, cupom="", **_k):
        pedidos.append(cupom)
        return dict(TEXTOS, comentario="Frete grátis pelo vídeo #casa" if cupom else TEXTOS["comentario"])

    async def produtos(link):
        item = "11" if link.endswith("abc") else "22"
        return [{"nome": "Garrafa", "preco": 19.9, "comissao": 8.0, "imagem": "https://cf.shopee.com.br/g",
                 "item": item}], link

    def editar_para_postar(video, foto, destino, produto="", avisos=False, cupom="", **_opcoes):
        edicoes.append(cupom)
        with open(destino, "wb") as arquivo:
            arquivo.write(b"editado")
        return "", edicao_video.COM_LEGENDAS, ""

    async def converter(link, etiqueta):
        return f"https://s.shopee.com.br/rafa-{_junta(etiqueta)}/{link.rsplit('/', 1)[-1]}"

    monkeypatch.setattr(asv, "gerar_textos", gerar)
    monkeypatch.setattr(asv, "produtos_do_link", produtos)
    monkeypatch.setattr(ps, "baixar_foto", lambda endereco: b"foto")
    monkeypatch.setattr(edicao_video, "editar_para_postar", editar_para_postar)
    monkeypatch.setattr(asv.api_shopee, "converter_link_shopee", converter)
    db.salvar_config(robo.CHAVE_DO_CUPOM_DO_VIDEO,
                     {"lotes": [{"de": "2026-10-05 00:00:00", "ate": "2026-10-05 23:59:59"}]})
    _fila(("novo", LEGENDA, "archive/novo.mp4", "2026-10-02 10:00"),
          ("velho", LEGENDA_2, "archive/velho.mp4", "2026-10-01 10:00"))
    bot = BotDoGrupo()
    assert rodar(asv.preparar_e_enviar(bot, 42, _as("14:00"))) == asv.MANDADO_NO_PRIVADO
    assert edicoes == [robo.CUPOM_DO_VIDEO] and pedidos and set(pedidos) == {robo.CUPOM_DO_VIDEO}
    assert "Frete grátis pelo vídeo" in bot.envios[-1]["conteudo"]
    assert consultar("SELECT resultado, detalhe FROM registro_processos "
                     "WHERE processo = 'cupom do vídeo: comentário do assistente'") == ("com o cupom", "")
    # O do grupo dos amigos também.
    assert rodar(asv.preparar_para_o_amigo(bot, 42, AMIGO, _as("14:05"))) == asv.MANDADO_AO_AMIGO
    assert edicoes == [robo.CUPOM_DO_VIDEO] * 2 and "Frete grátis pelo vídeo" in bot.envios[-1]["conteudo"]
    assert consultar("SELECT resultado FROM registro_processos "
                     "WHERE processo = 'cupom do vídeo: comentário do grupo dos amigos'") == ("com o cupom",)
    # Com o lote vencido, nada do cupom: nem no vídeo nem no pedido do comentário.
    assert asv.cupom_do_video(_as("14:05", dia=6)) == ""


def test_comentario_para_colar_no_padrao_do_comentario_do_robo_depois_do_post(monkeypatch):
    # Pedido do Rafael (vídeo de 26/11, 20:07): o comentário para colar do assistente e do grupo dos amigos sai no
    # padrão do comentário que o robô faz no vídeo depois do post (curto, sem hashtag), pelo mesmo gerador, com o cupom
    # enquanto ele vale e diferente dos últimos dos vídeos dele; o título continua o do Gem.
    import db
    import interacoes_shopee_video as interacoes
    import robo_shopee_video as robo
    _preparar_do_amigo(monkeypatch)
    pedidos, respostas = [], ["Esse aqui vale muito a pena! Ele está nos produtos do vídeo", "Use o frete grátis!"]

    async def gerar(arquivo, nome="", leves=False, cupom="", **_k):
        return TEXTOS

    async def gerar_proprio(produto="", titulo="", anteriores=(), cupom=""):
        pedidos.append((produto, titulo, list(anteriores), cupom))
        return respostas.pop(0)

    monkeypatch.setattr(asv, "gerar_textos", gerar)
    monkeypatch.setattr(interacoes, "gerar_proprio", gerar_proprio)
    robo.gravar_estado(proprio_textos=["Feito pelo robô"])
    bot = BotDoGrupo()
    assert rodar(asv.preparar_e_enviar(bot, 42, _as("14:00"))) == asv.MANDADO_NO_PRIVADO
    passos = bot.envios[-1]["conteudo"]
    assert "4️⃣ <b>Depois de postar, comente</b> no vídeo (toque para copiar):\n" \
           "<code>Esse aqui vale muito a pena! Ele está nos produtos do vídeo</code>" in passos
    assert "Gelado &amp; bom #casa" not in passos and "<code>Copo &lt;Térmico&gt; 🧊 #copo</code>" in passos
    assert pedidos == [("Garrafa", TEXTOS["titulo"], ["Feito pelo robô"], "")]
    # O comentário do Gem que veio da IA fica como veio (o texto de cada envio é outro).
    assert TEXTOS["comentario"] == "Gelado & bom #casa"
    assert consultar("SELECT resultado, detalhe, ok FROM registro_processos "
                     "WHERE processo = 'assistente: comentário para colar'") == ("curto", "privado", 1)
    # O do grupo dos amigos também, com o cupom que vale e diferente do de antes, que entrou na lista do robô.
    db.salvar_config(robo.CHAVE_DO_CUPOM_DO_VIDEO,
                     {"lotes": [{"de": "2026-10-05 00:00:00", "ate": "2026-10-05 23:59:59"}]})
    assert rodar(asv.preparar_para_o_amigo(bot, 42, AMIGO, _as("14:05"))) == asv.MANDADO_AO_AMIGO
    assert "<code>Use o frete grátis!</code>" in bot.envios[-1]["conteudo"]
    assert pedidos[1][2:] == (["Feito pelo robô", "Esse aqui vale muito a pena! Ele está nos produtos do vídeo"],
                              robo.CUPOM_DO_VIDEO)
    assert robo.ler_estado()["proprio_textos"][-1] == "Use o frete grátis!"
    assert consultar("SELECT resultado, detalhe FROM registro_processos "
                     "WHERE processo = 'assistente: comentário para colar' AND detalhe LIKE 'grupo%'") == (
        "curto", "grupo dos amigos")
    assert consultar("SELECT resultado FROM registro_processos "
                     "WHERE processo = 'cupom do vídeo: comentário do grupo dos amigos'") == ("com o cupom",)


def test_comentario_para_colar_diz_o_preco_com_o_cupom_de_valor_e_minimo(monkeypatch):
    # Escolha do Rafael (29/11/2026, P338 1): enquanto vale o cupom exclusivo para vídeo com valor e mínimo, o
    # comentário para colar do assistente e o do grupo dos amigos dizem o preço com ele, e o registro diz se a IA disse.
    import db
    import interacoes_shopee_video as interacoes
    import robo_shopee_video as robo
    _preparar_do_amigo(monkeypatch)
    pedidos = []

    async def gerar_proprio(produto="", titulo="", anteriores=(), cupom="", cupom_com_o_preco="", preco=""):
        pedidos.append(preco)
        return f"Com o cupom do vídeo sai a partir de {preco}!" if len(pedidos) == 1 else "Corre que vale a pena!"

    monkeypatch.setattr(interacoes, "gerar_proprio", gerar_proprio)
    db.salvar_config(robo.CHAVE_DO_CUPOM_DO_VIDEO, {"com_minimo": [
        {"de": "2026-10-05 00:00:00", "ate": "2026-10-05 23:59:59", "desconto": 5.0, "minimo": 15.0}]})
    bot = BotDoGrupo()
    # A garrafa de R$ 19,90 sai a partir de R$ 14,90 com o cupom de R$ 5 em compras acima de R$ 15.
    assert rodar(asv.preparar_e_enviar(bot, 42, _as("14:00"))) == asv.MANDADO_NO_PRIVADO
    assert "<code>Com o cupom do vídeo sai a partir de R$ 14,90!</code>" in bot.envios[-1]["conteudo"]
    assert consultar("SELECT resultado, detalhe FROM registro_processos "
                     "WHERE processo = 'cupom do vídeo: preço no comentário do assistente'") == ("com o preço", "")
    assert rodar(asv.preparar_para_o_amigo(bot, 42, AMIGO, _as("14:05"))) == asv.MANDADO_AO_AMIGO
    assert consultar("SELECT resultado, detalhe FROM registro_processos "
                     "WHERE processo = 'cupom do vídeo: preço no comentário do grupo dos amigos'") == (
        "sem o preço", "a IA não disse o preço com o cupom")
    assert pedidos == ["R$ 14,90", "R$ 14,90"]
    # Sem o cupom valendo, o pedido vai sem o preço.
    assert asv.cupom_para_o_preco(19.9, _as("14:05", dia=6)) is None


def test_comentario_para_colar_com_o_cupom_restrito_fala_dele_sem_o_preco(monkeypatch):
    # Escolha do Rafael (04/12/2026, P360 1): com o cupom do vídeo restrito pelas Condições a produtos selecionados, o
    # comentário para colar fala dele sem o preço com ele, e o registro diz se ficou sem valor em reais.
    import interacoes_shopee_video as interacoes
    import robo_shopee_video as robo
    pedidos = []

    async def gerar_proprio(produto="", titulo="", anteriores=(), **cupons):
        pedidos.append(cupons)
        return "Confere no carrinho se o cupom do vídeo vale para ele!"

    monkeypatch.setattr(interacoes, "gerar_proprio", gerar_proprio)
    restrito = {"de": "2026-10-05 00:00:00", "ate": "2026-10-05 23:59:59", "desconto": 5.0, "minimo": 15.0,
                "restrito": True, "com_cupom": 14.9}
    assert rodar(asv.comentario_curto("Garrafa", "Garrafa térmica", "", restrito)) == (
        "Confere no carrinho se o cupom do vídeo vale para ele!")
    assert pedidos == [{"cupom_restrito": robo.CUPOM_RESTRITO}]
    asv.anotar_o_preco_no_comentario("Confere no carrinho se o cupom vale!", restrito, amigo=True)
    asv.anotar_o_preco_no_comentario("Sai por R$ 14,90 com o cupom!", restrito)
    assert consultar("SELECT resultado, detalhe FROM registro_processos WHERE processo = ?",
                     asv.PROCESSO_DO_PRECO_NO_GRUPO) == ("cupom restrito, sem o preço", "")
    assert consultar("SELECT resultado, detalhe FROM registro_processos WHERE processo = ?",
                     asv.PROCESSO_DO_PRECO_NO_COMENTARIO) == (
        "cupom restrito, com valor", "a IA escreveu um valor em reais com o cupom restrito")


def test_comentario_para_colar_sem_a_resposta_da_ia_vai_o_do_gem(monkeypatch):
    # Sem o comentário curto (a IA não respondeu), vai o comentário do Gem, como antes, e o registro diz.
    import interacoes_shopee_video as interacoes
    import robo_shopee_video as robo
    _preparar_do_amigo(monkeypatch)

    async def sem_resposta(produto="", titulo="", anteriores=(), cupom=""):
        return None

    monkeypatch.setattr(interacoes, "gerar_proprio", sem_resposta)
    bot = BotDoGrupo()
    assert rodar(asv.preparar_e_enviar(bot, 42, _as("14:00"))) == asv.MANDADO_NO_PRIVADO
    assert "<code>Gelado &amp; bom #casa</code>" in bot.envios[-1]["conteudo"]
    assert consultar("SELECT resultado, detalhe, ok FROM registro_processos "
                     "WHERE processo = 'assistente: comentário para colar'") == (
        "o do Gem", "privado - sem a resposta da IA", 0)
    assert not robo.ler_estado().get("proprio_textos")


def test_link_que_vai_ao_grupo_dos_amigos_e_o_do_rafael_com_a_etiqueta_do_grupo(monkeypatch):
    # Pedido do Rafael (22/11): o link dos passos no grupo é o dele, convertido com a etiqueta do grupo, para a compra
    # de quem o abre, nos 7 dias da Shopee, dar a comissão a ele. No privado dele, o link continua o da fonte.
    _preparar_do_amigo(monkeypatch)
    bot = BotDoGrupo()
    assert rodar(asv.preparar_para_o_amigo(bot, 42, AMIGO, _as("14:00"))) == asv.MANDADO_AO_AMIGO
    passos = bot.envios[-1]["conteudo"]
    assert "🔗 https://s.shopee.com.br/rafa-grupoamigos-video/abc\n" in passos
    assert "s.shopee.com.br/abc" not in passos
    bot = BotDoGrupo()
    rafael = {"id": 42, "mencao": "@rafa_teste", "grupo": -1001, "responder_a": 77}
    assert rodar(asv.preparar_e_enviar(bot, 42, _as("14:05"), no_grupo=rafael)) == asv.MANDADO_NO_PRIVADO
    no_privado, no_grupo = bot.envios[1], bot.envios[3]
    assert no_privado["chat"] == 42 and "🔗 https://s.shopee.com.br/def\n" in no_privado["conteudo"]
    assert no_grupo["chat"] == -1001 and "🔗 https://s.shopee.com.br/rafa-grupoamigos-video/def\n" in no_grupo["conteudo"]


# --- Os links a mais (P283 1) ---

MAIS_DOIS = [{"nome": "Garrafa Loja B", "preco": 21.0, "comissao": 12.0, "endereco": "https://shopee.com.br/product/2/22",
              "item": "22"},
             {"nome": "Garrafa Loja C", "preco": 20.0, "comissao": 10.0, "endereco": "https://shopee.com.br/product/3/33",
              "item": "33"}]


def test_links_a_mais_vao_depois_do_produto_do_video_no_privado_e_no_grupo(monkeypatch):
    # P283 1: até 6 links, o do vídeo e o mesmo produto em outras lojas, para o Rafael e os amigos; cada link a mais
    # com o link curto na etiqueta de quem abre (o do Rafael no privado, o do grupo no grupo).
    _preparar_do_amigo(monkeypatch)
    pedidos = []

    async def links(video, produtos, do_rafael=True):
        pedidos.append(do_rafael)
        return [dict(p) for p in MAIS_DOIS]

    async def converter(link, etiqueta, avisar_falha=True):
        return f"https://s.shopee.com.br/{_junta(etiqueta)}-{link.rsplit('/', 1)[-1]}"

    monkeypatch.setattr(asv, "links_a_mais", links)
    monkeypatch.setattr(asv.api_shopee, "converter_link_shopee", converter)
    bot = BotDoGrupo()
    assert rodar(asv.preparar_para_o_amigo(bot, 42, AMIGO, _as("14:00"))) == asv.MANDADO_AO_AMIGO
    passos = bot.envios[-1]["conteudo"]
    assert ("1. Garrafa: R$ 19,90, comissão 8%\n🔗 https://s.shopee.com.br/grupoamigos-video-abc\n"
            "2. Garrafa Loja B: R$ 21,00, comissão 12%\n🔗 https://s.shopee.com.br/grupoamigos-video-22\n"
            "3. Garrafa Loja C: R$ 20,00, comissão 10%\n🔗 https://s.shopee.com.br/grupoamigos-video-33\n") in passos
    assert "Abra cada link" in passos and "os produtos, na ordem da lista" in passos
    bot = Bot()
    assert rodar(asv.preparar_e_enviar(bot, 42, _as("14:05"))) == asv.MANDADO_NO_PRIVADO
    privado = bot.mensagens[0][1]
    assert "🔗 https://s.shopee.com.br/def\n2. Garrafa Loja B" in privado
    assert "https://s.shopee.com.br/shopeevideo-22" in privado and "grupoamigos" not in privado
    # Os do amigo não seguem os produtos a mais do robô (a conta é dele); os do Rafael, sim.
    assert pedidos == [False, True]


def test_sem_links_a_mais_a_mensagem_fica_como_antes(monkeypatch):
    _preparar(monkeypatch, TEXTOS)

    async def nenhum(video, produtos, do_rafael=True):
        return []

    monkeypatch.setattr(asv, "links_a_mais", nenhum)
    bot = Bot()
    assert rodar(asv.preparar_e_enviar(bot, 42, _as("14:00"))) == asv.MANDADO_NO_PRIVADO
    assert "2️⃣ <b>Favorite o produto</b> ❤️\nGarrafa: R$ 19,90" in bot.mensagens[0][1]


def _oferta(nome, preco, comissao, item, vendas=500, nota="4.8"):
    return {"productName": nome, "priceMin": str(preco), "commissionRate": str(comissao / 100),
            "productLink": f"https://shopee.com.br/product/9/{item}", "itemId": item, "imageUrl": f"foto-{item}",
            "sales": vendas, "ratingStar": nota}


def test_links_a_mais_buscam_o_mesmo_produto_e_a_ia_confere_pela_foto(monkeypatch):
    # A busca da API pelo nome; ficam os de nome parecido, até 25% mais caros, do que paga mais por venda para o que
    # paga menos; a IA confirma pela foto, e o de outra cor fica de fora (P142 1). No máximo 5 além do do vídeo.
    import postador_shopee_video as ps
    import robo_shopee_video as robo
    original = {"nome": "Garrafa Térmica Inox 500ml Azul", "preco": 50.0, "comissao": 10.0, "imagem": "foto-1",
                "item": "1"}
    ofertas = [_oferta("Garrafa Térmica Inox 500ml Azul Loja A", 55.0, 20.0, "2"),
               _oferta("Garrafa Térmica Inox 500ml Azul Loja B", 52.0, 30.0, "3"),
               _oferta("Garrafa Térmica Inox 500ml Azul Cara", 70.0, 30.0, "4"),
               _oferta("Cadeira de Escritório Giratória", 50.0, 30.0, "5"),
               _oferta("Garrafa Térmica Inox 500ml Azul Rosa", 51.0, 25.0, "6"),
               _oferta("Garrafa Térmica Inox 500ml Azul", 50.0, 10.0, "1")]
    conferidos = []

    async def buscar(termo, limite=10, sort_type=2, **kw):
        return ofertas

    def conferir(video, nome, anuncios, capa=None, precos=(), preco_do_post=None, outra_cor=None, **kw):
        conferidos.append([n for n, _f in anuncios])
        # Confirma os três de nome e preço parecidos; o rosa é o mesmo modelo em outra cor.
        rosa = [n for n, _f in anuncios].index("Garrafa Térmica Inox 500ml Azul Rosa")
        outra_cor.add(rosa)
        return list(range(len(anuncios))), ""

    monkeypatch.setattr(robo, "foto_do_anuncio", lambda endereco: b"foto" if endereco else None)
    monkeypatch.setattr(robo, "sem_os_a_mais", lambda: None)
    monkeypatch.setattr(asv.api_shopee, "buscar_ofertas_shopee", buscar)
    monkeypatch.setattr(ps, "ia_confere_iguais", conferir)
    mais = rodar(asv.links_a_mais({"arquivo": "v.mp4"}, [original]))
    # O mais caro (40% acima), o de outro nome e o próprio produto do vídeo nem vão à IA.
    assert conferidos == [["Garrafa Térmica Inox 500ml Azul Loja B", "Garrafa Térmica Inox 500ml Azul Rosa",
                           "Garrafa Térmica Inox 500ml Azul Loja A"]]
    assert [m["item"] for m in mais] == ["3", "2"]
    # A comissão é a do vídeo (P297 1): os 30% da API são 1,5% da Shopee e 27% do vendedor.
    assert mais[0] == {"nome": "Garrafa Térmica Inox 500ml Azul Loja B", "preco": 52.0, "comissao": 28.5,
                       "endereco": "https://shopee.com.br/product/9/3", "item": "3"}
    # Nos vídeos do Rafael, sem os produtos a mais do robô (desligados ou pelos pontos), nenhum; os do amigo seguem.
    monkeypatch.setattr(robo, "sem_os_a_mais", lambda: ("nenhum - desligados", ""))
    assert rodar(asv.links_a_mais({"arquivo": "v.mp4"}, [original])) == []
    assert len(rodar(asv.links_a_mais({"arquivo": "v.mp4"}, [original], do_rafael=False))) == 2
    # Sem o preço do produto do link ou no vídeo de link de vídeo (sem produto), nenhum, sem buscar.
    assert rodar(asv.links_a_mais({"arquivo": "v.mp4"}, [{**original, "preco": 0}], do_rafael=False)) == []
    assert rodar(asv.links_a_mais({"arquivo": "v.mp4"}, [], do_rafael=False)) == []
    assert len(conferidos) == 2


def test_links_a_mais_so_com_anuncio_de_nota_e_vendidos(monkeypatch):
    # Escolha do Rafael (26/11/2026, P309 1): nos links a mais, o anúncio sem a nota 4,5 ou os 100 vendidos nem vai
    # à IA, mesmo pagando mais.
    import postador_shopee_video as ps
    import robo_shopee_video as robo
    original = {"nome": "Garrafa Térmica Inox 500ml Azul", "preco": 50.0, "comissao": 10.0, "imagem": "foto-1",
                "item": "1"}
    ofertas = [_oferta("Garrafa Térmica Inox 500ml Azul Loja A", 52.0, 40.0, "2", vendas=10),
               _oferta("Garrafa Térmica Inox 500ml Azul Loja B", 52.0, 20.0, "3", nota="4.3"),
               _oferta("Garrafa Térmica Inox 500ml Azul Loja C", 52.0, 15.0, "4")]
    conferidos = []

    async def buscar(termo, limite=10, sort_type=2, **kw):
        return ofertas

    def conferir(video, nome, anuncios, **kw):
        conferidos.append([n for n, _f in anuncios])
        return list(range(len(anuncios))), ""

    monkeypatch.setattr(robo, "foto_do_anuncio", lambda endereco: b"foto" if endereco else None)
    monkeypatch.setattr(robo, "sem_os_a_mais", lambda: None)
    monkeypatch.setattr(asv.api_shopee, "buscar_ofertas_shopee", buscar)
    monkeypatch.setattr(ps, "ia_confere_iguais", conferir)
    mais = rodar(asv.links_a_mais({"arquivo": "v.mp4"}, [original]))
    assert conferidos == [["Garrafa Térmica Inox 500ml Azul Loja C"]] and [m["item"] for m in mais] == ["4"]


def test_links_a_mais_so_com_os_da_faixa_do_mais_barato(monkeypatch):
    # Escolha do Rafael (22/11, P284 1): a busca também pelos mais vendidos, os mais baratos que o do vídeo vão
    # à IA primeiro, e dos confirmados só ficam os até 25% acima do mais barato: a garrafa de R$ 30 deixa de fora
    # as de R$ 52 e R$ 55. O do vídeo vai sempre, em 1º, fora da lista dos a mais.
    import postador_shopee_video as ps
    import robo_shopee_video as robo
    original = {"nome": "Garrafa Térmica Inox 500ml Azul", "preco": 50.0, "comissao": 10.0, "imagem": "foto-1",
                "item": "1"}
    ofertas = [_oferta("Garrafa Térmica Inox 500ml Azul Loja A", 55.0, 20.0, "2"),
               _oferta("Garrafa Térmica Inox 500ml Azul Loja B", 52.0, 30.0, "3"),
               _oferta("Garrafa Térmica Inox 500ml Azul Barata", 30.0, 10.0, "7")]
    ordens, conferidos = [], []

    async def buscar(termo, limite=10, sort_type=2, **kw):
        ordens.append(sort_type)
        return ofertas

    def conferir(video, nome, anuncios, **kw):
        conferidos.append([n for n, _f in anuncios])
        return list(range(len(anuncios))), ""

    monkeypatch.setattr(robo, "foto_do_anuncio", lambda endereco: b"foto" if endereco else None)
    monkeypatch.setattr(robo, "sem_os_a_mais", lambda: None)
    monkeypatch.setattr(asv.api_shopee, "buscar_ofertas_shopee", buscar)
    monkeypatch.setattr(ps, "ia_confere_iguais", conferir)
    mais = rodar(asv.links_a_mais({"arquivo": "v.mp4"}, [original]))
    assert ordens == [5, 2]
    assert conferidos == [["Garrafa Térmica Inox 500ml Azul Barata", "Garrafa Térmica Inox 500ml Azul Loja B",
                           "Garrafa Térmica Inox 500ml Azul Loja A"]]
    assert [m["item"] for m in mais] == ["7"]
    registro = asv.registro_processos.sequencia("shopee_video", asv.PROCESSO_DOS_LINKS, "2000-01-01 00:00:00")
    assert registro[-1][2] == "1 a mais" and "3 confirmados, 2 fora da faixa do mais barato" in registro[-1][3]


def test_links_a_mais_dizem_no_registro_por_que_nenhum_foi(monkeypatch):
    # Pergunta do Rafael (26/11): por que os vídeos dos amigos saem com 1 link só. O registro passa a dizer por que os
    # de nome parecido não foram à IA (o próprio produto do vídeo, repetidos, sem a nota ou os vendidos, mais caros),
    # quantas fotos não baixaram, quando a IA não respondeu (o motivo fixo do código, nunca o que ela escreve) e quando
    # ela só achou o mesmo modelo em outra cor (P142 1). Antes, tudo saía como "a IA não confirmou nenhum" ou
    # "nenhum de nome e preço parecidos".
    import postador_shopee_video as ps
    import robo_shopee_video as robo
    original = {"nome": "Garrafa Térmica Inox 500ml Azul", "preco": 50.0, "comissao": 10.0, "imagem": "foto-1",
                "item": "1"}
    ofertas = [_oferta("Garrafa Térmica Inox 500ml Azul", 50.0, 10.0, "1"),
               _oferta("Garrafa Térmica Inox 500ml Azul Loja A", 52.0, 20.0, "2"),
               _oferta("Garrafa Térmica Inox 500ml Azul Loja B", 52.0, 20.0, "3", nota="4.2"),
               _oferta("Garrafa Térmica Inox 500ml Azul Cara", 70.0, 30.0, "4"),
               _oferta("Garrafa Térmica Inox 500ml Azul Loja C", 51.0, 20.0, "5")]
    fotos_que_baixam = {"foto-1", "foto-2"}
    respostas = []

    async def buscar(termo, limite=10, sort_type=2, **kw):
        return ofertas

    def conferir(video, nome, anuncios, recusas=None, outra_cor=None, **kw):
        return respostas.pop(0)(len(anuncios), recusas, outra_cor)

    def nao_respondeu(quantos, recusas, outra_cor):
        return [], "a IA não respondeu à conferência dos produtos a mais (1ª vez)"

    def nenhum_igual(quantos, recusas, outra_cor):
        recusas["outro produto"] = quantos
        return [], "Uma frase da IA sobre o anúncio"

    def so_outra_cor(quantos, recusas, outra_cor):
        recusas["outro produto"] = 0
        outra_cor.add(0)
        return [0], ""

    monkeypatch.setattr(robo, "foto_do_anuncio", lambda endereco: b"foto" if endereco in fotos_que_baixam else None)
    monkeypatch.setattr(robo, "sem_os_a_mais", lambda: None)
    monkeypatch.setattr(robo, "OUTRA_COR_NOS_PRODUTOS", False)
    monkeypatch.setattr(asv.api_shopee, "buscar_ofertas_shopee", buscar)
    monkeypatch.setattr(ps, "ia_confere_iguais", conferir)

    def ultimo():
        _momento, _processo, resultado, detalhe, _origem = asv.registro_processos.sequencia(
            "shopee_video", asv.PROCESSO_DOS_LINKS, "2000-01-01 00:00:00")[-1]
        return resultado, detalhe

    # A busca traz as mesmas 5 ofertas nas duas ordens: a 2ª vez de cada uma conta como repetida, o próprio produto do
    # vídeo duas vezes, e a de nota 4,2 e a 40% mais cara ficam de fora as duas vezes.
    fora = ("10 na busca, 10 de nome parecido (mais caros 2, o mais perto +40%; o do rascunho 2; repetidos 2; "
            "sem nota ou vendidos 2)")
    respostas.append(nao_respondeu)
    assert rodar(asv.links_a_mais({"arquivo": "v.mp4"}, [original], do_rafael=False)) == []
    assert ultimo() == ("nenhum - sem a resposta da IA", f"{fora}, 1 na IA, 1 sem a foto - a IA não respondeu à "
                                                         "conferência dos produtos a mais (1ª vez)")
    # A IA respondeu que nenhum é o mesmo produto: o que ela escreveu não vai ao registro.
    respostas.append(nenhum_igual)
    rodar(asv.links_a_mais({"arquivo": "v.mp4"}, [original], do_rafael=False))
    assert ultimo() == ("nenhum - a IA não confirmou nenhum",
                        f"{fora}, 1 na IA, 1 sem a foto, 0 confirmados, 0 fora da faixa do mais barato")
    # Só o mesmo modelo em outra cor: de fora pela P142 1, contado à parte.
    respostas.append(so_outra_cor)
    rodar(asv.links_a_mais({"arquivo": "v.mp4"}, [original], do_rafael=False))
    assert ultimo() == ("nenhum - só de outra cor", f"{fora}, 1 na IA, 1 sem a foto, 0 confirmados, "
                                                    "0 fora da faixa do mais barato, 1 de outra cor")
    # Nenhuma foto dos anúncios baixou: nada vai à IA, e o registro diz isso.
    fotos_que_baixam.discard("foto-2")
    rodar(asv.links_a_mais({"arquivo": "v.mp4"}, [original], do_rafael=False))
    assert ultimo() == ("nenhum - sem a foto dos anúncios", f"{fora}, 0 na IA, 2 sem a foto")
    assert respostas == []


def test_produto_que_o_amigo_ja_recebeu_fica_para_os_outros(monkeypatch):
    # P271 2: o produto só não repete para a mesma pessoa. O vídeo dele fica na fonte, sem ser anotado, e vai o
    # próximo; outro amigo (e o Rafael) ainda pode receber esse produto.
    _preparar_do_amigo(monkeypatch)
    asv.registrar("antigo", "enviado", "", _as("09:00"), item="11", amigo="7")
    bot = BotDoGrupo()
    assert rodar(asv.preparar_para_o_amigo(bot, 42, AMIGO, _as("14:00"))) == asv.MANDADO_AO_AMIGO
    assert consultar("SELECT amigo FROM shopee_video_enviados WHERE id_unico = 'velho'") == ("7",)
    assert consultar("SELECT 1 FROM shopee_video_enviados WHERE id_unico = 'novo'") is None
    assert asv.proximo_video()["id"] == "novo"
    outro = {**AMIGO, "id": 8, "mencao": "@outro"}
    assert rodar(asv.preparar_para_o_amigo(BotDoGrupo(), 42, outro, _as("14:10"))) == asv.MANDADO_AO_AMIGO
    assert consultar("SELECT amigo FROM shopee_video_enviados WHERE id_unico = 'novo'") == ("8",)


def test_o_mesmo_video_nao_vai_ao_amigo(monkeypatch):
    # P307: cada vídeo vai a uma pessoa só, também noutro arquivo: o vídeo que o Rafael já recebeu fica de lado pela
    # assinatura, e vai o próximo da fonte ao amigo, com a assinatura dele guardada.
    import robo_shopee_video as robo
    _preparar_do_amigo(monkeypatch)
    usado, outro = "12.0;" + ";".join(["f0f0f0f0f0f0f0f0"] * 4), "30.0;" + ";".join(["0f0f0f0f0f0f0f0f"] * 4)
    assinaturas = {"novo.mp4": usado, "velho.mp4": outro}
    monkeypatch.setattr(robo.videos, "assinatura_do_video", lambda arquivo: assinaturas[os.path.basename(arquivo)])
    asv.registrar("do_rafael", "enviado", "", _as("09:00"), item="99", assinatura=usado)
    assert rodar(asv.preparar_para_o_amigo(BotDoGrupo(), 42, AMIGO, _as("14:00"))) == asv.MANDADO_AO_AMIGO
    assert consultar("SELECT status FROM shopee_video_enviados WHERE id_unico = 'novo'") == ("mesmo_video",)
    assert consultar("SELECT amigo, assinatura FROM shopee_video_enviados WHERE id_unico = 'velho'") == ("7", outro)


def _cinco_de_link_de_video_e_um_de_produto(monkeypatch):
    """
    Edição ligada; os 5 vídeos mais novos da fonte são de link de vídeo (sem o produto no link), e o 6º é de produto.
    """
    conteudos, ias = [], []
    _com_edicao(monkeypatch, conteudos, ias)

    async def converter(link, etiqueta):
        return link

    async def nenhum(video, produtos, do_rafael=True):
        return []

    monkeypatch.setattr(asv.api_shopee, "converter_link_shopee", converter)
    monkeypatch.setattr(asv, "links_a_mais", nenhum)
    _fila(*[(f"v{i}", LEGENDA_VIDEO, f"archive/v{i}.mp4", f"2026-10-02 1{i}:00") for i in range(1, 6)],
          ("produto", LEGENDA, "archive/produto.mp4", "2026-10-02 09:00"))
    return ias


def test_pedido_do_amigo_passa_pelos_videos_sem_o_produto_no_link_sem_contar_nas_tentativas(monkeypatch):
    # P318 1: no grupo, o vídeo de link de vídeo (ou sem oferta) fica de lado sem gastar a IA nem a edição e não conta
    # nas 5 tentativas: com os 5 mais novos assim, o amigo recebe o 6º no mesmo toque (em 26/11, às 21:00, recebeu o
    # "toque de novo mais tarde").
    _sem_a_escolha_pelo_valor(monkeypatch)
    ias = _cinco_de_link_de_video_e_um_de_produto(monkeypatch)
    bot = BotDoGrupo()
    assert rodar(asv.preparar_para_o_amigo(bot, 42, AMIGO, _as("14:00"))) == asv.MANDADO_AO_AMIGO
    assert set(ias) == {"archive/produto.mp4"} and [e["chat"] for e in bot.envios] == [-1001, -1001]
    assert consultar("SELECT amigo FROM shopee_video_enviados WHERE id_unico = 'produto'") == ("7",)
    assert consultar("SELECT COUNT(*), MAX(ok) FROM registro_processos WHERE processo = ? AND resultado = ?",
                     asv.PROCESSO_DO_AMIGO, asv.SEM_PRODUTO_NO_LINK) == (5, None)


def test_pedido_do_rafael_no_grupo_tambem_passa_por_eles_e_o_privado_continua_com_as_5(monkeypatch):
    # P318 1 vale também para o pedido do Rafael pelo botão do grupo; o Enviar 1 Agora e o plano do dia, no privado,
    # continuam contando cada vídeo nas 5 tentativas.
    _sem_a_escolha_pelo_valor(monkeypatch)
    ias = _cinco_de_link_de_video_e_um_de_produto(monkeypatch)
    rafael = {"id": 42, "mencao": "@rafa_teste", "grupo": -1001, "responder_a": 77}
    assert rodar(asv.preparar_e_enviar(BotDoGrupo(), 42, _as("14:00"), no_grupo=rafael)) == asv.MANDADO_NO_PRIVADO
    assert set(ias) == {"archive/produto.mp4"}
    inserir("DELETE FROM shopee_video_enviados")
    resultado = rodar(asv.preparar_e_enviar(BotDoGrupo(), 42, _as("15:00")))
    assert resultado.startswith(f"nenhum dos {asv.VIDEOS_POR_ENVIO} próximos vídeos deu para mandar")


def test_pedido_no_grupo_desiste_depois_de_passar_por_30_sem_gastar_a_ia(monkeypatch):
    # O teto dos que o pedido passa sem contar (PASSADOS_POR_PEDIDO): o pedido termina, e o que sobra fica na fonte.
    _sem_a_escolha_pelo_valor(monkeypatch)
    _cinco_de_link_de_video_e_um_de_produto(monkeypatch)
    monkeypatch.setattr(asv, "PASSADOS_POR_PEDIDO", 3)
    assert rodar(asv.preparar_para_o_amigo(BotDoGrupo(), 42, AMIGO, _as("14:00"))) == asv.NENHUM_PARA_O_AMIGO
    assert consultar("SELECT COUNT(*) FROM shopee_video_enviados") == (3,)
    assert asv.proximo_video()["id"] == "v2"


def test_amigo_sem_video_na_fonte_e_com_a_ia_sem_resposta(monkeypatch):
    _preparar_do_amigo(monkeypatch, textos=None)
    bot = BotDoGrupo()
    # A IA sem o texto: o pedido para no 1º vídeo (cada um que passasse sairia da fonte).
    assert rodar(asv.preparar_para_o_amigo(bot, 42, AMIGO)) == asv.SEM_TEXTO_DA_IA
    assert bot.envios == [] and asv.proximo_video()["id"] == "velho"
    asv.registrar("velho", "enviado", "", item="22", amigo="9")
    assert rodar(asv.preparar_para_o_amigo(bot, 42, AMIGO)) == asv.SEM_VIDEO_PARA_O_AMIGO


def test_violacao_no_video_do_amigo_avisa_o_rafael_e_vai_o_proximo(monkeypatch):
    _preparar_do_amigo(monkeypatch)
    chamadas = []

    async def gerar(arquivo, nome="", leves=False, **_k):
        chamadas.append(os.path.basename(arquivo))
        return {**TEXTOS, "violacao": True, "motivo": "marca"} if len(chamadas) == 1 else TEXTOS

    monkeypatch.setattr(asv, "gerar_textos", gerar)
    bot = BotDoGrupo()
    assert rodar(asv.preparar_para_o_amigo(bot, 42, AMIGO)) == asv.MANDADO_AO_AMIGO
    # (a IA é chamada mais de uma vez quando o título vem curto)
    assert list(dict.fromkeys(chamadas)) == ["novo.mp4", "velho.mp4"]
    aviso = bot.envios[0]
    assert aviso["chat"] == 42 and "violação" in aviso["conteudo"]
    assert [e["chat"] for e in bot.envios[1:]] == [-1001, -1001]


def test_video_que_o_robo_pega_no_meio_do_preparo_nao_vai_ao_amigo(monkeypatch):
    # O robô roda em outro processo: o vídeo que ele pegou enquanto o do amigo era preparado fica com ele, e vai o
    # próximo (P271 2: um vídeo, uma pessoa só).
    _preparar_do_amigo(monkeypatch)
    vistos = []

    async def gerar(arquivo, nome="", leves=False, **_k):
        if not vistos:
            asv.registrar("novo", "robo", "rascunho do robô")
        vistos.append(os.path.basename(arquivo))
        return TEXTOS

    monkeypatch.setattr(asv, "gerar_textos", gerar)
    bot = BotDoGrupo()
    assert rodar(asv.preparar_para_o_amigo(bot, 42, AMIGO)) == asv.MANDADO_AO_AMIGO
    assert consultar("SELECT status FROM shopee_video_enviados WHERE id_unico = 'novo'") == ("robo",)
    assert consultar("SELECT amigo FROM shopee_video_enviados WHERE id_unico = 'velho'") == ("7",)
    assert [e["chat"] for e in bot.envios] == [-1001, -1001]


def _sessao_da_api(monkeypatch, nos, pedidos=None):
    """aiohttp.ClientSession falso: o POST da API de afiliado responde com estes produtos (nodes); pedidos (lista),
    quando vem, guarda o corpo de cada POST."""
    class Resposta:
        async def json(self, content_type=None):
            return {"data": {"productOfferV2": {"nodes": nos}}}

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

    class Sessao:
        def __init__(self, *a, **k):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        def post(self, url, headers=None, data=None):
            if pedidos is not None:
                pedidos.append(data)
            return Resposta()

    monkeypatch.setattr(asv.aiohttp, "ClientSession", Sessao)


def test_produto_da_api_e_a_mensagem_dizem_a_comissao_do_video(monkeypatch):
    # Escolha do Rafael (24/11/2026, P297 1): a comissão é a dos vídeos da Shopee Vídeo, 1,5% da Shopee mais a extra do
    # vendedor, e não os 3% das redes sociais que a API dá. O de R$ 30 a 13% na API (10% de extra) paga 11,5% no vídeo.
    _sessao_da_api(monkeypatch, [{"productName": "Garrafa", "priceMin": "30", "priceMax": "30",
                                  "commissionRate": "0.13", "imageUrl": "foto"}])
    produto = rodar(asv._consultar_produto("11", "22"))
    assert produto["comissao"] == 11.5 and produto["preco"] == 30.0
    texto = asv.montar_mensagem(TEXTOS, [produto], "https://s.shopee.com.br/abc")
    assert "Garrafa: R$ 30,00, comissão 11,5%" in texto
    # Sem extra do vendedor, 1,5%, escrito com a vírgula.
    _sessao_da_api(monkeypatch, [{"productName": "Copo", "priceMin": "18", "commissionRate": "0.03"}])
    produto = rodar(asv._consultar_produto("11", "23"))
    assert produto["comissao"] == 1.5
    assert "Copo: R$ 18,00, comissão 1,5%" in asv.montar_mensagem(TEXTOS, [produto], "https://s.shopee.com.br/abc")


def test_o_video_do_pen_drive_de_capacidade_falsa_fica_sem_produto(monkeypatch):
    # 23/12/2026: 2 TB por R$ 70 não existe. O vídeo dele fica de lado como o de link que não diz o produto.
    _sessao_da_api(monkeypatch, [{"productName": "Pen Drive 2TB", "priceMin": "25", "priceMax": "70", "commissionRate": "0.1"}])
    assert rodar(asv._consultar_produto("11", "22")) is None
    _sessao_da_api(monkeypatch, [{"productName": "Pen Drive 64GB", "priceMin": "25", "priceMax": "30", "commissionRate": "0.1"}])
    assert rodar(asv._consultar_produto("11", "23"))["nome"] == "Pen Drive 64GB"


def test_o_produto_da_api_pede_a_parte_do_vendedor(monkeypatch):
    # P297 1: a consulta pede a parte da Shopee e a do vendedor (a sonda de 24/11/2026 achou as duas em todos os
    # produtos), e a comissão do vídeo sai delas: 2% da Shopee e 5% do vendedor (7% na API) pagam 6,5% no vídeo.
    pedidos = []
    _sessao_da_api(monkeypatch, [{"productName": "Pote", "priceMin": "20", "commissionRate": "0.07",
                                  "sellerCommissionRate": "0.05", "shopeeCommissionRate": "0.02"}], pedidos)
    produto = rodar(asv._consultar_produto("11", "24"))
    assert produto["comissao"] == 6.5
    assert len(pedidos) == 1 and "sellerCommissionRate" in str(pedidos[0]) and "shopeeCommissionRate" in str(pedidos[0])
    # P308 1: os vendidos e a nota do anúncio vêm junto, para a escolha do vídeo do robô; sem eles, 0.
    assert "sales" in str(pedidos[0]) and "ratingStar" in str(pedidos[0])
    assert (produto["vendas"], produto["nota"]) == (0, 0.0)
    _sessao_da_api(monkeypatch, [{"productName": "Pote", "priceMin": "20", "commissionRate": "0.07", "sales": 1520,
                                  "ratingStar": "4.85"}])
    produto = rodar(asv._consultar_produto("11", "25"))
    assert (produto["vendas"], produto["nota"]) == (1520, 4.85)


# --- A espera da edição do Claude (P434 1) ---

def _que_espera(monkeypatch, esperados):
    """
    A edição normal guarda o que a edição do Claude precisa (o refazer e a frase do começo) e a espera aceita o vídeo;
    a espera de verdade tem os testes dela (test_espera_do_claude.py). esperados recebe (envio, bruto, conteúdo da
    edição normal, foto, dados) de cada vídeo que ficou esperando.
    """
    def editar_para_postar(video, foto, destino, produto="", avisos=False, **opcoes):
        with open(destino, "wb") as arquivo:
            arquivo.write(b"editado com " + foto)
        anotar = opcoes.get("anotar")
        if anotar is not None:
            anotar["refazer"] = {"textos": {"gancho": "Achei na Shopee"}}
            anotar["abertura"] = "formula"
        return "", edicao_video.COM_LEGENDAS, ""

    def esperar(envio, bruto, normal, foto=None, dados=None, agora=None):
        with open(normal, "rb") as arquivo:
            esperados.append((envio, bruto, arquivo.read(), foto, dados))
        return True

    monkeypatch.setattr(edicao_video, "editar_para_postar", editar_para_postar)
    monkeypatch.setattr(asv.espera, "pode_esperar", lambda: True)
    monkeypatch.setattr(asv.espera, "esperar", esperar)


def test_o_video_do_rafael_espera_a_edicao_do_claude_e_nao_sai_na_hora(monkeypatch):
    # Escolha do Rafael (20/12/2026, P434 1): a edição com a skill em todos os vídeos. O do assistente fica com o
    # Claude, com a edição normal de reserva, e só sai pela tarefa do espera_do_claude.
    conteudos, ias, esperados = [], [], []
    bot = _com_edicao(monkeypatch, conteudos, ias)
    _que_espera(monkeypatch, esperados)
    _fila(("novo", LEGENDA, "archive/novo.mp4", "2026-10-02 10:00"),
          ("velho", LEGENDA.replace("/abc", "/def"), "archive/velho.mp4", "2026-10-01 10:00"))
    assert rodar(asv.preparar_e_enviar(bot, 42)) == asv.ESPERANDO_O_CLAUDE
    assert conteudos == [] and bot.mensagens == []
    envio, bruto, normal, foto, dados = esperados[0]
    assert envio["tipo"] == asv.espera.DO_RAFAEL and envio["video_id"] == "novo"
    assert "Postagem pronta" in envio["passos"] and envio["refazer"] == {"textos": {"gancho": "Achei na Shopee"}}
    assert bruto == "archive/novo.mp4" and normal == b"editado com foto" and foto == b"foto"
    assert dados["frase_do_comeco"] == "Achei na Shopee" and dados["abertura"] == "formula" and dados["nome"]
    assert consultar("SELECT status FROM shopee_video_enviados WHERE id_unico = 'novo'") == (asv.STATUS_ESPERANDO,)
    assert consultar("SELECT resultado, ok FROM registro_processos WHERE processo = 'assistente: envio'") == (
        asv.ESPERANDO_O_CLAUDE, 1)
    # O vídeo que espera não volta à fonte: o próximo horário pega o seguinte.
    assert asv.proximo_video()["id"] == "velho"


def test_sem_a_espera_o_video_do_rafael_sai_na_hora_como_antes(monkeypatch):
    # Sem o Claude (a chave da chamada ou a espera desligada), o vídeo vai na hora com a edição normal, como antes da
    # P434 1.
    conteudos, ias, esperados = [], [], []
    bot = _com_edicao(monkeypatch, conteudos, ias)
    _que_espera(monkeypatch, esperados)
    monkeypatch.setattr(asv.espera, "pode_esperar", lambda: False)
    _fila(("novo", LEGENDA, "archive/novo.mp4", "2026-10-02 10:00"))
    assert rodar(asv.preparar_e_enviar(bot, 42)) == "postagem mandada no seu privado"
    assert conteudos == [b"editado com foto"] and esperados == []
    assert consultar("SELECT status FROM shopee_video_enviados WHERE id_unico = 'novo'") == ("enviado",)


def test_o_video_do_amigo_vai_so_com_a_edicao_do_servidor(monkeypatch):
    # Mensagem do Rafael de 24/12/2026 ("Mas apenas para mim"): a edição do Claude é dos vídeos automáticos dele. O pedido
    # do amigo vai na hora, com a edição do servidor, sem a 2ª versão da P438 1.
    import db
    import postador_shopee_video as ps
    _preparar_do_amigo(monkeypatch)
    db.salvar_config("shopee_video", {"edicao_ligada": True})
    monkeypatch.setattr(ps, "baixar_foto", lambda endereco: b"foto")
    esperados = []
    _que_espera(monkeypatch, esperados)
    bot = BotDoGrupo()
    assert rodar(asv.preparar_para_o_amigo(bot, 42, AMIGO, _as("14:00"))) == asv.MANDADO_AO_AMIGO
    video, passos = bot.envios
    assert video["tipo"] == "video" and video["chat"] == -1001 and video["responde_a"] == 55
    assert "@ana_teste" in video["conteudo"] and "2ª versão" not in video["conteudo"] and esperados == []
    assert passos["responde_a"] == video["id"]
    # O registro fica como enviado, e o produto conta como do amigo.
    assert consultar("SELECT status, amigo, item FROM shopee_video_enviados WHERE id_unico = 'novo'") == (
        "enviado", "7", "11")
    assert "11" in asv.itens_do_amigo(7)


def test_a_2a_versao_vai_ao_grupo_em_resposta_ao_pedido_sem_mudar_o_registro(tmp_path):
    # A tarefa do espera_do_claude manda a 2ª versão só com o vídeo (os passos são os da 1ª), em resposta ao mesmo
    # pedido, e o registro do vídeo continua como enviado (P438 1).
    asv.registrar("novo", "enviado", item="11", amigo="7", assinatura="abc")
    arquivo = tmp_path / "final.mp4"
    arquivo.write_bytes(b"editado pelo Claude")
    bot = BotDoGrupo()
    envio = {"tipo": asv.espera.DO_AMIGO, "video_id": "novo", "amigo": dict(AMIGO), asv.espera.SEGUNDA_VERSAO: True}
    assert rodar(asv.entregar_a_segunda_versao(bot, envio, str(arquivo))) == asv.MANDADO_AO_AMIGO
    (video,) = bot.envios
    assert video["tipo"] == "video" and video["chat"] == -1001 and video["responde_a"] == 55
    assert "@ana_teste" in video["conteudo"] and "2ª versão" in video["conteudo"]
    assert consultar("SELECT status, amigo FROM shopee_video_enviados WHERE id_unico = 'novo'") == ("enviado", "7")


def test_o_registro_guarda_a_edicao_do_video_mandado_para_comparar_as_vendas(tmp_path, monkeypatch):
    # 22/12/2026 (P449 1): qual estilo vende mais. A edição do Claude no lugar da do servidor conta à parte, e o vídeo
    # que chegou nas duas versões antes do Postei também, porque não dá para saber qual das duas foi postada.
    arquivo = tmp_path / "final.mp4"
    arquivo.write_bytes(b"editado")
    monkeypatch.setattr(asv.visualizacoes, "marca_do_video", lambda caminho: "f0" * 8)
    base = {"tipo": asv.espera.DO_RAFAEL, "passos": "passos"}
    for ident, a_mais in (("z", {"estilo": "zoeira"}), ("n", {"estilo": ""}), ("c", {"estilo": "", "do_claude": True}),
                          ("m", {"estilo": "", "do_claude": True, "com_memes": True, "abertura": "palmilha"}),
                          ("d", {"estilo": "dinamico"}), ("p", {"estilo": "dinamico"})):
        envio = dict(base, video_id=ident, registro={"item": f"item_{ident}", "cena": "onda"}, **a_mais)
        rodar(asv.entregar_o_envio(BotDoGrupo(), 42, envio, str(arquivo), _as("14:00")))
    assert consultar("SELECT estilo, capa FROM shopee_video_enviados WHERE id_unico = 'z'") == ("zoeira", "f0" * 8)
    # A abertura da frase de cada um: a do servidor ou, na edição do Claude, a dela (01/01/2027).
    a_cena = lambda ident: consultar("SELECT cena FROM shopee_video_enviados WHERE id_unico = ?", ident)[0]
    assert [a_cena(ident) for ident in ("z", "m", "c")] == ["onda", "palmilha", ""]
    segunda = {"tipo": asv.espera.DO_RAFAEL, asv.espera.SEGUNDA_VERSAO: True, "no_grupo": None}
    asv.marcar_postado(asv.chave_do_envio("p"), _as("15:00"))
    for ident in ("d", "p"):                    # a 2ª versão do "p" só chega depois do Postei
        rodar(asv.entregar_a_segunda_versao(BotDoGrupo(), dict(segunda, video_id=ident), str(arquivo), admin_id=42))
    for ident in ("z", "n", "c", "d", "m"):
        asv.marcar_postado(asv.chave_do_envio(ident), _as("16:00"))
    assert {itens[0]: estilo for _dia, estilo, itens in asv.postados_pelo_estilo()} == {
        "item_z": "zoeira", "item_n": "normal", "item_c": asv.EDICAO_DO_CLAUDE, "item_d": asv.AS_DUAS_VERSOES,
        "item_p": "dinamico", "item_m": asv.EDICAO_DO_CLAUDE_COM_MEMES}
    # A capa é a mesma nas duas versões: a leitura da grade continua achando o vídeo (P457 1). A abertura de cada uma é outra.
    assert consultar("SELECT capa FROM shopee_video_enviados WHERE id_unico = 'd'") == ("f0" * 8,)
    assert a_cena("d") == "" and a_cena("p") == "onda"
    assert [asv._a_abertura(anotado) for anotado in ({"refazer": {"cena": "agua"}}, {"refazer": {"frase": "x"}}, {}, None)] == [
        "agua", asv.cena_da_frase.SEM_A_CENA, "", ""]


def test_a_2a_versao_do_rafael_vai_ao_privado_e_ao_pedido_dele_no_grupo(tmp_path):
    # P445 1 (21/12/2026): a edição do Claude que passou de 10 min chega depois, como a 2ª versão, só o vídeo, no
    # privado do Rafael e, no pedido dele no grupo, em resposta ao pedido.
    arquivo = tmp_path / "final.mp4"
    arquivo.write_bytes(b"editado pelo Claude")
    bot = BotDoGrupo()
    envio = {"tipo": asv.espera.DO_RAFAEL, "video_id": "meu", asv.espera.SEGUNDA_VERSAO: True,
             "no_grupo": {"grupo": -1001, "mencao": "@rafael_teste", "responder_a": 77}}
    assert rodar(asv.entregar_a_segunda_versao(bot, envio, str(arquivo), admin_id=42)) == asv.MANDADO_NO_PRIVADO
    privado, grupo = bot.envios
    assert privado["tipo"] == "video" and privado["chat"] == 42 and "2ª versão" in privado["conteudo"]
    assert grupo["chat"] == -1001 and grupo["responde_a"] == 77 and "@rafael_teste" in grupo["conteudo"]
    # Sem o pedido no grupo, só o privado.
    bot = BotDoGrupo()
    rodar(asv.entregar_a_segunda_versao(bot, dict(envio, no_grupo=None), str(arquivo), admin_id=42))
    assert [e["chat"] for e in bot.envios] == [42] and "Nota do Claude" not in bot.envios[0]["conteudo"]


def test_a_nota_do_claude_chega_a_quem_vai_postar(tmp_path):
    # Em 23/12, na serra mármore feita por IA, o Claude escreveu que o disco do vídeo não era o do anúncio e lembrou do
    # Rótulo de IA, e a 2ª versão chegou sem a nota.
    arquivo = tmp_path / "final.mp4"
    arquivo.write_bytes(b"editado")
    nota, na_tela = "o disco do vídeo é o de madeira & não o de piso", "o disco do vídeo é o de madeira &amp; não o de piso"
    do_rafael = {"tipo": asv.espera.DO_RAFAEL, "video_id": "meu", "passos": "passos", "registro": {},
                 "no_grupo": {"grupo": -1001, "mencao": "@rafael_teste", "responder_a": 77}}
    do_amigo = {"tipo": asv.espera.DO_AMIGO, "video_id": "dele", "passos": "passos", "registro": {}, "amigo": dict(AMIGO)}
    bot = BotDoGrupo()
    rodar(asv.entregar_a_segunda_versao(bot, do_rafael, str(arquivo), admin_id=42, nota=nota))
    rodar(asv.entregar_a_segunda_versao(bot, do_amigo, str(arquivo), nota=nota))
    assert len(bot.envios) == 3 and all(f"Nota do Claude:</b> {na_tela}" in e["conteudo"] for e in bot.envios)
    assert all(len(e["conteudo"]) <= 1024 for e in bot.envios)
    # Na edição que vai com os passos, a nota fecha a mensagem deles, também a do amigo.
    for envio in (dict(do_rafael, no_grupo=None), do_amigo):
        bot = BotDoGrupo()
        rodar(asv.entregar_o_envio(bot, 42, envio, str(arquivo), _as("14:00"), aviso=asv.nota_do_claude(nota)))
        assert any(na_tela in e["conteudo"] for e in bot.envios if e["tipo"] != "video")
    assert asv.nota_do_claude("") == ""
    # O vídeo que já foi e que o Claude não editou: a nota vai sozinha, onde o vídeo chegou.
    bot = BotDoGrupo()
    rodar(asv.mandar_a_nota(bot, do_rafael, nota, admin_id=42))
    rodar(asv.mandar_a_nota(bot, do_amigo, nota))
    assert [(e["chat"], e.get("responde_a")) for e in bot.envios] == [(42, None), (-1001, 55)]
    assert all(na_tela in e["conteudo"] for e in bot.envios)


def _na_hora(monkeypatch, estilos):
    """O Editor 2 falso que guarda o estilo pedido e o anota, como o de verdade, com os estilos do servidor ligados."""
    import edicao_video
    import estilos_da_edicao
    monkeypatch.setattr(estilos_da_edicao, "LIGADO", True)
    monkeypatch.setattr(estilos_da_edicao, "estilo_da_vez", lambda tom="": tom or "dinamico")

    def editar_para_postar(video, foto, destino, produto="", avisos=False, anotar=None, estilo="", **_opcoes):
        estilos.append(estilo)
        with open(destino, "wb") as arquivo:
            arquivo.write(b"editado no estilo")
        if anotar is not None:
            anotar.update(refazer={"textos": {"gancho": "Achei na Shopee"}}, foto=b"foto", estilo=estilo)
        return "", edicao_video.COM_LEGENDAS, ""

    monkeypatch.setattr(edicao_video, "editar_para_postar", editar_para_postar)


def test_o_enviar_1_agora_vai_na_hora_num_estilo_e_a_do_claude_vem_depois(monkeypatch):
    # P447 1 (22/12/2026): "Um toque, sem perguntas, e o vídeo na hora". O vídeo do Enviar 1 Agora 📤 vai assim que o
    # servidor o edita, num estilo sorteado, com o estilo na legenda e o aviso nos passos; a edição do Claude fica
    # esperando como a 2ª versão, sabendo o estilo da 1ª.
    conteudos, ias, esperados, estilos = [], [], [], []
    bot = _com_edicao(monkeypatch, conteudos, ias)
    _que_espera(monkeypatch, esperados)
    _na_hora(monkeypatch, estilos)
    _fila(("novo", LEGENDA, "archive/novo.mp4", "2026-10-02 10:00"),
          ("velho", LEGENDA.replace("/abc", "/def"), "archive/velho.mp4", "2026-10-01 10:00"))
    assert rodar(asv.preparar_e_enviar(bot, 42, na_hora=True)) == asv.MANDADO_NO_PRIVADO
    assert conteudos == [b"editado no estilo"] and estilos == ["dinamico"]
    passos = bot.mensagens[-1][1]
    assert "Feito na hora pelo servidor" in passos and "2ª versão" in passos
    envio, _bruto, _normal, _foto, dados = esperados[0]
    assert envio["tipo"] == asv.espera.DO_RAFAEL and envio[asv.espera.SEGUNDA_VERSAO] is True
    assert dados[asv.espera.SEGUNDA_VERSAO] is True and dados["estilo_da_primeira"] == "dinamico"
    assert consultar("SELECT status FROM shopee_video_enviados WHERE id_unico = 'novo'") == ("enviado",)
    # O do horário espera a do Claude (P445 1), com a do servidor de reserva, também num estilo sorteado (22/12/2026,
    # P449 1): o Claude sabe o estilo dela, e nada vai ainda.
    assert rodar(asv.preparar_e_enviar(bot, 42)) == asv.ESPERANDO_O_CLAUDE
    envio, _bruto, _normal, _foto, dados = esperados[1]
    assert estilos[1:] == ["dinamico"] and envio["estilo"] == "dinamico" and dados["estilo_da_primeira"] == "dinamico"
    assert asv.espera.SEGUNDA_VERSAO not in envio and asv.espera.SEGUNDA_VERSAO not in dados and len(conteudos) == 1
    # Os botões dos passos esperam junto, no banco.
    assert json.loads(json.dumps(envio["botoes"])) == envio["botoes"] and envio["botoes"]["titulo"] == TEXTOS["titulo"]


def test_o_pedido_dele_na_fabrica_vai_so_com_a_edicao_do_robo(monkeypatch):
    # 27/12/2026, 20h04, com a 2ª versão do Claude no grupo: "é para vc analisar e aprender não mudar oq já foi feito e reenviar".
    conteudos, ias, esperados, estilos = [], [], [], []
    bot = _com_edicao(monkeypatch, conteudos, ias)
    _que_espera(monkeypatch, esperados)
    _na_hora(monkeypatch, estilos)
    _fila(("novo", LEGENDA, "archive/novo.mp4", "2026-10-02 10:00"))
    rafael = {"mencao": "@rafa_teste", "grupo": -1001, "responder_a": 77}
    assert rodar(asv.preparar_e_enviar(bot, 42, no_grupo=rafael)) == asv.MANDADO_NO_PRIVADO
    assert esperados == [] and estilos == ["dinamico"] and conteudos and set(conteudos) == {b"editado no estilo"}
    assert not any("2ª versão" in str(mensagem) for mensagem in bot.mensagens)


def test_na_hora_sem_o_claude_vai_sem_o_aviso_e_a_que_nao_sai_tira_a_2a_da_espera(monkeypatch):
    # P447 1: sem o Claude para a 2ª versão, os passos não a prometem; e, sem a 1ª no privado, a 2ª não vai sozinha.
    conteudos, ias, esperados, estilos, desistidos = [], [], [], [], []
    bot = _com_edicao(monkeypatch, conteudos, ias)
    _que_espera(monkeypatch, esperados)
    _na_hora(monkeypatch, estilos)
    monkeypatch.setattr(asv.espera, "desistir", desistidos.append)
    _fila(("novo", LEGENDA, "archive/novo.mp4", "2026-10-02 10:00"),
          ("velho", LEGENDA.replace("/abc", "/def"), "archive/velho.mp4", "2026-10-01 10:00"))
    with monkeypatch.context() as sem_claude:
        sem_claude.setattr(asv.espera, "pode_esperar", lambda: False)
        assert rodar(asv.preparar_e_enviar(bot, 42, na_hora=True)) == asv.MANDADO_NO_PRIVADO
    assert "2ª versão" not in bot.mensagens[-1][1] and esperados == []

    async def recusa(*a, **k):
        raise RuntimeError("telegram fora")

    monkeypatch.setattr(bot, "send_video", recusa, raising=False)
    with pytest.raises(RuntimeError):
        rodar(asv.preparar_e_enviar(bot, 42, na_hora=True))
    assert [e[0]["video_id"] for e in esperados] == ["velho"] and desistidos == ["velho"]


def test_o_pedido_do_rafael_no_grupo_e_o_do_amigo_vao_na_hora_no_estilo(monkeypatch):
    # P447 1: o Quero um vídeo 🎬, do Rafael e de um amigo, com um toque só: o vídeo vai na hora, no estilo sorteado,
    # que a legenda diz; o do Rafael vai ao privado e ao grupo.
    import db
    import postador_shopee_video as ps
    _preparar_do_amigo(monkeypatch)
    db.salvar_config("shopee_video", {"edicao_ligada": True})
    monkeypatch.setattr(ps, "baixar_foto", lambda endereco: b"foto")
    esperados, estilos = [], []
    _que_espera(monkeypatch, esperados)
    _na_hora(monkeypatch, estilos)
    bot = BotDoGrupo()
    rafael = {"id": 42, "mencao": "@rafa_teste", "grupo": -1001, "responder_a": 77}
    assert rodar(asv.preparar_e_enviar(bot, 42, _as("14:00"), no_grupo=rafael)) == asv.MANDADO_NO_PRIVADO
    video, _passos, no_grupo, passos_no_grupo = bot.envios
    assert video["chat"] == 42 and "no estilo Dinâmico" in video["conteudo"]
    assert no_grupo["responde_a"] == 77 and "no estilo Dinâmico" in no_grupo["conteudo"]
    assert "Feito na hora pelo servidor" not in passos_no_grupo["conteudo"]
    bot = BotDoGrupo()
    assert rodar(asv.preparar_para_o_amigo(bot, 42, AMIGO, _as("14:05"))) == asv.MANDADO_AO_AMIGO
    assert "no estilo Dinâmico" in bot.envios[0]["conteudo"] and estilos == ["dinamico", "dinamico"]
    assert esperados == []          # nenhum pedido do grupo, nem o do Rafael, espera a edição do Claude (27/12/2026)


@pytest.mark.parametrize("vez, mudo, separado, tem", [
    ("voz", True, False, True), ("voz", False, False, False), ("", False, True, True), ("musica", True, False, False)])
def test_a_edicao_na_hora_sabe_quando_o_video_ja_leva_musica(monkeypatch, vez, mudo, separado, tem):
    # P447 1, "duas músicas em cima, não faz sentido": o narrado sobre a nossa música e o separado, com a dele, já têm
    # uma; o narrado sobre o som do próprio vídeo, não se sabe (a IA diz).
    import edicao_video
    import postador_shopee_video as ps
    recebidos = []
    monkeypatch.setattr(ps, "baixar_foto", lambda endereco: b"foto")
    monkeypatch.setattr(asv.narracao, "narrar_para_postar", lambda *a, **k: vez)
    monkeypatch.setattr(asv.narracao.videos, "mudo", lambda caminho: mudo)
    monkeypatch.setattr(asv.narracao.videos, "volume_do_som", lambda caminho: -16.0)
    monkeypatch.setattr(asv.separacao, "separar_para_postar",
                        lambda video, destino: asv.separacao.SEPARADO if separado else "sem fala")
    monkeypatch.setattr(edicao_video, "editar_para_postar", lambda *a, **k: recebidos.append(k) or (
        "", edicao_video.COM_LEGENDAS, ""))
    produtos = [{"nome": "Garrafa", "imagem": "https://cf.shopee.com.br/g"}]
    assert asv._editar({"arquivo": "a.mp4"}, produtos, "b.mp4", narrar=True, estilo="normal") == ""
    assert recebidos[0]["estilo"] == "normal" and recebidos[0]["tem_musica"] is tem
    # Sem estilo (os estilos desligados e o robô), nada disso vai à edição.
    asv._editar({"arquivo": "a.mp4"}, produtos, "b.mp4", narrar=True)
    assert not {"tem_musica", "estilo", "da_foto", "frase"} & set(recebidos[1])
    # O comercial feito com a foto do anúncio, sem a miniatura e com os textos acima do produto (25/12/2026).
    asv._editar({"arquivo": "a.mp4", "id": "pedido_comercial_9_1"}, produtos, "b.mp4", narrar=True, estilo="normal")
    assert recebidos[2]["da_foto"] is True
    # A frase do começo que o Claude escolheu para o vídeo que volta à edição (26/12/2026).
    asv._editar({"arquivo": "a.mp4", "frase": "Achei a garrafa"}, produtos, "b.mp4", narrar=True, estilo="normal")
    assert recebidos[3]["frase"] == "Achei a garrafa"


@pytest.mark.parametrize("vez, no_arquivo, dito, estrela, aviso, sobe", [
    ("voz", b"..", False, False, False, True), ("musica", b"..AIGC..{'Label':'1','ContentProducer':'x'}..", False, False, False, True),
    ("", b"..", True, False, False, True), ("musica", b"..", False, True, False, True), ("musica", b"..", False, False, True, True),
    ("musica", b"..", False, False, False, False)])
def test_com_o_rotulo_de_ia_a_legenda_sobe_com_o_cartao_do_app(monkeypatch, tmp_path, vez, no_arquivo, dito, estrela, aviso, sobe):
    # Os passos pedem o rótulo no vídeo narrado e no feito por IA, e com ele o cartão do produto sobe: a segunda linha da legenda ficava
    # embaixo dele (visto em 26/12/2026, no vestido que o Rafael não postou).
    import edicao_video
    import postador_shopee_video as ps
    recebidos, video = [], tmp_path / "v.mp4"
    video.write_bytes(no_arquivo)
    monkeypatch.setattr(asv.estrela_da_ia, "no_video", lambda caminho: estrela)
    monkeypatch.setattr(asv.texto_do_criador, "avisa_que_e_de_ia", lambda caminho: aviso)
    monkeypatch.setattr(ps, "baixar_foto", lambda endereco: b"foto")
    monkeypatch.setattr(asv.narracao, "narrar_para_postar", lambda *a, **k: vez)
    monkeypatch.setattr(asv.separacao, "separar_para_postar", lambda video, destino: "sem fala")
    monkeypatch.setattr(edicao_video, "editar_para_postar", lambda *a, **k: recebidos.append(k.get("rotulo_de_ia")) or (
        "", edicao_video.COM_LEGENDAS, ""))
    produtos = [{"nome": "Vestido", "imagem": "https://cf.shopee.com.br/v"}]
    assert asv._editar({"arquivo": str(video), "feito_por_ia": dito}, produtos, "b.mp4", narrar=True) == ""
    assert recebidos == [True if sobe else None]


def test_o_video_que_volta_e_que_o_claude_viu_ser_de_ia_leva_o_rotulo(monkeypatch, tmp_path):
    import db
    import edicao_video
    import postador_shopee_video as ps
    db.salvar_config("shopee_video", {"edicao_ligada": True})
    recebidos = []

    def editar_para_postar(video, foto, destino, produto="", **opcoes):
        recebidos.append(opcoes.get("rotulo_de_ia"))
        with open(destino, "wb") as arquivo:
            arquivo.write(b"editado")
        return "", edicao_video.COM_LEGENDAS, ""

    async def produtos(link):
        return [{"nome": "Vestido", "preco": 79.9, "comissao": 9.5, "imagem": "https://cf.shopee.com.br/v", "item": "11"}], link

    async def gerar(arquivo, nome="", **_k):
        return TEXTOS
    monkeypatch.setattr(asv, "gerar_textos", gerar)
    monkeypatch.setattr(asv, "produtos_do_link", produtos)
    monkeypatch.setattr(ps, "baixar_foto", lambda endereco: b"foto")
    monkeypatch.setattr(edicao_video, "editar_para_postar", editar_para_postar)
    monkeypatch.setattr(asv.narracao, "narrar_para_postar", lambda *a, **k: "")
    monkeypatch.setattr(asv.separacao, "separar_para_postar", lambda video, destino: "sem fala")
    cru, pronto = tmp_path / "cru.mp4", tmp_path / "pronto.mp4"
    cru.write_bytes(b"cru")
    for dito in (None, True):
        video = {"chave": "c1", "passos": {"link": "https://s.shopee.com.br/abc", "feito_por_ia": dito}}
        resultado, textos = rodar(asv.refazer_este(BotDoGrupo(), 42, video, str(cru), str(pronto), _as("14:00")))
        assert (resultado, textos["feito_por_ia"], recebidos.pop()) == (asv.DE_VOLTA, bool(dito), dito)


def test_o_video_com_defeito_num_estilo_e_refeito_na_edicao_normal(monkeypatch):
    # Pedido do Rafael (23/12/2026, 22h11): o vídeo pronto é medido do começo ao fim antes de ir.
    import edicao_video
    import olhar_critico
    import postador_shopee_video as ps
    import registro_processos as rp
    edicoes, achados = [], []
    monkeypatch.setattr(ps, "baixar_foto", lambda endereco: b"foto")
    monkeypatch.setattr(edicao_video, "editar_para_postar", lambda *a, **k: edicoes.append(k.get("estilo")) or (
        "", f"editado ({k.get('estilo')})", ""))
    medidos = []
    monkeypatch.setattr(olhar_critico, "defeitos", lambda pronto, original, abertura: medidos.append(
        (pronto, original, abertura)) or achados.pop(0))
    produtos = [{"nome": "Garrafa", "imagem": "https://cf.shopee.com.br/g"}]

    def registros():
        return [(l[2], l[3]) for l in rp.contagem("2000-01-01 00:00:00") if l[1] == olhar_critico.PROCESSO]
    # Sem defeito, vai o do estilo.
    achados[:] = [[]]
    assert asv._editar({"arquivo": "a.mp4"}, produtos, "b.mp4", estilo="zoeira") == "" and edicoes == ["zoeira"]
    assert medidos == [("b.mp4", "a.mp4", edicao_video.SEGUNDOS_DA_FOTO)]
    # Com defeito no estilo, a edição Normal vai no lugar dele, medida também.
    edicoes.clear()
    achados[:] = [[olhar_critico.PRETO], []]
    assert asv._editar({"arquivo": "a.mp4"}, produtos, "b.mp4", estilo="dinamico") == ""
    assert edicoes == ["dinamico", "normal"] and not achados
    assert (olhar_critico.REFEITO, olhar_critico.PRETO) in registros()
    assert consultar("SELECT resultado FROM registro_processos WHERE processo = ? ORDER BY rowid DESC",
                     "edição do vídeo: assistente")[0] == "editado (normal)"
    # Com defeito também na Normal, o vídeo vai, e o registro o conta como falha.
    edicoes.clear()
    achados[:] = [[olhar_critico.MUDO]]
    assert asv._editar({"arquivo": "a.mp4"}, produtos, "b.mp4", estilo="normal") == "" and edicoes == ["normal"]
    assert consultar("SELECT resultado, detalhe, ok FROM registro_processos WHERE processo = ? ORDER BY rowid DESC",
                     olhar_critico.PROCESSO) == (olhar_critico.COM_DEFEITO, olhar_critico.MUDO, 0)
    # A conferência que dá erro não segura o vídeo.
    monkeypatch.setattr(olhar_critico, "defeitos", lambda *a: 1 / 0)
    assert asv._editar({"arquivo": "a.mp4"}, produtos, "b.mp4", estilo="zoeira") == ""


def test_na_hora_a_ia_escreve_enquanto_o_servidor_edita_e_o_tempo_fica_no_registro(monkeypatch):
    # P447 1: o título e a edição andam juntos no pedido na hora (de 1 a 2 min a menos); no envio do horário, a IA só é
    # gasta com o vídeo editado. O tempo de cada pedido na hora fica no registro, para o checkup.
    import threading

    import edicao_video
    ordem, escrito = [], threading.Event()
    bot = _com_edicao(monkeypatch, [], [])

    async def gerar(arquivo, nome="", leves=False, **_k):
        ordem.append("ia")
        escrito.set()
        return TEXTOS

    def editar_para_postar(video, foto, destino, produto="", avisos=False, **_opcoes):
        # Na hora, a IA é chamada antes de a edição acabar; no horário, só depois.
        ordem.append("junto" if escrito.wait(1.5) else "sozinha")
        with open(destino, "wb") as arquivo:
            arquivo.write(b"editado")
        return "", edicao_video.COM_LEGENDAS, ""

    monkeypatch.setattr(asv, "gerar_textos", gerar)
    monkeypatch.setattr(edicao_video, "editar_para_postar", editar_para_postar)
    _fila(("novo", LEGENDA, "archive/novo.mp4", "2026-10-02 10:00"),
          ("velho", LEGENDA.replace("/abc", "/def"), "archive/velho.mp4", "2026-10-01 10:00"))
    assert rodar(asv.preparar_e_enviar(bot, 42, na_hora=True)) == asv.MANDADO_NO_PRIVADO
    # A IA é chamada mais de uma vez: a edição pode acabar entre a 1ª e a 2ª, conforme a vez que o processador dá a cada uma.
    assert ordem[0] == "ia" and ordem.count("junto") == 1 and "sozinha" not in ordem
    resultado, detalhe, ok = consultar("SELECT resultado, detalhe, ok FROM registro_processos WHERE processo = ?",
                                       asv.PROCESSO_DO_TEMPO)
    assert (resultado, ok) == (asv.NO_TEMPO, 1) and " s ao todo (" in detalhe and "1 vídeo(s) olhado(s)" in detalhe
    ordem.clear()
    escrito.clear()
    assert rodar(asv.preparar_e_enviar(bot, 42)) == asv.MANDADO_NO_PRIVADO
    assert ordem[0] == "sozinha" and set(ordem[1:]) == {"ia"}
    assert consultar("SELECT COUNT(*) FROM registro_processos WHERE processo = ?", asv.PROCESSO_DO_TEMPO) == (1,)


def test_na_hora_sem_os_textos_escritos_junto_a_ia_e_pedida_de_novo(monkeypatch):
    # A recusa do Google pelo conteúdo só é reconhecida sem outra pergunta à IA ao mesmo tempo (o último erro é um só):
    # sem os textos escritos junto com a edição, eles são pedidos de novo, sozinhos. E a edição que não sai larga a IA.
    import edicao_video
    vezes = []
    bot = _com_edicao(monkeypatch, [], [])

    async def textos_do_video(arquivo, nome="", cupom="", **_k):
        vezes.append(arquivo)
        if len(vezes) == 1:
            # O prazo da pressa acaba no meio: o título, sem o qual o vídeo não vai, ganha mais tempo.
            asv.api_gemini._pressa.get().prazo = 0
            raise RuntimeError("sem resposta")
        assert asv.api_gemini._pressa.get().resta() > 60
        return TEXTOS

    monkeypatch.setattr(asv, "textos_do_video", textos_do_video)
    _fila(("novo", LEGENDA, "archive/novo.mp4", "2026-10-02 10:00"))
    assert rodar(asv.preparar_e_enviar(bot, 42, na_hora=True)) == asv.MANDADO_NO_PRIVADO
    assert vezes == ["archive/novo.mp4"] * 2
    monkeypatch.setattr(edicao_video, "editar_para_postar", lambda *a, **k: (
        "o vídeo não saiu", edicao_video.SO_COM_O_EDITOR_1, ""))
    _fila(("outro", LEGENDA.replace("/abc", "/ghi"), "archive/outro.mp4", "2026-10-03 10:00"))
    assert rodar(asv.preparar_e_enviar(bot, 42, na_hora=True)).startswith(asv.SEM_VIDEO_NO_ENVIO)
    assert consultar("SELECT status FROM shopee_video_enviados WHERE id_unico = 'outro'") == ("sem_edicao",)


def test_na_hora_os_links_vao_junto_com_a_edicao_e_a_ia_com_pressa(monkeypatch):
    # P447 1, "vídeos rápidos": no pedido na hora, os outros anúncios e os nomes são procurados enquanto o servidor edita,
    # e cada pergunta à IA tem menos tempo (22/12: um modelo lento do Google segurava cada uma por até 4 min). No envio do
    # horário, que pode esperar, nada muda.
    import threading

    import edicao_video
    pressas, achado, titulos = [], threading.Event(), []
    bot = _com_edicao(monkeypatch, [], [])

    async def links_a_mais(video, produtos, do_rafael=True):
        pressas.append(("links", asv.api_gemini._pressa.get() is not None))
        achado.set()
        return []

    async def nomes_no_video(nomes, titulo=""):
        titulos.append(titulo)
        return {"Garrafa": "Garrafa térmica 🥤"}

    def editar_para_postar(video, foto, destino, produto="", avisos=False, **_opcoes):
        pressas.append(("edição", asv.api_gemini._pressa.get() is not None))
        pressas.append("junto" if achado.wait(1.5) else "sozinha")
        with open(destino, "wb") as arquivo:
            arquivo.write(b"editado")
        return "", edicao_video.COM_LEGENDAS, ""

    monkeypatch.setattr(asv, "links_a_mais", links_a_mais)
    monkeypatch.setattr(asv, "nomes_no_video", nomes_no_video)
    monkeypatch.setattr(edicao_video, "editar_para_postar", editar_para_postar)
    _fila(("novo", LEGENDA, "archive/novo.mp4", "2026-10-02 10:00"),
          ("velho", LEGENDA.replace("/abc", "/def"), "archive/velho.mp4", "2026-10-01 10:00"))
    assert rodar(asv.preparar_e_enviar(bot, 42, na_hora=True)) == asv.MANDADO_NO_PRIVADO
    assert ("links", True) in pressas and ("edição", True) in pressas and pressas[-1] == "junto"
    # O nome do cartão espera o título, que a IA escreve ao mesmo tempo, e sai por ele (31/12).
    assert titulos == [TEXTOS["titulo"]]
    assert "Garrafa térmica" in bot.mensagens[-1][1]
    detalhe, = consultar("SELECT detalhe FROM registro_processos WHERE processo = ?", asv.PROCESSO_DO_TEMPO)
    assert detalhe.endswith("0 pedido(s) à IA, 0 s somados, o mais lento em 0 s)")
    pressas.clear()
    achado.clear()
    assert rodar(asv.preparar_e_enviar(bot, 42)) == asv.MANDADO_NO_PRIVADO
    assert pressas == [("edição", False), "sozinha", ("links", False)]


def test_o_video_na_hora_que_nao_vai_larga_o_que_corria_junto(monkeypatch):
    # A edição que não sai, a violação e o vídeo sem texto não deixam a procura dos links correndo à toa.
    import asyncio
    largados = []
    bot = _com_edicao(monkeypatch, [], [])

    async def links_a_mais(video, produtos, do_rafael=True):
        try:
            await asyncio.sleep(30)
        except asyncio.CancelledError:
            largados.append(video["id"])
            raise

    async def textos_do_video(arquivo, nome="", cupom="", **_k):
        return dict(TEXTOS, violacao=True, motivo="arma")

    async def um_pedido():
        resultado = await asv.preparar_e_enviar(bot, 42, na_hora=True)
        await asyncio.sleep(0)
        return resultado

    monkeypatch.setattr(asv, "links_a_mais", links_a_mais)
    monkeypatch.setattr(asv, "textos_do_video", textos_do_video)
    _fila(("novo", LEGENDA, "archive/novo.mp4", "2026-10-02 10:00"))
    assert "não há vídeo" in rodar(um_pedido()) and largados == ["novo"]


def test_sem_os_estilos_ligados_o_video_na_hora_vai_com_a_edicao_normal(monkeypatch):
    import estilos_da_edicao
    monkeypatch.setattr(estilos_da_edicao, "LIGADO", False)
    assert asv._estilo_da_vez("zoeira") == "" and asv._no_estilo("") == "" and asv._no_estilo("outro") == ""
    monkeypatch.setattr(estilos_da_edicao, "LIGADO", True)
    assert asv._estilo_da_vez("zoeira") == "zoeira" and asv._no_estilo("zoeira") == ", no estilo Zoeira 😂"


def test_a_entrega_depois_da_espera_manda_o_video_os_passos_e_o_postei(tmp_path):
    # A tarefa do espera_do_claude entrega pelo mesmo caminho do envio na hora: o vídeo e os passos com o Postei ✅ no
    # privado, o mesmo vídeo no grupo no pedido do Rafael lá (P281 1), e o registro do vídeo passa a enviado.
    asv.registrar("novo", asv.STATUS_ESPERANDO, item="11", assinatura="abc")
    assert "abc" in asv.assinaturas_mandadas()
    arquivo = tmp_path / "final.mp4"
    arquivo.write_bytes(b"editado pelo Claude")
    bot = BotDoGrupo()
    envio = {"tipo": asv.espera.DO_RAFAEL, "video_id": "novo", "passos": "Postagem pronta",
             "no_grupo": dict(AMIGO), "passos_do_grupo": "Passos do grupo",
             "registro": {"cobrindo": False, "item": "11", "assinatura": "abc", "em_uso": ""}}
    assert rodar(asv.entregar_o_envio(bot, 42, envio, str(arquivo))) == asv.MANDADO_NO_PRIVADO
    video, passos, *grupo = bot.envios
    assert video["tipo"] == "video" and video["chat"] == 42
    assert passos["chat"] == 42 and passos["conteudo"] == "Postagem pronta" and passos["botoes"] is not None
    assert [e["chat"] for e in grupo] == [-1001, -1001] and grupo[1]["conteudo"] == "Passos do grupo"
    assert consultar("SELECT status, item, assinatura FROM shopee_video_enviados WHERE id_unico = 'novo'") == (
        "enviado", "11", "abc")


def test_postados_pela_narracao_so_os_marcados_da_medicao_e_sem_os_dos_amigos():
    # P443 1: a comparação das vendas com a voz e na vez da música usa os vídeos sem fala da medição da P355 1 que o
    # Rafael marcou com Postei ✅; o do grupo dos amigos e o fora da medição ficam de fora.
    agora = datetime(2026, 11, 8, 10, 1, tzinfo=asv.fuso_horario)
    for ident, vez, amigo in (("com_voz", "voz", ""), ("na_musica", "musica", ""), ("com_fala", "", ""),
                              ("do_amigo", "voz", "7"), ("sem_postei", "voz", "")):
        asv.registrar(ident, "enviado", "", agora, item=ident, amigo=amigo, narracao=vez)
        if ident != "sem_postei":
            asv.marcar_postado(asv.chave_do_envio(ident), agora)
    assert sorted(asv.postados_pela_narracao()) == [("2026-11-08", "musica", ["na_musica"]),
                                                    ("2026-11-08", "voz", ["com_voz"])]


# --- O vídeo do produto que o Rafael pediu pelo link (video_do_produto) ---

def _do_pedido(**campos):
    with open("archive/pedido.mp4", "wb") as arquivo:
        arquivo.write(b"video")
    return dict({"id": "pedido_1", "caminho_video": "archive/pedido.mp4", "link_original": "https://shopee.com.br/product/9/77",
                 "nome": "Garrafa"}, **campos)


def test_o_video_do_produto_pedido_vai_na_hora_mesmo_com_o_produto_postado_ha_pouco(monkeypatch):
    # Pedido do Rafael de 25/12/2026, 3h40: ele escolhe o produto, então a espera de 7 dias do produto não vale; o mesmo vídeo de
    # novo, sim, porque a Shopee não entrega o repetido (P307).
    import video_do_produto as vp
    conteudos, ias, esperados, estilos = [], [], [], []
    bot = _com_edicao(monkeypatch, conteudos, ias)
    _que_espera(monkeypatch, esperados)
    _na_hora(monkeypatch, estilos)
    monkeypatch.setattr(asv, "_o_produto_volta", lambda item, agora=None: False)
    pedido = {"item": "77", "valor": 12.5, "vendas": 1400, "nota": 4.9, "jeito": vp.NOS_GRUPOS}
    assert rodar(asv.enviar_este(bot, 42, _do_pedido(), pedido)) == asv.MANDADO_NO_PRIVADO
    passos = bot.mensagens[-1][1]
    assert "O produto que você pediu: uns R$ 12,50 por venda, 1.400 vendidos, nota 4,9.\n" in passos
    assert "📍 <b>De onde veio:</b> dos grupos, com a nossa edição.\n" in passos
    assert conteudos == [b"editado no estilo"] and estilos == ["dinamico"]
    assert consultar("SELECT status FROM shopee_video_enviados WHERE id_unico = 'pedido_1'") == ("enviado",)
    assert consultar("SELECT resultado, ok FROM registro_processos WHERE processo = ?", asv.PROCESSO_DO_PEDIDO_DELE) == (
        asv.MANDADO_NO_PRIVADO, 1)
    # Na fila dos horários, a espera de 7 dias segue valendo para o mesmo produto.
    monkeypatch.setattr(asv, "_assinatura_do", lambda video: "outra")
    with tempfile.TemporaryDirectory() as pasta:
        video = {"id": "fila", "arquivo": "archive/pedido.mp4", "link": "https://shopee.com.br/product/9/77", "nome": "Garrafa"}

        async def com_o_item(link):
            return [{"nome": "Garrafa", "preco": 19.9, "comissao": 8.0, "imagem": "https://cf.shopee.com.br/g", "item": "77"}], link
        monkeypatch.setattr(asv, "produtos_do_link", com_o_item)
        assert rodar(asv._preparar_e_enviar(bot, 42, video, None, pasta=pasta, na_hora=True)) == asv.JA_POSTADO


@pytest.mark.parametrize("jeito, comercial, frase", [
    ("COM_A_DO_ANUNCIO", True, "montei com a foto do anúncio, sem o Flow"),
    ("COM_A_FOTO_DELE", True, "montei com a foto que você mandou, sem o Flow"), ("NOS_GRUPOS", False, "dos grupos, com a nossa edição")])
def test_os_passos_dizem_de_onde_veio_o_video_pedido(monkeypatch, jeito, comercial, frase):
    import video_do_produto as vp
    vistos = []

    async def preparar(bot, admin_id, video, *_a, **_k):
        vistos.append(video)
        return asv.SEM_EDICAO
    monkeypatch.setattr(asv, "_preparar_e_enviar", preparar)
    guardado = _do_pedido(**({"comercial": True} if comercial else {}))
    assert rodar(asv.enviar_este(None, 42, guardado, {"valor": 3.0, "vendas": 0, "nota": 0, "jeito": getattr(vp, jeito)})) == asv.SEM_EDICAO
    assert frase in asv.linha_de_onde_veio(vistos[0]["id"], vistos[0]["escolha"])
    assert "sem venda recente no anúncio" in asv.linha_da_escolha(vistos[0]["escolha"]) and vistos[0]["pedido"] is True


def test_o_produto_que_o_claude_escolheu_diz_o_porque(monkeypatch):
    # Pelo avisar.yml (acao=video-do-produto): a linha não diz que foi ele quem pediu, e o porquê vai escapado no HTML.
    vistos = []

    async def preparar(bot, admin_id, video, *_a, **_k):
        vistos.append(video)
        return asv.SEM_EDICAO
    monkeypatch.setattr(asv, "_preparar_e_enviar", preparar)
    pedido = {"valor": 13.8, "vendas": 900, "nota": 4.9, "jeito": "", "do_claude": "vende <muito> e não tem vídeo"}
    rodar(asv.enviar_este(None, 42, _do_pedido(comercial=True), pedido))
    assert asv.linha_da_escolha(vistos[0]["escolha"]) == (
        "🎬 Escolhi este produto: vende &lt;muito&gt; e não tem vídeo. Uns R$ 13,80 por venda, 900 vendidos, nota 4,9.\n")


def test_o_erro_no_video_pedido_fica_no_registro(monkeypatch):
    async def quebra(*_a, **_k):
        raise RuntimeError("telegram fora")
    monkeypatch.setattr(asv, "_preparar_e_enviar", quebra)
    with pytest.raises(RuntimeError):
        rodar(asv.enviar_este(None, 42, _do_pedido(), {}))
    assert consultar("SELECT resultado, ok FROM registro_processos WHERE processo = ?", asv.PROCESSO_DO_PEDIDO_DELE) == ("erro", 0)
