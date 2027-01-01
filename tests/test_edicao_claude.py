"""edicao_claude: o caminho dos vídeos até o Claude (a skill de edição, P421 1) e de volta, com o prazo da P422 1."""
import json
import os
import shutil
import subprocess
from datetime import datetime, timedelta

import pytest
from cryptography.fernet import Fernet

import edicao_claude
import videos
from fuso import fuso_horario

AGORA = datetime(2026, 12, 20, 10, 0, tzinfo=fuso_horario)
# O ffprobe de verdade, guardado antes do de mentira, para o teste com o ffmpeg da máquina.
DIMENSOES, DURACAO = videos.dimensoes, videos.duracao


def _bruto(tmp_path, nome="bruto.mp4", conteudo=b"video do flow"):
    caminho = tmp_path / nome
    caminho.write_bytes(conteudo)
    return str(caminho)


def _video(caminho, tamanho="360x640"):
    """O editado de mentira: o ffprobe de mentira lê o tamanho escrito nele (em pé por padrão)."""
    caminho.write_bytes(tamanho.encode("ascii"))
    return str(caminho)


def _fichas(pasta, *nomes, **respostas):
    """A revisão dos vídeos da pasta (fichas.json), respondida agora: todas as perguntas ou só as de respostas."""
    ficha = respostas or {qual: f"palmilha: vi no vídeo pronto, {pergunta}" for qual, pergunta in edicao_claude.PERGUNTAS_DA_FICHA.items()}
    (pasta / edicao_claude.ARQUIVO_DAS_FICHAS).write_text(json.dumps({nome: ficha for nome in nomes}), encoding="utf-8")


@pytest.fixture(autouse=True)
def ffprobe_de_mentira(monkeypatch):
    """O CI roda sem o ffmpeg: o tamanho vem do arquivo de mentira, e a duração é de 8 s."""
    async def dimensoes(caminho, timeout=None):
        try:
            largura, altura = open(caminho, "rb").read().decode("ascii").split("x")
            return int(largura), int(altura)
        except (OSError, ValueError, UnicodeDecodeError):
            return None, None

    monkeypatch.setattr(edicao_claude.videos, "dimensoes", dimensoes)
    monkeypatch.setattr(edicao_claude.videos, "duracao", lambda caminho, timeout=30: 8.0)


@pytest.fixture
def chave(monkeypatch):
    import registro_privado
    valor = Fernet.generate_key()
    monkeypatch.setattr(registro_privado, "chave", lambda: valor)
    return valor


def test_o_nome_da_pasta_vem_do_id_sem_nada_que_saia_da_pasta():
    assert edicao_claude.nome_da_pasta("ia:2026-12-19") == "ia_2026-12-19"
    assert edicao_claude.nome_da_pasta("../../etc") == "etc"
    assert edicao_claude.nome_da_pasta("") == "" and edicao_claude.nome_da_pasta(None) == ""
    assert edicao_claude.nome_da_pasta(":::") == ""


def test_o_video_guardado_espera_o_claude_ate_24_h_depois_de_pronto(tmp_path):
    # P422 1: o prazo conta de quando o vídeo ficou pronto no Flow, não de quando foi guardado.
    pronto = AGORA - timedelta(hours=2)
    assert edicao_claude.guardar("ia:2026-12-20", edicao_claude.VIDEO_DE_IA, _bruto(tmp_path), foto=b"foto",
                                 dados={"nome": "Climatizador"}, pronto_em=pronto, agora=AGORA)
    pasta = os.path.join(edicao_claude.PASTA, "ia_2026-12-20")
    assert sorted(os.listdir(pasta)) == ["bruto.mp4", "dados.json", "foto.jpg"]
    with open(os.path.join(pasta, "dados.json"), encoding="utf-8") as arquivo:
        dados = json.load(arquivo)
    assert dados["id"] == "ia:2026-12-20" and dados["tipo"] == "video_ia" and dados["nome"] == "Climatizador"
    assert edicao_claude.esperando() == ["ia_2026-12-20"]
    assert edicao_claude.vez("ia:2026-12-20", AGORA) == edicao_claude.ESPERANDO
    assert edicao_claude.vez("ia:2026-12-20", pronto + timedelta(hours=23, minutes=59)) == edicao_claude.ESPERANDO
    assert edicao_claude.vez("ia:2026-12-20", pronto + timedelta(hours=24)) == edicao_claude.PASSOU_DO_PRAZO
    # O que não foi guardado fica fora do caminho: vai como hoje.
    assert edicao_claude.vez("ia:2026-12-21", AGORA) == edicao_claude.FORA_DO_CAMINHO


def test_o_pack_so_entra_comprado_e_fora_da_faixa_da_suspensao(tmp_path, monkeypatch):
    # P435 1: os memes do pacote só depois da compra, e parados enquanto a conta está na faixa da suspensão (6 pontos
    # ou mais na Saúde do Vídeo), até os pontos zerarem. Cada vídeo guardado leva o pack_pode ao Claude.
    import apelacoes_shopee_video
    monkeypatch.setattr(edicao_claude, "PACK_COMPRADO", False)
    assert edicao_claude.pack_pode(AGORA) is False
    monkeypatch.setattr(edicao_claude, "PACK_COMPRADO", True)
    pontos = {"valor": 0}
    monkeypatch.setattr(apelacoes_shopee_video, "pontos_de_agora", lambda estado=None, agora=None: pontos["valor"])
    assert edicao_claude.pack_pode(AGORA) is True
    pontos["valor"] = apelacoes_shopee_video.PONTOS_DA_SUSPENSAO
    assert edicao_claude.pack_pode(AGORA) is False
    pontos["valor"] = apelacoes_shopee_video.PONTOS_DA_SUSPENSAO - 1
    assert edicao_claude.guardar("ia:2026-12-20", edicao_claude.VIDEO_DE_IA, _bruto(tmp_path), agora=AGORA)
    with open(os.path.join(edicao_claude.PASTA, "ia_2026-12-20", "dados.json"), encoding="utf-8") as arquivo:
        assert json.load(arquivo)["pack_pode"] is True

    def quebrado(estado=None, agora=None):
        raise ValueError("sem leitura")

    # Sem como ler os pontos, o pack fica de fora.
    monkeypatch.setattr(apelacoes_shopee_video, "pontos_de_agora", quebrado)
    assert edicao_claude.pack_pode(AGORA) is False


