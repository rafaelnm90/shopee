"""
O gravador dos tutoriais do celular (tutorial_celular.py): a letra, o tema e o tempo da tela sempre voltam aos de antes,
o toque só nas Configurações e na tela inicial, a vez pedida entre as aulas do curso e o resultado num caso só dele.
"""
import json
import os
import re
import subprocess
import time
from types import SimpleNamespace

import pytest

import android_virtual as av
import casos_robo
import celular_robo
import cursos_robo
import db
import postador_shopee_video as ps
import tutorial_celular as tc

INICIO = "com.motorola.launcher3"


def no(texto="", classe="TextView", caixa=(0, 0, 100, 100), clicavel=False, ident="", desc="",
       pacote=tc.PACOTE_DAS_CONFIGURACOES):
    x1, y1, x2, y2 = caixa
    return (f'<node text="{texto}" content-desc="{desc}" resource-id="{ident}" class="android.widget.{classe}" '
            f'clickable="{str(clicavel).lower()}" package="{pacote}" bounds="[{x1},{y1}][{x2},{y2}]" '
            'visible-to-user="true" />')


def tela(*nos):
    return "<hierarchy>" + "".join(nos) + "</hierarchy>"


class Celular:
    """Um celular de mentira: a letra, o app da frente e as telas, uma para cada leitura (a última se repete)."""

    def __init__(self, telas=None, frente=tc.PACOTE_DAS_CONFIGURACOES, letra="1.0", tema="auto", tempo="1800000"):
        self.telas, self.frente, self.letra, self.tema = list(telas or [tela()]), frente, letra, tema
        self.tempo = tempo
        self.toques, self.arrastos, self.teclas, self.comandos, self.fechados = [], [], [], [], []
        self.serial = "10.0.0.1:5555"

    def shell(self, partes):
        self.comandos.append(list(partes))
        if partes[:4] == ["settings", "get", "system", "font_scale"]:
            return SimpleNamespace(output=f"{self.letra}\n")
        if partes[:4] == ["settings", "put", "system", "font_scale"]:
            self.letra = partes[4]
        if partes[:4] == ["settings", "get", "system", "screen_off_timeout"]:
            return SimpleNamespace(output=f"{self.tempo}\n")
        if partes[:4] == ["settings", "put", "system", "screen_off_timeout"]:
            self.tempo = partes[4]
        if partes[:3] == ["cmd", "uimode", "night"] and self.tema:
            self.tema = partes[3] if len(partes) > 3 else self.tema
            return SimpleNamespace(output=f"Night mode: {self.tema}\n")
        if partes[:3] == ["cmd", "package", "resolve-activity"]:
            return SimpleNamespace(output=f"priority=0\n{INICIO}/.Launcher\n")
        if partes[:1] == ["getprop"]:
            return SimpleNamespace(output="12\n")
        return SimpleNamespace(output="")

    def window_size(self):
        return 1080, 2520

    def app_current(self):
        return {"package": self.frente, "activity": ".Tela"}

    def dump_hierarchy(self):
        return self.telas.pop(0) if len(self.telas) > 1 else self.telas[0]

    def click(self, x, y):
        self.toques.append((x, y))

    def swipe(self, *args):
        self.arrastos.append(args)

    def press(self, tecla):
        self.teclas.append(tecla)

    def app_stop(self, pacote):
        self.fechados.append(pacote)


