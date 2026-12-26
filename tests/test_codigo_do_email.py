"""O código do site do curso lido no Gmail do celular do robô (codigo_do_email) e escrito no login (cursos_robo)."""
from datetime import datetime, timedelta
from types import SimpleNamespace as N

import pytest

import codigo_do_email as ce
import cursos_robo
from conftest import consultar

AGORA = datetime(2026, 12, 25, 16, 33, tzinfo=ce.fuso_horario)
CORPO = ("Olá, tudo bem? Copie e cole o código de autenticação abaixo para verificar o seu acesso.\n\n 402913\n\n"
         "O código expira em 15 minutos.")


def _linha(texto, y=600, altura=220, clicavel="true"):
    return (f'<node package="{ce.PACOTE_DO_GMAIL}" class="android.view.ViewGroup" clickable="{clicavel}" content-desc="{texto}" '
            f'bounds="[0,{y}][1080,{y + altura}]" />')


def _aviso(texto, chegou, pacote=ce.PACOTE_DO_GMAIL):
    return (f"  NotificationRecord(0x0a1b2c: pkg={pacote} user=UserHandle{{0}} id=123456 tag=null)\n    mCreationTimeMs="
            f"{int(chegou.timestamp() * 1000)}\n    extras={{\n      android.title=String (Escola)\n      android.appInfo=ApplicationInfo "
            f"(778899)\n      android.bigText=SpannableString ({texto})\n    }}\n")


PESQUISAR = (f'<node package="{ce.PACOTE_DO_GMAIL}" class="android.widget.TextView" clickable="false" text="Pesquisar no e-mail" '
             'bounds="[160,150][800,250]" />')


class Celular:
    """O celular com o Gmail: as notificações, as telas (a caixa de entrada, a busca e o e-mail aberto) e o que foi tocado."""

    def __init__(self, avisos="", caixa="", aberto="", achados="", sincroniza=""):
        self.avisos, self.caixa, self.aberto, self.achados, self.sincroniza = avisos, caixa, aberto, achados, sincroniza
        self.na_frente, self.toques, self.teclas, self.comandos, self.puxadas = "site", [], [], [], 0

    def shell(self, partes):
        self.comandos.append(partes)
        if "android.intent.action.SEARCH" in partes:
            self.na_frente = "achados"
        return N(output=self.sincroniza if partes == ["dumpsys", "content"] else self.avisos)

    def app_start(self, pacote, stop=False):
        self.na_frente = "caixa" if pacote == ce.PACOTE_DO_GMAIL and stop else "site"

    def dump_hierarchy(self):
        telas = {"caixa": self.caixa, "aberto": self.aberto, "achados": self.achados}
        return f"<hierarchy>{telas.get(self.na_frente, '')}</hierarchy>"

    def click(self, x, y):
        self.toques.append((x, y))
        self.na_frente = "busca" if (x, y) == (480, 200) else "aberto"

    def press(self, tecla):
        self.teclas.append(tecla)
        self.na_frente = "achados" if tecla == "enter" else "caixa"

    def window_size(self):
        return 1080, 2400

    def swipe(self, *_a):
        self.puxadas += 1


def _ler(celular):
    return ce.ler(celular, AGORA - timedelta(minutes=1), pausa=lambda s: None, agora=lambda: AGORA)


@pytest.mark.parametrize("texto, codigo", [
    (CORPO, "402913"), ("Seu código: 402913.", "402913"), ("Código 402913 às 16:32", "402913"), ("Seu pedido 402913 saiu", ""),
    ("código do pedido 20261225402913", ""), ("O código vence em 25/12/2026", ""), ("", ""), (None, "")])
def test_o_codigo_e_o_de_seis_numeros_depois_da_palavra(texto, codigo):
    assert ce.codigo_no_texto(texto) == codigo


def test_o_codigo_vem_da_notificacao_que_acabou_de_chegar():
    velho, novo = AGORA - timedelta(minutes=9), AGORA - timedelta(seconds=20)
    celular = Celular(_aviso(CORPO.replace("402913", "111222"), velho) + _aviso("O código é 333444", novo, "com.outro.app")
                      + _aviso(CORPO, novo))
    assert _ler(celular) == ("402913", ce.PELA_NOTIFICACAO)
    assert celular.na_frente == "site" and celular.toques == []
    assert celular.comandos[0][-2:] == ["--package", ce.PACOTE_DO_GMAIL]          # só as do Gmail


