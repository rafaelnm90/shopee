"""mudancas_rafael.py: cada mudança do Claude vai ao privado com o antes e o depois, e o "volta N" a desfaz (P449 1)."""
import base64
import json
from datetime import datetime, timedelta
from types import SimpleNamespace

import checkup
import edicao_claude
import mudancas_rafael as mr
import pytest
from conftest import inserir, rodar
from fuso import fuso_horario

AGORA = datetime(2026, 12, 22, 15, 10, tzinfo=fuso_horario)
NOME = {"onde": "Achadinhos", "antes": "Porta Joias (Sem Ca", "depois": "Porta Joias & Cia",
        "porque": "o nome do anúncio saía cortado no meio.", "ver": "Central de Achadinhos"}


def test_a_mensagem_traz_o_antes_o_depois_e_como_desfazer():
    # Pedido do Rafael (22/12): "sempre me mostre o antes e o depois das mudanças"; quem concorda não responde nada.
    assert mr.nova(NOME, AGORA) == 1
    texto = mr.montar_aviso(mr.mudanca(1))
    assert texto.startswith("🔧 <b>Mudança 1: Achadinhos</b>")
    assert "<b>Antes:</b> Porta Joias (Sem Ca" in texto and "<b>Depois:</b> Porta Joias &amp; Cia" in texto
    assert "<b>Por quê:</b> o nome" in texto and "Central de Achadinhos" in texto
    assert "Se concorda, não precisa responder" in texto and "<b>volta 1</b>" in texto
    maior = mr.nova({parte: "x" * 5000 for parte in mr.TAMANHOS}, AGORA)
    assert len(mr.montar_aviso(mr.mudanca(maior))) < 4096
    with pytest.raises(ValueError):
        mr.nova(dict(NOME, antes=" "), AGORA)


def test_a_mudanca_avisada_antes_diz_a_hora_em_que_entra_no_ar():
    # Pedido do Rafael (26/12/2026, 23h03): "ser livre para tentar melhorar o que bem entender. Desde que me avise antes".
    assert mr.nova(dict(NOME, quando="hoje, por volta das 6h"), AGORA) == 1
    texto = mr.montar_aviso(mr.mudanca(1))
    assert "⏰ <b>Entra no ar:</b> hoje, por volta das 6h" in texto and "Se não quiser, responda <b>volta 1</b>" in texto
    assert "Entra no ar" not in mr.montar_aviso(dict(mr.mudanca(1), desfeita="2026-12-22 18:00:00"))
    assert mr.passa_do_limite(dict(NOME, quando="x" * 81)) == ["quando com 81 letras (máximo 80)"]


def test_a_tabela_de_antes_ganha_a_hora_sem_perder_nada():
    inserir("CREATE TABLE mudancas_rafael (id INTEGER PRIMARY KEY AUTOINCREMENT, onde TEXT, antes TEXT, depois TEXT, porque TEXT, "
            "ver TEXT, criada TEXT, mensagem INTEGER, resposta TEXT, respondida_em TEXT, quer_volta INTEGER DEFAULT 0, tratada TEXT, "
            "desfeita TEXT)")
    inserir("INSERT INTO mudancas_rafael (onde, antes, depois, porque, criada) VALUES ('Viral', 'a', 'b', 'c', '2026-12-22 10:00:00')")
    assert mr.mudanca(1)["onde"] == "Viral" and mr.mudanca(1)["quando"] is None
    assert mr.nova(dict(NOME, quando="hoje, às 6h"), AGORA) == 2 and mr.mudanca(2)["quando"] == "hoje, às 6h"


@pytest.mark.parametrize("texto, esperado", [
    ("volta 1", ([1], True)), ("Volta a 1", ([1], True)), ("volta a mudança 1, não gostei do horário", ([1], True)),
    ("desfaz 1", ([1], True)), ("quero que volte a 12", ([12], True)), ("volta 2 e 3", ([2, 3], True)),
    ("Voltar ao Menu Espião 🔙", None), ("volta para o horário das 18", None), ("P450 1", None), ("1", None),
    ("", None), (None, None),
])
def test_o_volta_n_solto_no_privado(texto, esperado):
    mr.nova(NOME, AGORA)
    assert mr.pedido(texto) == esperado