def test_o_botao_do_pack_so_aparece_com_os_memes_liberados(monkeypatch):
    # P436 3: sem os memes liberados (o pacote ainda não chegou, ou a conta na faixa da suspensão), os botões são o
    # Normal, a Zoeira e o Aleatório; com eles, os 4. A explicação da pergunta fala só dos botões que aparecem.
    monkeypatch.setattr(edicao_claude, "PACK_COMPRADO", False)
    tons = edicao_claude.tons_que_aparecem()
    assert list(tons) == ["normal", "zoeira", "dinamico", "aleatorio"]
    assert edicao_claude.explicacao_dos_tons(tons) == (
        "Normal 🎬: a edição de antes, sem zoeira. Zoeira 😂: com humor. Dinâmico 🎥: uma cena nova a cada frase, com "
        "passagens de cinema. Aleatório 🎲: o Claude escolhe.")
    monkeypatch.setattr(edicao_claude, "PACK_COMPRADO", True)
    monkeypatch.setattr(edicao_claude, "pack_pode", lambda agora=None: False)
    assert list(edicao_claude.tons_que_aparecem()) == ["normal", "zoeira", "dinamico", "aleatorio"]
    monkeypatch.setattr(edicao_claude, "pack_pode", lambda agora=None: True)
    tons = edicao_claude.tons_que_aparecem()
    assert list(tons) == ["normal", "zoeira", "dinamico", "pack", "aleatorio"]
    assert "Pack de memes 🎭: com os memes do pack." in edicao_claude.explicacao_dos_tons(tons)
    assert edicao_claude.nome_do_tom("pack") == "Pack de memes 🎭" and edicao_claude.nome_do_tom("outro") == ""
    # O Dinâmico 🎥 (P437 1): mais um estilo, no sorteio e nos botões.
    assert edicao_claude.nome_do_tom("dinamico") == "Dinâmico 🎥"


def test_sem_o_video_nada_e_guardado(tmp_path):
    assert not edicao_claude.guardar("ia:2026-12-20", edicao_claude.VIDEO_DE_IA, str(tmp_path / "nao_existe.mp4"))
    assert not edicao_claude.guardar("", edicao_claude.VIDEO_DE_IA, _bruto(tmp_path))
    assert not edicao_claude.guardar("ia:2026-12-20", "outro tipo", _bruto(tmp_path))
    assert edicao_claude.esperando() == []


def test_ida_e_volta_cifradas_so_com_o_editado_de_quem_espera(tmp_path, chave):
    edicao_claude.guardar("ia:2026-12-19", edicao_claude.VIDEO_DE_IA, _bruto(tmp_path, "a.mp4"),
                          pronto_em=AGORA - timedelta(days=1, hours=1), agora=AGORA)
    edicao_claude.guardar("ia:2026-12-20", edicao_claude.VIDEO_DE_IA, _bruto(tmp_path, "b.mp4"), foto=b"foto",
                          dados={"nome": "Climatizador"}, pronto_em=AGORA, agora=AGORA)
    texto = edicao_claude.cifrado(agora=AGORA)
    assert texto.startswith("gAAAAA") and "Climatizador" not in texto
    # O Claude abre no scratchpad: do mais velho para o mais novo, só bruto, foto e dados, e o número da exportação.
    nomes, numero = edicao_claude.abrir(texto, chave.decode("ascii"), str(tmp_path / "aberto"))
    assert nomes == ["ia_2026-12-19", "ia_2026-12-20"] and numero == "20261220-100000"
    assert sorted(os.listdir(tmp_path / "aberto" / "ia_2026-12-20")) == ["bruto.mp4", "dados.json", "foto.jpg"]

    editados = tmp_path / "editados_do_claude"
    editados.mkdir()
    _video(editados / "ia_2026-12-20.mp4")
    _video(editados / "ia_2026-12-19.mp4", tamanho="640x360")   # deitado: não serve
    _video(editados / "ninguem_espera.mp4")
    volta, _nomes, _avisos = edicao_claude.cifrar_editados(str(editados), chave.decode("ascii"))
    contagem = edicao_claude.receber(volta, agora=AGORA)
    assert contagem == {"recebidos": 1, "recusados": 1, "sem_quem_espere": 1, "nao_deu": 0, "opcoes": 0}
    assert edicao_claude.vez("ia:2026-12-20", AGORA) == edicao_claude.EDITADO
    assert edicao_claude.editado("ia:2026-12-20").endswith("ia_2026-12-20.mp4")
    assert edicao_claude.vez("ia:2026-12-19", AGORA) == edicao_claude.PASSOU_DO_PRAZO
    # O que já voltou não vai de novo ao Claude.
    assert edicao_claude.esperando() == ["ia_2026-12-19"]
    # Nada do produto no registro: só os rótulos fixos.
    import db
    with db.conexao() as conexao:
        linhas = conexao.execute("SELECT processo, resultado, detalhe FROM registro_processos").fetchall()
    linhas = [tuple(linha) for linha in linhas]
    assert ("edição do Claude: volta", "editado pelo Claude", "video_ia") in linhas
    assert ("edição do Claude: volta", "editado recusado", "não está em pé") in linhas
    assert all("Climatizador" not in str(linha) for linha in linhas)


def test_o_antes_e_o_depois_de_uma_mudanca_vem_no_pacote_de_volta(tmp_path, chave, monkeypatch):
    # P449 1: a mudança de vídeo mostra os dois vídeos ao Rafael. Eles vêm no pacote dos editados, sem ninguém esperando
    # por eles, e ficam na pasta das mudanças até a mensagem levá-los; os esquecidos saem.
    import mudancas_rafael
    pasta = tmp_path / "mudancas"
    pasta.mkdir()
    monkeypatch.setattr(mudancas_rafael, "PASTA_DOS_VIDEOS", str(pasta))
    velho = pasta / "mudanca_velha.mp4"
    velho.write_bytes(b"x")
    os.utime(velho, (AGORA.timestamp() - 4 * 86400,) * 2)
    editados = tmp_path / "editados"
    editados.mkdir()
    _video(editados / "mudanca_4_antes.mp4")
    _video(editados / "mudanca_4_depois.mp4", tamanho="640x360")          # o deitado também serve
    (editados / "mudanca_4_quebrado.mp4").write_bytes(b"nada")
    volta, nomes, _avisos = edicao_claude.cifrar_editados(str(editados), chave.decode("ascii"))
    assert len(nomes) == 3
    contagem = edicao_claude.receber(volta, agora=AGORA)
    assert contagem == {"recebidos": 2, "recusados": 1, "sem_quem_espere": 0, "nao_deu": 0, "opcoes": 0}
    assert sorted(os.listdir(pasta)) == ["mudanca_4_antes.mp4", "mudanca_4_depois.mp4"]


