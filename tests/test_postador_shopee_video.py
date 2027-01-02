"""Exploração das telas do app da Shopee (postador_shopee_video): forma da tela sem os dados da conta, toques e passos."""
import json
import logging
import os

import pytest

import postador_shopee_video as ps
from conftest import consultar, inserir

# O robô no meio do curso: com ele terminado (CURSO_EM_ANDAMENTO = False), estes testes continuam valendo (conftest).
pytestmark = pytest.mark.usefixtures("curso_em_andamento")

TELA_EU = """<?xml version='1.0' encoding='UTF-8' standalone='yes' ?>
<hierarchy rotation="0">
  <node text="" class="android.widget.FrameLayout" bounds="[0,0][720,1280]" clickable="false">
    <node text="ContaDoRafael.Oficial" resource-id="com.shopee.br:id/nome" class="android.widget.TextView"
          bounds="[100,50][400,90]" />
    <node text="2mil Seguidores" class="android.widget.TextView" bounds="[100,100][300,130]" />
    <node text="" content-desc="Criadores &amp; Afiliados" class="android.view.ViewGroup" clickable="true"
          bounds="[360,700][700,780]" />
    <node text="Postar vídeo" class="android.widget.Button" clickable="true" bounds="[500,1100][700,1180]" />
    <node text="Postar" class="android.widget.Button" clickable="true" bounds="[200,1200][520,1260]" />
    <node text="Reutilização" class="android.widget.Switch" checked="true" bounds="[600,300][700,340]" />
    <node text="sem tamanho" class="android.widget.TextView" bounds="[0,0][0,0]" />
    <node text="escondido" class="android.widget.TextView" bounds="[0,0][10,10]" visible-to-user="false" />
    <node text="12:00" resource-id="com.android.systemui:id/clock" package="com.android.systemui"
          class="android.widget.TextView" bounds="[0,0][100,40]" />
  </node>
</hierarchy>"""


class Resposta:
    def __init__(self, output=""):
        self.output = output


class Aparelho:
    """O Android de mentira: guarda os toques, as teclas e os comandos."""

    def __init__(self, tela=TELA_EU, galeria=""):
        self.tela, self.galeria = tela, galeria
        self.toques, self.teclas, self.comandos, self.enviados, self.escrito = [], [], [], [], []

    def dump_hierarchy(self):
        return self.tela

    def click(self, x, y):
        self.toques.append((x, y))

    def press(self, tecla):
        self.teclas.append(tecla)

    def app_start(self, pacote, wait=False):
        self.comandos.append(["abrir", pacote])

    def app_stop(self, pacote):
        self.comandos.append(["fechar", pacote])

    def app_current(self):
        return {"package": "com.shopee.br", "activity": "com.shopee.app.ui.home.HomeActivity"}

    def window_size(self):
        return 720, 1280

    def swipe(self, *pontos):
        self.comandos.append(["rolar", *pontos])

    def __call__(self, **seletor):
        """O d(focused=True) do uiautomator2: aqui, nenhum campo em foco (cai no send_keys)."""
        return type("Campo", (), {"exists": False})()

    def send_keys(self, texto):
        self.escrito.append(texto)

    def shell(self, partes):
        self.comandos.append(partes)
        return Resposta(self.galeria if "content" in partes else "")

    def push(self, origem, destino):
        self.enviados.append((origem, destino))

    def screenshot(self, caminho):
        self.print = caminho
        with open(caminho, "wb") as f:
            f.write(b"png")


@pytest.fixture(autouse=True)
def sem_espera(monkeypatch):
    monkeypatch.setattr(ps.time, "sleep", lambda s: None)


@pytest.mark.parametrize("texto, forma", [
    ("ContaDoRafael.Oficial", "…"),
    ("Postar vídeo", "Postar vídeo"),
    ("Ver Produtos (3)", "Ver Produtos (#)"),
    ("Taxa de comissão 1.5%", "Taxa de comissão #.#%"),
    ("R$749,90", "R$#,#"),
    ("Rafael Novais de Miranda", "… de …"),
    ("2mil Seguidores", "… Seguidores"),
    ("Criadores & Afiliados 🛍️", "Criadores & Afiliados 🛍️"),
    ("Excluir 1 item?", "Excluir # item?"),
    ("Descartar alterações", "Descartar alterações"),
    ("Fixado", "Fixado"),
    ("Copiar link", "Copiar link"),
    ("share video button", "share video button"),
    ("", ""),
])
def test_mascara_tira_o_que_nao_e_botao(texto, forma):
    assert ps.mascarar(texto) == forma


def test_descricao_tem_os_botoes_e_nao_tem_a_conta():
    linhas = ps.descrever(TELA_EU)
    texto = "\n".join(linhas)
    assert "ContaDoRafael" not in texto and "2mil" not in texto
    assert '(600,1140) Button "Postar vídeo" [toque]' in linhas[3]
    assert 'desc="Criadores & Afiliados"' in texto and "id=nome" in texto
    assert "[ligado]" in texto
    assert "sem tamanho" not in texto and "escondido" not in texto
    assert "clock" not in texto and ps.achar(TELA_EU, "@clock") is None


def test_id_que_e_endereco_nao_vai_para_o_log():
    tela = """<hierarchy><node class="android.widget.FrameLayout" bounds="[0,0][720,1280]">
      <node resource-id="_https://cf.shopee.com.br/file/br-11134207-abc_tn_mainpic" class="android.widget.ImageView"
            bounds="[0,0][300,300]" />
      <node resource-id="com.shopee.br:id/buttonActionBarBack" class="android.view.ViewGroup" clickable="true"
            bounds="[0,0][100,100]" />
    </node></hierarchy>"""
    linhas = "\n".join(ps.descrever(tela))
    assert "https" not in linhas and "cf.shopee" not in linhas and "id=…" in linhas
    assert "id=buttonActionBarBack" in linhas


def test_acha_igual_antes_de_parecido():
    assert ps.achar(TELA_EU, "Postar") == (360, 1230)
    assert ps.achar(TELA_EU, "postar VÍDEO") == (600, 1140)
    assert ps.achar(TELA_EU, "Criadores") == (530, 740)
    assert ps.achar(TELA_EU, "@nome") == (250, 70)
    assert ps.achar(TELA_EU, "Comprar") is None
    assert ps.achar("isso não é xml", "Postar") is None


def test_explorar_no_celular_espera_o_robo_soltar_o_celular(monkeypatch, capsys):
    # 31/10: o teste da capa parou na hora duas vezes (09:05 e 09:28) com o robô no meio de
    # rascunhos seguidos; o explorar espera ele soltar o celular, até ESPERA_DO_CELULAR.
    import contextlib
    ocupado = {"vezes": 3}

    @contextlib.contextmanager
    def trava():
        if ocupado["vezes"] > 0:
            ocupado["vezes"] -= 1
            yield False
        else:
            yield True

    pausas, feitos = [], []
    monkeypatch.setattr(ps.celular_robo, "trava", trava)
    monkeypatch.setattr(ps.time, "sleep", lambda segundos: pausas.append(segundos))
    monkeypatch.setattr(ps, "_explorar", lambda texto, d, celular: feitos.append(texto) or True)
    assert ps.explorar("tela", celular=True) is True and feitos == ["tela"]
    assert pausas == [ps.PAUSA_DA_ESPERA] * 3 and "esperando ele soltar" in capsys.readouterr().out
    # O robô que não solta o celular no tempo: nada é tocado.
    ocupado["vezes"], feitos[:], pausas[:] = 10 ** 6, [], []
    assert ps.explorar("tela", celular=True) is None and feitos == []
    assert sum(pausas) == ps.ESPERA_DO_CELULAR and "nada foi tocado" in capsys.readouterr().out


def test_explorar_no_celular_pede_o_celular_a_aula_do_curso(monkeypatch, capsys):
    # A gravação do curso de madrugada solta o celular para o explorar, como para o robô (22/11/2026). Fora do
    # Horário do Robô o explorar não toca no celular, e a aula segue sem parar.
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    liberados, feitos = [], []
    monkeypatch.setattr(ps.cursos_robo, "liberar_para_o_robo",
                        lambda quem="robô", **_: liberados.append(quem) or True)
    monkeypatch.setattr(ps, "_explorar", lambda texto, d, celular: feitos.append(texto) or True)
    monkeypatch.setattr(ps, "no_horario_das_rodadas", lambda agora=None: True)
    assert ps.explorar("tela", celular=True) is True and liberados == []
    ps.cursos_robo.anotar_o_sinal()
    assert ps.explorar("tela", celular=True) is True and liberados == ["explorar"] and feitos == ["tela", "tela"]
    monkeypatch.setattr(ps, "no_horario_das_rodadas", lambda agora=None: False)
    assert ps.explorar("tela", celular=True) is None and liberados == ["explorar"] and feitos == ["tela", "tela"]
    assert "fora do horário das rodadas" in capsys.readouterr().out


def test_explorar_pede_o_celular_a_vez_do_curso_que_comeca_enquanto_ele_espera(monkeypatch, capsys):
    # 13/12/2026, 17:28: o explorar começou no intervalo entre uma vez da gravação e a seguinte (a que o painel liga logo
    # depois da que parou pelo código novo do deploy), não pediu o celular e esperou os 15 min com a aula gravando. A vez
    # só atende o pedido feito depois do começo da aula dela: com a gravação no ar, o pedido vai a cada volta.
    import contextlib
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    voltas = {"ocupado": 3}
    liberados, feitos, pedidos = [], [], []

    @contextlib.contextmanager
    def trava():
        if voltas["ocupado"] > 0:
            voltas["ocupado"] -= 1
            yield False
        else:
            yield True

    def pausa(segundos):
        # Na 1ª pausa, a vez seguinte da gravação começa a aula e renova o sinal.
        ps.cursos_robo.anotar_o_sinal()

    monkeypatch.setattr(ps.celular_robo, "trava", trava)
    monkeypatch.setattr(ps.time, "sleep", pausa)
    monkeypatch.setattr(ps, "no_horario_das_rodadas", lambda agora=None: True)
    monkeypatch.setattr(ps.cursos_robo, "liberar_para_o_robo",
                        lambda quem="robô", **_: liberados.append(quem) or False)
    monkeypatch.setattr(ps.cursos_robo, "pedir_o_celular", lambda quem, agora=None: pedidos.append(quem))
    monkeypatch.setattr(ps, "_explorar", lambda texto, d, celular: feitos.append(texto) or True)
    assert not ps.cursos_robo.gravando()
    assert ps.explorar("tela", celular=True) is True and feitos == ["tela"]
    # Sem o sinal na 1ª volta, nada foi pedido; com ele, o pedido foi na 2ª volta e de novo em cada volta seguinte
    # com o celular ocupado (a 3ª e a 4ª).
    assert liberados == ["explorar"] and pedidos == ["explorar", "explorar"]


def test_explorar_entre_as_aulas_espera_a_aula_acabar_e_devolve_o_celular_ao_curso(monkeypatch, capsys):
    # 24/12/2026: às 5h46, o explorar cortou uma aula de 4 h no começo. Com o entre-aulas na frente dos passos, ele espera
    # a aula acabar inteira, a vez seguinte só começa depois dele, e nada é pedido à aula que grava.
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    voltas, feitos = [], []

    def pausa(_segundos):
        voltas.append(ps.cursos_robo.pedido_do_explorar())
        if len(voltas) == 3:
            ps.cursos_robo.soltar_o_sinal()
    monkeypatch.setattr(ps.time, "sleep", pausa)
    monkeypatch.setattr(ps, "no_horario_das_rodadas", lambda agora=None: True)
    monkeypatch.setattr(ps.cursos_robo, "pedir_o_celular", lambda *_a, **_k: pytest.fail("a aula seria cortada"))
    monkeypatch.setattr(ps, "_explorar", lambda texto, d, celular: feitos.append(
        (texto.strip(), ps.cursos_robo.pedido_do_explorar())) or True)
    ps.cursos_robo.anotar_o_sinal()
    assert ps.explorar("entre-aulas; abrir; tocar:Eu", celular=True) is True
    assert voltas == [True] * 3 and feitos == [("abrir; tocar:Eu", True)]
    assert not ps.cursos_robo.pedido_entre_as_aulas() and "esperando a aula acabar" in capsys.readouterr().out
    assert ps.cursos_robo.explorar_ha_pouco()
    ps.cursos_robo._anotar(explorar_acabou_em="")
    # A aula que não acaba a tempo: nada é tocado, e o pedido sai.
    monkeypatch.setattr(ps.time, "sleep", lambda _segundos: ps.cursos_robo.anotar_o_sinal())
    ps.cursos_robo.anotar_o_sinal()
    assert ps.explorar("entre-aulas; abrir", celular=True) is None and len(feitos) == 1
    assert not ps.cursos_robo.pedido_entre_as_aulas() and "a aula não acabou a tempo" in capsys.readouterr().out
    assert not ps.cursos_robo.explorar_ha_pouco()
    # Fora do Horário do Robô, como sempre, nem espera.
    monkeypatch.setattr(ps, "no_horario_das_rodadas", lambda agora=None: False)
    assert ps.explorar("entre-aulas; abrir", celular=True) is None and not ps.cursos_robo.pedido_entre_as_aulas()


def test_explorar_no_celular_solta_o_celular_quando_o_robo_pede(monkeypatch, capsys):
    # 24/11/2026: os explorar seguidos das 10:20 às 10:46 seguraram um post aprovado por 34 min. No celular, o explorar
    # renova o sinal a cada passo, como a gravação do curso, e para antes do passo seguinte quando o robô pede.
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    feitos, com_o_sinal, quem_pede = [], [], ["robô"]

    def passo(d, nome, argumento):
        feitos.append(argumento)
        com_o_sinal.append(ps.cursos_robo.gravando())
        if argumento == "A":
            ps.cursos_robo.pedir_o_celular(quem_pede[0])
        return True, "feito"
    monkeypatch.setattr(ps, "fazer_passo", passo)
    monkeypatch.setattr(ps.time, "sleep", lambda segundos: None)
    assert ps.explorar("tocar:A; tocar:B; tocar:C", Aparelho(), celular=True) is False
    assert feitos == ["A"] and com_o_sinal == [True] and not ps.cursos_robo.gravando()
    assert "== passo 2: tocar → o robô pediu o celular: o explorar parou aqui" in capsys.readouterr().out
    # O pedido de outro explorar não conta (ele espera a vez dele), e o sinal sai no fim.
    quem_pede[0], feitos[:], com_o_sinal[:] = "explorar", [], []
    ps.cursos_robo.pedir_o_celular("explorar")
    assert ps.explorar("tocar:A; tocar:B; tocar:C", Aparelho(), celular=True) is True
    assert feitos == ["A", "B", "C"] and com_o_sinal == [True] * 3 and not ps.cursos_robo.gravando()
    # Fora do celular (o Android virtual), nada de sinal.
    feitos[:], com_o_sinal[:] = [], []
    assert ps.explorar("tocar:B", Aparelho()) is True and com_o_sinal == [False]


def test_explorar_toca_e_descreve_cada_tela(capsys):
    aparelho = Aparelho()
    assert ps.explorar("abrir; tocar:Postar vídeo; voltar", aparelho)
    saida = capsys.readouterr().out
    assert aparelho.toques == [(600, 1140)] and aparelho.teclas == ["back"]
    assert ["abrir", ps.PACOTE] in aparelho.comandos
    assert "== passo 2: tocar:Postar vídeo → tocado em (600, 1140)" in saida
    assert "tela: HomeActivity" in saida
    assert "ContaDoRafael" not in saida


@pytest.mark.parametrize("passo", ["tocar:Postar", "tocar: postar ", "tocar:POSTAR"])
def test_explorar_nunca_toca_em_postar(passo, capsys):
    aparelho = Aparelho()
    assert not ps.explorar(passo, aparelho)
    assert aparelho.toques == []
    assert "nunca toca em Postar" in capsys.readouterr().out


TELA_PRODUTO = """<hierarchy><node class="android.widget.FrameLayout" bounds="[0,0][1080,2400]">
  <node resource-id="com.shopee.br:id/buttonItemLike" class="android.widget.ImageView"
        bounds="[1000,1205][1056,1261]" />
  <node resource-id="com.shopee.br:id/buttonProductAddCart" class="android.view.ViewGroup" clickable="true"
        bounds="[270,2262][540,2400]" />
  <node resource-id="com.shopee.br:id/buttonProductBuyNow" class="android.view.ViewGroup" clickable="true"
        bounds="[540,2262][1080,2400]">
    <node text="Compre agora" class="android.widget.TextView" bounds="[700,2300][920,2360]" />
  </node>
</node></hierarchy>"""


@pytest.mark.parametrize("passo", ["tocar:Compre agora", "tocar:Compre", "tocar:@buttonProductBuyNow",
                                   "tocar:@buttonProductAddCart", "tocar:@btn_post", "xy:810,2331",
                                   "xy:400,2300"])
def test_explorar_nunca_toca_nos_botoes_de_comprar(passo, capsys):
    aparelho = Aparelho(tela=TELA_PRODUTO)
    assert not ps.explorar(passo, aparelho)
    assert aparelho.toques == []
    assert "nunca toca em Postar nem nos botões de comprar" in capsys.readouterr().out


# A página de afiliado que abre do resultado da busca pela foto (vídeo do Rafael, 28/10/2026):
# o Favoritar e, no lugar do Compre Agora, o Compartilhe para Ganhar.
TELA_AFILIADO = """<hierarchy><node class="android.widget.FrameLayout" bounds="[0,0][1080,2400]">
  <node text="Favoritar" class="android.widget.TextView" clickable="true" bounds="[300,2280][520,2380]" />
  <node text="" class="android.view.ViewGroup" clickable="true" bounds="[540,2262][1080,2400]">
    <node text="Compartilhe para&#10;Ganhar" class="android.widget.TextView" bounds="[640,2290][980,2370]" />
  </node>
</node></hierarchy>"""


@pytest.mark.parametrize("passo", ["tocar:Compartilhe para Ganhar", "xy:800,2330"])
def test_explorar_nunca_toca_no_compartilhe_para_ganhar(passo, capsys):
    aparelho = Aparelho(tela=TELA_AFILIADO)
    assert not ps.explorar(passo, aparelho)
    assert aparelho.toques == []
    assert "nem no Compartilhe para Ganhar" in capsys.readouterr().out
    assert ps.explorar("tocar:Favoritar", aparelho) and aparelho.toques == [(410, 2330)]


def test_curtir_toca_so_no_coracao():
    aparelho = Aparelho(tela=TELA_PRODUTO)
    assert ps.explorar("tocar:@buttonItemLike", aparelho)
    assert aparelho.toques == [(1028, 1233)]


# A página que o link abre: foto, preço, nome com a seta e Compre Agora, sem o coração.
TELA_PAGINA_CURTA = """<hierarchy><node class="android.widget.FrameLayout" bounds="[0,0][1080,2400]">
  <node class="android.view.ViewGroup" clickable="true" bounds="[0,1100][1080,1440]">
    <node text="R$59,90" class="android.widget.TextView" bounds="[40,1100][300,1150]" />
    <node text="Vestido Infantil Estampado Gatinho Para Meninas de 4 a 14 Anos"
          class="android.widget.TextView" bounds="[40,1190][1010,1245]" />
  </node>
  <node class="android.view.ViewGroup" clickable="true" bounds="[230,1350][1040,1420]">
    <node text="Compre Agora" class="android.widget.TextView" bounds="[500,1365][720,1410]" />
  </node>
</node></hierarchy>"""


class AparelhoDaPagina(Aparelho):
    """A página curta até o primeiro toque; depois, a página completa (curtida ou não)."""

    def __init__(self, completa=TELA_PRODUTO, curtiu=None):
        super().__init__(tela=TELA_PAGINA_CURTA)
        self.completa, self.curtiu = completa, curtiu

    def dump_hierarchy(self):
        if not self.toques:
            return self.tela
        if len(self.toques) > 1 and self.curtiu:
            return self.curtiu
        return self.completa


CURTIDO = TELA_PRODUTO.replace("buttonItemLike", "buttonItemLiked")


def test_curtir_abre_a_pagina_completa_pelo_nome_e_curte(monkeypatch, capsys):
    _autorais()
    _produto_do_link(monkeypatch, VESTIDO)
    aparelho = AparelhoDaPagina(curtiu=CURTIDO)
    assert ps.explorar("curtir", aparelho)
    # Primeiro o nome do produto (abre a página completa), depois o coração.
    assert aparelho.toques == [(525, 1217), (1028, 1233)]
    saida = capsys.readouterr().out
    assert "produto curtido" in saida and "Vestido" not in saida


def test_o_passo_destaque_conta_como_o_robo_e_guarda_a_tela_de_cada_um(monkeypatch, capsys):
    # P461 1 (24/12/2026): só olhando; no log, só os números.
    import robo_shopee_video as robo
    pedidos, casos = [], []

    def contar(_d, _config, limite, depois_de_cada):
        pedidos.append(limite)
        depois_de_cada(1, "3 (40 s)")
        return "vídeos em destaque: 3 (40 s)"
    monkeypatch.setattr(robo, "contar_os_destaques", contar)
    monkeypatch.setattr(ps.casos_robo, "guardar", lambda _d, _acao, _resultado, motivo, passo="": casos.append((passo, motivo)) or "p")
    aparelho = AparelhoDaPagina()
    assert ps.explorar("destaque:2", aparelho) and ps.explorar("destaque", aparelho) and not aparelho.toques
    assert pedidos == [2, robo.DESTAQUES_POR_RODADA]
    assert casos[0] == ("destaque", "produto 1: 3 (40 s)")
    assert "vídeos em destaque: 3 (40 s)" in capsys.readouterr().out
    assert not ps.explorar("destaque:9", aparelho) and not ps.explorar("destaque:x", aparelho)
    assert f"destaque:N, com N de 1 a {ps.MAXIMO_DE_DESTAQUES}" in capsys.readouterr().out


class Coracao(AparelhoDaPagina):
    """A página completa com o coração que troca a cada toque (ou não, quando o toque não pega)."""

    def __init__(self, descurte=True, curte=True):
        super().__init__(completa=CURTIDO)
        self.descurte, self.curte = descurte, curte

    def click(self, x, y):
        super().click(x, y)
        if len(self.toques) == 1:
            return                                                        # o nome: abre a página completa
        if self.completa == CURTIDO and self.descurte:
            self.completa = TELA_PRODUTO
        elif self.completa == TELA_PRODUTO and self.curte:
            self.completa = CURTIDO


def test_curtir_com_o_produto_ja_curtido_descurte_e_curte_de_novo(monkeypatch, capsys):
    # Pedido do Rafael (24/10): já curtido de outro dia, descurtir e curtir de novo faz o
    # produto ir para o 1º lugar de Minhas Curtidas.
    import registro_processos as rp
    _autorais()
    _produto_do_link(monkeypatch, VESTIDO)
    aparelho = Coracao()
    assert ps.explorar("curtir", aparelho)
    assert aparelho.toques == [(525, 1217), (1028, 1233), (1028, 1233)] and aparelho.completa == CURTIDO
    assert "descurti e curti de novo" in capsys.readouterr().out
    linha = [l for l in rp.contagem("2000-01-01 00:00:00") if l[1] == "curtir o produto"][0]
    assert linha[2:4] == ("já estava curtido", "descurtido e curtido de novo")


def test_curtido_que_nao_descurte_segue_e_o_que_nao_volta_a_curtir_para(monkeypatch):
    _autorais()
    _produto_do_link(monkeypatch, VESTIDO)
    # O toque para descurtir não pegou: continua curtido, só mais embaixo; segue.
    aparelho = Coracao(descurte=False)
    assert ps.explorar("curtir", aparelho)
    assert len(aparelho.toques) == 2
    # Descurtiu, mas não volta a curtir: tenta 2 vezes e para (sem o produto na lista).
    aparelho = Coracao(curte=False)
    assert not ps.explorar("curtir", aparelho)
    assert len(aparelho.toques) == 4 and aparelho.completa == TELA_PRODUTO


def test_descurtir_que_nao_acha_a_pagina_ou_o_coracao_fica_no_registro(monkeypatch):
    # Vídeo do Rafael das 20:17 de 02/11: curtidas ficaram para trás no fim do rascunho sem rastro
    # no registro (a página do produto que não abriu, a página sem o coração).
    import registro_processos as rp
    monkeypatch.setattr(ps, "abrir_pagina_completa", lambda d, video: (False, "a página não abriu", None))
    assert ps.descurtir(Aparelho(tela=TELA_PRODUTO), {"link": "x"}) == (False, "a página não abriu")
    sem_coracao = '<?xml version="1.0"?><hierarchy rotation="0"></hierarchy>'
    assert not ps.descurtir_na_pagina(Aparelho(tela=sem_coracao), sem_coracao)[0]
    linhas = {(l[2], l[3]) for l in rp.contagem("2000-01-01 00:00:00") if l[1] == "descurtir no fim do rascunho"}
    assert linhas == {("a página do produto não abriu", ""), ("o coração não está na página", "")}


def test_curtir_deixa_no_registro_se_o_produto_ja_estava_curtido():
    # O checkup liga o curtir ao "nome não achado" do anexar.
    import registro_processos as rp
    aparelho = Aparelho(tela=TELA_PRODUTO)
    aparelho.click = lambda x, y: setattr(aparelho, "tela", CURTIDO)
    assert ps.curtir_na_pagina(aparelho, TELA_PRODUTO)[0]
    # O toque para descurtir que não pega fica no registro com o motivo.
    assert ps.curtir_na_pagina(Aparelho(tela=CURTIDO), CURTIDO)[0]
    linhas = {(l[2], l[3]) for l in rp.contagem("2000-01-01 00:00:00") if l[1] == "curtir o produto"}
    assert linhas == {("curtido agora", ""), ("já estava curtido", "o toque para descurtir não pegou")}


def test_curtir_rola_atras_do_coracao_e_para_sem_ele(monkeypatch, capsys):
    _autorais()
    _produto_do_link(monkeypatch, VESTIDO)
    aparelho = AparelhoDaPagina(completa=TELA_PAGINA_CURTA.replace("Vestido", "Outro"))
    assert not ps.explorar("curtir", aparelho)
    assert aparelho.toques == [(525, 1217)]
    assert len([c for c in aparelho.comandos if c[0] == "rolar"]) == ps.ROLAGENS_DO_CORACAO
    assert "o coração não está na página" in capsys.readouterr().out


def test_curtir_sem_o_nome_do_produto_na_pagina_nao_toca_em_nada(monkeypatch, capsys):
    _autorais()
    _produto_do_link(monkeypatch, "Fibra Proteína Cabelo Cacheado Luxo")
    aparelho = AparelhoDaPagina()
    assert not ps.explorar("curtir", aparelho)
    assert aparelho.toques == []
    assert "não está na página" in capsys.readouterr().out


def test_curtir_que_nao_pega_avisa(monkeypatch, capsys):
    _autorais()
    _produto_do_link(monkeypatch, VESTIDO)
    aparelho = AparelhoDaPagina()
    assert not ps.explorar("curtir", aparelho)
    # O nome, o coração e, sem o coração trocar depois da espera, mais um toque nele.
    assert aparelho.toques == [(525, 1217), (1028, 1233), (1028, 1233)]
    assert "não ficou curtido" in capsys.readouterr().out


def test_passo_desconhecido_nao_toca_em_nada(capsys):
    aparelho = Aparelho()
    assert ps.explorar("abrir; publicar", aparelho) is None
    assert aparelho.comandos == [] and "passo desconhecido: publicar" in capsys.readouterr().out


def test_o_tocar_se_houver_segue_sem_a_janela_e_toca_com_ela(capsys):
    """31/12/2026, 20h: a página de um tutorial abriu uma vez com a janela "Continuar na web" e outra sem ela."""
    aparelho = Aparelho()
    assert ps.explorar("tocar-se:Continuar na web; voltar", aparelho) is True
    assert aparelho.toques == [] and aparelho.teclas == ["back"]
    assert "não está na tela: segue" in capsys.readouterr().out
    com_ela = Aparelho(TELA_EU.replace("</hierarchy>", '<node text="Continuar na web" class="android.widget.TextView" '
                                       'bounds="[400,300][600,340]" clickable="true" /></hierarchy>'))
    assert ps.explorar("tocar-se:Continuar na web; voltar", com_ela) is True
    assert com_ela.toques == [(500, 320)]
    # O que nunca é tocado continua recusado, também assim.
    assert ps.explorar("tocar-se:Postar; voltar", Aparelho()) is False


def test_para_no_primeiro_passo_que_falha(capsys):
    aparelho = Aparelho()
    assert ps.explorar("tocar:Botão que não existe; voltar", aparelho) is False
    assert aparelho.teclas == [] and "não achei na tela" in capsys.readouterr().out


TELA_VERIFICACAO = """<?xml version='1.0' encoding='UTF-8' standalone='yes' ?>
<hierarchy rotation="0">
  <node text="" class="android.widget.FrameLayout" bounds="[0,0][720,1280]">
    <node text="Verificação" resource-id="com.shopee.br:id/title_text" class="android.widget.TextView"
          clickable="true" bounds="[200,100][500,160]" />
    <node text="" resource-id="NEW_CAPTCHA" class="android.view.View" bounds="[0,300][720,900]" />
    <node text="Atualizar CAPTCHA" class="android.widget.Button" clickable="true" bounds="[500,700][600,760]" />
  </node>
</hierarchy>"""


def test_verificacao_antes_do_primeiro_passo_nao_toca_em_nada(capsys):
    aparelho = Aparelho(tela=TELA_VERIFICACAO)
    assert ps.explorar("voltar; xy:300,600; tocar:Atualizar", aparelho) is False
    assert aparelho.toques == [] and aparelho.teclas == []
    assert "o Rafael resolve com a mão" in capsys.readouterr().out


def test_verificacao_depois_de_um_passo_para_ali(capsys):
    class VaiParaVerificacao(Aparelho):
        def app_start(self, pacote, wait=False):
            super().app_start(pacote, wait)
            self.tela = TELA_VERIFICACAO

    aparelho = VaiParaVerificacao()
    assert ps.explorar("abrir; voltar; tocar:Atualizar", aparelho) is False
    saida = capsys.readouterr().out
    assert aparelho.teclas == [] and aparelho.toques == []
    assert "== passo 1: abrir" in saida and "passo 2" not in saida and "o Rafael resolve com a mão" in saida
    assert ps.codigo_de_saida(False) == 0                                # resposta da exploração, não erro


def test_verificacao_no_celular_manda_a_tela_no_privado(monkeypatch, capsys):
    abertas = []
    monkeypatch.setattr(ps.av, "abrir_tela", lambda celular=False, verificacao=False:
                        abertas.append((celular, verificacao)) or True)
    aparelho = Aparelho(tela=TELA_VERIFICACAO)
    assert ps.explorar("voltar", aparelho, celular=True) is False
    assert abertas == [(True, True)] and aparelho.teclas == []
    assert not ps.explorar("voltar", Aparelho(tela=TELA_VERIFICACAO))  # no Android virtual, só para
    assert abertas == [(True, True)]


def test_com_a_tela_do_celular_aberta_o_robo_nao_mexe(relogio, monkeypatch, capsys):
    relogio("15:00")
    monkeypatch.setattr(ps.celular_robo, "conectado", lambda: True)
    monkeypatch.setattr(ps.av, "tela_aberta", lambda: True)
    monkeypatch.setattr(ps, "conectar", lambda celular: pytest.fail("não devia conectar"))
    assert ps.explorar("xy:10,20", celular=True) is None
    assert "tela do celular está aberta" in capsys.readouterr().out


def test_tela_comum_nao_e_verificacao():
    assert not ps.eh_verificacao(TELA_EU) and ps.eh_verificacao(TELA_VERIFICACAO)


def test_pagina_no_chrome_com_o_aviso_do_recaptcha_nao_e_a_verificacao_da_shopee():
    # 13/12/2026, 18:35: a página de login de um curso guardado tem no rodapé o aviso do reCAPTCHA, e o explorar parou e
    # mandou ao Rafael o aviso da Verificação da Shopee. Só a Shopee (fora do Chrome) pede a Verificação.
    rodape = ('<node text="Este site é protegido pelo reCAPTCHA e se aplicam a Política de Privacidade" '
              'package="{pacote}" class="android.widget.TextView" bounds="[40,1600][1040,1660]" />')
    tela = '<hierarchy rotation="0">{}</hierarchy>'
    assert not ps.eh_verificacao(tela.format(rodape.format(pacote="com.android.chrome")))
    assert ps.eh_verificacao(tela.format(rodape.format(pacote="com.shopee.br")))
    titulo = ('<node text="Verificação" package="com.android.chrome" class="android.widget.TextView" '
              'bounds="[200,100][500,160]" />')
    assert not ps.eh_verificacao(tela.format(titulo))


