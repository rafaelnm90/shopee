"""O painel de escolhas da edição no grupo dos amigos (P440 1)."""
import pytest

import edicao_claude
import escolhas_da_edicao as escolhas


@pytest.fixture(autouse=True)
def sem_o_pack(monkeypatch):
    monkeypatch.setattr(edicao_claude, "pack_pode", lambda agora=None: False)


def test_o_painel_comeca_com_legenda_musica_e_fala_e_sem_narracao_no_aleatorio():
    assert escolhas.novas() == {"legenda": True, "narracao": False, "musica": True, "fala": True, "tom": "aleatorio"}
    assert escolhas.resumo(escolhas.novas()) == "Legenda: sim · Narração: não · Música: sim · Voz do vídeo: manter"


def test_cada_escolha_liga_e_desliga_e_o_estilo_so_vale_entre_os_que_aparecem():
    feitas = escolhas.aplicar(escolhas.novas(), "legenda")
    assert feitas["legenda"] is False and escolhas.aplicar(feitas, "legenda")["legenda"] is True
    assert escolhas.aplicar(feitas, "tom-zoeira")["tom"] == "zoeira"
    # O Pack sem os memes liberados (P436 3) e a ação que não existe não mudam nada.
    assert escolhas.aplicar(feitas, "tom-pack") == feitas and escolhas.aplicar(feitas, "outra") == feitas


def test_o_audio_novo_corta_a_fala_e_liga_a_musica_e_a_narracao_e_de_novo_desfaz():
    # Pedido do Rafael (21/12/2026, 11:4x): tirar o som original e ficar só com a música e a narração de IA.
    sem_musica = escolhas.aplicar(escolhas.novas(), "musica")
    novo = escolhas.aplicar(sem_musica, "novo")
    assert (novo["fala"], novo["narracao"], novo["musica"]) == (False, True, True) and escolhas.audio_novo(novo)
    desfeito = escolhas.aplicar(novo, "novo")
    assert (desfeito["fala"], desfeito["narracao"], desfeito["musica"]) == (True, False, True)
    assert not escolhas.audio_novo(desfeito)


def test_o_que_vai_ao_claude_e_o_que_veio_estragado_do_banco():
    assert escolhas.para_o_claude({"fala": False, "narracao": True}) == {
        "legenda": True, "narracao": True, "musica": True, "fala_original": "cortar"}
    assert escolhas.normalizar({"legenda": "sim", "tom": "outro"}) == escolhas.novas()


def test_os_botoes_marcam_as_escolhas_e_cabem_no_telegram():
    feitas = escolhas.aplicar(escolhas.aplicar(escolhas.novas(), "novo"), "tom-dinamico")
    teclado = escolhas.teclado(lambda acao: f"editor:op-{acao}:amigo_20261221-093546", feitas,
                               nao="editor:nao:amigo_20261221-093546")
    # Uma escolha por linha, com o nome inteiro: duas por linha, o fim do nome ficava cortado no celular (vídeo do
    # Rafael de 21/12/2026, 15:35).
    assert [[b.text for b in linha] for linha in teclado.inline_keyboard] == [
        ["💬 Legenda: Sim ✅"], ["🗣️ Narração de IA: Sim ✅"], ["🎵 Música de fundo: Sim ✅"], ["🔇 Voz do vídeo: Tirar"],
        ["✅ 🔄 Áudio novo: música + narração"], ["Normal 🎬", "Zoeira 😂", "✅ Dinâmico 🎥"],
        ["Aleatório 🎲"], ["✂️ Editar assim"], ["Não"]]
    assert all(len(b.callback_data.encode()) <= 64 for linha in teclado.inline_keyboard for b in linha)
    assert teclado.inline_keyboard[7][0].callback_data == "editor:op-ok:amigo_20261221-093546"
    # Os rótulos cabem numa linha do celular, também com a marca do escolhido.
    assert all(len(b.text) <= 34 for linha in teclado.inline_keyboard for b in linha)


def test_a_mensagem_do_painel_explica_cada_item():
    # Pedido do Rafael de 21/12/2026 (vídeo das 15:35): "entender cada item, o que é que faz".
    linhas = escolhas.explicacao().split("\n")
    assert len(linhas) == 5 and linhas[0] == "💬 <b>Legenda</b>: a fala escrita na tela, a do vídeo ou a da narração."
    assert linhas[1].endswith("nos vídeos em que ninguém fala, ou no lugar da voz do vídeo, quando ela sai.")
    assert linhas[3].startswith("🎙️ <b>Voz do vídeo</b>: manter ou tirar") and "<b>Áudio novo</b>" in linhas[4]