def test_o_recorte_feito_a_mao_vem_no_pacote_de_volta(tmp_path, chave, monkeypatch, capsys):
    # A foto do campeão que o servidor não consegue recortar sozinho: o Claude recorta à mão e manda as duas partes.
    import comercial_da_foto
    chegaram = {}

    def guardar(item, partes):
        chegaram[item] = partes
        return item == "11111"
    monkeypatch.setattr(comercial_da_foto, "guardar_o_recorte", guardar)
    monkeypatch.setenv("REGISTRO_ADMINS_CHAVE", chave.decode("ascii"))
    editados = tmp_path / "editados"
    editados.mkdir()
    for item in ("11111", "22222"):
        for parte in ("png", "json"):
            (editados / f"recorte_{item}.{parte}").write_bytes(f"{item} {parte}".encode())
    volta = tmp_path / "editados.zip.cifrado"
    assert edicao_claude.main(["cifrar", str(editados), str(volta)]) == 0
    saida = capsys.readouterr().out
    assert "0 editado(s) e 0 aviso(s), mais 2 recorte(s) de campeão, cifrado(s)" in saida and "11111" not in saida
    contagem = edicao_claude.receber(volta.read_text(encoding="ascii"), agora=AGORA)
    assert contagem == {"recebidos": 1, "recusados": 1, "sem_quem_espere": 0, "nao_deu": 0, "opcoes": 0}
    assert chegaram["11111"] == {"png": b"11111 png", "json": b"11111 json"}
    # Sem uma das partes, o pacote nem é feito.
    (editados / "recorte_22222.json").unlink()
    assert edicao_claude.main(["cifrar", str(editados), str(volta)]) == 1
    assert "falta uma das partes de um recorte" in capsys.readouterr().out


def test_o_pacote_de_ida_cabe_no_limite_e_o_resto_vai_na_proxima(tmp_path, monkeypatch):
    monkeypatch.setattr(edicao_claude, "MAXIMO_DO_PACOTE", 30)
    edicao_claude.guardar("ia:1", edicao_claude.VIDEO_DE_IA, _bruto(tmp_path, "a.mp4", b"x" * 20),
                          pronto_em=AGORA - timedelta(hours=3), agora=AGORA)
    edicao_claude.guardar("ia:2", edicao_claude.VIDEO_DE_IA, _bruto(tmp_path, "b.mp4", b"y" * 20),
                          pronto_em=AGORA, agora=AGORA)
    dados, nomes = edicao_claude.pacote()
    # O 1º vai sempre, mesmo maior que o limite; o 2º fica para a próxima.
    assert nomes == ["ia_1"] and dados
    edicao_claude.largar("ia:1")
    assert edicao_claude.pacote()[1] == ["ia_2"]
    edicao_claude.largar("ia:2")
    assert edicao_claude.pacote() == (b"", [])


def test_largar_e_a_faxina_nao_deixam_nada_acumular(tmp_path, chave):
    edicao_claude.guardar("ia:velho", edicao_claude.VIDEO_DE_IA, _bruto(tmp_path, "a.mp4"),
                          agora=AGORA - timedelta(days=4))
    edicao_claude.guardar("ia:novo", edicao_claude.VIDEO_DE_IA, _bruto(tmp_path, "b.mp4"), agora=AGORA)
    os.makedirs(edicao_claude.PASTA_DOS_EDITADOS, exist_ok=True)
    with open(os.path.join(edicao_claude.PASTA_DOS_EDITADOS, "sem_pasta.mp4"), "wb") as arquivo:
        arquivo.write(b"x")
    assert edicao_claude.faxina(AGORA) == 2
    assert edicao_claude.esperando() == ["ia_novo"]
    assert os.listdir(edicao_claude.PASTA_DOS_EDITADOS) == []
    editados = tmp_path / "volta"
    editados.mkdir()
    _video(editados / "ia_novo.mp4")
    edicao_claude.receber(edicao_claude.cifrar_editados(str(editados), chave.decode("ascii"))[0], agora=AGORA)
    edicao_claude.largar("ia:novo")
    assert not edicao_claude.guardado("ia:novo") and not edicao_claude.editado("ia:novo")
    assert edicao_claude.vez("ia:novo", AGORA) == edicao_claude.FORA_DO_CAMINHO


def test_o_video_do_rafael_volta_deitado_e_espera_30_dias(tmp_path, chave, monkeypatch):
    # O editor pelo bot (P428 1): o vídeo dele pode voltar deitado e com até 10 min, e nunca passa do prazo de 24 h
    # (sempre espera o Claude, P422 1); só a faxina o tira, depois de 30 dias. O de IA deitado continua recusado.
    edicao_claude.guardar("rafael_1", edicao_claude.VIDEO_DO_RAFAEL, _bruto(tmp_path, "r.mp4"),
                          dados={"pedido": "corta as pausas"}, agora=AGORA - timedelta(days=20))
    edicao_claude.guardar("ia:1", edicao_claude.VIDEO_DE_IA, _bruto(tmp_path, "i.mp4"), agora=AGORA)
    assert edicao_claude.faxina(AGORA) == 0 and edicao_claude.esperando() == ["rafael_1", "ia_1"]
    monkeypatch.setattr(edicao_claude.videos, "duracao", lambda caminho, timeout=30: 300.0)
    editados = tmp_path / "volta"
    editados.mkdir()
    _video(editados / "rafael_1.mp4", tamanho="1920x1080")
    _video(editados / "ia_1.mp4", tamanho="1920x1080")
    contagem = edicao_claude.receber(edicao_claude.cifrar_editados(str(editados), chave.decode("ascii"))[0],
                                     agora=AGORA)
    # O de IA cai na duração de 5 min (até 3) antes de chegar ao "não está em pé"; o do Rafael entra.
    assert contagem == {"recebidos": 1, "recusados": 1, "sem_quem_espere": 0, "nao_deu": 0, "opcoes": 0}
    assert edicao_claude.editado("rafael_1") and not edicao_claude.editado("ia:1")
    assert edicao_claude._maximo_do_editado(edicao_claude.VIDEO_DO_RAFAEL) < 50 * 1024 * 1024
    # Onze dias depois: a pasta dele (31 dias, com o editado junto) e a do vídeo de IA (11 dias, passa dos 3).
    assert edicao_claude.faxina(AGORA + timedelta(days=11)) == 2
    assert not edicao_claude.guardado("rafael_1")