def test_sem_a_notificacao_abre_so_o_email_do_codigo():
    outras = _linha("Banco, Fatura do cartão 998877, 16:33", 300) + _linha("Escola, Seu código de acesso, 14:05", 900)
    celular = Celular(caixa=outras + _linha("Escola, Código de autenticação, Olá, tudo bem?, 16:32", 600), aberto=_linha(CORPO))
    assert _ler(celular) == ("402913", ce.PELO_APLICATIVO)
    assert celular.toques == [(540, 710)] and celular.teclas == ["back"]
    # Com o número já na linha, nada é aberto.
    celular = Celular(caixa=_linha("Escola, Seu código é 402913, 16:32"))
    assert _ler(celular) == ("402913", ce.PELO_APLICATIVO) and celular.toques == []


def test_o_email_que_foi_para_outra_aba_sai_da_busca():
    """No login do curso guardado 2, em 25/12/2026, às 16h33, o e-mail não apareceu na aba Principal, a que o Gmail abre."""
    celular = Celular(caixa=PESQUISAR + _linha("Banco, Fatura, 16:33"),
                      achados=PESQUISAR + _linha("Escola, Código de autenticação, Olá, 16:32", 700), aberto=_linha(CORPO))
    assert _ler(celular) == ("402913", ce.PELO_APLICATIVO)
    assert celular.toques == [(480, 200), (540, 810)] and celular.teclas == ["enter", "back"]
    assert ["input", "text", ce.BUSCA] in celular.comandos and "in:anywhere" in ce.BUSCA
    # O campo sem o texto, achado pelo nome dele no aplicativo; e, sem campo nenhum na tela (o Motorola, 25/12/2026, às 19h58), o pedido
    # de busca do Android.
    for campo, toques in ((PESQUISAR.replace('text="Pesquisar no e-mail"', 'resource-id="com.google.android.gm:id/open_search_bar"'), 2), ("", 1)):
        celular = Celular(caixa=campo + _linha("Banco, Fatura, 16:33"), achados=_linha("Escola, Seu código é 402913, 16:32", 700))
        assert _ler(celular) == ("402913", ce.PELO_APLICATIVO) and len(celular.toques) == toques - 1
    assert celular.comandos[-1] == ce.BUSCA_PELO_ANDROID and celular.comandos[-1][-1] == "in:anywhere codigo newer_than:1d"


def test_sem_o_email_diz_por_que_so_em_contagens():
    conta = (f'<node package="{ce.PACOTE_DO_GMAIL}" content-desc="Fez login como Fulano outro@exemplo.com Conta e configurações." '
             'bounds="[900,150][1040,250]" />')
    celular = Celular(caixa=PESQUISAR + conta + _linha("Escola, Código de autenticação, 14:05")
                      + _linha("Escola, Código, 24 de dez.", 900) + _linha("Banco, Fatura, 16:33", 1200), achados=PESQUISAR,
                      sincroniza="Data connected: true\nAuto sync: u0=false, \nMemory low: false")
    codigo, porque = ce.ler(celular, AGORA - timedelta(minutes=1), pausa=lambda s: None, agora=lambda: AGORA, login="aluno@exemplo.com")
    assert codigo == "" and celular.puxadas and celular.toques == [(480, 200)]
    conta_certa = "a conta do Gmail é a do login:"
    assert porque == (f"{ce.SEM_O_EMAIL} (3 linha(s) lida(s), a mais nova há 0 min, 1 de depois do login, 2 com a palavra código; "
                      f"{conta_certa} não; na busca, 0 linha(s) lida(s), 0 de depois do login, 0 com a palavra código; {conta_certa} "
                      "não deu para ver; o celular sincroniza sozinho: não)")
    # A caixa parada no tempo se vê pela linha mais nova, sem dizer qual é.
    for linhas, dito in ((_linha("Escola, 14:05"), "há 2 h"), (_linha("Escola, 15:40"), "há 53 min"), (_linha("Escola, 24 de dez."), "de outro dia")):
        assert f"a mais nova {dito}," in ce._o_que_se_viu(f"<hierarchy>{linhas}</hierarchy>", AGORA, AGORA, "")
    assert ce._sincroniza_sozinho(Celular()) == "não deu para ver"
    assert ce._sincroniza_sozinho(Celular(sincroniza="Auto sync: u0=true, ")) == "sim"
    assert ce._a_conta(f"<hierarchy>{conta}</hierarchy>", "OUTRO@exemplo.com") == "sim"
    assert _ler(Celular()) == ("", ce.GMAIL_NAO_ABRIU)


