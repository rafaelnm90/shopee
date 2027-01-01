"""
O vídeo que já vem da origem cheio de defeitos é pulado (defeitos_da_origem). Pedido do Rafael de 27/12/2026, 22h36, do vídeo da piscina:
"Esse vídeo como está cheios de problemas eu pularia e não usaria esse vídeo".
"""
import os
from datetime import datetime
from types import SimpleNamespace

import pytest

import assistente_shopee_video as asv
import defeitos_da_origem as origem
import registro_processos
import videos
from conftest import consultar, inserir, rodar
from test_assistente_shopee_video import LEGENDA, _com_edicao, _fila


@pytest.fixture(autouse=True)
def ligado(monkeypatch):
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    monkeypatch.setattr(origem, "LIGADO", True)


def _vem_com(monkeypatch, **dos_videos):
    """O que cada vídeo tem, pelo começo do nome do arquivo: a largura das beiradas (px), a foto no alto e a fala cortada. As falas ouvidas."""
    ouvidas = []

    def de(arquivo, qual, sem):
        return next((dado.get(qual, sem) for nome, dado in dos_videos.items() if os.path.basename(arquivo).startswith(nome)), sem)

    def vem_cortada(arquivo):
        ouvidas.append(os.path.basename(arquivo))
        return de(arquivo, "fala", False)
    monkeypatch.setattr(origem.nitidez_do_video, "beirada_do", lambda arquivo: de(arquivo, "beirada", 2.4))
    monkeypatch.setattr(origem.tira_do_alto, "parada_no_alto", lambda arquivo: 0.2 if de(arquivo, "foto", False) else None)
    monkeypatch.setattr(origem.fala_cortada, "vem_cortada", vem_cortada)
    return ouvidas


def _video(nome="v.mp4"):
    with open(nome, "wb") as arquivo:
        arquivo.write(nome.encode())
    return nome


FRACA, FOTO, FALA = {"beirada": 5.2}, {"foto": True}, {"fala": True}


@pytest.mark.parametrize("tem, com_tempo, sem_tempo", [
    ({**FRACA, **FOTO, **FALA}, f"{origem.IMAGEM}, {origem.FOTO}", None), ({**FRACA, **FALA}, f"{origem.IMAGEM}, {origem.FALA}", None),
    ({**FOTO, **FALA}, f"{origem.FOTO}, {origem.FALA}", None),
    # Um defeito só, a edição conserta; a imagem muito fraca precisa de minutos para isso.
    (FRACA, "", origem.IMAGEM), (FOTO, "", ""), (FALA, "", ""), ({"beirada": 4.4}, "", ""), ({}, "", "")])
def test_dois_defeitos_ou_mais_tiram_o_video(monkeypatch, tem, com_tempo, sem_tempo):
    _vem_com(monkeypatch, v=tem)
    assert origem.porque_pular(_video()) == com_tempo
    assert origem.porque_pular(_video(), ha_tempo=False) == (com_tempo if sem_tempo is None else sem_tempo)


def test_a_fala_so_e_ouvida_com_um_defeito_ja_achado_e_cada_video_e_medido_uma_vez(monkeypatch):
    # O reconhecimento de voz é o que mais demora, e a maioria dos vídeos não tem defeito nenhum.
    ouvidas = _vem_com(monkeypatch, fraco=FRACA, dois={**FRACA, **FOTO})
    for nome in ("bom.mp4", "fraco.mp4", "dois.mp4"):
        origem.porque_pular(_video(nome))
    assert ouvidas == ["fraco.mp4"]
    origem.porque_pular("fraco.mp4")
    assert ouvidas == ["fraco.mp4"]
    # Com a imagem refeita, o arquivo novo é medido de novo: só o som é o mesmo.
    videos.mesmo_som("fraco.mp4", _video("fraco_nitido.mp4"))
    origem.porque_pular("fraco_nitido.mp4")
    assert ouvidas == ["fraco.mp4", "fraco_nitido.mp4"]


def test_o_registro_conta_os_defeitos_e_o_que_nao_da_para_medir_segue(monkeypatch):
    _vem_com(monkeypatch, v={**FRACA, **FALA}, um=FOTO)
    for nome in ("v.mp4", "um.mp4", "bom.mp4"):
        origem.porque_pular(_video(nome))
    monkeypatch.setattr(origem.tira_do_alto, "parada_no_alto", lambda _arquivo: 1 / 0)
    assert origem.porque_pular(_video("quebrado.mp4")) == ""
    assert [linha[2:4] for linha in registro_processos.sequencia("shopee_video", origem.PROCESSO, "2000-01-01 00:00:00")] == [
        (origem.PULADO, f"{origem.IMAGEM}, {origem.FALA}"), (origem.SEGUE, origem.FOTO), (origem.NENHUM, ""), (origem.NENHUM, "")]
    monkeypatch.setattr(origem, "LIGADO", False)
    assert origem.porque_pular("v.mp4") == ""


def _tres_na_fila():
    _fila(("bom", LEGENDA, "archive/bom.mp4", "2026-10-02 09:00"), ("fraco", LEGENDA, "archive/fraco.mp4", "2026-10-02 10:00"),
          ("cheio", LEGENDA, "archive/cheio.mp4", "2026-10-02 11:00"))