def test_a_volta_com_outra_chave_nao_entra(tmp_path, chave):
    edicao_claude.guardar("ia:1", edicao_claude.VIDEO_DE_IA, _bruto(tmp_path), agora=AGORA)
    editados = tmp_path / "volta"
    editados.mkdir()
    _video(editados / "ia_1.mp4")
    outra = Fernet.generate_key().decode("ascii")
    with pytest.raises(Exception):
        edicao_claude.receber(edicao_claude.cifrar_editados(str(editados), outra)[0])
    assert edicao_claude.vez("ia:1", AGORA) == edicao_claude.ESPERANDO


def test_linha_de_comando(tmp_path, chave, capsys, monkeypatch):
    import registro_privado
    edicao_claude.guardar("ia:2026-12-20", edicao_claude.VIDEO_DE_IA, _bruto(tmp_path), agora=AGORA)
    assert edicao_claude.main(["contar"]) == 0 and capsys.readouterr().out.strip() == "1"
    assert edicao_claude.main(["cifrado"]) == 0
    ida = tmp_path / "videos.zip.cifrado"
    ida.write_text(capsys.readouterr().out.strip())
    monkeypatch.setenv(registro_privado.VARIAVEL_CHAVE, chave.decode("ascii"))
    assert edicao_claude.main(["ler", str(ida), str(tmp_path / "abertos")]) == 0
    saida = capsys.readouterr().out
    assert "1 vídeo(s)" in saida and "Exportação " in saida and "comecei" in saida
    numero = saida.split("Exportação ")[1].split(":")[0]
    assert edicao_claude.main(["comecei", numero]) == 0
    assert capsys.readouterr().out.strip() == "Começados: 1 vídeo(s) da exportação."
    editados = tmp_path / "editados_do_claude"
    editados.mkdir()
    _video(editados / "ia_2026-12-20.mp4")
    _fichas(editados, "ia_2026-12-20")
    volta = tmp_path / "editados.zip.cifrado"
    assert edicao_claude.main(["cifrar", str(editados), str(volta)]) == 0
    assert "1 editado(s)" in capsys.readouterr().out
    assert edicao_claude.main(["receber", str(volta)]) == 0
    assert capsys.readouterr().out.strip() == ("Editados recebidos: 1; recusados: 0; sem quem espere: 0; o Claude não "
                                               "pôde fazer: 0; opções da edição: 1.")    # o nome da abertura
    assert edicao_claude.main(["contar"]) == 0 and capsys.readouterr().out.strip() == "0"
    # Sem a chave no ambiente do Claude, nem lê nem cifra.
    monkeypatch.delenv(registro_privado.VARIAVEL_CHAVE)
    assert edicao_claude.main(["ler", str(ida), str(tmp_path / "outra")]) == 1
    assert edicao_claude.main([]) == 2


def test_o_editado_de_verdade_passa_pelo_ffprobe(tmp_path, chave, monkeypatch):
    # Com o ffmpeg na máquina (o servidor tem; o CI não), a conferência de verdade: o vídeo em pé entra, o deitado não.
    if not shutil.which("ffmpeg"):
        return
    monkeypatch.setattr(videos, "dimensoes", DIMENSOES)
    monkeypatch.setattr(videos, "duracao", DURACAO)
    for nome in ("ia:1", "ia:2"):
        edicao_claude.guardar(nome, edicao_claude.VIDEO_DE_IA, _bruto(tmp_path, f"{nome[-1]}.mp4"), agora=AGORA)
    editados = tmp_path / "volta"
    editados.mkdir()
    for nome, tamanho in (("ia_1", "360x640"), ("ia_2", "640x360")):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                        f"color=c=0x3060a0:size={tamanho}:rate=10:duration=1", "-pix_fmt", "yuv420p",
                        str(editados / f"{nome}.mp4")], check=True)
    contagem = edicao_claude.receber(edicao_claude.cifrar_editados(str(editados), chave.decode("ascii"))[0])
    assert contagem == {"recebidos": 1, "recusados": 1, "sem_quem_espere": 0, "nao_deu": 0, "opcoes": 0}


def _arquivo(caminho, conteudo, quando):
    with open(caminho, "wb") as arquivo:
        arquivo.write(conteudo)
    os.utime(caminho, (quando, quando))
    return caminho


def test_o_teste_guarda_o_video_do_flow_mais_novo_com_a_foto_e_o_robo_nao_o_usa(bm):
    # P424 1: com o robô pausado pelo curso, nenhum vídeo de IA espera o Claude. O teste do caminho guarda o vídeo do
    # Flow mais novo do servidor como se esperasse a edição, com a foto do anúncio e o que o Flow anotou dele; o que
    # tem a foto ao lado vem na frente, porque a capa e a miniatura do robô saem dela.
    import db
    import flow_shopee_video
    assert edicao_claude.guardar_o_teste(agora=AGORA) == ""
    assert edicao_claude.main(["teste"]) == 1
    pasta = flow_shopee_video.PASTA
    os.makedirs(pasta, exist_ok=True)
    _arquivo(os.path.join(pasta, "producao_2026-12-14.mp4"), b"video velho", 1)
    _arquivo(os.path.join(pasta, "producao_2026-12-14.jpg"), b"foto velha", 1)
    amostra = _arquivo(os.path.join(pasta, "amostra.mp4"), b"video da amostra", 2)
    _arquivo(os.path.join(pasta, "amostra.jpg"), b"foto da amostra", 2)
    _arquivo(os.path.join(pasta, "video_3.mp4"), b"sem foto", 3)
    db.salvar_config(flow_shopee_video.CHAVE, {"amostra": {"arquivo": amostra, "nome": "Climatizador", "fala": "Fala",
                                                           "formato": "tv", "numero": 9}})
    nome = edicao_claude.guardar_o_teste(agora=AGORA)
    assert nome == "teste_2026-12-20T1000"
    pasta_do_teste = os.path.join(edicao_claude.PASTA, nome)
    assert open(os.path.join(pasta_do_teste, "bruto.mp4"), "rb").read() == b"video da amostra"
    assert open(os.path.join(pasta_do_teste, "foto.jpg"), "rb").read() == b"foto da amostra"
    with open(os.path.join(pasta_do_teste, "dados.json"), encoding="utf-8") as arquivo:
        dados = json.load(arquivo)
    assert (dados["tipo"], dados["nome"], dados["fala"], dados["formato"]) == ("teste", "Climatizador", "Fala", "tv")
    assert "numero" not in dados
    assert edicao_claude.esperando() == [nome]
    # O robô nunca usa o teste: o vídeo de IA do dia segue fora do caminho.
    assert edicao_claude.vez("ia:2026-12-20", agora=AGORA) == edicao_claude.FORA_DO_CAMINHO