def test_as_novidades_do_gmail_aberto_pela_1a_vez_saem_pelo_botao_delas():
    novidades = "".join(f'<node package="{ce.PACOTE_DO_GMAIL}" text="{dito}" clickable="true" bounds="{lugar}" />' for dito, lugar in (
        ("Entendi", "[400,2000][680,2100]"), ("Adicionar outro endereço de e-mail", "[0,900][1080,1000]")))
    celular = Celular(caixa=novidades, aberto=_linha("Escola, Seu código é 402913, 16:32"))
    assert _ler(celular) == ("402913", ce.PELO_APLICATIVO) and celular.toques == [(540, 2050)]


def test_o_email_do_codigo_que_abre_sem_o_numero():
    celular = Celular(caixa=_linha("Escola, Código de autenticação, 16:32"), aberto=_linha("Carregando"))
    assert _ler(celular) == ("", ce.SEM_O_NUMERO) and celular.teclas == ["back"]


# --- No login do curso ---

class LoginComOsDoisFatores:
    """O login do curso guardado 2, como na tela do Motorola de 25/12/2026, às 16h33: a senha e, depois dela, o código."""

    def __init__(self, certo="402913", so_pelo_botao=False, de_novo=False):
        self.tela, self.foco, self.teclado, self.certo, self.so_pelo_botao = "senha", None, False, certo, so_pelo_botao
        self.escritos, self.toques, self.teclas, self.de_novo = [], [], [], de_novo

    def dump_hierarchy(self):
        campos = {"senha": '<node class="android.widget.EditText" hint="E-mail" focused="%s" bounds="[70,700][1010,800]" />'
                           '<node class="android.widget.EditText" password="true" focused="%s" bounds="[70,900][1010,1000]" />'
                           % (str(self.foco == "email").lower(), str(self.foco == "senha").lower()),
                  "codigo": '<node class="android.widget.TextView" text="Autenticação de 2 fatores" bounds="[105,414][976,495]" />'
                            '<node class="android.widget.TextView" text="Antes de prosseguir, informe o código de 6 dígitos que enviamos '
                            'para seu e-mail." bounds="[105,532][976,645]" />'
                            '<node class="android.widget.EditText" focused="%s" bounds="[105,687][777,797]" />'
                            % str(self.foco == "codigo").lower()
                            + ('' if self.teclado else '<node class="android.widget.Button" text="Verificar" clickable="true" '
                                                       'bounds="[105,815][330,918]" />')
                            + ('<node class="android.widget.Button" text="Clique aqui para receber novamente" clickable="true" '
                               'bounds="[105,1009][693,1070]" />' if self.de_novo else "")}
        teclado = '<node package="com.google.android.inputmethod.latin" class="q" bounds="[0,1700][1080,2394]" />' if self.teclado else ""
        return f"<hierarchy>{campos.get(self.tela, '')}{teclado}</hierarchy>"

    def click(self, x, y):
        self.toques.append((x, y))
        if self.tela == "senha":
            self.foco = "email" if y < 850 else "senha"
        elif self.tela == "codigo" and y < 800:
            self.foco, self.teclado = "codigo", True
        elif self.tela == "codigo" and not self.teclado and y < 1000:
            self._conferir()

    def escrever(self, texto):
        self.escritos.append((self.foco, texto))

    def _conferir(self):
        if self.escritos[-1] == ("codigo", self.certo):
            self.tela = "dentro"

    def press(self, tecla):
        self.teclas.append(tecla)
        if tecla == "back":
            self.teclado = False
        elif self.tela == "senha":
            self.tela, self.foco = "codigo", None
        elif not self.so_pelo_botao:
            self._conferir()


