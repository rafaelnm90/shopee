"""A foto, o nome e a bio do Perfil do Rafael na Shopee Vídeo, trocados pelo celular do robô (perfil_da_shopee)."""
import base64
import io
import json
from xml.sax.saxutils import escape

import pytest
from cryptography.fernet import Fernet
from PIL import Image

import db
import perfil_da_shopee as perfil
import registro_privado
import robo_shopee_video as robo
from conftest import consultar, inserir

NOME, BIO = "Nome Novo da Loja", "Linha um 🏠\nLinha dois\n⬇️ Linha três"


@pytest.fixture(autouse=True)
def _banco():
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")


def _foto(largura=400, altura=400):
    saida = io.BytesIO()
    Image.new("RGB", (largura, altura), (20, 64, 52)).save(saida, "PNG")
    return base64.b64encode(saida.getvalue()).decode()


@pytest.fixture
def chave(monkeypatch, tmp_path):
    monkeypatch.setattr(registro_privado, "CHAVE_ARQUIVO", str(tmp_path / "chave"))
    return registro_privado.chave()


def _cifrar(chave, dados):
    return Fernet(chave).encrypt(json.dumps(dados).encode()).decode()


def test_o_pedido_cifrado_fica_so_no_banco_e_o_log_diz_so_os_itens(chave, capsys):
    db.salvar_config(perfil.CHAVE, {"antes": {"nome": "O de antes"}})
    assert perfil.main(["guardar", _cifrar(chave, {"nome": NOME, "bio": BIO, "foto": _foto()})]) == 0
    guardado = db.ler_config(perfil.CHAVE, {})
    assert guardado["pedido"]["nome"] == NOME and guardado["pedido"]["bio"] == BIO and guardado["pedido"]["foto"]
    # O que já foi trocado antes não se perde.
    assert guardado["antes"] == {"nome": "O de antes"}
    dito = capsys.readouterr().out
    assert "foto, nome, bio" in dito and NOME not in dito and "Linha" not in dito


@pytest.mark.parametrize("dados, porque", [
    ({}, "sem nome, bio nem foto"), ({"nome": "x"}, "nome fora do tamanho"), ({"bio": "b" * 151}, "bio fora do tamanho"),
    ({"foto": "não é base64"}, "a foto não abre"), ({"foto": base64.b64encode(b"nada").decode()}, "a foto não abre"),
    ({"foto": _foto(400, 300)}, "não é quadrada"), ({"foto": _foto(100, 100)}, "tamanho errado"), (["lista"], "não é um JSON")])
def test_o_pedido_que_nao_serve_e_recusado_sem_dizer_o_dado(chave, capsys, dados, porque):
    assert perfil.main(["guardar", _cifrar(chave, dados)]) == 1
    assert porque in capsys.readouterr().out and not db.ler_config(perfil.CHAVE, {})


def test_o_texto_de_outra_chave_e_o_uso_errado(chave, capsys):
    assert perfil.main(["guardar", _cifrar(Fernet.generate_key(), {"nome": NOME})]) == 1
    assert "não abre com a chave" in capsys.readouterr().out
    assert perfil.main([]) == 2 == perfil.main(["outra", "x"])


# --- A troca no celular ---
def _no(caixa, texto="", classe="android.widget.TextView", desc="", clicavel=False, foco=False, pacote=perfil.ps.PACOTE):
    x1, y1, x2, y2 = caixa
    return (f'<node class="{classe}" package="{pacote}" text="{escape(texto, {chr(34): "&quot;", chr(10): " "})}" content-desc="{desc}" '
            f'resource-id="" clickable="{str(clicavel).lower()}" focused="{str(foco).lower()}" bounds="[{x1},{y1}][{x2},{y2}]" />')