def test_erro_no_passo_mostra_so_o_tipo(capsys):
    class Quebrado(Aparelho):
        def click(self, x, y):
            raise RuntimeError("segredo do aparelho")

    assert not ps.explorar("xy:10,20", Quebrado())
    saida = capsys.readouterr().out
    assert "erro: RuntimeError" in saida and "segredo" not in saida


def test_rolar_escrever_e_teclas():
    aparelho = Aparelho()
    assert ps.explorar("rolar:baixo; rolar:cima; escrever:teste; inicio; esperar:2; tela", aparelho)
    assert ["rolar", 360, 960, 360, 384, 0.4] in aparelho.comandos
    assert ["rolar", 360, 384, 360, 960, 0.4] in aparelho.comandos
    assert aparelho.escrito == ["teste"] and aparelho.teclas == ["home"]


def _autorais():
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    inserir("CREATE TABLE fila_autorais (id_unico TEXT PRIMARY KEY, legenda TEXT, caminho_arquivo TEXT, "
            "data_captura TEXT)")
    with open("archive/antigo.mp4", "wb") as f:
        f.write(b"video")
    inserir("INSERT INTO fila_autorais VALUES ('novo', 'Link: https://s.shopee.com.br/novo', "
            "'archive/sumiu.mp4', '2026-10-05 10:00')")
    inserir("INSERT INTO fila_autorais VALUES ('antigo', '<b>Produto</b>\n🔗 https://s.shopee.com.br/abc\n#tag', "
            "'archive/antigo.mp4', '2026-10-04 10:00')")


def test_video_da_fonte_pula_o_que_perdeu_o_arquivo():
    assert ps.video_da_fonte() is None
    _autorais()
    video = ps.video_da_fonte()
    assert video["arquivo"] == os.path.abspath("archive/antigo.mp4") and video["link"] == "https://s.shopee.com.br/abc"
    assert video["id"] == "antigo" and video["nome"] == "Produto"


def test_video_da_fonte_segue_a_fonte_do_painel():
    _autorais()
    import db
    db.salvar_config("fila_clonagem", {"fila": [{"id": 7, "caminho_video": "archive/viral.mp4",
                                                 "link_original": "https://s.shopee.com.br/viral",
                                                 "data_captura": "2026-10-17 10:00"}]})
    with open("archive/viral.mp4", "wb") as f:
        f.write(b"video")
    db.salvar_config(ps.CHAVE_PAINEL, {"fonte": "viral"})
    video = ps.video_da_fonte()
    assert (video["arquivo"], video["link"]) == (os.path.abspath("archive/viral.mp4"), "https://s.shopee.com.br/viral")


def test_link_e_titulo_usam_o_video_escolhido_no_passo_video():
    _autorais()
    assert ps.explorar("video", Aparelho(galeria=f"Row: 0 _display_name={ps.NOME_NA_GALERIA}"))
    with open("archive/mais_novo.mp4", "wb") as f:
        f.write(b"video")
    inserir("INSERT INTO fila_autorais VALUES ('mais_novo', 'Link: https://s.shopee.com.br/outro', "
            "'archive/mais_novo.mp4', '2026-10-06 10:00')")
    assert ps.video_do_teste()["id"] == "antigo"
    assert ps.video_do_teste(novo=True)["id"] == "mais_novo"
    os.remove("archive/mais_novo.mp4")
    assert ps.video_do_teste()["id"] == "antigo"


def test_passo_video_usa_o_video_guardado_e_so_video_novo_troca(monkeypatch):
    _autorais()

    async def converter(link):
        return "https://shopee.com.br/product/11/22"

    monkeypatch.setattr(ps, "link_para_converter", converter)
    assert ps.explorar("link", Aparelho())
    with open("archive/mais_novo.mp4", "wb") as f:
        f.write(b"video")
    inserir("INSERT INTO fila_autorais VALUES ('mais_novo', 'Link: https://s.shopee.com.br/outro', "
            "'archive/mais_novo.mp4', '2026-10-06 10:00')")
    galeria = f"Row: 0 _display_name={ps.NOME_NA_GALERIA}"
    aparelho = Aparelho(galeria=galeria)
    assert ps.explorar("video", aparelho)
    assert aparelho.enviados[0][0] == os.path.abspath("archive/antigo.mp4")
    aparelho = Aparelho(galeria=galeria)
    assert ps.explorar("video:novo", aparelho)
    assert aparelho.enviados[0][0] == os.path.abspath("archive/mais_novo.mp4")


def test_titulo_da_ia_vai_para_o_campo_e_o_log_mostra_so_o_tamanho(monkeypatch, capsys):
    _autorais()
    pedidos = []

    async def textos(arquivo, nome):
        pedidos.append((arquivo, nome))
        return {"violacao": False, "motivo": "", "titulo": "Garrafa térmica inox 1 litro", "comentario": "x"}

    monkeypatch.setattr(ps.assistente, "textos_do_video", textos)
    aparelho = Aparelho()
    assert ps.explorar("titulo", aparelho)
    assert aparelho.escrito == ["Garrafa térmica inox 1 litro"]
    assert pedidos == [(os.path.abspath("archive/antigo.mp4"), "Produto")]
    # Guardado para a aprovação do rascunho mostrar o texto que está na legenda.
    assert ps.db.ler_config(ps.CHAVE_TESTE)["titulo"] == "Garrafa térmica inox 1 litro"
    saida = capsys.readouterr().out
    assert "título com 28 caracteres" in saida and "Garrafa" not in saida


def test_comentario_da_ia_vai_so_para_o_privado_com_o_lembrete(monkeypatch, capsys):
    _autorais()

    async def textos(arquivo, nome):
        return {"violacao": False, "motivo": "", "titulo": "Garrafa térmica inox 1 litro",
                "comentario": "Amei essa garrafa! #achadinhos"}

    monkeypatch.setattr(ps.assistente, "textos_do_video", textos)
    avisos = []
    monkeypatch.setattr(ps.avisar_rafael, "mandar_texto", lambda texto: avisos.append(texto) or True)
    assert not ps.explorar("comentario", Aparelho())
    assert avisos == [] and "o passo titulo vem antes" in capsys.readouterr().out
    assert ps.explorar("titulo; comentario", Aparelho())
    # O comentário vai sozinho, numa mensagem só dele, para copiar com um toque.
    assert avisos == [ps.AVISO_COMENTARIO, "Amei essa garrafa! #achadinhos"]
    assert "curta o vídeo e comente" in avisos[0]
    saida = capsys.readouterr().out
    assert "comentário com 30 caracteres" in saida and "Amei" not in saida


def test_log_da_ia_nao_vai_para_o_log_publico(monkeypatch, capsys, caplog):
    _autorais()

    async def textos(arquivo, nome):
        logging.getLogger("httpx").warning("HTTP Request: POST /upload?upload_id=SESSAO")
        logging.getLogger("API_Gemini").error("falha com SESSAO")
        return {"violacao": False, "motivo": "", "titulo": "Garrafa", "comentario": "x"}

    monkeypatch.setattr(ps.assistente, "textos_do_video", textos)
    assert ps.explorar("titulo", Aparelho())
    saida = capsys.readouterr()
    assert "SESSAO" not in saida.out + saida.err + caplog.text
    assert logging.getLogger("API_Gemini").isEnabledFor(logging.ERROR)


def test_titulo_com_violacao_nao_e_escrito(monkeypatch, capsys):
    _autorais()

    async def textos(arquivo, nome):
        return {"violacao": True, "motivo": "marca", "titulo": "", "comentario": ""}

    monkeypatch.setattr(ps.assistente, "textos_do_video", textos)
    aparelho = Aparelho()
    assert not ps.explorar("titulo", aparelho)
    assert aparelho.escrito == [] and "violação" in capsys.readouterr().out


def test_print_vai_so_para_o_privado_e_o_arquivo_sai(monkeypatch, capsys):
    mandados = []

    def mandar_foto(caminho, legenda=""):
        with open(caminho, "rb") as f:
            mandados.append(f.read())
        return True

    monkeypatch.setattr(ps.avisar_rafael, "mandar_foto", mandar_foto)
    aparelho = Aparelho()
    assert ps.explorar("print", aparelho)
    assert mandados == [b"png"] and not os.path.exists(aparelho.print)
    assert "print mandado no privado" in capsys.readouterr().out
    monkeypatch.setattr(ps.avisar_rafael, "mandar_foto", lambda caminho, legenda="": False)
    assert not ps.explorar("print", aparelho) and not os.path.exists(aparelho.print)


def test_link_abre_o_link_do_video_como_veio_sem_mostrar_o_endereco(monkeypatch, capsys):
    _autorais()

    async def converter(link):
        assert link == "https://s.shopee.com.br/abc"
        return "https://shopee.com.br/product/11/22"

    monkeypatch.setattr(ps, "link_para_converter", converter)
    aparelho = Aparelho()
    assert ps.explorar("link", aparelho)
    assert ["am", "start", "-a", "android.intent.action.VIEW", "-d", "https://s.shopee.com.br/abc",
            "-p", ps.PACOTE] in aparelho.comandos
    assert not any("shopee.com.br/product" in parte for comando in aparelho.comandos for parte in comando)
    saida = capsys.readouterr().out
    assert "aberto: produto" in saida and "shopee.com.br" not in saida


def test_video_vai_para_a_galeria():
    _autorais()
    aparelho = Aparelho(galeria=f"Row: 0 _display_name={ps.NOME_NA_GALERIA}")
    assert ps.explorar("video", aparelho)
    assert aparelho.enviados == [(os.path.abspath("archive/antigo.mp4"), f"{ps.GALERIA}/{ps.NOME_NA_GALERIA}")]
    assert not ps.explorar("video", Aparelho(galeria=""))


def test_sem_video_na_fonte_o_link_e_o_video_falham(capsys):
    assert not ps.explorar("video", Aparelho())
    assert "nenhum vídeo da fonte do painel" in capsys.readouterr().out
    assert not ps.explorar("foto", Aparelho())


JPG = b"\xff\xd8\xff\xe0" + b"0" * 32


@pytest.mark.parametrize("dados, extensao", [
    (JPG, "jpg"), (b"\x89PNG\r\n\x1a\n" + b"0" * 8, "png"), (b"RIFF\x10\x00\x00\x00WEBPVP8 ", "webp"),
    (b"<html>erro</html>", None), (b"", None)])
def test_extensao_da_foto_sai_dos_bytes(dados, extensao):
    assert ps.extensao_da_foto(dados) == extensao


def test_foto_do_anuncio_vai_para_a_galeria_e_foto_apagar_tira(monkeypatch, capsys):
    _autorais()
    monkeypatch.setattr(ps, "anuncio_do_produto", lambda video: {"foto": JPG, "nome": "Produto", "preco": 9.9})
    monkeypatch.setattr(ps, "nome_novo_da_foto", lambda: f"{ps.NOME_DA_FOTO}_123")
    aparelho = Aparelho(galeria=f"Row: 0 _display_name={ps.NOME_DA_FOTO}_123.jpg")
    assert ps.explorar("foto", aparelho)
    [(temporario, destino)] = aparelho.enviados
    assert destino == f"{ps.GALERIA}/{ps.NOME_DA_FOTO}_123.jpg" and not os.path.exists(temporario)
    assert ["content", "query", "--uri", "content://media/external/images/media",
            "--projection", "_display_name"] in aparelho.comandos
    assert "foto do anúncio na galeria" in capsys.readouterr().out
    # Sem a foto na galeria depois do aviso, o passo falha. A de nome antigo, sem a hora, não
    # é a desta busca: com o mesmo nome toda vez, a galeria ficava com a imagem da anterior.
    assert not ps.explorar("foto", Aparelho(galeria=""))
    assert not ps.explorar("foto", Aparelho(galeria=f"Row: 0 _display_name={ps.NOME_DA_FOTO}.jpg"))
    aparelho = Aparelho()
    assert ps.explorar("foto:apagar", aparelho)
    assert ["find", ps.GALERIA, "-maxdepth", "1", "-name", f"{ps.NOME_DA_FOTO}*", "-delete"] in aparelho.comandos
    assert aparelho.toques == [] and aparelho.enviados == []


def test_cada_foto_da_busca_vai_para_a_galeria_com_um_nome_novo():
    # 29/10: com o mesmo nome toda vez, a galeria e o app ficavam com a imagem da busca
    # anterior e buscavam por ela (óculos de sol na busca de um liquidificador).
    class ComAGaleria(Aparelho):
        def shell(self, partes):
            self.comandos.append(partes)
            return Resposta(" ".join(destino.rsplit("/", 1)[-1] for _o, destino in self.enviados))

    aparelho = ComAGaleria()
    primeira, segunda = ps.por_foto_na_galeria(aparelho, JPG), ps.por_foto_na_galeria(aparelho, JPG)
    assert primeira.startswith(f"{ps.NOME_DA_FOTO}_") and primeira.endswith(".jpg")
    assert segunda and segunda != primeira
    ps.tirar_foto_da_galeria(aparelho, segunda)
    assert ["am", "broadcast", "-a", "android.intent.action.MEDIA_SCANNER_SCAN_FILE", "-d",
            f"file://{ps.GALERIA}/{segunda}"] in aparelho.comandos


@pytest.mark.parametrize("anuncio", [{}, {"foto": None}, {"foto": b"<html>erro</html>"}])
def test_sem_a_foto_do_anuncio_nada_vai_para_a_galeria(anuncio, monkeypatch, capsys):
    _autorais()
    monkeypatch.setattr(ps, "anuncio_do_produto", lambda video: anuncio)
    aparelho = Aparelho()
    assert not ps.explorar("foto", aparelho)
    assert aparelho.enviados == []


TELA_CURTIDAS = """<?xml version='1.0' encoding='UTF-8' standalone='yes' ?>
<hierarchy rotation="0">
  <node text="" class="android.widget.FrameLayout" bounds="[0,0][1080,2400]" clickable="false">
    <node text="Adicionar Produto" class="android.widget.TextView" bounds="[400,150][740,200]" />
    <node text="Minhas Curtidas" class="android.view.ViewGroup" clickable="true" bounds="[300,410][510,460]" />
    <node text="" class="android.widget.ScrollView" clickable="true" bounds="[0,700][1080,2400]">
      <node text="" class="android.view.ViewGroup" clickable="true" bounds="[0,780][1080,1055]">
        <node text="Fibra Proteína Cabelo Cacheado Luxo" class="android.widget.TextView"
              bounds="[300,770][1040,830]" />
        <node text="R$125,32" class="android.widget.TextView" bounds="[300,970][430,1010]" />
        <node text="" class="android.view.ViewGroup" clickable="true" bounds="[840,945][1010,1010]">
          <node text="Adicionar" class="android.widget.TextView" bounds="[850,955][1000,1000]" />
        </node>
      </node>
      <node text="" class="android.view.ViewGroup" clickable="true" bounds="[0,1060][1080,1330]">
        <node text="Vestido Infantil Estampado Gatinho Para Meninas de 4 a 14 Anos"
              class="android.widget.TextView" bounds="[300,1070][1040,1130]" />
        <node text="R$59,90" class="android.widget.TextView" bounds="[300,1250][430,1290]" />
        <node text="" class="android.view.ViewGroup" clickable="true" bounds="[840,1225][1010,1290]">
          <node text="Adicionar" class="android.widget.TextView" bounds="[850,1235][1000,1280]" />
        </node>
      </node>
    </node>
  </node>
</hierarchy>"""
VESTIDO = "Vestido Infantil Estampado Gatinho Para Meninas de 4 a 14 Anos"


TELA_EDITAR_NOME = """<?xml version='1.0' encoding='UTF-8' standalone='yes' ?>
<hierarchy rotation="0">
  <node text="" class="android.widget.FrameLayout" bounds="[0,0][1080,2400]" clickable="false">
    <node text="Editar nome do produto" class="android.widget.TextView" bounds="[300,1310][780,1370]" />
    <node text="NOME_NA_JANELA" class="android.widget.TextView" bounds="[360,1450][1040,1510]" />
    <node text="R$59,90" class="android.widget.TextView" bounds="[360,1610][700,1660]" />
    <node text="" class="android.view.ViewGroup" clickable="true" bounds="[40,2270][1040,2360]">
      <node text="Feito" class="android.widget.TextView" bounds="[480,2290][600,2340]" />
    </node>
  </node>
</hierarchy>"""


class AparelhoComJanela(Aparelho):
    """Mostra a lista até o primeiro toque e, depois dele, a janela de editar o nome."""

    def __init__(self, tela=TELA_CURTIDAS, nome_na_janela=VESTIDO):
        super().__init__(tela=tela)
        self.janela = TELA_EDITAR_NOME.replace("NOME_NA_JANELA", nome_na_janela)

    def dump_hierarchy(self):
        return self.janela if self.toques else self.tela


def _produto_do_link(monkeypatch, nome):
    links = []

    async def produtos_do_link(link):
        links.append(link)
        return ([{"nome": nome, "preco": 59.9, "comissao": 10.0}] if nome else []), link

    monkeypatch.setattr(ps.assistente, "produtos_do_link", produtos_do_link)
    return links


def _avisos(monkeypatch):
    avisos = []
    monkeypatch.setattr(ps.avisar_rafael, "mandar_texto", lambda texto: avisos.append(texto) or True)
    return avisos


def test_produto_adiciona_o_do_video_pelo_nome_e_nao_o_primeiro_da_lista(monkeypatch, capsys):
    _autorais()
    links = _produto_do_link(monkeypatch, VESTIDO)
    avisos = _avisos(monkeypatch)
    aparelho = AparelhoComJanela()
    assert ps.explorar("produto", aparelho)
    assert aparelho.toques == [(925, 1257)] and links == ["https://s.shopee.com.br/abc"] and avisos == []
    saida = capsys.readouterr().out
    assert "achado pelo nome" in saida and "a janela confere" in saida
    assert "Vestido" not in saida and "Gatinho" not in saida
    # O anexado fica no registro, com quantas vezes rolou a lista.
    import registro_processos as rp
    assert [l[2:4] for l in rp.contagem("2000-01-01 00:00:00") if l[1] == "anexar o produto"] == [
        ("anexado", "pelo nome; 0 rolada(s)")]


def test_produto_aceita_o_nome_cortado_na_lista_e_na_janela(monkeypatch):
    _autorais()
    _produto_do_link(monkeypatch, VESTIDO)
    aparelho = AparelhoComJanela(tela=TELA_CURTIDAS.replace(VESTIDO, "Vestido Infantil Estampado Gatinho…"),
                                 nome_na_janela="Vestido Infantil Estampado Gatinho Para")
    assert ps.explorar("produto", aparelho)
    assert aparelho.toques == [(925, 1257)]


def test_produto_nao_toca_onde_a_bolinha_da_motorola_cobre(monkeypatch):
    _autorais()
    _produto_do_link(monkeypatch, VESTIDO)
    bolinha = ('<node text="" resource-id="com.motorola.mototour:id/root" package="com.motorola.mototour" '
               'class="android.widget.FrameLayout" bounds="[890,1190][1060,1330]" />\n  </node>\n</hierarchy>')
    tela = TELA_CURTIDAS.replace("  </node>\n</hierarchy>", bolinha).replace(
        'class="android.widget.TextView" bounds=', 'package="com.shopee.br" class="android.widget.TextView" bounds=')
    aparelho = AparelhoComJanela(tela=tela)
    assert ps.explorar("produto", aparelho)
    assert aparelho.toques == [(880, 1257)]
    coberta = tela.replace("[890,1190][1060,1330]", "[840,1190][1060,1330]")
    aparelho = AparelhoComJanela(tela=coberta)
    assert not ps.explorar("produto", aparelho)
    assert aparelho.toques == []


def test_janela_de_outro_produto_para_sem_tocar_em_feito(monkeypatch, capsys):
    _autorais()
    _produto_do_link(monkeypatch, VESTIDO)
    avisos = _avisos(monkeypatch)
    aparelho = AparelhoComJanela(nome_na_janela="Fibra Proteína Cabelo Cacheado Luxo")
    assert not ps.explorar("produto; tocar:Feito", aparelho)
    assert aparelho.toques == [(925, 1257)]
    assert len(avisos) == 1 and "outro produto" in avisos[0] and VESTIDO in avisos[0]
    saida = capsys.readouterr().out
    assert "Feito não tocado" in saida and "passo 2" not in saida and "Fibra" not in saida


def test_janela_de_outro_produto_ja_aberta_nao_toca_em_nada(monkeypatch, capsys):
    _autorais()
    _produto_do_link(monkeypatch, VESTIDO)
    avisos = _avisos(monkeypatch)
    aparelho = AparelhoComJanela(nome_na_janela="Fibra Proteína Cabelo Cacheado Luxo")
    aparelho.tela = aparelho.janela
    assert not ps.explorar("produto", aparelho)
    assert aparelho.toques == [] and not any(comando[0] == "rolar" for comando in aparelho.comandos)
    assert len(avisos) == 1 and "Feito não tocado" in capsys.readouterr().out


def test_produto_fora_da_lista_nao_adiciona_nada_e_avisa_no_privado(monkeypatch, capsys):
    _autorais()
    _produto_do_link(monkeypatch, "Garrafa Térmica Inox 1 Litro Com Alça")
    avisos = _avisos(monkeypatch)
    aparelho = Aparelho(tela=TELA_CURTIDAS)
    assert not ps.explorar("produto", aparelho)
    assert aparelho.toques == []
    # A lista não muda depois de rolar: acabou, e o robô para de rolar e volta ao alto para
    # a última chance (o 1º pela foto, que aqui não tem o print da tela).
    assert sum(1 for comando in aparelho.comandos if comando[0] == "rolar") == 2
    assert len(avisos) == 1 and "Garrafa Térmica Inox" in avisos[0]
    saida = capsys.readouterr().out
    assert "nada adicionado" in saida and "Garrafa" not in saida


def test_produto_sem_nome_pelo_link_nao_adiciona_nada(monkeypatch, capsys):
    _autorais()
    _produto_do_link(monkeypatch, "")
    avisos = _avisos(monkeypatch)
    aparelho = Aparelho(tela=TELA_CURTIDAS)
    assert not ps.explorar("produto", aparelho)
    assert aparelho.toques == [] and len(avisos) == 1
    assert "o link não diz o produto" in capsys.readouterr().out


TELA_FINAL = """<?xml version='1.0' encoding='UTF-8' standalone='yes' ?>
<hierarchy rotation="0">
  <node text="" class="android.widget.FrameLayout" bounds="[0,0][1080,2400]" clickable="false">
    <node text="Adicionar produto" resource-id="com.shopee.br:id/tv_add_product_title"
          class="android.widget.TextView" bounds="[40,710][320,750]" />
    PRODUTOS
    <node text="Rascunhos" resource-id="com.shopee.br:id/tv_drafts_box" class="android.widget.TextView"
          clickable="true" bounds="[40,2270][185,2345]" />
    <node text="Postar" resource-id="com.shopee.br:id/btn_post" class="android.widget.TextView"
          clickable="true" bounds="[260,2265][1000,2340]" />
  </node>
</hierarchy>"""


def _tela_final(*nomes):
    produtos = "\n".join(f'<node text="{nome}" resource-id="com.shopee.br:id/tv_product_title" '
                         f'class="android.widget.TextView" bounds="[130,{820 + 200 * i}][960,{875 + 200 * i}]" />'
                         for i, nome in enumerate(nomes))
    return TELA_FINAL.replace("PRODUTOS", produtos)


@pytest.mark.parametrize("anexados, confere", [
    ((VESTIDO,), True),
    (("Vestido Infantil Estampado Gatinho Para Meni",), True),
    (("Fibra Proteína Cabelo Cacheado Luxo",), False),
    ((VESTIDO, "Fibra Proteína Cabelo Cacheado Luxo"), False),
    ((), False),
])
def test_conferir_tela_final(anexados, confere, monkeypatch, capsys):
    _autorais()
    _produto_do_link(monkeypatch, VESTIDO)
    avisos = _avisos(monkeypatch)
    assert ps.explorar("conferir", Aparelho(tela=_tela_final(*anexados))) is confere
    assert len(avisos) == (0 if confere else 1)
    saida = capsys.readouterr().out
    assert ("tela final confere" in saida) is confere and "Vestido" not in saida and "Fibra" not in saida


def test_tela_final_espera_a_fileira_dos_produtos_aparecer(monkeypatch):
    # No Motorola (30/10, 07:10), o rascunho aprovado com 3 produtos abriu sem o painel deles na
    # tela final, e a conferência parou o post. Sem produto na primeira leitura, ela relê a tela.
    _autorais()
    _produto_do_link(monkeypatch, VESTIDO)
    _avisos(monkeypatch)
    esperas = []
    monkeypatch.setattr(ps.time, "sleep", esperas.append)

    class Lenta(Aparelho):
        def __init__(self, vazias):
            super().__init__(tela=_tela_final())
            self.vazias = vazias

        def dump_hierarchy(self):
            if self.vazias:
                self.vazias -= 1
                return _tela_final()
            return _tela_final(VESTIDO)

    assert ps.conferir_tela_final(Lenta(vazias=2), {"produtos": [VESTIDO]})[0] and esperas == [3, 3]
    # Sem produto depois da espera: não confere, como antes.
    esperas.clear()
    ok, motivo = ps.conferir_tela_final(Lenta(vazias=99), {"produtos": [VESTIDO]})
    assert not ok and "0 produto(s) anexado(s)" in motivo
    assert sum(esperas) == ps.ESPERA_DA_FILEIRA


def test_tela_final_que_nao_confere_deixa_no_registro_so_numeros(monkeypatch):
    # 24/10, 09:19: a tela final não conferiu e não deu para saber por quê. O registro
    # diz quantos anexados e o quanto o mais parecido lembra o nome (o nome não vai).
    import registro_processos as rp
    _autorais()
    _produto_do_link(monkeypatch, VESTIDO)
    _avisos(monkeypatch)
    assert not ps.explorar("conferir", Aparelho(tela=_tela_final("Vestido Infantil Estampado Rosa")))
    assert not ps.explorar("conferir", Aparelho(tela=_tela_final()))
    linhas = [l[3] for l in rp.contagem("2000-01-01 00:00:00") if l[1] == "conferir a tela final"]
    assert sorted(linhas) == ["0 anexado(s) na tela; 1 do vídeo; a linha dos produtos sem produto",
                              "1 anexado(s) na tela; 1 do vídeo; o mais parecido com cada um: 42% das palavras"]
    assert not any("Vestido" in l for l in linhas)


def test_tela_final_sem_produto_diz_se_a_linha_nem_apareceu_ou_ficou_vazia(monkeypatch):
    # 30/10: às 07:10 o rascunho reaberto para postar mostrou a tela final sem a linha dos
    # produtos (o celular lento; os 3 produtos estavam salvos), e às 06:17 a linha ficou vazia
    # depois do Feito. O registro dizia "0 anexado(s)" nos dois: agora diz qual foi.
    import registro_processos as rp
    _autorais()
    _produto_do_link(monkeypatch, VESTIDO)
    _avisos(monkeypatch)
    monkeypatch.setattr(ps.time, "sleep", lambda s: None)
    vazia = TELA_FINAL.replace("PRODUTOS", '<node text="Toque para adicionar produtos" '
                                           'resource-id="com.shopee.br:id/tv_add_product_tip" bounds="[540,717][974,760]" />')
    sem_a_linha = TELA_FINAL.replace("PRODUTOS", "").replace("tv_add_product_title", "tv_allow_reuse")
    for tela in (vazia, sem_a_linha):
        assert not ps.conferir_tela_final(Aparelho(tela=tela), {"produtos": [VESTIDO]})[0]
    linhas = [l[3] for l in rp.contagem("2000-01-01 00:00:00") if l[1] == "conferir a tela final"]
    assert sorted(linhas) == ["0 anexado(s) na tela; 1 do vídeo; a linha dos produtos vazia",
                              "0 anexado(s) na tela; 1 do vídeo; sem a linha dos produtos na tela"]
    assert ps.linha_dos_produtos(_tela_final(VESTIDO)) == "a linha dos produtos com produto"


def test_rascunhos_so_e_tocado_com_o_produto_do_video_na_tela_final(monkeypatch, capsys):
    _autorais()
    _produto_do_link(monkeypatch, VESTIDO)
    _avisos(monkeypatch)
    assert ps.explorar("video", Aparelho(galeria=f"Row: 0 _display_name={ps.NOME_NA_GALERIA}"))
    errada = Aparelho(tela=_tela_final("Fibra Proteína Cabelo Cacheado Luxo"))
    assert not ps.explorar("tocar:@tv_drafts_box", errada)
    assert not ps.explorar("xy:112,2308", errada)
    assert errada.toques == [] and "nada salvo" in capsys.readouterr().out
    certa = Aparelho(tela=_tela_final(VESTIDO))
    assert ps.explorar("tocar:Rascunhos", certa)
    assert certa.toques == [(112, 2307)]


# A linha da chave Permitir a reutilização da tela final, como no Motorola: o nome e a chave desenhada (View), que
# só diz se está ligada pela cor no print (P408 1).
CHAVE_DO_REUSO = (917, 1126, 1038, 1194)
LINHA_DO_REUSO = """
    <node text="Permitir a reutilização do conteúdo" resource-id="com.shopee.br:id/tv_allow_reuse"
          class="android.widget.TextView" bounds="[42,1111][615,1162]" />
    <node text="" resource-id="com.shopee.br.dfpluginshopee16:id/allow_reuse_toggle" class="android.view.View"
          bounds="[917,1126][1038,1194]" />"""


class ComAReutilizacao(Aparelho):
    """A tela final com a Permitir a reutilização, que o app abre ligada; o toque nela a desliga (se muda)."""

    def __init__(self, tela, ligada=True, muda=True):
        super().__init__(tela=tela.replace("  </node>\n</hierarchy>", LINHA_DO_REUSO + "\n  </node>\n</hierarchy>"))
        self.ligada, self.muda = ligada, muda

    def click(self, x, y):
        super().click(x, y)
        x1, y1, x2, y2 = CHAVE_DO_REUSO
        if x1 <= x <= x2 and y1 <= y <= y2 and self.muda:
            self.ligada = not self.ligada

    def screenshot(self, caminho=None):
        if caminho:
            return super().screenshot(caminho)
        from PIL import Image, ImageDraw
        imagem = Image.new("RGB", (1080, 2400), "white")
        ImageDraw.Draw(imagem).rounded_rectangle(CHAVE_DO_REUSO, radius=34,
                                                 fill=(20, 200, 60) if self.ligada else (226, 226, 226))
        return imagem


def test_postar_so_toca_em_postar_com_o_produto_do_video_na_tela_final(monkeypatch, capsys):
    _autorais()
    _produto_do_link(monkeypatch, VESTIDO)
    avisos = _avisos(monkeypatch)
    errada = ComAReutilizacao(_tela_final("Fibra Proteína Cabelo Cacheado Luxo"))
    assert not ps.explorar("postar", errada)
    assert errada.toques == [] and len(avisos) == 1
    # Fora da tela final (sem o btn_post), nem o texto "Postar" de outro botão serve.
    fora = Aparelho()
    assert not ps.explorar("postar", fora)
    assert fora.toques == [] and len(avisos) == 1
    # Com o produto certo, o Postar só vem com a Permitir a reutilização desligada e conferida (P408 1).
    certa = ComAReutilizacao(_tela_final(VESTIDO))
    assert ps.explorar("postar", certa)
    assert certa.toques == [(977, 1160), (630, 2302)] and not certa.ligada
    saida = capsys.readouterr().out
    assert "nada postado" in saida and "Postar tocado" in saida
    assert "Vestido" not in saida and "Fibra" not in saida


def test_postar_so_vai_com_a_reutilizacao_desligada_e_conferida(monkeypatch):
    # Escolha do Rafael (P408 1, 18/12): sem a chave na tela, sem o print ou com ela ligada depois do toque, o Postar
    # não é tocado.
    _autorais()
    _produto_do_link(monkeypatch, VESTIDO)
    _avisos(monkeypatch)
    video = {"produtos": [VESTIDO]}
    ja_desligada = ComAReutilizacao(_tela_final(VESTIDO), ligada=False)
    assert ps.postar(ja_desligada, video) == (True, "Postar tocado, com a tela final conferida")
    assert ja_desligada.toques == [(630, 2302)]
    nao_muda = ComAReutilizacao(_tela_final(VESTIDO), muda=False)
    ok, motivo = ps.postar(nao_muda, video)
    assert not ok and "não ficou desligada" in motivo and nao_muda.toques == [(977, 1160)]
    sem_a_chave = Aparelho(tela=_tela_final(VESTIDO))
    ok, motivo = ps.postar(sem_a_chave, video)
    assert not ok and "não está na tela final" in motivo and sem_a_chave.toques == []
    # As roladas atrás da linha voltam ao alto (3 para baixo e 3 para cima).
    assert sum(1 for comando in sem_a_chave.comandos if comando[0] == "rolar") == 2 * ps.ROLAGENS_DO_ROTULO
    sem_print = Aparelho(tela=ComAReutilizacao(_tela_final(VESTIDO)).tela)
    ok, motivo = ps.postar(sem_print, video)
    assert not ok and "print" in motivo and sem_print.toques == []