def test_a_amostra_do_teste_vai_ao_privado_com_o_corpo_do_claude_e_o_teste_sai(tmp_path, monkeypatch):
    # P424 1: com o editado de volta, a amostra monta o vídeo como o robô faria (o corpo do Claude com a capa, a seta,
    # a miniatura e a chamada por cima, com o Rótulo de IA), manda só ao privado do Rafael e tira o teste do caminho.
    # O teste que ainda espera fica, e o vídeo de IA do robô nunca vira amostra.
    import avisar_rafael
    import edicao_video
    bruto = _bruto(tmp_path)
    foto = tmp_path / "foto.jpg"
    foto.write_bytes(b"foto do anuncio")
    assert edicao_claude.guardar("teste:2026-12-20T1000", edicao_claude.TESTE, bruto, str(foto),
                                 {"nome": "Climatizador"}, agora=AGORA)
    assert edicao_claude.guardar("teste:2026-12-20T1001", edicao_claude.TESTE, bruto, agora=AGORA)
    assert edicao_claude.guardar("ia:2026-12-20", edicao_claude.VIDEO_DE_IA, bruto, agora=AGORA)
    os.makedirs(edicao_claude.PASTA_DOS_EDITADOS, exist_ok=True)
    corpo = _video(tmp_path / "x.mp4")
    shutil.move(corpo, os.path.join(edicao_claude.PASTA_DOS_EDITADOS, "teste_2026-12-20T1000.mp4"))
    corpo = os.path.join(edicao_claude.PASTA_DOS_EDITADOS, "teste_2026-12-20T1000.mp4")
    _video(tmp_path / "ia.mp4")
    shutil.move(str(tmp_path / "ia.mp4"), os.path.join(edicao_claude.PASTA_DOS_EDITADOS, "ia_2026-12-20.mp4"))
    chamadas, mandados = [], []

    def editar(video, foto_do_anuncio, destino, produto="", **opcoes):
        chamadas.append((video, foto_do_anuncio, produto, opcoes))
        with open(destino, "wb") as arquivo:
            arquivo.write(b"video final")
        return "", "Editor 2", ""

    def mandar(caminho, legenda=""):
        mandados.append((open(caminho, "rb").read(), legenda))
        return True

    monkeypatch.setattr(edicao_video, "editar_para_postar", editar)
    monkeypatch.setattr(avisar_rafael, "mandar_video", mandar)
    assert edicao_claude.amostra_do_teste(agora=AGORA) == {"mandadas": 1, "esperando": 1, "falhas": 0}
    (video, foto_do_anuncio, produto, opcoes), = chamadas
    assert video.endswith("bruto.mp4") and foto_do_anuncio == b"foto do anuncio" and produto == "Climatizador"
    assert opcoes["corpo_da_skill"] == corpo and opcoes["rotulo_de_ia"] is True
    assert mandados == [(b"video final", edicao_claude.LEGENDA_DO_TESTE)]
    assert not edicao_claude.guardado("teste:2026-12-20T1000") and not os.path.exists(corpo)
    assert edicao_claude.guardado("teste:2026-12-20T1001") and edicao_claude.vez("ia:2026-12-20") == "editado"


def test_a_amostra_do_teste_que_nao_sai_fica_para_outra_vez(tmp_path, monkeypatch):
    # O envio recusado (ou a edição que não sai) conta como falha, e o teste fica no caminho para a próxima amostra.
    import avisar_rafael
    import edicao_video
    assert edicao_claude.guardar("teste:2026-12-20T1000", edicao_claude.TESTE, _bruto(tmp_path), agora=AGORA)
    os.makedirs(edicao_claude.PASTA_DOS_EDITADOS, exist_ok=True)
    _video(tmp_path / "e.mp4")
    shutil.move(str(tmp_path / "e.mp4"), os.path.join(edicao_claude.PASTA_DOS_EDITADOS, "teste_2026-12-20T1000.mp4"))

    def editar(video, foto_do_anuncio, destino, produto="", **opcoes):
        with open(destino, "wb") as arquivo:
            arquivo.write(b"video final")
        return "", "Editor 2", ""

    monkeypatch.setattr(edicao_video, "editar_para_postar", editar)
    monkeypatch.setattr(avisar_rafael, "mandar_video", lambda caminho, legenda="": False)
    assert edicao_claude.amostra_do_teste(agora=AGORA) == {"mandadas": 0, "esperando": 0, "falhas": 1}
    assert edicao_claude.guardado("teste:2026-12-20T1000")
    assert edicao_claude.main(["amostra"]) == 1


class _Resposta:
    def __init__(self, status):
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_a_chamada_dispara_o_workflow_com_a_chave_e_sem_ela_so_anota(bm, monkeypatch, tmp_path):
    # P426 1: o servidor chama o Claude na hora, pela chave do GitHub do .env; sem a chave, só o registro, sem rede.
    import registro_processos
    monkeypatch.delenv(edicao_claude.VARIAVEL_DA_CHAMADA, raising=False)
    monkeypatch.setattr(edicao_claude, "_chave_da_chamada", lambda: "")
    pedidos = []

    def urlopen(pedido, timeout=None):
        pedidos.append(pedido)
        return _Resposta(204)
    assert edicao_claude.chamar_o_claude(urlopen=urlopen) is False and pedidos == []
    monkeypatch.setattr(edicao_claude, "_chave_da_chamada", lambda: "chave-de-teste")
    assert edicao_claude.chamar_o_claude(urlopen=urlopen) is True
    pedido = pedidos[0]
    assert pedido.full_url.endswith("/repos/rafaelnm90/shopee/actions/workflows/edicao_claude.yml/dispatches")
    assert pedido.get_header("Authorization") == "Bearer chave-de-teste"
    assert json.loads(pedido.data) == {"ref": "main", "inputs": {"acao": "chamar"}}

    import urllib.error

    def recusa(pedido, timeout=None):
        raise urllib.error.HTTPError(pedido.full_url, 403, "proibido", {}, None)
    assert edicao_claude.chamar_o_claude(urlopen=recusa) is False
    resultados = [r for _m, _p, r, _d, _o in registro_processos.sequencia(
        edicao_claude.REGISTRO, edicao_claude.PROCESSO_DA_CHAMADA, "2000-01-01")]
    assert resultados == [edicao_claude.SEM_A_CHAVE, edicao_claude.CHAMADO, edicao_claude.CHAMADA_RECUSADA]
    detalhes = [d for _m, _p, _r, d, _o in registro_processos.sequencia(
        edicao_claude.REGISTRO, edicao_claude.PROCESSO_DA_CHAMADA, "2000-01-01")]
    assert detalhes[-1] == "chamar: 403" and all("chave-de-teste" not in (d or "") for d in detalhes)