class CelularDoPerfil:
    """A página Editar Perfil e a janela de cada linha, com os textos inventados: o toque na linha abre a janela, e o Salvar guarda."""

    def __init__(self, nome="Nome de Antes", bio="Antes 📱\nSegunda linha", salva=True, abre=True, escreve=True):
        self.valores, self.salva, self.abre, self.escreve = {"nome": nome, "bio": bio}, salva, abre, escreve
        self.janela, self.campo, self.tocados, self.salvos = None, "", [], []

    def _pagina(self):
        nos = [_no((126, 158, 426, 221), "Editar Perfil"), _no((461, 326, 619, 483), classe="android.widget.ImageView"),
               _no((467, 505, 509, 547), classe="android.widget.ImageView"), _no((520, 505, 614, 547), "Editar")]
        for item, rotulo, y in (("nome", "Nome Completo", 652), ("bio", "Bio", 779)):
            valor = perfil.ps.como_o_android_le(self.valores[item]).replace("\n", "\ufeff ")
            nos += [_no((53, y, 306, y + 42), rotulo), _no((673, y, 997, y + 42), valor)]
        nos += [_no((53, 1273, 162, 1315), "Celular"), _no((796, 1273, 997, 1315), "***********00"),
                _no((53, 1400, 141, 1442), "Email"), _no((516, 1400, 997, 1442), "x*****y@example.com")]
        return nos

    def dump_hierarchy(self):
        nos = self._pagina()
        if self.janela:
            titulo = {"nome": "Editar nome", "bio": "Editar Bio"}[self.janela]
            nos = [_no((434, 1236, 648, 1289), titulo), _no((56, 1373, 973, 1457), perfil.ps.como_o_android_le(self.campo),
                   "android.widget.EditText", foco=True), _no((486, 1533, 596, 1585), "Salvar")] + nos
        return "<hierarchy>" + "".join(nos) + "</hierarchy>"

    def click(self, x, y):
        self.tocados.append((x, y))
        if self.janela and (x, y) == (541, 1559):
            if self.salva:
                self.valores[self.janela] = self.campo
            self.salvos.append(self.janela)
            self.janela = None
        elif not self.janela and self.abre:
            self.janela = {673: "nome", 800: "bio"}.get(y)
            self.campo = self.valores.get(self.janela, "")

    def __call__(self, **_filtro):
        celular = self

        class Campo:
            exists = bool(celular.janela)

            @staticmethod
            def set_text(texto):
                if celular.escreve:
                    celular.campo = texto
        return Campo


@pytest.fixture
def no_perfil(monkeypatch):
    """O robô já na página Editar Perfil, sem espera, com os casos anotados."""
    casos = []
    monkeypatch.setattr(robo, "pausa", lambda _segundos: None)
    monkeypatch.setattr(robo, "ir_ao_perfil", lambda _d: None)
    monkeypatch.setattr(robo, "seguir", lambda _d, _caminho: None)
    monkeypatch.setattr(perfil.casos_robo, "guardar", lambda _d, acao, resultado, motivo, **_: casos.append((acao, resultado, motivo)))
    return casos


def _pedir(**campos):
    db.salvar_config(perfil.CHAVE, {"pedido": campos})


def test_o_nome_e_a_bio_sao_trocados_e_os_de_antes_ficam_guardados(no_perfil):
    _pedir(nome=NOME, bio=BIO)
    celular = CelularDoPerfil()
    assert perfil.trocar(celular) == {"nome": perfil.TROCADO, "bio": perfil.TROCADO}
    assert celular.valores == {"nome": NOME, "bio": BIO} and celular.salvos == ["nome", "bio"]
    assert db.ler_config(perfil.CHAVE, {})["antes"]["nome"] == "Nome de Antes"
    assert [resultado for _acao, resultado, _motivo in no_perfil] == ["antes", "depois"]
    # Só as linhas do nome e da bio e o Salvar: nunca o gênero, a identidade, o celular nem o e-mail.
    assert {y for _x, y in celular.tocados} == {673, 800, 1559}
    # O robô reconhece os vídeos do Rafael pelo nome novo e também pelo de antes.
    assert robo._da_conta(NOME) and robo._da_conta("Nome de Antes") and not robo._da_conta("Outra Pessoa")


def test_o_que_ja_esta_certo_nao_e_tocado(no_perfil):
    _pedir(nome=NOME, bio=BIO)
    celular = CelularDoPerfil(nome=NOME, bio=BIO)
    assert perfil.trocar(celular) == {"nome": perfil.JA_ESTAVA, "bio": perfil.JA_ESTAVA}
    assert not celular.tocados and "antes" not in db.ler_config(perfil.CHAVE, {})


def test_troca_so_o_item_pedido(no_perfil):
    _pedir(nome=NOME, bio=BIO)
    celular = CelularDoPerfil()
    assert perfil.trocar(celular, ("bio",)) == {"bio": perfil.TROCADO} and celular.valores["nome"] == "Nome de Antes"


@pytest.mark.parametrize("defeito, porque, salvos", [
    ({"abre": False}, "a janela do nome não abriu", []), ({"escreve": False}, "o campo do nome não ficou com o texto pedido", []),
    ({"salva": False}, "depois do Salvar, a página não mostrou o nome novo", ["nome"])])