def test_print_antes_de_postar_avisa_na_legenda(monkeypatch):
    legendas = []
    monkeypatch.setattr(ps.avisar_rafael, "mandar_foto", lambda caminho, legenda="": legendas.append(legenda) or True)
    assert ps.explorar("print:postar; print", Aparelho())
    assert legendas == [ps.LEGENDA_PRINT_POSTAR, ps.LEGENDA_PRINT]


def _ia(monkeypatch, resposta):
    pedidos = []

    async def analisar(arquivo, prompt):
        pedidos.append((arquivo, prompt))
        return resposta

    monkeypatch.setattr(ps.api_gemini, "analisar_video_gemini", analisar)
    return pedidos


def test_ia_confere_o_produto_do_link_com_o_video(monkeypatch, capsys):
    _autorais()
    _produto_do_link(monkeypatch, VESTIDO)
    avisos = _avisos(monkeypatch)
    pedidos = _ia(monkeypatch, '```json\n{"confere": true, "motivo": "vestido infantil"}\n```')
    assert ps.explorar("ia", Aparelho())
    # Confere duas vezes: a IA já recusou um vídeo que tinha aceitado antes.
    assert len(pedidos) == 2
    assert pedidos[0][0] == os.path.abspath("archive/antigo.mp4") and VESTIDO in pedidos[0][1]
    assert avisos == [] and "a IA confere 2 vezes" in capsys.readouterr().out


def test_ia_que_confirma_e_depois_nega_para(monkeypatch, capsys):
    _autorais()
    _produto_do_link(monkeypatch, VESTIDO)
    avisos = _avisos(monkeypatch)
    respostas = iter(['{"confere": true, "motivo": "vestido"}', '{"confere": false, "motivo": "outro produto"}'])

    async def analisar(arquivo, prompt):
        return next(respostas)

    monkeypatch.setattr(ps.api_gemini, "analisar_video_gemini", analisar)
    assert not ps.explorar("ia", Aparelho())
    assert len(avisos) == 1 and "2ª vez" in capsys.readouterr().out


def test_ia_compara_o_video_com_a_foto_do_anuncio(monkeypatch, capsys):
    # Pedido do Rafael (P13): a foto do anúncio vai junto com o vídeo, e a IA compara o
    # item, não só o tipo (24/10: punição de "produto irrelevante").
    _autorais()
    avisos = _avisos(monkeypatch)

    async def produtos_do_link(link):
        return [{"nome": VESTIDO, "preco": 59.9, "comissao": 10.0, "imagem": "https://cf.shopee.com.br/file/x"}], link

    class Foto:
        def __init__(self, url, timeout=None):
            self.url = url

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self, limite):
            return b"\xff\xd8foto"

    pedidos = []

    async def analisar(arquivo, prompt, imagens=None):
        pedidos.append((prompt, imagens))
        return '{"confere": true, "motivo": "o mesmo vestido da foto"}'

    monkeypatch.setattr(ps.assistente, "produtos_do_link", produtos_do_link)
    monkeypatch.setattr(ps.urllib.request, "urlopen", Foto)
    monkeypatch.setattr(ps.api_gemini, "analisar_video_gemini", analisar)
    assert ps.explorar("ia", Aparelho())
    assert len(pedidos) == 2 and pedidos[0][1] == [(b"\xff\xd8foto", "image/jpeg")]
    assert "foto do anúncio" in pedidos[0][0] and VESTIDO in pedidos[0][0]
    assert "com a foto do anúncio" in capsys.readouterr().out and avisos == []

    # A foto que não baixa: a conferência segue só pelo nome, como antes.
    def falha(url, timeout=None):
        raise OSError("sem rede")

    monkeypatch.setattr(ps.urllib.request, "urlopen", falha)
    pedidos.clear()
    assert ps.explorar("ia", Aparelho())
    assert pedidos[0][1] is None and "foto do anúncio" not in pedidos[0][0]


@pytest.mark.parametrize("resposta, avisa", [
    ('{"confere": false, "motivo": "o vídeo mostra um vestido; o link é de fibra de cabelo"}', True),
    ('{"confere": "talvez"}', True),
    ("não consegui ver o vídeo", False),
    (None, False),
])
def test_ia_sem_confirmacao_para(resposta, avisa, monkeypatch, capsys):
    _autorais()
    _produto_do_link(monkeypatch, VESTIDO)
    avisos = _avisos(monkeypatch)
    _ia(monkeypatch, resposta)
    assert not ps.explorar("ia", Aparelho())
    assert len(avisos) == (1 if avisa else 0)
    saida = capsys.readouterr().out
    # O passo para e mostra o motivo fixo, sem o produto (o recusado fica de lado, sem "parado").
    assert "passo 1: ia → a IA" in saida and "fibra" not in saida and "Vestido" not in saida


@pytest.mark.parametrize("texto, nome, igual", [
    (VESTIDO, VESTIDO, True),
    ("  vestido infantil  estampado gatinho para meninas de 4 a 14 anos ", VESTIDO, True),
    ("Vestido Infantil Estampado...", VESTIDO, True),
    ("Vestido", VESTIDO, False),
    ("Vestido Infantil Liso Para Meninas", VESTIDO, False),
    ("", VESTIDO, False),
])
def test_mesmo_produto(texto, nome, igual):
    assert ps.mesmo_produto(texto, nome) is igual


def test_botao_adicionar_so_dentro_do_bloco_do_produto():
    # Sem o bloco de cada produto, o menor bloco com o nome é a lista inteira: o robô não adivinha.
    tela = TELA_CURTIDAS.replace('class="android.view.ViewGroup" clickable="true" bounds="[0,1060][1080,1330]"',
                                 'class="android.view.ViewGroup" clickable="false" bounds="[0,1060][1080,1330]"')
    assert ps.adicionar_do_produto(TELA_CURTIDAS, VESTIDO)["caixa"] == (850, 1235, 1000, 1280)
    assert ps.adicionar_do_produto(tela, VESTIDO) is None


def test_android_desligado_nem_conecta(monkeypatch, capsys):
    monkeypatch.setattr(ps.av, "android_ligado", lambda: False)
    monkeypatch.setattr(ps, "conectar", lambda: pytest.fail("não devia conectar"))
    assert ps.explorar("tela") is None
    assert "android: desligado" in capsys.readouterr().out


@pytest.mark.parametrize("hora, comeca", [("07:59", False), ("08:00", True), ("21:59", True), ("22:00", False),
                                         ("03:00", False)])
def test_no_celular_so_das_8h_as_22h(hora, comeca, relogio, monkeypatch, capsys):
    relogio(hora)
    aparelho = Aparelho()
    monkeypatch.setattr(ps.celular_robo, "conectado", lambda: True)
    monkeypatch.setattr(ps.av, "tela_aberta", lambda: False)
    monkeypatch.setattr(ps, "conectar", lambda celular: aparelho)
    assert ps.explorar("xy:10,20", celular=True) is (True if comeca else None)
    assert aparelho.toques == ([(10, 20)] if comeca else [])
    assert ("fora do horário das rodadas" in capsys.readouterr().out) is not comeca


def test_o_explorar_no_celular_poe_a_tela_em_pe_antes_dos_passos(relogio, monkeypatch, capsys):
    # P301 2 (26/11/2026): a tela do celular sempre em pé, com a rotação automática desligada de vez. O explorar no
    # celular a põe em pé antes do 1º passo, como a rodada do robô e a noite do curso; o log diz só o estado.
    relogio("10:00")
    aparelho, antes_dos_passos, pausas = Aparelho(), [], []
    monkeypatch.setattr(ps.celular_robo, "conectado", lambda: True)
    monkeypatch.setattr(ps.av, "tela_aberta", lambda: False)
    monkeypatch.setattr(ps, "conectar", lambda celular: aparelho)
    monkeypatch.setattr(ps.time, "sleep", lambda segundos: pausas.append(segundos))
    monkeypatch.setattr(ps.celular_robo, "deixar_a_tela_em_pe",
                        lambda d=None: antes_dos_passos.append(d is aparelho and not aparelho.toques)
                        or ps.celular_robo.POSTA_EM_PE)
    assert ps.explorar("xy:10,20", celular=True) is True
    assert antes_dos_passos == [True] and aparelho.toques == [(10, 20)] and 2 in pausas
    assert "tela: posta em pé" in capsys.readouterr().out
    # A que não fica em pé também vai ao log, e o explorar segue (o Shopee fica em pé sozinho).
    monkeypatch.setattr(ps.celular_robo, "deixar_a_tela_em_pe", lambda d=None: ps.celular_robo.NAO_FICOU_EM_PE)
    assert ps.tela_em_pe(aparelho) == ps.celular_robo.NAO_FICOU_EM_PE
    assert "tela: não ficou em pé" in capsys.readouterr().out


def test_o_explorar_no_celular_esconde_as_notificacoes_e_diz_so_o_estado(monkeypatch, capsys):
    # P344 (30/11/2026): o explorar no celular também deixa as notificações sem descer por cima da tela, como a rodada
    # do robô e a noite do curso; o log diz só o estado, e nada quando elas já estavam escondidas.
    aparelho = Aparelho()
    monkeypatch.setattr(ps.celular_robo, "deixar_a_tela_em_pe", lambda d=None: ps.celular_robo.JA_EM_PE)
    monkeypatch.setattr(ps.celular_robo, "esconder_as_notificacoes",
                        lambda d=None: ps.celular_robo.ESCONDIDAS if d is aparelho else None)
    assert ps.tela_em_pe(aparelho) == ps.celular_robo.JA_EM_PE
    assert "tela: notificações escondidas (por cima da tela, P344)" in capsys.readouterr().out
    monkeypatch.setattr(ps.celular_robo, "esconder_as_notificacoes", lambda d=None: ps.celular_robo.JA_ESCONDIDAS)
    ps.tela_em_pe(aparelho)
    assert "notificações" not in capsys.readouterr().out


class AparelhoDoChrome(Aparelho):
    """O Motorola de madrugada: o abrir:chrome traz o Chrome para a frente, e o volume de mídia responde."""

    def __init__(self, abre_o_chrome=True, volume=6, pausa_funciona=True):
        super().__init__()
        self.na_frente, self.abre_o_chrome, self.volume, self.volumes = "com.shopee.br", abre_o_chrome, volume, [volume]
        self.tocando, self.pausa_funciona = False, pausa_funciona

    def app_start(self, pacote, wait=False):
        super().app_start(pacote, wait)
        if self.abre_o_chrome:
            self.na_frente = pacote

    def app_current(self):
        return {"package": self.na_frente, "activity": "org.chromium.chrome.browser.ChromeTabbedActivity"}

    def shell(self, partes):
        if partes[:3] == ["settings", "get", "system"]:
            # A tela em pé, com a rotação automática desligada (P301 2): o explorar só lê, nada muda.
            return Resposta("0")
        if partes[:3] == ["settings", "get", "global"]:
            # As notificações já sem descer por cima da tela (P344): o explorar só lê, nada muda.
            return Resposta("0")
        if partes[:3] == ["cmd", "media_session", "volume"]:
            if "--set" in partes:
                self.volume = int(partes[-1])
                self.volumes.append(self.volume)
            return Resposta(f"volume is {self.volume} in range [0..15]")
        if partes[:2] == ["dumpsys", "media_session"]:
            estado = 3 if self.tocando else 2
            return Resposta("MEDIA SESSION SERVICE (dumpsys media_session)\n    package=com.android.chrome\n"
                            f"    state=PlaybackState {{state={estado}, position=1000, speed=1.0, updated=1}}\n")
        if partes == ["input", "keyevent", "KEYCODE_MEDIA_PLAY"]:
            self.tocando = True
        if partes == ["input", "keyevent", "KEYCODE_MEDIA_PAUSE"] and self.pausa_funciona:
            self.tocando = False
        return super().shell(partes)


@pytest.fixture
def de_madrugada(relogio, monkeypatch):
    """23:30, fora do Horário do Robô (8h às 22h), com o celular conectado."""
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    relogio("23:30")
    monkeypatch.setattr(ps.celular_robo, "conectado", lambda: True)
    monkeypatch.setattr(ps.av, "tela_aberta", lambda: False)
    # O Menu de acessibilidade já ligado (P333 1), com a leitura da tela que não o desliga: o aparelho de mentira não
    # tem as configurações do Android nem o servidor do uiautomator2.
    monkeypatch.setattr(ps.celular_robo, "ligar_o_menu", lambda d=None: ps.celular_robo.MENU_JA_LIGADO)
    monkeypatch.setattr(ps.celular_robo, "leitura_sem_desligar_os_servicos", lambda d: False)

    def com(aparelho):
        monkeypatch.setattr(ps, "conectar", lambda celular: aparelho)
        return aparelho
    return com


def test_o_abrir_chrome_do_explorar_poe_o_chrome_deitado_em_pe(de_madrugada, capsys):
    # 26/11/2026: o Chrome pedia a tela deitada mesmo com a rotação em pé (P301 2). O abrir:chrome o endireita como a
    # noite do curso (cursos_robo.chrome_em_pe), e o log diz o que mudou.
    class ChromeDeitado(AparelhoDoChrome):
        @property
        def info(self):
            travado = ps.cursos_robo.TRAVAR_EM_PE in self.comandos
            return {"displayRotation": 0 if travado or self.na_frente != ps.cursos_robo.PACOTE_DO_CHROME else 1}
    aparelho = de_madrugada(ChromeDeitado())
    assert ps.explorar("abrir:chrome", celular=True) is True
    assert ps.cursos_robo.TRAVAR_EM_PE in aparelho.comandos
    assert "app aberto (chrome posto em pé)" in capsys.readouterr().out


def test_de_madrugada_o_explorar_mexe_so_no_chrome_do_curso_com_o_celular_mudo(de_madrugada, capsys):
    # P294 1 (22/11/2026): fora do Horário do Robô, só o Chrome do curso, e a Shopee nunca é aberta.
    aparelho = de_madrugada(AparelhoDoChrome())
    assert ps.explorar("abrir:chrome; xy:100,200; voltar", celular=True) is True
    assert aparelho.toques == [(100, 200)] and aparelho.teclas == ["back"]
    assert aparelho.comandos[0] == ["abrir", "com.android.chrome"]
    # Mudo enquanto mexe (sem barulho à noite), e o volume de antes volta no fim.
    assert aparelho.volumes == [6, 0, 6] and ps.cursos_robo.estado_da_noite()["volume_antes"] is None
    assert "madrugada do curso" in capsys.readouterr().out
    # O que não é o Chrome do curso continua recusado, sem tocar em nada.
    for passos in ("xy:10,20", "abrir; xy:10,20", "abrir:flow", "abrir:chrome; fechar", "abrir:chrome; postar",
                   "abrir:chrome; escrever:oi", "abrir:chrome; abrir"):
        aparelho = de_madrugada(AparelhoDoChrome())
        assert ps.explorar(passos, celular=True) is None, passos
        assert aparelho.toques == [] and aparelho.comandos == [] and aparelho.volumes == [6], passos
        assert "fora do horário das rodadas" in capsys.readouterr().out


def test_de_madrugada_o_passo_curso_guarda_o_mapa_sem_mexer_na_tela(de_madrugada):
    # O passo curso (a 1ª aula de cada curso no mapa das aulas) vale no explorar do curso de madrugada e não toca.
    assert ps.recusa_da_madrugada([("abrir", "chrome"), ("curso", "primeira:4"), ("curso", "")]) is None
    assert not ps.mexe_na_tela("curso", "primeira:4")
    # Abrir uma aula (pela barra ou pelo Próximo) mexe no Chrome: de madrugada, só com ele na frente.
    assert ps.mexe_na_tela("curso", "abrir:4") and ps.mexe_na_tela("curso", "proximo")
    assert ps.recusa_da_madrugada([("abrir", "curso"), ("curso", "abrir:4"), ("curso", "proximo")]) is None
    assert ps.separar_passos("curso:primeira:4; curso") == [("curso", "primeira:4"), ("curso", "")]


def test_a_aula_que_ficou_tocando_e_pausada_antes_de_o_volume_voltar(de_madrugada, capsys):
    # O celular fica no quarto do Rafael (pedido dele, 22/11/2026): nada toca alto de madrugada.
    aparelho = de_madrugada(AparelhoDoChrome())
    assert ps.explorar("abrir:chrome; midia:tocar", celular=True) is True
    assert not aparelho.tocando and aparelho.volumes == [6, 0, 6]
    assert "com nada tocando" in capsys.readouterr().out
    # A aula que não pausa deixa o celular mudo, e o volume de antes volta na próxima rodada do robô.
    aparelho = de_madrugada(AparelhoDoChrome(pausa_funciona=False))
    assert ps.explorar("abrir:chrome; midia:tocar", celular=True) is True
    assert aparelho.tocando and aparelho.volumes == [6, 0, 0]
    assert "ficou mudo" in capsys.readouterr().out and ps.cursos_robo.estado_da_noite()["volume_antes"] == 6


@pytest.fixture
def de_dia(relogio, monkeypatch):
    """10:00, no Horário do Robô (8h às 22h), com o celular conectado."""
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    relogio("10:00")
    monkeypatch.setattr(ps.celular_robo, "conectado", lambda: True)
    monkeypatch.setattr(ps.av, "tela_aberta", lambda: False)
    # O Menu de acessibilidade já ligado (P333 1), com a leitura da tela que não o desliga: o aparelho de mentira não
    # tem as configurações do Android nem o servidor do uiautomator2.
    monkeypatch.setattr(ps.celular_robo, "ligar_o_menu", lambda d=None: ps.celular_robo.MENU_JA_LIGADO)
    monkeypatch.setattr(ps.celular_robo, "leitura_sem_desligar_os_servicos", lambda d: False)

    def com(aparelho):
        monkeypatch.setattr(ps, "conectar", lambda celular: aparelho)
        return aparelho
    return com


def test_de_dia_o_passo_que_toca_uma_aula_deixa_o_celular_mudo(de_dia, capsys):
    # O celular fica no quarto do Rafael (pedido dele, 22/11/2026): também de dia, o passo que abre ou toca uma aula
    # (o teste da abertura das aulas, 23/11) deixa o celular mudo, e o volume de antes volta no fim, com nada tocando.
    aparelho = de_dia(AparelhoDoChrome())
    assert ps.explorar("abrir:chrome; midia:tocar", celular=True) is True
    assert not aparelho.tocando and aparelho.volumes == [6, 0, 6]
    assert "aula do curso, com o celular mudo" in capsys.readouterr().out
    # Sem passo de aula, o volume fica como está.
    aparelho = de_dia(AparelhoDoChrome())
    assert ps.explorar("abrir:chrome; xy:100,200", celular=True) is True
    assert aparelho.volumes == [6] and aparelho.toques == [(100, 200)]


def test_de_madrugada_sem_o_chrome_na_frente_nada_mais_e_tocado(de_madrugada, capsys):
    aparelho = de_madrugada(AparelhoDoChrome(abre_o_chrome=False))
    assert ps.explorar("abrir:chrome; xy:100,200; midia:tocar; voltar", celular=True) is False
    assert aparelho.toques == [] and aparelho.teclas == [] and aparelho.volumes == [6, 0, 6]
    assert "o Chrome não está na frente" in capsys.readouterr().out


def test_o_celular_que_nao_fica_mudo_nao_e_tocado_de_madrugada(de_madrugada, monkeypatch, capsys):
    aparelho = de_madrugada(AparelhoDoChrome())
    monkeypatch.setattr(ps.cursos_robo, "volume_de_midia", lambda d: None)
    assert ps.explorar("abrir:chrome; xy:100,200", celular=True) is False
    assert aparelho.toques == [] and aparelho.comandos == []
    assert "não ficou mudo" in capsys.readouterr().out


def test_a_madrugada_do_curso_acaba_as_3h45_e_com_o_curso_terminado(de_madrugada, relogio, monkeypatch, capsys):
    aparelho = de_madrugada(AparelhoDoChrome())
    relogio("03:50")
    assert ps.explorar("abrir:chrome; xy:100,200", celular=True) is None
    assert "fora da madrugada do curso" in capsys.readouterr().out
    # Terminado o curso, tudo volta ao normal (pedido do Rafael, 22/11/2026): de madrugada, nada.
    relogio("23:30")
    monkeypatch.setattr(ps.cursos_robo, "CURSO_EM_ANDAMENTO", False)
    assert ps.explorar("abrir:chrome; xy:100,200", celular=True) is None
    assert aparelho.toques == [] and aparelho.comandos == [] and aparelho.volumes == [6]
    assert "sem curso por gravar" in capsys.readouterr().out


def test_com_o_dia_todo_a_madrugada_do_curso_tambem_vale_para_o_explorar(de_madrugada, relogio, monkeypatch, capsys):
    # P296 1: com o Horário do Robô no Dia Todo, da 0h às 4h o explorar só mexe no Chrome do curso, como fora do
    # Horário do Robô; às 4h, tudo como antes. Terminado o curso, volta o Dia Todo.
    monkeypatch.setattr(ps.cursos_robo, "CURSO_EM_ANDAMENTO", True)
    aparelho = de_madrugada(AparelhoDoChrome())
    ps.db.salvar_config(ps.CHAVE_PAINEL, {"robo_inicio": 0, "robo_fim": 24})
    relogio("01:00")
    assert ps.horario_das_rodadas() == (4, 24) and not ps.no_horario_das_rodadas()
    assert ps.explorar("tela", celular=True) is None
    assert "o 1º passo abre o curso ou o Chrome" in capsys.readouterr().out
    assert aparelho.toques == []
    relogio("04:30")
    assert ps.no_horario_das_rodadas()
    monkeypatch.setattr(ps.cursos_robo, "CURSO_EM_ANDAMENTO", False)
    relogio("01:00")
    assert ps.horario_das_rodadas() == (0, 24) and ps.no_horario_das_rodadas()


def test_so_fica_vermelho_quando_nem_comecou():
    assert ps.codigo_de_saida(True) == 0
    assert ps.codigo_de_saida(False) == 0
    assert ps.codigo_de_saida(None) == 1


@pytest.mark.parametrize("texto, igual", [
    (VESTIDO, True), ("Oficial " + VESTIDO, True), ("1 " + VESTIDO, True), ("￼ " + VESTIDO, True),
    ("Vestido Infantil Liso Para Meninas", False), ("Fibra " + "Proteína Cabelo Cacheado Luxo", False),
    ("Um texto bem comprido antes do nome " + VESTIDO, False),
])
def test_nome_na_pagina_aceita_um_pedaco_curto_antes(texto, igual):
    # Na página do link, o app pôs um pedaço antes do nome (19 e 22/10): o nome tem de valer.
    assert ps.nome_na_pagina(texto, VESTIDO) is igual


def test_curtir_acha_o_nome_com_o_selo_antes(monkeypatch):
    _autorais()
    _produto_do_link(monkeypatch, VESTIDO)
    aparelho = AparelhoDaPagina(curtiu=CURTIDO)
    aparelho.tela = TELA_PAGINA_CURTA.replace(f'text="{VESTIDO}"', f'text="Oficial {VESTIDO}"')
    assert ps.explorar("curtir", aparelho)
    assert aparelho.toques == [(525, 1217), (1028, 1233)]


def test_abrir_abre_a_shopee_o_flow_ou_o_chrome_e_nada_mais():
    class Celular:
        abertos = []

        def app_start(self, pacote, wait=False):
            self.abertos.append(pacote)

    assert ps.fazer_passo(Celular(), "abrir", "") == (True, "app aberto")
    assert ps.fazer_passo(Celular(), "abrir", "Flow") == (True, "app aberto")
    # O Chrome, onde o celular toca as aulas do curso que o robô grava (P288 3).
    assert ps.fazer_passo(Celular(), "abrir", "chrome") == (True, "app aberto")
    assert Celular.abertos == [ps.PACOTE, "com.google.android.apps.labs.whisk", "com.android.chrome"]
    assert ps.fazer_passo(Celular(), "abrir", "com.android.settings")[0] is False
    assert Celular.abertos == [ps.PACOTE, "com.google.android.apps.labs.whisk", "com.android.chrome"]


def test_explorar_abre_o_curso_e_entra_pelo_acesso_guardado(monkeypatch):
    # P288 3: abrir:curso abre o link guardado no Chrome, e entrar:curso faz o login com o que o Rafael mandou.
    chamados = []
    monkeypatch.setattr(ps.cursos_robo, "abrir_o_curso", lambda d: chamados.append("abrir") or (True, "curso aberto"))
    monkeypatch.setattr(ps.cursos_robo, "entrar_no_curso",
                        lambda d, escrever, achar: chamados.append((escrever, achar)) or (True, "login feito"))
    assert ps.separar_passos("abrir:curso; entrar:curso") == [("abrir", "curso"), ("entrar", "curso")]
    assert ps.fazer_passo(object(), "abrir", "curso") == (True, "curso aberto")
    assert ps.fazer_passo(object(), "entrar", "curso") == (True, "login feito")
    assert chamados == ["abrir", (ps.escrever, ps.achar)]
    assert ps.fazer_passo(object(), "entrar", "shopee") == (
        False, "entrar só entra no curso (entrar:curso ou entrar:curso:N)")


def test_explorar_abre_um_curso_da_lista_dos_guardados_e_entra_com_o_login_dele(monkeypatch):
    # Pedido de 13/12/2026, às 16:16: abrir:curso:N abre o curso N da lista dos guardados para depois, e
    # entrar:curso:N entra com o login e a senha dele, para o Claude conhecer os cursos antes da fila.
    chamados = []
    monkeypatch.setattr(ps.cursos_robo, "abrir_o_curso",
                        lambda d, numero=None: chamados.append(("abrir", numero)) or (True, "aberto"))
    monkeypatch.setattr(ps.cursos_robo, "entrar_no_curso",
                        lambda d, escrever, achar, numero=None: chamados.append(("entrar", numero)) or (True, "ok"))
    assert ps.separar_passos("abrir:curso:2; entrar:curso:2") == [("abrir", "curso:2"), ("entrar", "curso:2")]
    assert ps.fazer_passo(object(), "abrir", "curso:2") == (True, "aberto")
    assert ps.fazer_passo(object(), "entrar", "Curso: 2") == (True, "ok")
    assert chamados == [("abrir", 2), ("entrar", 2)]
    # Sem o número, nada é aberto.
    assert ps.fazer_passo(object(), "abrir", "curso:dois") == (
        False, "abrir:curso:N pede o número do curso na lista dos guardados (1, 2...)")
    assert ps.fazer_passo(object(), "entrar", "curso:x") == (
        False, "entrar:curso:N pede o número do curso na lista dos guardados (1, 2...)")
    assert chamados == [("abrir", 2), ("entrar", 2)]


def test_curso_da_lista_conta_como_o_curso_na_madrugada_e_no_menu_de_acessibilidade(monkeypatch):
    # O Chrome 158 só mostra a página à leitura da tela com o Menu de acessibilidade (P333 1): o curso da lista
    # dos guardados liga o menu como o curso que o robô grava.
    assert ps.app_do_abrir("curso:3") == "curso" and ps.app_do_abrir("Chrome") == "chrome" and ps.app_do_abrir("") == ""
    ligados = []
    monkeypatch.setattr(ps.cursos_robo, "menu_do_curso", lambda d: ligados.append("curso") or "ligado")
    monkeypatch.setattr(ps.celular_robo, "desligar_o_menu", lambda d: ligados.append("shopee") or "desligado")
    ps.menu_do_explorar(object(), [("abrir", "curso:1"), ("caso", "tela")])
    ps.menu_do_explorar(object(), [("abrir", ""), ("caso", "tela")])
    assert ligados == ["curso", "shopee"]


def test_campo_de_senha_nunca_vai_ao_log():
    # Nem os pontinhos da senha digitada, que dariam o tamanho dela.
    tela = """<hierarchy>
      <node class="android.widget.EditText" text="••••••••••" password="true" bounds="[40,840][1040,940]" />
      <node class="android.widget.EditText" text="aluno@exemplo.com" password="false" bounds="[40,700][1040,800]" />
    </hierarchy>"""
    linhas = "\n".join(ps.descrever(tela))
    assert "[senha]" in linhas and "•" not in linhas and "aluno" not in linhas


def test_paginas_do_chrome_so_mostram_as_palavras_de_navegacao_no_log():
    # O nome dos módulos e das aulas do curso (P288 3) não vai ao log público, nem as palavras que o
    # log da Shopee mostra (Shopee, Central, Dia); no app da Shopee, elas continuam.
    tela = """<hierarchy>
      <node class="android.widget.TextView" package="com.android.chrome"
            text="Dia 3 | Aula 2 - Shopee: Central da IA" bounds="[0,0][1000,50]" />
      <node class="android.view.View" package="com.android.chrome" content-desc="Sair" clickable="true"
            bounds="[0,60][1000,100]" />
      <node class="android.widget.TextView" package="com.shopee.br" text="Shopee Central" bounds="[0,120][1000,160]" />
    </hierarchy>"""
    linhas = ps.descrever(tela)
    assert linhas[0].endswith('TextView "… # | Aula # - …"')
    assert linhas[1].endswith('View desc="Sair" [toque]')
    assert linhas[2].endswith('TextView "Shopee Central"')


def test_gravar_no_explorar_guarda_quadros_e_fala_para_o_claude_e_o_log_so_tem_numeros(monkeypatch, tmp_path):
    # P288 3: o servidor grava a tela e o som do celular; a fala e os quadros vão cifrados no caso,
    # e o log diz só os números. Preta ou muda, o player não deixa gravar e o passo falha.
    import types
    pasta_do_caso = tmp_path / "caso"
    pasta_do_caso.mkdir()
    gravados, guardados = [], []

    def gravar(alvo, segundos, destino):
        gravados.append((alvo, segundos))
        with open(destino, "wb") as arquivo:
            arquivo.write(b"gravacao")
        return True, "gravado"

    def guardar(d, acao, resultado, motivo, passo=""):
        guardados.append((acao, resultado, motivo, passo))
        return str(pasta_do_caso)

    medidos = {"segundos": 20, "tem_som": True, "som": -18.0, "brilho": 90}
    monkeypatch.setattr(ps.cursos_robo, "gravar", gravar)
    monkeypatch.setattr(ps.cursos_robo, "numeros", lambda arquivo: dict(medidos))
    monkeypatch.setattr(ps.cursos_robo, "para_o_claude", lambda arquivo, pasta: (4, 37))
    monkeypatch.setattr(ps.casos_robo, "guardar", guardar)
    monkeypatch.setattr(ps.cursos_robo, "volume_de_midia", lambda d: (6, 15))
    celular = types.SimpleNamespace(serial="celular:5555")
    assert ps.separar_passos("abrir:chrome; gravar:20") == [("abrir", "chrome"), ("gravar", "20")]
    assert ps.fazer_passo(celular, "gravar", "20") == (
        True, "gravado e guardado para o Claude, casos_robo.yml exportar (20 s, brilho 90, som -18.0 LUFS, "
              "4 folha(s) de quadros, 37 palavra(s) na fala)")
    assert gravados == [("celular:5555", 20)]
    assert guardados == [("explorar", "gravacao", "gravação do explorar", "explorar")]
    # P373 1: a escura com a fala ouvida serve; o preto puro (0) e a escura sem fala, não.
    medidos["brilho"] = 2
    assert ps.fazer_passo(celular, "gravar", "")[0] is True
    assert gravados[-1] == ("celular:5555", ps.cursos_robo.PADRAO_NO_EXPLORAR)
    medidos["brilho"] = 0
    ok, texto = ps.fazer_passo(celular, "gravar", "20")
    assert not ok and texto.startswith("a imagem saiu preta (")
    medidos["brilho"] = 2
    monkeypatch.setattr(ps.cursos_robo, "para_o_claude", lambda arquivo, pasta: (4, None))
    ok, texto = ps.fazer_passo(celular, "gravar", "20")
    assert not ok and texto.startswith("a imagem saiu preta (")
    monkeypatch.setattr(ps.cursos_robo, "para_o_claude", lambda arquivo, pasta: (4, 37))
    # O som baixo com a fala reconhecida serve (o volume do celular é que está baixo); sem fala, é mudo.
    medidos.update(brilho=90, som=-61.5)
    assert ps.fazer_passo(celular, "gravar", "20")[0] is True
    medidos.update(som=None)
    monkeypatch.setattr(ps.cursos_robo, "para_o_claude", lambda arquivo, pasta: (4, None))
    ok, texto = ps.fazer_passo(celular, "gravar", "20")
    assert not ok and texto.startswith("o som saiu mudo (")
    # Fora do limite, sem número ou sem o endereço do celular: nada é gravado.
    for aparelho, argumento in ((celular, "0"), (celular, "999"), (celular, "vinte"),
                                (types.SimpleNamespace(), "20")):
        assert ps.fazer_passo(aparelho, "gravar", argumento)[0] is False
    assert len(gravados) == 6
    # A gravação que não sai para no motivo fixo do gravador.
    monkeypatch.setattr(ps.cursos_robo, "gravar", lambda alvo, segundos, destino: (False, "a gravação não saiu"))
    assert ps.fazer_passo(celular, "gravar", "20") == (False, "a gravação não saiu")