def test_o_que_ele_escreve_em_resposta_a_mensagem_vale_sem_o_numero():
    mr.nova(NOME, AGORA)
    mr._gravar(1, mensagem=501)
    assert mr.pedido("volta pfv", 501) == ([1], True)
    assert mr.pedido("volta para o horário das 18", 501) == ([1], True)
    assert mr.pedido("gostei, mas tira o emoji", 501) == ([1], False)
    assert mr.pedido("volta 7", 501) == ([7], True)                         # o número escrito vale mais
    assert mr.pedido("oi", 999) is None


def test_a_resposta_espera_o_claude_ate_ele_tratar(monkeypatch):
    import avisar_rafael
    mandados, editados = [], []
    monkeypatch.setattr(avisar_rafael, "mandar_texto", lambda texto, html=False: mandados.append(texto) or True)
    monkeypatch.setattr(avisar_rafael, "editar_texto",
                        lambda ident, texto, html=False, teclado=None: editados.append((ident, texto)) or True)
    mr.nova(NOME, AGORA)
    mr.nova(dict(NOME, onde="Viral"), AGORA)
    mr._gravar(1, mensagem=501)
    assert mr.linha_do_diagnostico().endswith("esperando: 0")
    assert mr.responder(1, "volta 1", True, AGORA)[0] == "anotada"
    assert "vai ler" in mr.responder(2, "tira o emoji", False, AGORA)[1]
    assert mr.esperando() == [(1, True), (2, False)]
    linha = mr.linha_do_diagnostico()
    assert linha.endswith("esperando: 2 | voltas pedidas: 1 | comentários: 2") and "emoji" not in linha
    assert mr.linha_do_diagnostico() in checkup.robo_agora(AGORA)            # lida em toda retomada do Claude
    assert mr.main(["desfeita", "1"]) == 0 and mr.main(["lida", "2"]) == 0
    assert mr.esperando() == [] and mandados == ["↩️ Mudança 1 desfeita: Achadinhos voltou a ser como antes."]
    assert editados[0][0] == 501 and "voltou a ser como antes" in editados[0][1]
    assert "<b>volta 1</b>" not in editados[0][1]
    assert "já foi desfeita" in mr.responder(1, "volta 1", True, AGORA)[1]
    assert mr.responder(9, "volta 9", True, AGORA) == ("nada", "Não achei a mudança 9. As mais novas: 2, 1.")
    assert mr.main(["desfeita", "9"]) == 1 and mr.main(["desfeita", "x"]) == 1


def test_a_lista_do_dia_so_com_mais_de_uma():
    mr.nova(NOME, AGORA - timedelta(days=1))
    mr.nova(NOME, AGORA)
    assert mr.lista_do_dia(AGORA) == []                                      # a única do dia já tem a mensagem dela
    mr.nova(dict(NOME, onde="Viral <x>", antes="palavra " * 30, depois="Sai curto. O resto fica na mensagem."), AGORA)
    (lista,) = mr.lista_do_dia(AGORA)
    assert "hoje (2)" in lista and "<b>1." not in lista and lista.endswith("<b>volta</b> e o número.")
    # A 1ª frase, ou até onde cabe, sempre numa palavra inteira.
    assert f"<b>3. Viral &lt;x&gt;</b>\nAntes: {('palavra ' * 13).strip()}…\nDepois: Sai curto.\n" in lista