def test_o_video_guardado_chama_o_claude_so_com_a_espera_ligada(bm, monkeypatch, tmp_path):
    chamadas = []
    monkeypatch.setattr(edicao_claude, "chamar_o_claude", lambda **k: chamadas.append(k) or True)
    monkeypatch.setattr(edicao_claude, "PASTA", str(tmp_path / "para_o_claude"))
    bruto = tmp_path / "bruto.mp4"
    bruto.write_bytes(b"video")
    monkeypatch.setattr(edicao_claude, "LIGADA", True)
    assert edicao_claude.guardar("video_ia:1", edicao_claude.VIDEO_DE_IA, str(bruto))
    monkeypatch.setattr(edicao_claude, "LIGADA", False)
    assert edicao_claude.guardar("video_ia:2", edicao_claude.VIDEO_DE_IA, str(bruto))
    assert len(chamadas) == 1


# --- O acompanhamento de quem mandou (P430 1) ---

def test_o_comecei_marca_so_os_videos_da_exportacao_que_o_claude_abriu(tmp_path, chave):
    edicao_claude.guardar("rafael_1", edicao_claude.VIDEO_DO_RAFAEL, _bruto(tmp_path, "a.mp4"), agora=AGORA)
    texto = edicao_claude.cifrado(agora=AGORA)
    _nomes, numero = edicao_claude.abrir(texto, chave.decode("ascii"), str(tmp_path / "aberto"))
    # Um vídeo que chegou depois da exportação não entra no comecei dela.
    edicao_claude.guardar("rafael_2", edicao_claude.VIDEO_DO_RAFAEL, _bruto(tmp_path, "b.mp4"),
                          agora=AGORA + timedelta(minutes=1))
    assert edicao_claude.comecado_em("rafael_1") is None
    depois = AGORA + timedelta(minutes=5)
    assert edicao_claude.comecar(numero, agora=depois) == 1
    assert edicao_claude.comecado_em("rafael_1") == depois and edicao_claude.comecado_em("rafael_2") is None
    # Aberto de novo (depois de parar no meio), a hora troca; o número que não serve não marca nada.
    assert edicao_claude.comecar(numero, agora=depois + timedelta(hours=3)) == 1
    assert edicao_claude.comecado_em("rafael_1") == depois + timedelta(hours=3)
    assert edicao_claude.comecar("20261220-1000") == 0 and edicao_claude.comecar("../x") == 0
    assert edicao_claude.comecar("20261220-090000") == 0
    # O pacote seguinte tem os dois, com o número novo nos dados de cada um.
    assert edicao_claude.pacote(agora=AGORA + timedelta(minutes=10))[1] == ["rafael_1", "rafael_2"]
    assert edicao_claude.comecar("20261220-101000", agora=AGORA + timedelta(minutes=11)) == 2
    assert edicao_claude.main(["comecei", "x"]) == 1


def test_o_que_o_claude_nao_pode_fazer_volta_com_o_porque(tmp_path, chave):
    for nome in ("rafael_1", "rafael_2"):
        edicao_claude.guardar(nome, edicao_claude.VIDEO_DO_RAFAEL, _bruto(tmp_path, f"{nome}.mp4"), agora=AGORA)
    editados = tmp_path / "editados_do_claude"
    editados.mkdir()
    _video(editados / "rafael_1.mp4")
    (editados / "avisos.json").write_text(json.dumps({
        "rafael_1": "a música pedida tem direitos autorais: usei uma grátis",
        "rafael_2": "o pedido é para pôr o logo de uma marca, e isso eu não faço",
        "ninguem_espera": "x", "../fora": "y"}), encoding="utf-8")
    volta, nomes, avisos = edicao_claude.cifrar_editados(str(editados), chave.decode("ascii"))
    assert nomes == ["rafael_1"] and avisos == ["ninguem_espera", "rafael_1", "rafael_2"]
    contagem = edicao_claude.receber(volta, agora=AGORA)
    assert contagem == {"recebidos": 1, "recusados": 0, "sem_quem_espere": 0, "nao_deu": 1, "opcoes": 0}
    # Com o editado, o aviso vai com ele; sem o editado, o pedido acaba com o porquê.
    assert edicao_claude.editado("rafael_1") and edicao_claude.nao_deu("rafael_1") == ""
    assert edicao_claude.aviso_do_claude("rafael_1") == "a música pedida tem direitos autorais: usei uma grátis"
    assert edicao_claude.nao_deu("rafael_2") == "o pedido é para pôr o logo de uma marca, e isso eu não faço"
    assert not edicao_claude.editado("rafael_2")
    # O texto nunca vai ao registro: só o rótulo fixo e o tipo.
    import db
    with db.conexao() as conexao:
        linhas = [tuple(linha) for linha in conexao.execute(
            "SELECT processo, resultado, detalhe FROM registro_processos").fetchall()]
    assert ("edição do Claude: volta", edicao_claude.NAO_DEU, "video_do_rafael") in linhas
    assert all("marca" not in str(linha) and "música" not in str(linha) for linha in linhas)


def test_a_opcao_que_o_codigo_nao_conhece_nao_fecha_o_pacote(tmp_path, chave, monkeypatch, capsys):
    # 25/12/2026, 10h25: uma cópia antiga do código jogou fora uma opção sem dizer nada, e o Rafael recebeu o vídeo do chinelo com
    # a miniatura por cima de todos os textos: "o texto ficou cortado".
    import registro_privado
    editados, volta = tmp_path / "volta", tmp_path / "volta.cifrado"
    editados.mkdir()
    _video(editados / "fonte_a.mp4")
    _fichas(editados, "fonte_a")

    def cifrar(opcoes):
        (editados / "opcoes.json").write_text(json.dumps(opcoes), encoding="utf-8")
        return edicao_claude.main(["cifrar", str(editados), str(volta)]), capsys.readouterr().out

    monkeypatch.setenv(registro_privado.VARIAVEL_CHAVE, chave.decode("ascii"))
    for opcoes, porque in (({"fonte_a": {"sem_a_chamada": True, "opcao_nova": True}}, "fonte_a: opcao_nova"),
                           ({"fonte_a": {"miniatura_em": 60}}, "fonte_a: miniatura_em"),
                           ({"fonte_a": {"som_da_capa": "sim"}}, "fonte_a: som_da_capa"),
                           ({"fonte_b": {"sem_a_chamada": True}}, "fonte_b: não há esse vídeo na pasta"),
                           ({"fonte_a": True}, "fonte_a: as opções não são uma lista"), (["fonte_a"], "não é uma lista de vídeos")):
        codigo, saida = cifrar(opcoes)
        assert codigo == 1 and porque in saida and "Nada foi cifrado" in saida and not volta.exists(), opcoes
    # As que servem vão, e o Claude as lê antes de mandar.
    codigo, saida = cifrar({"fonte_a": {"som_da_capa": True, "miniatura_em": 2.5, "sem_a_chamada": False}})
    assert codigo == 0 and volta.exists() and "fonte_a: som_da_capa, miniatura_em 2.5" in saida