def test_com_o_celular_mudo_o_volume_so_sobe_com_o_gravador_ligado(monkeypatch, tmp_path):
    # 31/12/2026: o tutorial do TikTok toca com o celular mudo, e o volume em 0 daria uma gravação sem som. O volume sobe só depois do
    # gravador, que cala o alto-falante, e volta a 0 antes de ele parar: o quarto do Rafael não ouve nada.
    import types
    feito, volume = [], [0]

    class Gravador:
        def __init__(self, alvo, destino, segundos, abrir=None):
            feito.append(("liga", volume[0], segundos))
            with open(destino, "wb") as arquivo:
                arquivo.write(b"gravacao")

        def rodando(self):
            return True

        def parar(self, espera=30):
            feito.append(("para", volume[0]))
            return True, "gravado"

    def mudar(d, alvo):
        volume[0] = alvo
        return alvo, 15
    monkeypatch.setattr(ps.cursos_robo, "GravacaoEmFundo", Gravador)
    monkeypatch.setattr(ps.cursos_robo, "volume_de_midia", lambda d: (volume[0], 15))
    monkeypatch.setattr(ps.cursos_robo, "mudar_o_volume", mudar)
    monkeypatch.setattr(ps.cursos_robo, "estado_da_noite", lambda: {"volume_antes": 6})
    monkeypatch.setattr(ps.cursos_robo.time, "sleep", lambda s: feito.append(("espera", volume[0], s)))
    monkeypatch.setattr(ps.cursos_robo, "numeros", lambda arquivo: {"segundos": 40, "tem_som": True, "som": -18.0, "brilho": 90})
    monkeypatch.setattr(ps.cursos_robo, "para_o_claude", lambda arquivo, pasta: (4, 37))
    monkeypatch.setattr(ps.casos_robo, "guardar", lambda *a, **k: str(tmp_path))
    ok, _texto = ps.fazer_passo(types.SimpleNamespace(serial="celular:5555"), "gravar", "40")
    assert ok and [linha[:2] for linha in feito] == [("liga", 0), ("espera", 0), ("espera", 8), ("para", 0)]
    assert feito[2][2] == 40 and volume == [0]


def test_todo_passo_que_o_explorar_faz_esta_na_lista_dos_aceitos():
    # 26/12/2026, 20h33: o passo avisos tinha a função, o teste e a documentação, mas não o nome na lista, e o explorar o recusou
    # depois de esperar uma aula acabar.
    import ast
    import inspect
    feitos = set()
    for no in ast.walk(ast.parse(inspect.getsource(ps.fazer_passo))):
        if isinstance(no, ast.Compare) and isinstance(no.left, ast.Name) and no.left.id == "nome":
            for valor in ast.walk(ast.Tuple(elts=no.comparators, ctx=ast.Load())):
                if isinstance(valor, ast.Constant) and isinstance(valor.value, str):
                    feitos.add(valor.value)
    assert {"avisos", "respostas", "tocar", "treino"} <= feitos
    for nome in feitos:
        assert ps.separar_passos(nome) == [(nome, "")]



def test_explorar_le_e_muda_o_volume_e_o_video_do_chrome(monkeypatch):
    # P291 1: no mapeamento do curso, o volume de mídia e o vídeo do Chrome, pelo adb, sem toque na tela.
    chamados = []
    monkeypatch.setattr(ps.cursos_robo, "volume_no_explorar",
                        lambda d, argumento: chamados.append(("volume", argumento)) or (True, "volume"))
    monkeypatch.setattr(ps.cursos_robo, "midia_no_explorar",
                        lambda d, argumento: chamados.append(("midia", argumento)) or (True, "midia"))
    assert ps.separar_passos("volume; volume:8; midia:pausar") == [("volume", ""), ("volume", "8"),
                                                                   ("midia", "pausar")]
    assert ps.fazer_passo(object(), "volume", "8") == (True, "volume")
    assert ps.fazer_passo(object(), "midia", "pausar") == (True, "midia")
    assert chamados == [("volume", "8"), ("midia", "pausar")]


def test_copiado_diz_so_se_e_link_da_shopee_e_o_tamanho():
    class Celular:
        clipboard = "Olha este vídeo: https://sv.shopee.com.br/share-video/abc"
    ok, texto = ps.fazer_passo(Celular(), "copiado", "")
    assert ok and texto == "link da Shopee copiado (40 caracteres, num texto de 57)" and "http" not in texto
    assert ps.link_copiado(Celular()) == "https://sv.shopee.com.br/share-video/abc"
    Celular.clipboard = "outra coisa"
    assert ps.fazer_passo(Celular(), "copiado", "") == (False, "o copiado (11 caracteres) não tem link da Shopee")
    Celular.clipboard = None
    assert ps.fazer_passo(Celular(), "copiado", "") == (False, "nada copiado, ou o Android não deixou ler")


def test_passo_legenda_compara_com_o_titulo_guardado_sem_mostrar_o_texto():
    titulo = "Lustre Escandinavo de 3 Cores ✨ #iluminacao #casamoderna"
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    ps.db.salvar_config(ps.CHAVE_TESTE, {"titulo": titulo})

    class Celular:
        legenda = titulo.replace(" #", "\n#")

        def __call__(self, **seletor):
            return type("Campo", (), {"exists": False})()

        def dump_hierarchy(self):
            return ('<hierarchy><node class="android.widget.EditText" clickable="true" '
                    f'resource-id="com.shopee.br:id/et_caption" text="{self.legenda}" bounds="[40,300][1040,400]"/>'
                    '<node class="android.widget.TextView" clickable="false" resource-id="com.shopee.br:id/tv_content_num" '
                    'text="56/150" bounds="[980,580][1060,620]"/></hierarchy>')

    ok, texto = ps.fazer_passo(Celular(), "legenda", "")
    assert ok and "pela acessibilidade: a legenda é o título" in texto and "contador do app: 56/150" in texto
    assert "pela cópia: a legenda NÃO é o título: 0 caracteres" in texto      # sem a cópia, nada
    Celular.legenda = "Outra coisa"
    ok, texto = ps.fazer_passo(Celular(), "legenda", "")
    assert ok and "NÃO é o título" in texto and "Lustre" not in texto and "Outra" not in texto


class CelularComCopia:
    """O campo da legenda em foco guarda o texto com os emojis; a leitura da tela troca cada um por ".."."""

    def __init__(self, guardado, copia=True):
        self.guardado, self.copia, self.clipboard, self.teclas = guardado, copia, "copiado antigo", []

    def set_clipboard(self, texto, label=None):
        self.clipboard = texto

    def press(self, tecla, meta=None):
        self.teclas.append((tecla, meta))
        if self.copia and (tecla, meta) == (ps.TECLA_C, ps.CTRL):
            self.clipboard = self.guardado
        if (tecla, meta) == (ps.TECLA_V, ps.CTRL):
            self.guardado = self.clipboard

    def __call__(self, **seletor):
        lido = ps.como_o_android_le(self.guardado)
        return type("Campo", (), {"exists": True, "get_text": lambda campo: lido})()

    def dump_hierarchy(self):
        return ('<hierarchy><node class="android.widget.EditText" clickable="true" resource-id='
                f'"com.shopee.br:id/et_caption" text="{ps.como_o_android_le(self.guardado)}" bounds="[40,300][1040,400]"/>'
                '</hierarchy>')


def test_legenda_copiada_traz_os_emojis_que_a_leitura_da_tela_troca_por_ponto():
    titulo = "Luminária 💡 de mesa ✨ #decoracao"
    celular = CelularComCopia(titulo)
    assert ps.legenda_lida(celular) == "Luminária .. de mesa ✨ #decoracao"
    assert not ps.mesma_legenda(ps.legenda_lida(celular), titulo)
    assert ps.legenda_do_campo(celular) == titulo and ps.mesma_legenda(ps.legenda_do_campo(celular), titulo)
    assert celular.teclas[-2:] == [(ps.TECLA_A, ps.CTRL), (ps.TECLA_C, ps.CTRL)]


def test_copia_que_nao_aconteceu_nunca_devolve_o_copiado_antigo():
    celular = CelularComCopia("Luminária 💡 de mesa", copia=False)
    assert ps.legenda_copiada(celular) == ""
    assert ps.legenda_do_campo(celular) == "Luminária .. de mesa"         # cai na leitura da tela


def test_como_o_android_le_troca_so_os_emojis_de_fora_do_plano_basico():
    assert ps.como_o_android_le("Vestido 👗 lindo ✨ ❤️") == "Vestido .. lindo ✨ ❤️"
    assert ps.como_o_android_le(None) == ""


def test_passos_colar_e_legenda_com_texto_comparam_com_o_texto_dado():
    celular = CelularComCopia("")
    assert ps.separar_passos("colar:Teste 💡 ok; legenda:Teste 💡 ok") == [
        ("colar", "Teste 💡 ok"), ("legenda", "Teste 💡 ok")]
    assert ps.fazer_passo(celular, "colar", "Teste 💡 ok") == (True, "colado")
    assert celular.guardado == "Teste 💡 ok"
    assert celular.teclas == [(ps.TECLA_A, ps.CTRL), (ps.TECLA_V, ps.CTRL)]
    ok, texto = ps.fazer_passo(celular, "legenda", "Teste 💡 ok")
    assert ok and texto.startswith("pela cópia: a legenda é o título (10 caracteres na tela, 10 no título)")
    assert ("pela acessibilidade: a legenda NÃO é o título: 11 caracteres na tela, 10 no título; a 1ª diferença "
            "está no caractere 7 (na tela U+002E, no título U+1F4A1)") in texto
    assert texto.endswith("; 1 emoji(s) de fora do plano básico no título")


def test_escrever_poe_o_texto_inteiro_no_campo_em_foco_com_os_emojis():
    # O texto vai inteiro pelo set_text do EditText em foco, com os emojis. Com o teclado aberto, a janela dele também
    # tem um nó em foco (25/11/2026, às 04:22 e às 08:03): o set_text nele toca no meio do teclado e não escreve.
    class Campo:
        exists, texto = True, None

        def set_text(self, texto):
            Campo.texto = texto

    class NoDoTeclado:
        exists = True

        def set_text(self, texto):
            raise AssertionError("escreveu no nó em foco da janela do teclado")

    class Celular:
        teclado = []

        def __call__(self, **seletor):
            return Campo() if seletor == {"focused": True, "className": "android.widget.EditText"} else NoDoTeclado()

        def send_keys(self, texto):
            Celular.teclado.append(texto)

    ps.escrever(Celular(), "Luminária 💡 de mesa ✨ #decoracao")
    assert Campo.texto == "Luminária 💡 de mesa ✨ #decoracao" and Celular.teclado == []


def test_legenda_lida_do_campo_e_nao_do_retrato_que_troca_emoji_por_ponto():
    # Sem a cópia do campo, a leitura vem do campo (get_text) antes do retrato da tela.
    titulo = "Luminária 💡 de mesa ✨ #decoracao"

    class Campo:
        exists = True

        def get_text(self):
            return titulo

    class Celular:
        def __call__(self, **seletor):
            assert seletor == {"resourceId": "com.shopee.br:id/et_caption"}
            return Campo()

        def dump_hierarchy(self):
            raise AssertionError("não deveria ler o retrato")

    assert ps.mesma_legenda(ps.legenda_do_campo(Celular()), titulo)


def test_video_link_de_video_escolhe_o_que_abre_um_video(monkeypatch):
    # Para mapear o Ver Produtos no celular: o vídeo da fonte cujo link abre outro vídeo.
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    os.makedirs("archive", exist_ok=True)
    for nome in ("a.mp4", "b.mp4"):
        open(os.path.join("archive", nome), "wb").close()
    candidatos = [("viral:1", "archive/a.mp4", "https://s.shopee.com.br/produto", ""),
                  ("viral:2", "archive/b.mp4", "https://s.shopee.com.br/video", "")]
    destinos = {"https://s.shopee.com.br/produto": "https://shopee.com.br/product/1/2",
                "https://s.shopee.com.br/video": "https://sv.shopee.com.br/share-video/AAAA"}

    async def converter(link):
        return destinos[link]

    candidatos.append(("viral:3", "archive/b.mp4", "https://s.shopee.com.br/video", ""))
    monkeypatch.setattr(ps.assistente, "_candidatos", lambda fonte: candidatos)
    monkeypatch.setattr(ps, "link_para_converter", converter)
    ps.assistente.registrar("viral:2", "enviado")          # já mandado pelo assistente: fica de fora
    video = ps.video_do_teste(novo=True, de_video=True)
    assert video["id"] == "viral:3" and ps.db.ler_config(ps.CHAVE_TESTE)["id"] == "viral:3"
    # De novo: o de agora fica de fora, e não há outro com link de vídeo.
    assert ps.video_da_fonte(de_video=True) is None
    assert ps.separar_passos("video:link-de-video") == [("video", "link-de-video")]


def test_comprar_com_cupom_do_player_e_proibido():
    # No player de um vídeo (Motorola, 23/10) há "Comprar com cupom": botão de comprar.
    for texto in ("Comprar com cupom", "Compre agora", "COMPRAR", "comprar  agora", "Adicionar ao carrinho"):
        assert ps.eh_alvo_proibido(texto), texto
    for texto in ("Ver Produtos (2)", "Compras", "Compartilhar", "Postar vídeo", "Comprou 2 mil"):
        assert not ps.eh_alvo_proibido(texto), texto
    tela = ('<hierarchy><node class="android.view.ViewGroup" clickable="true" bounds="[400,1820][830,1890]">'
            '<node text="Comprar com cupom" class="android.widget.TextView" bounds="[450,1830][780,1880]"/></node>'
            '</hierarchy>')
    assert ps.proibido_no_ponto(tela, 613, 1855) and not ps.proibido_no_ponto(tela, 522, 1969)


VER_PRODUTOS = """<hierarchy><node class="android.view.ViewGroup" clickable="true" bounds="[0,400][1080,2400]">
  <node text="Ver Produtos (2)" class="android.widget.TextView" bounds="[40,700][300,750]" />
  <node class="android.view.ViewGroup" clickable="true" bounds="[0,1030][1080,1330]">
    <node text="-20%" class="android.widget.TextView" bounds="[200,1050][300,1090]" />
    <node text="Garrafa Térmica Inox 1 Litro Com Alça" class="android.widget.TextView" bounds="[330,1070][1040,1120]" />
    <node text="R$5 de desconto" class="android.widget.TextView" bounds="[330,1140][700,1180]" />
    <node class="android.view.ViewGroup" clickable="true" bounds="[780,1240][1050,1310]">
      <node text="Comprar com cupom" class="android.widget.TextView" bounds="[790,1250][1040,1300]" />
    </node>
  </node>
  <node class="android.view.ViewGroup" clickable="true" bounds="[0,1350][1080,1650]">
    <node text="Copo Térmico 500 ml" class="android.widget.TextView" bounds="[330,1390][1040,1440]" />
    <node class="android.view.ViewGroup" clickable="true" bounds="[780,1560][1050,1630]">
      <node text="Comprar com cupom" class="android.widget.TextView" bounds="[790,1570][1040,1620]" />
    </node>
  </node>
  <node text="Ver Mais (1)" class="android.widget.TextView" clickable="true" bounds="[400,1720][640,1770]" />
  <node text="Você Também Pode Gostar" class="android.widget.TextView" bounds="[300,1870][780,1920]" />
  <node class="android.view.ViewGroup" clickable="true" bounds="[0,1940][1080,2240]">
    <node text="Kit Potes Herméticos De Vidro Para Cozinha" class="android.widget.TextView" bounds="[330,1960][1040,2010]" />
  </node>
</node></hierarchy>"""


def test_ver_produtos_toca_no_nome_dos_vinculados_e_nunca_nas_recomendacoes():
    # Mapeado no Motorola (23/10): a lista do Ver Produtos tem os produtos do criador e,
    # depois de "Ver Mais" e "Você Também Pode Gostar", recomendações que não são do vídeo.
    assert ps.produtos_vinculados(VER_PRODUTOS) == [(685, 1095), (685, 1415)]
    assert all(not ps.proibido_no_ponto(VER_PRODUTOS, x, y) for x, y in ps.produtos_vinculados(VER_PRODUTOS))


def test_ver_mais_e_o_fim_da_lista_do_criador_no_ver_produtos():
    # Gravação do Rafael (01/11): a lista mostra 2 cartões e o "Ver Mais (N)"; o toque abre os
    # outros, e depois do último vem "Esconder", antes do "Você Também Pode Gostar" (P66).
    assert ps.cartoes_vinculados(VER_PRODUTOS) == [("Garrafa Térmica Inox 1 Litro Com Alça", (685, 1095)),
                                                    ("Copo Térmico 500 ml", (685, 1415))]
    assert ps.ver_mais_da_lista(VER_PRODUTOS) == (520, 1745) and ps.quantos_no_ver_mais(VER_PRODUTOS) == 1
    assert ps.fim_da_lista_do_criador(VER_PRODUTOS) and ps.lista_do_criador_na_tela(VER_PRODUTOS)
    aberta = VER_PRODUTOS.replace("Ver Mais (1)", "Esconder").replace("Você Também Pode Gostar", "Outra coisa")
    # O "Esconder" fecha a lista do criador: o cartão de baixo dele não é do vídeo.
    assert [nome for nome, _ in ps.cartoes_vinculados(aberta)] == ["Garrafa Térmica Inox 1 Litro Com Alça",
                                                                    "Copo Térmico 500 ml"]
    assert ps.fim_da_lista_do_criador(aberta) and ps.ver_mais_da_lista(aberta) is None
    assert ps.quantos_no_ver_mais(aberta) == 0
    # Só cartões, sem o título, o Ver Mais nem o fim da lista: nada conhecido da lista na tela.
    solta = aberta.replace("Ver Produtos (2)", "Outro título").replace("Esconder", "Outra")
    assert not ps.lista_do_criador_na_tela(solta) and not ps.fim_da_lista_do_criador(solta)


def test_foto_da_pagina_do_produto_e_so_o_quadro_da_foto():
    # A página do produto no Motorola (02/11/2026): embaixo do quadro da foto vêm as "2 Variações
    # Disponíveis" e o contador da oferta, que não são da foto e iam juntos para a IA e para a
    # miniatura do produto de outra cor. O recorte vai da barra de cima (os botões por cima da foto)
    # até o fim do quadro.
    import io
    from PIL import Image
    pagina = ('<hierarchy>'
              '<node resource-id="sectionProductImages" class="android.view.ViewGroup" bounds="[0,383][1080,1684]"/>'
              '<node resource-id="viewPDPVideoPlayer" class="android.view.ViewGroup" bounds="[0,383][1080,1463]"/>'
              '<node resource-id="imageProduct" class="android.widget.ImageView" bounds="[0,383][1080,1463]"/>'
              '<node resource-id="buttonActionBarRight" class="android.view.ViewGroup" bounds="[597,404][1080,509]"/>'
              '<node text="2 Variações Disponíveis" class="android.widget.TextView" bounds="[32,1484][294,1516]"/>'
              '<node text="TERMINA EM " class="android.widget.TextView" bounds="[613,1703][786,1745]"/>'
              '<node resource-id="labelSoldCount" text="186 Vendido(s)" class="android.widget.TextView" '
              'bounds="[793,1819][991,1856]"/>'
              '<node resource-id="buttonItemLike" class="android.widget.ImageView" bounds="[1007,1816][1049,1858]"/>'
              '</hierarchy>')

    class Celular:
        def screenshot(self):
            # A foto (azul) só entre o fim da barra de cima e o fim do quadro; o resto da página, vermelho.
            imagem = Image.new("RGB", (1080, 2400), "red")
            imagem.paste(Image.new("RGB", (1080, 1463 - 509), "blue"), (0, 509))
            return imagem

    def azul(ponto):
        vermelho, verde, azul_ = ponto
        return azul_ > 200 and vermelho < 60 and verde < 60

    foto = Image.open(io.BytesIO(ps.foto_da_pagina_do_produto(Celular(), pagina)))
    assert foto.size == (1080, 1463 - 509)
    assert azul(foto.getpixel((540, 3))) and azul(foto.getpixel((540, foto.size[1] - 3)))
    # Sem o quadro, como antes: até um pouco acima da linha do preço.
    sem_quadro = pagina.replace("imageProduct", "outro").replace("viewPDPVideoPlayer", "outro")
    foto = Image.open(io.BytesIO(ps.foto_da_pagina_do_produto(Celular(), sem_quadro)))
    assert foto.size == (1080, 1816 - ps.FOLGA_DA_FOTO_DA_PAGINA - 509)


def test_pagina_do_produto_e_video_removido():
    pagina = ('<hierarchy><node text="Copo Térmico 500 ml " resource-id="com.shopee.br:id/labelProductPageProductName" '
              'class="android.widget.TextView" bounds="[40,1850][1040,1900]"/></hierarchy>')
    assert ps.nome_na_pagina_do_produto(pagina) == "Copo Térmico 500 ml"
    assert ps.nome_na_pagina_do_produto(VER_PRODUTOS) == ""
    removido = ('<hierarchy><node text="Este vídeo foi removido pelo criador" class="android.widget.TextView" '
                'bounds="[200,1240][880,1280]"/></hierarchy>')
    assert ps.video_removido(removido) and not ps.video_removido(VER_PRODUTOS)
    # O aviso da Shopee para o vídeo que ainda não foi liberado (Motorola, 02/11/2026).
    em_analise = ('<hierarchy><node text="Vídeo em Análise" class="android.widget.TextView" bounds="[377,1146][704,1199]"/>'
                  '<node text="Video em análise: em breve estará disponível ao público." class="android.widget.TextView" '
                  'bounds="[173,1215][908,1321]"/></hierarchy>')
    assert ps.video_em_analise(em_analise) and not ps.video_removido(em_analise)
    assert not ps.video_em_analise(VER_PRODUTOS) and not ps.video_em_analise(removido)


def test_nome_lido_no_celular_vale_sem_a_api_e_os_produtos_do_video_vao_juntos(monkeypatch):
    async def nao_chamar(link):
        raise AssertionError("o nome já veio do celular")

    monkeypatch.setattr(ps.assistente, "produtos_do_link", nao_chamar)
    assert ps.nome_do_produto({"link": "https://s.shopee.com.br/v", "produto": "Copo"}) == "Copo"
    assert ps.nomes_dos_produtos({"link": "x", "produtos": ["Copo", "Garrafa"]}) == ["Copo", "Garrafa"]


def test_minhas_curtidas_aceita_o_mesmo_pedaco_antes_do_nome_que_a_pagina():
    # 23/10 15:28: o robô curtiu na página (que aceita um selo antes do nome) e não achou o
    # produto em Minhas Curtidas, que exigia o nome igual. Os dois lugares usam a mesma régua.
    tela = TELA_CURTIDAS.replace(f'text="{VESTIDO}"', f'text="Oficial {VESTIDO}"')
    assert ps.adicionar_do_produto(tela, VESTIDO)["caixa"] == (850, 1235, 1000, 1280)
    assert ps.adicionar_do_produto(TELA_CURTIDAS, "Vestido Infantil Liso Para Meninas de Festa") is None


def test_minhas_curtidas_espera_a_lista_carregar(monkeypatch):
    esperas = []
    monkeypatch.setattr(ps.time, "sleep", esperas.append)
    ps.esperar_a_lista(Aparelho(tela=TELA_CURTIDAS))
    assert esperas == []
    ps.esperar_a_lista(Aparelho(tela=TELA_EU))
    assert sum(esperas) == ps.ESPERA_DA_LISTA


def test_nome_nao_achado_deixa_no_registro_o_quanto_o_mais_parecido_lembra(monkeypatch):
    import registro_processos as rp
    avisos = []
    monkeypatch.setattr(ps.avisar_rafael, "mandar_texto", avisos.append)
    monkeypatch.setattr(ps, "rolar", lambda d, para_cima=False: None)
    monkeypatch.setattr(ps.time, "sleep", lambda s: None)

    class Celular:
        def dump_hierarchy(self):
            return TELA_CURTIDAS.replace(f'text="{VESTIDO}"', 'text="Um texto bem comprido antes do nome ' + VESTIDO + '"')

    ok, motivo = ps.adicionar_produto(Celular(), {"produto": VESTIDO})
    assert not ok and "não está na lista" in motivo and VESTIDO in avisos[0]
    linha = [l for l in rp.contagem("2000-01-01 00:00:00")
             if l[1] == "anexar o produto" and l[2] == "nome não achado em Minhas Curtidas"][0]
    assert linha[2] == "nome não achado em Minhas Curtidas"
    assert linha[3] == ("2 na lista; o mais parecido tem 100% e o nome começa depois de 7 palavra(s); "
                        "o 1º da lista tem 0%; 1 rolada(s); a lista acabou")
    assert "Vestido" not in linha[3]
    assert ps.parecido_na_tela(TELA_CURTIDAS, "Panela de Pressão Inox") == (0, -1)


def _nao_achado(monkeypatch, tela, nome):
    """O detalhe que o anexar deixa no registro quando não acha o produto em Minhas Curtidas."""
    import registro_processos as rp
    monkeypatch.setattr(ps.avisar_rafael, "mandar_texto", lambda texto: None)
    monkeypatch.setattr(ps, "rolar", lambda d, para_cima=False: None)
    monkeypatch.setattr(ps.time, "sleep", lambda s: None)

    class Celular:
        def dump_hierarchy(self):
            return tela

    ok, _ = ps.adicionar_produto(Celular(), {"produto": nome})
    assert not ok
    return [l for l in rp.contagem("2000-01-01 00:00:00")
            if l[1] == "anexar o produto" and l[2] == "nome não achado em Minhas Curtidas"][0][3]


def test_nome_nao_achado_diz_onde_o_mais_parecido_difere_e_o_quanto_o_1o_lembra(monkeypatch):
    # 24/10 18:09: o mais parecido tinha 85% das palavras e a lista acabou. Para a próxima
    # vez dizer se era o produto com o nome mostrado de outro jeito (o 1º da lista é o
    # curtido por último) ou outro produto: as posições que faltam e o 1º, só em números.
    tela = TELA_CURTIDAS.replace(f'text="{VESTIDO}"', 'text="Vestido Infantil Liso Gatinho Para Meninas de 4 a 14 Anos"')
    detalhe = _nao_achado(monkeypatch, tela, VESTIDO)
    assert detalhe == ("2 na lista; o mais parecido tem 85% (faltam a 3ª; 1 a mais); o 1º da lista tem 0%; "
                       "1 rolada(s); a lista acabou")
    assert len(detalhe) <= 120 and "Vestido" not in detalhe and "Liso" not in detalhe


def test_detalhe_do_nao_achado_cabe_no_registro_com_muitas_diferencas(monkeypatch):
    tela = TELA_CURTIDAS.replace(f'text="{VESTIDO}"', 'text="Vestido Adulto Liso Grande Para Mulheres Festa Noite Longo"')
    detalhe = _nao_achado(monkeypatch, tela, VESTIDO)
    assert detalhe.startswith("2 na lista; o mais parecido tem ") and "(faltam a 2ª, 3ª, 4ª…;" in detalhe
    assert detalhe.endswith("; a lista acabou") and len(detalhe) <= 120


@pytest.mark.parametrize("texto", [
    "【Oferta】Vestido Infantil Estampado Gatinho Para Meninas de 4 a 14 Anos",
    "Vestido Infantil - Estampado Gatinho Para Meninas de 4 a 14 Anos",
    "Vestido Infantil Estampado Gatinho Para Meninas de 4 a 14 Anos 🔥",
])
def test_sinal_ou_acento_codificado_de_outro_jeito_nao_faz_outro_produto(texto):
    # Um colchete, traço, emoji ou acento de outra codificação a mais não é outro produto: a
    # lista de Adicionar Produto pode mostrar os sinais do nome de outro jeito.
    assert ps.nome_na_pagina(texto, VESTIDO)
    tela = TELA_CURTIDAS.replace(f'text="{VESTIDO}"', f'text="{texto}"')
    assert ps.adicionar_do_produto(tela, VESTIDO)["caixa"] == (850, 1235, 1000, 1280)


def test_acento_de_outra_codificacao_e_o_mesmo_nome():
    import unicodedata
    panela = "Panela de Pressão Inox 4,5 Litros"
    assert ps.mesmo_produto(unicodedata.normalize("NFD", panela), panela)
    assert not ps.mesmo_produto("Panela de Pressao Inox 4,5 Litros", panela)


def test_nomes_da_lista_de_cima_para_baixo_so_os_que_tem_adicionar():
    assert ps.nomes_da_lista(TELA_CURTIDAS) == ["Fibra Proteína Cabelo Cacheado Luxo", VESTIDO]
    assert ps.nomes_da_lista(TELA_EU) == []


# --- O 1º da lista de Minhas Curtidas (escolha do Rafael, P18) ---

PARECIDO = "Vestido Infantil Liso Gatinho Para Meninas de 4 a 14 Anos"   # 85% das palavras do VESTIDO
PANELA = "Panela de Pressão Inox 4,5 Litros Fechamento Externo"
FIBRA = "Fibra Proteína Cabelo Cacheado Luxo"


def _lista(primeiro, segundo):
    return TELA_CURTIDAS.replace(f'text="{FIBRA}"', f'text="{primeiro}"').replace(
        f'text="{VESTIDO}"', f'text="{segundo}"')


class AparelhoComPrint(AparelhoComJanela):
    """A lista, a janela depois do toque e o print da tela (o do uiautomator2 é uma imagem PIL)."""

    def screenshot(self):
        from PIL import Image
        return Image.new("RGB", (1080, 2400), "white")


def _ia_da_foto(monkeypatch, confere):
    chamadas = []

    async def analisar(arquivo, prompt, imagens=None):
        chamadas.append((prompt, imagens))
        return '{"confere": %s, "motivo": "o item da imagem"}' % ("true" if confere else "false")

    monkeypatch.setattr(ps.api_gemini, "analisar_video_gemini", analisar)
    return chamadas


def _anexar_linhas():
    import registro_processos as rp
    return sorted(l[2:4] for l in rp.contagem("2000-01-01 00:00:00") if l[1] == "anexar o produto")


def test_o_1o_da_lista_com_o_nome_parecido_e_anexado_com_o_nome_que_o_app_mostra(monkeypatch):
    # 24/10/2026: o produto curtido estava em 1º, mas com o nome diferente do da API. O 1º vale
    # com 80% das palavras, e a janela e a tela final conferem o nome da lista.
    _avisos(monkeypatch)
    anexados = []
    aparelho = AparelhoComJanela(tela=_lista(PARECIDO, PANELA), nome_na_janela=PARECIDO)
    ok, motivo = ps.adicionar_produto(aparelho, {"produto": VESTIDO}, anexados)
    assert ok and aparelho.toques == [(925, 977)] and anexados == [PARECIDO]
    assert _anexar_linhas() == [("anexado", "no topo, pelo nome")]


def test_o_anexado_diz_os_sinais_do_nome_no_registro(monkeypatch):
    # 07/11 (06:09 e 16:46): os 2 produtos que o app não deixou na tela final depois do Feito tinham
    # dois-pontos no nome. O anexado também diz os sinais do nome (rótulos fixos, nunca o nome), para
    # o checkup comparar com os que não ficaram.
    _avisos(monkeypatch)
    nome = "Kit Creme Facial Hidratante: 2 Unidades D'Ouro"
    aparelho = AparelhoComJanela(tela=_no_topo(nome, PANELA), nome_na_janela=nome)
    ok, _motivo = ps.adicionar_produto(aparelho, {"produto": nome}, [])
    assert ok and _anexar_linhas() == [("anexado", "no topo, pelo nome; o nome com dois-pontos, apóstrofo")]
    assert ps.forma_do_nome(VESTIDO) == "" and ps.forma_do_nome(None) == ""
    assert ps.forma_do_nome("Garrafa 1/2 litro +brinde “nova”") == "; o nome com aspas, barra, sinal de mais"
    assert ps.forma_do_nome("x" * 101) == "; o nome com mais de 100 letras"


def test_o_2o_produto_do_video_procura_entre_os_que_sobraram_no_topo(monkeypatch):
    _avisos(monkeypatch)
    anexados = []
    aparelho = AparelhoComJanela(tela=_lista(FIBRA, PARECIDO), nome_na_janela=PARECIDO)
    assert ps.adicionar_produto(aparelho, {"produto": VESTIDO}, anexados, no_topo=2)[0]
    assert aparelho.toques == [(925, 1257)] and anexados == [PARECIDO]