def test_a_lista_do_dia_com_muitas_mudancas_vai_inteira_em_mais_de_uma_mensagem():
    # Em 22/12/2026 foram 21 no dia, e a lista viraria uma linha só, "as de número 1 a 21", sem dizer o que mudou.
    for numero in range(40):
        mr.nova(dict(NOME, onde=f"Lugar {numero}", antes="antes " * 40, depois="depois " * 40), AGORA)
    mensagens = mr.lista_do_dia(AGORA)
    assert 1 < len(mensagens) < 5 and all(len(m) <= mr.LETRAS_DA_MENSAGEM + 2 for m in mensagens)
    juntas = "\n".join(mensagens)
    assert all(juntas.count(f"<b>{n + 1}. Lugar {n}</b>") == 1 for n in range(40)) and juntas.count("volta</b>") == 1


def test_a_mudanca_viaja_cifrada_com_a_foto_e_os_videos(monkeypatch, tmp_path, capsys):
    # O repositório e os logs do Actions são públicos: no log, só o número.
    from cryptography.fernet import Fernet
    import avisar_rafael
    import registro_privado
    chave = Fernet.generate_key()
    monkeypatch.setenv(registro_privado.VARIAVEL_CHAVE, chave.decode())
    monkeypatch.setattr(registro_privado, "chave", lambda: chave)
    monkeypatch.setattr(mr, "PASTA_DOS_VIDEOS", str(tmp_path))
    ordem = []
    monkeypatch.setattr(avisar_rafael, "mandar_foto",
                        lambda caminho, legenda="": ordem.append(("foto", open(caminho, "rb").read(), legenda)) or True)
    monkeypatch.setattr(avisar_rafael, "mandar_video",
                        lambda caminho, legenda="": ordem.append(("vídeo", caminho, legenda)) or True)
    monkeypatch.setattr(avisar_rafael, "mandar_texto_com_id",
                        lambda texto, html=False, teclado=None: ordem.append(("texto", texto, html)) or 501)
    foto, arquivo = tmp_path / "lado.jpg", tmp_path / "mudanca.json"
    foto.write_bytes(b"\xff\xd8foto")
    (tmp_path / "a.mp4").write_bytes(b"v")
    arquivo.write_text(json.dumps(dict(NOME, videos={"antes": "../a.mp4", "depois": "sumiu.mp4"})), encoding="utf-8")
    assert mr.main(["cifrar", str(arquivo), str(foto)]) == 0
    cifrado = capsys.readouterr().out.strip()
    assert "Joias" not in cifrado
    assert mr.main(["nova", cifrado]) == 0
    saida = capsys.readouterr().out
    assert saida.strip() == "✅ Mudança 1 guardada e enviada ao Rafael."
    assert [o[0] for o in ordem] == ["foto", "vídeo", "texto"]                # o vídeo que não existe não segura o texto
    assert ordem[0][1] == b"\xff\xd8foto" and "à esquerda, o antes" in ordem[0][2]
    assert ordem[1][1:] == (str(tmp_path / "a.mp4"), "🔧 Mudança 1: o antes. É só uma amostra, não é para postar.")
    assert not (tmp_path / "a.mp4").exists() and mr.da_mensagem(501) == 1


def test_o_anexo_que_falha_nao_segura_o_texto_e_a_recusa_aparece(monkeypatch, capsys):
    from cryptography.fernet import Fernet
    import avisar_rafael
    import perguntas_rafael
    import registro_privado
    chave = Fernet.generate_key()
    monkeypatch.setattr(registro_privado, "chave", lambda: chave)

    def quebra(*_a, **_k):
        raise OSError("sem rede")
    monkeypatch.setattr(avisar_rafael, "mandar_foto", quebra)
    monkeypatch.setattr(avisar_rafael, "mandar_texto_com_id", lambda texto, html=False, teclado=None: None)
    cifrado = perguntas_rafael.cifrar(dict(NOME, foto=base64.b64encode(b"x").decode()), chave)
    assert mr.main(["nova", cifrado]) == 1
    assert "Mudança 1 guardada, mas o Telegram recusou" in capsys.readouterr().out
    assert mr.main(["nova", "torto"]) == 1 and mr.main([]) == 2