def _mandados():
    with asv.db.conexao() as con:
        return dict(con.execute("SELECT id_unico, status FROM shopee_video_enviados").fetchall())


@pytest.mark.parametrize("como, vai", [({"horario": datetime(2026, 12, 28, 18, 0)}, "fraco"), ({"na_hora": True}, "bom")])
def test_no_modo_assistente_o_cheio_de_defeitos_da_lugar_ao_proximo(monkeypatch, como, vai):
    # O do horário tem tempo de refazer a imagem fraca. No pedido na hora, ela fica na fonte, sem gastar a IA, e vai o outro.
    ias = []
    bot = _com_edicao(monkeypatch, [], ias)
    _vem_com(monkeypatch, cheio={**FRACA, **FOTO}, fraco=FRACA)
    _tres_na_fila()
    assert rodar(asv.preparar_e_enviar(bot, 42, **como)) in (asv.MANDADO_NO_PRIVADO, asv.ESPERANDO_O_CLAUDE)
    assert set(ias) == {f"archive/{vai}.mp4"}
    mandados = _mandados()
    assert mandados.pop("cheio") == "com_defeitos" and list(mandados) == [vai]
    assert consultar("SELECT motivo FROM shopee_video_enviados WHERE id_unico = 'cheio'") == (f"{origem.IMAGEM}, {origem.FOTO}",)
    # O robô também não pega o cheio de defeitos, e o de lado não conta como falha dele.
    with asv.db.conexao() as con:
        assert "cheio" in asv.fora_da_fonte_do_robo(con)
    assert consultar("SELECT COUNT(*), MAX(ok) FROM registro_processos WHERE processo = 'assistente: envio' AND resultado = ?",
                     asv.COM_DEFEITOS) == (1, None)


def test_so_com_imagem_fraca_na_fonte_o_pedido_na_hora_nao_fica_dando_voltas(monkeypatch):
    # O que fica na fonte voltaria em cada volta do mesmo pedido, até gastar as tentativas dele.
    bot, olhados = _com_edicao(monkeypatch, [], []), []
    _vem_com(monkeypatch, fraco=FRACA, cheio=FRACA, bom=FRACA)
    _tres_na_fila()
    preparar = asv._preparar_e_enviar

    async def anotando(bot, admin, video, *resto, **mais):
        olhados.append(video["id"])
        return await preparar(bot, admin, video, *resto, **mais)
    monkeypatch.setattr(asv, "_preparar_e_enviar", anotando)
    assert rodar(asv.preparar_e_enviar(bot, 42, na_hora=True)).startswith(asv.SEM_VIDEO_NO_ENVIO)
    assert sorted(olhados) == ["bom", "cheio", "fraco"] and _mandados() == {}


@pytest.mark.parametrize("ident, mais", [("a1", {"pedido": True}), ("comercial_1", {})])
def test_o_que_o_rafael_escolheu_e_o_comercial_do_servidor_nao_passam_pela_medida(monkeypatch, ident, mais):
    bot = _com_edicao(monkeypatch, [], [])
    _vem_com(monkeypatch, v={**FRACA, **FOTO})
    video = {"id": ident, "arquivo": _video(), "link": "https://s.shopee.com.br/abc", "nome": "Garrafa", **mais}
    with asv.tempfile.TemporaryDirectory() as pasta:
        assert rodar(asv._preparar_e_enviar(bot, 42, video, None, "viral", pasta, na_hora=True)) == asv.MANDADO_NO_PRIVADO


def test_os_rascunhos_do_robo_tambem_pulam(monkeypatch, tmp_path):
    import robo_shopee_video as robo
    _vem_com(monkeypatch, cheio={**FRACA, **FOTO}, fraco=FRACA)
    fila = [{"id": nome, "arquivo": _video(f"{nome}.mp4"), "de_video": False} for nome in ("cheio", "fraco")]
    monkeypatch.setattr(robo, "escolher_o_video", lambda *_a: (fila.pop(0), ""))
    monkeypatch.setattr(robo, "assinatura_do", lambda _video: "")
    monkeypatch.setattr(robo, "item_do_video", lambda _video: "1")
    monkeypatch.setattr(robo.ps, "nome_do_produto", lambda _video: "Garrafa")
    video, porque = robo.escolher_da_fonte({}, set(), None, set(), set(), ha_tempo=True)
    assert (video["id"], porque) == ("fraco", "")
    (pulado,) = robo.listar("pulado")
    assert pulado["id_video"] == "cheio" and pulado["motivo"] == f"{robo.COM_DEFEITOS}: {origem.IMAGEM}, {origem.FOTO}"
    assert robo.passo_do_motivo(pulado["motivo"]) == "defeitos da origem"