def test_nome_parecido_fora_do_topo_nao_vale(monkeypatch):
    # Só os curtidos agora (no topo) valem pelo nome parecido; mais embaixo, só o nome igual.
    _avisos(monkeypatch)
    monkeypatch.setattr(ps.time, "sleep", lambda s: None)
    aparelho = AparelhoComJanela(tela=_lista(FIBRA, PARECIDO), nome_na_janela=PARECIDO)
    assert not ps.adicionar_produto(aparelho, {"produto": VESTIDO}, [], no_topo=1)[0]
    assert aparelho.toques == []


def test_ultima_chance_a_ia_confere_a_foto_do_1o_e_ele_e_anexado(monkeypatch):
    avisos = _avisos(monkeypatch)
    monkeypatch.setattr(ps.time, "sleep", lambda s: None)
    chamadas = _ia_da_foto(monkeypatch, confere=True)
    anexados = []
    aparelho = AparelhoComPrint(tela=_lista(FIBRA, PANELA), nome_na_janela=FIBRA)
    ok, motivo = ps.adicionar_produto(aparelho, {"produto": VESTIDO, "arquivo": "video.mp4"}, anexados)
    assert ok and aparelho.toques == [(925, 977)] and anexados == [FIBRA] and avisos == []
    # A IA recebe o recorte do 1º, em PNG, com a régua da mesma cor, VEZES_DA_IA vezes.
    assert len(chamadas) == ps.VEZES_DA_IA
    assert all(prompt == ps.PROMPT_ITEM_DA_LISTA and imagens[0][1] == "image/png" and imagens[0][0][:4] == b"\x89PNG"
               for prompt, imagens in chamadas)
    assert ("anexado", "o 1º da lista, pela IA") in _anexar_linhas()
    import registro_processos as rp
    assert ("confere", "o 1º da lista, pela foto") in [l[2:4] for l in rp.contagem("2000-01-01 00:00:00")
                                                      if l[1] == "conferência da IA (produto × vídeo)"]


def test_ultima_chance_recusada_pela_ia_nao_anexa_e_avisa(monkeypatch):
    import robo_shopee_video as robo
    avisos = _avisos(monkeypatch)
    monkeypatch.setattr(ps.time, "sleep", lambda s: None)
    _ia_da_foto(monkeypatch, confere=False)
    aparelho = AparelhoComPrint(tela=_lista(FIBRA, PANELA), nome_na_janela=FIBRA)
    ok, motivo = ps.adicionar_produto(aparelho, {"produto": VESTIDO, "arquivo": "video.mp4"}, [])
    assert not ok and aparelho.toques == []
    assert len(avisos) == 1 and VESTIDO in avisos[0] and "o item da imagem" not in motivo
    assert robo.passo_do_motivo(motivo) == "anexar o produto"
    assert ("não anexado", "nem pelo nome nem pela foto do 1º da lista") in _anexar_linhas()
    # O robô reconhece este motivo pelo começo dele, e o vídeo volta mais tarde (P216 1).
    assert motivo.startswith(ps.MOTIVO_FORA_DE_MINHAS_CURTIDAS)


def test_a_ia_so_confirma_a_mesma_cor_da_foto(monkeypatch):
    # Escolha do Rafael (P19): a Shopee pede o produto exato do vídeo; outra cor não confirma.
    for prompt in (ps.PROMPT_PRODUTO_COM_FOTO, ps.PROMPT_ITEM_DA_LISTA):
        assert "da mesma cor" in prompt and "outra cor" in prompt
    assert "podem ser outra variação" not in ps.PROMPT_PRODUTO_COM_FOTO
    # A IA que faz vídeos troca a peça que muda o uso (a serra mármore de 23/12, com o disco de madeira).
    assert "outra peça que muda o que ele faz" in ps.PROMPT_PRODUTO_COM_FOTO


def test_a_conferencia_com_a_foto_olha_os_detalhes_que_a_ia_muda():
    # A Central de Ajuda do Afiliado (lida em 23/12/2026) diz o que a IA que faz vídeos muda no produto sem ninguém
    # pedir, e que um detalhe pequeno já faz dele "Produto irrelevante": a conferência olha a lista, um por um, e a luz e
    # a câmera, que mudam o jeito de ver o produto, não contam.
    lista = ps.DETALHES_QUE_A_IA_MUDA
    for detalhe in ("o tom da cor", "a estampa", "o lugar do logotipo", "a proporção de cada parte", "alças", "os botões",
                    "os zíperes", "quantas são e onde ficam", "as costuras e o acabamento", "a textura e o material"):
        assert detalhe in lista
    assert "pela luz, pelo ângulo, pelo foco ou pela qualidade da filmagem não conta" in lista
    # O pedido leva o nome do produto pelo format: a lista não tem chave que o quebre.
    assert lista in ps.PROMPT_PRODUTO_COM_FOTO.format(nome="Manta")


def test_anuncio_de_varias_cores_vale_pela_cor_do_video_em_todas_as_conferencias(monkeypatch):
    # Escolha do Rafael (12/11, P209 1): num vídeo de 12/11, a IA deu como outra cor o anúncio que a
    # criadora vinculou, vendido em várias cores com as do vídeo entre elas, e o vídeo foi pulado. A
    # foto com as cores do anúncio juntas vale pela cor do vídeo em todos os pedidos que conferem a
    # cor; o anúncio só de outras cores continua outra cor (P142 1).
    pedidos = []

    async def analisar(arquivo, prompt, imagens=None):
        pedidos.append(" ".join(prompt.split()))
        return '{"confere": true, "outra_cor": false, "iguais": [1], "motivo": "o mesmo produto"}'

    monkeypatch.setattr(ps.api_gemini, "analisar_video_gemini", analisar)
    monkeypatch.setattr(ps, "nome_do_produto", lambda video: "Tapete de banheiro")
    monkeypatch.setattr(ps, "foto_do_produto", lambda video: b"\xff\xd8foto")
    video = {"arquivo": "v.mp4", "link": "x"}
    assert ps.ia_confere_do_criador(video, "Tapete", b"\xff\xd8pagina")[:2] == (True, False)
    assert ps.ia_confere_item(video, b"\x89PNGrecorte")[0]
    assert ps.ia_confere_iguais(video, "Tapete", [("Tapete A", b"\xff\xd8a")], capa=b"\xff\xd8capa")[0] == [0]
    assert ps.ia_confere_produto(video, [], avisar=False)[0]
    assert ps.ia_confere_produto(video, [], avisar=False, capa=b"\xff\xd8capa")[0]
    assert len(pedidos) == 5 * ps.VEZES_DA_IA
    regra = " ".join(ps.VARIAS_CORES_NA_FOTO.split())
    assert all(regra in pedido for pedido in pedidos)
    assert "vale a cor do vídeo" in regra and "é a mesma cor, e não outra cor nem variação" in regra
    assert "se não está, é outra cor" in regra


def test_a_ia_confere_so_pelo_que_o_video_e_o_anuncio_mostram_sem_o_que_sabe_de_lancamentos(monkeypatch):
    # Escolha do Rafael (13/11, P217 1): num vídeo de 13/11, a IA deixou de lado o celular de uma
    # marca conhecida porque o modelo "ainda não foi lançado", e o vídeo mostrava o mesmo modelo
    # do anúncio. O conhecimento dela para numa data: em todo pedido que confere o produto (com
    # e sem a foto, com a capa do post, o item da lista, os produtos a mais e os do criador), ela
    # compara só o que o vídeo e o anúncio mostram; a réplica fica com o Rafael na aprovação.
    pedidos = []

    async def analisar(arquivo, prompt, imagens=None):
        pedidos.append(" ".join(prompt.split()))
        return '{"confere": true, "outra_cor": false, "iguais": [1], "motivo": "o mesmo produto"}'

    monkeypatch.setattr(ps.api_gemini, "analisar_video_gemini", analisar)
    monkeypatch.setattr(ps, "nome_do_produto", lambda video: "Celular modelo novo")
    fotos = iter([b"\xff\xd8foto", b"\xff\xd8foto", None])
    monkeypatch.setattr(ps, "foto_do_produto", lambda video: next(fotos))
    video = {"arquivo": "v.mp4", "link": "x"}
    assert ps.ia_confere_do_criador(video, "Celular", b"\xff\xd8pagina")[:2] == (True, False)
    assert ps.ia_confere_item(video, b"\x89PNGrecorte")[0]
    assert ps.ia_confere_iguais(video, "Celular", [("Celular A", b"\xff\xd8a")], capa=b"\xff\xd8capa")[0] == [0]
    assert ps.ia_confere_produto(video, [], avisar=False)[0]
    assert ps.ia_confere_produto(video, [], avisar=False, capa=b"\xff\xd8capa")[0]
    assert ps.ia_confere_produto(video, [], avisar=False)[0]
    assert len(pedidos) == 6 * ps.VEZES_DA_IA
    assert sum("O link que vai junto com o vídeo leva a este produto" in pedido for pedido in pedidos) == ps.VEZES_DA_IA
    regra = " ".join(ps.SO_O_QUE_SE_VE.split())
    assert all(regra in pedido for pedido in pedidos)
    assert "lançamentos" in regra and "pode estar desatualizado" in regra
    assert "nunca é motivo para dizer que não confere" in regra
    # Em 15/11 a IA deixou de lado outro celular porque o desenho era "um conceito diferente dos modelos
    # tradicionais" da marca, e era o modelo novo do anúncio: o desenho que ela conhece da marca também não conta.
    assert "como é o desenho dos produtos de uma marca" in regra
    assert "um desenho diferente do que você conhece da marca (que pareça um conceito" in regra


# A linha das ordens de Minhas Curtidas, como no Motorola (07/11/2026).
ORDENS = ('<node text="Relevância" class="android.widget.TextView" bounds="[50,528][220,575]" />'
          '<node text="Mais Recente" class="android.widget.TextView" bounds="[300,528][511,576]" />')
RELEVANCIA, MAIS_RECENTE = (135, 551), (405, 552)


def _com_as_ordens(tela):
    return tela.replace('<node text="Minhas Curtidas"', ORDENS + '<node text="Minhas Curtidas"')


def _no_topo(primeiro, segundo):
    """A lista com estes dois produtos, nesta ordem (o _lista não põe o VESTIDO em 1º)."""
    marca = "PRIMEIRO_DA_LISTA"
    return TELA_CURTIDAS.replace(f'text="{FIBRA}"', f'text="{marca}"').replace(
        f'text="{VESTIDO}"', f'text="{segundo}"').replace(f'text="{marca}"', f'text="{primeiro}"')


class ListaQueChegaDepois(Aparelho):
    """
    Minhas Curtidas sem o curtido agora até a lista ser lida de novo `chega_na` vezes (Relevância e
    Mais Recente); depois do toque num Adicionar, a janela de editar o nome.
    """

    def __init__(self, antes, depois, nome_na_janela, chega_na=1):
        super().__init__(tela=antes)
        self.depois, self.chega_na = depois, chega_na
        self.janela = TELA_EDITAR_NOME.replace("NOME_NA_JANELA", nome_na_janela)

    def dump_hierarchy(self):
        if any(toque not in (RELEVANCIA, MAIS_RECENTE) for toque in self.toques):
            return self.janela
        return self.depois if self.toques.count(MAIS_RECENTE) >= self.chega_na else self.tela


def test_curtido_que_demora_a_chegar_a_lista_e_achado_no_topo_lendo_a_lista_de_novo(monkeypatch):
    # 07/11/2026, 13:19: o produto curtido às 13:15 não estava em Minhas Curtidas (o 1º era o curtido
    # antes dele), e estava em Meus favoritos. A lista é lida de novo, depois de cada pausa, trocando
    # a ordem e voltando a Mais Recente, antes de rolar a lista e da última chance pela foto.
    _avisos(monkeypatch)
    esperas = []
    monkeypatch.setattr(ps.time, "sleep", esperas.append)
    anexados = []
    aparelho = ListaQueChegaDepois(_com_as_ordens(_lista(FIBRA, PANELA)), _com_as_ordens(_no_topo(VESTIDO, FIBRA)),
                                   VESTIDO, chega_na=2)
    ok, _ = ps.adicionar_produto(aparelho, {"produto": VESTIDO, "arquivo": "video.mp4"}, anexados)
    assert ok and anexados == [VESTIDO]
    assert aparelho.toques == [RELEVANCIA, MAIS_RECENTE, RELEVANCIA, MAIS_RECENTE, (925, 977)]
    assert ps.ESPERAS_PARA_REABRIR_A_LISTA[0] in esperas and ps.ESPERAS_PARA_REABRIR_A_LISTA[1] in esperas
    assert _anexar_linhas() == [("anexado", "no topo, pelo nome, com a lista lida de novo (2ª vez)"),
                                ("lista lida de novo", "1ª vez, 0 s depois: ainda fora do topo"),
                                ("lista lida de novo", "2ª vez, 30 s depois: o produto no topo")]


def test_curtido_que_nao_chega_segue_para_a_rolagem_e_a_ultima_chance(monkeypatch):
    avisos = _avisos(monkeypatch)
    monkeypatch.setattr(ps.time, "sleep", lambda s: None)
    monkeypatch.setattr(ps, "rolar", lambda d, para_cima=False: None)
    _ia_da_foto(monkeypatch, confere=False)

    class SemOProduto(ListaQueChegaDepois, AparelhoComPrint):
        pass

    lista = _com_as_ordens(_lista(FIBRA, PANELA))
    aparelho = SemOProduto(lista, lista, FIBRA)
    ok, _ = ps.adicionar_produto(aparelho, {"produto": VESTIDO, "arquivo": "video.mp4"}, [])
    vezes = len(ps.ESPERAS_PARA_REABRIR_A_LISTA)
    assert not ok and aparelho.toques == [RELEVANCIA, MAIS_RECENTE] * vezes and len(avisos) == 1
    lidas = [linha for linha in _anexar_linhas() if linha[0] == "lista lida de novo"]
    assert len(lidas) == vezes and all(linha[1].endswith("ainda fora do topo") for linha in lidas)
    assert ("não anexado", "nem pelo nome nem pela foto do 1º da lista") in _anexar_linhas()


# A tela da lista que o app não carregou, como no Motorola em 13/11/2026 às 17:57.
TELA_ERRO_DE_CARREGAMENTO = _com_as_ordens("""<?xml version='1.0' encoding='UTF-8' standalone='yes' ?>
<hierarchy rotation="0">
  <node text="" class="android.widget.FrameLayout" bounds="[0,0][1080,2400]" clickable="false">
    <node text="Adicionar Produto" class="android.widget.TextView" bounds="[400,150][740,200]" />
    <node text="Minhas Curtidas" class="android.view.ViewGroup" clickable="true" bounds="[300,410][510,460]" />
    <node text="Erro de Carregamento" class="android.widget.TextView" bounds="[334,1343][747,1396]" />
    <node text="Por favor, tente novamente mais tarde." class="android.widget.TextView"
          bounds="[223,1412][857,1465]" />
    <node text="" class="android.view.ViewGroup" clickable="true" bounds="[310,1530][770,1620]">
      <node text="Atualizar" class="android.widget.TextView" bounds="[466,1554][615,1596]" />
    </node>
  </node>
</hierarchy>""")
ATUALIZAR = (540, 1575)


class ListaComErroDeCarregamento(AparelhoComPrint):
    """
    Minhas Curtidas que dá o "Erro de Carregamento" depois da `erro_na`ª volta a Mais Recente e só volta
    com `volta_com` toques no Atualizar; depois do toque num Adicionar, a janela de editar o nome.
    """

    def __init__(self, lista, nome_na_janela, erro_na=3, volta_com=1):
        super().__init__(tela=lista, nome_na_janela=nome_na_janela)
        self.erro_na, self.volta_com = erro_na, volta_com

    def dump_hierarchy(self):
        if any(toque not in (RELEVANCIA, MAIS_RECENTE, ATUALIZAR) for toque in self.toques):
            return self.janela
        if self.toques.count(MAIS_RECENTE) >= self.erro_na and self.toques.count(ATUALIZAR) < self.volta_com:
            return TELA_ERRO_DE_CARREGAMENTO
        return self.tela


def test_erro_de_carregamento_na_lista_toca_no_atualizar_e_a_ultima_chance_ve_a_lista(monkeypatch):
    # 13/11/2026, 17:57: na 3ª leitura de novo de Minhas Curtidas, o app deu "Erro de Carregamento", e a
    # última chance (a IA com a foto do 1º da lista) ficou sem produto para conferir. O robô toca no
    # Atualizar do app, a lista volta, e a última chance confere o 1º; o registro diz o que houve.
    _avisos(monkeypatch)
    monkeypatch.setattr(ps.time, "sleep", lambda s: None)
    monkeypatch.setattr(ps, "rolar", lambda d, para_cima=False: None)
    _ia_da_foto(monkeypatch, confere=True)
    anexados = []
    aparelho = ListaComErroDeCarregamento(_com_as_ordens(_lista(FIBRA, PANELA)), FIBRA)
    ok, _ = ps.adicionar_produto(aparelho, {"produto": VESTIDO, "arquivo": "video.mp4"}, anexados)
    assert ok and anexados == [FIBRA]
    assert aparelho.toques.count(ATUALIZAR) == 1
    linhas = _anexar_linhas()
    assert (ps.ERRO_NA_LISTA, "Atualizar tocado 1x: a lista voltou") in linhas
    assert ("anexado", "o 1º da lista, pela IA" + ps.forma_do_nome(FIBRA)) in linhas
    assert not any(d.endswith("com o Erro de Carregamento") for _r, d in linhas)
    # O erro que continua depois dos toques no Atualizar: o vídeo volta mais tarde (P216 1), e o registro diz.
    aparelho = ListaComErroDeCarregamento(_com_as_ordens(_lista(FIBRA, PANELA)), FIBRA, volta_com=99)
    ok, motivo = ps.adicionar_produto(aparelho, {"produto": VESTIDO, "arquivo": "video.mp4"}, [])
    assert not ok and motivo.startswith(ps.MOTIVO_FORA_DE_MINHAS_CURTIDAS)
    assert aparelho.toques.count(ATUALIZAR) == 2 * ps.VEZES_DO_ATUALIZAR
    linhas = _anexar_linhas()
    assert (ps.ERRO_NA_LISTA, f"Atualizar tocado {ps.VEZES_DO_ATUALIZAR}x: continuou com o erro") in linhas
    assert any(r == "lista lida de novo" and d.endswith("com o Erro de Carregamento") for r, d in linhas)
    assert any(r == "nome não achado em Minhas Curtidas" and d.endswith("com o Erro de Carregamento")
               for r, d in linhas)


def test_produto_a_mais_nao_espera_a_lista_de_novo(monkeypatch):
    # O produto a mais (P59) que não está na lista só fica de fora, sem as pausas.
    _avisos(monkeypatch)
    esperas = []
    monkeypatch.setattr(ps.time, "sleep", esperas.append)
    monkeypatch.setattr(ps, "rolar", lambda d, para_cima=False: None)
    lista = _com_as_ordens(_lista(FIBRA, PANELA))
    aparelho = ListaQueChegaDepois(lista, lista, FIBRA)
    ok, _ = ps.adicionar_produto(aparelho, {"produto": VESTIDO}, [], ultima_chance=False, avisar=False)
    assert not ok and aparelho.toques == [] and not any(e in ps.ESPERAS_PARA_REABRIR_A_LISTA[1:] for e in esperas)


def test_com_a_lista_limpa_o_anexar_nao_rola_a_lista(monkeypatch):
    # Escolha do Rafael (P27): com a limpeza anterior dada certo, os curtidos são só os de
    # agora; o produto não é procurado rolando a lista inteira, e o topo continua conferido.
    rolagens = []
    monkeypatch.setattr(ps, "rolar", lambda d, para_cima=False: rolagens.append(para_cima))
    detalhe = None
    import registro_processos as rp
    monkeypatch.setattr(ps.avisar_rafael, "mandar_texto", lambda texto: None)
    monkeypatch.setattr(ps.time, "sleep", lambda s: None)

    class Celular:
        def dump_hierarchy(self):
            return TELA_CURTIDAS

    ok, _ = ps.adicionar_produto(Celular(), {"produto": "Panela de Pressão Inox"}, rolar_a_lista=False)
    detalhe = [l for l in rp.contagem("2000-01-01 00:00:00")
               if l[1] == "anexar o produto" and l[2] == "nome não achado em Minhas Curtidas"][0][3]
    assert not ok and rolagens == [] and detalhe.endswith("0 rolada(s); lista limpa") and len(detalhe) <= 120
    # Sem a lista limpa, rola como sempre.
    ps.adicionar_produto(Celular(), {"produto": "Panela de Pressão Inox"})
    assert False in rolagens



class CoracaoLento(Coracao):
    """A página do produto novo (coração vazio) que troca só na 2ª leitura depois do toque, ou só no 2º toque."""

    def __init__(self, leituras_ate_trocar=0, toques_ate_curtir=1):
        super().__init__()
        self.completa = TELA_PRODUTO
        self.leituras, self.leituras_ate_trocar, self.toques_ate_curtir = 0, leituras_ate_trocar, toques_ate_curtir

    def click(self, x, y):
        self.toques.append((x, y))
        if len(self.toques) >= self.toques_ate_curtir:
            self.leituras = 0
            self.vai_curtir = True

    def dump_hierarchy(self):
        if not self.toques:
            return self.tela
        if getattr(self, "vai_curtir", False):
            self.leituras += 1
            if self.leituras > self.leituras_ate_trocar:
                return CURTIDO
        return TELA_PRODUTO


def test_coracao_que_demora_a_trocar_e_esperado_sem_tocar_de_novo(monkeypatch):
    # 24/10, 18:32: o robô tocou no coração e leu a tela antes de ela mudar.
    monkeypatch.setattr(ps.time, "sleep", lambda s: None)
    aparelho = CoracaoLento(leituras_ate_trocar=2)
    assert ps.curtir_na_pagina(aparelho, TELA_PRODUTO) == (True, "produto curtido")
    assert len(aparelho.toques) == 1


def test_toque_no_coracao_que_nao_pega_ganha_mais_um(monkeypatch):
    import registro_processos as rp
    monkeypatch.setattr(ps.time, "sleep", lambda s: None)
    aparelho = CoracaoLento(toques_ate_curtir=2)
    assert ps.curtir_na_pagina(aparelho, TELA_PRODUTO)[0] and len(aparelho.toques) == 2
    assert ("curtido agora", "no 2º toque") in {(l[2], l[3]) for l in rp.contagem("2000-01-01 00:00:00")
                                                if l[1] == "curtir o produto"}
    # Nem no 2º toque: para, e o registro diz.
    aparelho = CoracaoLento(toques_ate_curtir=9)
    assert ps.curtir_na_pagina(aparelho, TELA_PRODUTO) == (False, "toquei no coração, mas o produto não ficou curtido")
    assert len(aparelho.toques) == 2


# --- Busca pela foto: os cartões dos resultados, nas posições do Motorola (29/10/2026) ---

def _no_da_busca(texto="", ident="", centro=(0, 0), meia=(30, 20), classe="TextView", clicavel=False):
    x, y = centro
    w, h = meia
    ident = f' resource-id="com.shopee.br:id/{ident}"' if ident else ""
    return (f'<node text="{texto}"{ident} class="android.widget.{classe}" clickable="{str(clicavel).lower()}" '
            f'bounds="[{x - w},{y - h}][{x + w},{y + h}]" />')


def _cartao(coluna, y_da_taxa, nome, preco, taxa, extra=False, inteiro=True):
    """Um cartão como no Motorola: o nome uns 243 px acima da taxa, o preço uns 114 e o selo uns 173."""
    x = 276 if coluna == 0 else 799
    nos = [_no_da_busca(nome, centro=(x, y_da_taxa - 243), meia=(220, 35)),
           _no_da_busca(ident="AN_component_Source_Img", centro=(x - 180, y_da_taxa - 260), classe="ImageView"),
           _no_da_busca("R$", centro=(x - 217, y_da_taxa - 106), meia=(14, 14)),
           _no_da_busca(preco, centro=(x - 153, y_da_taxa - 114), meia=(50, 22)),
           _no_da_busca("1mil+ vendas", centro=(x + 3, y_da_taxa - 61), meia=(90, 16))]
    if extra:
        nos.append(_no_da_busca(ident="AN_Labels_Content_Img", centro=(x - 116, y_da_taxa - 173), classe="ImageView"))
    if inteiro:
        nos.append(_no_da_busca(f"Taxa de comissão {taxa}%", centro=(x - 47, y_da_taxa), meia=(180, 18)))
    return "".join(nos)


def _resultados(*partes):
    return ('<hierarchy><node class="android.widget.FrameLayout" bounds="[0,0][1080,2400]">'
            + _no_da_busca("Resultados da busca por imagem", centro=(540, 273), meia=(300, 25))
            + _no_da_busca(ident="AN_component_IcCloseShape_Img", centro=(1018, 274), classe="ImageView",
                           clicavel=True)
            + "".join(partes) + "</node></hierarchy>")


def test_cartoes_da_busca_pela_foto_na_ordem_da_grade():
    xml = _resultados(_cartao(1, 1530, "Óculos de Sol Redondo Proteção UV400 Preto", "39,90", "8,5"),
                      _cartao(0, 1533, "Óculos de Sol Feminino Redondo UV400 Preto", "29,90", "12,0", extra=True),
                      _cartao(0, 2469, "Óculos Escuro Redondo Preto", "1.299,90", "3,5"),
                      _cartao(1, 2465, "Corrente cortada embaixo", "10,00", "5,0", inteiro=False))
    assert ps.cartoes_da_busca(xml) == [
        {"nome": "Óculos de Sol Feminino Redondo UV400 Preto", "selo": False, "preco": 29.9, "comissao": 12.0,
         "extra": True},
        {"nome": "Óculos de Sol Redondo Proteção UV400 Preto", "selo": False, "preco": 39.9, "comissao": 8.5,
         "extra": False},
        {"nome": "Óculos Escuro Redondo Preto", "selo": False, "preco": 1299.9, "comissao": 3.5, "extra": False}]


def test_o_0_do_selo_da_loja_colado_no_nome_sai():
    # Ver Produtos (29/10/2026, caso das 18:04): o selo da loja (Full, Oficial, Indicado) chega
    # como um "0" colado na 1ª palavra ("0Tênis ..."); nenhum anúncio da API tem esse "0".
    assert ps.sem_o_selo_colado("0Tênis Feminino Slip On") == "Tênis Feminino Slip On"
    assert ps.tem_o_selo_colado("0Tênis Feminino") and not ps.tem_o_selo_colado("Tênis Feminino")
    for real in ("3 em 1 Escova Secadora", "10 Pares de Meias", "2x Sabonete Líquido", "0800 Fone", "Tênis 0km"):
        assert ps.sem_o_selo_colado(real) == real and not ps.tem_o_selo_colado(real)
    assert ps.nome_na_pagina("0" + VESTIDO, VESTIDO) and ps.mesmo_produto("0" + VESTIDO, VESTIDO)
    pagina = (f'<hierarchy><node text="0{VESTIDO}" resource-id="com.shopee.br:id/labelProductPageProductName" '
              'class="android.widget.TextView" bounds="[40,1850][1040,1900]" /></hierarchy>')
    assert ps.nome_na_pagina_do_produto(pagina) == VESTIDO
    xml = _resultados(_cartao(0, 1533, "0Óculos de Sol Feminino Redondo UV400 Preto", "29,90", "12,0"))
    assert ps.cartoes_da_busca(xml) == [{"nome": "Óculos de Sol Feminino Redondo UV400 Preto", "selo": True,
                                         "preco": 29.9, "comissao": 12.0, "extra": False}]



def test_o_ver_produtos_acha_os_produtos_com_o_selo_colado_no_nome():
    # Ver Produtos (29/10/2026, casos das 18:17 e 18:29): com o "0" do selo da loja colado, o
    # nome começava com um número e não contava como nome; a lista ficava vazia e o vídeo era
    # pulado ("o Ver Produtos não mostrou os produtos do criador").
    com_selo = VER_PRODUTOS.replace('text="Garrafa Térmica', 'text="0Garrafa Térmica').replace(
        'text="Copo Térmico', 'text="0Copo Térmico')
    assert ps.produtos_vinculados(com_selo) == [(685, 1095), (685, 1415)]
    # Preço, desconto, nota e contagens continuam fora.
    for numero in ("4,8", "0,5 kg", "10 mil vendidos", "0 avaliações", "-20%", "R$5 de desconto"):
        assert not ps._texto_de_nome(numero)
    assert ps._texto_de_nome("0Garrafa Térmica Inox") and ps._texto_de_nome("Garrafa Térmica Inox")

def test_cartoes_da_busca_param_nas_recomendacoes_e_sem_resultados_e_avisado():
    # Sem resultado, o app diz "Nenhum produto encontrado" e mostra "Você também pode gostar":
    # recomendações da Shopee, que não são a busca (Motorola, 29/10/2026).
    xml = _resultados(_no_da_busca("Nenhum produto encontrado", centro=(540, 926), meia=(200, 20)),
                      _no_da_busca("Você também pode gostar", centro=(540, 1279), meia=(200, 20)),
                      _cartao(0, 2220, "Garrafa Térmica Inox 1 Litro", "49,90", "10,0"))
    assert ps.sem_resultados_da_busca(xml) and ps.fim_dos_resultados(xml)
    assert ps.cartoes_da_busca(xml) == []
    resultados = _resultados(_cartao(0, 1533, "Óculos de Sol Feminino Redondo UV400 Preto", "29,90", "12,0"))
    assert not ps.sem_resultados_da_busca(resultados) and not ps.fim_dos_resultados(resultados)


def test_primeira_foto_da_galeria_da_busca_nunca_o_botao_de_tirar_foto():
    xml = ('<hierarchy><node class="android.widget.FrameLayout" bounds="[0,0][1080,2400]">'
           + _no_da_busca("Clique no botão para buscar", centro=(540, 1401), meia=(250, 20))
           + _no_da_busca(centro=(541, 1570), meia=(90, 90), classe="ViewGroup", clicavel=True)
           + _no_da_busca("Pesquisar na galeria", centro=(468, 1842), meia=(200, 22))
           + _no_da_busca(centro=(982, 1842), meia=(60, 22), classe="ViewGroup", clicavel=True)
           + _no_da_busca(centro=(430, 2037), meia=(120, 120), classe="ImageView", clicavel=True)
           + _no_da_busca(centro=(158, 2037), meia=(120, 120), classe="ImageView", clicavel=True)
           + "</node></hierarchy>")
    assert ps.primeira_foto_da_galeria(xml) == (158, 2037)
    assert ps.primeira_foto_da_galeria(xml.replace("Pesquisar na galeria", "Outra tela")) is None


def test_ia_dos_produtos_a_mais_ve_as_fotos_de_uma_vez_e_fica_so_o_confirmado_nas_duas(monkeypatch):
    pedidos, respostas = [], ['{"iguais": [1, 3], "motivo": "a mesma garrafa"}',
                              '{"iguais": ["3", 2], "motivo": "a 3 é igual"}']

    async def analisar(arquivo, prompt, imagens=None):
        pedidos.append((arquivo, prompt, imagens))
        return respostas[len(pedidos) - 1]

    monkeypatch.setattr(ps.api_gemini, "analisar_video_gemini", analisar)
    anuncios = [("Garrafa A", b"\xff\xd8a"), ("Garrafa B", b"\x89PNGb"), ("Garrafa C", b"\xff\xd8c")]
    capa = b"\xff\xd8capa"
    assert ps.ia_confere_iguais({"arquivo": "v.mp4"}, "Garrafa Térmica", anuncios, capa=capa) == ([2], "a 3 é igual")
    arquivo, prompt, imagens = pedidos[0]
    assert arquivo == "v.mp4" and '"Garrafa Térmica"' in prompt and len(pedidos) == 2
    # A capa do anúncio do post vai primeiro, como o produto do post; a foto de cada anúncio pode
    # ser outra (P102).
    assert ps.A_CAPA_PODE_SER_OUTRA in prompt and imagens[0][0] == capa
    assert [(tipo, rotulo) for _foto, tipo, rotulo in imagens] == [
        ("image/jpeg", ps.ROTULO_DA_CAPA), ("image/jpeg", "Anúncio 1: Garrafa A"), ("image/png", "Anúncio 2: Garrafa B"),
        ("image/jpeg", "Anúncio 3: Garrafa C")]
    # Sem confirmado na 1ª vez, a 2ª nem é pedida; sem resposta, nenhum.
    pedidos.clear()
    respostas[:] = ['{"iguais": [], "motivo": "nenhum é igual"}']
    assert ps.ia_confere_iguais({"arquivo": "v.mp4"}, "Garrafa", anuncios, capa=capa) == ([], "nenhum é igual")
    assert len(pedidos) == 1
    pedidos.clear()
    respostas[:] = ["não sei"]
    assert ps.ia_confere_iguais({"arquivo": "v.mp4"}, "Garrafa", anuncios, capa=capa)[0] == []
    assert ps.ia_confere_iguais({"arquivo": "v.mp4"}, "Garrafa", [], capa=capa) == (
        [], "sem o vídeo ou sem anúncio para conferir")
    # Sem a capa do post, nenhum: não há com o que comparar a foto de capa.
    pedidos.clear()
    assert ps.ia_confere_iguais({"arquivo": "v.mp4"}, "Garrafa", anuncios) == ([], "sem a foto de capa do anúncio do post")
    assert pedidos == []