def test_o_que_nao_sai_como_o_esperado_para_na_hora_com_o_caso(no_perfil, defeito, porque, salvos):
    _pedir(nome=NOME, bio=BIO)
    celular = CelularDoPerfil(**defeito)
    with pytest.raises(robo.Parada, match=porque):
        perfil.trocar(celular)
    # A bio nem é aberta, e o caso leva a tela para o Claude ver.
    assert celular.salvos == salvos and no_perfil[-1][1:] == ("parou", porque)
    assert consultar("SELECT resultado, ok FROM registro_processos WHERE processo = ?", perfil.PROCESSO)[0] == perfil.NAO_TROCOU


def test_sem_pedido_nada_e_aberto(no_perfil):
    with pytest.raises(robo.Parada, match="nenhum pedido"):
        perfil.trocar(CelularDoPerfil())
    assert not no_perfil


# --- A foto ---
def _imagem(cor, detalhe, lado=400):
    """Uma foto quadrada de uma cor com um detalhe de outra no meio, em bytes."""
    saida, imagem = io.BytesIO(), Image.new("RGB", (lado, lado), cor)
    imagem.paste(Image.new("RGB", (lado // 3, lado // 3), detalhe), (lado // 3, lado // 3))
    imagem.save(saida, "PNG")
    return saida.getvalue()


NOVA, VELHA = _imagem((20, 64, 52), (250, 250, 250)), _imagem((8, 8, 8), (212, 170, 80))
DE_OUTRA_COISA = _imagem((255, 240, 240), (90, 90, 90))


class CelularDaFoto(CelularDoPerfil):
    """O caminho da foto: o "Editar", a janela com Câmera e Galeria, o aviso das fotos, a grade, a foto inteira com o ✓ e, se for o
    caso, o corte."""

    def __init__(self, corte=None, grade=(NOVA, DE_OUTRA_COISA), sobe=True, visto="done_button", filtros=False, **outros):
        super().__init__(**outros)
        self.passo, self.foto, self.corte, self.grade, self.sobe, self.escolhida = "página", VELHA, corte, list(grade), sobe, None
        self.visto, self.filtros = visto, filtros

    def dump_hierarchy(self):
        app = perfil.ps.PACOTE
        def com_id(caixa, ident, texto="", classe="android.widget.ImageView"):
            return _no(caixa, texto, classe, clicavel=True).replace('resource-id=""', f'resource-id="{app}:id/{ident}"')
        if self.passo == "janela":
            nos = [_no((133, 1172, 269, 1298), "Câmera"), _no((133, 1298, 258, 1424), "Galeria")]
        elif self.passo == "aviso":
            nos = [_no((70, 1304, 538, 1430), "Não Permitir"), _no((541, 1304, 1010, 1430), "Permitir")]
        elif self.passo == "grade":
            nos = [com_id((147, 159, 933, 227), "title_text", "Galeria", "android.widget.TextView"),
                   com_id((959, 120, 1075, 267), "action"),
                   com_id((0, 267, 1080, 2252), "recycler_view", classe="androidx.recyclerview.widget.RecyclerView")]
            nos += [com_id((362 * vez, 278, 362 * vez + 355, 633), "image") for vez in range(len(self.grade))]
        elif self.passo == "inteira":
            # Os dois botões da foto inteira não têm texto nem descrição, só o id.
            nos = [com_id((0, 120, 1080, 2394), "browser", classe="android.widget.RelativeLayout"),
                   com_id((0, 120, 147, 267), "back_button", classe="android.widget.ImageButton"),
                   com_id((933, 120, 1080, 267), self.visto, classe="android.widget.ImageButton")]
        elif self.passo == "corte" and self.corte == "Cortar":
            # A tela do corte do app: o título tem a palavra do botão, e o ✓ da barra não tem texto nem descrição.
            nos = [com_id((5, 120, 121, 267), "home_btn", classe="android.widget.ImageButton"),
                   com_id((147, 159, 933, 227), "title_text", "Cortar", "android.widget.TextView"),
                   com_id((959, 120, 1075, 267), "action", classe="android.widget.ImageButton"),
                   com_id((0, 267, 1080, 2394), "origin_image")]
        elif self.passo == "corte":
            nos = [_no((800, 2290, 1000, 2350), self.corte)]
        elif self.passo == "filtros":
            # O editor do app, depois do corte: os quatro botões de cima são só desenhos, e os filtros têm nome.
            de_cima = {"back_button": (0, 126), "undo_button": (372, 498), "redo_button": (582, 708), "save_button": (954, 1080)}
            nos = [com_id((x0, 120, x1, 267), ident, classe="android.widget.ImageButton") for ident, (x0, x1) in de_cima.items()]
            nos += [_no((32, 2195, 192, 2231), "Original"), _no((215, 2195, 375, 2231), "Cantata")]
        else:
            return super().dump_hierarchy()
        return "<hierarchy>" + "".join(nos) + "</hierarchy>"

    def screenshot(self):
        tela = Image.new("RGB", (1080, 2520), (250, 250, 250))
        def por(foto, caixa):
            tela.paste(Image.open(io.BytesIO(foto)).resize((caixa[2] - caixa[0], caixa[3] - caixa[1])), caixa[:2])
        if self.passo == "grade":
            for vez, foto in enumerate(self.grade):
                por(foto, (362 * vez, 278, 362 * vez + 355, 633))
        elif self.passo == "página":
            por(self.foto, (461, 326, 619, 483))
        return tela

    def click(self, x, y):
        if self.passo == "página" and y != 526:
            return super().click(x, y)
        self.tocados.append((self.passo, x, y))
        if self.passo == "página":
            self.passo = "janela"
        elif self.passo == "janela":
            self.passo = {1361: "aviso"}.get(y, "câmera")
        elif self.passo == "aviso":
            self.passo = "grade" if x == 775 else "página"
        elif self.passo == "grade":
            self.escolhida, self.passo = self.grade[x // 362], "inteira"
        elif self.passo == "inteira":
            assert (x, y) == (1006, 193), "só o ✓, nunca o voltar"
            self.passo = "corte" if self.corte else "página"
        elif self.passo == "corte" and (self.corte != "Cortar" or (x, y) == (1017, 193)):
            self.passo = "filtros" if self.filtros else "página"
        elif self.passo == "filtros":
            assert (x, y) == (1017, 193), "só o ✓: nem o voltar, nem o desfazer, nem um filtro"
            self.passo = "página"
        if self.passo == "página" and self.escolhida and self.sobe:
            self.foto = self.escolhida


@pytest.fixture
def galeria(monkeypatch):
    postas, tiradas = [], []
    monkeypatch.setattr(perfil.ps, "por_foto_na_galeria", lambda _d, dados: postas.append(dados) or "busca_pela_foto_1.png")
    monkeypatch.setattr(perfil.ps, "tirar_foto_da_galeria", lambda _d, arquivo="": tiradas.append(arquivo))
    return postas, tiradas


@pytest.mark.parametrize("corte, filtros", [("Cortar", True), ("Cortar", False), ("Concluído", False), ("OK", False), (None, False)])
def test_a_foto_e_trocada_pela_galeria_do_app(no_perfil, galeria, corte, filtros):
    # Com os filtros, o caminho do Motorola em 27/12/2026, 22h22: a foto inteira, o corte e o editor, cada um com o seu ✓ sem nome.
    _pedir(foto=base64.b64encode(NOVA).decode(), nome=NOME)
    celular = CelularDaFoto(corte=corte, filtros=filtros)
    assert perfil.trocar(celular) == {"foto": perfil.TROCADO, "nome": perfil.TROCADO}
    assert celular.foto == NOVA and celular.valores["nome"] == NOME
    # A foto sai da galeria do celular no fim, e a câmera nunca é aberta.
    assert galeria == ([NOVA], ["busca_pela_foto_1.png"]) and ("janela", 201, 1235) not in celular.tocados


def test_o_arquivo_so_sai_da_galeria_depois_do_envio(no_perfil, galeria, monkeypatch):
    """O corte e o envio leem o arquivo da galeria: sem ele, o ✓ do corte não sai do lugar (27/12, 13h08, no Motorola)."""
    _pedir(foto=base64.b64encode(NOVA).decode())
    esperas = []
    monkeypatch.setattr(robo, "pausa", lambda segundos: esperas.append((segundos, list(galeria[1]))))
    celular = CelularDaFoto(corte="Cortar")
    assert perfil.trocar(celular) == {"foto": perfil.TROCADO} and celular.foto == NOVA
    assert [toque for toque in celular.tocados if toque[0] == "corte"] == [("corte", 1017, 193)]
    assert (perfil.ESPERA_DO_ENVIO, []) in esperas and galeria[1] == ["busca_pela_foto_1.png"]


def test_a_foto_que_a_pagina_perde_depois_do_envio_nao_conta_como_trocada(no_perfil, galeria, monkeypatch):
    _pedir(foto=base64.b64encode(NOVA).decode())
    celular = CelularDaFoto(corte="Cortar")
    monkeypatch.setattr(robo, "pausa",
                        lambda segundos: setattr(celular, "foto", VELHA) if segundos == perfil.ESPERA_DO_ENVIO else None)
    with pytest.raises(robo.Parada, match="a foto nova não ficou na página"):
        perfil.trocar(celular)


def test_a_foto_que_ja_esta_certa_nao_e_tocada(no_perfil, galeria):
    _pedir(foto=base64.b64encode(NOVA).decode())
    celular = CelularDaFoto()
    celular.foto = NOVA
    assert perfil.trocar(celular) == {"foto": perfil.JA_ESTAVA} and not celular.tocados and galeria == ([], [])


@pytest.mark.parametrize("defeito, porque", [
    ({"grade": (DE_OUTRA_COISA, NOVA)}, "a 1ª foto da galeria não é a pedida"), ({"grade": ()}, "a 1ª foto da galeria não é a pedida"),
    ({"corte": "Girar"}, "a tela depois da foto escolhida não tem um botão de confirmar conhecido"),
    ({"visto": "outro_botao"}, "a tela depois da foto escolhida não tem um botão de confirmar conhecido"),
    ({"sobe": False}, "a página não mostrou a foto nova")])
def test_a_foto_que_nao_sai_como_o_esperado_para_e_o_nome_nem_e_tocado(no_perfil, galeria, defeito, porque):
    _pedir(foto=base64.b64encode(NOVA).decode(), nome=NOME)
    celular = CelularDaFoto(**defeito)
    with pytest.raises(robo.Parada, match=porque):
        perfil.trocar(celular)
    # A foto de teste não fica na galeria, e o nome continua o de antes: o perfil nunca fica pela metade.
    assert galeria[1] == ["busca_pela_foto_1.png"] and celular.valores["nome"] == "Nome de Antes"


def test_o_botao_da_barra_de_cima_confirma_fora_da_galeria():
    def tela(titulo):
        nos = [_no((147, 159, 933, 227), titulo).replace('resource-id=""', f'resource-id="{perfil.ps.PACOTE}:id/title_text"'),
               _no((959, 120, 1075, 267), classe="android.widget.ImageButton", clicavel=True).replace(
                   'resource-id=""', f'resource-id="{perfil.ps.PACOTE}:id/action"')]
        return "<hierarchy>" + "".join(nos) + "</hierarchy>"
    # Na galeria, o botão de cima é a câmera; na tela do corte, o de confirmar.
    assert perfil.botao_de_confirmar(tela("Galeria")) is None
    assert perfil.botao_de_confirmar(tela("Mover e dimensionar")) == (1017, 193)
    # O título com a palavra de um botão nunca é o botão.
    assert perfil.botao_de_confirmar(tela("Cortar")) == (1017, 193)


def test_o_passo_do_explorar_troca_e_diz_so_os_itens(no_perfil, galeria):
    ps = perfil.ps
    _pedir(foto=base64.b64encode(NOVA).decode(), nome=NOME, bio=BIO)
    assert ps.separar_passos("perfil-novo; perfil-novo:nome,bio") == [("perfil-novo", ""), ("perfil-novo", "nome,bio")]
    celular = CelularDaFoto()
    feito, dito = ps.fazer_passo(celular, "perfil-novo", "nome, bio")
    assert feito and dito == "nome: trocado; bio: trocado" and celular.foto == VELHA
    feito, dito = ps.fazer_passo(celular, "perfil-novo", "")
    assert feito and dito == "foto: trocado; nome: já estava; bio: já estava" and celular.foto == NOVA
    # O que não é daqui nunca é trocado, e o passo que para diz o porquê, sem nenhum dado.
    assert ps.fazer_passo(celular, "perfil-novo", "e-mail") == (False, "perfil-novo troca só foto, nome, bio")
    _pedir(nome="Outro Nome Ainda")
    celular.abre = False
    assert ps.fazer_passo(celular, "perfil-novo", "") == (False, "a janela do nome não abriu")
    # De madrugada, o celular é só do curso.
    assert ps.recusa_da_madrugada([("perfil-novo", "")])