def test_sem_tempo_o_rascunho_deixa_o_de_imagem_muito_fraca_na_fonte(monkeypatch):
    # O Preparar 1 Agora ⚡ e o rascunho sem o vídeo separado antes não têm os minutos da nitidez: o fraco fica para outro horário, sem
    # ser marcado, e vai o próximo.
    import robo_shopee_video as robo
    _vem_com(monkeypatch, fraco=FRACA)
    fila, evitados = {"fraco": _video("fraco.mp4"), "bom": _video("bom.mp4")}, []

    def escolher(_config, evitar, *_a):
        evitados.append(list(evitar))
        nome = next(nome for nome in fila if nome not in evitar)
        return {"id": nome, "arquivo": fila[nome], "de_video": False}, ""
    monkeypatch.setattr(robo, "escolher_o_video", escolher)
    monkeypatch.setattr(robo, "assinatura_do", lambda _video: "")
    monkeypatch.setattr(robo, "item_do_video", lambda _video: "1")
    monkeypatch.setattr(robo.ps, "nome_do_produto", lambda _video: "Garrafa")
    video, porque = robo.escolher_da_fonte({}, ["de_antes"], None, set(), set())
    assert (video["id"], porque) == ("bom", "") and evitados == [["de_antes"], ["de_antes", "fraco"]]
    assert robo.listar("pulado") == []


@pytest.mark.parametrize("campeao, guarda", [({}, False), ({"pedido": True}, True)])
def test_a_busca_da_madrugada_nem_guarda_o_cheio_de_defeitos(monkeypatch, campeao, guarda):
    # O do produto que o Rafael pediu pelo link é baixado mesmo assim: ele está esperando.
    import videos_dos_campeoes as campeoes
    _vem_com(monkeypatch, campeao={**FRACA, **FOTO}, pedido={**FRACA, **FOTO})

    class Post:
        chat_id = -100

        async def download_media(self, file):
            return _video(file + ".mp4")
    monkeypatch.setattr(asv, "_cabe_no_tempo", lambda _arquivo: True)
    feito = rodar(campeoes._baixar(Post(), {"id": "1", "nome": "Garrafa", **campeao}))
    assert isinstance(feito, dict) if guarda else feito == campeoes.COM_DEFEITOS
    assert len(os.listdir(campeoes.PASTA)) == guarda


def test_a_conta_da_fila_diz_so_os_numeros(monkeypatch, capsys):
    import encurta_video
    _vem_com(monkeypatch, cheio={**FRACA, **FOTO}, fraco=FRACA, foto=FOTO)
    fila = [(_video(f"{nome}.mp4"), "https://s.shopee.com.br/abc") for nome in ("cheio", "fraco", "foto", "bom", "fora_do_limite")]
    monkeypatch.setattr(encurta_video, "_candidatos", lambda: [("sumiu.mp4", ""), (None, "")] + fila)
    monkeypatch.setattr(videos, "atraso_da_imagem", lambda arquivo: {"fraco.mp4": 0.133, "bom.mp4": 0.04}.get(arquivo, 0.0))
    assert origem.contar(4) == 0
    assert capsys.readouterr().out == (
        f"Vídeos medidos: 4; sem defeito: 1; {origem.IMAGEM}: 2; {origem.FOTO}: 2; {origem.FALA}: 0; pulados: 1, e no pedido na hora: 2; "
        "a imagem começa mais de 0,05 s depois do som em 1, o maior com 0.13 s\n")


def test_o_ritmo_de_cada_video_vai_num_caso_com_a_folha_dele(monkeypatch, tmp_path, capsys):
    # Antes de o ritmo de 24 dizer que um vídeo é de IA, o Claude olha os da fila um por um; no log, só números.
    import casos_robo
    import encurta_video
    import pack_de_videos
    import videos_dos_campeoes
    caso, do_pack = tmp_path / "caso", tmp_path / "pack"
    caso.mkdir()
    do_pack.mkdir()
    (do_pack / "segredo.mp4").write_bytes(b"video")
    monkeypatch.setattr(casos_robo, "guardar", lambda *args, **mais: str(caso))
    monkeypatch.setattr(encurta_video, "_candidatos", lambda: [(None, "")] + [(_video(f"{nome}.mp4"), "") for nome in ("ia", "filmado", "resto")])
    monkeypatch.setattr(pack_de_videos, "PASTA", str(do_pack))
    monkeypatch.setattr(videos_dos_campeoes, "PASTA", str(tmp_path / "sem_pasta"))
    monkeypatch.setattr(videos, "nasceu_a_24", lambda arquivo: arquivo.endswith("ia.mp4"))
    for nome in ("folha_de_quadros", "copia_leve"):
        monkeypatch.setattr(videos, nome, lambda arquivo, destino, **mais: open(destino, "wb").close())
    monkeypatch.setattr(origem.subprocess, "run", lambda comando, **mais: SimpleNamespace(stdout="{}"))
    assert origem.ver_o_ritmo(2) == 0
    assert sorted(os.listdir(caso)) == ["fonte_01_24.jpg", "fonte_01_24.json", "fonte_01_24.mp4", "fonte_02_30.jpg", "pack_01_30.jpg"]
    assert capsys.readouterr().out == "Nasceram a 24 quadros por segundo: fonte: 1 de 2; pack: 0 de 1; campeoes: 0 de 0\n"