def test_ia_dos_produtos_a_mais_aceita_o_mesmo_produto_com_outra_foto_de_capa(monkeypatch):
    # Escolha do Rafael (30/10, P102): basta ser o mesmo produto; a foto de capa pode ser outra
    # (cada loja usa a sua). A IA não separa mais os de outra capa, e o registro conta só os que
    # ficaram de fora por serem outro produto.
    pedidos, respostas = [], ['{"iguais": [1, 2, 4], "motivo": "o mesmo cubo"}',
                              '{"iguais": [1, 2], "outra_capa": [2], "motivo": "y"}']

    async def analisar(arquivo, prompt, imagens=None):
        pedidos.append(prompt)
        return respostas.pop(0)

    monkeypatch.setattr(ps.api_gemini, "analisar_video_gemini", analisar)
    anuncios = [(f"Cubo {letra}", b"\xff\xd8" + letra.encode()) for letra in "ABCD"]
    recusas = {}
    assert ps.ia_confere_iguais({"arquivo": "v.mp4"}, "Cubo", anuncios, capa=b"\xff\xd8capa",
                                recusas=recusas) == ([0, 1], "y")
    assert recusas == {"outro produto": 2}
    assert "outra_capa" not in pedidos[0] and "mesma foto de capa" not in pedidos[0]
    assert ps.A_CAPA_PODE_SER_OUTRA in pedidos[0]


def test_aviso_da_ia_diz_que_o_video_fica_de_lado_e_nao_que_parou(monkeypatch):
    # Print do Rafael (06/11, 07:42): o Preparar 1 Agora passou ao 2º vídeo e salvou o rascunho, mas
    # o aviso do 1º dizia "Parei aqui", e ele achou que o manual não conseguia preparar.
    avisos = []

    async def analisar(arquivo, prompt, imagens=None):
        return '{"confere": false, "motivo": "outro pingente"}'

    monkeypatch.setattr(ps.api_gemini, "analisar_video_gemini", analisar)
    monkeypatch.setattr(ps, "nome_do_produto", lambda video: "Colar de teste")
    monkeypatch.setattr(ps, "foto_do_produto", lambda video: b"\xff\xd8foto")
    monkeypatch.setattr(ps.avisar_rafael, "mandar_texto", avisos.append)
    ok, motivo = ps.ia_confere_produto({"arquivo": "v.mp4", "link": "x"})
    assert not ok and "parado" not in motivo and motivo.startswith("a IA viu outro produto no vídeo")
    assert len(avisos) == 1 and "Parei aqui" not in avisos[0] and "Este vídeo fica de lado." in avisos[0]


def test_o_que_mudou_em_cada_recusa_vai_ao_registro_so_com_a_palavra_fixa(monkeypatch):
    # 26/12/2026: a conferência recusou mais da metade dos vídeos de um dia, e o checkup não dizia por quê.
    respostas = ['{"confere": false, "motivo": "a bolsa é azul", "mudou": "cor"}', '{"confere": true, "motivo": "igual", "mudou": null}',
                 '{"confere": false, "motivo": "x", "mudou": "a alça da bolsa da marca tal"}']

    async def analisar(_arquivo, prompt, imagens=None):
        assert '"mudou"' in prompt and all(f'"{palavra}"' in prompt for palavra in ps.O_QUE_MUDOU)
        return respostas.pop(0)
    monkeypatch.setattr(ps.api_gemini, "analisar_video_gemini", analisar)
    monkeypatch.setattr(ps, "nome_do_produto", lambda video: "Bolsa")
    monkeypatch.setattr(ps, "foto_do_produto", lambda video: b"\xff\xd8foto")
    anotados = []
    monkeypatch.setattr(ps.registro_processos, "registrar", lambda *dados, **_mais: anotados.append(dados[1:]))
    assert not ps.ia_confere_produto({"arquivo": "v.mp4", "link": "x"}, [], avisar=False)[0]
    assert not ps.ia_confere_produto({"arquivo": "v.mp4", "link": "x"}, [], avisar=False)[0]
    assert anotados == [(ps.PROCESSO_DO_QUE_MUDOU, "cor", "1ª vez"), (ps.PROCESSO_DOS_QUADROS, "sem resposta da IA", "só modelos bons"),
                        (ps.PROCESSO_DO_QUE_MUDOU, "não disse", "2ª vez")]
    import checkup
    assert checkup.classificado("shopee_video", ps.PROCESSO_DO_QUE_MUDOU)


@pytest.mark.parametrize("comparacao, segunda, video_ia, confere, olhadas, registro", [
    # Os quadros mostram uma peça que não é a do anúncio: fica de lado, sem a IA assistir ao vídeo de novo.
    ({"iguais": ["azul"], "diferentes": ["40 ventosas no vídeo e 24 na foto", "a luz"]}, [("40 ventosas no vídeo e 24 na foto", "o número muda")],
     False, False, 1, "outro produto"),
    ({"iguais": ["azul"], "diferentes": ["a mão mexe nos lápis"]}, [], False, True, 1, "nada de outro"),
    ({"iguais": ["azul"], "diferentes": []}, "não é pedida", False, True, 1, "nada de outro"),
    # Sem a resposta dela, na comparação ou na segunda olhada, a 2ª vez é a IA assistindo ao vídeo, como antes de 01/01/2027.
    ({}, "não é pedida", False, True, 2, "sem resposta da IA"),
    ({"iguais": ["azul"], "diferentes": ["a alça"]}, None, False, True, 2, "sem resposta da IA"),
    # O vídeo de IA do dia já foi comparado com a foto no Flow.
    ("não é pedida", "não é pedida", True, True, 2, None)])
def test_a_2a_conferencia_sao_os_quadros_ao_lado_da_foto_do_anuncio(monkeypatch, comparacao, segunda, video_ia, confere, olhadas, registro):
    # 01/01/2027: 7 de 29 vídeos já mandados ao Rafael eram de outro produto, e a IA tinha assistido a cada um duas vezes.
    vistas, avisos = [], []

    def dos_quadros(arquivo, editado):
        assert (arquivo, editado) == ("v.mp4", False)                            # o vídeo da fonte, olhado desde o começo
        return [b"q1", b"q2"]

    async def comparar(quadros, foto, nome):
        assert (quadros, foto, nome) == ([b"q1", b"q2"], b"foto", "Ventosas de silicone") and comparacao != "não é pedida"
        return comparacao

    async def segunda_olhada(quadros, foto, nome, diferentes):
        assert (quadros, foto, diferentes) == ([b"q1", b"q2"], b"foto", comparacao["diferentes"]) and segunda != "não é pedida"
        return segunda

    async def assistir(arquivo, prompt, imagens=None):
        assert ps.api_gemini._melhores.get() is not None                         # os modelos bons das duas chaves antes dos leves
        ps.api_gemini._anotar_quem_respondeu("gemini-3-flash-preview")
        vistas.append(imagens)
        return '{"confere": true, "motivo": "é igual"}'
    monkeypatch.setattr(ps.apelacoes, "quadros_do_video", dos_quadros)
    monkeypatch.setattr(ps.apelacoes, "comparar", comparar)
    monkeypatch.setattr(ps.apelacoes, "segunda_olhada", segunda_olhada)
    monkeypatch.setattr(ps.api_gemini, "analisar_video_gemini", assistir)
    monkeypatch.setattr(ps, "nome_do_produto", lambda video: "Ventosas de silicone")
    monkeypatch.setattr(ps, "foto_do_produto", lambda video: b"foto")
    monkeypatch.setattr(ps.replicas, "suspeita", nao_suspeita)
    monkeypatch.setattr(ps.avisar_rafael, "mandar_texto", avisos.append)
    video, vistos = {"arquivo": "v.mp4", "link": "x", **({"video_ia": True} if video_ia else {})}, []
    ok, motivo = ps.ia_confere_produto(video, vistos)
    assert ok is confere and len(vistas) == olhadas
    if not confere:
        assert motivo == ps.MOTIVO_OUTRO_PRODUTO + " (pelos quadros; aviso no privado)"
        assert vistos[-1] == "pelos quadros: 40 ventosas no vídeo e 24 na foto (o número muda)"
        assert len(avisos) == 1 and "O que a IA viu, pelos quadros: 40 ventosas no vídeo e 24 na foto" in avisos[0]
        assert video["comparacao"] == {"link": "x", **comparacao}
    assert consultar("SELECT resultado, detalhe, ok FROM registro_processos WHERE processo = ?", ps.PROCESSO_DOS_QUADROS) == (
        registro and (registro, "com modelo leve", None))
    import checkup
    assert checkup.classificado("shopee_video", ps.PROCESSO_DOS_QUADROS)


async def nao_suspeita(*_dados):
    return False


def test_outra_capacidade_ou_medida_e_outro_modelo_na_troca_e_nos_produtos_a_mais(monkeypatch):
    # O Rafael recusou (31/10, vídeo das 07:54) um rascunho com uma air fryer de 12 L anexada
    # como a mesma de 17 L do vídeo: a IA passa a comparar a capacidade e as medidas, pelos
    # números do nome e os escritos nas fotos, na troca de loja e nos produtos a mais.
    pedidos = []

    async def analisar(arquivo, prompt, imagens=None):
        pedidos.append(prompt)
        return '{"iguais": [], "confere": false, "motivo": "outra capacidade"}'

    monkeypatch.setattr(ps.api_gemini, "analisar_video_gemini", analisar)
    monkeypatch.setattr(ps, "nome_do_produto", lambda video: "Air Fryer 12L")
    monkeypatch.setattr(ps, "foto_do_produto", lambda video: b"\xff\xd8outra")
    assert ps.ia_confere_iguais({"arquivo": "v.mp4"}, "Air Fryer 17L", [("Air Fryer 12L", b"\xff\xd8a")],
                                capa=b"\xff\xd8capa")[0] == []
    ok, _motivo = ps.ia_confere_produto({"arquivo": "v.mp4", "link": "x"}, [], avisar=False, capa=b"\xff\xd8capa")
    assert not ok and len(pedidos) == 2
    for prompt in pedidos:
        assert ps.OUTRA_MEDIDA in prompt and "12L e 17L são modelos diferentes" in prompt


def test_outro_sabor_fragrancia_ou_kit_e_outro_produto_na_troca_e_nos_produtos_a_mais(monkeypatch):
    # A Política de Relevância de Produto da Shopee Vídeo (vídeo do Rafael de 31/10) dá como
    # irrelevante o chocolate ao leite no lugar do amargo, o perfume floral no lugar do
    # amadeirado da mesma marca e o kit com itens que o vídeo não mostra: a IA compara isso na
    # troca de loja e nos produtos a mais.
    pedidos = []

    async def analisar(arquivo, prompt, imagens=None):
        pedidos.append(prompt)
        return '{"iguais": [], "confere": false, "motivo": "outro sabor"}'

    monkeypatch.setattr(ps.api_gemini, "analisar_video_gemini", analisar)
    monkeypatch.setattr(ps, "nome_do_produto", lambda video: "Chocolate Amargo 70%")
    monkeypatch.setattr(ps, "foto_do_produto", lambda video: b"\xff\xd8outra")
    assert ps.ia_confere_iguais({"arquivo": "v.mp4"}, "Chocolate ao Leite", [("Chocolate Amargo 70%", b"\xff\xd8a")],
                                capa=b"\xff\xd8capa")[0] == []
    ok, _motivo = ps.ia_confere_produto({"arquivo": "v.mp4", "link": "x"}, [], avisar=False, capa=b"\xff\xd8capa")
    assert not ok and len(pedidos) == 2
    for prompt in pedidos:
        assert ps.OUTRA_VERSAO in " ".join(prompt.split())
        assert "chocolate ao leite e amargo" in prompt and "um kit com itens que não aparecem no vídeo" in prompt


def test_marca_painel_e_desenho_diferentes_sao_outro_produto_e_a_ia_descreve_antes_de_decidir(monkeypatch):
    # O Rafael (31/10, depois do vídeo das 07:54): além da capacidade, a air fryer a mais era de
    # outra marca, com muito mais botões e outro desenho, "visivelmente outra". Na troca de loja
    # e nos produtos a mais, a IA compara o que se vê e escreve o produto do vídeo e as
    # diferenças antes da decisão.
    pedidos = []

    async def analisar(arquivo, prompt, imagens=None):
        pedidos.append(prompt)
        return ('{"produto_do_video": "air fryer preta, painel de 2 botões", "diferencas": "1: outra marca, '
                '8 botões", "iguais": [], "confere": false, "motivo": "outra air fryer"}')

    monkeypatch.setattr(ps.api_gemini, "analisar_video_gemini", analisar)
    monkeypatch.setattr(ps, "nome_do_produto", lambda video: "Air Fryer Digital")
    monkeypatch.setattr(ps, "foto_do_produto", lambda video: b"\xff\xd8outra")
    assert ps.ia_confere_iguais({"arquivo": "v.mp4"}, "Air Fryer", [("Air Fryer Digital", b"\xff\xd8a")],
                                capa=b"\xff\xd8capa")[0] == []
    ok, _motivo = ps.ia_confere_produto({"arquivo": "v.mp4", "link": "x"}, [], avisar=False, capa=b"\xff\xd8capa")
    assert not ok and len(pedidos) == 2
    # Na troca, a cor conta como detalhe; nos produtos a mais, a outra cor é variação.
    assert ps.DETALHES_DOS_PRODUTOS_A_MAIS in pedidos[0] and ps.DETALHES_QUE_SE_VEEM in pedidos[1]
    for prompt in pedidos:
        for detalhe in ("a marca ou o logotipo", "quantos botões", "o desenho do corpo", "Basta um desses diferente"):
            assert detalhe in prompt
        json_pedido = prompt[prompt.index("Responda só com um JSON"):]
        decisao = '"iguais"' if '"iguais"' in json_pedido else '"confere"'
        assert json_pedido.index('"produto_do_video"') < json_pedido.index('"diferencas"') < json_pedido.index(decisao)


def test_produtos_a_mais_aceitam_o_mesmo_modelo_em_outra_cor_como_variacao(monkeypatch):
    # Pedido do Rafael (02/11, vídeo das 10:01): o fone da marca em outra cor, que a IA recusou por
    # ser outra cor, devia ter entrado, com a foto dele na miniatura que troca, como no Ver
    # Produtos. A IA devolve o mesmo modelo em outra cor à parte ("outra_cor"); o que ela deu como
    # variação em alguma das vezes fica como variação.
    pedidos, respostas = [], ['{"iguais": [1], "outra_cor": [3], "motivo": "o 3 é branco"}',
                              '{"iguais": [1, 3], "outra_cor": ["x"], "motivo": "o 1 e o 3"}']

    async def analisar(arquivo, prompt, imagens=None):
        pedidos.append(prompt)
        return respostas.pop(0)

    monkeypatch.setattr(ps.api_gemini, "analisar_video_gemini", analisar)
    anuncios = [(f"Fone {letra}", b"\xff\xd8" + letra.encode()) for letra in "ABC"]
    de_outra_cor, recusas = set(), {}
    assert ps.ia_confere_iguais({"arquivo": "v.mp4"}, "Fone", anuncios, capa=b"\xff\xd8capa", recusas=recusas,
                                outra_cor=de_outra_cor) == ([0, 2], "o 1 e o 3")
    assert de_outra_cor == {2} and recusas == {"outro produto": 1}
    prompt = " ".join(pedidos[0].split())
    assert 'é uma variação: ponha o número dele em "outra_cor", e não em "iguais"' in prompt
    assert '"outra_cor": [os números dos anúncios do mesmo produto em outra cor ou estampa]' in prompt
    assert "o mesmo produto em outra cor ou estampa, outra quantidade" not in prompt


def test_nos_produtos_a_mais_a_cor_diferente_e_variacao_e_nao_detalhe_diferente(monkeypatch):
    # Vídeo do Rafael das 21:58 de 02/11: no rascunho de uma garrafa, a IA recusou os 2 produtos a
    # mais, a mesma garrafa em outras cores ("poderia ter colocado a miniatura, essa foto desse
    # link aqui, e aí poderia passar"). O "basta um desses diferente" valia também para as cores e
    # mandava recusar; agora a cor não entra nessa conta, e a foto com as cores do anúncio lado a
    # lado não é um kit. Na troca do produto do post, a cor continua tendo de ser a mesma.
    pedidos = []

    async def analisar(arquivo, prompt, imagens=None):
        pedidos.append(" ".join(prompt.split()))
        return '{"iguais": [], "outra_cor": [1, 2], "confere": true, "motivo": "a mesma garrafa em outras cores"}'

    monkeypatch.setattr(ps.api_gemini, "analisar_video_gemini", analisar)
    de_outra_cor = set()
    assert ps.ia_confere_iguais({"arquivo": "v.mp4"}, "Garrafa", [("Garrafa A", b"\xff\xd8a"), ("Garrafa B", b"\xff\xd8b")],
                                capa=b"\xff\xd8capa", outra_cor=de_outra_cor) == ([0, 1], "a mesma garrafa em outras cores")
    assert de_outra_cor == {0, 1}
    iguais = pedidos[0]
    assert "A cor não entra nessa conta" in iguais and "também a cor da tampa ou de outra peça" in iguais
    assert "não é um kit: quem diz se é kit é o nome do anúncio" in iguais
    assert "e as cores. Basta um desses diferente" not in iguais
    assert "e as cores. Basta um desses diferente" in " ".join(ps.DETALHES_QUE_SE_VEEM.split())


def test_imitacao_com_a_foto_da_marca_nao_e_o_mesmo_produto_na_troca_e_nos_produtos_a_mais(monkeypatch):
    # Rascunho de 02/11 (o vídeo de uns fones de marca): a IA deu como o mesmo item um anúncio a
    # mais com a foto da marca e só o número do modelo no nome ("Pro 2"), e o Rafael recusou o
    # rascunho. Com a marca no produto do vídeo, o nome do anúncio tem de trazer o nome da marca, e
    # o preço vai junto ao nome de cada foto dos produtos a mais (a imitação custa muito menos).
    pedidos = []

    async def analisar(arquivo, prompt, imagens=None):
        pedidos.append((prompt, imagens))
        return '{"iguais": [], "confere": false, "motivo": "imitação com a foto da marca"}'

    monkeypatch.setattr(ps.api_gemini, "analisar_video_gemini", analisar)
    monkeypatch.setattr(ps, "nome_do_produto", lambda video: "Fone Bluetooth Esportivo")
    monkeypatch.setattr(ps, "foto_do_produto", lambda video: b"\xff\xd8outra")
    anuncios = [("Pro 2 Fone Bluetooth Esportivo", b"\xff\xd8a"), ("Fone Marca X Pro 2", b"\xff\xd8b")]
    assert ps.ia_confere_iguais({"arquivo": "v.mp4"}, "Fone Marca X Pro 2", anuncios, capa=b"\xff\xd8capa",
                                precos=[89.9], preco_do_post=1299.9)[0] == []
    ok, _motivo = ps.ia_confere_produto({"arquivo": "v.mp4", "link": "x"}, [], avisar=False, capa=b"\xff\xd8capa")
    assert not ok and len(pedidos) == 2
    for prompt, _imagens in pedidos:
        assert ps.IMITACAO in " ".join(prompt.split())
        assert "o nome dele traz o nome da marca" in prompt and "\"Pro 2\") não basta" in prompt
    # O preço vai junto ao nome de cada foto, quando há (o 2º anúncio veio sem preço).
    assert [rotulo for _foto, _tipo, rotulo in pedidos[0][1]] == [
        ps.ROTULO_DA_CAPA + " (R$ 1.299,90)", "Anúncio 1: Pro 2 Fone Bluetooth Esportivo (R$ 89,90)",
        "Anúncio 2: Fone Marca X Pro 2"]
    assert "do nome e do preço do anúncio" in pedidos[0][0]
    assert ps.em_reais(None) == ps.em_reais(0) == ps.em_reais("x") == "" and ps.em_reais(12) == "R$ 12,00"


def test_troca_de_loja_confere_o_mesmo_produto_mesmo_com_outra_foto_de_capa(monkeypatch):
    # Escolha do Rafael (30/10, P102): o anúncio de outra loja entra no lugar do produto do link
    # sendo o mesmo produto, mesmo com outra foto de capa; a capa do post vai junto como o
    # produto do post.
    import registro_processos as rp
    pedidos, respostas = [], ['{"confere": true, "motivo": "a mesma folha, outra foto"}',
                              '{"confere": true, "motivo": "o mesmo produto"}']

    async def analisar(arquivo, prompt, imagens=None):
        pedidos.append((prompt, imagens))
        return respostas[len(pedidos) - 1]

    monkeypatch.setattr(ps.api_gemini, "analisar_video_gemini", analisar)
    monkeypatch.setattr(ps, "nome_do_produto", lambda video: "Folhas Prontas Depilsam")
    monkeypatch.setattr(ps, "foto_do_produto", lambda video: b"\x89PNGoutra")
    capa, vistos = b"\xff\xd8capa", []
    ok, motivo = ps.ia_confere_produto({"arquivo": "v.mp4", "link": "x"}, vistos, avisar=False, capa=capa)
    assert ok and "capa do post" in motivo and vistos == ["a mesma folha, outra foto", "o mesmo produto"]
    prompt, imagens = pedidos[0]
    assert ps.A_CAPA_PODE_SER_OUTRA in prompt and '"Folhas Prontas Depilsam"' in prompt
    assert "mesma_capa" not in prompt
    assert [(foto, rotulo) for foto, _tipo, rotulo in imagens] == [
        (capa, ps.ROTULO_DA_CAPA), (b"\x89PNGoutra", "Anúncio de outra loja: Folhas Prontas Depilsam")]
    assert ("conferência da IA (produto × vídeo)", "confere", "com a foto do anúncio e a capa do post") in [
        (l[1], l[2], l[3]) for l in rp.contagem("2000-01-01 00:00:00")]
    # Outro produto não confere; nem sem a foto do anúncio de outra loja.
    pedidos.clear()
    respostas[:] = ['{"confere": false, "motivo": "outro modelo"}']
    ok, motivo = ps.ia_confere_produto({"arquivo": "v.mp4", "link": "x"}, [], avisar=False, capa=capa)
    assert not ok and "outro produto" in motivo and len(pedidos) == 1
    monkeypatch.setattr(ps, "foto_do_produto", lambda video: None)
    ok, motivo = ps.ia_confere_produto({"arquivo": "v.mp4", "link": "x"}, [], avisar=False, capa=capa)
    assert not ok and motivo == "sem a foto do anúncio para comparar com a capa do post" and len(pedidos) == 1


def test_video_apagar_tira_o_video_do_teste_da_galeria():
    aparelho = Aparelho()
    assert ps.explorar("video:apagar", aparelho)
    assert ["rm", "-f", f"{ps.GALERIA}/{ps.NOME_NA_GALERIA}"] in aparelho.comandos
    assert aparelho.toques == [] and aparelho.enviados == []


class Fileira(Aparelho):
    """
    A tela final com a fileira de produtos que rola para o lado: cabem o 1º e o começo do 2º
    (Motorola, 29/10). Cada arrasto anda passo produtos (com embalo, mais de um).
    """

    def __init__(self, produtos, passo=1):
        super().__init__()
        self.produtos, self.inicio, self.rolagens, self.passo = list(produtos), 0, [], passo

    def dump_hierarchy(self):
        itens = "".join(
            f'<node text="{nome}" resource-id="com.shopee.br:id/tv_product_title" class="android.widget.TextView" '
            f'bounds="[{130 + 800 * i},820][{700 + 800 * i},875]" />'
            for i, nome in enumerate(self.produtos[self.inicio:self.inicio + 2]))
        return TELA_FINAL.replace("PRODUTOS", '<node class="androidx.recyclerview.widget.RecyclerView" '
                                  'resource-id="com.shopee.br:id/rv_product" bounds="[0,800][1080,1030]">'
                                  + itens + "</node>")

    def swipe(self, x1, y1, x2, y2, duracao=None):
        self.rolagens.append(("fim" if x2 < x1 else "começo", duracao))
        fim = max(len(self.produtos) - 2, 0)
        self.inicio = min(self.inicio + self.passo, fim) if x2 < x1 else max(self.inicio - 1, 0)


GATINHO = [VESTIDO] + [f"Vestido Infantil Estampado Gatinho Loja {loja}"
                       for loja in ("Dois", "Três", "Quatro", "Cinco", "Seis")]
FIBRA = "Fibra Proteína Cabelo Cacheado Luxo"


def test_tela_final_com_mais_produtos_que_a_tela_rola_a_fileira_e_confere_cada_um(monkeypatch):
    # Os produtos a mais (P59): com 4 anexados, a tela mostra só os 2 primeiros; o robô rola a
    # fileira devagar até o fim, confere cada um na ordem do anexar e volta ao começo.
    monkeypatch.setattr(ps.time, "sleep", lambda s: None)
    nomes = GATINHO[:4]
    aparelho = Fileira(nomes)
    ok, motivo = ps.conferir_tela_final(aparelho, {"produtos": nomes})
    assert ok and "os 4 produtos anexados" in motivo
    indo = [duracao for lado, duracao in aparelho.rolagens if lado == "fim"]
    assert aparelho.inicio == 0 and aparelho.rolagens[-1][0] == "começo"
    assert indo and all(duracao == ps.SEGUNDOS_DO_ARRASTO for duracao in indo)
    # Um produto que não é o do vídeo no fim da fileira: não confere, e o aviso vai ao privado.
    avisos = _avisos(monkeypatch)
    errado = Fileira(nomes[:3] + [FIBRA])
    ok, motivo = ps.conferir_tela_final(errado, {"produtos": nomes})
    assert not ok and "4 produto(s) anexado(s)" in motivo and len(avisos) == 1
    # Com 2 produtos, os dois cabem na tela: nada rola.
    dois = Fileira(nomes[:2])
    assert ps.conferir_tela_final(dois, {"produtos": nomes[:2]})[0] and dois.rolagens == []


def test_tela_final_confere_tambem_os_produtos_do_meio_da_fileira(monkeypatch):
    # Com 6 anexados, o 3º e o 4º não aparecem nem no começo nem no fim da fileira: um produto
    # errado ali também não passa.
    monkeypatch.setattr(ps.time, "sleep", lambda s: None)
    avisos = _avisos(monkeypatch)
    assert ps.conferir_tela_final(Fileira(GATINHO), {"produtos": GATINHO})[0]
    meio_errado = Fileira(GATINHO[:2] + [FIBRA] + GATINHO[3:])
    ok, motivo = ps.conferir_tela_final(meio_errado, {"produtos": GATINHO})
    assert not ok and "6 produto(s) anexado(s)" in motivo and len(avisos) == 1


@pytest.mark.parametrize("passo, confere", [(2, True), (3, False)])
def test_tela_final_nao_confere_produto_que_passou_sem_aparecer(passo, confere, monkeypatch):
    # O arrasto com embalo anda mais de um produto: andando 2, todos aparecem em alguma olhada;
    # andando 3, o 3º passa sem aparecer, e a tela final não confere.
    monkeypatch.setattr(ps.time, "sleep", lambda s: None)
    _avisos(monkeypatch)
    assert ps.conferir_tela_final(Fileira(GATINHO, passo=passo), {"produtos": GATINHO})[0] is confere


@pytest.mark.parametrize("vistas, nomes, confere", [
    ([["A", "B"], ["B", "C"], ["C", "D"]], ["A", "B", "C", "D"], True),
    ([["A", "B"], ["C", "D"]], ["A", "B", "C", "D"], True),
    ([["A", "B"], [], ["B", "C"]], ["A", "B", "C"], True),
    ([["A", "B"], ["D", "E"]], ["A", "B", "C", "D", "E"], False),
    ([["B", "A"], ["A", "C"]], ["A", "B", "C"], False),
    ([["A", "B"], ["B", "C"]], ["A", "B", "C", "D"], False),
    ([], ["A"], False),
])
def test_fileira_confere_pelas_olhadas(vistas, nomes, confere):
    nomes_longos = {letra: f"Produto {letra} Modelo {letra}{letra} Cor {letra}" for letra in "ABCDE"}
    longas = [[nomes_longos[letra] for letra in vista] for vista in vistas]
    assert ps._fileira_confere(longas, [nomes_longos[letra] for letra in nomes]) is confere


def test_juntar_vistas_nao_conta_duas_vezes():
    assert ps._juntar_vistas([["A", "B"], ["B", "C"], ["C", "D"], ["C", "D"]]) == ["A", "B", "C", "D"]
    assert ps._juntar_vistas([["A", "B"], ["C"]]) == ["A", "B", "C"]
    assert ps._juntar_vistas([]) == []


class FileiraComX(Fileira):
    """
    A fileira com o cartão de cada produto: o nome e o X (iv_close) no canto de cima, à direita. O
    2º cartão fica cortado na beira da tela, com o X fora dela; rolando, o último chega ao começo.
    O X tira o produto (com pergunta=True, antes abre a janela de confirmar; com tira=False, nada
    muda).
    """

    def __init__(self, produtos, pergunta=False, tira=True):
        super().__init__(produtos)
        self.pergunta, self.tira, self.aberta = pergunta, tira, None

    def dump_hierarchy(self):
        if self.aberta is not None:
            return TELA_FINAL.replace("PRODUTOS", (
                '<node text="Deseja remover este produto?" class="android.widget.TextView" '
                'bounds="[100,1500][980,1560]" />'
                '<node text="Remover" class="android.widget.Button" clickable="true" bounds="[600,1600][900,1680]" />'))
        cartoes = "".join(
            f'<node class="android.view.ViewGroup" bounds="[{100 + 800 * i},805][{780 + 800 * i},1020]">'
            f'<node text="{nome}" resource-id="com.shopee.br:id/tv_product_title" class="android.widget.TextView" '
            f'bounds="[{130 + 800 * i},820][{700 + 800 * i},875]" />'
            f'<node resource-id="com.shopee.br:id/iv_close" class="android.widget.ImageView" clickable="true" '
            f'bounds="[{720 + 800 * i},810][{770 + 800 * i},860]" /></node>'
            for i, nome in enumerate(self.produtos[self.inicio:self.inicio + 2]))
        return TELA_FINAL.replace("PRODUTOS", '<node class="androidx.recyclerview.widget.RecyclerView" '
                                  'resource-id="com.shopee.br:id/rv_product" bounds="[0,800][1080,1030]">'
                                  + cartoes + "</node>")

    def swipe(self, x1, y1, x2, y2, duracao=None):
        self.rolagens.append(("fim" if x2 < x1 else "começo", duracao))
        self.inicio = min(self.inicio + 1, len(self.produtos) - 1) if x2 < x1 else max(self.inicio - 1, 0)

    def click(self, x, y):
        super().click(x, y)
        if self.aberta is not None:
            if 600 <= x <= 900 and 1600 <= y <= 1680:
                self.produtos.pop(self.aberta)
            self.aberta = None
        elif 720 <= x <= 770 and 810 <= y <= 860 and self.tira:
            if self.pergunta:
                self.aberta = self.inicio
            else:
                self.produtos.pop(self.inicio)


def test_tirar_da_fileira_toca_so_no_x_do_cartao_do_produto(monkeypatch):
    # Escolha do Rafael (02/11, P123): na hora de postar, o robô tira os produtos que ele marcou
    # pelo X de cada um. O cartão é achado pelo nome exato; cortado na beira, o X fica fora da
    # tela, e o robô rola a fileira até o X aparecer.
    monkeypatch.setattr(ps.time, "sleep", lambda s: None)
    nomes = GATINHO[:3]
    aparelho = FileiraComX(nomes)
    ok, detalhe = ps.tirar_da_fileira(aparelho, nomes, 1)
    assert ok and detalhe == "o 2º produto saiu da fileira"
    assert aparelho.produtos == [nomes[0], nomes[2]] and aparelho.inicio == 0
    # O 1º e o último também; com a janela de confirmar, o Remover dela.
    aparelho = FileiraComX(nomes, pergunta=True)
    assert ps.tirar_da_fileira(aparelho, nomes, 2) == (True, "o 3º produto saiu da fileira (com a confirmação)")
    assert aparelho.produtos == nomes[:2]
    aparelho = FileiraComX(nomes)
    assert ps.tirar_da_fileira(aparelho, nomes, 0)[0] and aparelho.produtos == nomes[1:]