@pytest.fixture
def pasta(tmp_path, monkeypatch):
    with db.conexao() as conexao:
        conexao.execute("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    base = str(tmp_path / "tutorial")
    monkeypatch.setattr(tc, "PASTA", base)
    monkeypatch.setattr(tc, "PASTA_DA_VEZ", os.path.join(base, "vez"))
    monkeypatch.setattr(tc, "LETRA_DE_ANTES", os.path.join(base, "letra_de_antes.txt"))
    monkeypatch.setattr(tc, "TEMA_DE_ANTES", os.path.join(base, "tema_de_antes.txt"))
    monkeypatch.setattr(tc, "TEMPO_DE_ANTES", os.path.join(base, "tempo_de_antes.txt"))
    return base


@pytest.fixture
def ligado(monkeypatch, pasta):
    """O celular conectado, com a tela acesa; o adb do servidor anota os comandos."""
    adb = []
    monkeypatch.setattr(celular_robo, "conectado", lambda: True)
    monkeypatch.setattr(celular_robo, "tela_acesa", lambda: True)
    monkeypatch.setattr(celular_robo, "endereco", lambda: "10.0.0.1:5555")
    monkeypatch.setattr(celular_robo, "deixar_a_tela_em_pe", lambda d: celular_robo.JA_EM_PE)
    monkeypatch.setattr(celular_robo, "esconder_as_notificacoes", lambda d: celular_robo.JA_ESCONDIDAS)
    monkeypatch.setattr(celular_robo, "desligar_o_menu", lambda d: "")
    monkeypatch.setattr(celular_robo, "ler_energia",
                        lambda: {"carregador": True, "bateria": 80, "manter_ativado": True})


    def _rodar(*partes, timeout=0):
        adb.append(partes)
        # O adb que fica preso ao relógio solto passa do tempo (None), e quem conta o relógio ligado é o celular.
        return None if "nohup" in partes[-1] else (0, "1")
    monkeypatch.setattr(av, "_rodar", _rodar)
    return adb


def rodar(d, texto):
    return tc.no_celular(tc.separar(texto), conectar=lambda: d, pausa=lambda s: None)


def test_o_passo_desconhecido_para_antes_de_tudo():
    with pytest.raises(ValueError):
        tc.separar("inicio; comprar:tudo")
    assert tc.separar("inicio; tocar?:Tela|Visor;; foto:a") == [
        ("inicio", "", False), ("tocar", "Tela|Visor", True), ("foto", "a", False)]


def test_a_letra_volta_no_fim_e_o_relogio_do_celular_sai(ligado):
    d = Celular(letra="1.15")
    assert rodar(d, "letra:1.3; esperar:1") is True
    assert d.letra == "1.15"
    assert not os.path.exists(tc.LETRA_DE_ANTES)
    armado = [c for c in ligado if "nohup" in c[-1]]
    assert len(armado) == 1 and "font_scale 1.15" in armado[0][-1]
    marca = re.search(r"touch (\S+);", armado[0][-1]).group(1)
    assert armado[0][-1].startswith(f"rm -f {tc.MARCAS_DO_RELOGIO}*;") and marca.startswith(tc.MARCAS_DO_RELOGIO)
    assert ["rm", "-f", marca] in d.comandos


def test_a_sobra_de_uma_vez_que_morreu_sai_depois_de_um_dia(pasta):
    for nome, dias in (("vez_1", 2), ("vez_2", 0)):
        os.makedirs(os.path.join(pasta, nome))
        quando = time.time() - dias * 86400
        os.utime(os.path.join(pasta, nome), (quando, quando))
    tc.limpar_as_sobras()
    assert os.listdir(pasta) == ["vez_2"]


def test_o_tema_volta_com_a_letra(ligado, monkeypatch):
    d = Celular(tema="auto")
    vistos = []
    monkeypatch.setattr(tc.Vez, "_esperar", lambda self, _: vistos.append((self.d.tema, self.d.letra)) or (True, ""))
    assert rodar(d, "tema:claro; letra:1.3; esperar:1") is True
    assert vistos == [("no", "1.3")] and (d.tema, d.letra) == ("auto", "1.0")
    assert not os.path.exists(tc.TEMA_DE_ANTES) and not os.path.exists(tc.LETRA_DE_ANTES)
    armado = next(c[-1] for c in ligado if "nohup" in c[-1])
    assert ("settings put system font_scale 1.0; cmd uimode night auto; settings put system screen_off_timeout 1800000; "
            "rm -f") in armado


def test_o_tema_que_o_celular_nao_diz_nao_muda(ligado):
    d = Celular(tema="")
    assert rodar(d, "tema:claro") is False
    assert not [c for c in d.comandos if c[:3] == ["cmd", "uimode", "night"] and len(c) > 3]
    assert rodar(Celular(), "tema:azul") is False


def test_o_tema_esquecido_por_uma_vez_que_morreu_volta_na_seguinte(ligado):
    os.makedirs(tc.PASTA, exist_ok=True)
    with open(tc.TEMA_DE_ANTES, "w", encoding="utf-8") as arquivo:
        arquivo.write("auto")
    d = Celular(tema="no")
    assert rodar(d, "esperar:1") is True
    assert d.tema == "auto" and not os.path.exists(tc.TEMA_DE_ANTES)


def test_o_tempo_da_tela_volta_no_fim(ligado, monkeypatch):
    d = Celular(tempo="1800000")
    vistos = []
    monkeypatch.setattr(tc.Vez, "_esperar", lambda self, _: vistos.append(self.d.tempo) or (True, ""))
    assert rodar(d, "apaga:30s; esperar:1") is True
    assert vistos == ["30000"] and d.tempo == "1800000"
    assert not os.path.exists(tc.TEMPO_DE_ANTES)
    # o que o toque na lista do celular mudou volta do mesmo jeito, sem o passo apaga
    d = Celular([tela(no("5 minutos"))], tempo="1800000")
    d.click = lambda x, y: setattr(d, "tempo", "300000")
    assert rodar(d, "tocar:5 minutos") is True
    assert d.tempo == "1800000"


@pytest.mark.parametrize("energia", [
    None, {"carregador": False, "manter_ativado": True}, {"carregador": True, "manter_ativado": False}])
def test_a_tela_que_apagaria_de_verdade_nao_ganha_o_tempo_curto(ligado, monkeypatch, energia):
    monkeypatch.setattr(celular_robo, "ler_energia", lambda: energia)
    d = Celular()
    assert rodar(d, "apaga:30s") is False
    assert not [c for c in d.comandos if c[:4] == ["settings", "put", "system", "screen_off_timeout"] and c[4] != d.tempo]


def test_o_tempo_que_o_celular_nao_diz_ou_que_nao_e_da_lista_nao_muda(ligado):
    d = Celular(tempo="null")
    assert rodar(d, "apaga:30s") is False
    assert d.tempo == "null"
    d = Celular()
    assert rodar(d, "apaga:3s") is False
    assert d.tempo == "1800000"
    assert tc.por_tempo(d, "5; reboot") is False and tc.por_tempo(d, "") is False


def test_uma_coisa_que_nao_volta_nao_deixa_as_outras_mudadas(ligado):
    d = Celular()
    antes = tc.guardar_o_de_antes(d, d.serial, "/data/local/tmp/m")
    assert antes == {"letra": "1.0", "tema": "auto", "tempo da tela": "1800000"}
    d.letra, d.tema, d.tempo = "1.3", "no", "30000"
    normal = d.shell
    d.shell = lambda partes: (SimpleNamespace(output="") if partes[:3] == ["cmd", "uimode", "night"] else normal(partes))
    assert tc.devolver_o_de_antes(d, antes, "/data/local/tmp/m", tentativas=1) is False
    assert (d.letra, d.tema, d.tempo) == ("1.0", "no", "1800000")
    # sem tudo conferido, os arquivos ficam para a vez seguinte, e o relógio do celular segue armado
    assert all(os.path.exists(c) for c in (tc.LETRA_DE_ANTES, tc.TEMA_DE_ANTES, tc.TEMPO_DE_ANTES))
    assert ["rm", "-f", "/data/local/tmp/m"] not in d.comandos


def test_escrever_so_num_campo_das_configuracoes(ligado):
    campo = tela('<node text="" class="android.widget.EditText" focused="true" bounds="[0,0][900,100]" />')
    d = Celular([campo], frente="com.android.settings.intelligence")
    assert rodar(d, "escrever:tempo limite") is True
    assert ["input", "text", "tempo%slimite"] in d.comandos
    for outro, passo in ((Celular([campo], frente="com.shopee.br"), "escrever:tempo"),
                         (Celular([campo], frente=INICIO), "escrever:tempo"),
                         (Celular([tela(no("Tela"))]), "escrever:tempo"),
                         (Celular([campo]), "escrever:$(reboot)"),
                         (Celular([campo]), "escrever:")):
        assert rodar(outro, passo) is False
        assert not [c for c in outro.comandos if c[:2] == ["input", "text"]]


def test_sem_o_relogio_do_celular_nada_e_tocado(ligado, monkeypatch, capsys):
    d = Celular([tela(no("Tela"))])
    monkeypatch.setattr(av, "_rodar", lambda *partes, timeout=0: (0, "0"))
    assert rodar(d, "tocar:Tela; letra:1.3") is False
    assert d.toques == [] and d.letra == "1.0"
    assert "o relógio do celular não ligou" in capsys.readouterr().out


def test_o_relogio_ligado_e_contado_e_o_de_antes_sai(tmp_path, monkeypatch):
    # Os comandos de verdade, no shell daqui: a conferência não conta a si mesma, e a vez nova desliga o relógio velho.
    monkeypatch.setattr(tc, "MARCAS_DO_RELOGIO", str(tmp_path / "tutorial_letra_"))
    monkeypatch.setattr(tc, "VOLTA_DO_RELOGIO", 1)

    def _rodar(*partes, timeout=0):
        r = subprocess.run(["sh", "-c", partes[-1]], capture_output=True, text=True, timeout=10)
        return r.returncode, r.stdout.strip()
    monkeypatch.setattr(av, "_rodar", _rodar)
    velha, nova = f"{tc.MARCAS_DO_RELOGIO}111", f"{tc.MARCAS_DO_RELOGIO}222"
    try:
        assert tc.ligar_o_relogio("x", {"letra": "1.0"}, velha) is True
        assert tc.ligar_o_relogio("x", {"letra": "1.0"}, nova) is True
        assert not os.path.exists(velha) and os.path.exists(nova)
        fora = f"[ -f {nova} ] && pgrep -f '{nova[:-1]}[3]' | wc -l"
        assert _rodar(fora) == (0, "0")
    finally:
        for marca in (velha, nova):
            if os.path.exists(marca):
                os.remove(marca)


@pytest.mark.parametrize("erro", [RuntimeError, SystemExit])
def test_a_letra_volta_quando_a_vez_quebra_no_meio(ligado, monkeypatch, erro):
    d = Celular()

    def quebra(self, _):
        assert self.d.letra == "1.3"
        raise erro("caiu")
    monkeypatch.setattr(tc.Vez, "_rolar", quebra)
    if erro is SystemExit:
        with pytest.raises(SystemExit):
            rodar(d, "letra:1.3; rolar:baixo")
    else:
        assert rodar(d, "letra:1.3; rolar:baixo") is False
    assert d.letra == "1.0"


def test_sem_a_ligacao_no_fim_o_relogio_e_o_arquivo_ficam(ligado):
    d = Celular()
    antes = tc.guardar_o_de_antes(d, d.serial, "/data/local/tmp/m")
    d.letra = "1.3"

    def caiu(partes):
        raise ConnectionError
    d.shell = caiu
    assert tc.devolver_o_de_antes(d, antes, "/data/local/tmp/m", pausa=lambda s: None) is False
    assert open(tc.LETRA_DE_ANTES, encoding="utf-8").read() == "1.0"


def test_a_vez_seguinte_devolve_a_letra_que_a_anterior_deixou(ligado):
    os.makedirs(tc.PASTA)
    with open(tc.LETRA_DE_ANTES, "w", encoding="utf-8") as arquivo:
        arquivo.write("1.0")
    d = Celular(letra="1.3")
    assert rodar(d, "esperar:1") is True
    assert d.letra == "1.0"


def test_sem_ler_a_letra_nada_e_tocado(ligado):
    d = Celular(telas=[tela(no("Tela"))])
    d.shell = lambda partes: SimpleNamespace(output=None)
    assert rodar(d, "tocar:Tela") is False
    assert d.toques == []


def test_o_relogio_do_celular_devolve_a_letra_so_com_a_marca(tmp_path, monkeypatch):
    # O script de verdade, no sh daqui, com um "settings" que anota.
    monkeypatch.setattr(tc, "RELOGIO_DO_CELULAR", 2)
    monkeypatch.setattr(tc, "VOLTA_DO_RELOGIO", 1)
    anotado = tmp_path / "anotado"
    (tmp_path / "settings").write_text(f'#!/bin/sh\necho "$@" >> {anotado}\n')
    os.chmod(tmp_path / "settings", 0o755)
    ambiente = dict(os.environ, PATH=f"{tmp_path}:{os.environ['PATH']}")
    marca = tmp_path / "marca"
    script = tc.script_da_volta({"letra": "1.0", "tempo da tela": "1800000"}, marca)
    assert "'" not in script
    marca.write_text("")
    subprocess.run(["sh", "-c", script], env=ambiente, timeout=20, check=True)
    assert anotado.read_text() == "put system font_scale 1.0\nput system screen_off_timeout 1800000\n"
    assert not marca.exists()
    anotado.unlink()
    subprocess.run(["sh", "-c", script], env=ambiente, timeout=20, check=True)
    assert not anotado.exists()


def test_a_letra_fora_da_faixa_nunca_vai_ao_celular():
    d = Celular()
    for valor in ("9", "0.1", "abc", "1.0; reboot"):
        assert tc.por_letra(d, valor) is False
    assert d.letra == "1.0"
    assert tc.letra_valida("null") == "1.0" and tc.letra_valida("") == "1.0"


def test_o_toque_e_pelo_nome_inteiro_e_so_nas_configuracoes(ligado):
    telas = [tela(no("Tela de bloqueio", caixa=(100, 400, 500, 460)),
                  no("", "LinearLayout", (0, 600, 1080, 780), clicavel=True),
                  no("Tela", caixa=(100, 640, 300, 700)))]
    d = Celular(telas)
    assert rodar(d, "tocar:Tela") is True
    assert d.toques == [(200, 670)]
    anotado = json.load(open(os.path.join(tc.PASTA_DA_VEZ, "passos.json"), encoding="utf-8"))["passos"][0]
    assert anotado["linha"] == [0, 600, 1080, 780] and anotado["rotulo"] == "Tela"

    outro = Celular(telas, frente="com.shopee.br")
    assert rodar(outro, "tocar:Tela") is False
    assert outro.toques == [] and outro.arrastos == []
    assert rodar(Celular(telas, frente=INICIO), "tocar:Tela") is True


def test_o_opcional_que_nao_esta_na_tela_segue_e_o_outro_para(ligado):
    d = Celular([tela(no("Tela"))])
    assert rodar(d, "tocar?:Visor; tocar:Tela") is True
    assert len(d.toques) == 1
    d = Celular([tela(no("Tela"))])
    assert rodar(d, "tocar:Visor; tocar:Tela") is False
    assert d.toques == []


def test_achar_rola_ate_o_botao_ficar_no_meio(ligado):
    longe = tela(no("Som", caixa=(0, 900, 1080, 1000)))
    embaixo = tela(no("Tela", caixa=(0, 2300, 1080, 2400)))
    meio = tela(no("Tela", caixa=(0, 1300, 1080, 1400)))
    d = Celular([longe, embaixo, meio])
    assert rodar(d, "achar:Tela") is True
    assert len(d.arrastos) == 2
    d = Celular([longe])
    assert rodar(d, "achar:Tela") is False
    assert len(d.arrastos) == 1


def test_a_regua_vai_de_uma_parte_a_outra(ligado):
    d = Celular([tela(no("", "SeekBar", (100, 2000, 980, 2080)))])
    assert rodar(d, "regua:33>100") is True
    de, y, ate, y2, segundos = d.arrastos[0]
    assert 100 < de < ate < 980 and y == y2 == 2040
    assert rodar(d, "regua:100") is False


def test_a_rolagem_nunca_comeca_em_cima_de_uma_regua(ligado):
    """A régua do volume, arrastada, muda o som do celular e o toca no quarto do Rafael."""
    def reguas(*alturas):
        return tela(no("Volume do toque"), *(no("", "SeekBar", (60, y, 1020, y + 120)) for y in alturas))

    d = Celular([reguas(300)])
    assert rodar(d, "rolar:baixo") is True and d.arrastos == [(540, 1764, 540, 1008, 0.8)]
    d = Celular([reguas(1000, 1700)])
    assert rodar(d, "rolar:baixo; rolar:cima") is True
    for _, de, _, _, _ in d.arrastos:
        assert not any(y <= de <= y + 120 for y in (1000, 1700))
    assert d.arrastos[0][1] - d.arrastos[0][3] == pytest.approx(756, abs=1)
    d = Celular([reguas(*range(1200, 2300, 130))])
    assert rodar(d, "rolar:baixo") is False and d.arrastos == []


def test_achar_no_som_tambem_foge_das_reguas(ligado):
    d = Celular([tela(no("Volume do toque"), no("", "SeekBar", (60, 1700, 1020, 1820))),
                 tela(no("Não perturbe", caixa=(60, 1200, 900, 1300)))])
    assert rodar(d, "achar:Não perturbe") is True
    assert len(d.arrastos) == 1 and not 1700 <= d.arrastos[0][1] <= 1820


def test_o_robo_que_pede_o_celular_para_a_vez(ligado, monkeypatch):
    d = Celular([tela(no("Tela"))])
    monkeypatch.setattr(cursos_robo, "pediram_o_celular", lambda desde, menos_de="": True)
    assert rodar(d, "tocar:Tela") is False
    assert d.toques == [] and d.letra == "1.0"


def test_entre_as_aulas_espera_a_gravacao_e_solta_o_celular(relogio, monkeypatch, pasta):
    relogio("15:00")
    monkeypatch.setattr(av, "tela_aberta", lambda: False)
    vezes = iter([True, True, False])
    monkeypatch.setattr(cursos_robo, "gravando", lambda agora=None: next(vezes))
    visto = []

    def fazer():
        visto.append(cursos_robo.pedido_entre_as_aulas())
        return True
    assert tc.entre_as_aulas(fazer, pausa=lambda s: None) is True
    assert visto == [True]
    assert not cursos_robo.pedido_entre_as_aulas() and cursos_robo.explorar_ha_pouco()


def test_entre_as_aulas_nao_solta_o_pedido_de_outro(relogio, monkeypatch, pasta):
    relogio("15:00")
    monkeypatch.setattr(av, "tela_aberta", lambda: False)
    monkeypatch.setattr(cursos_robo, "gravando", lambda agora=None: False)

    def fazer():
        cursos_robo._anotar(entre_as_aulas_em="2099-01-01 00:00:00", entre_as_aulas_por=cursos_robo.DO_EXPLORAR)
        return True
    assert tc.entre_as_aulas(fazer, pausa=lambda s: None) is True
    assert cursos_robo.pedido_entre_as_aulas()


def test_de_madrugada_e_com_a_tela_aberta_nada_e_tocado(relogio, monkeypatch, pasta):
    relogio("02:00")
    monkeypatch.setattr(av, "tela_aberta", lambda: False)
    assert tc.entre_as_aulas(lambda: pytest.fail("não devia começar"), pausa=lambda s: None) is None
    monkeypatch.setattr(ps, "no_horario_das_rodadas", lambda agora=None: True)
    monkeypatch.setattr(av, "tela_aberta", lambda: True)
    assert tc.entre_as_aulas(lambda: pytest.fail("não devia começar"), pausa=lambda s: None) is None
    assert not cursos_robo.pedido_entre_as_aulas()


def test_a_espera_que_chega_na_madrugada_nao_toca_no_celular(relogio, monkeypatch, pasta):
    monkeypatch.setattr(av, "tela_aberta", lambda: False)
    relogio("23:30")
    monkeypatch.setattr(cursos_robo, "gravando", lambda agora=None: relogio("23:55") or True)
    assert tc.entre_as_aulas(lambda: pytest.fail("não devia começar"), pausa=lambda s: None) is None
    assert not cursos_robo.pedido_entre_as_aulas()
    # Às 23:55 a vez de até 10 min já entraria na madrugada: nem pede o celular.
    monkeypatch.setattr(cursos_robo, "gravando", lambda agora=None: pytest.fail("nem devia olhar"))
    assert tc.entre_as_aulas(lambda: pytest.fail("não devia começar"), pausa=lambda s: None) is None


def test_a_filmagem_e_a_foto_vao_num_caso_e_o_apagar_so_tira_os_do_tutorial(ligado, monkeypatch):
    class Scrcpy:
        def __init__(self, comando, **_):
            assert "--no-control" in comando and "--no-audio" in comando
            destino = next(p for p in comando if p.startswith("--record=")).split("=", 1)[1]
            with open(destino, "wb") as arquivo:
                arquivo.write(b"filme")
            self.vivo = True

        def poll(self):
            return None if self.vivo else 0

        def send_signal(self, _):
            self.vivo = False

        def wait(self, timeout=None):
            return 0
    monkeypatch.setattr(subprocess, "Popen", Scrcpy)
    monkeypatch.setattr(av, "_rodar_bytes", lambda *p, timeout=0: (0, b"\x89PNG....", b""))
    d = Celular([tela(no("Tela"))])
    vez = tc.Vez
    monkeypatch.setattr(tc, "Vez", lambda d, alvo, pasta, pausa: vez(d, alvo, pasta, pausa=pausa, abrir=Scrcpy))
    assert rodar(d, "gravar; tocar:Tela; foto:config; parar") is True
    outro = casos_robo.guardar(None, "rascunho", "parou", "de outra coisa")
    assert tc.guardar_no_caso("passos") == 4
    assert not os.path.exists(tc.PASTA_DA_VEZ)
    meu = next(nome for nome in casos_robo.casos() if nome.endswith("-tutorial"))
    pasta_do_caso = os.path.join(casos_robo.PASTA, meu)
    assert sorted(os.listdir(pasta_do_caso)) == ["01_config.png", "01_config.xml", "caso.json", "passos.json",
                                                "tela_1.mkv"]
    passos = json.load(open(os.path.join(pasta_do_caso, "passos.json"), encoding="utf-8"))
    assert [p["filme"] for p in passos["passos"]] == ["tela_1.mkv", "tela_1.mkv", "tela_1.mkv", ""]
    # Só sai o que o Claude diz que leu: as vozes prontas depois da exportação ficam, e o caso dos outros também.
    outro = os.path.basename(outro)
    novo = meu[:-len("tutorial")] + "9-tutorial"
    os.makedirs(os.path.join(casos_robo.PASTA, novo))
    assert tc.apagar("x") == 0
    assert tc.apagar(f"{meu}\n{outro}") == 1
    assert sorted(casos_robo.casos()) == sorted([outro, novo])


def test_o_log_publico_nao_tem_o_que_esta_escrito_na_tela(ligado, capsys):
    d = Celular([tela(no("Fulano de Tal", caixa=(0, 0, 500, 100)), no("Tela", caixa=(0, 600, 500, 700)))])
    rodar(d, "tocar:Tela; tocar?:Fulano; achar?:Fulano")
    saida = capsys.readouterr().out
    assert "Fulano" not in saida and "10.0.0.1" not in saida


def test_a_cota_do_dia_de_um_modelo_de_voz_passa_ao_seguinte(pasta, monkeypatch, capsys):
    import api_gemini
    import narracao_shopee_video as narracao
    import videos
    from cryptography.fernet import Fernet
    modelos = SimpleNamespace(list=lambda: [SimpleNamespace(name=f"models/{n}") for n in (
        "gemini-9-pro-tts", "gemini-9.5-flash-tts", "gemini-9-flash", "gemini-9-flash-tts")])
    monkeypatch.setattr(api_gemini, "cliente_da_gratis", lambda: SimpleNamespace(models=modelos))
    monkeypatch.setattr(videos, "palavras_faladas", lambda caminho: [(0.0, 0.4, "Oi")])
    pedidos, pausas = [], []

    def falar(cliente, modelo, texto, voz, jeito, destino):
        pedidos.append((modelo, texto))
        if modelo == "gemini-9-flash-tts" and len(pedidos) > 1:
            raise RuntimeError("429 RESOURCE_EXHAUSTED")
        with open(destino, "wb") as arquivo:
            arquivo.write(b"som")
        return 2.0
    monkeypatch.setattr(narracao, "falar_pelo_google", falar)
    chave = Fernet.generate_key()
    falas = {"falas": [{"nome": n, "texto": n, "voz": "Gacrux", "jeito": ""} for n in ("um", "dois", "tres")]}
    cifrado = Fernet(chave).encrypt(json.dumps(falas).encode()).decode()
    assert tc.gravar_vozes(cifrado, chave, pausa=pausas.append) is True
    # O modelo de sempre primeiro; na cota, uma espera, e a do dia passa ao seguinte, que faz o resto. O Pro nunca entra.
    assert pedidos == [("gemini-9-flash-tts", "um"), ("gemini-9-flash-tts", "dois"), ("gemini-9-flash-tts", "dois"),
                       ("gemini-9.5-flash-tts", "dois"), ("gemini-9.5-flash-tts", "tres")]
    assert pausas.count(narracao.ESPERA_DA_COTA) == 1
    feitas = json.load(open(os.path.join(tc.PASTA_DA_VEZ, "vozes.json"), encoding="utf-8"))["falas"]
    assert [f["modelo"] for f in feitas.values()] == ["gemini-9-flash-tts", "gemini-9.5-flash-tts", "gemini-9.5-flash-tts"]
    assert "3 de 3" in capsys.readouterr().out