def test_o_texto_embaixo_da_miniatura_nao_fecha_o_pacote(tmp_path, chave, monkeypatch, capsys):
    # Pedido do Rafael (25/12/2026, 10h47): "É importante ter a miniatura no vídeo tbm". Os textos dão lugar a ela.
    import edicao_video
    import registro_privado
    editados, volta, lidos = tmp_path / "volta", tmp_path / "volta.cifrado", []
    editados.mkdir()
    nomes = ("fonte_a", "ia_2026-12-25", "rafael_20261225-100000", "mudanca_x")
    for nome in nomes:
        _video(editados / f"{nome}.mp4")
    _fichas(editados, *nomes)
    (editados / "opcoes.json").write_text(json.dumps({"fonte_a": {"miniatura_em": 2.5}}), encoding="utf-8")
    nos_dois = [True]

    def letras_no_canto(corpo, escolhas):
        lidos.append((os.path.basename(corpo), escolhas["miniatura"], escolhas.get("miniatura_em")))
        return 4.0 if corpo.endswith("fonte_a.mp4") and (nos_dois[0] or escolhas["miniatura"] == "direita") else 0

    monkeypatch.setattr(edicao_video, "letras_no_canto", letras_no_canto)
    monkeypatch.setenv(registro_privado.VARIAVEL_CHAVE, chave.decode("ascii"))
    assert edicao_claude.main(["cifrar", str(editados), str(volta)]) == 1 and not volta.exists()
    saida = capsys.readouterr().out
    assert "fonte_a: 4.0 s com letras à direita; 4.0 s com letras à esquerda" in saida and "ia_2026" not in saida
    # O vídeo solto e o de uma mudança vão sem as peças do robô; com um dos cantos livre, o pacote sai.
    assert lidos == [("fonte_a.mp4", "direita", 2.5), ("fonte_a.mp4", "esquerda", 2.5), ("ia_2026-12-25.mp4", "direita", None)]
    nos_dois[0] = False
    assert edicao_claude.main(["cifrar", str(editados), str(volta)]) == 0 and volta.exists()
    # As letras impressas no produto (a capa do livro) não seguram o pacote: o Claude viu e disse.
    nos_dois[0] = True
    volta.unlink()
    (editados / "opcoes.json").write_text(json.dumps({"fonte_a": {"miniatura_em": 2.5, "letras_do_produto": True}}), encoding="utf-8")
    assert edicao_claude.main(["cifrar", str(editados), str(volta)]) == 0 and volta.exists()


def test_sem_a_revisao_do_proprio_video_o_pacote_nao_fecha(tmp_path, chave, monkeypatch, capsys):
    # Pedido do Rafael (01/01/2027, 16h1x): "a regra é de que você tem que analisar o próprio vídeo", lembrado por ele mais de uma vez.
    import registro_privado
    editados, volta = tmp_path / "volta", tmp_path / "volta.cifrado"
    editados.mkdir()
    monkeypatch.setenv(registro_privado.VARIAVEL_CHAVE, chave.decode("ascii"))
    for nome in ("mudanca_a", "mudanca_b"):
        _video(editados / f"{nome}.mp4")

    def cifrar():
        volta.unlink(missing_ok=True)
        codigo = edicao_claude.main(["cifrar", str(editados), str(volta)])
        assert volta.exists() is (codigo == 0)
        return codigo, capsys.readouterr().out

    codigo, saida = cifrar()
    assert codigo == 1 and "não há um fichas.json" in saida
    # As perguntas aparecem, para a revisão ser feita ali.
    assert all(f"   {qual}: {pergunta}" in saida for qual, pergunta in edicao_claude.PERGUNTAS_DA_FICHA.items())
    # A de um vídeo só, a pergunta pulada e o "ok" não valem.
    _fichas(editados, "mudanca_a")
    codigo, saida = cifrar()
    assert codigo == 1 and "mudanca_b: sem resposta em abertura, produto" in saida and "mudanca_a:" not in saida
    fichas = {nome: {qual: f"luz: {pergunta}" for qual, pergunta in edicao_claude.PERGUNTAS_DA_FICHA.items()} for nome in ("mudanca_a", "mudanca_b")}
    fichas["mudanca_b"]["som"] = "ok"
    (editados / "fichas.json").write_text(json.dumps(fichas), encoding="utf-8")
    codigo, saida = cifrar()
    assert codigo == 1 and "mudanca_b: sem resposta em som" in saida
    # A abertura é dita pelo nome, que vai com o vídeo para a comparação das visualizações.
    fichas["mudanca_b"].update(som="a voz, as emendas e a última palavra, ouvidas", abertura="Tem tudo a ver com o produto.")
    (editados / "fichas.json").write_text(json.dumps(fichas), encoding="utf-8")
    codigo, saida = cifrar()
    assert codigo == 1 and "mudanca_b: a abertura não começa pelo nome dela" in saida
    # Com todas, o pacote sai; a ficha fica com o Claude.
    _fichas(editados, "mudanca_a", "mudanca_b")
    assert cifrar()[0] == 0
    # O vídeo desenhado de novo pede outra olhada.
    depois = (editados / "fichas.json").stat().st_mtime + 5
    os.utime(editados / "mudanca_a.mp4", (depois, depois))
    codigo, saida = cifrar()
    assert codigo == 1 and "mudanca_a: o vídeo mudou depois da revisão" in saida and "mudanca_b:" not in saida
    # O "antes" de uma mudança, que só vai para comparar, leva uma linha.
    _video(editados / "mudanca_a.mp4")
    _fichas(editados, "mudanca_a", "mudanca_b", copia="O vídeo de antes, como o servidor o fez.")
    assert cifrar()[0] == 0