def test_tirar_da_fileira_para_sem_tocar_quando_nao_da_certeza(monkeypatch):
    monkeypatch.setattr(ps.time, "sleep", lambda s: None)
    nomes = GATINHO[:3]
    # Dois cartões com o mesmo nome: não dá para saber qual X tocar.
    repetidos = [nomes[0], nomes[1], nomes[1]]
    aparelho = FileiraComX(repetidos)
    ok, motivo = ps.tirar_da_fileira(aparelho, repetidos, 2)
    assert not ok and "mesmo nome" in motivo and aparelho.toques == [] and aparelho.produtos == repetidos
    # A fileira que não é a do rascunho: nada tocado.
    aparelho = FileiraComX(nomes[:2] + [FIBRA])
    ok, motivo = ps.tirar_da_fileira(aparelho, nomes, 1)
    assert not ok and motivo == "a fileira não tem os produtos do rascunho, na ordem do anexar" and aparelho.toques == []
    aparelho = FileiraComX(nomes[:2])
    ok, motivo = ps.tirar_da_fileira(aparelho, nomes, 1)
    assert not ok and motivo == "a fileira mostra 2 produto(s), e o rascunho tem 3" and aparelho.toques == []
    # O X que não tira: o robô diz, e não posta (o robo_shopee_video para).
    aparelho = FileiraComX(nomes, tira=False)
    ok, motivo = ps.tirar_da_fileira(aparelho, nomes, 1)
    assert not ok and "a fileira ficou com 3 produto(s), e não com os 2 que ficam" in motivo
    # Sem o X no cartão (a fileira de só nomes): não acha, e não toca em nada.
    aparelho = Fileira(nomes)
    ok, motivo = ps.tirar_da_fileira(aparelho, nomes, 0)
    assert not ok and motivo == "não achei o X do produto na fileira" and aparelho.toques == []


def test_cartoes_da_fileira_pegam_o_x_de_dentro_do_cartao():
    aparelho = FileiraComX(GATINHO[:3])
    [(primeiro, x1), (segundo, x2)] = ps.cartoes_da_fileira(aparelho.dump_hierarchy())
    # O X do 2º cartão está fora da fileira (cortado na beira): não serve.
    assert (primeiro, x1, segundo, x2) == (GATINHO[0], (720, 810, 770, 860), GATINHO[1], None)
    assert ps.cartoes_da_fileira(_tela_final(VESTIDO)) == [] and ps.cartoes_da_fileira("<quebrado") == []


class AparelhoQueArrasta(Aparelho):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.arrastos = []

    def drag(self, x1, y1, x2, y2, segundos):
        self.arrastos.append((x1, y1, x2, y2))

    def __call__(self, **seletor):
        aparelho = self

        class Elemento:
            def gesture(self, *pontos, steps=100):
                aparelho.arrastos.append(("dois dedos", seletor, pontos))
        return Elemento()


def test_arrastar_move_devagar_e_nunca_solta_num_botao_proibido():
    # Para mover o texto na tela da capa (P109). O dedo sai da tela no fim do arrasto: nem o
    # começo nem o fim podem cair no Postar.
    assert ps.separar_passos("arrastar:540,1300,540,1700") == [("arrastar", "540,1300,540,1700")]
    aparelho = AparelhoQueArrasta()
    assert ps.fazer_passo(aparelho, "arrastar", "100,300,150,600") == (True, "arrastado de (100,300) a (150,600)")
    assert aparelho.arrastos == [(100, 300, 150, 600)]
    assert ps.fazer_passo(aparelho, "arrastar", "100,300,300,1230") == (False, ps.RECUSA)
    assert ps.fazer_passo(aparelho, "arrastar", "300,1230,100,300") == (False, ps.RECUSA)
    assert ps.fazer_passo(aparelho, "arrastar", "100,300") == (False, "arrastar pede X1,Y1,X2,Y2")
    assert aparelho.arrastos == [(100, 300, 150, 600)]


def test_caso_guarda_a_tela_para_o_claude_e_nada_no_log(monkeypatch):
    guardados = []

    def guardar(d, acao, resultado, motivo, passo=""):
        guardados.append((acao, resultado, motivo, passo))
        return "pasta"

    monkeypatch.setattr(ps.casos_robo, "guardar", guardar)
    assert ps.separar_passos("caso; caso:capa com texto") == [("caso", ""), ("caso", "capa com texto")]
    assert ps.fazer_passo(Aparelho(), "caso", "capa com texto") == (
        True, "tela guardada para o Claude (casos_robo.yml exportar)")
    assert ps.fazer_passo(Aparelho(), "caso", "") == (True, "tela guardada para o Claude (casos_robo.yml exportar)")
    assert guardados == [("explorar", "tela", "capa com texto", "explorar"),
                         ("explorar", "tela", "tela do explorar", "explorar")]
    monkeypatch.setattr(ps.casos_robo, "guardar", lambda *a, **k: None)
    assert ps.fazer_passo(Aparelho(), "caso", "") == (False, "a tela não foi guardada")


def test_video_editado_vai_para_a_galeria_no_lugar_do_video_do_teste(monkeypatch, tmp_path):
    # O 1º quadro do vídeo vira a capa no Selecionar Capa: o editado começa com a foto do
    # anúncio, como os posts do robô (P109).
    import edicao_video
    original = tmp_path / "original.mp4"
    original.write_bytes(b"video")
    monkeypatch.setattr(ps, "video_do_teste", lambda novo=False, de_video=False: {
        "arquivo": str(original), "link": "https://s.shopee.com.br/produto"})
    monkeypatch.setattr(ps, "anuncio_do_produto", lambda video: {"foto": b"\xff\xd8\xfffoto", "nome": "Produto"})
    editados, na_galeria = [], []

    def editar(video, foto, destino):
        editados.append((video, foto))
        with open(destino, "wb") as arquivo:
            arquivo.write(b"editado")
        return ""

    def por_na_galeria(d, arquivo, nome=ps.NOME_NA_GALERIA):
        with open(arquivo, "rb") as aberto:
            na_galeria.append((aberto.read(), nome))
        return True

    monkeypatch.setattr(edicao_video, "editar", editar)
    monkeypatch.setattr(ps, "por_na_galeria", por_na_galeria)
    assert ps.fazer_passo(Aparelho(), "video", "editado") == (True, "vídeo editado na galeria")
    assert editados == [(str(original), b"\xff\xd8\xfffoto")]
    # O mesmo nome do vídeo do teste: o video:apagar tira também o editado.
    assert na_galeria == [(b"editado", ps.NOME_NA_GALERIA)]
    monkeypatch.setattr(edicao_video, "editar", lambda video, foto, destino: "a foto do anúncio não abre")
    assert ps.fazer_passo(Aparelho(), "video", "editado") == (False, "a edição não saiu: a foto do anúncio não abre")
    monkeypatch.setattr(ps, "anuncio_do_produto", lambda video: {})
    ok, texto = ps.fazer_passo(Aparelho(), "video", "editado")
    assert not ok and texto.startswith("sem a foto do anúncio")
    assert na_galeria == [(b"editado", ps.NOME_NA_GALERIA)]


def test_print_diz_quando_e_a_tela_antes_de_postar(monkeypatch):
    legendas = []
    monkeypatch.setattr(ps, "mandar_print", lambda d, legenda=ps.LEGENDA_PRINT: legendas.append(legenda) or True)
    for argumento in ("", "postar", "outro"):
        assert ps.fazer_passo(Aparelho(), "print", argumento) == (True, "print mandado no privado")
    assert legendas == [ps.LEGENDA_PRINT, ps.LEGENDA_PRINT_POSTAR, ps.LEGENDA_PRINT]


def test_aumentar_afasta_dois_dedos_na_mesma_linha_sem_tocar_em_botao_proibido():
    # Dois dedos no explorar, para aumentar o que está na tela (uma foto, um texto).
    assert ps.separar_passos("aumentar:540,1100,200,600") == [("aumentar", "540,1100,200,600")]
    aparelho = AparelhoQueArrasta()
    assert ps.fazer_passo(aparelho, "aumentar", "300,600,200,400") == (True, "dois dedos de 200 a 400 px em (300,600)")
    assert aparelho.arrastos == [("dois dedos", {"packageName": ps.PACOTE},
                                  ((200, 600), (400, 600), (100, 600), (500, 600)))]
    # O dedo da direita, no fim, sairia em cima do Postar.
    assert ps.fazer_passo(aparelho, "aumentar", "300,1230,100,400") == (False, ps.RECUSA)
    assert ps.fazer_passo(aparelho, "aumentar", "300,600") == (False, "aumentar pede X,Y,DE,ATE")
    assert len(aparelho.arrastos) == 1


def test_pagina_inicial_pelo_link_e_a_pagina_presa_carregando(monkeypatch):
    # Madrugada de 02/11: uma página do app ficou presa carregando (o esqueleto, sem texto) e o
    # voltar não a tirava. O robô abre por cima a página inicial pelo link, e o passo do explorar
    # confere no celular o que o link abre.
    monkeypatch.setattr(ps.time, "sleep", lambda s: None)
    assert ps.separar_passos("abrir; pagina-inicial; tela") == [("abrir", ""), ("pagina-inicial", ""), ("tela", "")]
    aparelho = Aparelho()
    assert ps.fazer_passo(aparelho, "pagina-inicial", "") == (True, "página inicial aberta pelo link")
    assert aparelho.comandos == [["am", "start", "-a", "android.intent.action.VIEW", "-d",
                                  ps.LINK_DA_PAGINA_INICIAL, "-p", ps.PACOTE]]
    # O esqueleto: os nós do app sem texto nem descrição. Uma tela de verdade, com textos, não é.
    vazio = '<node text="" content-desc="" package="com.shopee.br" class="android.view.ViewGroup" bounds="[0,0][9,9]"/>'
    esqueleto = "<hierarchy>" + vazio * ps.NOS_DO_ESQUELETO + "</hierarchy>"
    assert ps.pagina_carregando(esqueleto)
    assert not ps.pagina_carregando("<hierarchy>" + vazio * (ps.NOS_DO_ESQUELETO - 1) + "</hierarchy>")
    assert not ps.pagina_carregando(esqueleto.replace('text=""', 'text="Eu"', 1))
    assert not ps.pagina_carregando(esqueleto.replace('content-desc=""', 'content-desc="Voltar"', 1))
    assert not ps.pagina_carregando(TELA_EU) and not ps.pagina_carregando("")


def _pedido_do_flow(custo):
    """O pedido do Google Flow com as opções do modelo abertas: o Gerar e, com custo, o aviso dos créditos."""
    aviso = (f'<node package="com.google.android.apps.labs.whisk" text="{custo} créditos de IA" '
             'class="android.widget.TextView" bounds="[543,1845][814,1908]"/>') if custo is not None else ""
    return ('<hierarchy><node package="com.google.android.apps.labs.whisk" class="android.widget.FrameLayout" '
            'bounds="[0,0][1080,2400]"><node package="com.google.android.apps.labs.whisk" content-desc="Gerar" '
            'class="android.widget.Button" clickable="true" bounds="[888,1445][1014,1571]"/>' + aviso
            + '</node></hierarchy>')


def test_explorar_so_toca_no_gerar_do_flow_sem_custo():
    # P253 1: a imagem do modo Imagem do Flow sai com 0 créditos de IA, e o explorar pode gerá-la para o
    # Claude mapear o caminho; o que gasta crédito (o vídeo), ou a tela sem o aviso, nunca.
    aparelho = Aparelho(tela=_pedido_do_flow(0))
    assert ps.fazer_passo(aparelho, "tocar", "Gerar") == (True, "tocado em (951, 1508)")
    assert ps.fazer_passo(aparelho, "xy", "951,1508") == (True, "tocado em (951,1508)")
    for custo in (24, None):
        aparelho = Aparelho(tela=_pedido_do_flow(custo))
        assert ps.fazer_passo(aparelho, "tocar", "Gerar") == (False, ps.RECUSA_DO_GERAR)
        assert ps.fazer_passo(aparelho, "xy", "951,1508") == (False, ps.RECUSA_DO_GERAR)
        assert aparelho.toques == []
    # Fora do Gerar, o toque segue normal na mesma tela.
    assert ps.fazer_passo(aparelho, "xy", "100,100") == (True, "tocado em (100,100)")


def test_o_passo_toque_fotografa_a_tela_logo_depois_e_segue_as_mesmas_recusas(monkeypatch, tmp_path):
    # 26/12/2026: os botões do player de um dos cursos somem antes de o passo caso ver a tela.
    from PIL import Image
    esperas, pastas = [], [str(tmp_path)]
    monkeypatch.setattr(ps.time, "sleep", esperas.append)
    monkeypatch.setattr(ps.casos_robo, "guardar", lambda *a, **k: pastas[0])
    aparelho = Aparelho(tela=_pedido_do_flow(24))
    aparelho.screenshot = lambda: Image.new("RGB", (1080, 2520), (10 * len(esperas), 0, 0))
    assert ps.separar_passos("toque:100,100") == [("toque", "100,100")]
    assert ps.fazer_passo(aparelho, "toque", "100,100") == (True, "tocado em (100,100)")
    folha = Image.open(tmp_path / "toque.jpg")
    assert folha.size == (720 * len(ps.INSTANTES_DO_TOQUE), 1680) and len(esperas) == len(ps.INSTANTES_DO_TOQUE)
    assert folha.getpixel((10, 10)) != folha.getpixel((720 * 3 + 10, 10))        # cada foto no lugar dela
    aparelho.toques.clear()
    assert ps.fazer_passo(aparelho, "toque", "951,1508") == (False, ps.RECUSA_DO_GERAR) and aparelho.toques == []
    pastas[0] = None
    assert ps.fazer_passo(aparelho, "toque", "100,100") == (False, "tocado em (100,100), sem as fotos guardadas")


def test_o_passo_tecla_so_manda_as_do_player_no_chrome_e_sem_o_cursor_num_campo(monkeypatch, tmp_path):
    # 26/12/2026: o player de um dos cursos não mostra botão nenhum à leitura da tela, e as teclas dele são o que resta.
    from PIL import Image
    mandadas, na_frente = [], ["com.android.chrome"]
    monkeypatch.setattr(ps.time, "sleep", lambda _s: None)
    monkeypatch.setattr(ps.casos_robo, "guardar", lambda *a, **k: str(tmp_path))
    monkeypatch.setattr(ps.cursos_robo, "app_da_frente", lambda _d: na_frente[0])
    monkeypatch.setattr(ps.cursos_robo, "_saida", lambda _d, partes: mandadas.append(partes) or "")
    pagina = '<hierarchy><node class="android.widget.EditText" focused="{}" bounds="[0,0][10,10]"/></hierarchy>'
    aparelho = Aparelho(tela=pagina.format("false"))
    aparelho.screenshot = lambda: Image.new("RGB", (1080, 2520))
    assert ps.separar_passos("tecla:0") == [("tecla", "0")] and ps.mexe_na_tela("tecla", "0")
    assert ps.fazer_passo(aparelho, "tecla", "0") == (True, "tecla 0 apertada") and (tmp_path / "toque.jpg").exists()
    assert ps.fazer_passo(aparelho, "tecla", "F") == (True, "tecla f apertada")
    assert mandadas == [["input", "keyevent", "KEYCODE_0"], ["input", "keyevent", "KEYCODE_F"]]
    assert ps.fazer_passo(aparelho, "tecla", "enter")[0] is False
    na_frente[0] = "com.shopee.br"
    assert ps.fazer_passo(aparelho, "tecla", "0") == (False, "o Chrome não está na frente")
    na_frente[0], aparelho.tela = "com.android.chrome", pagina.format("true")
    assert ps.fazer_passo(aparelho, "tecla", "0") == (False, "um campo de texto está em foco") and len(mandadas) == 2


# --- O nome e o cupom do produto na janela do Adicionar (P265 1) ---

def _janela_do_produto(campo="", aviso="", com_teclado=False):
    """A janela "Editar informações do produto", como a leitura do Motorola mostrou em 07/11 (sem os nomes)."""
    def no(texto, caixa, classe="android.widget.TextView", pacote="com.shopee.br"):
        x1, y1, x2, y2 = caixa
        return (f'<node text="{texto}" class="{classe}" package="{pacote}" clickable="false" '
                f'bounds="[{x1},{y1}][{x2},{y2}]"/>')
    nos = [no("Editar informações do produto", (253, 1316, 828, 1369)),
           no("Nome do produto", (32, 1837, 1049, 1879)),
           no(campo, (58, 1924, 1049, 1971), "android.widget.EditText"),
           no("Adicionar cupom", (32, 2164, 313, 2206)), no("Selecionar Cupom", (718, 2159, 1018, 2210)),
           no("Feito", (494, 2289, 588, 2342))]
    if aviso:
        nos.append(no(aviso, (64, 1980, 600, 2010)))
    if com_teclado:
        # O teclado do celular tem o campo dele (a busca de emojis), que nunca é o do nome do produto.
        nos.append(no("", (40, 1300, 1040, 1350), "android.widget.EditText", "com.google.android.inputmethod.latin"))
    raiz = '<node class="android.widget.FrameLayout" bounds="[0,0][1080,2400]">'
    return f'<hierarchy>{raiz}{"".join(nos)}</node></hierarchy>'


def test_janela_do_produto_mostra_o_campo_do_nome_e_o_selecionar_cupom():
    lista = ps.elementos(_janela_do_produto(campo="Caneca Geek ☕", com_teclado=True))
    campo = ps.campo_do_nome(lista)
    assert campo["caixa"] == (58, 1924, 1049, 1971) and ps.mesmo_nome(campo["texto"], "caneca  geek")
    assert not ps.mesmo_nome("", "") and ps.selecionar_cupom(lista)["texto"] == "Selecionar Cupom"
    assert ps.janela_de_editar_aberta(lista) and not ps.na_lista_de_cupons(lista) and not ps.nome_curto_na_janela(lista)
    curto = ps.elementos(_janela_do_produto(campo="Bdhsuh", aviso="4 caracteres a mais necessários"))
    assert ps.nome_curto_na_janela(curto)
    # O nome com emoji o app recusa com o aviso no mesmo lugar (rascunhos de 22/11 às 10:05 e às 10:25).
    emoji = ps.elementos(_janela_do_produto(campo="Caneca de Presente ☕", aviso="Emoji não permitido"))
    assert ps.emoji_no_nome_na_janela(emoji) and not ps.emoji_no_nome_na_janela(lista)
    assert not ps.nome_curto_na_janela(emoji) and not ps.emoji_no_nome_na_janela(curto)


def test_tela_dos_cupons_sem_cupom_e_o_criar_cupom_proibido():
    vazia = ('<hierarchy><node class="android.widget.FrameLayout" bounds="[0,0][1080,2400]">'
             '<node text="Adicionar Cupom" class="android.widget.TextView" package="com.shopee.br" '
             'bounds="[100,150][450,210]"/>'
             '<node text="Criar e adicionar cupom ao seu vídeo para obter mais visualizações e pedidos" '
             'class="android.widget.TextView" package="com.shopee.br" bounds="[100,600][980,700]"/>'
             '<node text="Adicionar Cupom" class="android.widget.TextView" package="com.shopee.br" clickable="true" '
             'bounds="[40,2200][1040,2300]"/></node></hierarchy>')
    lista = ps.elementos(vazia)
    assert ps.na_lista_de_cupons(lista) and ps.sem_cupom_para_escolher(lista)
    # O botão de baixo cria cupom: o robô nunca toca nele (nem o explorar).
    assert ps.proibido_no_ponto(vazia, 540, 2250) and ps.eh_alvo_proibido("Adicionar Cupom")


def _no_do_cupom(texto, caixa, ident="", clicavel=False):
    x1, y1, x2, y2 = caixa
    rid = f' resource-id="com.shopee.br:id/{ident}"' if ident else ""
    return (f'<node text="{texto}" class="android.widget.TextView" package="com.shopee.br"{rid} '
            f'clickable="{"true" if clicavel else "false"}" bounds="[{x1},{y1}][{x2},{y2}]"/>')


def _cartao_do_cupom(numero, topo, selo, titulo, regra, validade, validade_com_id=False, botao="Usar"):
    """Um cartão de Meus Cupons como no Motorola (26/11/2026): os pedaços soltos ao lado do cartão, na leitura."""
    return "".join([
        _no_do_cupom("", (21, topo, 1059, topo + 390), f"sectionVoucherCard_{numero}"),
        _no_do_cupom(selo, (234, topo + 69, 1035, topo + 101)),
        _no_do_cupom(titulo, (234, topo + 112, 1035, topo + 154), f"labelVoucherDiscountMainHeader_{numero}"),
        _no_do_cupom(regra, (234, topo + 165, 501, topo + 196), f"labelVoucherDiscountSubHeader_{numero}"),
        _no_do_cupom(validade, (45, topo + 300, 287, topo + 332),
                     f"labelVoucherStart_{numero}" if validade_com_id else ""),
        _no_do_cupom("Condições", (316, topo + 300, 433, topo + 332)),
        _no_do_cupom(botao, (853, topo + 297, 1010, topo + 334))])


def _meus_cupons(*cartoes):
    raiz = '<node class="android.widget.FrameLayout" bounds="[0,0][1080,2400]">'
    alto = (_no_do_cupom("Meus Cupons", (126, 156, 463, 224))
            + _no_do_cupom("Histórico", (889, 148, 1070, 232), clicavel=True)
            + _no_do_cupom("Todos (9)", (32, 302, 192, 344))
            + _no_do_cupom("Inserir código", (26, 410, 539, 536), "buttonInserirCódigo", clicavel=True)
            + _no_do_cupom("Ganhe mais cupons", (540, 410, 1053, 536), "buttonGanheMaisCupons", clicavel=True))
    return f'<hierarchy>{raiz}{alto}{"".join(cartoes)}</node></hierarchy>'


def test_meus_cupons_le_cada_cartao_pelos_pedacos_soltos_e_os_botoes_nunca_se_tocam():
    # Escolha do Rafael (26/11, P313 1): o robô só lê a lista de Meus Cupons, uma vez por dia, e nunca toca em Usar,
    # Usar depois, Inserir código nem Ganhe mais cupons.
    xml = _meus_cupons(
        _cartao_do_cupom("111", 580, "TODAS AS LOJAS", "Cupom de Frete Grátis", "Compras acima de R$10",
                         "Válido em: 4 horas", validade_com_id=True, botao="Usar depois"),
        _cartao_do_cupom("222", 980, "EXCLUSIVO PARA VÍDEO", "Cupom de Frete Grátis", "Sem valor mínimo",
                         "Válido até 29/11/2026"),
        _cartao_do_cupom("333", 1380, "TODAS AS LOJAS", "R$100 de desconto", "Compras acima de R$749",
                         "Termina em: 8 horas"))
    lista = ps.elementos(xml)
    assert ps.na_tela_de_meus_cupons(lista)
    assert ps.cartoes_de_cupom(lista) == {
        "111": {"titulo": "cupom de frete grátis", "regra": "compras acima de r$10", "validade": "válido em: 4 horas"},
        "222": {"selo": "exclusivo para vídeo", "titulo": "cupom de frete grátis", "regra": "sem valor mínimo",
                "validade": "válido até 29/11/2026"},
        "333": {"titulo": "r$100 de desconto", "regra": "compras acima de r$749", "validade": "termina em: 8 horas"}}
    for botao in ("Usar", "Usar depois", "Inserir código", "Ganhe mais cupons"):
        assert ps.eh_alvo_proibido(botao)
    assert ps.proibido_no_ponto(xml, 930, 1295) and ps.proibido_no_ponto(xml, 280, 470)
    assert ps.proibido_no_ponto(xml, 800, 470) and ps.proibido_no_ponto(xml, 930, 895)
    # O cartão cortado na borda de baixo vem só com o que aparece.
    cortado = _meus_cupons(_no_do_cupom("", (21, 2200, 1059, 2400), "sectionVoucherCard_444"),
                           _no_do_cupom("EXCLUSIVO PARA VÍDEO", (234, 2269, 1035, 2301)))
    assert ps.cartoes_de_cupom(ps.elementos(cortado)) == {"444": {"selo": "exclusivo para vídeo"}}
    assert not ps.na_tela_de_meus_cupons(ps.elementos(_no_do_cupom("Cupons", (0, 0, 10, 10))))


CONDICAO_DO_CREDITO = ("Este cupom oferece desconto no produto e não altera as condições de crédito. Sua utilização "
                       "está sujeita à aprovação de crédito.")
CONDICAO_DOS_USUARIOS = "Este cupom é limitado e apenas usuários selecionados poderão utilizá-lo."
AVISO_GERAL_DO_CUPOM = ("Somente para produtos selecionados, alguns produtos são proibidos de promoções devido a "
                        "regulamentações em seu país ou por serem produtos exclusivos para membros. Saiba mais")


def _detalhes_do_cupom(*itens, topo=1121, com_o_fim=True):
    """A página Detalhes do Cupom como no Motorola (04/12/2026): o cartão no alto, as seções e o Usar Cupom embaixo."""
    raiz = '<node class="android.widget.FrameLayout" bounds="[0,0][1080,2400]">'
    nos = [_no_do_cupom("Detalhes do Cupom", (126, 105, 602, 168)),
           _no_do_cupom("TODAS AS LOJAS", (245, 358, 1026, 390)),
           _no_do_cupom("R$80 de desconto", (245, 401, 1026, 443), "labelVoucherDiscountMainHeader"),
           _no_do_cupom("Válido até 17/12/2026", (56, 615, 295, 647)),
           _no_do_cupom("Período de validade", (53, 732, 1028, 774)),
           _no_do_cupom("Recompensa", (53, 885, 1028, 927)),
           _no_do_cupom("Este cupom possui um número limitado de usos.", (53, 948, 1028, 1074)),
           _no_do_cupom("Condições", (53, topo, 1028, topo + 42))]
    y = topo + 63
    for numero, item in enumerate(itens, 1):
        nos += [_no_do_cupom(f"{numero}.", (53, y, 105, y + 84)), _no_do_cupom(item, (116, y, 1028, y + 84))]
        y += 84
    if com_o_fim:
        nos += [_no_do_cupom("Logística", (53, y + 47, 1028, y + 89)),
                _no_do_cupom("Todas as opções de envio", (53, y + 110, 1028, y + 152))]
    nos.append(_no_do_cupom("Usar Cupom", (432, 2289, 649, 2342)))
    return f'<hierarchy>{raiz}{"".join(nos)}</node></hierarchy>'


def test_condicoes_do_cupom_lidas_na_pagina_dos_detalhes_e_o_usar_cupom_nunca_se_toca():
    # Escolha do Rafael (04/12, P360 1): na leitura do dia de Meus Cupons, o robô abre as Condições do cupom do vídeo,
    # só lendo (o toque no texto Condições do cartão), e nunca toca no Usar Cupom dos detalhes.
    cartao = _meus_cupons(_cartao_do_cupom("777", 980, "EXCLUSIVO PARA VÍDEO", "R$20 de desconto",
                                           "Compras acima de R$129", "Termina em: 8 horas"))
    assert ps.ponto_das_condicoes(ps.elementos(cartao), "777") == (374, 1296)
    assert not ps.proibido_no_ponto(cartao, 374, 1296)
    assert ps.ponto_das_condicoes(ps.elementos(cartao), "888") is None
    # O texto Condições cortado na borda da lista não se toca.
    cortado = _meus_cupons(_no_do_cupom("", (21, 2010, 1059, 2394), "sectionVoucherCard_999"),
                           _no_do_cupom("Condições", (316, 2380, 433, 2394)))
    assert ps.ponto_das_condicoes(ps.elementos(cortado), "999") is None
    xml = _detalhes_do_cupom(CONDICAO_DO_CREDITO, CONDICAO_DOS_USUARIOS, AVISO_GERAL_DO_CUPOM)
    lista = ps.elementos(xml)
    assert ps.na_tela_dos_detalhes_do_cupom(lista) and not ps.na_tela_de_meus_cupons(lista)
    assert not ps.na_tela_dos_detalhes_do_cupom(ps.elementos(cartao))
    textos = ps.textos_dos_detalhes_do_cupom(lista)
    assert textos[0] == "detalhes do cupom" and "usar cupom" not in textos
    itens, acabou = ps.condicoes_do_cupom(textos)
    assert acabou and itens == [CONDICAO_DO_CREDITO.casefold(), CONDICAO_DOS_USUARIOS.casefold(),
                                AVISO_GERAL_DO_CUPOM.casefold()]
    # O aviso geral da Shopee fica à parte e não tira o preço: é o aviso de todo cupom (P361 1).
    assert ps.restricao_do_cupom(itens) == "aviso geral" and not ps.cupom_restrito("aviso geral")
    assert ps.cupom_restrito("restrito") and not ps.cupom_restrito("") and not ps.cupom_restrito(None)
    assert ps.eh_alvo_proibido("Usar Cupom") and ps.proibido_no_ponto(xml, 540, 2315)
    # A seção que continua embaixo da tela ainda não acabou; sem a seção, nada.
    sem_o_fim = ps.textos_dos_detalhes_do_cupom(ps.elementos(_detalhes_do_cupom(CONDICAO_DO_CREDITO,
                                                                                 com_o_fim=False)))
    assert ps.condicoes_do_cupom(sem_o_fim) == ([CONDICAO_DO_CREDITO.casefold()], False)
    assert ps.condicoes_do_cupom(["detalhes do cupom", "pagamento", "pix"]) == ([], False)
    assert ps.condicoes_do_cupom(["condições", "logística"]) == ([], True)


@pytest.mark.parametrize("item, restricao", [
    ("Somente para produtos selecionados.", "restrito"),
    ("Válido apenas para os produtos da campanha de fim de ano.", "restrito"),
    ("Não é válido para a categoria Celulares e Dispositivos.", "restrito"),
    ("Válido em todas as categorias, exceto Eletrônicos.", "restrito"),
    ("Válido na loja oficial da campanha.", "restrito"),
    ("Os itens de supermercado não participam desta promoção.", "restrito"),
    ("Somente para produtos selecionados da categoria Moda, alguns produtos são proibidos de promoções.", "restrito"),
    (AVISO_GERAL_DO_CUPOM, "aviso geral"),
    (CONDICAO_DOS_USUARIOS, ""),
    (CONDICAO_DO_CREDITO, ""),
    ("Válido somente para compras feitas pelo vídeo.", ""),
    ("Cupom exclusivo para compras de produtos pelo vídeo.", ""),
    ("Válido para todas as lojas e todos os produtos.", ""),
])
def test_restricao_de_produtos_nas_condicoes_do_cupom(item, restricao):
    # P360 1: só a restrição de produtos, lojas ou categorias tira o preço com o cupom dos textos; a de quem pode usar
    # (usuários selecionados) e a da compra pelo vídeo, não.
    assert ps.restricao_do_cupom([item.casefold()]) == restricao
    assert ps.restricao_do_cupom([CONDICAO_DO_CREDITO.casefold(), item.casefold()]) == restricao


def test_a_ia_falou_do_cupom_do_video_pelo_cupom_ou_pelo_frete():
    # P313 1 e P314 1: o registro conta se a chamada e os comentários (do robô e do assistente) falaram do cupom.
    assert ps.fala_do_cupom("Frete grátis pelo vídeo") and ps.fala_do_cupom("Use o CUPOM de hoje")
    assert not ps.fala_do_cupom("Copo sempre gelado") and not ps.fala_do_cupom(None)


def test_janela_do_cupom_pela_validade_do_cartao():
    from datetime import datetime
    from fuso import fuso_horario
    lido = datetime(2026, 11, 26, 15, 16, tzinfo=fuso_horario)
    # O app arredonda para baixo: o "Válido em: 8 horas" das 15:16 começa até as 00:16, e conta a partir daí.
    de, ate = ps.janela_do_cupom("Válido em: 8 horas", lido)
    assert (de.strftime("%d/%m %H:%M"), ate.strftime("%d/%m %H:%M")) == ("27/11 00:16", "27/11 12:16")
    de, ate = ps.janela_do_cupom("Termina em: 8 horas", lido)
    assert (de, ate.strftime("%d/%m %H:%M")) == (lido, "26/11 23:16")
    de, ate = ps.janela_do_cupom("Válido até 29/11/2026", lido)
    assert (de, ate.strftime("%d/%m/%Y %H:%M:%S")) == (lido, "29/11/2026 23:59:59")
    assert ps.janela_do_cupom("termina em: 30 minutos", lido)[1].strftime("%H:%M") == "15:46"
    assert ps.janela_do_cupom("Válido em: 2 dias", lido)[0].strftime("%d/%m %H:%M") == "29/11 15:16"
    for estranha in ("", "Válido até 31/02/2026", "Válido até 20/11/2026", "Expira logo"):
        assert ps.janela_do_cupom(estranha, lido) is None