def test_o_cifrar_recusa_o_que_a_mensagem_cortaria(monkeypatch, tmp_path, capsys):
    from cryptography.fernet import Fernet
    import registro_privado
    monkeypatch.setenv(registro_privado.VARIAVEL_CHAVE, Fernet.generate_key().decode())
    arquivo, foto = tmp_path / "mudanca.json", tmp_path / "grande.jpg"
    arquivo.write_text(json.dumps(dict(NOME, antes="a" * 901, porque="")), encoding="utf-8")
    assert mr.main(["cifrar", str(arquivo)]) == 1
    saida = capsys.readouterr()
    assert saida.out == "" and "falta porque" in saida.err and "antes com 901 letras (máximo 900)" in saida.err
    arquivo.write_text(json.dumps(NOME), encoding="utf-8")
    foto.write_bytes(b"x" * 60_000)
    assert mr.main(["cifrar", str(arquivo), str(foto)]) == 1
    assert "foto menor" in capsys.readouterr().err
    monkeypatch.delenv(registro_privado.VARIAVEL_CHAVE)
    assert mr.main(["cifrar", str(arquivo)]) == 1


def _mensagem(bm, texto, resposta_a=None, tipo="private", de=None):
    respostas = []

    async def answer(resposta, **_k):
        respostas.append(resposta)
    return SimpleNamespace(text=texto, chat=SimpleNamespace(type=tipo), answer=answer, respostas=respostas,
                           from_user=SimpleNamespace(id=de or bm.ADMIN_ID),
                           reply_to_message=SimpleNamespace(message_id=resposta_a) if resposta_a else None)


def test_o_bot_anota_o_volta_n_e_chama_o_claude(bm, monkeypatch):
    chamadas = []
    monkeypatch.setattr(edicao_claude, "chamar_o_claude", lambda acao: chamadas.append(acao) or True)
    mr.nova(NOME, AGORA)
    mr._gravar(1, mensagem=501)
    assert bm._fala_de_uma_mudanca(_mensagem(bm, "volta 1")) == {"pedido_da_mudanca": ([1], True)}
    assert bm._fala_de_uma_mudanca(_mensagem(bm, "tira o emoji", 501)) == {"pedido_da_mudanca": ([1], False)}
    assert bm._fala_de_uma_mudanca(_mensagem(bm, "volta 1", tipo="supergroup")) is False
    assert bm._fala_de_uma_mudanca(_mensagem(bm, "volta 1", de=7)) is False
    assert bm._fala_de_uma_mudanca(_mensagem(bm, "Opções do Servidor")) is False
    mensagem = _mensagem(bm, "volta 1 e 8")
    rodar(bm.resposta_a_uma_mudanca(mensagem, ([1, 8], True)))
    assert "a mudança 1 (Achadinhos) vai voltar" in mensagem.respostas[0]
    assert "Não achei a mudança 8" in mensagem.respostas[0]
    assert chamadas == [mr.ACAO_DA_RESPOSTA] and mr.esperando() == [(1, True)]
    rodar(bm.resposta_a_uma_mudanca(_mensagem(bm, "volta 8"), ([8], True)))
    assert len(chamadas) == 1                                                # nada anotado: o Claude não é chamado


def test_a_lista_do_dia_sai_pelo_bot(bm, monkeypatch):
    enviados = []

    async def send_message(chat_id, texto, **k):
        enviados.append((chat_id, texto, k.get("parse_mode")))
    monkeypatch.setattr(bm.bot, "send_message", send_message)
    rodar(bm.mandar_as_mudancas_do_dia())
    assert enviados == []
    mr.nova(NOME)
    mr.nova(NOME)
    rodar(bm.mandar_as_mudancas_do_dia())
    assert enviados[0][0] == bm.ADMIN_ID and enviados[0][2] == "HTML" and "hoje (2)" in enviados[0][1]