def test_o_claude_tira_a_chamada_do_robo_do_video_em_que_a_voz_ja_a_faz(tmp_path, chave, monkeypatch):
    # Pedido do Rafael (23/12/2026, 22h11): no vídeo da air fryer, a caixa vermelha dizia o mesmo que a voz e a legenda.
    for nome in ("fonte_a", "fonte_b"):
        edicao_claude.guardar(nome, edicao_claude.VIDEO_DA_FONTE, _bruto(tmp_path, f"{nome}.mp4"), agora=AGORA)
    editados = tmp_path / "volta"
    editados.mkdir()
    for nome in ("fonte_a", "fonte_b"):
        _video(editados / f"{nome}.mp4")
    (editados / "opcoes.json").write_text(json.dumps({
        "fonte_a": {"sem_a_chamada": True, "miniatura_em": 2, "outra": 1, "som_da_capa": True, "com_memes": True},
        "fonte_b": {"sem_a_chamada": "sim", "miniatura_em": 60, "som_da_capa": 1}, "../fora": {}}),
        encoding="utf-8")
    # O servidor aceita só o que conhece (aqui, um pacote de quem não confere antes de cifrar).
    monkeypatch.setattr(edicao_claude, "opcoes_que_nao_servem", lambda *_a: [])
    volta, nomes, _avisos = edicao_claude.cifrar_editados(str(editados), chave.decode("ascii"))
    assert nomes == ["fonte_a", "fonte_b"]
    contagem = edicao_claude.receber(volta, agora=AGORA)
    assert contagem["recebidos"] == 2 and contagem["opcoes"] == 4
    assert edicao_claude.sem_a_chamada("fonte_a") and not edicao_claude.sem_a_chamada("fonte_b")
    assert not edicao_claude.sem_a_chamada("ninguem_espera")
    # A miniatura que espera a frase do começo (24/12/2026); o tempo que não existe não vale.
    assert edicao_claude.miniatura_em("fonte_a") == 2.0
    assert edicao_claude.som_da_capa("fonte_a") and not edicao_claude.som_da_capa("fonte_b")
    # O meme do pack, para as contas separarem os vídeos com e sem ele (26/12/2026).
    assert edicao_claude.com_memes("fonte_a") and not edicao_claude.com_memes("fonte_b")
    assert edicao_claude.miniatura_em("fonte_b") == edicao_claude.miniatura_em("ninguem_espera") == 0.0
    # Devolvido de novo sem a escolha, o vídeo volta a ter a chamada. O nome da abertura, que a ficha diz, vai com ele.
    (editados / "opcoes.json").unlink()
    _video(editados / "mudanca_c.mp4")
    _fichas(editados, "fonte_a", "mudanca_c")
    assert edicao_claude.abertura("fonte_a") == ""
    assert edicao_claude._opcoes_da_pasta(str(editados), ["fonte_a", "fonte_b", "mudanca_c"]) == {"fonte_a": {"abertura": "palmilha"}}
    edicao_claude.receber(edicao_claude.cifrar_editados(str(editados), chave.decode("ascii"))[0], agora=AGORA)
    assert not edicao_claude.sem_a_chamada("fonte_a")
    assert [edicao_claude.abertura(nome) for nome in ("fonte_a", "fonte_b", "ninguem_espera")] == ["palmilha", "", ""]


def test_o_video_de_ia_do_robo_nao_acaba_pelo_aviso_e_segue_com_o_prazo(tmp_path, chave):
    edicao_claude.guardar("ia:2026-12-20", edicao_claude.VIDEO_DE_IA, _bruto(tmp_path), pronto_em=AGORA, agora=AGORA)
    editados = tmp_path / "volta"
    editados.mkdir()
    (editados / "avisos.json").write_text(json.dumps({"ia_2026-12-20": "não deu"}), encoding="utf-8")
    contagem = edicao_claude.receber(edicao_claude.cifrar_editados(str(editados), chave.decode("ascii"))[0])
    assert contagem["nao_deu"] == 0 and edicao_claude.nao_deu("ia:2026-12-20") == ""
    assert edicao_claude.vez("ia:2026-12-20", AGORA) == edicao_claude.ESPERANDO


def test_so_o_aviso_sem_editado_tambem_sobe_cifrado(tmp_path, chave, capsys, monkeypatch):
    import registro_privado
    pasta = tmp_path / "so_aviso"
    pasta.mkdir()
    (pasta / "avisos.json").write_text(json.dumps({"rafael_1": "não deu"}), encoding="utf-8")
    monkeypatch.setenv(registro_privado.VARIAVEL_CHAVE, chave.decode("ascii"))
    assert edicao_claude.main(["cifrar", str(pasta), str(tmp_path / "volta.cifrado")]) == 0
    assert "0 editado(s) e 1 aviso(s)" in capsys.readouterr().out
    vazia = tmp_path / "vazia"
    vazia.mkdir()
    assert edicao_claude.main(["cifrar", str(vazia), str(tmp_path / "nada.cifrado")]) == 1


def test_o_registro_diz_o_prazo_de_cada_tipo_sem_o_claude(monkeypatch):
    # O vídeo de IA passa do prazo em 24 h (P422 1); o da fonte do rascunho, nos prazos da P434 1 (P443 1).
    anotados = []
    monkeypatch.setattr(edicao_claude.registro_processos, "registrar",
                        lambda robo, processo, resultado, detalhe="", ok=None, agora=None:
                        anotados.append((resultado, detalhe)))
    edicao_claude.anotar_a_vez(edicao_claude.PASSOU_DO_PRAZO, AGORA)
    edicao_claude.anotar_a_vez(edicao_claude.PASSOU_DO_PRAZO, AGORA, tipo=edicao_claude.VIDEO_DA_FONTE)
    edicao_claude.anotar_a_vez(edicao_claude.EDITADO, AGORA, tipo=edicao_claude.VIDEO_DA_FONTE)
    edicao_claude.anotar_a_vez(edicao_claude.FORA_DO_CAMINHO, AGORA, tipo=edicao_claude.VIDEO_DA_FONTE)
    assert anotados == [(edicao_claude.COM_A_EDICAO_DE_HOJE, edicao_claude.SEM_O_CLAUDE_NO_PRAZO),
                        (edicao_claude.COM_A_EDICAO_DE_HOJE, edicao_claude.SEM_O_CLAUDE_NO_PRAZO_DA_FONTE),
                        ("rascunho com a edição do Claude", "")]