@pytest.fixture
def entrar(bm, monkeypatch):
    """O login do curso 1 da lista, com o Gmail de mentira."""
    feito = N(codigo=("402913", ce.PELA_NOTIFICACAO), casos=[], desde=[])

    def ler(_d, desde, _pausa, login):
        feito.desde.append(desde)
        assert login == "aluno@exemplo.com"
        return feito.codigo
    monkeypatch.setattr(ce, "ler", ler)
    monkeypatch.setattr(cursos_robo, "trazer_o_chrome", lambda *_a: "")
    monkeypatch.setattr(cursos_robo, "guardar_o_caso", lambda *caso: feito.casos.append(caso[1:]))
    monkeypatch.setattr(cursos_robo, "curso_guardado", lambda _n: ({"login": "aluno@exemplo.com", "senha": "segredo"}, 1))
    feito.no = lambda celular: cursos_robo.entrar_no_curso(celular, lambda d, texto: d.escrever(texto), lambda *_a: None,
                                                           pausa=lambda s: None, numero=1)
    return feito


def test_o_site_que_pede_o_codigo_depois_da_senha_o_recebe_do_gmail(entrar):
    celular = LoginComOsDoisFatores()
    assert entrar.no(celular) == (True, "login feito, com o código do e-mail") and celular.tela == "dentro"
    assert celular.escritos == [("email", "aluno@exemplo.com"), ("senha", "segredo"), ("codigo", "402913")]
    assert consultar("SELECT resultado, detalhe FROM registro_processos ORDER BY rowid DESC") == ("código do e-mail", ce.PELA_NOTIFICACAO)
    assert abs(entrar.desde[0] - datetime.now(ce.fuso_horario)) < timedelta(minutes=2)
    # O Enter que não basta: o teclado, que cobre o botão, fecha, e o Verificar é tocado.
    celular = LoginComOsDoisFatores(so_pelo_botao=True)
    assert entrar.no(celular)[0] is True and celular.teclas[-1] == "back" and celular.toques[-1] == (217, 866)


def test_sem_o_codigo_ou_com_ele_recusado_o_login_para_e_diz_por_que(entrar):
    entrar.codigo = ("", ce.SEM_O_EMAIL)
    celular = LoginComOsDoisFatores()
    assert entrar.no(celular) == (False, f"{cursos_robo.PEDIU_O_CODIGO}, e {ce.SEM_O_EMAIL}")
    assert [campo for campo, _texto in celular.escritos] == ["email", "senha"] and len(entrar.casos) == 1
    entrar.codigo = ("999999", ce.PELO_APLICATIVO)
    assert entrar.no(LoginComOsDoisFatores()) == (False, "o código do e-mail não passou")
    # O código nunca vai ao registro.
    assert consultar("SELECT COUNT(*) FROM registro_processos WHERE detalhe LIKE '%999999%'") == (0,)


def test_o_codigo_que_nao_chega_e_pedido_de_novo_uma_vez(entrar, monkeypatch):
    # 25/12/2026, 19h58: o site disse que mandou, e nada chegou no Gmail do Motorola. A tela dele tem o "receber novamente".
    respostas = [("", "nada chegou"), ("402913", ce.PELO_APLICATIVO)]
    monkeypatch.setattr(ce, "ler", lambda _d, desde, _pausa, login: respostas.pop(0))
    celular = LoginComOsDoisFatores(de_novo=True)
    assert entrar.no(celular) == (True, "login feito, com o código do e-mail") and (399, 1039) in celular.toques
    assert consultar("SELECT detalhe FROM registro_processos ORDER BY rowid DESC") == (f"{ce.PELO_APLICATIVO}, no 2º envio",)
    respostas += [("", "nada chegou"), ("", "nem na 2ª")]
    celular = LoginComOsDoisFatores(de_novo=True)
    assert entrar.no(celular) == (False, f"{cursos_robo.PEDIU_O_CODIGO}, e nada chegou; no 2º envio, nem na 2ª")
    assert celular.toques.count((399, 1039)) == 1 and respostas == []


def test_a_pagina_do_curso_com_busca_e_a_palavra_codigo_nao_e_a_do_codigo(entrar):
    pagina = ('<hierarchy><node class="android.widget.EditText" hint="Buscar" bounds="[70,300][1010,400]" />'
              '<node class="android.widget.TextView" text="Aula 3: o código da oferta" bounds="[70,500][1010,600]" /></hierarchy>')
    assert cursos_robo._pediu_o_codigo_depois(N(dump_hierarchy=lambda: pagina), lambda s: None) is False