def test_desconto_e_minimo_so_do_cupom_de_reais_com_compra_minima():
    # Escolha do Rafael (29/11, P338 1): o cupom de desconto em reais com compra mínima, pelo título e pela regra.
    assert ps.desconto_e_minimo({"titulo": "r$20 de desconto", "regra": "compras acima de r$129"}) == (20.0, 129.0)
    assert ps.desconto_e_minimo({"titulo": "R$ 1.000 de desconto", "regra": "Compras acima de R$ 4.999,90"}) == (
        1000.0, 4999.9)
    # O desconto sem valor mínimo, o frete grátis, o de porcentagem e o mínimo menor que o desconto não são este.
    for titulo, regra in (("r$5 de desconto", "sem valor mínimo"), ("cupom de frete grátis", "compras acima de r$19"),
                          ("10% de desconto", "compras acima de r$50"), ("r$20 de desconto", "compras acima de r$10"),
                          ("", ""), ("r$0 de desconto", "compras acima de r$10")):
        assert ps.desconto_e_minimo({"titulo": titulo, "regra": regra}) is None
    assert ps.desconto_e_minimo({}) is None


# --- A página dos mais vendidos da área de afiliado (P324 1 e P325 1) ---

def _no_dos_mais_vendidos(texto="", caixa=(0, 0, 10, 10), ident="", clicavel=False):
    x1, y1, x2, y2 = caixa
    rid = f' resource-id="com.shopee.br:id/{ident}"' if ident else ""
    return (f'<node text="{texto}"{rid} class="android.view.View" clickable="{"true" if clicavel else "false"}" '
            f'bounds="[{x1},{y1}][{x2},{y2}]" />')


def _pagina_dos_mais_vendidos(*nos):
    abas = [_no_dos_mais_vendidos("Tendência", (190, 491, 350, 570)),
            _no_dos_mais_vendidos("Mais Vendidos", (688, 488, 933, 567)),
            _no_dos_mais_vendidos("Semanal", (45, 648, 197, 685)),
            _no_dos_mais_vendidos("Todas categorias", (311, 648, 533, 685)),
            _no_dos_mais_vendidos("Shopee Vídeo", (646, 648, 873, 685))]
    return ("<hierarchy><node class=\"android.widget.FrameLayout\" bounds=\"[0,0][1080,2400]\">"
            + "".join(abas + list(nos)) + "</node></hierarchy>")


def _produto_da_lista(posicao, topo, nome, vendidos, preco=None, nota=None):
    nos = [_no_dos_mais_vendidos(str(posicao), (81, topo + 30, 101, topo + 75)),
           _no_dos_mais_vendidos(nome, (394, topo, 1046, topo + 84)),
           _no_dos_mais_vendidos(vendidos, (444, topo + 104, 718, topo + 141))]
    if preco:
        nos.append(_no_dos_mais_vendidos(preco, (397, topo + 160, 515, topo + 203)))
    if nota:
        nos.append(_no_dos_mais_vendidos(nota, (570, topo + 161, 610, topo + 202)))
    nos += [_no_dos_mais_vendidos(ident="AN_component_IcLikeActiveIcLike_Img", clicavel=True,
                                  caixa=(870, topo + 271, 915, topo + 316)),
            _no_dos_mais_vendidos(ident="AN_component_IcShare_Img", clicavel=True,
                                  caixa=(972, topo + 271, 1017, topo + 316))]
    return nos


def test_lista_dos_mais_vendidos_lida_da_tela_com_os_numeros_do_app():
    # Como no Motorola (28/11/2026): "18,7mil Itens Vendidos", o preço "a partir de" e a nota com ponto.
    xml = _pagina_dos_mais_vendidos(
        *_produto_da_lista(1, 754, "Caneca de Cerâmica Azul 350ml", "18,7mil Itens Vendidos", "R$10,90", "4.8"),
        *_produto_da_lista(2, 1124, "Cadeira Gamer Reclinável Preta", "1,2mi Itens Vendidos", "R$1.299,00", "4.9"),
        *_produto_da_lista(3, 1494, "Meia Esportiva Kit 6 Pares", "850 Itens Vendidos", "R$19,99"),
        # O 4º, cortado embaixo (sem o preço), fica para a leitura depois de rolar.
        *_produto_da_lista(4, 1864, "Toalha de Banho Gigante", "10mil+ Itens Vendidos"))
    lista = ps.elementos(xml)
    assert ps.na_pagina_dos_mais_vendidos(lista)
    assert ps.itens_dos_mais_vendidos(lista) == {
        1: {"nome": "Caneca de Cerâmica Azul 350ml", "vendidos": 18700, "preco": 10.9, "nota": 4.8},
        2: {"nome": "Cadeira Gamer Reclinável Preta", "vendidos": 1200000, "preco": 1299.0, "nota": 4.9},
        3: {"nome": "Meia Esportiva Kit 6 Pares", "vendidos": 850, "preco": 19.99, "nota": 0}}
    # Os filtros: o que a linha mostra, o rótulo para abrir as opções e nada de opção com a lista fechada.
    assert ps.filtro_dos_mais_vendidos(lista, ps.CANAIS_DOS_MAIS_VENDIDOS) == "shopee vídeo"
    assert ps.filtro_dos_mais_vendidos(lista, ps.PERIODOS_DOS_MAIS_VENDIDOS) == "semanal"
    assert ps.rotulo_do_filtro(lista, ps.PERIODOS_DOS_MAIS_VENDIDOS) == (121, 666)
    assert ps.opcao_do_filtro(lista, "Mensal") is None
    # A aba Tendência; com a página rolada, o título no alto repete o nome da aba aberta.
    assert ps.aba_dos_mais_vendidos(lista, "Tendência") == (270, 530) and ps.aba_dos_mais_vendidos(lista, "Campanhas") is None
    assert ps.aba_dos_mais_vendidos(lista + ps.elementos(_no_dos_mais_vendidos("Tendência", (100, 90, 400, 150))), "Tendência") == (270, 530)
    # O coração e o compartilhar de cada produto nunca são tocados, nem pelo explorar.
    assert ps.proibido_no_ponto(xml, 892, 754 + 293) and ps.proibido_no_ponto(xml, 994, 1124 + 293)
    assert ps.eh_alvo_proibido("@AN_component_IcLikeActiveIcLike_Img")
    assert not ps.na_pagina_dos_mais_vendidos(ps.elementos(TELA_EU))


def test_passo_dos_mais_vendidos_no_explorar_so_no_horario_do_robo(de_madrugada):
    assert ps.separar_passos("abrir; mais-vendidos") == [("abrir", ""), ("mais-vendidos", "")]
    # De madrugada, só o Chrome do curso (P294 1): a Shopee não abre.
    assert ps.recusa_da_madrugada([("abrir", "curso"), ("mais-vendidos", "")]) == (
        "de madrugada, só os passos do Chrome do curso (o passo mais-vendidos não)")


def test_explorar_liga_o_menu_nos_passos_do_curso_e_desliga_nos_da_shopee(monkeypatch):
    # P333 1: o Menu de acessibilidade só com o Chrome do curso; nos passos da Shopee, ele sai antes.
    import celular_robo
    import cursos_robo
    import postador_shopee_video as ps
    feitos = []
    monkeypatch.setattr(cursos_robo, "menu_do_curso", lambda d, pausa=None: feitos.append("ligar") or "")
    monkeypatch.setattr(celular_robo, "desligar_o_menu", lambda d=None: feitos.append("desligar") or "")
    ps.menu_do_explorar(object(), [("abrir", "curso"), ("tela", "")])
    ps.menu_do_explorar(object(), [("abrir", "chrome"), ("curso", "lista:4")])
    ps.menu_do_explorar(object(), [("abrir", ""), ("tocar", "Eu")])
    ps.menu_do_explorar(object(), [("afiliado", "report/click_report"), ("caso", "cliques")])
    assert feitos == ["ligar", "ligar", "desligar", "ligar"]


class CelularNoChrome:
    """O Chrome com uma página do site do afiliado: guarda os comandos e os toques."""
    def __init__(self, *textos):
        self.comandos, self.toques = [], []
        nos = "".join(f'<node package="com.android.chrome" class="android.widget.Button" text="{texto}" resource-id="" '
                      f'bounds="[0,{100 * i}][400,{100 * i + 80}]" clickable="true"/>' for i, texto in enumerate(textos))
        self.tela = f"<hierarchy>{nos}</hierarchy>"

    def shell(self, comando):
        self.comandos.append(comando)

    def dump_hierarchy(self):
        return self.tela

    def click(self, x, y):
        self.toques.append((x, y))


def test_o_site_do_afiliado_abre_na_guia_do_robo_so_pelo_caminho_da_pagina():
    # Pedidos do Rafael (24/12/2026, das 19h47 às 20h37): o Claude entra no site do afiliado, pelo Google do Motorola, e
    # olha tudo quando precisar. A página abre sempre na mesma guia (cada olhada deixava mais uma), e só a do site.
    assert ps.separar_passos("entre-aulas; afiliado:report/click_report"[13:]) == [("afiliado", "report/click_report")]
    aparelho = CelularNoChrome("Relatório de cliques")
    assert ps.fazer_passo(aparelho, "afiliado", "report/click_report") == (True, "site do afiliado aberto no Chrome")
    comando = aparelho.comandos[0]
    assert comando[comando.index("-d") + 1] == "https://affiliate.shopee.com.br/report/click_report"
    assert comando[comando.index("-p") + 1] == "com.android.chrome"
    assert comando[-3:] == ["--es", "com.android.browser.application_id", ps.cursos_robo.ABA_DO_ROBO]
    for torto in ("https://outro.com/x", "report?x=1", "../shopee", "report/click report", "report//cliques; rm"):
        ok, resultado = ps.fazer_passo(aparelho, "afiliado", torto)
        assert not ok and "só o caminho" in resultado, torto
    assert len(aparelho.comandos) == 1


@pytest.mark.parametrize("botao", ["Editar", "Salvar", "Enviar", "Sacar", "Solicitar saque", "Excluir"])
def test_num_site_o_explorar_so_olha(botao):
    # O combinado com o Rafael (24/12/2026): no site do afiliado, só olhar; nunca os dados do pagamento, a conta do banco,
    # o saque ou o cadastro. O Editar vermelho fica fixo no pé da página do cadastro, onde um toque por ponto cairia.
    aparelho = CelularNoChrome("Informações da empresa", botao)
    assert ps.fazer_passo(aparelho, "tocar", botao) == (False, ps.RECUSA_DO_AFILIADO)
    assert ps.fazer_passo(aparelho, "xy", "200,140") == (False, ps.RECUSA_DO_AFILIADO)
    assert aparelho.toques == []
    assert ps.fazer_passo(aparelho, "tocar", "Informações da empresa")[0] and aparelho.toques == [(200, 40)]
    # No app da Shopee, os mesmos nomes seguem as regras deles (o Editar ✏️ do rascunho é do robô).
    aparelho.tela = aparelho.tela.replace("com.android.chrome", ps.PACOTE)
    assert ps.fazer_passo(aparelho, "tocar", botao)[0]


def test_o_menu_do_explorar_so_depois_do_celular_mudo(de_madrugada, monkeypatch):
    # P333 1: de madrugada, o Menu de acessibilidade é ligado com o celular já mudo, antes do 1º passo; o explorar que
    # para por não ficar mudo não liga nada.
    aparelho = de_madrugada(AparelhoDoChrome())
    momentos = []
    monkeypatch.setattr(ps, "menu_do_explorar", lambda d, passos: momentos.append((aparelho.volume,
                                                                                   list(aparelho.comandos))))
    assert ps.explorar("abrir:chrome; xy:100,200", celular=True) is True
    assert momentos == [(0, [])]
    momentos.clear()
    monkeypatch.setattr(ps.cursos_robo, "volume_de_midia", lambda d: None)
    assert ps.explorar("abrir:chrome; xy:100,200", celular=True) is False
    assert momentos == []


def test_cartoes_das_campanhas_lidos_como_no_motorola():
    # A lista Campanhas de Afiliados como no Motorola (04/12/2026, P356 1): a situação, o título, o começo, o fim, o
    # Ver detalhes e o selo Novo no canto de cima do cartão (do de baixo dele, não do de cima).
    nos = [_no_dos_mais_vendidos("Campanhas de Afiliados", (126, 105, 699, 168)),
           _no_dos_mais_vendidos("Todos", (0, 211, 540, 327)), _no_dos_mais_vendidos("Registrado", (540, 211, 1080, 327))]
    for topo, titulo, inicio, fim in ((643, "Sua chance de ganhar mais!", "06/02/2026 11:30", "31/12/2026 23:59"),
                                      (1603, "Campanha de Natal", "26/11/2026 15:23", "10/12/2026 23:59"),
                                      (2083, "Campanha da Loja", "01/12/2026 08:31", "31/12/2026 23:59")):
        nos += [_no_dos_mais_vendidos("Ativa", (53, topo + 1, 132, topo + 46)),
                _no_dos_mais_vendidos(titulo, (143, topo, 1029, topo + 47)),
                _no_dos_mais_vendidos(inicio, (53, topo + 85, 281, topo + 126)),
                _no_dos_mais_vendidos(f" ~ {fim}", (281, topo + 85, 537, topo + 126)),
                _no_dos_mais_vendidos("Ver detalhes", (804, topo + 68, 994, topo + 142))]
    nos += [_no_dos_mais_vendidos("Novo", (25, 1802, 98, 1874)),
            # O botão de inscrição no cartão (ainda não visto no app): o texto exato.
            _no_dos_mais_vendidos("Registre-se", (560, 1671, 780, 1745)),
            _no_dos_mais_vendidos("Nenhuma campanha encontrada", (285, 2256, 795, 2394))]
    xml = ("<hierarchy><node class=\"android.widget.FrameLayout\" bounds=\"[0,0][1080,2400]\">" + "".join(nos)
           + "</node></hierarchy>")
    lista = ps.elementos(xml)
    assert ps.na_pagina_das_campanhas(lista) and not ps.na_pagina_das_campanhas(ps.elementos(TELA_EU))
    assert ps.campanhas_na_tela(lista) == [
        {"titulo": "Sua chance de ganhar mais!", "situacao": "Ativa", "inicio": "06/02/2026 11:30",
         "fim": "31/12/2026 23:59", "novo": False, "ponto": (586, 666), "inscricao": None},
        {"titulo": "Campanha de Natal", "situacao": "Ativa", "inicio": "26/11/2026 15:23", "fim": "10/12/2026 23:59",
         "novo": False, "ponto": (586, 1626), "inscricao": (670, 1708)},
        {"titulo": "Campanha da Loja", "situacao": "Ativa", "inicio": "01/12/2026 08:31", "fim": "31/12/2026 23:59",
         "novo": True, "ponto": (586, 2106), "inscricao": None}]
    assert ps.aba_das_campanhas(lista, "Registrado") == (810, 269)
    # Só o texto exato conta como inscrição: o "clique aqui para participar" de uma imagem (um formulário) não.
    assert ps.botao_de_inscricao(ps.elementos(_pagina_dos_mais_vendidos(
        _no_dos_mais_vendidos("Clique aqui para participar", (100, 900, 900, 1000))))) is None


def test_passo_das_campanhas_no_explorar_so_no_horario_do_robo(de_madrugada):
    assert ps.separar_passos("abrir; campanhas") == [("abrir", ""), ("campanhas", "")]
    assert ps.recusa_da_madrugada([("abrir", "curso"), ("campanhas", "")]) == (
        "de madrugada, só os passos do Chrome do curso (o passo campanhas não)")


def test_passo_da_saude_no_explorar_le_e_recorre_como_o_robo(monkeypatch):
    # 26/12/2026: a punição chegou depois da leitura da manhã, com o robô pausado pelo curso.
    import robo_shopee_video as robo
    monkeypatch.setattr(robo, "ler_saude", lambda d: (1, 3, 8))
    assert ps.separar_passos("saude; voltar") == [("saude", ""), ("voltar", "")]
    assert ps.fazer_passo(None, "saude", "") == (True, "Saúde lida: 1 punição(ões) nova(s), 3 na lista, 8 ponto(s)")
    # A leitura certa entra no histórico: o resumo das 22h de 01/01/2027 só tinha a parada da manhã, já resolvida por aqui.
    no_historico = lambda: [(t["acao"], t["resultado"]) for t in robo.tentativas_desde("")]   # noqa: E731
    assert no_historico() == [("saude", "saúde lida")]

    def parou(d):
        raise robo.Parada(robo.MOTIVO_SEM_OS_PONTOS)
    monkeypatch.setattr(robo, "ler_saude", parou)
    assert ps.fazer_passo(None, "saude", "") == (False, robo.MOTIVO_SEM_OS_PONTOS)
    assert no_historico() == [("saude", "saúde lida")]
    assert ps.recusa_da_madrugada([("saude", "")])


def test_passo_das_exclusivas_no_explorar_le_como_o_robo(monkeypatch):
    import robo_shopee_video as robo
    pedidos = []
    monkeypatch.setattr(robo, "ler_as_exclusivas", lambda d, tentativa_do_dia: pedidos.append(tentativa_do_dia) or 6)
    assert ps.separar_passos("abrir; exclusivas") == [("abrir", ""), ("exclusivas", "")]
    assert ps.fazer_passo(None, "exclusivas", "") == (True, "6 loja(s) lida(s)") and pedidos == [False]

    def parou(_d, tentativa_do_dia):
        raise robo.Parada(robo.MOTIVO_SEM_AS_EXCLUSIVAS)
    monkeypatch.setattr(robo, "ler_as_exclusivas", parou)
    assert ps.fazer_passo(None, "exclusivas", "") == (False, robo.MOTIVO_SEM_AS_EXCLUSIVAS)
    assert ps.recusa_da_madrugada([("exclusivas", "")])


def test_passo_do_treino_no_explorar_ensaia_o_caminho_do_robo(monkeypatch):
    import robo_shopee_video as robo
    monkeypatch.setattr(robo, "ensaiar", lambda d: (True, "caminho OK"))
    assert ps.separar_passos("abrir; treino") == [("abrir", ""), ("treino", "")]
    assert ps.fazer_passo(None, "treino", "") == (True, "caminho OK")

    def verificacao(_d):
        raise robo.Verificacao("na tela")
    monkeypatch.setattr(robo, "ensaiar", verificacao)
    assert ps.fazer_passo(None, "treino", "") == (False, "a Verificação da Shopee na tela")
    assert ps.recusa_da_madrugada([("treino", "")])


def test_passo_da_grade_no_explorar_le_ate_o_fim(monkeypatch):
    import robo_shopee_video as robo
    import visualizacoes_shopee_video as visualizacoes
    pedidos = []
    monkeypatch.setattr(robo, "anotar_visualizacoes", lambda d, inteira: pedidos.append(inteira))
    monkeypatch.setattr(visualizacoes, "ultima_leitura_da_grade", lambda: {"videos": 312})
    assert ps.separar_passos("entre-aulas; abrir; grade"[13:]) == [("abrir", ""), ("grade", "")]
    assert ps.fazer_passo(None, "grade", "") == (True, "312 vídeo(s) lido(s) na grade") and pedidos == [True]

    def parou(d, inteira):
        raise robo.Parada("o Perfil não abriu")
    monkeypatch.setattr(robo, "anotar_visualizacoes", parou)
    assert ps.fazer_passo(None, "grade", "") == (False, "o Perfil não abriu")
    assert ps.recusa_da_madrugada([("grade", "")])
    # Com a conta dos vídeos com e sem produto (25/12/2026), o log a diz, só em números.
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    monkeypatch.setattr(robo, "anotar_visualizacoes", lambda d, inteira: None)
    vistos = {lugar: {"produto": produto, "fixado": lugar < 2, "vistas": 9} for lugar, produto in ((0, False), (1, True), (3, True))}
    visualizacoes.guardar_a_conta_dos_produtos(vistos, "2026-12-25 19:00:00")
    assert ps.fazer_passo(None, "grade", "") == (True, "312 vídeo(s) lido(s) na grade; 2 com produto e 1 sem, dos 4 do Perfil "
                                                       "(1 fixado(s) sem)")
    # A que não chegou ao último vídeo diz isso, e nunca passa por conta do Perfil inteiro (25/12/2026, 19h5x).
    visualizacoes.guardar_a_conta_dos_produtos(vistos, "2026-12-25 19:00:00", fim=False)
    assert ps.fazer_passo(None, "grade", "")[1].endswith("dos 4 mais novos (não chegou ao último) (1 fixado(s) sem)")


def test_passos_da_conta_do_perfil_e_do_fixado_escolhido(monkeypatch):
    import robo_shopee_video as robo
    conta = {"com": 5, "sem": 2, "videos": 7, "fixados_sem": 1, "fim": True}
    monkeypatch.setattr(robo, "contar_os_videos", lambda d: conta)
    assert ps.fazer_passo(None, "grade", "contar") == (True, "5 com produto e 2 sem, dos 7 do Perfil (1 fixado(s) sem)")
    assert not ps.fazer_passo(None, "grade", "tudo")[0]
    pedidos = []
    monkeypatch.setattr(robo, "fixar_o_escolhido", lambda d, lugar, porque: pedidos.append((lugar, porque)) or "troquei")
    assert ps.separar_passos("fixar:281; fixar:12:vistas") == [("fixar", "281"), ("fixar", "12:vistas")]
    assert ps.fazer_passo(None, "fixar", "281") == ps.fazer_passo(None, "fixar", "12:vistas") == (True, "troquei")
    assert pedidos == [(281, "vendas"), (12, "vistas")] and ps.recusa_da_madrugada([("fixar", "281")])
    assert not ps.fazer_passo(None, "fixar", "")[0] and not ps.fazer_passo(None, "fixar", "281:gosto")[0]

    def parou(d, *_a):
        raise robo.Parada("o vídeo escolhido está sem produto")
    monkeypatch.setattr(robo, "fixar_o_escolhido", parou)
    monkeypatch.setattr(robo, "contar_os_videos", parou)
    assert ps.fazer_passo(None, "fixar", "281") == ps.fazer_passo(None, "grade", "contar") == (False, "o vídeo escolhido está sem produto")


def test_passo_do_perfil_no_explorar_abre_videos_ao_acaso(monkeypatch):
    # Pedido do Rafael (25/12/2026, 18h04): de tempo em tempo, vídeos aleatórios do Perfil, vistos dentro do app.
    import robo_shopee_video as robo
    pedidos = []
    monkeypatch.setattr(robo, "olhar_videos_do_perfil", lambda d, quantos: pedidos.append(quantos) or [
        {"produto": True, "rotulo_de_ia": True}, {"produto": False, "rotulo_de_ia": True}])
    assert ps.separar_passos("abrir; perfil:2") == [("abrir", ""), ("perfil", "2")]
    assert ps.fazer_passo(None, "perfil", "2") == (True, "2 vídeo(s) aberto(s): 1 com produto, 2 com o Rótulo de IA")
    assert ps.fazer_passo(None, "perfil", "")[0] and pedidos == [2, robo.VIDEOS_PARA_OLHAR]
    assert not ps.fazer_passo(None, "perfil", "9")[0] and not ps.fazer_passo(None, "perfil", "todos")[0]
    assert ps.recusa_da_madrugada([("perfil", "2")])

    def parou(d, quantos):
        raise robo.Parada("o vídeo da grade não abriu")
    monkeypatch.setattr(robo, "olhar_videos_do_perfil", parou)
    assert ps.fazer_passo(None, "perfil", "") == (False, "o vídeo da grade não abriu")


class CelularDoPlayProtect:
    """O celular com uma janela na tela: guarda onde o explorar tocou."""

    def __init__(self, botoes):
        self.botoes, self.toques = botoes, []

    def dump_hierarchy(self):
        nos = "".join(f'<node text="{texto}" class="android.widget.Button" clickable="true" '
                      f'bounds="[100,{200 + 100 * i}][500,{260 + 100 * i}]" />' for i, texto in enumerate(self.botoes))
        return f'<hierarchy><node class="android.widget.FrameLayout" bounds="[0,0][720,1280]">{nos}</node></hierarchy>'

    def click(self, x, y):
        self.toques.append((x, y))


@pytest.mark.parametrize("botoes, toque", [
    (["Cancelar", "Mais detalhes"], (300, 330)),
    (["Mais detalhes", "Instalar mesmo assim"], (300, 330)),
    (["OK", "Cancelar"], None),
    (["Enviar", "Não enviar"], None),
])
def test_aviso_do_play_protect_so_nos_botoes_combinados(botoes, toque):
    # P383 1: na instalação do ajudante do celular, o "Instalar mesmo assim" (antes do "Mais detalhes") e nada mais.
    d = CelularDoPlayProtect(botoes)
    assert ps.tocar_no_play_protect(d) == (1 if toque else 0)
    assert d.toques == ([toque] if toque else [])


def test_passo_do_ajudante_chama_o_celular_robo(monkeypatch):
    import celular_robo
    monkeypatch.setattr(celular_robo, "testar_o_ajudante", lambda: (True, "teste ok"))
    monkeypatch.setattr(celular_robo, "instalar_o_ajudante", lambda vigia=None: (True, "instalado"))
    assert ps.separar_passos("ajudante:instalar; ajudante:testar") == [("ajudante", "instalar"), ("ajudante", "testar")]
    assert ps.fazer_passo(None, "ajudante", "testar") == (True, "teste ok")
    assert ps.fazer_passo(None, "ajudante", "instalar") == (True, "instalado")
    assert ps.fazer_passo(None, "ajudante", "outra")[0] is False
    # De madrugada, o explorar não instala nada no celular (só os passos do Chrome do curso, P294 1).
    assert "ajudante" not in ps.PASSOS_DA_MADRUGADA
    assert ps.recusa_da_madrugada([("ajudante", "instalar")])


class CelularComJanela:
    def __init__(self):
        self.teclas = []

    def press(self, tecla):
        self.teclas.append(tecla)


@pytest.mark.parametrize("app, voltar", [("com.android.vending", True), ("com.android.chrome", False)])
def test_ajudante_que_nao_instala_guarda_a_tela_e_tira_so_a_janela_da_instalacao(monkeypatch, app, voltar):
    # A janela que a instalação deixou na frente tamparia a aula do curso: sai pela tecla voltar, sem escolher nada.
    import casos_robo
    import celular_robo
    import cursos_robo
    casos = []
    monkeypatch.setattr(celular_robo, "instalar_o_ajudante",
                        lambda vigia=None: (False, "não instalado: a instalação não terminou no prazo"))
    monkeypatch.setattr(casos_robo, "guardar", lambda d, *a, **k: casos.append(a))
    monkeypatch.setattr(cursos_robo, "app_da_frente", lambda d: app)
    d = CelularComJanela()
    ok, frase = ps.fazer_passo(d, "ajudante", "instalar")
    assert not ok and len(casos) == 1
    assert d.teclas == (["back"] if voltar else [])
    assert frase.endswith("pela tecla voltar") is voltar


# --- As amostras da conferência do produto (video_ia.yml, "conferencia-amostras") ---

def test_as_amostras_da_conferencia_mostram_o_que_a_ia_viu_em_cada_video(monkeypatch, tmp_path, capsys):
    # A mudança no pedido da conferência é vista antes de ir ao ar: o que os modelos bons respondem ao pedido de hoje, à comparação dos
    # quadros com a foto do anúncio e ao pedido em teste, nos cadernos guardados e nos próximos vídeos da fonte, no caso do Claude; no
    # log, só números.
    import caderno_da_edicao as caderno
    pasta, fonte, guardado = tmp_path / "caso", [], tmp_path / "cadernos" / "20270101-113743-assistente"
    pasta.mkdir()
    guardado.mkdir(parents=True)
    (guardado / caderno.DADOS).write_text(json.dumps({"produto": "Ralador Segredo"}), encoding="utf-8")
    (guardado / caderno.VIDEO).write_bytes(b"video")
    (guardado / caderno.FOTO).write_bytes(b"foto do ralador")
    monkeypatch.setattr(caderno, "PASTA", str(tmp_path / "cadernos"))
    for numero in range(6):
        (tmp_path / f"{numero}.mp4").write_bytes(b"video")
        fonte.append((str(numero), str(tmp_path / f"{numero}.mp4"),
                      "" if numero == 1 else f"https://s.shopee.com.br/{numero}", ""))
    monkeypatch.setattr(ps.casos_robo, "guardar", lambda *args, **opcoes: str(pasta))
    monkeypatch.setattr(ps.assistente, "candidatos_nao_usados", lambda qual: fonte)
    monkeypatch.setattr(ps, "anuncio_do_produto", lambda video: (
        {} if video["link"].endswith("/2") else {"foto": b"foto", "nome": "Manta Segredo"}))
    folhas = []
    monkeypatch.setattr(ps.videos, "folha_de_quadros",
                        lambda arquivo, destino, **mais: folhas.append(os.path.basename(destino)))
    # O 3º da fonte não abre; os dois pedidos dos quadros olham o vídeo desde o começo, e o em teste, com mais quadros, maiores.
    pedidos = []

    def quadros_do_video(arquivo, quantos=6, largura=480, editado=True):
        assert not editado
        return [] if arquivo.endswith("4.mp4") else [f"{os.path.basename(arquivo)} {numero} {largura}".encode() for numero in range(quantos)]
    monkeypatch.setattr(ps.apelacoes, "quadros_do_video", quadros_do_video)
    monkeypatch.setattr(ps.apelacoes, "lado_a_lado", lambda foto, quadro: foto + b" e " + quadro)

    def respondeu(modelo):
        assert ps.api_gemini._melhores.get().so_eles          # os leves ficam de fora da medição
        ps.api_gemini._anotar_quem_respondeu(modelo)

    async def comparar(quadros, foto, nome):
        # O vídeo de antes já está guardado: a amostra cortada pelo tempo da ação não perde o que fez (28/12/2026, às 5h48).
        assert not folhas or len(json.loads((pasta / "conferencia.json").read_text(encoding="utf-8"))) == len(folhas)
        respondeu("bom-1")
        return {"iguais": ["azul"], "diferentes": [] if quadros[0].startswith(b"0.mp4") else ["a franja"]}

    async def segunda_olhada(quadros, foto, nome, diferentes):
        assert diferentes == ["a franja"]
        respondeu("bom-2")
        return [("a franja", "a da foto é curta")] if "Ralador" in nome else []

    async def analisar(arquivo, prompt, imagens=None):
        assert imagens == [(b"foto do ralador" if "Ralador" in prompt else b"foto", "image/jpeg")]
        respondeu("bom-1")
        return None if arquivo.endswith("3.mp4") else json.dumps({"confere": True})

    async def gerar(prompt, imagens=None):
        pedidos.append((prompt, imagens))
        respondeu("bom-3")
        return json.dumps({"outro_produto": "Ralador" in prompt})
    monkeypatch.setattr(ps.apelacoes, "comparar", comparar)
    monkeypatch.setattr(ps.apelacoes, "segunda_olhada", segunda_olhada)
    monkeypatch.setattr(ps.api_gemini, "analisar_video_gemini", analisar)
    monkeypatch.setattr(ps.api_gemini, "gerar_texto_gemini", gerar)
    monkeypatch.setattr(ps, "CONFERENCIA_EM_TESTE", "a foto e o quadro de {nome}")
    # O sem link e o sem a foto do anúncio ficam de fora, e a conta da fonte para no máximo.
    assert ps.amostras_da_conferencia(maximo=3) == 0
    guardadas = json.loads((pasta / "conferencia.json").read_text(encoding="utf-8"))
    assert [(amostra["de_onde"], amostra["hoje"]["resposta"], (amostra["comparacao"]["resposta"] or {}).get("segunda"),
             amostra["em_teste"]["resposta"]) for amostra in guardadas] == [
        ("20270101-113743-assistente", {"confere": True}, [["a franja", "a da foto é curta"]], {"outro_produto": True}),
        ("fonte", {"confere": True}, [], {"outro_produto": False}), ("fonte", None, [], {"outro_produto": False}),
        ("fonte", {"confere": True}, None, None)]
    assert guardadas[0]["comparacao"]["modelos"] == ["bom-1", "bom-2"] and guardadas[1]["em_teste"]["modelos"] == ["bom-3"]
    assert pedidos[0] == ("a foto e o quadro de Ralador Segredo", [
        (f"foto do ralador e video.mp4 {numero} 720".encode(), "image/jpeg") for numero in (1, 3, 5, 7)])
    assert folhas == ["video_1.jpg", "video_2.jpg", "video_3.jpg", "video_4.jpg"]
    assert (pasta / "anuncio_1.jpg").read_bytes() == b"foto do ralador" and (pasta / "anuncio_4.jpg").read_bytes() == b"foto"
    log = capsys.readouterr().out
    assert ("Conferência de 4 vídeo(s): hoje, 0 de outro produto e 1 sem resposta; pelos quadros, 1 de outro produto e 1 sem resposta; em "
            "teste, 1 de outro produto e 1 sem resposta; os modelos: bom-1 7, bom-3 3, bom-2 2") in log
    assert "Segredo" not in log
