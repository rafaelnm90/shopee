"""O gravador das aulas do curso pelo celular do robô (cursos_robo, P288 3)."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
import zlib

import pytest

import cursos_robo
from conftest import consultar, sem_deploy_no_meio

# O robô no meio do curso: com ele terminado (CURSO_EM_ANDAMENTO = False), estes testes continuam valendo (conftest).
pytestmark = pytest.mark.usefixtures("curso_em_andamento")


class Feito:
    def __init__(self, returncode=0, stdout="", stderr=""):
        self.returncode, self.stdout, self.stderr = returncode, stdout, stderr


class Resposta:
    def __init__(self, dados):
        self.dados = dados

    def read(self):
        return self.dados

    def __enter__(self):
        return self

    def __exit__(self, *erro):
        return False


def test_gravador_grava_sem_janela_sem_tocar_no_celular_e_no_tempo(tmp_path):
    destino = str(tmp_path / "aula.mkv")
    chamados = []

    def rodar(comando, **opcoes):
        chamados.append((comando, opcoes))
        with open(destino, "wb") as arquivo:
            arquivo.write(b"gravacao")
        return Feito()

    assert cursos_robo.gravar("celular:5555", 20, destino, rodar=rodar) == (True, "gravado")
    comando, opcoes = chamados[0]
    assert comando[:3] == ["scrcpy", "-s", "celular:5555"]
    # Sem o som da gravação, o gravador para (--require-audio): a aula nunca toca alto no quarto do Rafael.
    for opcao in ("--no-window", "--no-playback", "--no-control", "--require-audio", f"--record={destino}",
                  "--record-format=mkv", "--time-limit=20"):
        assert opcao in comando
    assert opcoes["timeout"] == 20 + cursos_robo.FOLGA_DO_GRAVADOR
    assert opcoes["env"]["SDL_VIDEODRIVER"] == opcoes["env"]["SDL_AUDIODRIVER"] == "dummy"


def test_gravacao_que_nao_sai_da_um_motivo_fixo_sem_o_endereco_do_celular(tmp_path):
    destino = str(tmp_path / "aula.mkv")
    for saida, motivo in (("ERROR: Could not find any ADB device celular:5555", "o celular não respondeu ao gravador"),
                          ("ERROR: Audio capture failed (celular:5555)", "o som do celular não pôde ser gravado"),
                          ("algo inesperado com celular:5555", "a gravação não saiu")):
        ok, texto = cursos_robo.gravar("celular:5555", 5, destino,
                                       rodar=lambda comando, saida=saida, **opcoes: Feito(1, stderr=saida))
        assert (ok, texto) == (False, motivo)
        assert "celular:5555" not in texto

    def sem_o_gravador(comando, **opcoes):
        raise FileNotFoundError("scrcpy")

    ok, texto = cursos_robo.gravar("celular:5555", 5, destino, rodar=sem_o_gravador)
    assert not ok and "instalar-gravador" in texto

    def demorou(comando, **opcoes):
        raise subprocess.TimeoutExpired(comando, opcoes["timeout"])

    assert cursos_robo.gravar("celular:5555", 5, destino, rodar=demorou) == (False, "o gravador não terminou no prazo")


def test_instalar_nao_mexe_em_nada_com_a_versao_ja_instalada(monkeypatch):
    monkeypatch.setattr(cursos_robo.shutil, "which", lambda nome: "/usr/local/bin/scrcpy")
    chamados = []

    def rodar(comando, **opcoes):
        chamados.append(comando)
        return Feito(stdout=f"scrcpy {cursos_robo.VERSAO_DO_GRAVADOR} <https://github.com/Genymobile/scrcpy>\n")

    assert cursos_robo.instalar(rodar=rodar, abrir=None) is True
    assert chamados == [["/usr/local/bin/scrcpy", "--version"]]


def test_instalar_so_compila_com_a_parte_do_celular_conferida(monkeypatch, tmp_path, capsys):
    pasta = tmp_path / "scrcpy"
    monkeypatch.setattr(cursos_robo, "PASTA_DO_GRAVADOR", str(pasta))
    instalado = {"agora": False}
    monkeypatch.setattr(cursos_robo.shutil, "which",
                        lambda nome: "/usr/local/bin/scrcpy" if instalado["agora"] else None)
    chamados = []

    def rodar(comando, **opcoes):
        chamados.append(comando)
        if comando[:2] == ["git", "clone"]:
            os.makedirs(comando[-1])
        if comando[-1] == "install":
            instalado["agora"] = True
        if comando[-1] == "--version":
            return Feito(stdout=f"scrcpy {cursos_robo.VERSAO_DO_GRAVADOR}\n")
        return Feito()

    # A parte do celular que não bate com o SHA-256 da versão: nada é compilado nem instalado.
    assert cursos_robo.instalar(rodar=rodar, abrir=lambda url, timeout: Resposta(b"outra coisa")) is False
    assert not any(c[0] in ("meson", "ninja") or "ninja" in c[:3] for c in chamados)
    assert "o SHA-256 não bate" in capsys.readouterr().out
    # Com o SHA-256 da versão, compila, instala e confere a versão no fim.
    parte = b"parte do celular"
    monkeypatch.setattr(cursos_robo, "SHA256_DA_PARTE_DO_CELULAR", hashlib.sha256(parte).hexdigest())
    chamados.clear()
    assert cursos_robo.instalar(rodar=rodar, abrir=lambda url, timeout: Resposta(parte)) is True
    assert (pasta / "scrcpy-server").read_bytes() == parte
    assert [c[0] if c[0] != "sudo" else " ".join(c[:4]) for c in chamados] == [
        "sudo -n apt-get update", "sudo -n env DEBIAN_FRONTEND=noninteractive", "git", "meson", "ninja",
        "sudo -n ninja -C", "/usr/local/bin/scrcpy"]
    saida = capsys.readouterr().out
    assert f"gravador: instalado (scrcpy {cursos_robo.VERSAO_DO_GRAVADOR})" in saida


def test_passo_da_instalacao_que_falha_mostra_o_codigo_e_para(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(cursos_robo, "PASTA_DO_GRAVADOR", str(tmp_path / "scrcpy"))
    monkeypatch.setattr(cursos_robo.shutil, "which", lambda nome: None)
    chamados = []

    def rodar(comando, **opcoes):
        chamados.append(comando)
        return Feito(100, stderr="E: Unable to locate package libsdl2-dev")

    assert cursos_robo.instalar(rodar=rodar, abrir=None) is False
    assert len(chamados) == 1
    assert "lista de pacotes: falhou (código 100)" in capsys.readouterr().out


def test_problema_da_gravacao_preta_ou_muda():
    # P288 3: preta ou muda, o player não deixa gravar, e a gravação para.
    boa = {"segundos": 20, "tem_som": True, "som": -20.0, "brilho": 80}
    assert cursos_robo.problema(boa) == ""
    assert cursos_robo.problema(dict(boa, segundos=0)) == "a gravação saiu vazia"
    assert cursos_robo.problema(dict(boa, brilho=3)) == "a imagem saiu preta"
    assert cursos_robo.problema(dict(boa, brilho=None)) == "a imagem saiu preta"
    assert cursos_robo.problema(dict(boa, tem_som=False, som=None)) == "a gravação saiu sem o som"
    assert cursos_robo.problema(dict(boa, som=None)) == "o som saiu mudo"
    # O som baixo com a fala reconhecida serve: o player deixou gravar (22/11, uma aula a -61,5 LUFS com 180
    # palavras reconhecidas em 60 s); sem fala reconhecida, continua mudo.
    baixo = dict(boa, som=-61.5)
    assert cursos_robo.problema(baixo, palavras=180) == ""
    assert cursos_robo.problema(baixo) == cursos_robo.problema(baixo, palavras=0) == "o som saiu mudo"
    # P373 1 (10/12/2026): a escura com a fala ouvida serve (a aula 21 do curso 7: um encontro com a tela compartilhada
    # pequena no meio do preto, brilho 6, 2.951 palavras em 20 min); o preto puro (0) e a escura sem fala, não.
    escura = {"segundos": 1215, "tem_som": True, "som": -47.3, "brilho": 6}
    assert cursos_robo.problema(escura, palavras=2951) == ""
    assert cursos_robo.problema(dict(escura, brilho=0), palavras=2951) == "a imagem saiu preta"
    assert cursos_robo.problema(dict(escura, brilho=None), palavras=2951) == "a imagem saiu preta"
    assert cursos_robo.problema(escura, palavras=40) == cursos_robo.problema(escura) == "a imagem saiu preta"
    assert cursos_robo.linha_dos_numeros(boa, 2, 30) == (
        "20 s, brilho 80, som -20.0 LUFS, 2 folha(s) de quadros, 30 palavra(s) na fala")
    assert cursos_robo.linha_dos_numeros(dict(boa, som=None, brilho=None)) == "20 s, sem quadros, som mudo"


def test_numeros_de_uma_gravacao_de_verdade(tmp_path):
    if not shutil.which("ffmpeg"):
        return
    imagem_com_som = tmp_path / "boa.mkv"
    preta = tmp_path / "preta.mkv"
    sem_som = tmp_path / "sem_som.mkv"
    for destino, video, audio in (
            (imagem_com_som, "testsrc=duration=4:size=320x240:rate=5", "sine=frequency=440:duration=4"),
            (preta, "color=c=black:duration=4:size=320x240:rate=5", "sine=frequency=440:duration=4"),
            (sem_som, "testsrc=duration=4:size=320x240:rate=5", None)):
        comando = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", video]
        if audio:
            comando += ["-f", "lavfi", "-i", audio, "-shortest"]
        subprocess.run(comando + [str(destino)], check=True)
    medidos = cursos_robo.numeros(str(imagem_com_som))
    assert medidos["segundos"] == 4 and medidos["tem_som"] and medidos["som"] > -40 and medidos["brilho"] > 40
    assert cursos_robo.problema(medidos) == ""
    assert cursos_robo.problema(cursos_robo.numeros(str(preta))) == "a imagem saiu preta"
    assert cursos_robo.problema(cursos_robo.numeros(str(sem_som))) == "a gravação saiu sem o som"


def test_a_medida_do_volume_da_aula_longa_tem_o_prazo_pela_duracao(monkeypatch):
    # Aula de 3h11 (27/11): a medida do volume passou do prazo de sempre (120 s) e saiu vazia. O prazo cresce com a
    # duração da gravação.
    prazos = []
    monkeypatch.setattr(cursos_robo.videos, "tem_audio", lambda arquivo: True)
    monkeypatch.setattr(cursos_robo.videos, "duracao", lambda arquivo, timeout=30: 11460.0)
    monkeypatch.setattr(cursos_robo.videos, "volume_do_som",
                        lambda arquivo, timeout=120: prazos.append(timeout) or -20.04)
    monkeypatch.setattr(cursos_robo, "brilho", lambda arquivo: 80)
    assert cursos_robo.numeros("aula.mkv") == {"segundos": 11460, "tem_som": True, "som": -20.0, "brilho": 80}
    assert prazos == [502]
    assert cursos_robo.prazo_do_volume(60) == 122 and cursos_robo.prazo_do_volume(0) == 120


def test_para_o_claude_grava_a_fala_com_o_segundo_de_cada_trecho(monkeypatch, tmp_path):
    monkeypatch.setattr(cursos_robo.videos, "folhas_de_quadros", lambda arquivo, pasta, maximo: 3)
    monkeypatch.setattr(cursos_robo.videos, "fala_em_trechos",
                        lambda arquivo: [(0.5, "Bem-vindos à aula."), (64.25, "Agora o segundo passo.")])
    assert cursos_robo.para_o_claude("aula.mkv", str(tmp_path)) == (3, 7)
    assert (tmp_path / "fala.txt").read_text(encoding="utf-8") == (
        "[    0.5s] Bem-vindos à aula.\n[   64.2s] Agora o segundo passo.\n")
    # Sem o reconhecimento de voz, as folhas vão sem a fala.
    monkeypatch.setattr(cursos_robo.videos, "fala_em_trechos", lambda arquivo: None)
    os.remove(tmp_path / "fala.txt")
    assert cursos_robo.para_o_claude("aula.mkv", str(tmp_path)) == (3, None)
    assert not (tmp_path / "fala.txt").exists()


TELA_DO_LOGIN = """<hierarchy>
  <node class="android.widget.TextView" text="Acesse sua área de membros" bounds="[100,600][980,660]" />
  <node class="android.widget.EditText" text="" password="false" bounds="[40,700][1040,800]" />
  <node class="android.widget.EditText" text="" password="true" bounds="[40,840][1040,940]" />
  <node class="android.widget.Button" text="Entrar" bounds="[40,1000][1040,1100]" />
</hierarchy>"""
TELA_DO_CURSO = """<hierarchy>
  <node class="android.widget.TextView" text="Cursos" bounds="[0,100][300,160]" />
</hierarchy>"""


class Chrome:
    """O celular de mentira com o Chrome: as telas em sequência, os toques, as teclas e os comandos."""

    def __init__(self, *telas):
        self.telas, self.toques, self.teclas, self.comandos = list(telas), [], [], []

    def dump_hierarchy(self):
        return self.telas.pop(0) if len(self.telas) > 1 else self.telas[0]

    def click(self, x, y):
        self.toques.append((x, y))

    def press(self, tecla):
        self.teclas.append(tecla)

    def shell(self, partes):
        self.comandos.append(partes)


def _guardar_o_acesso(**campos):
    import db
    db.salvar_config("acessos_servidor", {"curso": campos})


def test_abrir_o_curso_pelo_link_guardado_sem_o_link_no_log(bm):
    celular = Chrome(TELA_DO_CURSO)
    assert cursos_robo.abrir_o_curso(celular) == (False, "sem o link do curso no Acessos do Servidor")
    assert celular.comandos == []
    _guardar_o_acesso(link="https://curso.exemplo.com/m/courses")
    ok, texto = cursos_robo.abrir_o_curso(celular)
    assert (ok, texto) == (True, "curso aberto no Chrome")
    # Sempre na mesma aba do Chrome (a marca do robô no pedido), sem juntar uma aba nova a cada vez.
    assert celular.comandos == [["am", "start", "-a", "android.intent.action.VIEW", "-d",
                                 "https://curso.exemplo.com/m/courses", "-p", "com.android.chrome",
                                 "--es", "com.android.browser.application_id", "cursos_robo"]]


def _guardar_a_lista(*cursos):
    import db
    db.salvar_config("acessos_servidor", {"cursos": list(cursos)})


def test_abrir_um_curso_da_lista_dos_guardados_pelo_numero_sem_o_link_no_log(bm):
    # Pedido de 13/12/2026, às 16:16: o Claude conhece os cursos guardados pelo Adicionar Curso ➕ antes da fila.
    celular = Chrome(TELA_DO_CURSO)
    assert cursos_robo.abrir_o_curso(celular, 1) == (False, "não há o curso 1 na lista dos guardados (0 guardado(s))")
    assert celular.comandos == []
    _guardar_a_lista({"nome": "Curso A", "link": "https://a.exemplo.com/entrar", "login": "a", "senha": "x"},
                     {"nome": "Curso B", "link": "https://b.exemplo.com/compras", "login": "b", "senha": "y"})
    ok, texto = cursos_robo.abrir_o_curso(celular, 2)
    assert (ok, texto) == (True, "curso 2 de 2 da lista aberto no Chrome")
    assert "exemplo" not in texto and "Curso B" not in texto
    assert celular.comandos == [["am", "start", "-a", "android.intent.action.VIEW", "-d",
                                 "https://b.exemplo.com/compras", "-p", "com.android.chrome",
                                 "--es", "com.android.browser.application_id", "cursos_robo"]]
    assert cursos_robo.abrir_o_curso(celular, 3) == (False, "não há o curso 3 na lista dos guardados (2 guardado(s))")
    assert cursos_robo.abrir_o_curso(celular, 0)[0] is False and len(celular.comandos) == 1
    # O curso que o robô grava continua no lugar dele, sem a lista.
    assert cursos_robo.abrir_o_curso(celular) == (False, "sem o link do curso no Acessos do Servidor")


def test_entrar_num_curso_da_lista_escreve_o_login_e_a_senha_dele(bm):
    escrever = lambda d, texto: d.escrever(texto)
    sem_pausa = lambda segundos: None
    celular = PaginaDeLogin()
    assert cursos_robo.entrar_no_curso(celular, escrever, lambda tela, alvo: None, pausa=sem_pausa, numero=1) == (
        False, "sem o login do curso 1 na lista dos guardados (0 guardado(s))")
    assert celular.toques == []
    _guardar_a_lista({"nome": "Outro", "link": "https://a.exemplo.com", "login": "outro@exemplo.com", "senha": "z"},
                     {"nome": "Este", "link": "https://b.exemplo.com", "login": EMAIL_DO_TESTE,
                      "senha": SENHA_DO_TESTE})
    assert cursos_robo.entrar_no_curso(celular, escrever, lambda tela, alvo: None, pausa=sem_pausa, numero=2) == (
        True, "login feito")
    assert celular.campos == {"email": EMAIL_DO_TESTE, "senha": SENHA_DO_TESTE}


def test_guardados_diz_so_numeros_no_log_e_os_nomes_e_sites_cifrados(bm, capsys, monkeypatch, tmp_path):
    # Pergunta do Rafael de 13/12/2026, às 16:56: o curso está cadastrado no robô? Sem o celular: o log público diz só
    # quantos e o sim ou não de cada campo; o nome e o site vão cifrados com a chave do servidor, sem o login e a senha.
    import json
    from cryptography.fernet import Fernet
    chave = Fernet.generate_key()
    linhas, cifrado = cursos_robo.resumo_dos_guardados(chave)
    assert linhas == ["0 curso(s) na lista dos guardados para depois"]
    assert json.loads(Fernet(chave).decrypt(cifrado.encode())) == []
    _guardar_a_lista({"nome": "Curso Alfa", "link": "https://plataforma.exemplo.com/compras", "login": "aluno@x.com",
                      "senha": "segredo-do-teste"},
                     {"nome": "Curso Beta", "link": "https://outro.exemplo.com", "login": "", "senha": ""})
    linhas, cifrado = cursos_robo.resumo_dos_guardados(chave)
    assert linhas == ["2 curso(s) na lista dos guardados para depois",
                      "curso 1: link sim, login sim, senha sim", "curso 2: link sim, login não, senha não"]
    aberto = json.loads(Fernet(chave).decrypt(cifrado.encode()))
    assert aberto == [{"numero": 1, "nome": "Curso Alfa", "site": "plataforma.exemplo.com"},
                      {"numero": 2, "nome": "Curso Beta", "site": "outro.exemplo.com"}]
    assert "segredo" not in json.dumps(aberto) and "aluno" not in json.dumps(aberto)
    # Pelo cursos_robo.yml: as linhas e o texto cifrado, nada mais.
    import registro_privado
    monkeypatch.setattr(registro_privado, "CHAVE_ARQUIVO", str(tmp_path / "chave_do_teste"))
    assert cursos_robo.main(["aulas", "guardados"]) == 0
    saida = capsys.readouterr().out
    assert "curso 1: link sim, login sim, senha sim" in saida and "números, nomes e sites, cifrados" in saida
    assert "Alfa" not in saida and "exemplo" not in saida and "segredo" not in saida


def test_o_endereco_de_uma_aula_sai_cifrado_e_sem_a_chave_de_acesso(monkeypatch, capsys):
    from cryptography.fernet import Fernet
    chave = Fernet.generate_key()
    lista = [{"nome": "A", "endereco": "https://site.exemplo/aula/1"}, {"nome": "B", "endereco": "https://site.exemplo/aula/2?token=abc&v=1"},
             {"nome": "C"}]
    monkeypatch.setattr(cursos_robo, "mapa_das_aulas", lambda: {"cursos": {"37": {"lista": lista}}})
    abrir = lambda qual: Fernet(chave).decrypt(cursos_robo.endereco_cifrado(qual, chave).encode()).decode()
    assert abrir("37:1") == "https://site.exemplo/aula/1" and abrir("37:2") == "https://site.exemplo/aula/2?token=…&v=1"
    # A aula sem o endereço, a que não existe e o pedido torto.
    assert {cursos_robo.endereco_cifrado(qual, chave) for qual in ("37:3", "37:4", "37:0", "38:1", "37", "", "a:b")} == {""}
    monkeypatch.setattr(cursos_robo, "endereco_cifrado", lambda qual: "gAAA" if qual == "37:1" else "")
    assert cursos_robo._aulas(["endereco", "37:1"]) == 0 and cursos_robo._aulas(["endereco", "37:9"]) == 2
    assert "gAAA" in (log := capsys.readouterr().out) and "site.exemplo" not in log


def test_campos_do_login_so_na_pagina_de_login():
    assert cursos_robo.campos_do_login(TELA_DO_LOGIN) == ((540, 750), (540, 890))
    assert cursos_robo.campos_do_login(TELA_DO_CURSO) is None
    assert cursos_robo.campos_do_login("<quebrado") is None


EMAIL_DO_TESTE = "aluno@exemplo.com"
SENHA_DO_TESTE = "senha do curso"


class PaginaDeLogin:
    """
    O Chrome de mentira na página de login, como no Motorola em 22/11: o teclado aberto sobe a página
    560 px, o toque fora dos campos (numa tecla) deixa o cursor onde estava, e o Enter só entra com o
    e-mail no campo de e-mail e a senha no de senha.
    """

    def __init__(self, entra_pelo_enter=True, senha_sem_cursor=False, preenchimento=False, teclado_cobre=False,
                 recusa=False, so_a_beirada=False):
        # Como no curso guardado 3, em 25/12/2026, às 17h08: da senha só aparece uma beirada, embaixo da faixa de senhas do
        # teclado, e o toque nela não pega.
        self.so_a_beirada = so_a_beirada
        self.foco, self.teclado, self.entrou = None, False, False
        self.campos = {"email": "", "senha": ""}
        self.toques, self.teclas = [], []
        self.entra_pelo_enter, self.senha_sem_cursor = entra_pelo_enter, senha_sem_cursor
        # Como no curso guardado 2, em 25/12/2026: a página não sobe com o teclado, e só o campo com o cursor fica à vista.
        self.teclado_cobre, self.recusa = teclado_cobre, recusa
        # A janela do gerenciador de senhas do Chrome (23/11/2026): abre no 1º toque num campo, cobre a página e sai
        # pela tecla voltar, sem deixar o cursor no campo.
        self.preenchimento, self.folha, self.folha_fechada = preenchimento, False, False

    def _caixas(self):
        sobe = 560 if self.teclado else 0
        return {"email": (42, 1369 - sobe, 1039, 1492 - sobe), "senha": (42, 1542 - sobe, 900, 1666 - sobe)}

    def dump_hierarchy(self):
        if self.entrou:
            return TELA_DO_CURSO
        if self.folha:
            return ('<hierarchy><node class="android.widget.TextView" '
                    'resource-id="com.android.chrome:id/touch_to_fill_sheet_title" text="Usar a senha salva?" '
                    'bounds="[0,1780][1080,1850]" /><node class="android.widget.Button" '
                    'resource-id="com.android.chrome:id/touch_to_fill_button_title" text="Continuar" '
                    'bounds="[40,2200][1040,2340]" /></hierarchy>')
        nos = "".join(
            f'<node class="android.widget.EditText" text="" password="{str(nome == "senha").lower()}" '
            f'focused="{str(self.foco == nome).lower()}" bounds="[{x1},{y1}][{x2},{y2}]" />'
            for nome, (x1, y1, x2, y2) in self._caixas().items()
            if not (self.teclado_cobre and self.teclado) or nome == self.foco)
        return (f'<hierarchy>{nos}<node class="android.widget.Button" text="Entrar" '
                'bounds="[42,1800][1039,1900]" /></hierarchy>')

    def click(self, x, y):
        self.toques.append((x, y))
        for nome, (x1, y1, x2, y2) in self._caixas().items():
            if x1 <= x <= x2 and y1 <= y <= y2 and self.preenchimento and not self.folha_fechada:
                self.folha = True
            elif x1 <= x <= x2 and y1 <= y <= y2 and not (nome == "senha" and (self.senha_sem_cursor or self.so_a_beirada)):
                self.foco, self.teclado = nome, True

    def escrever(self, texto):
        if self.foco:
            self.campos[self.foco] = texto

    def press(self, tecla):
        self.teclas.append(tecla)
        if tecla == "back" and self.folha:
            self.folha, self.folha_fechada = False, True
            return
        if tecla == cursos_robo.TECLA_TAB:
            self.foco = self.foco if self.senha_sem_cursor else "senha"
            return
        certo = self.campos == {"email": EMAIL_DO_TESTE, "senha": SENHA_DO_TESTE} and not self.recusa
        self.entrou = tecla == "enter" and certo and self.entra_pelo_enter


def test_entrar_no_curso_escreve_o_login_guardado_e_confere_que_passou(bm):
    escrever = lambda d, texto: d.escrever(texto)
    achar = lambda tela, alvo: (540, 1850) if alvo == "Entrar" and "Entrar" in tela else None
    sem_pausa = lambda segundos: None
    # Sem o e-mail e a senha guardados, nada é tocado.
    celular = Chrome(TELA_DO_LOGIN)
    assert cursos_robo.entrar_no_curso(celular, escrever, achar, pausa=sem_pausa) == (
        False, "sem o login do curso no Acessos do Servidor")
    assert celular.toques == []
    _guardar_o_acesso(link="https://curso.exemplo.com", email=EMAIL_DO_TESTE, senha=SENHA_DO_TESTE)
    # Fora da página de login, também não.
    celular = Chrome(TELA_DO_CURSO)
    assert cursos_robo.entrar_no_curso(celular, escrever, achar, pausa=sem_pausa) == (
        False, "a tela não é a de login do curso")
    assert celular.toques == []
    # Na página de login: o teclado do e-mail sobe a página, e a senha é tocada no lugar novo do campo
    # (no de antes, o toque caía no teclado e a senha ia para o campo do e-mail).
    celular = PaginaDeLogin()
    assert cursos_robo.entrar_no_curso(celular, escrever, achar, pausa=sem_pausa) == (True, "login feito")
    assert celular.toques == [(540, 1430), (471, 1044)] and celular.teclas == ["enter"]
    assert celular.campos == {"email": EMAIL_DO_TESTE, "senha": SENHA_DO_TESTE}
    # O Enter não entrou: toca no Entrar; continuando no login, diz que não passou.
    celular = PaginaDeLogin(entra_pelo_enter=False)
    assert cursos_robo.entrar_no_curso(celular, escrever, achar, pausa=sem_pausa) == (
        False, "o login não passou (a página de login continua)")
    assert celular.toques[-1] == (540, 1850)


def test_entrar_no_curso_fecha_a_janela_de_senhas_do_chrome_e_escreve_o_login_guardado(bm):
    # 23/11/2026, 10:05: o toque no campo do e-mail abriu a janela do gerenciador de senhas do Chrome, que cobre a
    # página, e o login parou ("o cursor não ficou no campo certo"). Ela sai pela tecla voltar, sem nada escolhido nela,
    # e o campo é tocado de novo.
    _guardar_o_acesso(link="https://curso.exemplo.com", email=EMAIL_DO_TESTE, senha=SENHA_DO_TESTE)
    celular = PaginaDeLogin(preenchimento=True)
    escrever = lambda d, texto: d.escrever(texto)
    achar = lambda tela, alvo: None
    assert cursos_robo.entrar_no_curso(celular, escrever, achar, pausa=lambda s: None) == (True, "login feito")
    assert celular.campos == {"email": EMAIL_DO_TESTE, "senha": SENHA_DO_TESTE}
    assert celular.teclas == ["back", "enter"] and celular.toques[:2] == [(540, 1430), (540, 1430)]
    assert all(not (40 <= x <= 1040 and 2200 <= y <= 2340) for x, y in celular.toques)


def test_entrar_no_curso_nunca_escreve_a_senha_fora_do_campo_de_senha(bm):
    _guardar_o_acesso(link="https://curso.exemplo.com", email=EMAIL_DO_TESTE, senha=SENHA_DO_TESTE)
    celular = PaginaDeLogin(senha_sem_cursor=True)
    escrever = lambda d, texto: d.escrever(texto)
    assert cursos_robo.entrar_no_curso(celular, escrever, lambda tela, alvo: None, pausa=lambda s: None) == (
        False, "o cursor não ficou no campo certo do login")
    # O cursor ficou no e-mail, também depois do Tab: a senha não foi escrita em lugar nenhum, e nada foi enviado.
    assert celular.campos == {"email": EMAIL_DO_TESTE, "senha": ""} and celular.teclas == [cursos_robo.TECLA_TAB]


def test_o_toque_na_beirada_da_senha_que_nao_pega_da_lugar_ao_tab(bm):
    _guardar_o_acesso(link="https://curso.exemplo.com", email=EMAIL_DO_TESTE, senha=SENHA_DO_TESTE)
    celular = PaginaDeLogin(so_a_beirada=True)
    assert cursos_robo.entrar_no_curso(celular, lambda d, texto: d.escrever(texto), lambda tela, alvo: None, pausa=lambda s: None) == (
        True, "login feito")
    assert celular.campos == {"email": EMAIL_DO_TESTE, "senha": SENHA_DO_TESTE}
    assert celular.teclas == [cursos_robo.TECLA_TAB, "enter"] and len(celular.toques) == 2


def test_a_senha_embaixo_do_teclado_e_achada_pelo_tab(bm, monkeypatch):
    # 25/12/2026, às 15h17: no curso guardado 2, o teclado aberto pelo e-mail cobriu a senha, o campo saiu da leitura da
    # tela, e o login parou ("a página de login mudou no meio").
    _guardar_a_lista({"nome": "Curso", "link": "https://plataforma.exemplo", "login": EMAIL_DO_TESTE,
                      "senha": SENHA_DO_TESTE})
    casos = []
    monkeypatch.setattr(cursos_robo, "guardar_o_caso", lambda d, motivo, resultado, passo: casos.append(
        (motivo, resultado, passo)))
    escrever = lambda d, texto: d.escrever(texto)
    nada = lambda tela, alvo: None
    celular = PaginaDeLogin(teclado_cobre=True)
    assert cursos_robo.entrar_no_curso(celular, escrever, nada, pausa=lambda s: None, numero=1) == (True, "login feito")
    assert celular.campos == {"email": EMAIL_DO_TESTE, "senha": SENHA_DO_TESTE} and casos == []
    assert celular.teclas == [cursos_robo.TECLA_TAB, "enter"] and celular.toques == [(540, 1430)]
    # O Tab que não chega à senha: nada é escrito fora do campo dela, e a tela fica nos casos.
    celular = PaginaDeLogin(teclado_cobre=True, senha_sem_cursor=True)
    assert cursos_robo.entrar_no_curso(celular, escrever, nada, pausa=lambda s: None, numero=1) == (
        False, "o cursor não ficou no campo certo do login")
    assert celular.campos == {"email": EMAIL_DO_TESTE, "senha": ""} and "enter" not in celular.teclas
    assert casos == [("o cursor não ficou no campo certo do login", "login não feito", "entrar no curso")]
    # A senha recusada, só com o campo dela à vista: a página ainda é a do login.
    celular = PaginaDeLogin(teclado_cobre=True, recusa=True)
    assert cursos_robo.entrar_no_curso(celular, escrever, nada, pausa=lambda s: None, numero=1) == (
        False, "o login não passou (a página de login continua)")


def _tecla(caixa, rotulo, id_=""):
    x1, y1, x2, y2 = caixa
    return (f'<node package="com.google.android.inputmethod.latin" class="android.widget.Button" resource-id="{id_}" '
            f'content-desc="{rotulo}" bounds="[{x1},{y1}][{x2},{y2}]" />')


class PaginaComOTecladoPorCima(PaginaDeLogin):
    """
    A página de login do curso guardado 2 em 31/12/2026, às 18h59, com os lugares do Motorola: ela não sobe com o teclado, o meio do campo
    da senha fica em cima do Traduzir da faixa dele, e o toque ali abre o aviso do tradutor, que cobre a página e só sai pela tecla voltar
    (o OK nunca é tocado).
    """
    TRADUZIR, AVISO_OK = (456, 1637, 624, 1753), (695, 1335, 926, 1461)

    def __init__(self, aviso_aberto=False):
        super().__init__()
        self.aviso = aviso_aberto

    def _caixas(self):
        return {"email": (42, 1364, 1039, 1477), "senha": (42, 1597, 1039, 1710)}

    def dump_hierarchy(self):
        if self.aviso:
            return ('<hierarchy>' + _tecla((154, 1062, 926, 1130), "Usando o Google Tradutor", "android:id/alertTitle")
                    + _tecla((154, 1335, 435, 1461), "Cancelar", "android:id/button3") + _tecla(self.AVISO_OK, "OK", "android:id/button1")
                    + '</hierarchy>')
        tela = super().dump_hierarchy()
        if self.entrou or not self.teclado:
            return tela
        return tela.replace("</hierarchy>", _tecla(self.TRADUZIR, "Traduzir") + _tecla((5, 1774, 112, 1928), "q") + "</hierarchy>")

    def click(self, x, y):
        x1, y1, x2, y2 = self.TRADUZIR
        assert not self.aviso, "nenhum toque com o aviso do tradutor aberto"
        if self.teclado and y >= y1:
            self.toques.append((x, y))
            self.aviso = x1 <= x <= x2 and y <= y2
            return
        super().click(x, y)

    def press(self, tecla):
        if self.aviso:
            self.teclas.append(tecla)
            self.aviso = tecla != "back"
        else:
            super().press(tecla)


def test_a_senha_embaixo_da_faixa_do_teclado_vai_pelo_tab_e_o_aviso_do_tradutor_sai_pelo_voltar(bm):
    # 31/12/2026, às 18h59: o toque na senha caiu no Traduzir do teclado, e o aviso dele parou o login ("a página de login mudou no meio")
    # e as aulas de depois, que o acharam por cima da página.
    _guardar_a_lista({"nome": "Curso", "link": "https://plataforma.exemplo", "login": EMAIL_DO_TESTE, "senha": SENHA_DO_TESTE})
    escrever = lambda d, texto: d.escrever(texto)
    nada = lambda tela, alvo: None
    celular = PaginaComOTecladoPorCima()
    assert cursos_robo.entrar_no_curso(celular, escrever, nada, pausa=lambda s: None, numero=1) == (True, "login feito")
    assert celular.campos == {"email": EMAIL_DO_TESTE, "senha": SENHA_DO_TESTE}
    assert celular.toques == [(540, 1420)] and celular.teclas == [cursos_robo.TECLA_TAB, "enter"]
    # O aviso que já estava aberto sai pela tecla voltar antes de tudo, sem o OK, e o login segue.
    celular = PaginaComOTecladoPorCima(aviso_aberto=True)
    assert cursos_robo.janela_do_teclado(celular.dump_hierarchy()) is True
    assert cursos_robo.entrar_no_curso(celular, escrever, nada, pausa=lambda s: None, numero=1) == (True, "login feito")
    assert celular.teclas == ["back", cursos_robo.TECLA_TAB, "enter"] and celular.toques == [(540, 1420)]
    # Só o teclado aberto, sem o aviso, não é uma janela para fechar.
    celular.entrou, celular.teclado = False, True
    assert cursos_robo.janela_do_teclado(celular.dump_hierarchy()) is False


def test_o_campo_de_uma_etapa_embaixo_do_teclado_e_tocado_so_com_ele_fechado(bm):
    celular = PaginaComOTecladoPorCima()
    celular.foco, celular.teclado = "email", True
    apertar = celular.press

    def press(tecla):
        if tecla == "back" and celular.teclado and not celular.aviso:
            celular.teclas.append(tecla)
            celular.teclado = False
        else:
            apertar(tecla)
    celular.press = press
    ok, porque = cursos_robo._escrever_no_campo(celular, lambda d, texto: d.escrever(texto), lambda s: None,
                                                lambda tela: (cursos_robo.campos_do_login(tela) or (None, None))[1], True, SENHA_DO_TESTE)
    assert (ok, porque) == (True, "") and celular.campos["senha"] == SENHA_DO_TESTE
    assert celular.teclas == ["back"] and celular.toques == [(540, 1653)]


# O login em etapas, na forma das telas do curso guardado 1 no Motorola (13/12/2026, às 20:09), com o endereço inventado.
BARRA_DO_CHROME = ('<node class="android.widget.EditText" resource-id="com.android.chrome:id/url_bar" '
                   'text="plataforma.exemplo/signin" password="false" focused="false" clickable="true" '
                   'bounds="[211,120][691,267]" />')
CRIE_SUA_CONTA = ('<node class="android.view.View" text="" content-desc="Crie sua conta" clickable="true" '
                  'bounds="[693,1359][942,1403]" />')
OPCOES_DO_LOGIN = {"Continuar com e-mail": (131, 849, 950, 957), "Continuar com WhatsApp": (131, 986, 950, 1096),
                   "Continuar com SMS": (131, 1122, 950, 1230)}


def _tela_da_escolha(opcoes=OPCOES_DO_LOGIN):
    botoes = "".join(f'<node class="android.view.View" text="" content-desc="{rotulo}" clickable="true" '
                     f'bounds="[{x1},{y1}][{x2},{y2}]" /><node class="android.widget.Button" text="{rotulo}" '
                     f'clickable="true" bounds="[{x1},{y1}][{x2},{y2}]" />'
                     for rotulo, (x1, y1, x2, y2) in opcoes.items())
    return (f'<hierarchy><node class="android.widget.TextView" text="Faça seu login" bounds="[343,666][735,731]" />'
            f'{botoes}{CRIE_SUA_CONTA}{BARRA_DO_CHROME}</hierarchy>')


def _tela_do_campo(campo, foco, botao="Continuar", aviso=""):
    senha = str(campo == "password").lower()
    return (f'<hierarchy><node class="android.widget.TextView" text="Faça seu login{aviso}" '
            f'bounds="[246,744][832,802]" /><node class="android.widget.EditText" resource-id="{campo}" text="" '
            f'password="{senha}" focused="{str(foco).lower()}" clickable="true" bounds="[131,907][950,1015]" />'
            f'<node class="android.widget.Button" text="{botao}" clickable="true" bounds="[131,1054][950,1162]" />'
            f'{CRIE_SUA_CONTA}{BARRA_DO_CHROME}</hierarchy>')


class LoginEmEtapas:
    """
    O Chrome de mentira no login em etapas (o do curso guardado 1): a escolha de como entrar, o e-mail com o Continuar e a
    senha.
    O e-mail certo leva à senha (ou à tela do código, com pede_codigo), pelo Enter ou só pelo Continuar
    (continuar_pelo_botao); a senha certa entra.
    """

    def __init__(self, continuar_pelo_botao=False, pede_codigo=False, volta_ao_email=False,
                 codigo_depois_da_senha=False):
        self.tela, self.foco, self.toques, self.teclas = "escolha", False, [], []
        self.campos = {"email": "", "senha": ""}
        self.continuar_pelo_botao, self.pede_codigo, self.volta_ao_email = (continuar_pelo_botao, pede_codigo,
                                                                            volta_ao_email)
        self.codigo_depois_da_senha = codigo_depois_da_senha

    def dump_hierarchy(self):
        if self.tela == "escolha":
            return _tela_da_escolha()
        if self.tela == "email":
            return _tela_do_campo("email", self.foco)
        if self.tela == "senha":
            return _tela_do_campo("password", self.foco, botao="Entrar")
        if self.tela == "codigo":
            return _tela_do_campo("otp", self.foco, aviso=". Digite o código que enviamos")
        return TELA_DO_CURSO

    def click(self, x, y):
        self.toques.append((x, y))
        if self.tela == "escolha" and 849 <= y <= 957:
            self.tela, self.foco = "email", False
        elif self.tela in ("email", "senha", "codigo") and 907 <= y <= 1015:
            self.foco = True
        elif self.tela == "email" and 1054 <= y <= 1162:
            self._seguir_do_email()

    def escrever(self, texto):
        if self.foco and self.tela in ("email", "senha"):
            self.campos[self.tela] = texto

    def _seguir_do_email(self):
        if self.campos["email"] == EMAIL_DO_TESTE:
            if self.volta_ao_email:
                self.campos["email"] = ""
            else:
                self.tela = "codigo" if self.pede_codigo else "senha"
            self.foco = False

    def press(self, tecla):
        self.teclas.append(tecla)
        if tecla != "enter":
            return
        if self.tela == "email" and not self.continuar_pelo_botao:
            self._seguir_do_email()
        elif self.tela == "senha" and self.campos["senha"] == SENHA_DO_TESTE:
            self.tela = "codigo" if self.codigo_depois_da_senha else "dentro"


def test_etapa_do_login_reconhece_cada_tela_do_login_em_etapas():
    assert cursos_robo.etapa_do_login(_tela_da_escolha()) == ("escolha", (540, 903))
    assert cursos_robo.etapa_do_login(_tela_do_campo("email", False)) == ("email", (540, 961), (540, 1108))
    assert cursos_robo.etapa_do_login(_tela_do_campo("password", True, botao="Entrar")) == (
        "senha", (540, 961), (540, 1108))
    assert cursos_robo.etapa_do_login(_tela_do_campo("otp", False, aviso=". Digite o código que enviamos")) == (
        "codigo", None)
    # Só a entrada pelo e-mail: sem ela, nem o WhatsApp, nem o SMS, nem o Google.
    sem_email = {"Continuar com WhatsApp": (131, 986, 950, 1096), "Continuar com Google": (131, 1122, 950, 1230)}
    assert cursos_robo.etapa_do_login(_tela_da_escolha(sem_email)) is None
    # O e-mail e a senha juntos vão pelo caminho de sempre; a página do curso, a barra do Chrome sozinha e a leitura
    # quebrada não são etapa nenhuma.
    assert cursos_robo.etapa_do_login(TELA_DO_LOGIN.replace('text=""', 'text="" resource-id="email"', 1)) is None
    assert cursos_robo.etapa_do_login(TELA_DO_CURSO) is None
    assert cursos_robo.etapa_do_login(f"<hierarchy>{BARRA_DO_CHROME}</hierarchy>") is None
    assert cursos_robo.etapa_do_login("<quebrado") is None


def test_entrar_no_curso_em_etapas_escolhe_o_email_e_escreve_a_senha_so_no_campo_dela(bm, monkeypatch):
    # 13/12/2026, às 20:09: o curso guardado 1 abriu na escolha de como entrar, e o login parou ("a tela não
    # é a de login do curso"), porque só entrava com o e-mail e a senha na mesma tela.
    _guardar_a_lista({"nome": "Curso", "link": "https://plataforma.exemplo", "login": EMAIL_DO_TESTE,
                      "senha": SENHA_DO_TESTE})
    casos = []
    monkeypatch.setattr(cursos_robo, "guardar_o_caso", lambda *a: casos.append(a))
    escrever = lambda d, texto: d.escrever(texto)
    nada = lambda tela, alvo: None
    celular = LoginEmEtapas()
    assert cursos_robo.entrar_no_curso(celular, escrever, nada, pausa=lambda s: None, numero=1) == (
        True, "login feito em etapas")
    # O login que deu certo não guarda caso nenhum.
    assert casos == []
    assert celular.campos == {"email": EMAIL_DO_TESTE, "senha": SENHA_DO_TESTE} and celular.tela == "dentro"
    # Nenhum toque no WhatsApp, no SMS ou no "Crie sua conta".
    assert all(not (986 <= y <= 1230) and not (1359 <= y <= 1403) for _x, y in celular.toques)
    # O Enter do e-mail não seguiu: o Continuar da etapa é tocado.
    celular = LoginEmEtapas(continuar_pelo_botao=True)
    assert cursos_robo.entrar_no_curso(celular, escrever, nada, pausa=lambda s: None, numero=1) == (
        True, "login feito em etapas")
    assert (540, 1108) in celular.toques


def _porta_da_area(quem="Plataforma Exemplo", barra="area.plataformaexemplo.test/login?curso=1"):
    """A página do curso guardado 2 com a sessão vencida, na forma da tela das 16h46 de 27/12/2026: nenhum campo, só o botão."""
    return ('<hierarchy><node class="android.widget.TextView" text="Acessar área de membros" bounds="[42,1062][1039,1149]" />'
            f'<node class="android.widget.Button" text="{quem} Fazer login com {quem}" clickable="true" bounds="[283,1553][795,1663]" />'
            '<node class="android.widget.EditText" resource-id="com.android.chrome:id/url_bar" clickable="true" '
            f'text="{barra}" password="false" focused="false" bounds="[211,120][691,267]" /></hierarchy>')


class PortaDaArea(PaginaDeLogin):
    """O Chrome na porta da área de membros: o botão da plataforma leva à página com o e-mail e a senha."""

    def __init__(self):
        super().__init__()
        self.na_porta = True

    def dump_hierarchy(self):
        return _porta_da_area() if self.na_porta else super().dump_hierarchy()

    def click(self, x, y):
        if self.na_porta:
            self.toques.append((x, y))
            self.na_porta = not (283 <= x <= 795 and 1553 <= y <= 1663)
        else:
            super().click(x, y)


def test_a_porta_da_area_de_membros_so_com_o_login_da_propria_plataforma():
    # 27/12/2026, às 16h32: a 1ª aula do curso 32 não abriu quatro vezes, com o robô parado nesta página.
    assert cursos_robo.etapa_do_login(_porta_da_area()) == ("escolha", (539, 1608))
    # O login de fora nunca, nem com o nome dele no endereço; nem o de outra plataforma, nem sem a barra à vista.
    assert cursos_robo.etapa_do_login(_porta_da_area("Google", "accounts.google.com/signin")) is None
    assert cursos_robo.etapa_do_login(_porta_da_area("Google")) is None
    assert cursos_robo.etapa_do_login(_porta_da_area("Outra Coisa")) is None
    assert cursos_robo.etapa_do_login(_porta_da_area().replace("url_bar", "outro")) is None


def test_o_robo_passa_pela_porta_da_area_de_membros_e_entra_com_o_acesso_guardado(bm, monkeypatch):
    _guardar_a_lista({"nome": "Curso", "link": "https://plataforma.exemplo", "login": EMAIL_DO_TESTE,
                      "senha": SENHA_DO_TESTE})
    casos = []
    monkeypatch.setattr(cursos_robo, "guardar_o_caso", lambda *a: casos.append(a))
    celular = PortaDaArea()
    assert cursos_robo.entrar_no_curso(celular, lambda d, texto: d.escrever(texto), lambda tela, alvo: None, pausa=lambda s: None,
                                       numero=1) == (True, "login feito")
    assert celular.campos == {"email": EMAIL_DO_TESTE, "senha": SENHA_DO_TESTE} and casos == []
    assert celular.toques == [(539, 1608), (540, 1430), (471, 1044)]


def _escolha_da_conta(conta=EMAIL_DO_TESTE, barra="painel.plataformaexemplo.test/sso?curso=2"):
    """A escolha da conta já aberta na plataforma, na forma da tela das 5h48 de 28/12/2026: um botão por conta e o "Usar outra conta"."""
    return ('<hierarchy><node class="android.widget.TextView" text="Escolha uma conta" bounds="[0,1057][1080,1154]" />'
            '<node class="android.widget.TextView" text="para continuar para Curso" bounds="[0,1193][1080,1251]" />'
            f'<node class="android.widget.Button" text="{conta} {conta}" clickable="true" bounds="[42,1416][1039,1616]" />'
            '<node class="android.widget.Button" text="Usar outra conta" clickable="true" bounds="[42,1655][1039,1855]" />'
            '<node class="android.widget.EditText" resource-id="com.android.chrome:id/url_bar" clickable="true" '
            f'text="{barra}" password="false" focused="false" bounds="[211,120][691,267]" /></hierarchy>')


class PortaComAConta(PortaDaArea):
    """A porta da área de membros com a plataforma já aberta: o botão dela leva à escolha da conta, e a conta entra sem a senha."""

    def __init__(self, conta=EMAIL_DO_TESTE):
        super().__init__()
        self.conta, self.na_conta = conta, True

    def dump_hierarchy(self):
        return _escolha_da_conta(self.conta) if self.na_conta and not self.na_porta else super().dump_hierarchy()

    def click(self, x, y):
        if self.na_porta or not self.na_conta:
            super().click(x, y)
            return
        self.toques.append((x, y))
        self.na_conta = not (42 <= x <= 1039 and 1416 <= y <= 1855)
        self.entrou = not self.na_conta and y <= 1616


def test_a_escolha_da_conta_so_da_propria_plataforma_e_so_na_conta_do_acesso_guardado():
    assert cursos_robo.etapa_do_login(_escolha_da_conta()) == ("conta", None)
    assert cursos_robo.conta_para_entrar(_escolha_da_conta(), EMAIL_DO_TESTE.upper()) == (540, 1516)
    # A conta de outra pessoa nunca: com ela na lista, o caminho é o "Usar outra conta", que leva ao e-mail.
    assert cursos_robo.conta_para_entrar(_escolha_da_conta("outra@exemplo.com"), EMAIL_DO_TESTE) == (540, 1755)
    assert cursos_robo.conta_para_entrar(_escolha_da_conta("x" + EMAIL_DO_TESTE), EMAIL_DO_TESTE) == (540, 1755)
    # A tela do Google com o mesmo nome, a página sem a barra à vista, a do curso e a leitura quebrada: nenhuma conta.
    for tela in (_escolha_da_conta(barra="accounts.google.com/signin"), _escolha_da_conta().replace("url_bar", "outro"), TELA_DO_CURSO,
                 "<quebrado"):
        assert cursos_robo.contas_na_tela(tela) == [] and cursos_robo.conta_para_entrar(tela, EMAIL_DO_TESTE) is None
        assert cursos_robo.etapa_do_login(tela) is None


def test_o_robo_entra_pela_conta_ja_aberta_na_plataforma(bm, monkeypatch):
    # 28/12/2026, às 5h48: o curso 37 é de outra área de membros, e a vez parou na escolha da conta ("numa tela que não é de login").
    _guardar_a_lista({"nome": "Curso", "link": "https://plataforma.exemplo", "login": EMAIL_DO_TESTE, "senha": SENHA_DO_TESTE})
    casos = []
    monkeypatch.setattr(cursos_robo, "guardar_o_caso", lambda *a: casos.append(a))
    entrar = lambda celular: cursos_robo.entrar_no_curso(celular, lambda d, texto: d.escrever(texto), lambda tela, alvo: None,
                                                         pausa=lambda s: None, numero=1)
    celular = PortaComAConta()
    assert entrar(celular) == (True, "login feito pela conta já aberta na plataforma")
    assert celular.toques == [(539, 1608), (540, 1516)] and celular.campos == {"email": "", "senha": ""} and casos == []
    # Outra conta aberta na plataforma: o "Usar outra conta", e o e-mail e a senha do acesso guardado.
    celular = PortaComAConta("outra@exemplo.com")
    assert entrar(celular) == (True, "login feito")
    assert celular.toques[:2] == [(539, 1608), (540, 1755)] and celular.campos == {"email": EMAIL_DO_TESTE, "senha": SENHA_DO_TESTE}


def _no_do_site(classe, caixa, texto="", senha=False, foco=False, clicavel=False, dica="", pacote="com.android.chrome"):
    x1, y1, x2, y2 = caixa
    return (f'<node class="android.{classe}" package="{pacote}" text="{texto}" hint="{dica}" password="{str(senha).lower()}" '
            f'focused="{str(foco).lower()}" clickable="{str(clicavel).lower()}" bounds="[{x1},{y1}][{x2},{y2}]" />')


class LoginComCodigoOuSenha:
    """
    O login do curso guardado 3, como as telas do Motorola de 25/12/2026, às 16h: o e-mail leva à tela que pede o código, com
    o teclado aberto e o aviso de cookies por cima do "Entrar com senha"; ele leva à página dos dois campos, com o do e-mail
    vazio e a senha embaixo do teclado.
    """
    CAMPOS = {"email": (70, 1143, 1008, 1256), "senha": (70, 1435, 1008, 1549)}

    def __init__(self, com_a_senha=True):
        self.tela, self.foco, self.teclado, self.cookies = "email", None, False, True
        self.com_a_senha, self.campos, self.toques, self.teclas = com_a_senha, {"email": "", "senha": ""}, [], []

    def dump_hierarchy(self):
        teclado = _no_do_site("widget.FrameLayout", (5, 1774, 112, 1928), "q", pacote="com.google.android.inputmethod.latin")
        nos = [BARRA_DO_CHROME]
        if self.tela == "email":
            nos.append(_no_do_site("widget.EditText", self.CAMPOS["email"], foco=bool(self.foco), dica="Digite seu e-mail"))
            nos.append(_no_do_site("widget.Button", (70, 1296, 1008, 1422), "Entrar", clicavel=True))
        elif self.tela == "codigo":
            nos.append(_no_do_site("widget.TextView", (70, 965, 1000, 1054), "copie o código e insira aqui"))
            nos += [_no_do_site("widget.EditText", (112 + 147 * n, 1180, 246 + 147 * n, 1309), foco=not n) for n in range(6)]
            if not self.teclado and self.cookies:
                nos.append(_no_do_site("widget.TextView", (70, 1771, 708, 1860), "Este site utiliza cookies"))
                nos.append(_no_do_site("widget.Button", (70, 2264, 1008, 2353), "OK", clicavel=True))
            elif not self.teclado and self.com_a_senha:
                nos.append(_no_do_site("widget.Button", (74, 1740, 1006, 1856), "Entrar com senha", clicavel=True))
        elif self.tela == "senha":
            nos.append(_no_do_site("widget.EditText", self.CAMPOS["email"], foco=self.foco == "email",
                                   dica="Digite seu e-mail ou usuário"))
            if self.foco == "senha":
                nos.append(_no_do_site("widget.EditText", self.CAMPOS["senha"], senha=True, foco=True))
        else:
            return TELA_DO_CURSO
        pagina = f'<node class="android.webkit.WebView" bounds="[0,267][1080,2394]">{"".join(nos)}</node>'
        return f'<hierarchy>{pagina}{teclado if self.teclado else ""}</hierarchy>'

    def click(self, x, y):
        self.toques.append((x, y))
        if self.tela == "codigo" and not self.teclado:
            if self.cookies and 2264 <= y <= 2353:
                self.cookies = False
            elif not self.cookies and self.com_a_senha and 1740 <= y <= 1856:
                self.tela, self.teclado, self.foco = "senha", True, None
        elif self.tela in ("email", "senha") and 1143 <= y <= 1256:
            self.foco, self.teclado = "email", True

    def escrever(self, texto):
        self.campos[self.foco] = texto

    def press(self, tecla):
        self.teclas.append(tecla)
        if tecla == "back":
            assert self.teclado, "a tecla voltar sem o teclado volta a página"
            self.teclado = False
        elif tecla == cursos_robo.TECLA_TAB:
            self.foco = "senha"
        elif self.tela == "email" and self.campos["email"] == EMAIL_DO_TESTE:
            self.tela, self.teclado, self.campos = "codigo", True, {"email": "", "senha": ""}
        elif self.tela == "senha" and self.campos == {"email": EMAIL_DO_TESTE, "senha": SENHA_DO_TESTE}:
            self.tela = "dentro"


def test_o_site_que_pede_o_codigo_deixa_entrar_com_a_senha(bm, monkeypatch):
    # 25/12/2026, às 16h: "o site pediu um código para entrar", com o "Entrar com senha" embaixo do teclado e do aviso de
    # cookies. O Rafael: "Acho melhor pela senha tbm".
    _guardar_a_lista({"nome": "Curso", "link": "https://plataforma.exemplo", "login": EMAIL_DO_TESTE,
                      "senha": SENHA_DO_TESTE})
    casos = []
    monkeypatch.setattr(cursos_robo, "guardar_o_caso", lambda *a: casos.append(a))
    escrever = lambda d, texto: d.escrever(texto)
    nada = lambda tela, alvo: None
    celular = LoginComCodigoOuSenha()
    assert cursos_robo.entrar_no_curso(celular, escrever, nada, pausa=lambda s: None, numero=1) == (True, "login feito")
    assert celular.campos == {"email": EMAIL_DO_TESTE, "senha": SENHA_DO_TESTE} and celular.tela == "dentro"
    assert celular.teclas == ["enter", "back", cursos_robo.TECLA_TAB, "enter"] and casos == []
    assert (539, 2308) in celular.toques and (540, 1798) in celular.toques
    # No site sem o botão da senha, vai o código do e-mail; sem ele, nada é escrito nos quadradinhos, e a tela fica nos casos.
    monkeypatch.setattr(cursos_robo.codigo_do_email, "ler", lambda *_a, **_k: ("", "sem o e-mail"))
    monkeypatch.setattr(cursos_robo, "trazer_o_chrome", lambda *_a: "")
    celular = LoginComCodigoOuSenha(com_a_senha=False)
    assert cursos_robo.entrar_no_curso(celular, escrever, nada, pausa=lambda s: None, numero=1) == (
        False, f"{cursos_robo.PEDIU_O_CODIGO}, e sem o e-mail")
    assert celular.tela == "codigo" and celular.campos == {"email": "", "senha": ""} and len(casos) == 1


def test_entrar_no_curso_em_etapas_para_no_codigo_sem_escrever_a_senha(bm, monkeypatch):
    _guardar_a_lista({"nome": "Curso", "link": "https://plataforma.exemplo", "login": EMAIL_DO_TESTE,
                      "senha": SENHA_DO_TESTE})
    # A tela em que o login parou vai aos casos, para o Claude ver o porquê.
    casos, sem_o_email = [], f"{cursos_robo.PEDIU_O_CODIGO}, e sem o e-mail"
    monkeypatch.setattr(cursos_robo, "guardar_o_caso", lambda d, motivo, resultado, passo: casos.append(
        (motivo, resultado, passo)))
    monkeypatch.setattr(cursos_robo.codigo_do_email, "ler", lambda *_a, **_k: ("", "sem o e-mail"))
    monkeypatch.setattr(cursos_robo, "trazer_o_chrome", lambda *_a: "")
    escrever = lambda d, texto: d.escrever(texto)
    nada = lambda tela, alvo: None
    celular = LoginEmEtapas(pede_codigo=True)
    assert cursos_robo.entrar_no_curso(celular, escrever, nada, pausa=lambda s: None, numero=1) == (False, sem_o_email)
    assert celular.campos == {"email": EMAIL_DO_TESTE, "senha": ""} and celular.tela == "codigo"
    assert casos == [(sem_o_email, "login não feito", "entrar no curso")]
    # O site que pede o e-mail de novo também para, sem a senha escrita.
    celular = LoginEmEtapas(volta_ao_email=True)
    assert cursos_robo.entrar_no_curso(celular, escrever, nada, pausa=lambda s: None, numero=1) == (
        False, "o site pediu o e-mail de novo")
    assert celular.campos["senha"] == ""
    # O código pedido depois da senha, sem o e-mail dele: nada mais é tocado na tela.
    celular = LoginEmEtapas(codigo_depois_da_senha=True)
    assert cursos_robo.entrar_no_curso(celular, escrever, nada, pausa=lambda s: None, numero=1) == (False, sem_o_email)
    tela_do_codigo = celular.teclas.index("enter", celular.teclas.index("enter") + 1)
    assert celular.tela == "codigo" and celular.teclas[tela_do_codigo + 1:] == []
    assert celular.toques[-1] == (540, 961)


# A página de uma aula, na forma que o Chrome do Motorola mostra (22/11/2026), com nomes e endereço inventados.
TELA_DA_AULA = """<?xml version='1.0' encoding='UTF-8' standalone='yes' ?>
<hierarchy rotation="0">
  <node class="android.widget.EditText" resource-id="com.android.chrome:id/url_bar" clickable="true"
        text="escola.exemplo.pro/m/lessons/abcDEF123_x-y" content-desc="" bounds="[211,120][691,267]" />
  <node class="android.widget.ToggleButton" resource-id="" clickable="true" text="" content-desc="Tocar vídeo"
        bounds="[191,996][280,1083]" />
  <node class="android.widget.ToggleButton" resource-id="" clickable="true" text="" content-desc="Tocar vídeo"
        bounds="[475,729][603,857]" />
  <node class="android.view.View" resource-id="" clickable="false" text="" content-desc=""
        bounds="[42,1112][1039,2075]">
    <node class="android.widget.Button" resource-id="" clickable="true" text="Aula de exemplo um 8:03"
          content-desc="" bounds="[178,1204][942,1290]" />
    <node class="android.widget.Button" resource-id="" clickable="true"
          text="Aula de exemplo dois com nome comprido 28:58" content-desc="" bounds="[178,1508][942,1608]" />
    <node class="android.widget.Button" resource-id="" clickable="true" text="Encontro gravado 1:02:03"
          content-desc="" bounds="[178,1674][942,1760]" />
  </node>
  <node class="android.widget.Button" resource-id="radix-_r_5p_" clickable="true" text="68% Módulo de exemplo"
        content-desc="" bounds="[42,1912][1010,2036]" />
  <node class="android.widget.Button" resource-id="" clickable="true" text="Próximo: Aula de exemplo dois"
        content-desc="" bounds="[0,2175][1080,2394]" />
</hierarchy>"""


def test_a_pagina_da_aula_lida_pela_tela_do_chrome():
    # Mapa do site de 22/11/2026: a linha da aula traz a duração, a barra do Chrome o endereço, e o "Próximo:" leva à
    # aula seguinte. O botão do módulo (sem duração) não é aula.
    assert cursos_robo.segundos_do_tempo("4:54") == 294 and cursos_robo.segundos_do_tempo("1:02:03") == 3723
    assert cursos_robo.linhas_das_aulas(TELA_DA_AULA) == [
        ("Aula de exemplo um", 483, (560, 1247)), ("Aula de exemplo dois com nome comprido", 1738, (560, 1558)),
        ("Encontro gravado", 3723, (560, 1717))]
    assert cursos_robo.endereco_da_aula(TELA_DA_AULA) == "https://escola.exemplo.pro/m/lessons/abcDEF123_x-y"
    assert cursos_robo.botao_do_proximo(TELA_DA_AULA) == (540, 2284)
    # O play do meio do player, o maior dos dois "Tocar vídeo".
    assert cursos_robo.botao_do_play(TELA_DA_AULA) == (539, 793)
    # Fora de uma aula (a página dos cursos), na última aula (sem o Próximo) e com o player fora da tela: nada.
    fora = TELA_DA_AULA.replace("/m/lessons/abcDEF123_x-y", "/m/courses").replace("Próximo: ", "Comentar ")
    fora = fora.replace('content-desc="Tocar vídeo"', 'content-desc=""')
    assert cursos_robo.endereco_da_aula(fora) is None
    assert cursos_robo.botao_do_proximo(fora) is None and cursos_robo.botao_do_play(fora) is None
    assert cursos_robo.linhas_das_aulas("<quebrado") == [] and cursos_robo.endereco_da_aula("") is None


def test_campo_em_foco_diz_se_o_cursor_esta_no_campo_de_senha():
    assert cursos_robo.campo_em_foco(TELA_DO_LOGIN) is None
    celular = PaginaDeLogin()
    celular.foco = "email"
    assert cursos_robo.campo_em_foco(celular.dump_hierarchy()) is False
    celular.foco = "senha"
    assert cursos_robo.campo_em_foco(celular.dump_hierarchy()) is True
    assert cursos_robo.campo_em_foco("<quebrado") is None


# O dumpsys media_session sem nenhum vídeo ou som no celular.
SEM_SESSOES = "MEDIA SESSION SERVICE (dumpsys media_session)\nSessions Stack - have 0 sessions:\n"


class CelularDoVolume:
    """O celular de mentira que responde pelo adb ao volume de mídia e à sessão de mídia do Chrome."""

    def __init__(self, volume=2, maximo=15, midia=SEM_SESSOES, muda=True, responde=True, pausa_funciona=True,
                 rotacao=None, gira=True, globais=None):
        self.volume, self.maximo, self.midia, self.muda, self.responde = volume, maximo, midia, muda, responde
        self.pausa_funciona, self.comandos = pausa_funciona, []
        # O relógio do celular; "0.00": as posições destas sessões de mentira já são as de agora.
        self.horas = "0.00 0.00\n"
        # A rotação da tela (P301 2): {configuração: valor}; None, o celular não responde a ela. gira=False: o
        # Android não muda a rotação pedida.
        self.rotacao, self.gira = (dict(rotacao) if rotacao is not None else None), gira
        # As configurações globais, como a das notificações por cima da tela (P344); None, sem resposta a elas.
        self.globais = dict(globais) if globais is not None else None

    def swipe_points(self, pontos, duracao=None):
        # O arrasto sem embalo (cursos_robo.arrastar_sem_embalo): do 1º ao último ponto, como o swipe.
        (x1, y1), (x2, y2) = pontos[0], pontos[-1]
        return self.swipe(x1, y1, x2, y2, duracao)

    def shell(self, partes):
        import types
        self.comandos.append(partes)
        saida = ""
        if partes[:3] == ["settings", "get", "system"] and self.rotacao is not None:
            saida = self.rotacao.get(partes[3], "null") + "\n"
        elif partes[:3] == ["settings", "put", "system"] and self.rotacao is not None and self.gira:
            self.rotacao[partes[3]] = partes[4]
        elif partes[:3] == ["settings", "get", "global"] and self.globais is not None:
            saida = self.globais.get(partes[3], "null") + "\n"
        elif partes[:3] == ["settings", "put", "global"] and self.globais is not None:
            self.globais[partes[3]] = partes[4]
        elif partes[:3] == ["cmd", "media_session", "volume"] and self.responde:
            if "--set" in partes:
                if self.muda:
                    self.volume = int(partes[-1])
                saida = f"[V] will set volume to index={partes[-1]}\n"
            else:
                saida = ("[V] will get volume\n[V] Connecting to AudioService\n"
                         f"[V] volume is {self.volume} in range [0..{self.maximo}]\n")
        elif partes[:2] == ["dumpsys", "media_session"]:
            saida = self.midia
        elif partes == ["cat", "/proc/uptime"]:
            saida = self.horas
        elif partes == ["input", "keyevent", "KEYCODE_MEDIA_PAUSE"] and self.pausa_funciona:
            self.midia = self.midia.replace("state=PLAYING(3)", "state=PAUSED(2)").replace("state=3,", "state=2,")
        return types.SimpleNamespace(output=saida, exit_code=0)


# A sessão de mídia de outro app e duas do Chrome (uma aba pausada e a aula tocando), no formato do Android.
DUMP_DA_MIDIA = """MEDIA SESSION SERVICE (dumpsys media_session)
Sessions Stack - have 3 sessions:
  Musica com.exemplo.musica/sessao (userId=0)
    ownerPid=111, ownerUid=10100, userId=0
    package=com.exemplo.musica
    active=true
    state=PlaybackState {state=3, position=99000, buffered position=0, speed=1.0, updated=1, actions=0, error=null}
    metadata: size=3, description=Outra musica, Outro, null
  Chrome com.android.chrome/MediaSession (userId=0)
    package=com.android.chrome
    active=false
    state=PlaybackState {state=2, position=5000, buffered position=0, speed=0.0, updated=2, actions=0, error=null}
    metadata: size=3, description=Aula antiga do curso, Curso, null
  Chrome com.android.chrome/MediaSession (userId=0)
    package=com.android.chrome
    active=true
    state=PlaybackState {state=PLAYING(3), position=40311, buffered position=0, speed=1.0, updated=3, error=null}
    metadata: size=3, description=Aula de agora do curso, Curso, null
"""


def test_volume_de_midia_lido_e_mudado_pelo_adb_sem_tocar_na_tela():
    # P291 1: o som chega ao servidor no volume de mídia do celular; o robô o muda pelo adb, sem toque.
    celular = CelularDoVolume(volume=2)
    assert cursos_robo.volume_de_midia(celular) == (2, 15)
    assert cursos_robo.mudar_o_volume(celular, 8) == (8, 15)
    assert ["cmd", "media_session", "volume", "--stream", "3", "--set", "8"] in celular.comandos
    assert all(partes[0] in ("cmd",) for partes in celular.comandos)
    assert cursos_robo.volume_no_explorar(celular, "") == (True, "volume de mídia: 8 de 15")
    assert cursos_robo.volume_no_explorar(celular, "4") == (True, "volume de mídia: de 8 para 4 de 15")
    assert cursos_robo.volume_no_explorar(celular, "16") == (False, "volume vai de 0 a 15")
    assert cursos_robo.volume_no_explorar(celular, "alto") == (False, "volume pede o número (ex.: volume:8)")
    assert celular.volume == 4
    assert cursos_robo.volume_no_explorar(CelularDoVolume(muda=False), "8") == (
        False, "o volume de mídia não mudou (estava em 2 de 15)")
    assert cursos_robo.volume_no_explorar(CelularDoVolume(responde=False), "") == (
        False, "o Android não disse o volume de mídia")


def test_estado_do_video_no_chrome_sem_o_titulo_da_aula():
    # Com duas abas do Chrome, vale a que está tocando; o outro app não conta, e o título da aula não sai.
    estado = cursos_robo.estado_da_midia(DUMP_DA_MIDIA)
    assert estado == {"estado": "tocando", "posicao": 40}
    assert "Aula" not in str(estado)
    so_pausada = DUMP_DA_MIDIA.replace("state=PLAYING(3), position=40311", "state=2, position=7000")
    assert cursos_robo.estado_da_midia(so_pausada) == {"estado": "pausado", "posicao": 5}
    assert cursos_robo.estado_da_midia(DUMP_DA_MIDIA.replace("com.android.chrome", "com.outro.app")) is None
    assert cursos_robo.estado_da_midia("") is None
    # Tocando, a posição anotada anda com o relógio do celular (20 s depois da anotação, 20 s a mais);
    # pausado, ela fica onde parou.
    assert cursos_robo.estado_da_midia(DUMP_DA_MIDIA, agora_ms=3 + 20000) == {"estado": "tocando", "posicao": 60}
    assert cursos_robo.estado_da_midia(so_pausada, agora_ms=3 + 20000) == {"estado": "pausado", "posicao": 5}
    # "Tocando" com a velocidade 0 é o vídeo preso: em 27/12/2026, a aula 4 do curso 32 ficou quase 2 h assim, no 1º quadro.
    preso = DUMP_DA_MIDIA.replace("position=40311, buffered position=0, speed=1.0", "position=0, buffered position=0, speed=0.0")
    assert cursos_robo.estado_da_midia(preso, agora_ms=3 + 20000) == {"estado": "carregando", "posicao": 0}
    # O que toca mais depressa diz a velocidade, e a posição anda com ela.
    depressa = DUMP_DA_MIDIA.replace("position=40311, buffered position=0, speed=1.0", "position=40311, buffered position=0, speed=1.5")
    estado = cursos_robo.estado_da_midia(depressa, agora_ms=3 + 20000)
    assert estado == {"estado": "tocando", "posicao": 70, "velocidade": 1.5}
    assert cursos_robo.descrever_a_midia(estado) == "vídeo do Chrome: tocando, em 70 s, a 1.5x"


def test_relogio_do_celular_pelo_uptime():
    class Celular:
        def __init__(self, saida):
            self.saida = saida

        def shell(self, partes):
            import types
            return types.SimpleNamespace(output=self.saida if partes == ["cat", "/proc/uptime"] else "")

    assert cursos_robo.relogio_do_celular(Celular("12345.67 45678.90\n")) == 12345670
    assert cursos_robo.relogio_do_celular(Celular("")) is None


def test_midia_no_explorar_pausa_e_toca_pela_tecla_de_midia():
    celular = CelularDoVolume(midia=DUMP_DA_MIDIA)
    assert cursos_robo.midia_no_explorar(celular, "", pausa=lambda s: None) == (
        True, "vídeo do Chrome: tocando, em 40 s")
    assert not any(partes[0] == "input" for partes in celular.comandos)
    assert cursos_robo.midia_no_explorar(celular, "pausar", pausa=lambda s: None)[0] is True
    assert ["input", "keyevent", "KEYCODE_MEDIA_PAUSE"] in celular.comandos
    assert cursos_robo.midia_no_explorar(celular, "Tocar", pausa=lambda s: None)[0] is True
    assert ["input", "keyevent", "KEYCODE_MEDIA_PLAY"] in celular.comandos
    assert cursos_robo.midia_no_explorar(celular, "pular", pausa=lambda s: None) == (
        False, "midia lê o vídeo do Chrome (midia), pausa (midia:pausar), toca (midia:tocar) ou volta (midia:voltar)")
    assert cursos_robo.midia_no_explorar(CelularDoVolume(), "", pausa=lambda s: None) == (True, "sem vídeo no Chrome")


def test_midia_no_explorar_volta_e_diz_o_que_a_sessao_aceita():
    """No site em que o player não aparece na leitura da tela, a sessão de mídia diz se dá para voltar o vídeo por ela."""
    # As ações da sessão do Chrome: pausar (2), tocar (4), voltar uns segundos (8) e ir a um ponto (256); as do outro app não contam.
    dump = DUMP_DA_MIDIA.replace("updated=3, error", "updated=3, actions=270, error").replace("updated=1, actions=0", "updated=1, actions=48")
    celular = CelularDoVolume(midia=dump)
    assert cursos_robo.midia_no_explorar(celular, "voltar", pausa=lambda s: None) == (
        True, "vídeo do Chrome: tocando, em 40 s; a sessão aceita voltar uns segundos, ir a um ponto")
    assert ["input", "keyevent", "KEYCODE_MEDIA_REWIND"] in celular.comandos
    assert cursos_robo.acoes_da_midia(DUMP_DA_MIDIA) == [] and cursos_robo.acoes_da_midia("") == []


def _br(texto):
    from datetime import datetime
    from fuso import fuso_horario
    return datetime.strptime(texto, "%Y-%m-%d %H:%M").replace(tzinfo=fuso_horario)


def test_madrugada_e_fora_do_horario_do_robo_e_antes_das_3h45(monkeypatch):
    # P289 1: grava de madrugada, fora do Horário do Robô, parando antes da limpeza das 4h.
    horario = {"robo_inicio": 8, "robo_fim": 22}
    for hora, vale in (("21:59", False), ("22:00", True), ("23:30", True), ("00:30", True), ("03:44", True),
                       ("03:45", False), ("04:00", False), ("07:59", False), ("12:00", False)):
        assert cursos_robo.na_madrugada(horario, _br(f"2026-11-23 {hora}")) is vale, hora
    # Enquanto o curso não termina, a madrugada da 0h às 3h45 é dele, também com o Horário do Robô no Dia Todo ou
    # começando antes das 4h: o robô começa às 4h (P296 1).
    monkeypatch.setattr(cursos_robo, "CURSO_EM_ANDAMENTO", True)
    for horario in ({"robo_inicio": 0, "robo_fim": 24}, {"robo_inicio": 2, "robo_fim": 22}):
        for hora, vale in (("00:00", True), ("02:30", True), ("03:44", True), ("03:45", False), ("04:00", False)):
            assert cursos_robo.na_madrugada(horario, _br(f"2026-11-23 {hora}")) is vale, (horario, hora)


def test_o_resto_da_madrugada_e_a_aula_que_cabe_nele(monkeypatch):
    # A aula que para às 3h45 fica pela metade (P295 1), e o site guarda onde ela parou: a da vez só começa se cabe no
    # resto da madrugada, com a folga de abrir a aula e de guardar a página dela.
    monkeypatch.setattr(cursos_robo, "CURSO_EM_ANDAMENTO", True)
    dia_todo = {"robo_inicio": 0, "robo_fim": 24}
    assert cursos_robo.janela_da_madrugada(dia_todo) == 225
    for hora, resto in (("00:00", 225 * 60), ("03:15", 30 * 60), ("03:44", 60), ("03:45", 0), ("12:00", 0)):
        assert cursos_robo.resto_da_madrugada(dia_todo, _br(f"2026-11-25 {hora}")) == resto, hora
    # Com o robô das 8h às 22h, a madrugada vai das 22h às 3h45, passando da meia-noite.
    das_8_as_22 = {"robo_inicio": 8, "robo_fim": 22}
    assert cursos_robo.janela_da_madrugada(das_8_as_22) == 345
    assert cursos_robo.resto_da_madrugada(das_8_as_22, _br("2026-11-24 23:00")) == (60 + 225) * 60
    # A aula de 3h11 (a mais longa das listas de 24/11/2026) cabe na madrugada que começa e não cabe à 1h; a sem a
    # duração na lista (um documento ou um texto) cabe sempre; a mais longa que a madrugada inteira para a noite.
    assert cursos_robo.aula_fora_da_madrugada(191 * 60, dia_todo, _br("2026-11-25 00:05")) == ""
    assert cursos_robo.aula_fora_da_madrugada(191 * 60, dia_todo, _br("2026-11-25 01:00")) == cursos_robo.NAO_CABE
    assert cursos_robo.aula_fora_da_madrugada(None, dia_todo, _br("2026-11-25 03:44")) == ""
    assert cursos_robo.aula_fora_da_madrugada(4 * 60 * 60, dia_todo, _br("2026-11-25 00:00")) == (
        cursos_robo.MAIOR_QUE_A_MADRUGADA)


def test_p296_o_robo_comeca_as_4h_so_enquanto_o_curso_nao_acaba(monkeypatch):
    # P296 1: com o Horário do Robô no Dia Todo, o robô fica das 4h às 24h até o curso acabar; depois, o do painel.
    monkeypatch.setattr(cursos_robo, "CURSO_EM_ANDAMENTO", True)
    assert cursos_robo.horario_do_robo(0, 24) == (4, 24)
    assert cursos_robo.horario_do_robo(2, 22) == (4, 22)
    assert cursos_robo.horario_do_robo(8, 22) == (8, 22)
    assert cursos_robo.horario_do_robo(4, 24) == (4, 24)
    monkeypatch.setattr(cursos_robo, "CURSO_EM_ANDAMENTO", False)
    assert cursos_robo.horario_do_robo(0, 24) == (0, 24)
    assert cursos_robo.horario_do_robo(2, 22) == (2, 22)
    # Terminado o curso, o Dia Todo volta a não ter madrugada, e o Horário que começa às 2h a encurta.
    assert not cursos_robo.na_madrugada({"robo_inicio": 0, "robo_fim": 24}, _br("2026-11-23 02:00"))
    assert cursos_robo.na_madrugada({"robo_inicio": 2, "robo_fim": 22}, _br("2026-11-23 01:00"))
    assert not cursos_robo.na_madrugada({"robo_inicio": 2, "robo_fim": 22}, _br("2026-11-23 02:30"))


def test_disco_usado_como_o_df_mostra(monkeypatch):
    import collections
    Uso = collections.namedtuple("Uso", "total used free")
    monkeypatch.setattr(cursos_robo.shutil, "disk_usage", lambda caminho: Uso(100, 69.2, 30.8))
    assert cursos_robo.disco_usado() == 70
    monkeypatch.setattr(cursos_robo.shutil, "disk_usage", lambda caminho: Uso(100, 68, 32))
    assert cursos_robo.disco_usado() == 68


def test_sinal_da_gravacao_e_pedido_do_celular_pelo_robo(bm):
    inicio = _br("2026-11-23 23:00")
    assert not cursos_robo.gravando(inicio)
    cursos_robo.anotar_o_sinal(inicio)
    assert cursos_robo.gravando(_br("2026-11-23 23:01"))
    assert not cursos_robo.gravando(_br("2026-11-23 23:03"))
    cursos_robo.soltar_o_sinal()
    assert not cursos_robo.gravando(inicio)
    cursos_robo.pedir_o_celular("robô", _br("2026-11-23 23:10"))
    assert cursos_robo.pediram_o_celular("2026-11-23 23:00:00")
    assert not cursos_robo.pediram_o_celular("2026-11-23 23:11:00")


def test_robo_pede_o_celular_e_a_gravacao_solta_em_segundos(bm):
    # O robô da Shopee Vídeo nunca para por causa do curso (pedido do Rafael, 22/11).
    pausas = []
    assert cursos_robo.liberar_para_o_robo(pausa=pausas.append, ocupado=lambda: True)
    assert pausas == [] and "pedido_em" not in cursos_robo.estado_da_noite()
    cursos_robo.anotar_o_sinal()
    respostas = iter([True, True, False])
    assert cursos_robo.liberar_para_o_robo(pausa=pausas.append, ocupado=lambda: next(respostas))
    assert len(pausas) == 2 and cursos_robo.estado_da_noite()["pedido_por"] == "robô"
    # A gravação que não solta a tempo: o robô fica sabendo.
    assert not cursos_robo.liberar_para_o_robo(espera=6, pausa=lambda s: None, ocupado=lambda: True)


def test_volume_da_aula_sobe_ao_meio_e_volta_ao_de_antes(bm):
    celular = CelularDoVolume(volume=2)
    assert cursos_robo.subir_o_volume(celular) == (8, 15)
    assert cursos_robo.estado_da_noite()["volume_antes"] == 2
    assert cursos_robo.devolver_o_volume(celular) and celular.volume == 2
    assert cursos_robo.estado_da_noite()["volume_antes"] is None
    assert not cursos_robo.devolver_o_volume(celular)
    # A gravação que cai e começa de novo antes de o volume voltar guarda o de antes da 1ª, não o da aula.
    assert cursos_robo.subir_o_volume(celular) == (8, 15)
    assert cursos_robo.subir_o_volume(celular) == (8, 15)
    assert cursos_robo.estado_da_noite()["volume_antes"] == 2
    assert cursos_robo.devolver_o_volume(celular) and celular.volume == 2
    # Já acima do meio, fica como está.
    alto = CelularDoVolume(volume=12)
    assert cursos_robo.subir_o_volume(alto) == (12, 15)
    assert not any("--set" in partes for partes in alto.comandos)
    # Sem resposta do Android, nada é guardado nem mudado.
    cursos_robo._anotar(volume_antes=None)
    assert cursos_robo.subir_o_volume(CelularDoVolume(responde=False)) is None
    assert cursos_robo.estado_da_noite()["volume_antes"] is None


def test_calar_o_celular_para_o_explorar_de_madrugada(bm):
    # P294 1: de madrugada, o explorar do curso deixa o celular mudo, e o volume de antes volta no fim.
    celular = CelularDoVolume(volume=6)
    assert cursos_robo.calar_o_celular(celular) == (0, 15)
    assert cursos_robo.estado_da_noite()["volume_antes"] == 6
    assert cursos_robo.devolver_o_volume(celular) and celular.volume == 6
    # Já mudo, nada muda.
    mudo = CelularDoVolume(volume=0)
    assert cursos_robo.calar_o_celular(mudo) == (0, 15)
    assert not any("--set" in partes for partes in mudo.comandos)
    # Sem resposta do Android, None (o explorar não toca em nada).
    cursos_robo._anotar(volume_antes=None)
    assert cursos_robo.calar_o_celular(CelularDoVolume(responde=False)) is None


def test_o_volume_so_volta_com_nada_tocando_no_celular_do_quarto_do_rafael(bm):
    # O celular fica no quarto do Rafael (pedido dele, 22/11/2026): o que toca é pausado antes de o volume voltar.
    assert cursos_robo.tocando_agora(DUMP_DA_MIDIA)
    assert not cursos_robo.tocando_agora(SEM_SESSOES)
    assert cursos_robo.tocando_agora(SEM_SESSOES + "    state=PlaybackState {state=6, position=0, speed=0.0}\n")
    celular = CelularDoVolume(volume=8, midia=DUMP_DA_MIDIA)
    cursos_robo._anotar(volume_antes=2)
    assert cursos_robo.devolver_o_volume(celular, pausa=lambda s: None) and celular.volume == 2
    pausou = celular.comandos.index(["input", "keyevent", "KEYCODE_MEDIA_PAUSE"])
    voltou = next(n for n, partes in enumerate(celular.comandos) if "--set" in partes)
    assert pausou < voltou and not cursos_robo.tocando_agora(celular.midia)
    # O que não pausa (ou o Android que não responde) deixa o celular mudo, nunca alto; o de antes volta depois.
    for celular in (CelularDoVolume(volume=8, midia=DUMP_DA_MIDIA, pausa_funciona=False),
                    CelularDoVolume(volume=8, midia="")):
        cursos_robo._anotar(volume_antes=2)
        assert not cursos_robo.devolver_o_volume(celular, pausa=lambda s: None)
        assert celular.volume == 0 and cursos_robo.estado_da_noite()["volume_antes"] == 2
    celular.midia = SEM_SESSOES
    assert cursos_robo.devolver_o_volume(celular, pausa=lambda s: None) and celular.volume == 2


class ProcessoDoGravador:
    """O scrcpy de mentira: grava (ou não) o arquivo quando recebe o Ctrl+C."""

    def __init__(self, comando, grava=True, erro="", **opcoes):
        import signal
        self.comando, self.grava, self.erro, self.sinais, self.vivo = comando, grava, erro, [], True
        self.destino = next(parte.split("=", 1)[1] for parte in comando if parte.startswith("--record="))
        self.saida = opcoes["stderr"]
        self.SIGINT = signal.SIGINT

    def poll(self):
        return None if self.vivo else 0

    def send_signal(self, sinal):
        self.sinais.append(sinal)
        if self.grava:
            with open(self.destino, "wb") as arquivo:
                arquivo.write(b"aula")
        self.saida.write(self.erro)
        self.vivo = False

    def wait(self, timeout=None):
        return 0


def test_gravacao_em_fundo_para_com_o_ctrl_c_e_fecha_o_arquivo(tmp_path):
    import signal
    criados = []

    def abrir(comando, **opcoes):
        criados.append(ProcessoDoGravador(comando, **opcoes))
        return criados[-1]

    destino = str(tmp_path / "aula.mkv")
    gravacao = cursos_robo.GravacaoEmFundo("celular:5555", destino, 3600, abrir=abrir)
    assert gravacao.rodando()
    assert "--no-control" in criados[0].comando and "--time-limit=3600" in criados[0].comando
    assert gravacao.parar() == (True, "gravado")
    assert criados[0].sinais == [signal.SIGINT] and not os.path.exists(destino + ".saida")

    def sem_celular(comando, **opcoes):
        return ProcessoDoGravador(comando, grava=False, erro="ERROR: Could not find any ADB device", **opcoes)

    outra = cursos_robo.GravacaoEmFundo("celular:5555", str(tmp_path / "outra.mkv"), 60, abrir=sem_celular)
    assert outra.parar() == (False, "o celular não respondeu ao gravador")


def test_fim_da_aula_pela_sessao_de_midia():
    olho = cursos_robo.OlhoNaAula()
    # Antes de tocar, nada acaba (a página ainda carrega o vídeo).
    assert olho.olhar(None, 0) is None and olho.olhar({"estado": "pausado", "posicao": 0}, 30) is None
    assert olho.olhar({"estado": "tocando", "posicao": 5}, 35) is None
    assert olho.olhar({"estado": "tocando", "posicao": 600}, 630) is None and olho.maior == 600
    # Parado depois de tocar: acaba depois de PARADO_NO_FIM s; carregando, espera mais.
    assert olho.olhar({"estado": "pausado", "posicao": 610}, 640) is None
    assert olho.olhar({"estado": "pausado", "posicao": 610}, 654) is None
    assert olho.olhar({"estado": "pausado", "posicao": 610}, 655) == "o vídeo parou"
    olho.de_novo()
    assert olho.olhar({"estado": "carregando", "posicao": 610}, 660) is None
    assert olho.olhar({"estado": "carregando", "posicao": 610}, 700) is None
    assert olho.olhar({"estado": "carregando", "posicao": 610}, 780) == "carregando demais"
    # O vídeo que volta ao começo é outro (a aula seguinte, que o site começa sozinho), visto em duas olhadas seguidas.
    assert olho.olhar({"estado": "tocando", "posicao": 2}, 790) is None
    assert olho.olhar({"estado": "tocando", "posicao": 5}, 793) == "outro vídeo começou"
    assert cursos_robo.OlhoNaAula().olhar(None, 10) is None


def test_uma_leitura_fora_do_lugar_nao_para_a_aula():
    # Em 25/12/2026, a aula 348 do curso 25 parou aos 42 min de 58, com o vídeo tocando e já adiante da maior posição lida: uma
    # leitura só, fora do lugar, valia como outro vídeo, e 42 min de gravação voltaram do zero.
    olho = cursos_robo.OlhoNaAula(duracao=3493)
    assert olho.olhar({"estado": "tocando", "posicao": 2523}, 2530) is None
    assert olho.olhar({"estado": "tocando", "posicao": 4}, 2533) is None
    assert olho.olhar({"estado": "tocando", "posicao": 2529}, 2536) is None and olho.maior == 2529
    # A volta seguinte, muito depois, começa a contar de novo; e a leitura sem as horas do celular nem conta.
    assert olho.olhar({"estado": "tocando", "posicao": 4}, 2800) is None
    for segundos in (2803, 2806, 2809):
        assert olho.olhar({"estado": "tocando", "posicao": 4, "sem_hora": True}, segundos) is None
    assert olho.olhar({"estado": "tocando", "posicao": 2802}, 2812) is None and olho.maior == 2802


def test_o_pedaco_que_o_video_pula_e_visto_em_duas_leituras():
    # Em 28/12/2026, a aula 6 do curso 38 (1376 s) saiu com 938 s, dada como inteira: uns segundos depois do play, o site levou o vídeo ao
    # ponto em que ela tinha parado.
    olho = cursos_robo.OlhoNaAula(duracao=1376)
    for segundos, posicao in ((3, 3), (6, 6), (9, 446)):
        assert olho.olhar({"estado": "tocando", "posicao": posicao}, segundos) is None and olho.buraco is None
    assert olho.olhar({"estado": "tocando", "posicao": 449}, 12) is None and olho.buraco == (6, 446)
    # Uma leitura só fora do lugar, para a frente ou para trás, e o vídeo que carrega e segue de onde estava não são pulo.
    for leituras in (((3, 3), (6, 446), (9, 9), (12, 12)), ((3, 3), (50, 50), (53, 20), (56, 56), (59, 59)), ((3, 3), (90, 6), (93, 9))):
        olho = cursos_robo.OlhoNaAula(duracao=1376)
        for segundos, posicao in leituras:
            olho.olhar({"estado": "tocando", "posicao": posicao}, segundos)
        assert olho.buraco is None, leituras
    # No fim da aula, o que vem adiantado é o vídeo seguinte, que o site abre de onde ele tinha parado: não falta nada.
    curta = cursos_robo.OlhoNaAula(duracao=60)
    for segundos, posicao in ((3, 3), (57, 57), (60, 200), (63, 203)):
        curta.olhar({"estado": "tocando", "posicao": posicao}, segundos)
    assert curta.pulou and curta.buraco is None


def test_a_posicao_sem_as_horas_do_celular_vem_marcada():
    # Tocando, a sessão de mídia guarda a posição de quando o vídeo começou a tocar: sem as horas, ela não serve.
    celular = CelularDoVolume(midia=DUMP_DA_MIDIA)
    celular.horas = ""
    assert cursos_robo.midia_do_chrome(celular) == {"estado": "tocando", "posicao": 40, "sem_hora": True}
    assert celular.comandos.count(["cat", "/proc/uptime"]) == 2
    celular.horas = "20.003 9.0\n"
    assert cursos_robo.midia_do_chrome(celular) == {"estado": "tocando", "posicao": 60}
    celular.midia, celular.horas = DUMP_DA_MIDIA.replace("state=PLAYING(3), position=40311", "state=2, position=7000"), ""
    assert cursos_robo.midia_do_chrome(celular) == {"estado": "pausado", "posicao": 5}


def test_a_aula_curta_que_o_site_emenda_na_seguinte_acaba_no_fim_dela():
    # Em 18/12/2026, a aula 54 do curso 2 (24 s na lista) gravou também a 55 inteira e o começo da 56: a volta de 24 s
    # até o começo da seguinte não passava de VOLTA_DE_OUTRO. Com a duração da lista, o fim da curta é visto.
    olho = cursos_robo.OlhoNaAula(duracao=24)
    for segundos, posicao in ((3, 2), (9, 8), (15, 14), (21, 20), (24, 23)):
        assert olho.olhar({"estado": "tocando", "posicao": posicao}, segundos) is None
    assert olho.olhar({"estado": "tocando", "posicao": 1}, 27) is None
    assert olho.olhar({"estado": "tocando", "posicao": 4}, 30) == "outro vídeo começou"
    # Sem a duração, como antes: a volta curta não é outro vídeo.
    sem = cursos_robo.OlhoNaAula()
    for segundos, posicao in ((3, 2), (24, 23)):
        sem.olhar({"estado": "tocando", "posicao": posicao}, segundos)
    assert sem.olhar({"estado": "tocando", "posicao": 1}, 27) is None
    # Na aula longa, perto do fim, a volta pequena do carregamento não chega ao começo e não conta.
    longa = cursos_robo.OlhoNaAula(duracao=120)
    for segundos, posicao in ((3, 100), (9, 112)):
        assert longa.olhar({"estado": "tocando", "posicao": posicao}, segundos) is None
    assert longa.olhar({"estado": "tocando", "posicao": 104}, 12) is None
    # Longe do fim, a volta até o começo só conta acima de VOLTA_DE_OUTRO, como antes.
    meio = cursos_robo.OlhoNaAula(duracao=600)
    assert meio.olhar({"estado": "tocando", "posicao": 20}, 20) is None
    assert meio.olhar({"estado": "tocando", "posicao": 3}, 23) is None


def test_o_video_tocando_parado_no_ultimo_segundo_acabou():
    # Em 21/12/2026, a aula 91 do curso 25 (64 s): a plataforma nova tentou abrir o conteúdo seguinte, ele não carregou
    # ("A conexão ficou instável"), e o Chrome seguiu dizendo que o vídeo tocava, em 64 s. A gravação foi até a duração
    # mais FOLGA_DA_DURACAO (678 s). Parado no fim por PARADO_NO_FIM s, o vídeo "tocando" acabou.
    olho = cursos_robo.OlhoNaAula(duracao=64)
    for segundos, posicao in ((3, 2), (33, 32), (63, 62), (66, 64)):
        assert olho.olhar({"estado": "tocando", "posicao": posicao}, segundos) is None
    assert olho.olhar({"estado": "tocando", "posicao": 64}, 69) is None
    assert olho.olhar({"estado": "tocando", "posicao": 64}, 83) is None
    assert olho.olhar({"estado": "tocando", "posicao": 64}, 84) == "o vídeo parou"
    # Parado longe do fim (o carregamento), a espera é a de antes: o limite da duração mais FOLGA_DA_DURACAO.
    meio = cursos_robo.OlhoNaAula(duracao=64)
    for segundos in (30, 60, 300):
        assert meio.olhar({"estado": "tocando", "posicao": 30}, segundos) is None
    # O vídeo mais longo que a lista segue andando depois da duração dela e não acaba por isso.
    mais_longo = cursos_robo.OlhoNaAula(duracao=64)
    for segundos, posicao in ((60, 60), (66, 66), (72, 72), (90, 90)):
        assert mais_longo.olhar({"estado": "tocando", "posicao": posicao}, segundos) is None
    # Sem a duração da lista, como antes.
    sem = cursos_robo.OlhoNaAula()
    for segundos in (3, 30, 300):
        assert sem.olhar({"estado": "tocando", "posicao": 64}, segundos) is None


def _sessao_do_chrome(estado, posicao_s, velocidade=1.0):
    """O dumpsys media_session com só a aula no Chrome, nesse estado (3 tocando, 2 pausada, 6 carregando)."""
    return ("MEDIA SESSION SERVICE (dumpsys media_session)\nSessions Stack - have 1 sessions:\n"
            "  Chrome com.android.chrome/MediaSession (userId=0)\n    package=com.android.chrome\n    active=true\n"
            f"    state=PlaybackState {{state={estado}, position={int(posicao_s * 1000)}, buffered position=0, "
            f"speed={velocidade if estado == 3 else 0.0}, updated=1, actions=0, error=null}}\n"
            "    metadata: size=3, description=Aula, Curso, null\n")


class AulaNoCelular(CelularDoVolume):
    """
    O celular de mentira com a aula no Chrome: a página abre como em abre (o tipo e o porquê de ir_para_o_endereco),
    toca no play e para sozinha aos `dura` s do vídeo; comeca_em: o segundo do vídeo em que o play começa (o site
    lembra onde a pessoa parou); pula: (aos tantos s, para o segundo tal), o site que só leva o vídeo a esse ponto
    depois de ele começar; velocidade: a do player.
    """

    def __init__(self, relogio, dura=60, carrega=False, abre=("com vídeo", ""), comeca_em=0, pula=None, velocidade=1.0, **opcoes):
        super().__init__(**opcoes)
        self.pula, self.velocidade = pula, velocidade
        self.relogio, self.dura, self.carrega, self.abre, self.comeca_em = relogio, dura, carrega, abre, comeca_em
        self.comeco, self.pausada, self.eventos = None, False, []

    def tocar(self, d):
        self.comeco, self.pausada = self.relogio(), False
        self.eventos.append("play")
        return True

    def reiniciar(self, d):
        """O Reiniciar do player: o vídeo, pausado, volta ao começo, e o play seguinte toca dali."""
        self.eventos.append("reiniciar")
        self.comeca_em, self.comeco, self.pausada, self.pula = 0, None, False, None
        return True

    def shell(self, partes):
        if partes[:2] == ["dumpsys", "media_session"]:
            self.midia = self._midia()
        if partes == ["input", "keyevent", "KEYCODE_MEDIA_PAUSE"]:
            self.eventos.append("pausa")
            self.pausada = True
        if partes == ["input", "keyevent", "KEYCODE_MEDIA_PLAY"]:
            self.pausada = False
        if "--set" in partes:
            self.eventos.append(f"volume {partes[-1]}")
        return super().shell(partes)

    def _midia(self):
        if self.comeco is None:
            return SEM_SESSOES
        posicao = self.comeca_em + (self.relogio() - self.comeco) * self.velocidade
        if self.pula and posicao >= self.pula[0]:
            posicao += self.pula[1] - self.pula[0]
        if self.pausada or posicao >= self.dura:
            return _sessao_do_chrome(2, min(posicao, self.dura))
        if self.carrega and posicao >= 20:
            return _sessao_do_chrome(6, 20)
        return _sessao_do_chrome(3, posicao, self.velocidade)


def _gravar_a_aula(celular, tmp_path, tempo, quando=None, madrugada=lambda: True, gravador_vivo=True, **opcoes):
    """
    Grava a aula de mentira com o relógio de mentira; quando(t) roda a cada pausa (o robô pede, o gravador cai). As
    opcoes vão à gravação (o maximo do teste de dia). gravador_vivo: True ou False para todos os gravadores, ou a lista
    de como nasce cada um, na ordem (os que passam da lista nascem vivos).
    """
    gravadores = []
    vivos = list(gravador_vivo) if isinstance(gravador_vivo, (list, tuple)) else None

    def abrir(comando, **opcoes):
        processo = ProcessoDoGravador(comando, **opcoes)
        processo.vivo = gravador_vivo if vivos is None else (vivos.pop(0) if vivos else True)
        original = processo.send_signal

        def parar(sinal):
            celular.eventos.append("gravador parou")
            original(sinal)

        processo.send_signal = parar
        gravadores.append(processo)
        return processo

    def pausa(segundos):
        tempo[0] += segundos
        if quando:
            quando(tempo[0], gravadores)

    def ir_para_a_aula(d):
        # A página abre com o gravador já gravando: o vídeo pode começar sozinho com ela.
        celular.eventos.append("abriu gravando" if gravadores and gravadores[-1].vivo else "abriu sem gravar")
        return celular.abre

    destino = str(tmp_path / "aula.mkv")
    feito = cursos_robo.gravar_a_aula(celular, "celular:5555", destino, ir_para_a_aula, celular.tocar, pausa=pausa,
                                      relogio=lambda: tempo[0], abrir=abrir, madrugada=madrugada, **opcoes)
    return feito, destino, gravadores


def test_aula_aberta_gravada_inteira_com_o_volume_de_volta_antes_de_o_gravador_parar(bm, tmp_path):
    # P291 1 e o pedido de 22/11 (o celular no quarto do Rafael): o gravador liga antes de o volume subir e
    # para só depois de a aula pausar e o volume voltar. A página da aula abre já com ele gravando (23/11: o vídeo
    # pode começar sozinho com a página, e o começo dele fica na gravação).
    tempo = [0.0]
    celular = AulaNoCelular(lambda: tempo[0], dura=60, volume=2)
    feito, destino, gravadores = _gravar_a_aula(celular, tmp_path, tempo)
    assert feito == (True, True, "o vídeo parou")
    assert celular.eventos == ["volume 8", "abriu gravando", "play", "volume 2", "gravador parou"]
    assert os.path.exists(destino) and celular.volume == 2
    assert cursos_robo.estado_da_noite()["volume_antes"] is None
    # Enquanto grava, o sinal ao robô fica renovado (quem solta é a noite, no fim).
    assert cursos_robo.gravando()
    assert "--require-audio" in gravadores[0].comando and tempo[0] >= 5 + 60 + cursos_robo.PARADO_NO_FIM


def test_robo_que_pede_o_celular_para_a_aula_que_fica_pela_metade(bm, tmp_path):
    # O robô da Shopee Vídeo tem a preferência (pedido de 22/11): a aula pausa e solta o celular na hora, e
    # fica pela metade (P295 1: volta depois, do início).
    tempo = [0.0]
    celular = AulaNoCelular(lambda: tempo[0], dura=600, volume=2)

    def quando(agora, gravadores):
        if agora >= 30 and "pedido_em" not in cursos_robo.estado_da_noite():
            cursos_robo.pedir_o_celular("robô")

    feito, destino, _ = _gravar_a_aula(celular, tmp_path, tempo, quando)
    assert feito == (True, False, "o robô pediu o celular")
    assert celular.eventos == ["volume 8", "abriu gravando", "play", "pausa", "volume 2", "gravador parou"]
    assert tempo[0] < 40 and celular.volume == 2


def test_o_sinal_de_fora_para_a_aula_como_o_pedido_do_robo(bm, tmp_path, monkeypatch):
    # 11/12/2026, 06:13: a unidade da vez foi reiniciada de fora (o TERM do systemd), e o Python morria na hora, sem
    # pausar a aula nem calar o celular, que fica no quarto do Rafael. O sinal só pede a parada: na olhada seguinte, a
    # aula pausa e o volume volta antes de o gravador parar, e ela fica pela metade (volta depois, inteira).
    import signal
    monkeypatch.setattr(cursos_robo, "_sinal_de_parada", "")
    tempo = [0.0]
    celular = AulaNoCelular(lambda: tempo[0], dura=600, volume=2)

    def quando(agora, gravadores):
        if agora >= 30 and not cursos_robo.parada_pedida():
            cursos_robo._pedir_a_parada(signal.SIGTERM)

    feito, _, _ = _gravar_a_aula(celular, tmp_path, tempo, quando)
    assert feito == (True, False, cursos_robo.PARADA_POR_SINAL)
    assert celular.eventos == ["volume 8", "abriu gravando", "play", "pausa", "volume 2", "gravador parou"]
    assert tempo[0] < 40 and celular.volume == 2
    assert cursos_robo.PARADA_POR_SINAL in cursos_robo.PARADAS_DA_AULA


def test_a_vez_cuida_do_term_e_do_hup(bm, monkeypatch):
    import signal
    instalados = {}
    monkeypatch.setattr(cursos_robo.signal, "signal", lambda sinal, acao: instalados.__setitem__(sinal, acao))
    monkeypatch.setattr(cursos_robo, "noite", lambda: "x")
    assert cursos_robo.main(["noite"]) == 0
    assert instalados == {signal.SIGTERM: cursos_robo._pedir_a_parada, signal.SIGHUP: cursos_robo._pedir_a_parada}


def test_a_vez_parada_por_um_sinal_acaba_pelo_caminho_de_sempre_e_diz_a_parada(noite_do_curso, monkeypatch):
    # Pedida a parada, a vez acaba pelo caminho de sempre, e o registro diz o porquê e o sinal.
    import signal
    _lista_no_mapa(4)
    monkeypatch.setattr(cursos_robo, "_sinal_de_parada", "")
    cursos_robo._pedir_a_parada(signal.SIGTERM)
    resumo = noite_do_curso(_curso_da_noite(), None)
    assert resumo.endswith(f"parou: {cursos_robo.PARADA_POR_SINAL} (SIGTERM)")
    assert consultar("SELECT detalhe FROM registro_processos WHERE resultado = 'concluída'")[0].endswith(
        f"parou: {cursos_robo.PARADA_POR_SINAL} (SIGTERM)")


def test_gravador_que_cai_no_meio_pausa_a_aula_e_devolve_o_volume(bm, tmp_path):
    # Parado o gravador, o alto-falante volta a tocar: a aula pausa e o volume volta na hora.
    tempo = [0.0]
    celular = AulaNoCelular(lambda: tempo[0], dura=600, volume=2)

    def quando(agora, gravadores):
        if agora >= 20:
            gravadores[0].vivo = False

    feito, _, _ = _gravar_a_aula(celular, tmp_path, tempo, quando)
    assert feito == (True, False, "o gravador parou no meio")
    assert celular.eventos == ["volume 8", "abriu gravando", "play", "pausa", "volume 2"]


def test_a_aula_de_mais_de_quatro_horas_cabe_no_gravador(bm, tmp_path):
    # Em 24/12/2026, a aula 328 do curso 25 tinha 4 h e 8 s, e o gravador, com o limite de 4 h, parou 10 s antes do fim: a
    # aula ficou pela metade, e a vez começou as 4 h de novo.
    dura = cursos_robo.AULA_MAIS_LONGA + 8
    tempo = [0.0]
    celular = AulaNoCelular(lambda: tempo[0], dura=dura, volume=2)
    feito, _, gravadores = _gravar_a_aula(celular, tmp_path, tempo, duracao=dura)
    assert feito == (True, True, "o vídeo parou")
    assert f"--time-limit={dura + cursos_robo.FOLGA_DO_LIMITE}" in gravadores[0].comando


def test_o_gravador_que_para_nos_ultimos_segundos_fecha_a_aula_inteira(bm, tmp_path):
    for parado_aos, inteira, motivo in ((592, True, "o gravador parou no fim da aula"), (560, False, "o gravador parou no meio")):
        tempo = [0.0]
        celular = AulaNoCelular(lambda: tempo[0], dura=600, volume=2)

        def quando(agora, gravadores):
            if gravadores and celular.comeco is not None and agora - celular.comeco >= parado_aos:
                gravadores[-1].vivo = False

        feito, _, _ = _gravar_a_aula(celular, tmp_path, tempo, quando, duracao=600)
        assert feito == (True, inteira, motivo)


def test_o_teste_de_dia_grava_no_maximo_dez_minutos(bm, tmp_path):
    # A noite grava até AULA_MAIS_LONGA de uma vez; o teste de dia (curso:gravar:N), até GRAVACAO_DO_TESTE.
    tempo = [0.0]
    celular = AulaNoCelular(lambda: tempo[0], dura=60, volume=2)
    feito, _, gravadores = _gravar_a_aula(celular, tmp_path, tempo, maximo=cursos_robo.GRAVACAO_DO_TESTE)
    assert feito == (True, True, "o vídeo parou") and "--time-limit=600" in gravadores[0].comando
    tempo = [0.0]
    _, _, gravadores = _gravar_a_aula(AulaNoCelular(lambda: tempo[0], dura=60), tmp_path, tempo)
    assert f"--time-limit={cursos_robo.AULA_MAIS_LONGA}" in gravadores[0].comando


def test_gravador_que_nao_grava_o_som_nao_deixa_a_aula_tocar(bm, tmp_path):
    # Sem o som da gravação, o --require-audio para o gravador, e o alto-falante não ficaria mudo. Ligado de novo uma
    # vez, ele também não grava: a parada traz o motivo fixo da saída dele.
    tempo = [0.0]
    celular = AulaNoCelular(lambda: tempo[0], volume=2)
    feito, _, gravadores = _gravar_a_aula(celular, tmp_path, tempo, gravador_vivo=False)
    assert feito == (False, False, "o gravador não ficou gravando (a gravação não saiu)")
    assert celular.eventos == [] and celular.volume == 2 and len(gravadores) == 2
    assert _registro_da_aula() is None


def _registro_da_aula():
    """(resultado, detalhe, ok) da última linha da aula do curso no registro; None sem ela."""
    import registro_processos
    if not registro_processos.sequencia("curso", "aula do curso", "2000-01-01 00:00:00"):
        return None
    return consultar("SELECT resultado, detalhe, ok FROM registro_processos WHERE robo = 'curso' "
                     "AND processo = 'aula do curso' ORDER BY id DESC")


def test_o_gravador_que_nao_liga_e_ligado_de_novo_uma_vez(bm, tmp_path):
    # Checkup de 29/11/2026: 4 aulas ficaram pela metade com o gravador que não ficou gravando, todas ao ligá-lo de novo
    # logo depois de parar o de antes. O que não liga é ligado de novo uma vez, PAUSA_DO_GRAVADOR s depois, com o
    # celular ainda mudo, e o registro anota a 2ª vez, com o motivo da 1ª.
    tempo = [0.0]
    celular = AulaNoCelular(lambda: tempo[0], dura=60, volume=2)
    feito, destino, gravadores = _gravar_a_aula(celular, tmp_path, tempo, gravador_vivo=[False])
    assert feito == (True, True, "o vídeo parou") and len(gravadores) == 2
    assert celular.eventos == ["volume 8", "abriu gravando", "play", "volume 2", "gravador parou"]
    assert os.path.exists(destino) and not os.path.exists(destino + ".saida")
    assert _registro_da_aula() == (cursos_robo.GRAVADOR_NA_2A_VEZ, "a 1ª: a gravação não saiu", None)
    # Na gravação começada de novo, já deitada (P336 1): o 2º gravador não liga, o 3º liga, e a aula segue inteira.
    tempo = [0.0]
    cursos_robo._anotar(volume_antes=None)
    celular = AulaNoCelular(lambda: tempo[0], dura=60, volume=2)
    feito, _, gravadores = _gravar_a_aula(celular, tmp_path, tempo, gravador_vivo=[True, False], duracao=60,
                                          reiniciar=celular.reiniciar, **_tela_cheia_de_mentira(celular))
    assert feito == (True, True, "o vídeo parou") and len(gravadores) == 3
    assert celular.eventos == ["volume 8", "abriu gravando", "play", "pausa", "volume 0", "deitar", "reiniciar",
                               "gravador parou", "volume 8", "play", "volume 2", "gravador parou", "endireitar"]
    # Ligado de novo e sem gravar outra vez, a aula fica pela metade, com o motivo, e o celular continua mudo.
    tempo = [0.0]
    cursos_robo._anotar(volume_antes=None)
    celular = AulaNoCelular(lambda: tempo[0], dura=60, volume=2)
    feito, _, gravadores = _gravar_a_aula(celular, tmp_path, tempo, gravador_vivo=[True, False, False], duracao=60,
                                          reiniciar=celular.reiniciar, **_tela_cheia_de_mentira(celular))
    assert feito == (True, False, "o gravador não ficou gravando (a gravação não saiu)") and len(gravadores) == 3
    assert "volume 0" in celular.eventos and celular.eventos.count("volume 8") == 1


def test_madrugada_que_acaba_e_video_que_nao_carrega_param_a_aula(bm, tmp_path):
    # Às 3h45 (P289 1), a aula para pela metade, antes do descurtir das 4h.
    tempo = [0.0]
    celular = AulaNoCelular(lambda: tempo[0], dura=600, volume=2)
    feito, _, _ = _gravar_a_aula(celular, tmp_path, tempo, madrugada=lambda: tempo[0] < 40)
    assert feito == (True, False, "a madrugada acabou")
    assert celular.eventos[-3:] == ["pausa", "volume 2", "gravador parou"]
    # O vídeo que fica carregando não conta como aula inteira.
    tempo = [0.0]
    cursos_robo._anotar(volume_antes=None)
    celular = AulaNoCelular(lambda: tempo[0], dura=600, carrega=True, volume=2)
    feito, _, _ = _gravar_a_aula(celular, tmp_path, tempo)
    assert feito == (True, False, "carregando demais")
    assert celular.eventos[-2:] == ["volume 2", "gravador parou"]


def test_a_pagina_que_nao_abre_ou_sem_video_nao_toca_e_o_volume_volta(bm, tmp_path):
    # A aula que não abriu (o endereço que não ficou na barra) e a aula sem vídeo: nada de play, e o volume volta
    # antes de o gravador parar, como no fim de qualquer aula.
    for abre, feito_esperado in ((None, "o endereço não ficou escrito na barra"),
                                 ("sem vídeo", "")):
        tempo = [0.0]
        cursos_robo._anotar(volume_antes=None)
        celular = AulaNoCelular(lambda: tempo[0], volume=2, abre=(abre, feito_esperado))
        feito, _, _ = _gravar_a_aula(celular, tmp_path, tempo)
        esperado = ((False, False, "a aula não abriu (o endereço não ficou escrito na barra)") if abre is None
                    else (True, False, "sem vídeo"))
        assert feito == esperado
        assert celular.eventos == ["volume 8", "abriu gravando", "volume 2", "gravador parou"]


def test_o_video_conferido_pela_duracao_da_lista_do_inicio_ao_fim(bm, tmp_path):
    # Pedido do Rafael de 24/11/2026: nunca achar que viu a aula sem tê-la visto. Com a duração da lista, o vídeo que
    # começa adiantado (o site lembra onde a pessoa parou) para na 1ª olhada, e o que para antes do fim fica pela
    # metade.
    tempo = [0.0]
    celular = AulaNoCelular(lambda: tempo[0], dura=600, comeca_em=200, volume=2)
    feito, _, _ = _gravar_a_aula(celular, tmp_path, tempo, duracao=600)
    assert feito == (True, False, "o vídeo não começou do início (em 203 s de 600 s)") and tempo[0] < 20
    assert celular.eventos[-3:] == ["pausa", "volume 2", "gravador parou"]
    # O vídeo que começou sozinho com a página tocou só o tempo desde que ela começou a abrir: vale.
    tempo = [0.0]
    cursos_robo._anotar(volume_antes=None)
    celular = AulaNoCelular(lambda: tempo[0], dura=300, volume=2)

    def abre_devagar(d):
        tempo[0] += 30                     # a página levou 30 s para abrir, com o vídeo tocando desde o começo
        celular.comeca_em = 30
        return "com vídeo", ""
    celular.abre = None
    destino = str(tmp_path / "devagar.mkv")
    feito = cursos_robo.gravar_a_aula(celular, "celular:5555", destino, abre_devagar, celular.tocar,
                                      pausa=lambda s: tempo.__setitem__(0, tempo[0] + s), relogio=lambda: tempo[0],
                                      abrir=lambda comando, **opcoes: ProcessoDoGravador(comando, **opcoes),
                                      madrugada=lambda: True, duracao=300)
    assert feito == (True, True, "o vídeo parou")
    # Parado antes do fim da duração da lista: pela metade; dentro da folga do fim: inteiro.
    tempo = [0.0]
    cursos_robo._anotar(volume_antes=None)
    feito, _, _ = _gravar_a_aula(AulaNoCelular(lambda: tempo[0], dura=300, volume=2), tmp_path, tempo, duracao=600)
    assert feito[:2] == (True, False) and feito[2].startswith(cursos_robo.ANTES_DO_FIM)
    assert feito[2].endswith("s de 600 s): outro vídeo começou, e ele está em 6 s") and cursos_robo.no_video_pela_metade(feito[2])
    tempo = [0.0]
    cursos_robo._anotar(volume_antes=None)
    feito, _, _ = _gravar_a_aula(AulaNoCelular(lambda: tempo[0], dura=590, volume=2), tmp_path, tempo, duracao=600)
    assert feito == (True, True, "o vídeo parou")
    # A página que não é mais a da aula com o vídeo tocando: a gravação para ali.
    tempo = [0.0]
    cursos_robo._anotar(volume_antes=None)
    feito, _, _ = _gravar_a_aula(AulaNoCelular(lambda: tempo[0], dura=300, volume=2), tmp_path, tempo, duracao=300,
                                 na_aula_certa=lambda d: False)
    assert feito == (True, False, "a página não é a da aula da vez")
    # Sem a duração (a aula sem ela na lista), nada disso é conferido.
    tempo = [0.0]
    cursos_robo._anotar(volume_antes=None)
    feito, _, _ = _gravar_a_aula(AulaNoCelular(lambda: tempo[0], dura=600, comeca_em=200, volume=2), tmp_path, tempo)
    assert feito == (True, True, "o vídeo parou")


class AulaQueParaNoMeio(AulaNoCelular):
    """O vídeo que para sozinho em para_em (s) e só volta, dali, pela tecla de mídia ou pelo play do player (volta_por)."""

    def __init__(self, relogio, para_em, volta_por, **opcoes):
        super().__init__(relogio, **opcoes)
        self.para_em, self.volta_por = list(para_em), volta_por

    def _parado(self):
        return bool(self.para_em) and self.comeco is not None and (
            self.comeca_em + self.relogio() - self.comeco >= self.para_em[0])

    def _voltar(self, jeito):
        self.eventos.append(jeito)
        if self._parado() and jeito in self.volta_por:
            self.comeca_em, self.comeco = self.para_em.pop(0), self.relogio()

    def tocar(self, d):
        if self.comeco is None:
            return super().tocar(d)
        self._voltar("play do player")
        return True

    def shell(self, partes):
        if partes == ["input", "keyevent", "KEYCODE_MEDIA_PLAY"]:
            self._voltar("tecla de mídia")
        return super().shell(partes)

    def _midia(self):
        return _sessao_do_chrome(2, self.para_em[0]) if self._parado() and not self.pausada else super()._midia()


@pytest.mark.parametrize("volta_por, para_em, voltas", [
    (("tecla de mídia",), [300], ["tecla de mídia"]),
    (("play do player",), [300], ["tecla de mídia", "play do player"]),
    (("tecla de mídia", "play do player"), [100, 400], ["tecla de mídia", "play do player"])])
def test_o_video_que_para_no_meio_segue_do_ponto_em_que_parou_na_mesma_gravacao(bm, tmp_path, volta_por, para_em, voltas):
    # Em 23/12/2026, a aula 317 do curso 25 parou sozinha em 5932 s de 7422 s, e 1 h 39 de gravação voltou do zero.
    tempo = [0.0]
    celular = AulaQueParaNoMeio(lambda: tempo[0], para_em, volta_por, dura=600, volume=2)
    feito, _, gravadores = _gravar_a_aula(celular, tmp_path, tempo, duracao=600)
    assert feito == (True, True, "o vídeo parou") and len(gravadores) == 1
    assert [evento for evento in celular.eventos if evento in ("tecla de mídia", "play do player")] == voltas
    with bm.db.conexao() as con:
        registros = con.execute("SELECT detalhe FROM registro_processos WHERE resultado = ? ORDER BY rowid",
                                (cursos_robo.VIDEO_RETOMADO,)).fetchall()
    assert len(registros) == len(voltas) and "s de 600 s; vez 1" in registros[0][0]


class AulaQueTravaCarregando(AulaNoCelular):
    """O vídeo que fica preso em `preso` s, "tocando" com a velocidade 0, e só anda depois de uma pausa e um play."""

    def __init__(self, relogio, preso, **opcoes):
        super().__init__(relogio, **opcoes)
        self.preso, self.destravado = preso, False

    def _posicao(self):
        return self.comeca_em + self.relogio() - (self.comeco or 0)

    def shell(self, partes):
        if partes == ["input", "keyevent", "KEYCODE_MEDIA_PLAY"] and self.pausada:
            self.eventos.append("play pela tecla")
            self.comeca_em, self.comeco, self.pausada, self.destravado = self.preso, self.relogio(), False, True
        return super().shell(partes)

    def _midia(self):
        if self.comeco is not None and not self.pausada and not self.destravado and self._posicao() >= self.preso:
            return _sessao_do_chrome(3, self.preso).replace("speed=1.0", "speed=0.0")
        return super()._midia()


def test_o_video_que_trava_carregando_no_meio_volta_pela_pausa_e_pelo_play_na_mesma_gravacao(bm, tmp_path):
    tempo = [0.0]
    celular = AulaQueTravaCarregando(lambda: tempo[0], 300, dura=600, volume=2)
    feito, _, gravadores = _gravar_a_aula(celular, tmp_path, tempo, duracao=600)
    assert feito == (True, True, "o vídeo parou") and len(gravadores) == 1 and celular.eventos.count("play pela tecla") == 1


def test_o_video_que_nao_volta_a_tocar_fica_pela_metade_como_antes(bm, tmp_path):
    tempo = [0.0]
    celular = AulaQueParaNoMeio(lambda: tempo[0], [300], (), dura=600, volume=2)
    feito, _, _ = _gravar_a_aula(celular, tmp_path, tempo, duracao=600)
    assert feito[:2] == (True, False) and feito[2].startswith(cursos_robo.ANTES_DO_FIM)
    assert len([e for e in celular.eventos if e in ("tecla de mídia", "play do player")]) == cursos_robo.RETOMADAS_DO_VIDEO
    # O que só carrega ganha outras esperas, com a pausa e o play, sem toque na tela, e fica pela metade como antes.
    tempo = [0.0]
    cursos_robo._anotar(volume_antes=None)
    celular = AulaNoCelular(lambda: tempo[0], dura=10**6, carrega=True, volume=2)
    feito, _, _ = _gravar_a_aula(celular, tmp_path, tempo, duracao=600)
    assert feito == (True, False, "carregando demais") and celular.eventos.count("play") == 1
    assert tempo[0] >= cursos_robo.CARREGANDO_DEMAIS * (cursos_robo.RETOMADAS_DO_VIDEO + 1)


class AulaQueNaoMostraOFim(AulaNoCelular):
    """
    A sessão de mídia que segue "tocando" depois do fim do vídeo, parada no último segundo (ou num segundo do meio, com
    trava_em), como a da aula 21 do curso 7 em 10/12/2026.
    """

    def __init__(self, relogio, trava_em=None, **opcoes):
        super().__init__(relogio, **opcoes)
        self.trava_em = trava_em

    def _midia(self):
        if self.comeco is None:
            return SEM_SESSOES
        posicao = min(self.comeca_em + self.relogio() - self.comeco, self.trava_em or self.dura)
        return _sessao_do_chrome(2 if self.pausada else 3, posicao)


def test_a_gravacao_para_quando_passa_da_duracao_da_aula_sem_o_fim_visto(bm, tmp_path):
    # 10/12/2026: a aula 21 do curso 7 (uns 20 min) ficou 1 h 26 min gravando, com o fim do vídeo nunca visto pela sessão
    # de mídia, até o explorar pedir o celular. Passada a duração da lista e a FOLGA_DA_DURACAO, a gravação para:
    # inteira com o vídeo lido até o fim; pela metade sem ele, com o estado do vídeo e os segundos no motivo.
    tempo = [0.0]
    celular = AulaQueNaoMostraOFim(lambda: tempo[0], dura=600, trava_em=590, volume=2)
    feito, _, _ = _gravar_a_aula(celular, tmp_path, tempo, duracao=600)
    assert feito[:2] == (True, True) and feito[2].startswith(cursos_robo.PASSOU_DA_DURACAO)
    assert "o vídeo tocando, em 590 s; o maior lido 590 s de 600 s" in feito[2]
    assert 600 + cursos_robo.FOLGA_DA_DURACAO <= tempo[0] < 600 + cursos_robo.FOLGA_DA_DURACAO + 60
    assert celular.eventos[-3:] == ["pausa", "volume 2", "gravador parou"]
    # Parado no último segundo, ainda "tocando" (21/12/2026, a aula 91 do curso 25): acaba PARADO_NO_FIM s depois do
    # fim, inteira, sem esperar a FOLGA_DA_DURACAO.
    tempo = [0.0]
    cursos_robo._anotar(volume_antes=None)
    celular = AulaQueNaoMostraOFim(lambda: tempo[0], dura=600, volume=2)
    feito, _, _ = _gravar_a_aula(celular, tmp_path, tempo, duracao=600)
    assert feito == (True, True, "o vídeo parou")
    assert 600 + cursos_robo.PARADO_NO_FIM <= tempo[0] < 600 + cursos_robo.PARADO_NO_FIM + 10
    assert celular.eventos[-3:] == ["pausa", "volume 2", "gravador parou"]
    # Parado no meio, ainda "tocando": pela metade, e a noite segue para a aula seguinte (no_video_pela_metade).
    tempo = [0.0]
    cursos_robo._anotar(volume_antes=None)
    celular = AulaQueNaoMostraOFim(lambda: tempo[0], dura=600, trava_em=250, volume=2)
    feito, _, _ = _gravar_a_aula(celular, tmp_path, tempo, duracao=600)
    assert feito[:2] == (True, False) and "o maior lido 250 s de 600 s" in feito[2]
    assert cursos_robo.no_video_pela_metade(feito[2])
    assert cursos_robo.passou_da_duracao(None, 0, 600) == (
        f"{cursos_robo.PASSOU_DA_DURACAO} (o vídeo sem a sessão de mídia; o maior lido 0 s de 600 s)")


def _duracoes_erradas(bm):
    with bm.db.conexao() as con:
        if not con.execute("SELECT 1 FROM sqlite_master WHERE name = 'registro_processos'").fetchone():
            return []                   # nada registrado ainda
        return [linha[0] for linha in con.execute("SELECT detalhe FROM registro_processos WHERE resultado = ? ORDER BY rowid",
                                                  (cursos_robo.DURACAO_ERRADA,)).fetchall()]


def test_a_duracao_errada_da_lista_nao_corta_a_aula(bm, tmp_path):
    # Em 27/12/2026, a aula 12 do curso 31, de 2 h e 2 min, estava na lista do site com 1 segundo: a gravação parou aos 10 min, com o
    # vídeo tocando, dada como inteira.
    tempo = [0.0]
    celular = AulaNoCelular(lambda: tempo[0], dura=7340, volume=2)
    feito, _, gravadores = _gravar_a_aula(celular, tmp_path, tempo, duracao=1)
    assert feito == (True, True, "o vídeo parou") and tempo[0] >= 7340 and len(gravadores) == 1
    assert _duracoes_erradas(bm) == ["o vídeo em 24 s de 1 s"]
    # Com a sessão de mídia "tocando" parada no último segundo, a gravação para PRESO_SEM_DURACAO s depois dele.
    tempo = [0.0]
    cursos_robo._anotar(volume_antes=None)
    celular = AulaQueNaoMostraOFim(lambda: tempo[0], dura=2000, volume=2)
    feito, _, _ = _gravar_a_aula(celular, tmp_path, tempo, duracao=300)
    assert feito == (True, True, "o vídeo parou")
    assert 2000 + cursos_robo.PRESO_SEM_DURACAO <= tempo[0] < 2000 + cursos_robo.PRESO_SEM_DURACAO + 20


class AulaEmendadaNaSeguinte(AulaNoCelular):
    """A aula curta que o site emenda na seguinte do ponto em que ela parou: a posição pula para a frente."""

    def _midia(self):
        if self.comeco is None:
            return SEM_SESSOES
        andou = self.relogio() - self.comeco
        return _sessao_do_chrome(2 if self.pausada else 3, andou if andou < self.dura else 900 + andou)


def test_o_video_seguinte_que_o_site_emenda_nao_vale_como_duracao_errada(bm, tmp_path):
    tempo = [0.0]
    celular = AulaEmendadaNaSeguinte(lambda: tempo[0], dura=24, volume=2)
    feito, _, _ = _gravar_a_aula(celular, tmp_path, tempo, duracao=24)
    assert feito[2].startswith(cursos_robo.PASSOU_DA_DURACAO) and not _duracoes_erradas(bm)
    assert tempo[0] < 24 + cursos_robo.FOLGA_DA_DURACAO + 60


def test_o_video_adiantado_volta_ao_comeco_e_a_gravacao_comeca_de_novo(bm, tmp_path):
    # O site guarda onde o vídeo de cada aula parou (a das 3h45, a que o robô interrompeu): com o Reiniciar do player,
    # o vídeo adiantado volta ao começo uma vez, e a gravação começa de novo, sem o pedaço adiantado. O celular fica
    # mudo enquanto o gravador para e liga, e o volume da aula volta só com o novo gravando.
    tempo = [0.0]
    celular = AulaNoCelular(lambda: tempo[0], dura=600, comeca_em=200, volume=2)
    feito, _, gravadores = _gravar_a_aula(celular, tmp_path, tempo, duracao=600, reiniciar=celular.reiniciar)
    assert feito == (True, True, "o vídeo parou") and len(gravadores) == 2
    assert celular.eventos == ["volume 8", "abriu gravando", "play", "reiniciar", "volume 0", "gravador parou",
                               "volume 8", "play", "volume 2", "gravador parou"]
    # O Reiniciar que não leva o vídeo ao começo vale uma vez só: a aula fica pela metade, como sem ele.
    tempo = [0.0]
    cursos_robo._anotar(volume_antes=None)
    celular = AulaNoCelular(lambda: tempo[0], dura=600, comeca_em=200, volume=2)
    feito, _, gravadores = _gravar_a_aula(celular, tmp_path, tempo, duracao=600, reiniciar=lambda d: True)
    assert feito[:2] == (True, False) and feito[2].startswith(cursos_robo.NAO_DO_INICIO) and len(gravadores) == 2


def test_o_video_que_pula_um_pedaco_volta_ao_comeco_e_e_gravado_de_novo(bm, tmp_path):
    # O site do curso 38 começa o vídeo do zero e, uns segundos depois, o leva ao ponto em que a aula tinha parado: a gravação saía com um
    # pedaço a menos e valia como inteira.
    tempo = [0.0]
    celular = AulaNoCelular(lambda: tempo[0], dura=600, pula=(6, 440))
    feito, _, gravadores = _gravar_a_aula(celular, tmp_path, tempo, duracao=600, reiniciar=celular.reiniciar)
    assert feito == (True, True, "o vídeo parou") and len(gravadores) == 2 and celular.eventos.count("reiniciar") == 1
    assert tempo[0] > 600
    # Sem como voltar ao começo, a aula fica pela metade, e a noite segue para a seguinte.
    tempo = [0.0]
    celular = AulaNoCelular(lambda: tempo[0], dura=600, pula=(6, 440))
    feito, _, _ = _gravar_a_aula(celular, tmp_path, tempo, duracao=600, reiniciar=lambda d: False)
    assert feito[:2] == (True, False) and feito[2].startswith(f"{cursos_robo.PULOU_UM_PEDACO} (de ") and tempo[0] < 30
    assert cursos_robo.no_video_pela_metade(feito[2])


def test_a_aula_que_toca_em_outra_velocidade_para_logo_e_fica_para_depois(bm, tmp_path):
    # 28/12/2026: o player do curso 38 tocava a 1,5x. A aula de 95 s saiu com 87 s, dentro das folgas, e ficou como inteira.
    tempo = [0.0]
    celular = AulaNoCelular(lambda: tempo[0], dura=95, velocidade=1.5)
    feito, _, gravadores = _gravar_a_aula(celular, tmp_path, tempo, duracao=95, reiniciar=celular.reiniciar)
    assert feito == (True, False, f"{cursos_robo.OUTRA_VELOCIDADE} (1.5x)") and tempo[0] < 30 and len(gravadores) == 1
    assert cursos_robo.no_video_pela_metade(feito[2]) and celular.eventos[-1] == "gravador parou"
    # Na normal, a mesma aula fica inteira.
    tempo = [0.0]
    celular = AulaNoCelular(lambda: tempo[0], dura=95)
    assert _gravar_a_aula(celular, tmp_path, tempo, duracao=95, reiniciar=celular.reiniciar)[0] == (True, True, "o vídeo parou")


def test_a_gravacao_mais_curta_que_a_aula_nunca_e_inteira(bm, tmp_path, monkeypatch):
    # Também com o pulo que as leituras não viram: o tempo gravado tem de ter o tamanho da aula (pedido do Rafael, 27/12/2026).
    monkeypatch.setattr(cursos_robo.OlhoNaAula, "_conferir_o_pulo", lambda olho, posicao, segundos: None)
    tempo = [0.0]
    celular = AulaNoCelular(lambda: tempo[0], dura=600, pula=(6, 440))
    feito, _, _ = _gravar_a_aula(celular, tmp_path, tempo, duracao=600, reiniciar=celular.reiniciar)
    assert feito[:2] == (True, False) and feito[2].startswith(cursos_robo.PULOU_UM_PEDACO) and feito[2].endswith("s gravados de 600 s)")
    assert not cursos_robo.falta_tempo(572, 600) and cursos_robo.falta_tempo(560, 600) and not cursos_robo.falta_tempo(5, None)


# A barra do player com o vídeo pausado, na forma do Chrome do Motorola (24/11/2026), com o endereço inventado.
BARRA_DO_PLAYER = """<?xml version='1.0' encoding='UTF-8' standalone='yes' ?>
<hierarchy rotation="0">
  <node class="android.widget.EditText" resource-id="com.android.chrome:id/url_bar" clickable="true"
        text="escola.exemplo.pro/m/lessons/abcDEF123_x-y" content-desc="" bounds="[211,120][691,267]" />
  <node class="android.widget.ToggleButton" resource-id="" clickable="true" text="Reiniciar" content-desc=""
        bounds="[10,889][99,975]" />
  <node class="android.widget.ToggleButton" resource-id="" clickable="true" text="Retroceder 10s" content-desc=""
        bounds="[102,889][189,975]" />
  <node class="android.widget.ToggleButton" resource-id="" clickable="true" text="Tocar vídeo" content-desc=""
        bounds="[191,889][280,975]" />
  <node class="android.widget.ToggleButton" resource-id="" clickable="true" text="Mutar" content-desc=""
        bounds="[504,889][593,975]" />
  <node class="android.widget.ToggleButton" resource-id="" clickable="true" text="Configurações" content-desc=""
        bounds="[798,889][887,975]" />
  <node class="android.widget.Button" resource-id="" clickable="true" text="Próximo: Aula de exemplo dois"
        content-desc="" bounds="[0,2175][1080,2394]" />
</hierarchy>"""


class PlayerPausado(CelularDoVolume):
    """O Chrome de mentira com a aula em `posicao` s e a barra do player à vista; o Reiniciar a leva a 0 s (volta)."""

    def __init__(self, posicao=49, estado=2, barra=BARRA_DO_PLAYER, volta=True, **opcoes):
        super().__init__(midia=_sessao_do_chrome(estado, posicao), **opcoes)
        self.barra, self.volta, self.toques = barra, volta, []

    def dump_hierarchy(self):
        return self.barra

    def click(self, x, y):
        self.toques.append((x, y))
        if (x, y) == (54, 932) and self.volta:
            self.midia = _sessao_do_chrome(2, 0)


def test_o_reiniciar_do_player_volta_o_video_ao_comeco_sem_tocar_no_mudo(bm):
    # O teste de 24/11/2026: pausado aos 49 s e reaberto, o vídeo voltou aos 54 s; pausado aos 12 s, o Reiniciar o
    # levou aos 0 s. Só o Reiniciar é tocado: o Mutar, na mesma barra, nunca (pedido do Rafael, 23/11/2026).
    sem_espera = {"pausa": lambda s: None}
    celular = PlayerPausado()
    assert cursos_robo.voltar_ao_comeco(celular, **sem_espera) and celular.toques == [(54, 932)]
    # Tocando, o vídeo pausa antes do toque (a barra aparece com ele parado).
    celular = PlayerPausado(estado=3)
    assert cursos_robo.voltar_ao_comeco(celular, **sem_espera) and celular.toques == [(54, 932)]
    assert ["input", "keyevent", "KEYCODE_MEDIA_PAUSE"] in celular.comandos
    # Sem o Reiniciar à vista, nada é tocado; o vídeo que não chegou ao começo não vale.
    celular = PlayerPausado(barra=BARRA_DO_PLAYER.replace('text="Reiniciar"', 'text="Legendas"'))
    assert not cursos_robo.voltar_ao_comeco(celular, **sem_espera) and celular.toques == []
    celular = PlayerPausado(volta=False)
    assert not cursos_robo.voltar_ao_comeco(celular, **sem_espera) and celular.toques == [(54, 932)]
    assert cursos_robo.botao_do_reiniciar(BARRA_DO_PLAYER) == (54, 932)


# A barra do player com o botão de tela cheia no fim (mapeada em 28/11/2026) e a tela cheia: em pé, como o Chrome a
# deixa sozinho (o vídeo da largura da tela, a barra embaixo), e deitada, com o vão da câmera à esquerda.
BARRA_COM_A_TELA_CHEIA = BARRA_DO_PLAYER.replace(
    '  <node class="android.widget.Button" resource-id="" clickable="true" text="Próximo:',
    '  <node class="android.widget.ToggleButton" resource-id="" clickable="true" text="Colocar em tela cheia" '
    'content-desc=""\n        bounds="[979,889][1068,975]" />\n'
    '  <node class="android.widget.Button" resource-id="" clickable="true" text="Próximo:')
TELA_CHEIA_EM_PE = """<?xml version='1.0' encoding='UTF-8' standalone='yes' ?>
<hierarchy rotation="0">
  <node class="android.widget.FrameLayout" resource-id="android:id/content" clickable="false" text="" content-desc=""
        bounds="[0,120][1080,2520]" />
  <node class="android.widget.ToggleButton" resource-id="" clickable="true" text="Mutar" content-desc=""
        bounds="[506,2422][593,2511]" />
  <node class="android.widget.ToggleButton" resource-id="" clickable="true" text="Sair da tela cheia" content-desc=""
        bounds="[979,2422][1068,2511]" />
</hierarchy>"""
TELA_CHEIA_DEITADA = """<?xml version='1.0' encoding='UTF-8' standalone='yes' ?>
<hierarchy rotation="1">
  <node class="android.widget.FrameLayout" resource-id="android:id/content" clickable="false" text="" content-desc=""
        bounds="[120,0][2520,1080]" />
  <node class="android.widget.ToggleButton" resource-id="" clickable="true" text="Reiniciar" content-desc=""
        bounds="[130,960][219,1050]" />
  <node class="android.widget.ToggleButton" resource-id="" clickable="true" text="Mutar" content-desc=""
        bounds="[620,960][709,1050]" />
  <node class="android.widget.ToggleButton" resource-id="" clickable="true" text="Sair da tela cheia" content-desc=""
        bounds="[2410,960][2499,1050]" />
</hierarchy>"""


class TelaCheiaNoCelular(CelularDoVolume):
    """
    O Chrome de mentira com a aula pausada e o botão de tela cheia do player: o toque nele põe o player em tela cheia
    em pé, como no Motorola, e a tela deita só pelo comando do Android (deita=False: não deita). O botão de sair (com
    sai=False, não sai) e a tecla voltar tiram da tela cheia; presa=True: nada tira.
    """

    def __init__(self, deita=True, sai=True, presa=False, barra=BARRA_COM_A_TELA_CHEIA, **opcoes):
        super().__init__(midia=_sessao_do_chrome(2, 0), rotacao={"accelerometer_rotation": "0", "user_rotation": "0"},
                         **opcoes)
        self.deita, self.sai, self.presa, self.barra = deita, sai, presa, barra
        self.cheia, self.giro, self.toques, self.teclas = False, 0, [], []
        self.wm = "Physical size: 1080x2520\n"

    @property
    def info(self):
        return {"displayRotation": self.giro}

    def dump_hierarchy(self):
        if not self.cheia:
            return self.barra
        return TELA_CHEIA_DEITADA if self.giro in (1, 3) else TELA_CHEIA_EM_PE

    def click(self, x, y):
        self.toques.append((x, y))
        if not self.cheia and (x, y) == (1023, 932):
            self.cheia = True
        elif self.cheia and self.sai and not self.presa and (x, y) in ((2454, 1005), (1023, 2466)):
            self.cheia = False

    def press(self, tecla):
        self.teclas.append(tecla)
        if tecla == "back" and not self.presa:
            self.cheia = False

    def shell(self, partes):
        import types
        if partes == ["wm", "size"]:
            return types.SimpleNamespace(output=self.wm, exit_code=0)
        if partes[:4] == ["cmd", "window", "user-rotation", "lock"] and (self.deita or partes[4] == "0"):
            if not (self.presa and partes[4] == "0"):
                self.giro = int(partes[4])
            self.rotacao.update(accelerometer_rotation="0", user_rotation=partes[4])
        return super().shell(partes)


def test_o_video_da_aula_vai_a_tela_cheia_deitada_e_volta_em_pe(bm):
    # P336 1 (28/11/2026): só o vídeo da aula fica deitado, em tela cheia, pelo botão do player e o comando do Android
    # (o Chrome não deita sozinho); no fim, a tela volta em pé (P301 2). Só os botões de tela cheia: o Mutar, na mesma
    # barra, nunca (pedido do Rafael, 23/11/2026).
    sem_espera = {"pausa": lambda s: None}
    celular = TelaCheiaNoCelular()
    assert cursos_robo.entrar_na_tela_cheia(celular, **sem_espera) == ""
    assert celular.toques == [(1023, 932)] and celular.cheia and celular.giro == 1
    assert cursos_robo.DEITAR_A_TELA in celular.comandos
    assert cursos_robo.sair_da_tela_cheia(celular, **sem_espera)
    assert celular.toques == [(1023, 932), (2454, 1005)] and celular.teclas == []
    assert not celular.cheia and celular.giro == 0 and cursos_robo.TRAVAR_EM_PE in celular.comandos
    assert celular.rotacao == {"accelerometer_rotation": "0", "user_rotation": "0"}
    # Sem o botão de tela cheia à vista, nada é tocado, e a tela fica como está.
    celular = TelaCheiaNoCelular(barra=BARRA_DO_PLAYER)
    assert cursos_robo.entrar_na_tela_cheia(celular, **sem_espera) == cursos_robo.SEM_O_BOTAO_DA_TELA_CHEIA
    assert celular.toques == [] and cursos_robo.DEITAR_A_TELA not in celular.comandos
    assert cursos_robo.SEM_O_BOTAO_DA_TELA_CHEIA in cursos_robo.SEM_MEXER_NA_TELA
    # A tela que não deita: o player fica em tela cheia em pé, e quem chama o tira dela pelo botão, embaixo.
    celular = TelaCheiaNoCelular(deita=False)
    assert cursos_robo.entrar_na_tela_cheia(celular, **sem_espera) == "a tela não deitou"
    assert cursos_robo.sair_da_tela_cheia(celular, **sem_espera) and celular.toques[-1] == (1023, 2466)
    assert not celular.cheia


PAGINA_NOS_COMENTARIOS = """<?xml version='1.0' encoding='UTF-8' standalone='yes' ?>
<hierarchy rotation="0">
  <node class="android.webkit.WebView" resource-id="" clickable="false" text="" content-desc=""
        bounds="[0,120][1080,2394]">
    <node class="android.widget.TextView" resource-id="" clickable="false" text="Aula de exemplo um" content-desc=""
          bounds="[44,300][600,360]" />
    <node class="android.widget.Button" resource-id="" clickable="true" text="Comentários" content-desc=""
          bounds="[303,540][520,690]" />
  </node>
  <node class="android.widget.Button" resource-id="" clickable="true" text="Próximo: Aula de exemplo dois"
        content-desc="" bounds="[0,2175][1080,2394]" />
</hierarchy>"""


class PaginaQueDesceu(TelaCheiaNoCelular):
    """A página que desceu sozinha até os comentários depois do play: o player volta à tela no arrasto para cima."""

    def __init__(self, **opcoes):
        super().__init__(**opcoes)
        self.arrastos = []

    def dump_hierarchy(self):
        return PAGINA_NOS_COMENTARIOS if not self.arrastos else super().dump_hierarchy()

    def swipe(self, *arrasto):
        self.arrastos.append(arrasto)


def test_a_pagina_que_desceu_depois_do_play_sobe_ate_o_player_antes_da_tela_cheia(bm):
    # Na noite de 28/11/2026, a página da aula 5 do curso 4 desceu sozinha até os comentários um segundo depois do play,
    # e o player ficou fora da tela a aula toda: antes do botão de tela cheia, a página sobe até o player inteiro.
    sem_espera = {"pausa": lambda s: None}
    celular = PaginaQueDesceu()
    assert cursos_robo.entrar_na_tela_cheia(celular, **sem_espera) == ""
    assert celular.arrastos == [(*cursos_robo.SUBIDA_DA_PAGINA, 0.3)]
    assert celular.toques == [(1023, 932)] and celular.cheia and celular.giro == 1
    # Com o player inteiro à vista, a página não é arrastada.
    celular = TelaCheiaNoCelular()
    celular.swipe = lambda *arrasto: pytest.fail("arrastou a página com o player à vista")
    assert cursos_robo.entrar_na_tela_cheia(celular, **sem_espera) == ""


def test_a_tecla_voltar_so_sai_da_tela_cheia_com_o_botao_de_sair_a_vista(bm):
    # Na tela cheia, a tecla voltar do Android só sai dela; fora, sairia da página da aula: ela vai só quando o botão de
    # sair continua à vista depois do toque nele.
    sem_espera = {"pausa": lambda s: None}
    celular = TelaCheiaNoCelular(sai=False)
    cursos_robo.entrar_na_tela_cheia(celular, **sem_espera)
    assert cursos_robo.sair_da_tela_cheia(celular, **sem_espera)
    assert celular.teclas == ["back"] and not celular.cheia and celular.giro == 0
    # Fora da tela cheia, nada é tocado e a tecla voltar não vai: a tela só fica em pé.
    celular = TelaCheiaNoCelular()
    assert cursos_robo.sair_da_tela_cheia(celular, **sem_espera)
    assert celular.teclas == [] and celular.toques == [] and cursos_robo.TRAVAR_EM_PE in celular.comandos
    # A que não sai de jeito nenhum vai ao registro (a noite seguinte tenta de novo antes da aula).
    celular = TelaCheiaNoCelular(presa=True)
    cursos_robo.entrar_na_tela_cheia(celular, **sem_espera)
    assert not cursos_robo.sair_da_tela_cheia(celular, **sem_espera) and celular.teclas == ["back"]
    assert _registro_da_tela() == (cursos_robo.TELA_CHEIA_SEM_SAIR, "a tela continuou deitada", 0)


def test_o_video_deitado_e_recortado_no_meio_da_tela_cheia(bm, tmp_path, monkeypatch):
    # Na tela cheia deitada, o vídeo em 16:9 fica no meio da página, com faixas pretas dos lados: as fotos saem só dele.
    assert cursos_robo.caixa_do_video_deitado(TELA_CHEIA_DEITADA) == [360, 0, 2280, 1080]
    com_o_vao_do_outro_lado = TELA_CHEIA_DEITADA.replace("[120,0][2520,1080]", "[0,0][2400,1080]")
    assert cursos_robo.caixa_do_video_deitado(com_o_vao_do_outro_lado) == [240, 0, 2160, 1080]
    assert cursos_robo.caixa_do_video_deitado(BARRA_DO_PLAYER) is None
    celular = TelaCheiaNoCelular()
    assert cursos_robo.tamanho_da_tela(celular) == (1080, 2520)
    celular.wm = "Physical size: 1080x2520\nOverride size: 720x1680\n"
    assert cursos_robo.tamanho_da_tela(celular) == (720, 1680)
    celular.wm = ""
    assert cursos_robo.tamanho_da_tela(celular) is None
    # A largura da tela deitada vem do Android (a tela inteira, com o vão da câmera); o recorte, na escala da gravação.
    celular = TelaCheiaNoCelular()
    celular.cheia, celular.giro = True, 1
    destino = str(tmp_path / "aula.mkv")
    assert cursos_robo.anotar_o_player(celular, destino, deitada=True) == [360, 0, 2280, 1080]
    assert json.loads(open(destino + ".player.json").read()) == {"caixa": [360, 0, 2280, 1080], "largura": 2520,
                                                                 "deitada": True}
    monkeypatch.setattr(cursos_robo.videos, "tamanho_do_quadro", lambda arquivo, timeout=30: (1920, 823))
    assert cursos_robo.recorte_do_player(destino) == (274, 0, 1463, 823)
    assert cursos_robo.video_deitado(destino) and not cursos_robo.video_deitado(str(tmp_path / "outra.mkv"))


def _tela_cheia_de_mentira(celular, porque=""):
    def deitar(d):
        celular.eventos.append("deitar")
        return porque

    def endireitar(d):
        celular.eventos.append("endireitar")
        return True
    return {"deitar": deitar, "endireitar": endireitar}


def test_a_aula_grava_deitada_do_comeco_e_a_tela_volta_em_pe_depois_do_gravador(bm, tmp_path):
    # P336 1: com o vídeo conferido na página em pé, ele pausa, o celular fica mudo, o vídeo vai à tela cheia deitada e
    # volta ao começo, e a gravação começa de novo, já deitada (um tamanho só por gravação). No fim, a tela volta em pé
    # depois de o gravador parar, antes de tudo o que vem depois do vídeo.
    tempo = [0.0]
    celular = AulaNoCelular(lambda: tempo[0], dura=60, volume=2)
    feito, _, gravadores = _gravar_a_aula(celular, tmp_path, tempo, duracao=60, reiniciar=celular.reiniciar,
                                          **_tela_cheia_de_mentira(celular))
    assert feito == (True, True, "o vídeo parou") and len(gravadores) == 2
    assert celular.eventos == ["volume 8", "abriu gravando", "play", "pausa", "volume 0", "deitar", "reiniciar",
                               "gravador parou", "volume 8", "play", "volume 2", "gravador parou", "endireitar"]
    assert _registro_da_tela()[:2:2] == (cursos_robo.DEITADA,) and _registro_da_tela()[2] == 1
    # O robô que pede o celular no meio: a tela também volta em pé, depois do gravador.
    tempo = [0.0]
    cursos_robo._anotar(volume_antes=None)
    celular = AulaNoCelular(lambda: tempo[0], dura=600, volume=2)

    def quando(agora, gravadores):
        if agora >= 60 and "pedido_em" not in cursos_robo.estado_da_noite():
            cursos_robo.pedir_o_celular("robô")
    feito, _, _ = _gravar_a_aula(celular, tmp_path, tempo, quando, reiniciar=celular.reiniciar,
                                 **_tela_cheia_de_mentira(celular))
    assert feito == (True, False, "o robô pediu o celular")
    assert celular.eventos[-3:] == ["volume 2", "gravador parou", "endireitar"]


def test_a_aula_sem_a_tela_cheia_deitada_grava_em_pe_como_antes(bm, tmp_path):
    # Sem o botão de tela cheia (nada tocado), a gravação de antes segue, com o volume da aula de volta; com a tela que
    # não deitou, ela volta em pé na hora, e o vídeo volta ao começo, com a gravação começada de novo em pé.
    tempo = [0.0]
    celular = AulaNoCelular(lambda: tempo[0], dura=60, volume=2)
    feito, _, gravadores = _gravar_a_aula(celular, tmp_path, tempo, duracao=60, reiniciar=celular.reiniciar,
                                          **_tela_cheia_de_mentira(celular, cursos_robo.SEM_O_BOTAO_DA_TELA_CHEIA))
    assert feito == (True, True, "o vídeo parou") and len(gravadores) == 1
    assert celular.eventos == ["volume 8", "abriu gravando", "play", "pausa", "volume 0", "deitar", "volume 8",
                               "play", "volume 2", "gravador parou"]
    assert _registro_da_tela() == (cursos_robo.EM_PE_SEM_A_TELA_CHEIA, cursos_robo.SEM_O_BOTAO_DA_TELA_CHEIA, 0)
    tempo = [0.0]
    cursos_robo._anotar(volume_antes=None)
    celular = AulaNoCelular(lambda: tempo[0], dura=60, volume=2)
    feito, _, gravadores = _gravar_a_aula(celular, tmp_path, tempo, duracao=60, reiniciar=celular.reiniciar,
                                          **_tela_cheia_de_mentira(celular, "a tela não deitou"))
    assert feito == (True, True, "o vídeo parou") and len(gravadores) == 2
    assert celular.eventos == ["volume 8", "abriu gravando", "play", "pausa", "volume 0", "deitar", "endireitar",
                               "reiniciar", "gravador parou", "volume 8", "play", "volume 2", "gravador parou"]
    # Sem o deitar (a chave desligada ou quem não grava assim), nada disso acontece.
    tempo = [0.0]
    cursos_robo._anotar(volume_antes=None)
    celular = AulaNoCelular(lambda: tempo[0], dura=60, volume=2)
    feito, _, gravadores = _gravar_a_aula(celular, tmp_path, tempo, duracao=60, reiniciar=celular.reiniciar)
    assert celular.eventos == ["volume 8", "abriu gravando", "play", "volume 2", "gravador parou"]


def test_o_erro_ao_por_a_tela_em_pe_no_fim_vai_ao_registro_sem_parar_a_gravacao(bm, tmp_path):
    tempo = [0.0]
    celular = AulaNoCelular(lambda: tempo[0], dura=60, volume=2)

    def endireitar(d):
        raise RuntimeError("adb caiu")
    feito, _, _ = _gravar_a_aula(celular, tmp_path, tempo, duracao=60, reiniciar=celular.reiniciar,
                                 deitar=lambda d: "", endireitar=endireitar)
    assert feito == (True, True, "o vídeo parou")
    assert _registro_da_tela() == (cursos_robo.TELA_CHEIA_SEM_SAIR, "erro: RuntimeError", 0)


def test_tela_cheia_so_com_a_chave_ligada(monkeypatch):
    feito = cursos_robo.tela_cheia(lambda s: None)
    assert set(feito) == {"deitar", "endireitar"}
    monkeypatch.setattr(cursos_robo, "VIDEO_DEITADO", False)
    assert cursos_robo.tela_cheia(lambda s: None) == {}


CHROME = "com.android.chrome"


# A barra de status do Android, que a leitura da tela traz junto do app da frente (o pacote do sistema), com uma
# notificação inventada.
BARRA_DE_STATUS = ('<node package="com.android.systemui" class="android.widget.FrameLayout" resource-id="" text="" '
                   'content-desc="" bounds="[0,0][1080,100]"><node package="com.android.systemui" '
                   'class="android.widget.ImageView" resource-id="" text="" content-desc="Notificação do Exemplo: '
                   '3 mensagens novas" bounds="[20,10][80,90]" /><node package="com.android.systemui" '
                   'class="android.widget.TextView" resource-id="" text="Bateria em 50 porcento." content-desc="" '
                   'bounds="[900,10][1060,90]" /></node>')


# Os avisos que tampam a página de um link (P305 1): a propaganda do app do site, com o Baixar e o Fechar, o aviso de
# cookies, com o Rejeitar e o Aceitar, nos termos, um Aceitar sem a palavra cookie na página, e, no documento do Google,
# a propaganda do app dele, com o "Agora não" e o "Usar o app".
NOS_DOS_AVISOS = {
    "propaganda": [("TextView", "É melhor com o aplicativo.", "[100,600][980,680]"),
                   ("Button", "Baixar", "[300,1500][780,1580]"), ("Button", "Fechar", "[940,320][1020,400]")],
    "cookies": [("TextView", "Usamos cookies para fins de marketing.", "[60,2000][1020,2080]"),
                ("Button", "Rejeitar todos", "[60,2150][520,2250]"),
                ("Button", "Aceitar todos", "[560,2150][1020,2250]")],
    "termos": [("TextView", "Leia os termos de uso.", "[60,2000][1020,2080]"),
               ("Button", "Aceitar todos", "[560,2150][1020,2250]")],
    "documentos": [("TextView", "Editar com o app Documentos", "[60,1640][1020,1720]"),
                   ("TextView", "Faça ajustes e deixe comentários.", "[60,1740][1020,1820]"),
                   ("Button", "AGORA NÃO", "[100,1990][480,2080]"), ("Button", "USAR O APP", "[600,1990][980,2080]")],
}
FECHAR_OS_AVISOS = {"propaganda": ("Fechar", (940, 320, 1020, 400)),
                    "cookies": ("Aceitar todos", (560, 2150, 1020, 2250)),
                    "termos": ("Aceitar todos", (560, 2150, 1020, 2250)),
                    "documentos": ("AGORA NÃO", (100, 1990, 480, 2080))}
AVISOS_DO_LINK = {"cookies": ("propaganda", "cookies"), "termos": ("termos",)}
# O andamento do curso no alto da página da aula ("33% concluído · 120/362 aulas" no site).
ANDAMENTO_NO_ALTO = ('<node class="android.widget.TextView" resource-id="" clickable="false" '
                     'text="0% concluído · 0/{total} aulas" content-desc="" bounds="[200,300][840,350]" />')


# A propaganda do app que só a foto mostra (12/12/2026): as linhas que o leitor acha na foto dela, com o meio de cada
# uma, e o ponto do Continuar dela.
CONTINUAR_DA_PROPAGANDA = (540, 2170)
PROPAGANDA_NA_FOTO = {
    "continuar": [("É melhor com o aplicativo.", (540, 1190)), ("Baixar", (540, 2050)),
                  ("Continuar", CONTINUAR_DA_PROPAGANDA)],
    "sem continuar": [("É melhor com o aplicativo.", (540, 1190)), ("Baixar", (540, 2050))],
}


class SiteDoCurso(CelularDoVolume):
    """
    O Chrome de mentira com o site do curso: as aulas em ordem [(nome, segundos, endereço[, tipo])], a barra de
    endereço, o player (só com a página no alto) e a barra do Próximo. O endereço vai à barra pelo adb, tecla por tecla,
    e o Enter abre a aula escrita. O Próximo troca a aula na mesma página, do alto, e o endereço da barra continua o da
    aula aberta pelo Enter, como no site de verdade (23/11/2026). Com outro app na frente (na_frente), só ele aparece na
    tela; abre_o_chrome=False: o Chrome não vem para a frente. A aula de tipo "documento" não tem player: tem o leitor
    de PDF com o Baixar, o texto com o "Ver mais", um link e as abas; a de tipo "texto longo" tem o texto em duas telas
    (as abas aparecem depois de rolar). autoplay: a página aberta começa a tocar sozinha (sem o play na tela);
    escreve=False: o que vai pelo adb não chega à barra; completa: o pedaço que o Chrome completa sozinho depois do
    escrito, marcado; rotulo_no_texto: o nome do play no texto do botão, como no Motorola. aberturas: (volume,
    gravando) de cada aula aberta (pelo Enter ou pelo Próximo). nova_guia: o Chrome na página de Nova guia (a caixa de
    busca dela abre a barra); barra_escondida: a página rolada para baixo, sem a barra no alto (rolar para cima a traz,
    se a rolagem funciona). baixa: o Baixar do leitor de PDF baixa o documento; aviso: quantas leituras da tela o aviso
    do download do Chrome fica nela. texto_na_videoaula: a página da videoaula tem, embaixo do vídeo, um texto e um
    link. volumes_das_telas: o volume de mídia em cada print da tela. A aula de tipo "slides" é um carrossel de
    imagens (slides: quantas), com o Anterior e o Próximo dele; carrossel_volta: o Próximo do último volta ao 1º.
    A barra tocada entra em edição (o foco nela, com o teclado, como no Chrome de 25/11/2026): edicao_lenta, depois de
    quantas leituras da tela; abre_a_edicao=False, nunca. Fora da edição, o que vai pelo adb chega à página
    (na_pagina). Tocada já em edição, a barra fica com o que estava escrito, e a escrita vai depois dele; edicao_aberta:
    a barra começa em edição, com esse texto. escrita_lenta: em quantas leituras da tela a barra mostra só a metade do
    escrito. A tecla voltar tira o teclado, depois a edição e, fora dela, volta a página (voltas_da_pagina).
    O dedo segurado num link da página abre o menu do Chrome, com o endereço no alto e o "Copiar endereço do link", que
    o põe na área de transferência (enderecos: o endereço de cada link pelo texto; sem_a_copia: o menu sem a cópia). O
    endereço aberto pelo Android (am start) abre a página do link numa guia nova (em duas telas: a 2ª depois de rolar),
    ou o app do Telegram (o endereço curto, com app_do_telegram), e a tecla voltar fecha a guia (o Chrome sai da frente)
    ou sai do app (links_abertos: os endereços abertos; toques_longos: onde o dedo foi segurado). carregando: em
    quantas leituras da tela a página do link mostra só a tela de carregamento do site. avisos_no_link: a página do
    link abre tampada pela propaganda do app e pelo aviso de cookies ("cookies") ou por um Aceitar sem cookie
    ("termos"); o Fechar e o Aceitar tirados ficam em avisos_fechados. mapa_no_link: a página do link é um mapa
    mental maior que a tela (P306 1), com a Vista do mapa e o zoom no pé; "lista": o menu da Vista do mapa tem a
    vista de esboço, com os tópicos em texto (em duas telas); "sem lista": o menu só tem o organograma; "direta": o
    toque na Vista do mapa já mostra os tópicos em texto, sem menu; "sem número": sem a lista e sem o número do
    zoom na tela. Os toques
    no menos do zoom ficam em zooms (o zoom depois de cada um) e os arrastos do mapa em arrastos_do_mapa. link_sem_nos:
    a página do link não dá nenhum nó à leitura da tela (o WebView vazio), e só a foto mostra o texto dela. O documento
    do Google (docs.google.com/document/) abre tampado pela propaganda do app dele e desenha o texto, sem nenhum nó à
    leitura da tela, em telas_do_documento telas (os arrastos nele em rolagens_do_documento).
    """

    def __init__(self, aulas, aberta=0, no_alto=False, play_toca=True, na_frente=CHROME, abre_o_chrome=True,
                 autoplay=False, escreve=True, completa="", rotulo_no_texto=False, nova_guia=False,
                 barra_escondida=False, rolagem_funciona=True, sessao_vencida=False, inicio_na_guia_nova=False,
                 outro_site=False, baixa=True, aviso=2, atraso_do_proximo=0, baixar_sai=False,
                 texto_na_videoaula=False, slides=4, carrossel_volta=False, em_branco=0, branco_ate_voltar=False,
                 edicao_lenta=0, abre_a_edicao=True, edicao_aberta=None, escrita_lenta=0, enderecos=None,
                 sem_a_copia=False, app_do_telegram=False, carregando=0, avisos_no_link=None, mapa_no_link=None,
                 link_sem_nos=False, telas_do_documento=3, pergunta_do_pdf=False, sempre_abrir=False,
                 abre_o_pdf=True, caixa_teimosa=False, link_baixa=False, folha_no_link=False, baixar_de_novo=False,
                 propaganda_na_foto=None, link_baixa_vazio=False, marca_na_busca=False, sem_webview_no_link=0,
                 janela_se_mexe=0, arquivo_atrasado=0, baixar_nao_baixa=False, transferencias_no_baixar=False,
                 **opcoes):
        super().__init__(**opcoes)
        # A propaganda do app que só a foto mostra (propaganda_na_foto, 12/12/2026: a do site de mapas mentais da aula
        # 325 do curso 7), por cima da página do link: nenhum nó dela na leitura da tela; "continuar": o toque no
        # Continuar dela (CONTINUAR_DA_PROPAGANDA) a fecha; "sem continuar": só o Baixar do app. Com ela aberta,
        # qualquer outro toque cai nela e fica em toques_fora.
        self.propaganda_na_foto, self.propaganda_aberta = propaganda_na_foto, False
        # O link que só baixa um arquivo (link_baixa, 09/12/2026): o Chrome baixa e mostra a lista de Transferências
        # (transferencias), uma tela dele, sem a página (o WebView); a tecla voltar devolve a aula. A janela do login com
        # o Google por cima da página do link (folha_no_link, 08/12/2026), que só sai pela tecla voltar e segura a
        # rolagem enquanto está aberta. A "Baixar o arquivo novamente?" (baixar_de_novo, 08/12/2026) por cima da aula,
        # no lugar da guia do link: o Baixar baixa, o Cancelar e a tecla voltar fecham sem baixar (botoes_de_novo: os
        # botões tocados).
        self.link_baixa, self.transferencias = link_baixa, False
        # O link que o robô tomou por um download sem que nada chegasse (link_baixa_vazio, 16/12/2026): um arquivo
        # oculto de 0 KB na pasta Download, que nunca termina, e o Chrome sem a página na frente.
        self.link_baixa_vazio = link_baixa_vazio
        # O find da pasta Download que dá a própria marca como mais nova que ela mesma (marca_na_busca, como no celular
        # em 18/12/2026: o arquivo oculto, vazio e sem extensão), e a página do link que ainda carrega, sem o WebView,
        # nas primeiras sem_webview_no_link leituras (a página de login da aula 55 do curso 2, só com a barra).
        self.marca_na_busca, self.sem_webview_no_link, self.leituras_sem_webview = marca_na_busca, sem_webview_no_link, 0
        self.folha_no_link, self.folha_aberta = folha_no_link, False
        self.baixar_de_novo, self.pergunta_de_novo, self.botoes_de_novo = baixar_de_novo, False, []
        # Como no celular em 18/12/2026: a janela que ainda se mexe nas primeiras janela_se_mexe leituras (o Baixar
        # mais embaixo a cada uma, e o toque fora dele fica em toques_fora_da_janela, sem efeito); o Baixar que traz a
        # lista de Transferências para a frente (transferencias_no_baixar); o arquivo que só aparece na pasta depois de
        # arquivo_atrasado buscas (o find); e o Baixar que fecha a janela sem baixar nada (baixar_nao_baixa). O
        # arquivo_atrasado vale também para o link que só baixa (link_baixa).
        self.janela_se_mexe, self.offsets_da_janela, self.toques_fora_da_janela = janela_se_mexe, [], []
        self.arquivo_atrasado, self.arquivo_por_chegar, self.buscas_ate_chegar = arquivo_atrasado, None, 0
        self.baixar_nao_baixa, self.transferencias_no_baixar = baixar_nao_baixa, transferencias_no_baixar
        # A janela "Abrir PDF?" do Chrome (30/11/2026) depois do Baixar do documento, por cima da página, com a caixa do
        # "Sempre abrir PDFs baixados" (caixa_marcada; caixa_teimosa: o toque nela não marca), o Cancelar e o Continuar
        # (P346 2). Os toques com ela aberta ficam em toques_no_pdf, e o nome de cada botão tocado em botoes_do_pdf. O
        # Continuar abre o documento numa guia nova (guia_do_pdf; abre_o_pdf=False: não abre nada) e, com a caixa
        # marcada, guarda o sempre_abrir: os documentos seguintes abrem sozinhos, sem a janela. pdfs_abertos: para cada
        # documento aberto, se o arquivo ainda estava no celular. A tecla voltar fecha a janela e a guia do documento.
        self.pergunta_do_pdf, self.abrir_pdf, self.toques_no_pdf = pergunta_do_pdf, False, []
        self.sempre_abrir, self.abre_o_pdf, self.caixa_teimosa = sempre_abrir, abre_o_pdf, caixa_teimosa
        self.caixa_marcada, self.guia_do_pdf, self.botoes_do_pdf, self.pdfs_abertos = False, False, [], []
        self.telas_do_documento, self.no_documento, self.rolagens_do_documento = telas_do_documento, False, []
        self.enderecos = dict(ENDERECOS_DOS_LINKS if enderecos is None else enderecos)
        self.sem_a_copia, self.app_do_telegram = sem_a_copia, app_do_telegram
        self.carregando, self.leituras_carregando, self.link_sem_nos = carregando, 0, link_sem_nos
        self.avisos_no_link, self.avisos_abertos, self.avisos_fechados = avisos_no_link, set(), []
        self.mapa_no_link, self.menu_do_mapa, self.vista_em_lista = mapa_no_link, False, False
        self.zoom, self.zooms, self.arrastos_do_mapa = 100, [], []
        self.menu_do_link, self.copiado, self.pagina_do_link, self.tela_do_link = None, "", None, 0
        self.links_abertos, self.toques_longos, self.toques_fora = [], [], []
        self.tempos_dos_toques_longos = []
        self.edicao_lenta, self.abre_a_edicao, self.escrita_lenta = edicao_lenta, abre_a_edicao, escrita_lenta
        self.abrindo, self.faltam_letras, self.na_pagina, self.voltas_da_pagina = 0, 0, [], 0
        # A guia em branco depois do Enter (24/11/2026): em_branco leituras da tela sem nada da página, ou, com
        # branco_ate_voltar, até o Chrome sair da frente e voltar.
        self.em_branco, self.branco_ate_voltar, self.brancos, self.preso = em_branco, branco_ate_voltar, 0, False
        # A página fora das aulas em que o Enter caiu: "login" (a sessão vencida), "inicio" (a página inicial do
        # curso, pela guia nova) ou "outro" (outro site); None na aula aberta.
        self.logado, self.inicio_na_guia_nova, self.outro_site = not sessao_vencida, inicio_na_guia_nova, outro_site
        self.pagina, self.logins = None, []
        self.nova_guia, self.barra_escondida, self.rolagem_funciona = nova_guia, barra_escondida, rolagem_funciona
        self.rolagens = []
        self.aulas, self.aberta, self.no_alto, self.play_toca = aulas, aberta, no_alto, play_toca
        self.endereco_na_barra = aulas[aberta][2]
        self.escrito, self.barra_em_foco, self.toques = edicao_aberta, edicao_aberta is not None, []
        self.teclado = self.barra_em_foco
        self.na_frente, self.abre_o_chrome, self.abertos = na_frente, abre_o_chrome, []
        self.fechados = []
        self.autoplay, self.escreve, self.completa, self.rotulo_no_texto = autoplay, escreve, completa, rotulo_no_texto
        self.aberturas, self.gravando, self.teclas = [], False, []
        self.baixa, self.aviso_do_download, self.aviso = baixa, aviso, 0
        # O que o documento baixado tem (o PDF que vem ao servidor pelo pull).
        self.conteudo_do_pdf = b"%PDF-1.4 lista do dia"
        self.baixados, self.marcado, self.ver_mais_aberto, self.rolada, self.puxados = [], False, False, 0, []
        # O Próximo que só aparece depois de algumas leituras da página nova (ela ainda carrega) e o Baixar que abre o
        # documento no lugar da página da aula.
        self.atraso_do_proximo, self.sem_o_proximo, self.baixar_sai = atraso_do_proximo, 0, baixar_sai
        self.texto_na_videoaula, self.volumes_das_telas = texto_na_videoaula, []
        self.slides, self.carrossel_volta, self.slide = slides, carrossel_volta, 0

    def _tipo(self, numero):
        return self.aulas[numero][3] if len(self.aulas[numero]) > 3 else "vídeo"

    def _com_video(self, numero):
        return self._tipo(numero) == "vídeo"

    def _tocando(self):
        return "state=3," in self.midia or "PLAYING(3)" in self.midia

    def _player(self):
        if not self._com_video(self.aberta):
            return []
        # O lugar do player inteiro, que o site mostra com ele, tocando ou não (os testes de 25/11/2026).
        nos = ['<node class="android.view.View" resource-id="video-player-container" clickable="false" text="" '
               'content-desc="" bounds="[0,487][1080,1096]" />',
               '<node class="android.widget.SeekBar" resource-id="plyr-seek-1" clickable="true" text="" '
               'content-desc="" bounds="[380,1015][417,1067]" />']
        if self._tocando():
            return nos
        rotulo = 'text="Tocar vídeo" content-desc=""' if self.rotulo_no_texto else 'text="" content-desc="Tocar vídeo"'
        return nos + [f'<node class="android.widget.ToggleButton" resource-id="" clickable="true" {rotulo} '
                      f'bounds="{caixa}" />' for caixa in ("[191,996][280,1083]", "[475,729][603,857]")]

    def _sem_video(self):
        """O leitor de PDF, o texto e o link da aula sem vídeo (como no site, 23/11/2026)."""
        nos = []
        if self._tipo(self.aberta) == "slides":
            # O carrossel da 3ª aula do curso 5 (23/11/2026, 12:53): o Anterior e o Próximo dele, a imagem da aula
            # (e a seguinte, quase fora da tela) e as miniaturas.
            return ['<node class="android.widget.Button" resource-id="" clickable="true" text="Anterior" '
                    'content-desc="" bounds="[157,763][220,826]" />',
                    '<node class="android.widget.Button" resource-id="" clickable="true" text="Próximo" '
                    'content-desc="" bounds="[858,763][921,826]" />',
                    '<node class="android.widget.Image" resource-id="" clickable="false" text="" '
                    'content-desc="Imagem da aula" bounds="[141,540][937,991]" />',
                    '<node class="android.widget.Image" resource-id="" clickable="false" text="" '
                    'content-desc="Imagem da aula" bounds="[968,540][1080,991]" />',
                    '<node class="android.widget.Button" resource-id="" clickable="true" text="imagem do carrossel" '
                    'content-desc="" bounds="[141,1015][346,1133]" />',
                    '<node class="android.widget.TextView" resource-id="" text="Instruções da aula" content-desc="" '
                    'bounds="[42,1285][1021,1335]" />'], "[60,1555][336,1747]"
        if self._tipo(self.aberta) == "documento":
            nos += ['<node class="android.widget.TextView" resource-id="p8R_mc0" text="Lista de produtos do dia" '
                    'content-desc="" bounds="[86,820][900,876]" />',
                    '<node class="android.widget.Button" resource-id="" clickable="true" text="" '
                    'content-desc="Diminuir zoom" bounds="[252,1437][322,1508]" />',
                    '<node class="android.widget.Button" resource-id="" clickable="true" text="" content-desc="Baixar" '
                    'bounds="[595,1437][669,1508]" />',
                    '<node class="android.widget.Button" resource-id="" clickable="true" text="" '
                    'content-desc="Imprimir" bounds="[669,1437][740,1508]" />',
                    '<node class="android.widget.TextView" resource-id="" text="Sobre a lista" content-desc="" '
                    'bounds="[42,1653][1021,1702]" />',
                    '<node class="android.view.View" resource-id="" clickable="false" text="Veja o material abaixo:" '
                    'content-desc="" bounds="[42,1870][924,1915]" />',
                    '<node class="android.view.View" resource-id="" clickable="true" text="" '
                    'content-desc="Clique aqui e entre no grupo" bounds="[42,1920][787,1965]">'
                    '<node class="android.view.View" resource-id="" clickable="false" '
                    'text="Clique aqui e entre no grupo" content-desc="" bounds="[42,1920][787,1965]" /></node>']
            if self.ver_mais_aberto:
                nos.append('<node class="android.widget.TextView" resource-id="" text="Use a lista para escolher." '
                           'content-desc="" bounds="[42,1970][1000,2030]" />')
            else:
                nos.append('<node class="android.widget.Button" resource-id="" clickable="true" text="Ver mais" '
                           'content-desc="" bounds="[42,1968][189,2054]" />')
            return nos, "[60,2109][336,2301]"
        if self.rolada == 0:
            return ['<node class="android.widget.TextView" resource-id="" text="Parte um da aula" content-desc="" '
                    'bounds="[42,600][1021,700]" />',
                    '<node class="android.widget.TextView" resource-id="" text="Parte dois da aula" content-desc="" '
                    'bounds="[42,2200][1021,2300]" />'], "[60,2600][336,2790]"
        return ['<node class="android.widget.TextView" resource-id="" text="Parte dois da aula" content-desc="" '
                'bounds="[42,500][1021,600]" />',
                '<node class="android.widget.TextView" resource-id="" text="Parte três da aula" content-desc="" '
                'bounds="[42,700][1021,800]" />'], "[60,1200][336,1390]"

    def app_current(self):
        return {"package": self.na_frente, "activity": ""}

    @property
    def clipboard(self):
        return self.copiado

    def set_clipboard(self, texto):
        self.copiado = texto

    def _links_da_pagina(self):
        """Os links da página aberta, [(texto, caixa)], como _sem_video e o texto da videoaula os desenham."""
        if self._tipo(self.aberta) == "documento":
            return [("Clique aqui e entre no grupo", (42, 1920, 787, 1965))]
        if self._com_video(self.aberta) and self.texto_na_videoaula:
            return [("Planilha de apoio", (42, 1300, 787, 1345))]
        return []

    def long_click(self, x, y, duracao=0.5):
        self.toques_longos.append((x, y))
        self.tempos_dos_toques_longos.append(duracao)
        for texto, (x1, y1, x2, y2) in self._links_da_pagina():
            if x1 <= x <= x2 and y1 <= y <= y2 and not self.pagina_do_link:
                self.menu_do_link = texto

    def _tela_do_menu(self):
        endereco = self.enderecos.get(self.menu_do_link, "").replace("&", "&amp;")
        nos = ['<node class="android.widget.TextView" resource-id="com.android.chrome:id/context_menu_url" '
               f'clickable="false" text="{endereco}" content-desc="" bounds="[60,700][1020,760]" />',
               '<node class="android.widget.TextView" resource-id="com.android.chrome:id/menu_row_text" '
               'clickable="false" text="Abrir em nova guia" content-desc="" bounds="[60,800][1020,880]" />']
        if not self.sem_a_copia:
            nos.append('<node class="android.widget.TextView" resource-id="com.android.chrome:id/menu_row_text" '
                       'clickable="false" text="Copiar endereço do link" content-desc="" '
                       'bounds="[60,900][1020,980]" />')
        nos.append('<node class="android.widget.TextView" resource-id="com.android.chrome:id/menu_row_text" '
                   'clickable="false" text="Copiar texto do link" content-desc="" bounds="[60,1000][1020,1080]" />')
        return "".join(nos)

    def _tela_da_pagina_do_link(self):
        barra = self.pagina_do_link.removeprefix("https://")
        if self.leituras_sem_webview:
            self.leituras_sem_webview -= 1
            return ('<hierarchy rotation="0">' + BARRA_DE_STATUS + '<node class="android.widget.EditText" '
                    f'resource-id="com.android.chrome:id/url_bar" clickable="true" text="{barra}" content-desc="" '
                    'bounds="[211,120][691,267]" /></hierarchy>')
        partes = (["Página do link", "Texto do começo da página"] if self.tela_do_link == 0
                  else ["Texto do fim da página", "Rodapé da página"])
        if self.leituras_carregando:
            self.leituras_carregando -= 1
            partes = ["Carregando o mapa…"]
        elif self.avisos_abertos:
            partes = []
        elif self.mapa_no_link == "direta" and self.vista_em_lista:
            partes = ([f"Tópico {n} do mapa" for n in range(1, 10)] if self.tela_do_link == 0 else ["Fim do mapa"])
        elif self.mapa_no_link and self.vista_em_lista:
            partes = (["1. Tópico um do mapa", "1.1 Ideia do tópico um", "2. Tópico dois do mapa"]
                      if self.tela_do_link == 0 else ["3. Tópico três do mapa", "Fim do mapa"])
        elif self.mapa_no_link:
            # O título do site com a palavra lista, que nunca é a opção do menu (só o que o menu traz conta).
            partes = ["Lista de presentes do site"]
        if self.link_sem_nos or self.no_documento:
            partes = []
        nos = "".join(f'<node class="android.widget.TextView" resource-id="" text="{texto}" content-desc="" '
                      f'bounds="[42,{400 + 100 * n}][1021,{480 + 100 * n}]" />' for n, texto in enumerate(partes))
        if self.mapa_no_link and not self.leituras_carregando:
            nos += self._botoes_do_mapa()
        for aviso in sorted(self.avisos_abertos):
            for classe, texto, caixa in NOS_DOS_AVISOS[aviso]:
                toque = "true" if classe == "Button" else "false"
                nos += (f'<node class="android.widget.{classe}" resource-id="" clickable="{toque}" text="{texto}" '
                        f'content-desc="" bounds="{caixa}" />')
        folha = ('<node class="android.widget.FrameLayout" resource-id="com.android.chrome:id/bottom_sheet" '
                 'clickable="false" text="" content-desc="" bounds="[0,1500][1080,2394]"><node '
                 'class="android.widget.TextView" resource-id="" clickable="false" '
                 'text="Fazer login no site com o Google" content-desc="" bounds="[60,1560][1020,1640]" /><node '
                 'class="android.widget.Button" resource-id="" clickable="true" text="Continuar como Pessoa Teste" '
                 'content-desc="" bounds="[60,2100][1020,2220]" /></node>') if self.folha_aberta else ""
        return ('<hierarchy rotation="0">' + BARRA_DE_STATUS + '<node class="android.widget.EditText" '
                f'resource-id="com.android.chrome:id/url_bar" clickable="true" text="{barra}" content-desc="" '
                'bounds="[211,120][691,267]" /><node class="android.webkit.WebView" resource-id="" text="" '
                f'content-desc="" bounds="[0,267][1080,2394]">{nos}</node>{folha}</hierarchy>')

    # Os botões do mapa mental (P306 1): a Vista do mapa, o menos do zoom, o zoom e o mais, no pé da página; com o
    # menu aberto, as opções dele, depois dos botões.
    BOTOES_DO_MAPA = {"Vista do mapa": "[80,2240][300,2300]", "Diminuir zoom": "[320,2240][380,2300]",
                      "Aumentar zoom": "[470,2240][530,2300]"}
    OPCOES_DO_MAPA = {"Vista do mapa": "[80,1900][500,1980]", "Vista de esboço": "[80,2000][500,2080]",
                      "Organograma": "[80,2100][500,2180]"}

    def _botoes_do_mapa(self):
        nos = "".join(f'<node class="android.widget.Button" resource-id="" clickable="true" text="{texto}" '
                      f'content-desc="" bounds="{caixa}" />' for texto, caixa in self.BOTOES_DO_MAPA.items())
        if self.mapa_no_link != "sem número":
            nos += (f'<node class="android.widget.TextView" resource-id="" clickable="false" text="{self.zoom}%" '
                    'content-desc="" bounds="[390,2240][460,2300]" />')
        if self.menu_do_mapa:
            for texto, caixa in self.OPCOES_DO_MAPA.items():
                if texto == "Vista de esboço" and self.mapa_no_link != "lista":
                    continue
                nos += (f'<node class="android.widget.Button" resource-id="" clickable="true" text="{texto}" '
                        f'content-desc="" bounds="{caixa}" />')
        return nos

    def _tocar_no_mapa(self, x, y):
        """O toque na página do mapa mental: True com um dos botões do mapa (o resto fica em toques_fora)."""
        if (x, y) == (190, 2270) and self.mapa_no_link == "direta":
            self.vista_em_lista, self.tela_do_link = True, 0
        elif (x, y) == (190, 2270):
            self.menu_do_mapa = not self.menu_do_mapa
        elif (x, y) == (350, 2270):
            self.zoom = max(20, self.zoom - 20)
            self.zooms.append(self.zoom)
        elif self.menu_do_mapa and (x, y) == (290, 2040) and self.mapa_no_link == "lista":
            self.vista_em_lista, self.menu_do_mapa, self.tela_do_link = True, False, 0
        elif self.menu_do_mapa and (x, y) == (290, 1940):
            self.menu_do_mapa = False
        else:
            return False
        return True

    def app_stop(self, pacote):
        # O Chrome fechado (a página vazia, P333 1): a guia fica, e o endereço vai de novo.
        self.fechados.append(pacote)
        if self.na_frente == pacote:
            self.na_frente = "com.motorola.launcher3"

    def app_start(self, pacote, wait=False):
        self.abertos.append(pacote)
        if self.abre_o_chrome and pacote == CHROME and self.na_frente != CHROME:
            self.preso = False
        if self.abre_o_chrome:
            self.na_frente = pacote

    def dump_hierarchy(self):
        if self.na_frente == TELEGRAM:
            return ('<hierarchy rotation="0">' + BARRA_DE_STATUS + '<node class="android.widget.TextView" '
                    'resource-id="" clickable="false" '
                    'text="Grupo de teste" content-desc="" bounds="[100,500][980,580]" /><node '
                    'class="android.widget.TextView" resource-id="" clickable="true" text="ENTRAR NO GRUPO" '
                    'content-desc="" bounds="[100,2200][980,2300]" /></hierarchy>')
        if self.na_frente == CHROME and self.pergunta_de_novo:
            # Como a "Abrir PDF?": só a janela, sem nada da página na leitura da tela. A que ainda se mexe vem mais
            # embaixo, cada leitura menos (offsets_da_janela).
            descida = self.offsets_da_janela.pop(0) if self.offsets_da_janela else 0
            botoes = f"{1323 + descida}][", f"{1449 + descida}]"
            return ('<hierarchy rotation="0"><node class="android.widget.FrameLayout" '
                    'resource-id="com.android.chrome:id/tab_modal_dialog_container" clickable="false" text="" '
                    'content-desc="" bounds="[0,267][1080,2247]"><node class="android.widget.LinearLayout" '
                    'resource-id="com.android.chrome:id/modal_dialog_view" clickable="false" text="" '
                    'content-desc="" bounds="[27,1023][1053,1491]"><node class="android.widget.TextView" '
                    'resource-id="com.android.chrome:id/title" clickable="false" '
                    'text="Baixar o arquivo novamente?" content-desc="" bounds="[90,1070][990,1155]" /><node '
                    'class="android.widget.Button" resource-id="com.android.chrome:id/negative_button" '
                    f'clickable="true" text="Cancelar" content-desc="" bounds="[528,{botoes[0]}759,{botoes[1]}" />'
                    '<node class="android.widget.Button" resource-id="com.android.chrome:id/positive_button" '
                    f'clickable="true" text="Baixar" content-desc="" bounds="[780,{botoes[0]}1011,{botoes[1]}" />'
                    '</node></node></hierarchy>')
        if self.na_frente == CHROME and self.transferencias:
            # A lista de Transferências do Chrome: uma tela dele, sem a página (o WebView) e sem a barra.
            return ('<hierarchy rotation="0">' + BARRA_DE_STATUS + '<node class="android.widget.TextView" '
                    'resource-id="com.android.chrome:id/title" clickable="false" text="Transferências" '
                    'content-desc="" bounds="[160,140][700,230]" /><node class="android.widget.TextView" '
                    'resource-id="com.android.chrome:id/title" clickable="true" text="Checklist do dia.png" '
                    'content-desc="" bounds="[200,400][900,460]" /></hierarchy>')
        if self.na_frente == CHROME and self.pagina_do_link:
            return self._tela_da_pagina_do_link()
        if self.na_frente != CHROME:
            return ('<hierarchy rotation="0"><node class="android.widget.TextView" resource-id="" clickable="true" '
                    'text="Eu" content-desc="" bounds="[880,2250][1080,2394]" /></hierarchy>')
        if self.abrindo:
            self.abrindo -= 1
            if not self.abrindo:
                self.barra_em_foco, self.teclado, self.escrito = True, True, None
        if self.nova_guia and not self.barra_em_foco:
            return ('<hierarchy rotation="0"><node class="android.widget.EditText" '
                    'resource-id="com.android.chrome:id/search_box_text" clickable="true" text="" content-desc="" '
                    'bounds="[100,540][840,626]" /></hierarchy>')
        if self.abrir_pdf:
            # O modal da guia, como no Motorola em 30/11/2026: só a janela, sem nada da página na leitura da tela.
            return ('<hierarchy rotation="0"><node class="android.widget.FrameLayout" '
                    'resource-id="com.android.chrome:id/tab_modal_dialog_container" clickable="false" text="" '
                    'content-desc="" bounds="[0,267][1080,2247]"><node class="android.widget.LinearLayout" '
                    'resource-id="com.android.chrome:id/modal_dialog_view" clickable="false" text="" '
                    'content-desc="" bounds="[27,1023][1053,1491]"><node class="android.widget.TextView" '
                    'resource-id="com.android.chrome:id/title" clickable="false" text="Abrir PDF?" content-desc="" '
                    'bounds="[90,1070][990,1155]" /><node class="android.widget.CheckBox" '
                    'resource-id="com.android.chrome:id/modal_dialog_checkbox" clickable="true" '
                    f'checkable="true" checked="{str(self.caixa_marcada).lower()}" '
                    'text="Sempre abrir PDFs baixados" content-desc="" bounds="[90,1197][990,1281]" /><node '
                    'class="android.widget.Button" resource-id="com.android.chrome:id/negative_button" '
                    'clickable="true" text="Cancelar" content-desc="" bounds="[528,1323][759,1449]" /><node '
                    'class="android.widget.Button" resource-id="com.android.chrome:id/positive_button" '
                    'clickable="true" text="Continuar" content-desc="" bounds="[780,1323][1011,1449]" /></node>'
                    '</node></hierarchy>')
        if self.guia_do_pdf:
            # O documento aberto pelo Chrome numa guia nova: a barra com o endereço do arquivo e o leitor de PDF.
            return ('<hierarchy rotation="0"><node class="android.widget.EditText" '
                    'resource-id="com.android.chrome:id/url_bar" clickable="true" '
                    'text="content://media/external/downloads/1000000042" content-desc="" '
                    'bounds="[211,120][691,267]" />'
                    '<node class="android.widget.FrameLayout" resource-id="" clickable="false" text="" '
                    'content-desc="Lista do dia.pdf" bounds="[0,267][1080,2394]" /></hierarchy>')
        if self.pagina and not self.barra_em_foco:
            endereco, resto = PAGINAS_FORA_DAS_AULAS[self.pagina]
            return ('<hierarchy rotation="0"><node class="android.widget.EditText" '
                    'resource-id="com.android.chrome:id/url_bar" clickable="true" '
                    f'text="{endereco}" content-desc="" bounds="[211,120][691,267]" />{resto}</hierarchy>')
        barra = self.endereco_na_barra.removeprefix("https://")
        if (self.brancos or self.preso) and not self.barra_em_foco:
            # A guia sem nada da página: só a barra com o endereço e o quadro do Chrome, sem a página (o WebView).
            self.brancos = max(0, self.brancos - 1)
            return ('<hierarchy rotation="0"><node class="android.widget.EditText" '
                    f'resource-id="com.android.chrome:id/url_bar" clickable="true" text="{barra}" content-desc="" '
                    'bounds="[211,120][691,267]" /><node class="android.widget.FrameLayout" resource-id="" '
                    'clickable="false" text="" content-desc="Guia" bounds="[0,267][1080,2394]" /></hierarchy>')
        if self.barra_em_foco and self.escrito is not None:
            barra = self.escrito
            if self.faltam_letras:
                self.faltam_letras -= 1
                barra = self.escrito[:len(self.escrito) // 2]
        foco = "true" if self.barra_em_foco else "false"
        fora = [] if self.barra_escondida and not self.barra_em_foco else [
            '<node class="android.widget.EditText" resource-id="com.android.chrome:id/url_bar" clickable="true" '
            f'focused="{foco}" text="{barra}" content-desc="" bounds="[211,120][691,267]" />']
        nos = self._player() if self.no_alto else []
        abas = "[60,1466][336,1658]"
        if not self._com_video(self.aberta):
            nos, abas = self._sem_video()
        if self.no_alto and not self.rolada:
            # O andamento do curso, a primeira coisa da página, só com ela no alto (como no site, 03/12/2026).
            nos.insert(0, ANDAMENTO_NO_ALTO.format(total=len(self.aulas)))
        if self._com_video(self.aberta) and self.texto_na_videoaula:
            nos += ['<node class="android.widget.TextView" resource-id="" text="Tarefa da aula" content-desc="" '
                    'bounds="[42,1200][1021,1260]" />',
                    '<node class="android.view.View" resource-id="" clickable="true" text="" '
                    'content-desc="Planilha de apoio" bounds="[42,1300][787,1345]">'
                    '<node class="android.view.View" resource-id="" clickable="false" text="Planilha de apoio" '
                    'content-desc="" bounds="[42,1300][787,1345]" /></node>']
        nos.append('<node class="android.view.View" resource-id="radix-_r_m_-trigger-modules" clickable="true" '
                   f'text="Módulos" content-desc="" bounds="{abas}" />')
        if self.sem_o_proximo:
            self.sem_o_proximo -= 1
        elif self.aberta + 1 < len(self.aulas):
            nome = self.aulas[self.aberta + 1][0]
            nos.append('<node class="android.widget.Button" resource-id="" clickable="true" content-desc="" '
                       f'text="Próximo: {nome} Próxima aula:" bounds="[0,2175][1080,2394]" />')
        if self.aviso:
            self.aviso -= 1
            fora.append('<node class="android.widget.TextView" resource-id="com.android.chrome:id/message_title" '
                        'clickable="false" text="Download concluído" content-desc="" bounds="[0,2200][1080,2300]" />')
        pagina = ('<node class="android.webkit.WebView" resource-id="" text="" content-desc="" '
                  'bounds="[0,267][1080,2394]">' + "".join(nos) + "</node>")
        menu = self._tela_do_menu() if self.menu_do_link else ""
        return '<hierarchy rotation="0">' + "".join(fora[:1]) + pagina + "".join(fora[1:]) + menu + "</hierarchy>"

    def screenshot(self):
        from PIL import Image, ImageDraw
        self.volumes_das_telas.append(self.volume)
        imagem = Image.new("RGB", (1080, 2400), (30, 30, 30))
        if self._tipo(self.aberta) == "slides":
            desenho = ImageDraw.Draw(imagem)
            desenho.rectangle((141, 540, 937, 991), fill=(250 - 40 * self.slide, 240, 200))
            desenho.rectangle((200 + 80 * self.slide, 600, 300 + 80 * self.slide, 700), fill=(200, 80, 40))
        return imagem

    def swipe(self, x1, y1, x2, y2, duracao=None):
        self.rolagens.append((x1, y1, x2, y2))
        if self.pagina_do_link and self.mapa_no_link and not self.vista_em_lista:
            self.arrastos_do_mapa.append((x1, y1, x2, y2))
            return
        if self.pagina_do_link and self.no_documento:
            self.rolagens_do_documento.append((x1, y1, x2, y2))
            if y1 > y2:
                self.tela_do_link = min(self.tela_do_link + 1, self.telas_do_documento - 1)
            return
        if self.pagina_do_link and self.folha_aberta:
            return
        if self.pagina_do_link:
            self.tela_do_link = 1 if y1 > y2 else self.tela_do_link
            return
        if y2 > y1 and not self.barra_escondida and not self.rolada and not self.pagina and not self.nova_guia:
            # No alto da página, o arrasto para baixo é o "puxar para atualizar" do Chrome: a página recarrega o
            # endereço da barra, que o Próximo não muda (a aula aberta pela barra volta).
            self._abrir(next(n for n, aula in enumerate(self.aulas) if aula[2] == self.endereco_na_barra))
        if y2 > y1 and self.rolagem_funciona:
            self.barra_escondida = False
        if y1 > y2 and self._tipo(self.aberta) == "texto longo":
            self.rolada = 1

    def _abrir(self, numero):
        self.aberta, self.no_alto, self.ver_mais_aberto, self.rolada, self.slide = numero, True, False, 0, 0
        self.sem_o_proximo = self.atraso_do_proximo
        self.midia = _sessao_do_chrome(3, 0) if self.autoplay and self._com_video(numero) else SEM_SESSOES

    def _abrir_o_pdf(self):
        if self.abre_o_pdf:
            self.guia_do_pdf = True
            self.pdfs_abertos.append(any(caminho.endswith(".pdf") for caminho, _ in self.baixados))

    def _tocar_na_barra(self):
        if self.barra_em_foco or not self.abre_a_edicao:
            return
        if self.edicao_lenta:
            self.abrindo = self.edicao_lenta
            return
        self.barra_em_foco, self.teclado, self.escrito = True, True, None

    def click(self, x, y):
        self.toques.append((x, y))
        if self.pergunta_de_novo:
            if self.offsets_da_janela:
                # A janela ainda se mexe: o toque não pega em nada.
                self.toques_fora_da_janela.append((x, y))
                return
            if 780 <= x <= 1011 and 1323 <= y <= 1449:
                self.botoes_de_novo.append("baixar")
                self.transferencias = self.transferencias or self.transferencias_no_baixar
                if self.arquivo_atrasado:
                    self.arquivo_por_chegar = ("/sdcard/Download/Checklist do dia.png", 4096)
                    self.buscas_ate_chegar = self.arquivo_atrasado
                elif not self.baixar_nao_baixa:
                    self.baixados.append(("/sdcard/Download/Checklist do dia.png", 4096))
            elif 528 <= x <= 759 and 1323 <= y <= 1449:
                self.botoes_de_novo.append("cancelar")
            else:
                return
            self.pergunta_de_novo = False
            return
        if self.abrir_pdf:
            self.toques_no_pdf.append((x, y))
            if 90 <= x <= 990 and 1197 <= y <= 1281:
                self.botoes_do_pdf.append("sempre")
                if not self.caixa_teimosa:
                    self.caixa_marcada = not self.caixa_marcada
            elif 780 <= x <= 1011 and 1323 <= y <= 1449:
                self.botoes_do_pdf.append("continuar")
                self.abrir_pdf, self.sempre_abrir = False, self.sempre_abrir or self.caixa_marcada
                self._abrir_o_pdf()
            elif 528 <= x <= 759 and 1323 <= y <= 1449:
                self.botoes_do_pdf.append("cancelar")
                self.abrir_pdf = False
            return
        if self.guia_do_pdf:
            self.toques_no_pdf.append((x, y))
            return
        if self.menu_do_link:
            if (x, y) == (540, 940) and not self.sem_a_copia:
                self.copiado = self.enderecos.get(self.menu_do_link, "")
            self.menu_do_link = None
            return
        if self.pagina_do_link and self.propaganda_aberta:
            if (x, y) == CONTINUAR_DA_PROPAGANDA and self.propaganda_na_foto == "continuar":
                self.propaganda_aberta = False
            else:
                self.toques_fora.append((x, y))
            return
        if self.pagina_do_link and self.avisos_abertos:
            for aviso, (rotulo, (x1, y1, x2, y2)) in FECHAR_OS_AVISOS.items():
                if aviso in self.avisos_abertos and x1 <= x <= x2 and y1 <= y <= y2:
                    self.avisos_abertos.discard(aviso)
                    self.avisos_fechados.append(rotulo)
                    return
        if self.pagina_do_link and self.mapa_no_link and not self.avisos_abertos and self._tocar_no_mapa(x, y):
            return
        if self.na_frente == TELEGRAM or self.pagina_do_link:
            # Nas páginas dos links, só o Fechar e o Aceitar dos avisos que a tampam (P305 1) e os botões do mapa
            # mental (P306 1); nada no app que elas abrem: o outro toque fica em toques_fora, e o teste vê.
            self.toques_fora.append((x, y))
            return
        if self.nova_guia and 100 <= x <= 840 and 540 <= y <= 626 and not self.barra_em_foco:
            self._tocar_na_barra()
        elif 211 <= x <= 691 and 120 <= y <= 267 and (not self.barra_escondida or self.barra_em_foco):
            self._tocar_na_barra()
        elif (x, y) == (539, 793) and self.no_alto and self.play_toca and self._com_video(self.aberta):
            self.midia = _sessao_do_chrome(3, 1)
        elif (x, y) == (632, 1472) and self._tipo(self.aberta) == "documento" and self.baixa:
            self.baixados.append(("/sdcard/Download/Lista do dia.pdf", 2048))
            self.aviso = self.aviso_do_download
            if self.sempre_abrir:
                self._abrir_o_pdf()
            else:
                self.abrir_pdf = self.pergunta_do_pdf
            if self.baixar_sai:
                self.pagina = "documento"
        elif (x, y) == (115, 2011) and self._tipo(self.aberta) == "documento":
            self.ver_mais_aberto = True
        elif (x, y) == (889, 794) and self._tipo(self.aberta) == "slides":
            if self.slide + 1 < self.slides:
                self.slide += 1
            elif self.carrossel_volta:
                self.slide = 0
        elif y >= 2175 and self.aberta + 1 < len(self.aulas):
            self.aberturas.append((self.volume, self.gravando))
            self._abrir(self.aberta + 1)

    def press(self, tecla):
        self.teclas.append(tecla)
        if tecla == "back" and self.pergunta_de_novo:
            self.pergunta_de_novo = False
            return
        if tecla == "back" and self.transferencias and self.na_frente == CHROME:
            self.transferencias = False
            return
        if tecla == "back" and self.folha_aberta and self.pagina_do_link and self.na_frente == CHROME:
            self.folha_aberta = False
            return
        if tecla == "back" and self.abrir_pdf:
            self.abrir_pdf = False
            return
        if tecla == "back" and self.guia_do_pdf and self.na_frente == CHROME:
            self.guia_do_pdf = False
            return
        if tecla == "back" and self.pagina == "documento":
            self.pagina = None
            return
        if tecla == "back" and self.menu_do_link:
            self.menu_do_link = None
            return
        if tecla == "back" and self.na_frente == TELEGRAM:
            self.na_frente = CHROME
            return
        if tecla == "back" and self.pagina_do_link and self.na_frente == CHROME:
            # A guia aberta pelo Android fecha, e o Chrome sai da frente (volta a quem o abriu).
            self.pagina_do_link, self.tela_do_link, self.na_frente = None, 0, "com.android.launcher"
            return
        if tecla == "back" and self.barra_em_foco and self.teclado:
            self.teclado = False
        elif tecla == "back" and self.barra_em_foco:
            self.barra_em_foco = False
        elif tecla == "back":
            self.voltas_da_pagina += 1
        if tecla == "home":
            self.na_frente, self.barra_em_foco, self.teclado = "com.android.launcher", False, False

    def pull(self, remoto, local):
        self.puxados.append(remoto)
        with open(local, "wb") as arquivo:
            arquivo.write(self.conteudo_do_pdf)

    def shell(self, partes):
        import types
        if partes[:2] == ["am", "start"] and "android.intent.action.VIEW" in partes:
            endereco = partes[partes.index("-d") + 1]
            self.links_abertos.append(endereco)
            if self.baixar_de_novo:
                self.na_frente, self.pergunta_de_novo = CHROME, True
                self.offsets_da_janela = [100 * vez for vez in range(self.janela_se_mexe, 0, -1)]
            elif self.link_baixa:
                self.na_frente, self.transferencias = CHROME, True
                if self.arquivo_atrasado:
                    self.arquivo_por_chegar = ("/sdcard/Download/Checklist do dia.png", 4096)
                    self.buscas_ate_chegar = self.arquivo_atrasado
                else:
                    self.baixados.append(("/sdcard/Download/Checklist do dia.png", 4096))
            elif self.link_baixa_vazio:
                self.na_frente, self.transferencias = CHROME, True
                self.baixados.append(("/sdcard/Download/.pending-1700-pagina.bin", 0))
            elif self.app_do_telegram and "curto.exemplo.com/" in endereco:
                self.na_frente = TELEGRAM
            else:
                self.folha_aberta = self.folha_no_link
                self.na_frente, self.pagina_do_link, self.tela_do_link = CHROME, endereco, 0
                self.leituras_carregando, self.leituras_sem_webview = self.carregando, self.sem_webview_no_link
                self.propaganda_aberta = bool(self.propaganda_na_foto)
                self.avisos_abertos = set(AVISOS_DO_LINK.get(self.avisos_no_link, ()))
                self.no_documento = "docs.google.com/document/" in endereco
                if self.no_documento:
                    self.avisos_abertos = {"documentos"}
                self.menu_do_mapa, self.vista_em_lista, self.zoom = False, False, 100
            return types.SimpleNamespace(output="", exit_code=0)
        if partes[:2] == ["input", "text"] and not self.barra_em_foco:
            self.na_pagina.append(partes[2])
        elif partes[:2] == ["input", "text"] and self.escreve:
            self.escrito = (self.escrito or "") + partes[2] + self.completa
            self.faltam_letras = self.escrita_lenta
        if partes == ["input", "keyevent", "KEYCODE_FORWARD_DEL"]:
            if self.barra_em_foco and self.completa and (self.escrito or "").endswith(self.completa):
                self.escrito = self.escrito[:-len(self.completa)]
        if partes == ["input", "keyevent", "KEYCODE_ENTER"] and self.barra_em_foco:
            self.aberturas.append((self.volume, self.gravando))
            alvo = next((n for n, aula in enumerate(self.aulas) if aula[2] == self.escrito), None)
            if alvo is not None and self.outro_site:
                self.pagina = "outro"
            elif alvo is not None and not self.logado:
                self.pagina = "login"
            elif alvo is not None and self.nova_guia and self.inicio_na_guia_nova:
                self.pagina, self.nova_guia = "inicio", False
            elif alvo is not None:
                self.nova_guia, self.pagina, self.endereco_na_barra = False, None, self.aulas[alvo][2]
                self._abrir(alvo)
                self.brancos, self.preso = self.em_branco, self.branco_ate_voltar
            self.barra_em_foco = False
        if partes[:1] == ["touch"]:
            self.marcado = True
        if partes[:2] == ["find", cursos_robo.PASTA_DOS_BAIXADOS] and self.marcado:
            if self.arquivo_por_chegar:
                # O arquivo que chega tarde: aparece na pasta depois de buscas_ate_chegar buscas.
                self.buscas_ate_chegar -= 1
                if self.buscas_ate_chegar <= 0:
                    self.baixados.append(self.arquivo_por_chegar)
                    self.arquivo_por_chegar = None
            marca = [(cursos_robo.MARCA_DO_CURSO, 0)] if self.marca_na_busca else []
            saida = "".join(f"1700000100 {tamanho} {caminho}\n" for caminho, tamanho in marca + self.baixados)
            self.comandos.append(partes)
            return types.SimpleNamespace(output=saida, exit_code=0)
        if partes[:2] == ["rm", "-f"]:
            self.baixados = [item for item in self.baixados if item[0] not in partes]
            self.marcado = self.marcado and cursos_robo.MARCA_DO_CURSO not in partes
        return super().shell(partes)


# Os endereços dos links das páginas de mentira (domínios inventados) e o app do Telegram.
ENDERECOS_DOS_LINKS = {"Clique aqui e entre no grupo": "https://curto.exemplo.com/grupoDeTeste",
                       "Planilha de apoio": "https://docs.exemplo.com/planilha-de-apoio"}
TELEGRAM = "org.telegram.messenger"


# As páginas fora das aulas: (o endereço na barra, o resto da tela).
PAGINAS_FORA_DAS_AULAS = {
    "login": ("escola.exemplo.pro/login",
              '<node class="android.widget.EditText" text="" password="false" bounds="[42,1369][1039,1492]" />'
              '<node class="android.widget.EditText" text="" password="true" bounds="[42,1542][900,1666]" />'),
    "inicio": ("escola.exemplo.pro/m/courses",
               '<node class="android.widget.Button" resource-id="" clickable="true" text="Próximo" '
               'content-desc="" bounds="[800,900][960,1040]" />'),
    "outro": ("www.busca.exemplo.com/search?q=aula", ""),
    "documento": ("escola.exemplo.pro/arquivos/lista.pdf", ""),
}


def _login_de_mentira(passa=True):
    """O entrar da noite: anota com que volume e se gravando o login foi feito e, se passa, entra no site."""
    def entrar(d, pausa):
        d.logins.append((d.volume, d.gravando))
        if passa:
            d.logado, d.pagina = True, "inicio"
        return (True, "login feito") if passa else (False, "o login não passou (a página de login continua)")
    return entrar


AULAS_DO_SITE = [("Aula um", 300, "https://escola.exemplo.pro/m/lessons/aaa111"),
                 ("Aula dois", 600, "https://escola.exemplo.pro/m/lessons/bbb222"),
                 ("Aula três", 120, "https://escola.exemplo.pro/m/lessons/ccc333")]


SEM_ESPERA = {"pausa": lambda segundos: None}
AULA_DE_DOCUMENTO = ("Dia 01", 0, "https://escola.exemplo.pro/m/lessons/doc444", "documento")
AULA_DE_SLIDES = ("Instruções", 0, "https://escola.exemplo.pro/m/lessons/sli555", "slides")


def test_a_aula_abre_pelo_endereco_na_mesma_guia_e_do_alto():
    # O link por fora abria uma guia nova a cada vez (de 8 para 11 no mapa de 22/11/2026): a aula abre pela barra de
    # endereço da guia da frente, e a página nova vem do alto, com o play na tela.
    site = SiteDoCurso(AULAS_DO_SITE, aberta=0, no_alto=False)
    aberta = cursos_robo.ir_para_o_endereco(site, AULAS_DO_SITE[2][2], **SEM_ESPERA)
    assert aberta == ("com vídeo", "") and site.aberta == 2 and site.no_alto and site.toques == [(451, 193)]
    assert site.abertos == []                                           # o Chrome já estava na frente
    # O endereço que a página não abre: o porquê depois da espera.
    assert cursos_robo.ir_para_o_endereco(site, "https://escola.exemplo.pro/m/lessons/zzz999", **SEM_ESPERA) == (
        None, "o endereço da aula não ficou na barra")


def test_o_endereco_vai_a_barra_como_num_teclado_e_o_enter_so_com_ele_la():
    # Às 03:00, 03:15 e 03:30 de 23/11/2026, o texto posto pela acessibilidade aparecia na barra, mas o Enter abria
    # outra página (a do Gemini): o endereço vai pelo adb, tecla por tecla, e o Enter só vem com ele na barra.
    endereco = AULAS_DO_SITE[1][2]
    site = SiteDoCurso(AULAS_DO_SITE)
    assert cursos_robo.ir_para_o_endereco(site, endereco, **SEM_ESPERA) == ("com vídeo", "")
    escrito = site.comandos.index(["input", "text", endereco])
    assert site.comandos.index(["input", "keyevent", "KEYCODE_ENTER"]) > escrito
    # O pedaço que o Chrome completa sozinho sai com a tecla de apagar à frente, antes do Enter.
    completado = SiteDoCurso(AULAS_DO_SITE, completa="-outra")
    assert cursos_robo.ir_para_o_endereco(completado, endereco, **SEM_ESPERA) == ("com vídeo", "")
    assert completado.aberta == 1
    # O que não chega à barra: sem o Enter, a barra sai da edição (o voltar tira o teclado e depois a edição, sem
    # voltar a página), e a página de antes fica como estava; o porquê leva o que a barra mostrava, só em números.
    surdo = SiteDoCurso(AULAS_DO_SITE, escreve=False)
    assert cursos_robo.ir_para_o_endereco(surdo, endereco, **SEM_ESPERA) == (
        None, "o endereço não ficou escrito na barra (a barra com 35 letras, igual nas primeiras 29 de 35)")
    assert ["input", "keyevent", "KEYCODE_ENTER"] not in surdo.comandos
    assert surdo.teclas == ["back", "back"] * cursos_robo.VEZES_NA_BARRA and surdo.voltas_da_pagina == 0
    assert surdo.aberta == 0 and not surdo.barra_em_foco


def test_o_endereco_so_vai_a_barra_em_edicao_e_a_escrita_lenta_e_esperada():
    # Na noite de 25/11/2026, depois da 1ª aula, o endereço não ficou escrito na barra em 5 tentativas seguidas: o
    # toque na barra pode demorar a abrir a edição, e as teclas iam à página (ao player, que tem teclas próprias). O
    # endereço só vai com a barra em edição (o foco nela), conferida depois do toque.
    endereco = AULAS_DO_SITE[1][2]
    lenta = SiteDoCurso(AULAS_DO_SITE, edicao_lenta=2)
    assert cursos_robo.ir_para_o_endereco(lenta, endereco, **SEM_ESPERA) == ("com vídeo", "")
    assert lenta.na_pagina == [] and lenta.aberta == 1
    # A barra que nunca entra em edição: nada é escrito nem voltado, e o toque é tentado de novo.
    nunca = SiteDoCurso(AULAS_DO_SITE, abre_a_edicao=False)
    assert cursos_robo.ir_para_o_endereco(nunca, endereco, **SEM_ESPERA) == (None, cursos_robo.SEM_A_EDICAO)
    assert not any(comando[:2] == ["input", "text"] for comando in nunca.comandos) and nunca.na_pagina == []
    assert nunca.teclas == [] and len(nunca.toques) == cursos_robo.VEZES_NA_BARRA and nunca.aberta == 0
    # A edição que ficou aberta, com o que já estava escrito: ela sai antes, e o toque abre uma nova, vazia.
    aberta = SiteDoCurso(AULAS_DO_SITE, edicao_aberta="escola.exemplo.pro/m/les")
    assert cursos_robo.ir_para_o_endereco(aberta, endereco, **SEM_ESPERA) == ("com vídeo", "")
    assert aberta.teclas == ["back", "back"] and aberta.voltas_da_pagina == 0 and aberta.aberta == 1
    # A barra que demora a mostrar o escrito é lida de novo antes do Enter.
    devagar = SiteDoCurso(AULAS_DO_SITE, escrita_lenta=3)
    assert cursos_robo.ir_para_o_endereco(devagar, endereco, **SEM_ESPERA) == ("com vídeo", "")
    assert len(devagar.toques) == 1 and devagar.aberta == 1
    assert cursos_robo.como_ficou_a_barra("escola.exemplo.pro/m/les", endereco) == (
        "a barra com 24 letras, igual nas primeiras 24 de 35")


def test_a_aula_abre_pela_caixa_da_nova_guia_e_com_a_barra_escondida():
    # Depois de horas parado, o Chrome abre na página de Nova guia, sem a barra no alto (o teste de dia de 23/11/2026):
    # a caixa de busca dela abre a barra, e o endereço vai por ela.
    site = SiteDoCurso(AULAS_DO_SITE, nova_guia=True)
    assert cursos_robo.ir_para_o_endereco(site, AULAS_DO_SITE[1][2], **SEM_ESPERA) == ("com vídeo", "")
    assert site.toques == [(470, 583)] and site.aberta == 1
    # A página de Nova guia na frente vai ao registro (item 112 do lembrete: uma guia a mais por vez que ela aparece).
    assert consultar("SELECT resultado, detalhe, ok FROM registro_processos WHERE robo = 'curso' "
                     "AND processo = 'tela do celular'") == ("a página de Nova guia na frente", "? guia(s) abertas",
                                                              None)
    # Com a página rolada para baixo, a barra some: rolar para cima a traz de volta.
    rolada = SiteDoCurso(AULAS_DO_SITE, barra_escondida=True)
    assert cursos_robo.ir_para_o_endereco(rolada, AULAS_DO_SITE[2][2], **SEM_ESPERA) == ("com vídeo", "")
    assert rolada.rolagens == [(540, 700, 540, 1500)] and rolada.aberta == 2
    # A barra que não volta: nada é tocado, e o porquê vai ao registro.
    presa = SiteDoCurso(AULAS_DO_SITE, barra_escondida=True, rolagem_funciona=False)
    assert cursos_robo.ir_para_o_endereco(presa, AULAS_DO_SITE[2][2], **SEM_ESPERA) == (
        None, "sem a barra de endereço do Chrome")
    assert presa.toques == []


def _tela_com_guias(descricao):
    """A barra de baixo do Chrome com o botão das guias, como no Motorola (30/11/2026), com a descrição dada."""
    return ('<hierarchy rotation="0"><node class="android.widget.ImageButton" '
            'resource-id="com.android.chrome:id/tab_switcher_button" clickable="true" text="" '
            f'content-desc="{descricao}" bounds="[540,2250][810,2390]" /></hierarchy>')


def test_o_numero_de_guias_sai_do_botao_das_guias_do_chrome():
    # Item 112 do lembrete (30/11/2026): o número de guias abertas no Chrome, lido no botão das guias da barra dele.
    assert cursos_robo.guias_abertas(_tela_com_guias("5 guias abertas, toque para alternar")) == 5
    assert cursos_robo.guias_abertas(_tela_com_guias("Alternar ou fechar guias")) is None
    assert cursos_robo.guias_abertas('<hierarchy rotation="0"></hierarchy>') is None


class ChromeComGuias:
    """O celular só com a barra do Chrome: cada leitura da tela dá o número seguinte de guias (None, sem o botão)."""

    def __init__(self, *numeros):
        self.numeros = list(numeros)

    def dump_hierarchy(self):
        numero = self.numeros.pop(0)
        return _tela_com_guias(f"{numero} guias abertas") if numero else '<hierarchy rotation="0"></hierarchy>'


def test_a_guia_a_mais_no_chrome_vai_ao_registro_com_o_passo_em_que_apareceu(bm):
    # Item 112 do lembrete (30/11/2026): as guias subiram de 2 para 5 no dia, sempre na volta à aula 7 do curso 5 pela
    # lista, e as telas das aulas não mostram o passo. Cada subida vai ao registro com o passo e a aula; a tela sem o
    # botão das guias não conta, e o último número fica para a vez seguinte comparar.
    import registro_processos
    contas = cursos_robo.ContaDasGuias()
    celular = ChromeComGuias(4, 5, None, 5, 6)
    assert contas.contar(celular, cursos_robo.ENTRE_AS_AULAS_NO_CHROME, 5, 7) == 4
    assert contas.contar(celular, cursos_robo.NA_AULA_DE_ANTES, 5, 7) == 5
    assert contas.contar(celular, cursos_robo.NA_AULA_DA_VEZ, 5, 7) is None
    assert contas.contar(celular, cursos_robo.ENTRE_AS_AULAS_NO_CHROME, 5, 8) == 5
    assert cursos_robo.estado_da_noite()["guias"] == 5
    seguinte = cursos_robo.ContaDasGuias()
    assert seguinte.contar(celular, cursos_robo.ENTRE_AS_AULAS_NO_CHROME, 5, 8) == 6
    linhas = [(resultado, detalhe) for _momento, _processo, resultado, detalhe, _origem in
              registro_processos.sequencia("curso", "tela do celular", "2000-01-01 00:00:00")]
    assert linhas == [("guia a mais no Chrome", "4 para 5, ao abrir a aula de antes (curso 5, aula 7)"),
                      ("guia a mais no Chrome", "5 para 6, entre as aulas (curso 5, aula 8)")]


def test_a_guia_em_branco_espera_mais_e_o_chrome_sai_da_frente_e_volta():
    # 24/11/2026, das 04:05 às 04:25, nos cursos 4, 6 e 7: depois do Enter, a barra já com o endereço da aula e a guia
    # sem nada da página por minutos; a página só apareceu quando o Chrome saiu da frente e voltou. Em branco, a espera
    # passa dos 20 s, e o Chrome sai da frente e volta, sem nenhum toque na página.
    endereco = AULAS_DO_SITE[1][2]
    presa = SiteDoCurso(AULAS_DO_SITE, branco_ate_voltar=True)
    assert cursos_robo.ir_para_o_endereco(presa, endereco, **SEM_ESPERA) == ("com vídeo", "")
    assert presa.teclas == ["home"] and presa.abertos == [CHROME] and presa.toques == [(451, 193)]
    # A que só demora mais que os 20 s também abre, na mesma espera.
    lenta = SiteDoCurso(AULAS_DO_SITE, em_branco=15)
    assert cursos_robo.ir_para_o_endereco(lenta, endereco, **SEM_ESPERA) == ("com vídeo", "")
    # A que fica em branco: em cada vez, o Chrome sai da frente no máximo duas vezes; na página vazia, ele é fechado e
    # aberto de novo uma vez só (P333 1), o endereço vai de novo, e o porquê vai ao registro.
    branca = SiteDoCurso(AULAS_DO_SITE, em_branco=1000)
    assert cursos_robo.ir_para_o_endereco(branca, endereco, **SEM_ESPERA) == (None, cursos_robo.EM_BRANCO)
    assert branca.teclas == ["home"] * 4 and branca.toques == [(451, 193)] * 2 and branca.fechados == [CHROME]
    # A página de verdade (com o que o site mostra) nunca passa por em branco.
    assert not cursos_robo.pagina_em_branco(SiteDoCurso(AULAS_DO_SITE, no_alto=True).dump_hierarchy())


def test_a_sessao_vencida_entra_com_o_acesso_guardado_e_abre_a_aula():
    # 23/11/2026, 09:53: horas depois do último login, o endereço da aula levou à página de login do site. O robô entra
    # com o acesso guardado (pedido do Rafael de 22/11) e escreve o endereço de novo.
    um = AULAS_DO_SITE[0][2]
    site = SiteDoCurso(AULAS_DO_SITE, aberta=2, sessao_vencida=True)
    entrar = _login_de_mentira()
    assert cursos_robo.ir_para_o_endereco(site, um, entrar=entrar, **SEM_ESPERA) == (cursos_robo.COM_VIDEO, "")
    assert len(site.logins) == 1 and len(site.aberturas) == 2
    assert cursos_robo.endereco_da_aula(site.dump_hierarchy()) == um
    # O login que não passa para ali, sem insistir.
    site = SiteDoCurso(AULAS_DO_SITE, aberta=2, sessao_vencida=True)
    assert cursos_robo.ir_para_o_endereco(site, um, entrar=_login_de_mentira(passa=False), **SEM_ESPERA) == (
        None, cursos_robo.SEM_O_LOGIN)
    assert len(site.logins) == 1 and len(site.aberturas) == 1


def test_a_guia_nova_que_leva_a_pagina_inicial_abre_a_aula_na_segunda_vez():
    # Pela caixa da Nova guia (o Chrome depois de horas parado), o endereço levou à página inicial do curso; na mesma
    # guia, a 2ª vez abre a aula. Uma página de outro site não é tentada de novo.
    um = AULAS_DO_SITE[0][2]
    site = SiteDoCurso(AULAS_DO_SITE, nova_guia=True, inicio_na_guia_nova=True)
    assert cursos_robo.ir_para_o_endereco(site, um, entrar=_login_de_mentira(), **SEM_ESPERA) == (
        cursos_robo.COM_VIDEO, "")
    assert len(site.aberturas) == 2 and site.logins == []
    fora = SiteDoCurso(AULAS_DO_SITE, outro_site=True)
    assert cursos_robo.ir_para_o_endereco(fora, um, entrar=_login_de_mentira(), **SEM_ESPERA) == (
        None, cursos_robo.SEM_O_ENDERECO)
    assert len(fora.aberturas) == 1 and fora.logins == []


def test_a_pagina_que_toca_sozinha_abriu_e_segue_sem_o_play():
    # Aberta pela barra, a página da aula pode começar a tocar sozinha, sem o play na tela: ela abriu, e o play não é
    # tocado (seria a pausa).
    site = SiteDoCurso(AULAS_DO_SITE, autoplay=True)
    assert cursos_robo.ir_para_o_endereco(site, AULAS_DO_SITE[1][2], **SEM_ESPERA) == ("com vídeo", "")
    assert cursos_robo.tocar_pelo_play(site, **SEM_ESPERA) and site.toques == [(451, 193)]


def test_o_play_pelo_texto_do_botao_como_no_motorola():
    # Na tela das 03:45 de 23/11/2026, a aula abriu com o player, mas o nome do play vinha no texto do botão, e a noite
    # procurava na descrição: vale qualquer um.
    motorola = TELA_DA_AULA.replace('text="" content-desc="Tocar vídeo"', 'text="Tocar vídeo" content-desc=""')
    assert 'text="Tocar vídeo"' in motorola and cursos_robo.botao_do_play(motorola) == (539, 793)
    site = SiteDoCurso(AULAS_DO_SITE, rotulo_no_texto=True)
    assert cursos_robo.ir_para_o_endereco(site, AULAS_DO_SITE[2][2], **SEM_ESPERA) == ("com vídeo", "")
    assert cursos_robo.tocar_pelo_play(site, **SEM_ESPERA) and site.toques[-1] == (539, 793)


def test_a_aula_sem_video_e_a_pagina_sem_o_play():
    # Há aulas que são um documento ou um texto (o vídeo do Rafael das 08:22 de 23/11/2026): a página pronta, com as
    # abas, sem player nenhum, nem depois de mais um tempo, é a aula sem vídeo.
    aulas = AULAS_DO_SITE[:1] + [AULA_DE_DOCUMENTO]
    assert cursos_robo.ir_para_o_endereco(SiteDoCurso(aulas), AULA_DE_DOCUMENTO[2], **SEM_ESPERA) == ("sem vídeo", "")

    # O player na página sem o play à vista e sem o vídeo tocando: o porquê leva o estado do vídeo.
    class SemPlay(SiteDoCurso):
        def _player(self):
            return super()._player()[:2]

    site = SemPlay(AULAS_DO_SITE, aberta=0)
    assert cursos_robo.ir_para_o_endereco(site, AULAS_DO_SITE[1][2], **SEM_ESPERA) == (
        None, "a página não mostrou o player; sem vídeo no Chrome")


def test_a_aula_abre_com_a_shopee_na_frente_trazendo_o_chrome():
    # A rodada do robô termina com a Shopee no Eu: o Chrome vem para a frente antes de o endereço da aula ir à barra.
    site = SiteDoCurso(AULAS_DO_SITE, aberta=0, na_frente="com.shopee.br")
    aberta = cursos_robo.ir_para_o_endereco(site, AULAS_DO_SITE[1][2], **SEM_ESPERA)
    assert aberta == ("com vídeo", "") and site.abertos == [CHROME] and site.aberta == 1
    # O Chrome que não vem para a frente (a tela de bloqueio por cima): nada é tocado, e o porquê vai ao registro.
    preso = SiteDoCurso(AULAS_DO_SITE, na_frente="com.android.systemui", abre_o_chrome=False)
    aberta = cursos_robo.ir_para_o_endereco(preso, AULAS_DO_SITE[1][2], **SEM_ESPERA)
    assert aberta == (None, "o Chrome não veio para a frente") and preso.toques == []


def test_o_play_da_aula_conferido_pela_sessao_de_midia():
    site = SiteDoCurso(AULAS_DO_SITE, no_alto=True)
    assert cursos_robo.tocar_pelo_play(site, **SEM_ESPERA) and site.toques == [(539, 793)]
    # Com o player fora da tela, nada é tocado; o play que não faz o vídeo tocar dá False, tocado uma vez só.
    rolada = SiteDoCurso(AULAS_DO_SITE, no_alto=False)
    assert not cursos_robo.tocar_pelo_play(rolada, **SEM_ESPERA) and rolada.toques == []
    parado = SiteDoCurso(AULAS_DO_SITE, no_alto=True, play_toca=False)
    assert not cursos_robo.tocar_pelo_play(parado, **SEM_ESPERA) and parado.toques == [(539, 793)]


def test_o_explorar_abre_a_aula_como_a_noite_sem_mudar_o_mapa(bm):
    # O teste de dia, com o celular mudo (23/11/2026): curso:abrir:N abre a 1ª aula do curso N pela barra, como a
    # noite, e curso:proximo, a seguinte pelo Próximo (o endereço da barra não muda); o log diz só o tipo da aula, o
    # estado do vídeo e se o play está na tela.
    aulas = AULAS_DO_SITE[:2] + [AULA_DE_DOCUMENTO]
    cursos_robo.guardar_a_primeira_aula(4, aulas[0][2])
    site = SiteDoCurso(aulas, aberta=2)
    com_video = (True, "aula aberta, com vídeo: sem vídeo no Chrome; o play na tela")
    assert cursos_robo.curso_no_explorar(site, "abrir:4", **SEM_ESPERA) == com_video and site.aberta == 0
    assert cursos_robo.curso_no_explorar(site, "proximo", **SEM_ESPERA) == com_video and site.aberta == 1
    assert cursos_robo.endereco_da_aula(site.dump_hierarchy()) == aulas[0][2]
    assert cursos_robo.curso_no_explorar(site, "proximo", **SEM_ESPERA) == (
        True, "aula aberta, sem vídeo: sem vídeo no Chrome; sem o play na tela")
    # Na última aula, sem o Próximo; o curso sem a 1ª aula no mapa; e o mapa não muda.
    assert cursos_robo.curso_no_explorar(site, "proximo", **SEM_ESPERA) == (
        False, "a tela não é a de uma aula com o Próximo")
    assert cursos_robo.curso_no_explorar(site, "abrir:5", **SEM_ESPERA) == (
        False, "o curso 5 ainda não tem a 1ª aula no mapa")
    assert len(cursos_robo.mapa_das_aulas()["cursos"]["4"]["aulas"]) == 1
    # Com esses passos (e o midia:tocar), o explorar deixa o celular mudo também de dia.
    assert cursos_robo.toca_aula("curso", "abrir:4") and cursos_robo.toca_aula("curso", "proximo")
    assert cursos_robo.toca_aula("midia", "tocar") and not cursos_robo.toca_aula("midia", "pausar")
    assert not cursos_robo.toca_aula("curso", "primeira:4") and not cursos_robo.toca_aula("curso", "")


class AjudanteNaHora:
    """O ajudante de mentira: lê cada aula na hora em que ela chega (a de número problema_na sai preta)."""

    def __init__(self, problema_na=None):
        self.problema, self.guardadas, self.lidas, self.problema_na = "", 0, [], problema_na
        # Os nomes dos vídeos recebidos: o de verdade os apaga depois de ler; este os deixa na pasta.
        self.arquivos = []

    def ligar(self):
        pass

    def mandar(self, arquivo, posicao, numero, fim):
        self.lidas.append((posicao, numero, fim))
        self.arquivos.append(os.path.basename(arquivo))
        if numero == self.problema_na:
            self.problema = "a imagem saiu preta"
            cursos_robo.desmarcar_a_aula(posicao, numero)
        else:
            self.guardadas += 1

    def acabar(self):
        pass


def test_o_proximo_troca_a_aula_sem_trocar_o_endereco_da_barra():
    # 23/11/2026, 10:49: o Próximo do site abriu a aula seguinte (um documento), e o endereço da barra continuou o da
    # aula de antes; o explorar esperava o endereço novo ("o Próximo não abriu a aula seguinte"). A troca é conferida
    # pelo nome no Próximo, e o tipo, pela página.
    aulas = AULAS_DO_SITE[:2] + [AULA_DE_DOCUMENTO]
    site = SiteDoCurso(aulas)
    assert cursos_robo.nome_no_proximo(site.dump_hierarchy()) == "Aula dois"
    assert cursos_robo.passar_para_a_seguinte(site, **SEM_ESPERA) == ("com vídeo", "", "Aula dois")
    assert cursos_robo.passar_para_a_seguinte(site, **SEM_ESPERA) == ("sem vídeo", "", "Dia 01")
    assert site.aberta == 2 and cursos_robo.endereco_da_aula(site.dump_hierarchy()) == aulas[0][2]
    # Na última aula, sem o Próximo: o fim do curso, sem toque.
    toques = list(site.toques)
    assert cursos_robo.passar_para_a_seguinte(site, **SEM_ESPERA) == (None, "o curso terminou", "")
    assert site.toques == toques


def test_o_proximo_espera_o_aviso_do_chrome_sair_e_nunca_toca_com_ele_na_tela():
    # O aviso do download do Chrome (com o Abrir) fica embaixo, onde está o Próximo: o Próximo só é tocado depois de ele
    # sair; com ele na tela o tempo todo, nada é tocado.
    site = SiteDoCurso(AULAS_DO_SITE)
    site.aviso = 3
    assert cursos_robo.passar_para_a_seguinte(site, **SEM_ESPERA)[:2] == ("com vídeo", "") and site.aberta == 1
    preso = SiteDoCurso(AULAS_DO_SITE)
    preso.aviso = 999
    assert cursos_robo.passar_para_a_seguinte(preso, **SEM_ESPERA) == (
        None, "um aviso do Chrome ficou em cima do Próximo", "Aula dois")
    assert preso.toques == [] and preso.aberta == 0


def test_o_texto_longo_da_aula_rola_ate_as_abas_sem_repetir(bm, monkeypatch, tmp_path):
    # O texto da aula sem vídeo em duas telas: a página rola até as abas, e o pedaço que as duas mostram entra uma vez.
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    site = SiteDoCurso([("Texto", 0, "https://escola.exemplo.pro/m/lessons/txt555", "texto longo")], no_alto=True)
    pasta, info = cursos_robo.guardar_a_aula_sem_video(site, 4, 7, **SEM_ESPERA)
    assert info["telas"] == 2 and info["documento"] is None and info["links"] == 0
    with open(os.path.join(pasta, "texto.txt"), encoding="utf-8") as arquivo:
        assert arquivo.read() == "Parte um da aula\nParte dois da aula\nParte três da aula\n"
    assert sorted(os.listdir(pasta)) == ["aula.json", "tela_01.jpg", "tela_02.jpg", "texto.txt"]
    # O site de mentira não tem a aba dos comentários: a aula diz por que veio sem comentário.
    assert cursos_robo.descrever_a_aula_guardada(info) == ("2 tela(s), 3 linha(s), 0 link(s), sem documento, sem "
                                                         "comentário (a aba não apareceu)")


def test_a_tela_seguinte_que_comeca_com_o_titulo_preso_no_alto_nao_repete_o_texto():
    # A 2ª tela da página começa com o título da aula, preso no alto, e a parte em comum só vem depois dele (o teste de
    # dia de 23/11/2026): o texto entra uma vez, sem o título de novo.
    titulo = "Aula de exemplo: o produto certo"
    primeira = [titulo, "Parágrafo um", "Parágrafo dois", "Parágrafo três", "Parágrafo quatro"]
    segunda = [titulo, "Parágrafo dois", "Parágrafo três", "Parágrafo quatro", "Parágrafo cinco"]
    assert cursos_robo.juntar_os_textos(primeira, segunda) == primeira + ["Parágrafo cinco"]
    # Duas linhas presas no alto (o caminho e o título).
    alto = ["Módulo de exemplo", titulo]
    assert cursos_robo.juntar_os_textos(alto + ["a", "b", "c", "d"], alto + ["b", "c", "d", "e"]) == (
        alto + ["a", "b", "c", "d", "e"])
    # Sem nada preso no alto, como sempre: a parte em comum logo no começo da tela nova.
    assert cursos_robo.juntar_os_textos(["a", "b", "c"], ["b", "c", "d"]) == ["a", "b", "c", "d"]
    # Um "•" solto igual não vale como a parte em comum depois de linhas puladas: nada do texto novo some.
    assert cursos_robo.juntar_os_textos(["a", "b", "•"], ["x", "•", "c", "d"]) == ["a", "b", "•", "x", "•", "c", "d"]
    # Nada em comum: a tela nova inteira.
    assert cursos_robo.juntar_os_textos(["a", "b"], ["c", "d"]) == ["a", "b", "c", "d"]


def test_a_aula_sem_video_para_no_meio_quando_o_robo_pede_o_celular(bm, monkeypatch, tmp_path):
    # O robô da Shopee Vídeo tem a preferência (22/11): a aula pela metade sai da pasta e volta depois, inteira.
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    site = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True)
    assert cursos_robo.guardar_a_aula_sem_video(site, 5, 2, vigiar=lambda: "o robô pediu o celular",
                                                **SEM_ESPERA) == (None, {"problema": "o robô pediu o celular"})
    assert os.listdir(tmp_path / "aulas") == [] and site.toques == []


@pytest.mark.parametrize("volta", [False, True])
def test_a_aula_de_slides_guarda_cada_imagem_do_carrossel(bm, monkeypatch, tmp_path, volta):
    # O teste de dia de 23/11 (12:53): a 3ª aula do curso 5 é um carrossel de imagens, com o Anterior e o Próximo
    # dele. Cada slide vai recortado da tela, no tamanho em que aparece, pelo Próximo do carrossel (nunca o da barra da
    # aula seguinte), até o último: o que não muda com o toque ou o que volta ao 1º.
    from PIL import Image
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    site = SiteDoCurso([AULA_DE_SLIDES, AULAS_DO_SITE[0]], no_alto=True, carrossel_volta=volta)
    pasta, info = cursos_robo.guardar_a_aula_sem_video(site, 5, 3, **SEM_ESPERA)
    assert info["slides"] == 4 and info["linhas"] == 1
    assert sorted(nome for nome in os.listdir(pasta) if nome.startswith("slide_")) == [
        f"slide_0{numero}.jpg" for numero in (1, 2, 3, 4)]
    assert site.toques == [(889, 794)] * 4 and site.aberta == 0
    imagens = []
    for numero in (1, 2, 3, 4):
        with Image.open(os.path.join(pasta, f"slide_0{numero}.jpg")) as slide:
            assert slide.size == (796, 451)
            imagens.append(slide.copy())
    assert not any(cursos_robo.mesma_imagem(imagens[n], imagens[n + 1]) for n in range(3))
    assert cursos_robo.descrever_a_aula_guardada(info) == ("1 tela(s), 4 slide(s), 1 linha(s), 0 link(s), sem "
                                                         "documento, sem comentário (a aba não apareceu)")


def test_um_slide_com_uma_palavra_a_mais_nao_e_o_mesmo():
    # Dois prints da mesma imagem são o mesmo slide; o slide que só ganha uma palavra é outro (não é o fim do
    # carrossel).
    from PIL import Image, ImageDraw
    slide = Image.new("RGB", (796, 451), (250, 240, 200))
    ImageDraw.Draw(slide).rectangle((60, 60, 700, 110), fill=(120, 60, 20))
    print_de_novo = slide.copy()
    print_de_novo.putpixel((300, 300), (240, 230, 190))
    com_palavra = slide.copy()
    ImageDraw.Draw(com_palavra).rectangle((60, 200, 200, 240), fill=(120, 60, 20))
    assert cursos_robo.mesma_imagem(slide, print_de_novo)
    assert not cursos_robo.mesma_imagem(slide, com_palavra)


def test_os_slides_param_quando_o_robo_pede_o_celular(bm, monkeypatch, tmp_path):
    # O robô tem a preferência (22/11): no meio dos slides, a aula para e a pasta pela metade sai.
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    site, chamadas = SiteDoCurso([AULA_DE_SLIDES], no_alto=True), []

    def vigiar():
        chamadas.append(1)
        return "o robô pediu o celular" if len(chamadas) > 3 else ""
    assert cursos_robo.guardar_a_aula_sem_video(site, 5, 3, vigiar=vigiar, **SEM_ESPERA) == (
        None, {"problema": "o robô pediu o celular"})
    assert os.listdir(tmp_path / "aulas") == [] and site.toques == [(889, 794)] * 2


def test_o_proximo_do_carrossel_nao_e_o_da_aula_seguinte():
    # O Próximo do carrossel é só "Próximo"; o da barra tem os dois pontos e o nome da aula seguinte.
    site = SiteDoCurso([AULA_DE_SLIDES, AULAS_DO_SITE[0]], no_alto=True)
    tela = site.dump_hierarchy()
    assert cursos_robo.carrossel_na_tela(tela) == ((141, 540, 937, 991), (889, 794))
    assert cursos_robo.nome_no_proximo(tela) == "Aula um" and cursos_robo.botao_do_proximo(tela) == (540, 2284)
    assert cursos_robo.carrossel_na_tela(SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True).dump_hierarchy()) == (
        None, None)


def test_os_toques_da_aula_nunca_caem_no_proximo_na_bolha_do_chat_ou_na_barra():
    tela = ('<hierarchy><node class="android.widget.EditText" resource-id="com.android.chrome:id/url_bar" '
            'text="escola.exemplo.pro/m/lessons/x" bounds="[211,120][691,267]" />'
            '<node class="android.widget.Button" clickable="true" text="Próximo: Outra Próxima aula:" '
            'bounds="[0,2175][1080,2394]" /></hierarchy>')
    assert cursos_robo._livre_para_tocar(tela, (115, 2011))
    assert not cursos_robo._livre_para_tocar(tela, (115, 2200))       # o Próximo
    assert not cursos_robo._livre_para_tocar(tela, (950, 2080))       # a bolha do chat
    assert not cursos_robo._livre_para_tocar(tela, (632, 200))        # a barra do Chrome
    assert cursos_robo.nome_no_proximo(tela) == "Outra"


def test_o_explorar_guarda_a_aula_sem_video_aberta(bm, monkeypatch, tmp_path):
    # O teste de dia da aula sem vídeo (curso:guardar): guardada como a noite guarda, como a aula 0 do curso 0; o log
    # diz só números.
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    site = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True)
    assert cursos_robo.curso_no_explorar(site, "guardar", **SEM_ESPERA) == (
        True, "aula sem vídeo guardada: 1 tela(s), 5 linha(s), 1 link(s) (1 aberto(s)), documento de 2 KB, sem "
              "comentário (a aba não apareceu)")
    (pasta,) = os.listdir(tmp_path / "aulas")
    assert pasta.endswith("-c00-a000") and site.baixados == []
    # O guardar abre os links da página, que podem tocar: também de dia, com o celular mudo.
    assert cursos_robo.toca_aula("curso", "guardar")


def test_a_janela_abrir_pdf_e_respondida_com_o_sempre_abrir_e_o_continuar(bm, monkeypatch, tmp_path):
    # 30/11/2026, das 07:49 às 08:58: depois do Baixar do documento, o Chrome abriu a janela "Abrir PDF?" (o modal da
    # guia, com o "Sempre abrir PDFs baixados", o Cancelar e o Continuar) por cima da página, e as aulas de documento
    # ficavam pela metade. No jeito do Rafael (P346 2), a caixa é marcada e o Continuar tocado, nunca o Cancelar; o
    # Chrome abre o documento numa guia nova, com o arquivo ainda no celular, e o robô fecha essa guia e volta à aula,
    # sem voltar a página dela. Só depois o arquivo sai do celular.
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    # A mesma aula sem a janela, para comparar (a aula 0 do curso 0, a do teste de dia, abre o link dela nas duas).
    sem_a_janela = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True)
    assert cursos_robo.guardar_a_aula_sem_video(sem_a_janela, 0, 0, **SEM_ESPERA)[1]["problema"] == ""
    site = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True, pergunta_do_pdf=True)
    pasta, info = cursos_robo.guardar_a_aula_sem_video(site, 0, 0, **SEM_ESPERA)
    assert pasta and info["problema"] == "" and info["documento"]["bytes"] > 0
    assert info["documento"]["aberto"] == cursos_robo.PDF_FECHADO
    assert site.botoes_do_pdf == ["sempre", "continuar"] and site.sempre_abrir
    assert site.pdfs_abertos == [True] and site.baixados == []
    assert not site.abrir_pdf and not site.guia_do_pdf and site.voltas_da_pagina == 0
    # Na página da aula, os mesmos toques que sem a janela; e uma tecla voltar a mais, a da guia do documento.
    assert [toque for toque in site.toques if toque not in site.toques_no_pdf] == sem_a_janela.toques
    assert site.teclas.count("back") == sem_a_janela.teclas.count("back") + 1
    assert site.links_abertos == sem_a_janela.links_abertos
    assert "(aberto pelo Chrome e fechado)" in cursos_robo.descrever_a_aula_guardada(info)
    assert "aberto pelo Chrome" not in cursos_robo.descrever_a_aula_guardada(
        cursos_robo.guardar_a_aula_sem_video(SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True), 0, 0, **SEM_ESPERA)[1])
    # Com o "Sempre abrir" guardado, o documento seguinte abre sozinho, sem a janela, e a guia dele também fecha.
    seguinte = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True, pergunta_do_pdf=True, sempre_abrir=True)
    pasta, info = cursos_robo.guardar_a_aula_sem_video(seguinte, 0, 0, **SEM_ESPERA)
    assert pasta and info["documento"]["aberto"] == cursos_robo.PDF_FECHADO
    assert seguinte.botoes_do_pdf == [] and seguinte.pdfs_abertos == [True] and not seguinte.guia_do_pdf
    assert seguinte.voltas_da_pagina == 0


def test_a_janela_abrir_pdf_reconhecida_pela_leitura_da_tela():
    site = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True)
    assert cursos_robo.janela_do_abrir_pdf(site.dump_hierarchy()) is None
    site.abrir_pdf = True
    janela = cursos_robo.janela_do_abrir_pdf(site.dump_hierarchy())
    assert janela == {"sempre": (540, 1239), "marcada": False, "continuar": (895, 1386)}
    assert cursos_robo.folha_do_chrome_na_tela(site.dump_hierarchy())
    site.caixa_marcada = True
    assert cursos_robo.janela_do_abrir_pdf(site.dump_hierarchy())["marcada"]
    # A guia do documento pela barra (o arquivo do Android ou um PDF); a da aula, pela página ou pelo endereço dela.
    site.abrir_pdf, site.guia_do_pdf = False, True
    assert cursos_robo.documento_aberto_na_frente(site.dump_hierarchy())
    assert not cursos_robo.aula_na_frente(site.dump_hierarchy())
    site.guia_do_pdf = False
    assert cursos_robo.aula_na_frente(site.dump_hierarchy())
    assert not cursos_robo.documento_aberto_na_frente(site.dump_hierarchy())
    barra = ('<hierarchy><node class="android.widget.EditText" resource-id="com.android.chrome:id/url_bar" '
             'text="{}" bounds="[211,120][691,267]" /></hierarchy>')
    assert cursos_robo.documento_aberto_na_frente(barra.format("escola.exemplo.pro/arquivos/Lista.PDF"))
    assert cursos_robo.documento_aberto_na_frente(barra.format("file:///sdcard/Download/lista"))
    assert cursos_robo.aula_na_frente(barra.format("escola.exemplo.pro/m/lessons/doc444"))
    assert not cursos_robo.documento_aberto_na_frente(barra.format("escola.exemplo.pro/m/lessons/doc444"))


def test_a_caixa_do_sempre_abrir_sem_o_estado_na_tela_leva_um_toque_so():
    # A leitura da tela que não diz se a caixa está marcada (sem o "checked"): um toque só nela, para um 2º toque nunca
    # a desmarcar, e o Continuar. A janela sem a caixa vai direto ao Continuar; a sem o Continuar sai pela tecla voltar.
    janela = ('<hierarchy><node class="android.widget.TextView" resource-id="com.android.chrome:id/title" '
              'text="Abrir PDF?" bounds="[90,1070][990,1155]" />{caixa}{continuar}</hierarchy>')
    caixa = ('<node class="android.widget.CheckBox" resource-id="com.android.chrome:id/modal_dialog_checkbox" '
             'clickable="true" text="Sempre abrir PDFs baixados" bounds="[90,1197][990,1281]" />')
    continuar = ('<node class="android.widget.Button" resource-id="com.android.chrome:id/positive_button" '
                 'clickable="true" text="Continuar" bounds="[780,1323][1011,1449]" />')

    class Celular:
        def __init__(self, tela):
            self.tela, self.toques, self.teclas = tela, [], []

        def dump_hierarchy(self):
            return self.tela

        def click(self, x, y):
            self.toques.append((x, y))

        def press(self, tecla):
            self.teclas.append(tecla)

    tela = janela.format(caixa=caixa, continuar=continuar)
    assert cursos_robo.janela_do_abrir_pdf(tela)["marcada"] is None
    celular = Celular(tela)
    assert cursos_robo._responder_o_abrir_pdf(celular, tela, SEM_ESPERA["pausa"])
    assert celular.toques == [(540, 1239), (895, 1386)] and celular.teclas == []
    sem_caixa = Celular(janela.format(caixa="", continuar=continuar))
    assert cursos_robo._responder_o_abrir_pdf(sem_caixa, sem_caixa.tela, SEM_ESPERA["pausa"])
    assert sem_caixa.toques == [(895, 1386)]
    sem_continuar = Celular(janela.format(caixa=caixa.replace('clickable="true"', 'checked="true" clickable="true"'),
                                          continuar=""))
    assert not cursos_robo._responder_o_abrir_pdf(sem_continuar, sem_continuar.tela, SEM_ESPERA["pausa"])
    assert sem_continuar.toques == [] and sem_continuar.teclas == ["back"]


def test_o_menu_do_link_por_cima_da_aula_sai_pela_tecla_voltar(bm):
    # 09/12/2026, das 09:21 às 16:21: o menu do toque longo num link (Abrir em nova guia, Copiar endereço do link,
    # Baixar link...) ficou aberto por cima de uma aula, e cada vez da gravação parou sem achar a barra de endereço.
    # Ele sai pela tecla voltar, sem tocar em nada dele, e o registro conta.
    menu = ('<hierarchy><node resource-id="com.android.chrome:id/context_menu_layout" class="android.widget.FrameLayout" '
            'package="com.android.chrome" text="" bounds="[0,120][1080,2394]">'
            '<node resource-id="com.android.chrome:id/menu_item_text" class="android.widget.TextView" '
            'package="com.android.chrome" text="Abrir em nova guia" bounds="[293,784][787,838]" />'
            '<node resource-id="com.android.chrome:id/menu_item_text" class="android.widget.TextView" '
            'package="com.android.chrome" text="Baixar link" bounds="[293,1666][787,1720]" /></node></hierarchy>')

    class Celular:
        def __init__(self):
            self.teclas, self.toques = [], []

        def dump_hierarchy(self):
            return "<hierarchy/>" if self.teclas else menu

        def press(self, tecla):
            self.teclas.append(tecla)

        def click(self, x, y):
            self.toques.append((x, y))

    assert cursos_robo.folha_do_chrome_na_tela(menu)
    celular = Celular()
    assert cursos_robo._fechar_a_folha_do_chrome(celular, SEM_ESPERA["pausa"]) == "<hierarchy/>"
    assert celular.teclas == ["back"] and celular.toques == []
    assert consultar("SELECT COUNT(*) FROM registro_processos WHERE robo = 'curso' AND resultado = ?",
                     cursos_robo.MENU_DO_LINK_FECHADO)[0] == 1


def test_a_janela_abrir_pdf_que_aparece_depois_tambem_e_respondida_e_a_guia_fecha():
    # A janela que só aparece depois (na leitura seguinte da página) passa pela mesma resposta: a caixa marcada, o
    # Continuar e a guia do documento fechada, com a página da aula de volta.
    site = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True, pergunta_do_pdf=True)
    site.abrir_pdf = True
    tela = cursos_robo._fechar_a_folha_do_chrome(site, SEM_ESPERA["pausa"])
    assert cursos_robo.aula_na_frente(tela) and site.botoes_do_pdf == ["sempre", "continuar"]
    assert not site.guia_do_pdf and site.voltas_da_pagina == 0 and site.sempre_abrir


def test_a_caixa_do_sempre_abrir_que_nao_marca_nao_impede_o_continuar(bm, monkeypatch, tmp_path):
    # A caixa tocada que não fica marcada é tocada de novo uma vez só (nunca desmarcada por engano), e o Continuar vai
    # do mesmo jeito: o documento abre, a guia fecha, e a janela volta no documento seguinte.
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    site = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True, pergunta_do_pdf=True, caixa_teimosa=True)
    pasta, info = cursos_robo.guardar_a_aula_sem_video(site, 0, 0, **SEM_ESPERA)
    assert pasta and info["documento"]["aberto"] == cursos_robo.PDF_FECHADO
    assert site.botoes_do_pdf == ["sempre", "sempre", "continuar"] and not site.sempre_abrir
    assert "cancelar" not in site.botoes_do_pdf and not site.guia_do_pdf


def test_o_documento_que_o_chrome_nao_abre_nao_tira_a_aula(bm, monkeypatch, tmp_path):
    # O Continuar que não abre nada (o Chrome sem o leitor de PDF): nenhuma tecla voltar na página, a aula guardada.
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    sem_a_janela = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True)
    cursos_robo.guardar_a_aula_sem_video(sem_a_janela, 0, 0, **SEM_ESPERA)
    site = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True, pergunta_do_pdf=True, abre_o_pdf=False)
    pasta, info = cursos_robo.guardar_a_aula_sem_video(site, 0, 0, **SEM_ESPERA)
    assert pasta and info["problema"] == "" and info["documento"]["aberto"] == cursos_robo.PDF_NAO_ABRIU
    assert site.botoes_do_pdf == ["sempre", "continuar"] and site.pdfs_abertos == []
    assert site.teclas.count("back") == sem_a_janela.teclas.count("back") and site.voltas_da_pagina == 0


def test_o_documento_aberto_no_lugar_da_aula_volta_pela_tecla_voltar(bm, monkeypatch, tmp_path):
    # O Chrome que abre o documento na mesma guia, no lugar da aula: a tecla voltar traz a aula de volta.
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    site = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True, baixar_sai=True)
    pasta, info = cursos_robo.guardar_a_aula_sem_video(site, 0, 0, **SEM_ESPERA)
    assert pasta and info["problema"] == "" and info["documento"]["aberto"] == cursos_robo.PDF_FECHADO
    assert site.pagina is None and site.voltas_da_pagina == 0


def test_a_guia_do_documento_que_nao_fecha_vai_aos_casos(bm, monkeypatch, tmp_path):
    # A guia do documento que não fecha pela tecla voltar (até VOLTAS_DO_PDF vezes, só com ela na frente): a aula fica
    # pela metade e volta depois, o arquivo sai do celular, e a tela vai aos casos, para o Claude ver.
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    casos = []
    monkeypatch.setattr(cursos_robo, "guardar_o_caso", lambda d, motivo, resultado="", passo="": casos.append(
        (motivo, resultado, passo)))

    class GuiaPresa(SiteDoCurso):
        def press(self, tecla):
            if tecla == "back" and self.guia_do_pdf:
                self.teclas.append(tecla)
                return
            super().press(tecla)

    site = GuiaPresa([AULA_DE_DOCUMENTO], no_alto=True, sempre_abrir=True)
    pasta, info = cursos_robo.guardar_a_aula_sem_video(site, 0, 0, **SEM_ESPERA)
    assert pasta is None and info["problema"] == "a página da aula saiu da tela depois do Baixar"
    assert site.teclas.count("back") == cursos_robo.VOLTAS_DO_PDF and site.voltas_da_pagina == 0
    assert casos == [(cursos_robo.PDF_NAO_FECHOU, "documento aberto", "fechar a guia do documento")]
    assert site.baixados == []

    # Uma tela que não é a da aula nem a guia reconhecida do documento: nenhuma tecla voltar (na aula, ela voltaria a
    # página), a aula fica pela metade e a tela vai aos casos.
    class TelaEstranha(SiteDoCurso):
        estranha = False

        def click(self, x, y):
            super().click(x, y)
            self.estranha = self.estranha or bool(self.baixados)

        def dump_hierarchy(self):
            if self.estranha:
                return ('<hierarchy rotation="0"><node class="android.widget.FrameLayout" resource-id="" '
                        'clickable="false" text="" content-desc="Leitor" bounds="[0,0][1080,2394]" /></hierarchy>')
            return super().dump_hierarchy()

    casos.clear()
    estranha = TelaEstranha([AULA_DE_DOCUMENTO], no_alto=True)
    pasta, info = cursos_robo.guardar_a_aula_sem_video(estranha, 0, 0, **SEM_ESPERA)
    assert pasta is None and info["problema"] == "a página da aula saiu da tela depois do Baixar"
    assert "back" not in estranha.teclas and estranha.baixados == []
    assert casos == [(cursos_robo.PDF_NAO_ABRIU, "documento aberto", "fechar a guia do documento")]


def _pdf_com_links(*enderecos, comprimido=()):
    """Um PDF pequeno com a ação de link de cada endereço (/URI) e, comprimidos num trecho, os de comprimido."""
    partes = [b"%PDF-1.7\n"]
    for numero, endereco in enumerate(enderecos, 1):
        partes.append(b"%d 0 obj << /Type /Annot /Subtype /Link /A << /S /URI /URI (%s) >> >> endobj\n"
                      % (numero, endereco))
    if comprimido:
        dentro = b" ".join(b"<< /S /URI /URI (%s) >>" % endereco for endereco in comprimido)
        dados = zlib.compress(dentro)
        partes.append(b"9 0 obj << /Type /ObjStm /Filter /FlateDecode /Length %d >>\nstream\n%s\nendstream\nendobj\n"
                      % (len(dados), dados))
    return b"".join(partes) + b"%%EOF\n"


def test_os_links_do_documento_saem_do_pdf_tambem_dos_trechos_comprimidos(tmp_path):
    # O PDF de uma aula pode só levar a outro documento (pacote de 29/11/2026, 10:13): o endereço sai do próprio
    # arquivo, a ação de link de cada um, também a comprimida, na ordem e sem repetir.
    pdf = tmp_path / "documento_1.pdf"
    pdf.write_bytes(_pdf_com_links(b"https://docs.exemplo.pro/d/dia01", b"https://exemplo.pro/a\\(1\\)",
                                   b"https://docs.exemplo.pro/d/dia01", comprimido=[b"https://outro.exemplo.pro/x"])
                    + b"<< /S /URI /URI <68747470733a2f2f6865782e6578656d706c6f2e70726f> >>\n")
    assert cursos_robo.links_do_documento(str(pdf)) == [
        "https://docs.exemplo.pro/d/dia01", "https://exemplo.pro/a(1)", "https://hex.exemplo.pro",
        "https://outro.exemplo.pro/x"]
    # Sem link, com outro tipo de arquivo ou sem o arquivo: nada.
    (tmp_path / "sem.pdf").write_bytes(b"%PDF-1.4 lista do dia")
    (tmp_path / "planilha.xlsx").write_bytes(b"PK /URI (https://exemplo.pro)")
    assert cursos_robo.links_do_documento(str(tmp_path / "sem.pdf")) == []
    assert cursos_robo.links_do_documento(str(tmp_path / "planilha.xlsx")) == []
    assert cursos_robo.links_do_documento(str(tmp_path / "nao_existe.pdf")) == []


def test_o_link_de_dentro_do_documento_da_aula_e_aberto_como_o_da_pagina(bm, monkeypatch, tmp_path):
    # Os pedidos do Rafael de 23/11/2026 ("todo link ou qualquer outra coisa que estiver nas aulas") e de 28/11/2026
    # (os materiais escondidos): o link de dentro do documento da aula é aberto como o da página, só para ver, depois
    # dele, e o mesmo endereço nos dois abre uma vez só. O endereço quebrado do documento (nas aulas 7 e 8 do curso 5,
    # um "http://d/..." ao lado do link bom do mesmo documento) fica só anotado, sem abrir uma página de erro.
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    site = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True)
    site.conteudo_do_pdf = _pdf_com_links(b"https://docs.exemplo.pro/d/dia01",
                                          b"http://quebrado/https:/docs.exemplo.pro/d/dia01",
                                          b"https://curto.exemplo.com/grupoDeTeste")
    assert cursos_robo.curso_no_explorar(site, "guardar", **SEM_ESPERA) == (
        True, "aula sem vídeo guardada: 1 tela(s), 5 linha(s), 1 link(s) e 2 do documento (2 aberto(s)), "
              "1 quebrado(s) no documento, documento de 2 KB, sem comentário (a aba não apareceu)")
    assert site.links_abertos == ["https://curto.exemplo.com/grupoDeTeste", "https://docs.exemplo.pro/d/dia01"]
    assert site.toques_fora == [] and site.na_frente == CHROME
    (pasta,) = os.listdir(tmp_path / "aulas")
    pasta = os.path.join(tmp_path / "aulas", pasta)
    with open(os.path.join(pasta, "texto.txt"), encoding="utf-8") as arquivo:
        texto = arquivo.read()
    assert ("\nLinks do documento da aula:\n- link do documento 1: https://docs.exemplo.pro/d/dia01\n"
            "- link do documento 2: http://quebrado/https:/docs.exemplo.pro/d/dia01"
            f"{cursos_robo.ENDERECO_QUEBRADO}\n- link do documento 3: https://curto.exemplo.com/grupoDeTeste\n") in texto
    with open(os.path.join(pasta, "link_02.txt"), encoding="utf-8") as arquivo:
        assert arquivo.read().startswith("https://docs.exemplo.pro/d/dia01\n")
    with open(os.path.join(pasta, "aula.json"), encoding="utf-8") as arquivo:
        info = json.load(arquivo)
    assert (info["links_do_documento"], info["links_quebrados_do_documento"]) == (2, 1)


def _aula_de_documento_com_links():
    site = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True)
    site.conteudo_do_pdf = _pdf_com_links(b"https://docs.exemplo.pro/d/dia01")
    return site


def test_o_link_ja_lido_inteiro_noutra_aula_nao_e_lido_de_novo(bm, monkeypatch, tmp_path):
    # Cada aula "Dia N" leva ao mesmo documento da semana, lido na foto em mais de uma hora (30/11/2026): o link lido
    # até o fim numa aula não abre de novo na seguinte, e o link_NN.txt diz em que aula o texto está. O banco guarda só
    # a marca do endereço, nunca o endereço.
    import db
    raiz = str(tmp_path / "aulas")
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", raiz)
    primeira = _aula_de_documento_com_links()
    pasta, info = cursos_robo.guardar_a_aula_sem_video(primeira, 5, 7, **SEM_ESPERA)
    assert primeira.links_abertos == ["https://curto.exemplo.com/grupoDeTeste", "https://docs.exemplo.pro/d/dia01"]
    assert (info["links_abertos"], info["links_ja_lidos"]) == (2, 0)
    memoria = db.ler_config(cursos_robo.CHAVE_DOS_LINKS_LIDOS, {})
    assert len(memoria) == 2 and {(lido["curso"], lido["aula"]) for lido in memoria.values()} == {(5, 7)}
    assert "exemplo" not in json.dumps(memoria) and "t.me" not in json.dumps(memoria)
    seguinte = _aula_de_documento_com_links()
    pasta, info = cursos_robo.guardar_a_aula_sem_video(seguinte, 5, 8, **SEM_ESPERA)
    assert seguinte.links_abertos == [] and info["links_ja_lidos"] == 2 and info["links_abertos"] == 0
    assert "1 link(s) e 1 do documento (0 aberto(s), 2 já lido(s) noutra aula)" in (
        cursos_robo.descrever_a_aula_guardada(info))
    with open(os.path.join(pasta, "link_02.txt"), encoding="utf-8") as arquivo:
        anotado = arquivo.read()
    assert anotado.startswith("https://docs.exemplo.pro/d/dia01\n\nO mesmo link: já lido na aula 5:7, em ")
    with open(os.path.join(pasta, "texto.txt"), encoding="utf-8") as arquivo:
        assert "já lido na aula 5:7" in arquivo.read()
    # A aula que só apontou para a leitura de outra não entra na memória no lugar dela.
    memoria = db.ler_config(cursos_robo.CHAVE_DOS_LINKS_LIDOS, {})
    assert {(lido["curso"], lido["aula"]) for lido in memoria.values()} == {(5, 7)}
    # O teste de dia (a aula 0 do curso 0) lê todos os links, sem a memória.
    teste = _aula_de_documento_com_links()
    assert cursos_robo.curso_no_explorar(teste, "guardar", **SEM_ESPERA)[0]
    assert teste.links_abertos == ["https://curto.exemplo.com/grupoDeTeste", "https://docs.exemplo.pro/d/dia01"]
    # A aula que leu o link mandada refazer lê de novo, e a que só apontou para ela também.
    cursos_robo.conferir_as_aulas(5, [7], vistas=False)
    assert db.ler_config(cursos_robo.CHAVE_DOS_LINKS_LIDOS, {}) == {}
    refeita = _aula_de_documento_com_links()
    cursos_robo.guardar_a_aula_sem_video(refeita, 5, 9, **SEM_ESPERA)
    assert refeita.links_abertos == ["https://curto.exemplo.com/grupoDeTeste", "https://docs.exemplo.pro/d/dia01"]


def test_a_memoria_dos_links_guarda_so_a_leitura_que_chegou_ao_fim_e_vale_7_dias(bm, tmp_path):
    # Só a leitura que chegou ao fim vale (a parada no limite das telas, a que não voltou à aula e a sem tela, não), e
    # por 7 dias; uma leitura nova tira as vencidas.
    from datetime import datetime, timedelta
    import db
    from fuso import fuso_horario
    agora = datetime(2026, 11, 30, 7, 0, tzinfo=fuso_horario)
    inteiro = {"endereco": "https://docs.exemplo.pro/d/semana1", "telas": 121, "linhas": 900, "voltou": True}
    itens = [inteiro,
             {**inteiro, "endereco": "https://docs.exemplo.pro/d/limite", "no_limite": True},
             {**inteiro, "endereco": "https://docs.exemplo.pro/d/sem-volta", "voltou": False,
              "problema": cursos_robo.NAO_VOLTOU},
             {**inteiro, "endereco": "https://docs.exemplo.pro/d/vazio", "telas": 0},
             {"texto": "e-mail", "endereco": "mailto:time@exemplo.pro", "problema": cursos_robo.NAO_E_PAGINA}]
    with open(tmp_path / "links.json", "w", encoding="utf-8") as saida:
        json.dump(itens, saida)
    assert cursos_robo.guardar_os_links_lidos(str(tmp_path), 5, 6, agora) == 1
    assert list(cursos_robo.links_lidos(agora)) == [cursos_robo.marca_do_link(inteiro["endereco"])]
    assert cursos_robo.links_lidos(agora + timedelta(days=6, hours=23))
    assert cursos_robo.links_lidos(agora + timedelta(days=7, minutes=1)) == {}
    # A pasta sem o links.json (a aula sem link) não muda nada.
    assert cursos_robo.guardar_os_links_lidos(str(tmp_path / "outra"), 5, 7, agora) == 0
    # Uma leitura nova tira as que passaram dos 7 dias.
    with open(tmp_path / "links.json", "w", encoding="utf-8") as saida:
        json.dump([{**inteiro, "endereco": "https://docs.exemplo.pro/d/semana2"}], saida)
    assert cursos_robo.guardar_os_links_lidos(str(tmp_path), 5, 13, agora + timedelta(days=8)) == 1
    memoria = db.ler_config(cursos_robo.CHAVE_DOS_LINKS_LIDOS, {})
    assert [(lido["aula"], lido["telas"]) for lido in memoria.values()] == [(13, 121)]


def test_a_marca_do_link_ignora_so_o_que_nao_muda_a_pagina():
    marca = cursos_robo.marca_do_link
    base = "https://docs.google.com/document/d/ABC123?tab=t.0"
    assert marca(base) == marca(" https://DOCS.google.com/document/d/ABC123/edit?tab=t.0&usp=sharing ")
    assert marca("https://docs.google.com/document/d/ABC123/view") == marca("https://docs.google.com/document/d/ABC123")
    # Outra aba do mesmo documento de texto do Google é a mesma leitura: no Chrome do celular, ele abre inteiro com
    # qualquer aba (30/11/2026). Outro trecho, outro documento ou a aba de outro site é outra página.
    assert marca(base) == marca("https://docs.google.com/document/d/ABC123?tab=t.1")
    assert marca(base) == marca("https://docs.google.com/document/d/ABC123/edit")
    assert marca(base) != marca(base + "#heading=h.dia2")
    assert marca("https://exemplo.com/pagina?tab=1") != marca("https://exemplo.com/pagina?tab=2")
    assert marca(base) != marca("https://docs.google.com/document/d/XYZ789?tab=t.0")
    assert marca("https://videos.exemplo.com/assistir?v=1") != marca("https://videos.exemplo.com/assistir?v=2")
    assert len(marca(base)) == 40


def test_a_chave_de_acesso_do_endereco_nao_fica_em_arquivo_nenhum(bm, monkeypatch, tmp_path):
    # O anexo da aula 6 do curso 9 (01/01/2027) veio com duas chaves da conta do Rafael no endereço: o Chrome abre o endereço inteiro,
    # e nenhum arquivo da aula nem a marca do link as leva.
    inteiro = "https://arquivos.exemplo.com/pdf?id=861&api_key=chave-um&access_token=chave-dois&aula=6"
    limpo = "https://arquivos.exemplo.com/pdf?id=861&api_key=…&access_token=…&aula=6"
    assert cursos_robo.sem_a_chave_de_acesso(inteiro) == limpo
    assert cursos_robo.sem_a_chave_de_acesso("https://a.exemplo/x?X-Amz-Signature=abc#token=def") == "https://a.exemplo/x?X-Amz-Signature=…#token=…"
    for igual in ("https://videos.exemplo.com/assistir?v=1&t=10s", "https://docs.google.com/document/d/ABC123?tab=t.0#heading=h.dia2",
                  "https://a.exemplo/x?resourcekey=0-abc&autor=b", "mailto:time@exemplo.pro", ""):
        assert cursos_robo.sem_a_chave_de_acesso(igual) == igual
    marca = cursos_robo.marca_do_link
    assert marca(inteiro) == marca(limpo) == marca(inteiro.replace("chave-dois", "chave-tres")) != marca(inteiro.replace("861", "862"))

    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    site = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True, enderecos={"Clique aqui e entre no grupo": inteiro})
    ok, _resumo = cursos_robo.curso_no_explorar(site, "guardar", **SEM_ESPERA)
    assert ok and site.links_abertos == [inteiro]
    (pasta,) = os.listdir(tmp_path / "aulas")
    textos = {nome: open(tmp_path / "aulas" / pasta / nome, encoding="utf-8").read()
              for nome in os.listdir(tmp_path / "aulas" / pasta) if nome.endswith((".txt", ".json"))}
    assert not [nome for nome, texto in textos.items() if "chave-" in texto]
    assert limpo in textos["texto.txt"] and limpo in textos["link_01.txt"] and limpo in textos["links.json"]


def test_so_o_endereco_de_um_site_e_aberto():
    # O endereço de um site: http ou https e o nome com ponto. O quebrado, o de outro tipo e o malformado, não.
    assert cursos_robo.endereco_de_site("https://docs.exemplo.pro/d/dia01")
    assert cursos_robo.endereco_de_site("http://exemplo.pro")
    for endereco in ("http://d/quebrado%20https:/docs.exemplo.pro/d/x", "mailto:time@exemplo.pro",
                     "javascript:void(0)", "ftp://exemplo.pro/arquivo", "https://[::1", "exemplo.pro/sem-o-http", ""):
        assert not cursos_robo.endereco_de_site(endereco), endereco


def test_o_endereco_do_link_vem_do_menu_do_chrome_sem_abrir_a_pagina():
    # Pedido do Rafael de 26/11/2026 ("sempre analisar os links"): o endereço de cada link vem antes, sem abrir nada. O
    # dedo segurado no link abre o menu do Chrome, e o "Copiar endereço do link" o põe na área de transferência.
    site = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True)
    site.copiado = "o que estava copiado antes"
    assert cursos_robo.endereco_do_link(site, (414, 1942), SEM_ESPERA["pausa"]) == "https://curto.exemplo.com/grupoDeTeste"
    assert site.menu_do_link is None and site.voltas_da_pagina == 0 and site.links_abertos == []
    # O dedo fica mais que o toque longo mais lento da acessibilidade do Android (1,5 s): o padrão do uiautomator2,
    # 0,5 s, não abriria o menu com ele.
    assert site.tempos_dos_toques_longos == [cursos_robo.DEDO_SEGURADO] and cursos_robo.DEDO_SEGURADO > 1.5


def test_o_menu_sem_a_copia_deixa_o_link_sem_o_endereco_e_a_aula_no_lugar():
    # Sem o "Copiar endereço do link" no menu, a tela vai a um caso (ao_falhar) e o menu sai pela tecla voltar, que só
    # é apertada com ele na tela: sem o menu, ela voltaria a página da aula.
    casos = []
    site = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True, sem_a_copia=True)
    assert cursos_robo.endereco_do_link(site, (414, 1942), SEM_ESPERA["pausa"], lambda: casos.append(True)) == ""
    assert casos == [True] and site.menu_do_link is None and site.voltas_da_pagina == 0
    fora_do_link = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True)
    assert cursos_robo.endereco_do_link(fora_do_link, (900, 600), SEM_ESPERA["pausa"]) == ""
    assert fora_do_link.teclas == [] and fora_do_link.voltas_da_pagina == 0


def test_a_pagina_do_link_e_guardada_sem_tocar_em_nada_e_a_aula_volta(bm, monkeypatch, tmp_path):
    # Cada link abre numa guia nova, pelo Android (o endereço nunca é escrito na barra da aula). A página dele é
    # guardada para o Claude ler, com as telas e os textos, rolando, sem nenhum toque nela, e a aula volta pela tecla
    # voltar, que fecha a guia (o Chrome volta à frente).
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    site = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True)
    ok, _resumo = cursos_robo.curso_no_explorar(site, "guardar", **SEM_ESPERA)
    (pasta,) = os.listdir(tmp_path / "aulas")
    pasta = os.path.join(tmp_path / "aulas", pasta)
    assert ok and site.links_abertos == ["https://curto.exemplo.com/grupoDeTeste"] and site.toques_fora == []
    assert site.pagina_do_link is None and site.na_frente == CHROME and site.barra_em_foco is False
    with open(os.path.join(pasta, "link_01.txt"), encoding="utf-8") as arquivo:
        texto = arquivo.read()
    assert texto.startswith("https://curto.exemplo.com/grupoDeTeste\n")
    assert "Texto do começo da página" in texto and "Rodapé da página" in texto
    # Só o que é da página: sem as notificações e a barra de status do celular, nem a barra do Chrome.
    pagina = texto.split("\n\n", 1)[1]
    assert "Notificação" not in pagina and "Bateria" not in pagina and "curto.exemplo.com/grupoDeTeste" not in pagina
    assert {"link_01_tela_01.jpg", "link_01_tela_02.jpg"} <= set(os.listdir(pasta))
    with open(os.path.join(pasta, "links.json"), encoding="utf-8") as arquivo:
        (link,) = json.load(arquivo)
    assert (link["texto"], link["telas"], link["app"], link["voltou"], link["problema"]) == (
        "Clique aqui e entre no grupo", 2, "chrome", True, "")
    with open(os.path.join(pasta, "texto.txt"), encoding="utf-8") as arquivo:
        assert "Clique aqui e entre no grupo: https://curto.exemplo.com/grupoDeTeste; 2 tela(s)" in arquivo.read()


def test_o_link_que_abre_o_telegram_fica_com_uma_tela_dele_sem_nenhum_toque(bm, monkeypatch, tmp_path):
    # O endereço curto que leva ao app do Telegram (o convite escrito por inteiro nem é aberto): uma tela dele, sem rolar
    # e sem tocar em nada (nunca o "Entrar no grupo" por conta própria), e a tecla voltar devolve o Chrome com a aula.
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    site = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True, app_do_telegram=True)
    ok, _resumo = cursos_robo.curso_no_explorar(site, "guardar", **SEM_ESPERA)
    (pasta,) = os.listdir(tmp_path / "aulas")
    with open(os.path.join(tmp_path / "aulas", pasta, "links.json"), encoding="utf-8") as arquivo:
        (link,) = json.load(arquivo)
    assert ok and (link["app"], link["telas"], link["voltou"]) == ("outro app", 1, True)
    assert site.toques_fora == [] and site.na_frente == CHROME
    with open(os.path.join(tmp_path / "aulas", pasta, "link_01.txt"), encoding="utf-8") as arquivo:
        texto = arquivo.read()
    assert "Grupo de teste" in texto and "Notificação" not in texto and "Bateria" not in texto


def _texto_do_link_com_carregamento(monkeypatch, tmp_path, leituras):
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    site = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True, carregando=leituras)
    ok, _resumo = cursos_robo.curso_no_explorar(site, "guardar", **SEM_ESPERA)
    (pasta,) = os.listdir(tmp_path / "aulas")
    with open(os.path.join(tmp_path / "aulas", pasta, "link_01.txt"), encoding="utf-8") as arquivo:
        texto = arquivo.read()
    assert ok and site.toques_fora == [] and site.na_frente == CHROME
    return texto


def test_a_pagina_do_link_e_lida_so_depois_de_parar_de_mudar(bm, monkeypatch, tmp_path):
    # O site que abre com uma tela de carregamento troca de texto alguns segundos depois de aparecer: lida logo, a
    # página ficava só com o "carregando", e a rolagem, sem nada mudar, parava ali.
    texto = _texto_do_link_com_carregamento(monkeypatch, tmp_path, 2)
    assert "Carregando" not in texto
    assert "Texto do começo da página" in texto and "Rodapé da página" in texto


def test_o_carregamento_mais_longo_que_a_espera_nao_perde_a_pagina(bm, monkeypatch, tmp_path):
    # O carregamento que passa da espera do começo: a rolagem que não muda nada lê a tela mais uma vez antes de parar,
    # e a página que chega depois é guardada (do ponto em que a rolagem estava), em vez de só o "carregando".
    texto = _texto_do_link_com_carregamento(monkeypatch, tmp_path, 4)
    assert "Rodapé da página" in texto


def test_a_pagina_do_link_sem_texto_na_leitura_da_tela_e_lida_na_foto(bm, monkeypatch, tmp_path):
    # A página de compra fora do ar de uma aula ficou 20 s sem nada dentro do WebView, e o texto guardado era só a
    # barra do Chrome. O texto vem da foto da tela, só da caixa da página, com a marca, e a rolagem segue pela foto.
    from PIL import Image
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    site, lidas = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True, link_sem_nos=True), []

    def ler(caminho):
        with Image.open(caminho) as imagem:
            lidas.append(imagem.size)
        return "Produto fora do ar" if site.tela_do_link == 0 else "Fim da página do link"
    monkeypatch.setattr(cursos_robo, "texto_da_tela", ler)
    ok, _resumo = cursos_robo.curso_no_explorar(site, "guardar", **SEM_ESPERA)
    (pasta,) = os.listdir(tmp_path / "aulas")
    pasta = os.path.join(tmp_path / "aulas", pasta)
    with open(os.path.join(pasta, "link_01.txt"), encoding="utf-8") as arquivo:
        pagina = arquivo.read().split("\n\n", 1)[1]
    assert ok and site.toques_fora == [] and site.na_frente == CHROME
    assert pagina == (f"{cursos_robo.MARCA_DA_FOTO} Produto fora do ar\n"
                      f"{cursos_robo.MARCA_DA_FOTO} Fim da página do link\n")
    # A caixa da página, sem a barra do Chrome nem a de status; a foto repetida do fim da página não fica.
    assert set(lidas) == {(1080, 2394 - 267)}
    assert {"link_01_tela_01.jpg", "link_01_tela_02.jpg"} <= set(os.listdir(pasta))
    assert "link_01_tela_03.jpg" not in os.listdir(pasta)
    with open(os.path.join(pasta, "links.json"), encoding="utf-8") as arquivo:
        (link,) = json.load(arquivo)
    assert (link["telas"], link["pela_foto"], link["linhas"]) == (2, 2, 2)
    with open(os.path.join(pasta, "texto.txt"), encoding="utf-8") as arquivo:
        assert "2 tela(s), 2 linha(s), texto lido na foto em 2 tela(s)" in arquivo.read()


NOVA_GUIA = ('<hierarchy><node class="android.widget.FrameLayout" package="com.android.chrome" bounds="[0,0][1080,2460]">'
             '<node text="Pesquise no Google ou digite um URL" resource-id="com.android.chrome:id/search_box_text" '
             'class="android.widget.EditText" package="com.android.chrome" bounds="[100,560][760,740]" />'
             '<node text="Uma notícia qualquer" resource-id="" class="android.widget.TextView" package="com.android.chrome" '
             'bounds="[60,1300][760,1500]" /></node></hierarchy>')


def test_a_pagina_de_nova_guia_nunca_e_lida_como_a_pagina_do_link(bm, monkeypatch, tmp_path):
    # As aulas 6 e 8 do curso 28 (01/01/2027): a guia do link fechou sozinha, e o robô leu seis telas das notícias da Nova guia do Chrome.
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    monkeypatch.setattr(cursos_robo, "_pagina_do_link_pronta", lambda d, pausa, pronta=None: (NOVA_GUIA, CHROME))
    site = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True)
    ok, _resumo = cursos_robo.curso_no_explorar(site, "guardar", **SEM_ESPERA)
    _pasta, link, texto = _o_link_da_aula(tmp_path)
    assert ok and (link["telas"], link["problema"]) == (0, cursos_robo.SEM_A_PAGINA_DO_LINK)
    assert "notícia" not in texto and site.toques_fora == []


@pytest.mark.parametrize("barra, porque", [
    ("affiliate.shopee.com.br/open_api", cursos_robo.SITE_DO_AFILIADO_DELE),
    ("https://affiliate.shopee.com.br", cursos_robo.SITE_DO_AFILIADO_DELE), ("docs.google.com/forms/d/abc", "formulário: nunca aberto"),
    ("exemplo.com/affiliate.shopee.com.br", "")])
def test_o_link_curto_que_acaba_na_conta_dele_nao_e_lido_nem_fotografado(bm, monkeypatch, tmp_path, barra, porque):
    # 01/01/2027, às 15h20: o link de uma aula abriu a página da chave da API da Shopee, já na conta do Rafael.
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    pagina = ('<hierarchy><node class="android.widget.FrameLayout" package="com.android.chrome" bounds="[0,0][1080,2460]">'
              f'<node text="{barra}" resource-id="com.android.chrome:id/url_bar" class="android.widget.EditText" '
              'package="com.android.chrome" bounds="[211,120][691,267]" />'
              '<node text="" resource-id="" class="android.webkit.WebView" package="com.android.chrome" bounds="[0,267][1080,2394]">'
              '<node text="Senha: 1234" resource-id="" class="android.widget.TextView" package="com.android.chrome" '
              'bounds="[60,1300][760,1500]" /></node></node></hierarchy>')
    monkeypatch.setattr(cursos_robo, "_pagina_do_link_pronta", lambda d, pausa, pronta=None: (pagina, CHROME))
    site = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True)
    ok, _resumo = cursos_robo.curso_no_explorar(site, "guardar", **SEM_ESPERA)
    pasta, link, texto = _o_link_da_aula(tmp_path)
    fotos = [nome for nome in os.listdir(pasta) if nome.startswith("link_01_tela")]
    assert ok and link["problema"] == porque and site.toques_fora == []
    assert (bool(fotos), "Senha" in texto) == (not porque, not porque)


def test_o_endereco_quebrado_na_pagina_fica_so_anotado(monkeypatch, tmp_path):
    # O link escrito errado pela professora, o "http://d/..." sem o nome de um site, com o endereço certo dentro dele: nunca é aberto.
    abertos = []
    monkeypatch.setattr(cursos_robo, "abrir_o_link", lambda d, endereco, *resto: abertos.append(endereco) or {"telas": 1, "linhas": 1})
    quebrado = "http://d/1abc%20https:/docs.exemplo.com/document/d/1abc?tab=t.1"
    feitos, porque = cursos_robo._abrir_os_links(None, str(tmp_path), [("", quebrado), ("aqui", "https://exemplo.com/aula")],
                                                 lambda s: None, lambda: "")
    assert abertos == ["https://exemplo.com/aula"] and porque == ""
    assert feitos[0]["problema"] == cursos_robo.LINK_QUEBRADO == cursos_robo.resumo_do_link(feitos[0])


def _o_link_da_aula(tmp_path):
    (pasta,) = os.listdir(tmp_path / "aulas")
    pasta = os.path.join(tmp_path / "aulas", pasta)
    with open(os.path.join(pasta, "links.json"), encoding="utf-8") as arquivo:
        (link,) = json.load(arquivo)
    with open(os.path.join(pasta, "link_01.txt"), encoding="utf-8") as arquivo:
        texto = arquivo.read()
    return pasta, link, texto


def test_o_link_que_so_baixa_um_arquivo_traz_o_arquivo_sem_ler_a_lista_de_transferencias(bm, monkeypatch, tmp_path):
    # Em 09/12/2026, o link da imagem do checklist do dia e os prints de um fluxo só baixavam o arquivo, e o Chrome
    # mostrava a lista de Transferências dele: a leitura pela foto guardava a lista dos baixados (com os nomes de
    # outros arquivos) no lugar de uma página. O arquivo vem ao servidor e sai do celular, nada da lista é lido, e a
    # tecla voltar devolve a aula.
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    lidas = []
    monkeypatch.setattr(cursos_robo, "texto_da_tela", lambda caminho: lidas.append(caminho) or "Transferências")
    site = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True, link_baixa=True)
    ok, _resumo = cursos_robo.curso_no_explorar(site, "guardar", **SEM_ESPERA)
    pasta, link, texto = _o_link_da_aula(tmp_path)
    assert ok and lidas == [] and site.toques_fora == [] and site.na_frente == CHROME and not site.transferencias
    assert (link["baixou"], link["telas"], link["voltou"], link["problema"]) == (True, 0, True, "")
    assert link["documento"] == {"nome": "documento_link_01.png", "bytes": 4096} and site.baixados == []
    assert texto.split("\n\n", 1)[1] == f"[{cursos_robo.SO_BAIXOU}]\n"
    assert "documento_link_01.png" in os.listdir(pasta)
    assert not [nome for nome in os.listdir(pasta) if nome.startswith("link_01_tela")]
    # A forma do que estava na pasta fica anotada; a foto da frente (a lista de Transferências), não, porque o arquivo
    # chegou.
    assert link["arquivos_vistos"] == [{"bytes": 4096, "oculto": False, "parcial": False, "extensao": ".png"}]
    assert (link["pagina_web"], link["aula_na_frente"]) == (False, False)
    assert "link_01_frente.jpg" not in os.listdir(pasta)
    with open(os.path.join(pasta, "texto.txt"), encoding="utf-8") as arquivo:
        assert cursos_robo.SO_BAIXOU in arquivo.read()
    # O arquivo que veio conta como o link lido inteiro: a aula seguinte com o mesmo link não o baixa de novo.
    assert cursos_robo._lido_inteiro({**link, "endereco": "https://curto.exemplo.com/grupoDeTeste"})


def test_o_link_tomado_por_download_sem_nada_chegar_anota_o_que_estava_na_pasta_e_a_frente(bm, monkeypatch, tmp_path):
    # Em 16/12/2026, quatro links (a aula 14 do curso 3 e as aulas 13, 14 e 19 do curso 4) ficaram como "só baixou um
    # arquivo, de 0 KB", sem a página lida e sem dizer o que fez o robô achar que era um download. A forma do que estava
    # na pasta Download (sem o nome), o que estava na frente, o porquê de nada ter chegado e a foto da frente ficam com
    # a aula, para a causa aparecer na próxima vez.
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    monkeypatch.setattr(cursos_robo, "texto_da_tela", lambda caminho: "")
    site = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True, link_baixa_vazio=True)
    ok, _resumo = cursos_robo.curso_no_explorar(site, "guardar", **SEM_ESPERA)
    pasta, link, _texto = _o_link_da_aula(tmp_path)
    assert ok and site.toques_fora == [] and site.na_frente == CHROME
    assert (link["baixou"], link["telas"], link["voltou"]) == (True, 0, True)
    assert link["documento"] == {"nome": "", "bytes": 0, "porque": "o documento não apareceu no celular"}
    assert link["arquivos_vistos"] == [{"bytes": 0, "oculto": True, "parcial": False, "extensao": ".bin"}]
    assert (link["pagina_web"], link["aula_na_frente"]) == (False, False)
    assert "link_01_frente.jpg" in os.listdir(pasta)
    with open(os.path.join(pasta, "texto.txt"), encoding="utf-8") as arquivo:
        resumo = arquivo.read()
    assert "arquivo de 0 KB (o documento não apareceu no celular)" in resumo
    assert "na pasta Download, 1 arquivo(s): 1 oculto(s), 0 parcial(is), 1 vazio(s), sem a página na frente" in resumo
    # Nada do nome do arquivo vai à aula.
    assert "pagina.bin" not in resumo and "pagina.bin" not in json.dumps(link)



def test_a_pagina_do_link_que_ainda_carrega_nao_vira_download_pela_propria_marca(bm, monkeypatch, tmp_path):
    # Em 18/12/2026, o link das configurações da conta de afiliada (aula 55 do curso 2) levou à página de login, que
    # ainda carregava, sem o WebView, e o find da pasta Download deu a própria marca (oculta, vazia e sem extensão)
    # como mais nova que ela mesma: o link ficou como "só baixou um arquivo, de 0 KB", sem a página lida. A marca fica
    # de fora, e a página é lida depois de carregar.
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    site = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True, marca_na_busca=True, sem_webview_no_link=3)
    ok, _resumo = cursos_robo.curso_no_explorar(site, "guardar", **SEM_ESPERA)
    pasta, link, texto = _o_link_da_aula(tmp_path)
    assert ok and site.toques_fora == [] and site.na_frente == CHROME
    assert (link["baixou"], link["voltou"], link["problema"]) == (False, True, "")
    assert link["telas"] >= 1 and "Texto do começo da página" in texto
    assert "arquivos_vistos" not in link and "link_01_frente.jpg" not in os.listdir(pasta)
    assert cursos_robo.SO_BAIXOU not in texto
    # O arquivo que chega de verdade continua contando, com a marca na mesma busca.
    celular = CelularDosBaixados([[(1700000100, 0, cursos_robo.MARCA_DO_CURSO),
                                   (1700000200, 10, "/sdcard/Download/.pending-1700-Outro.pdf")]])
    assert cursos_robo.formas_dos_arquivos(cursos_robo._arquivos_depois_da_marca(celular)) == [
        {"bytes": 10, "oculto": True, "parcial": False, "extensao": ".pdf"}]
    assert not cursos_robo.baixando_depois_da_marca(CelularDosBaixados([[(1700000100, 0, cursos_robo.MARCA_DO_CURSO)]]))

def test_as_formas_dos_arquivos_da_pasta_download_sao_so_numeros_e_formas():
    achados = [(1700000100, 0, "/sdcard/Download/.pending-1700-Nome do site.pdf"),
               (1700000200, 512, "/sdcard/Download/Planilha.xlsx.crdownload"),
               (1700000300, 99, "/sdcard/Download/sem extensao"), (1700000400, 7, "/sdcard/Download/x.extensaolonga")]
    assert cursos_robo.formas_dos_arquivos(achados) == [
        {"bytes": 0, "oculto": True, "parcial": False, "extensao": ".pdf"},
        {"bytes": 512, "oculto": False, "parcial": True, "extensao": ".xlsx"},
        {"bytes": 99, "oculto": False, "parcial": False, "extensao": ""},
        {"bytes": 7, "oculto": False, "parcial": False, "extensao": ""}]
    muitos = [(1700000000 + n, n, f"/sdcard/Download/a{n}.png") for n in range(9)]
    assert len(cursos_robo.formas_dos_arquivos(muitos)) == cursos_robo.ARQUIVOS_ANOTADOS
    assert cursos_robo.formas_em_palavras(cursos_robo.formas_dos_arquivos(achados)) == (
        "na pasta Download, 4 arquivo(s): 1 oculto(s), 1 parcial(is), 1 vazio(s)")


def test_a_janela_do_login_com_o_google_por_cima_do_link_sai_pela_tecla_voltar(bm, monkeypatch, tmp_path):
    # Em 08/12/2026, a janela do login com o Google (o "Continuar como") tampava a página de um link, e a rolagem
    # parou na 2ª tela. Ela sai pela tecla voltar, sem escolher nada (nunca o Continuar), e a página é lida inteira;
    # a tecla voltar nunca chega à página da aula.
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    site = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True, folha_no_link=True)
    ok, _resumo = cursos_robo.curso_no_explorar(site, "guardar", **SEM_ESPERA)
    _pasta, link, texto = _o_link_da_aula(tmp_path)
    assert ok and site.toques_fora == [] and site.na_frente == CHROME and site.voltas_da_pagina == 0
    assert not site.folha_aberta and "Texto do começo da página" in texto and "Rodapé da página" in texto
    assert (link["folhas"], link["telas"], link["voltou"], link["problema"]) == (1, 2, True, "")


def test_a_janela_baixar_de_novo_e_respondida_pelo_baixar_sem_voltar_a_pagina_da_aula(bm, monkeypatch, tmp_path):
    # Em 08/12/2026, o link da imagem do checklist do dia 7, já baixada antes numa aula refeita, abriu a janela
    # "Baixar o arquivo novamente?" do Chrome por cima da aula, e o arquivo não veio. O robô toca só no Baixar (como
    # no Continuar da "Abrir PDF?", P346 2), nunca no Cancelar; o arquivo vem, e a aula, que ficou na frente, não leva
    # a tecla voltar (voltaria a página dela).
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    lidas = []
    monkeypatch.setattr(cursos_robo, "texto_da_tela", lambda caminho: lidas.append(caminho) or "")
    site = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True, baixar_de_novo=True)
    ok, _resumo = cursos_robo.curso_no_explorar(site, "guardar", **SEM_ESPERA)
    _pasta, link, _texto = _o_link_da_aula(tmp_path)
    assert ok and site.botoes_de_novo == ["baixar"] and site.voltas_da_pagina == 0 and lidas == []
    assert (link["de_novo"], link["baixou"], link["telas"], link["voltou"]) == (True, True, 0, True)
    assert link["documento"] == {"nome": "documento_link_01.png", "bytes": 4096} and site.baixados == []


def test_a_janela_baixar_de_novo_e_reconhecida_so_pelo_titulo_e_pelo_botao_positivo():
    janela = ('<hierarchy rotation="0"><node class="android.widget.TextView" resource-id="com.android.chrome:id/title" '
              'text="Baixar o arquivo novamente?" bounds="[90,1070][990,1155]" /><node class="android.widget.Button" '
              'resource-id="com.android.chrome:id/negative_button" text="Cancelar" bounds="[528,1323][759,1449]" />'
              '<node class="android.widget.Button" resource-id="com.android.chrome:id/positive_button" text="Baixar" '
              'bounds="[780,1323][1011,1449]" /></hierarchy>')
    assert cursos_robo.janela_do_baixar_de_novo(janela) == {"baixar": (895, 1386)}
    # Sem o botão positivo com o rótulo do Baixar, a janela fica sem toque (sai pela tecla voltar).
    assert cursos_robo.janela_do_baixar_de_novo(janela.replace('text="Baixar"', 'text="Abrir"')) == {"baixar": None}
    assert cursos_robo.janela_do_baixar_de_novo(janela.replace("novamente?", "agora?")) is None


def test_o_baixar_de_novo_so_e_tocado_com_a_janela_parada_e_o_arquivo_que_chega_tarde_e_esperado(
        bm, monkeypatch, tmp_path):
    # Em 18/12/2026, a mesma imagem do checklist do dia 7, numa regravação: o Baixar foi tocado na 1ª leitura em que a
    # janela apareceu, o arquivo nunca chegou, e a lista de Transferências do Chrome, na frente, foi lida pela foto
    # como a página do link. O Baixar só é tocado com a janela parada (nenhum toque com ela se mexendo), o arquivo que
    # chega tarde é esperado com a lista na frente, nada da lista é lido, e as fotos da causa saem com o arquivo.
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    lidas = []
    monkeypatch.setattr(cursos_robo, "texto_da_tela", lambda caminho: lidas.append(caminho) or "Transferências")
    site = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True, baixar_de_novo=True, janela_se_mexe=2,
                       transferencias_no_baixar=True, arquivo_atrasado=4)
    ok, _resumo = cursos_robo.curso_no_explorar(site, "guardar", **SEM_ESPERA)
    pasta, link, texto = _o_link_da_aula(tmp_path)
    assert ok and site.toques_fora_da_janela == [] and site.botoes_de_novo == ["baixar"] and lidas == []
    assert (link["de_novo"], link["baixou"], link["nao_veio"], link["telas"], link["voltou"]) == (True, True, False, 0,
                                                                                                  True)
    assert link["documento"] == {"nome": "documento_link_01.png", "bytes": 4096} and site.baixados == []
    assert f"[{cursos_robo.SO_BAIXOU}]" in texto and len(site.links_abertos) == 1 and not site.transferencias
    assert not any(nome.startswith("link_01_") and nome.endswith(".jpg") for nome in os.listdir(pasta))


def test_o_arquivo_que_nao_vem_depois_do_baixar_de_novo_abre_o_link_mais_uma_vez_e_a_lista_nao_e_lida(
        bm, monkeypatch, tmp_path):
    # O Baixar parado que não baixa nada: o link é aberto de novo uma vez e a janela, respondida de novo; sem o
    # arquivo, a lista de Transferências na frente nunca é lida, o link_NN.txt diz que o arquivo não veio, a tecla
    # voltar devolve a aula, e a foto da janela e a da frente ficam para a causa.
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    lidas = []
    monkeypatch.setattr(cursos_robo, "texto_da_tela", lambda caminho: lidas.append(caminho) or "Transferências")
    site = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True, baixar_de_novo=True, transferencias_no_baixar=True,
                       baixar_nao_baixa=True)
    ok, _resumo = cursos_robo.curso_no_explorar(site, "guardar", **SEM_ESPERA)
    pasta, link, texto = _o_link_da_aula(tmp_path)
    assert ok and site.botoes_de_novo == ["baixar", "baixar"] and len(site.links_abertos) == 2 and lidas == []
    assert (link["de_novo"], link["baixou"], link["nao_veio"], link["telas"], link["voltou"],
            link["documento"]) == (True, False, True, 0, True, None)
    assert link["respostas_de_novo"] == ["baixar", "baixar"] and f"[{cursos_robo.NAO_VEIO}]" in texto
    assert not site.transferencias and site.na_frente == CHROME
    assert {"link_01_de_novo.jpg", "link_01_frente.jpg"} <= set(os.listdir(pasta))
    resumo = cursos_robo.resumo_do_link(link)
    assert cursos_robo.NAO_VEIO in resumo and "Baixar tocado 2 vezes" in resumo
    assert cursos_robo.SO_BAIXOU not in resumo


def test_a_lista_de_transferencias_na_frente_espera_o_arquivo_e_nunca_e_lida_como_a_pagina(bm, monkeypatch, tmp_path):
    # O link que só baixa, com o arquivo chegando depois da espera da página: a lista de Transferências na frente
    # espera o arquivo (ESPERA_DO_ARQUIVO_DO_LINK) e nunca é lida; o arquivo que não chega deixa o link sem leitura,
    # com o NAO_VEIO.
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    lidas = []
    monkeypatch.setattr(cursos_robo, "texto_da_tela", lambda caminho: lidas.append(caminho) or "Transferências")
    site = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True, link_baixa=True, arquivo_atrasado=12)
    ok, _resumo = cursos_robo.curso_no_explorar(site, "guardar", **SEM_ESPERA)
    _pasta, link, texto = _o_link_da_aula(tmp_path)
    assert ok and lidas == [] and (link["baixou"], link["nao_veio"], link["telas"]) == (True, False, 0)
    assert link["documento"] == {"nome": "documento_link_01.png", "bytes": 4096} and f"[{cursos_robo.SO_BAIXOU}]" in texto
    shutil.rmtree(tmp_path / "aulas")
    site = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True, link_baixa=True, arquivo_atrasado=1000)
    ok, _resumo = cursos_robo.curso_no_explorar(site, "guardar", **SEM_ESPERA)
    _pasta, link, texto = _o_link_da_aula(tmp_path)
    assert ok and lidas == [] and (link["baixou"], link["nao_veio"], link["telas"], link["documento"]) == (
        False, True, 0, None)
    assert f"[{cursos_robo.NAO_VEIO}]" in texto and link["voltou"] and not site.transferencias


def test_a_lista_de_transferencias_e_reconhecida_pelo_titulo_sem_a_pagina():
    lista = ('<hierarchy rotation="0"><node class="android.widget.TextView" resource-id="" text="Transferências" '
             'bounds="[30,100][400,180]" /><node class="android.widget.TextView" text="Usando 270 MB de 240 GB" '
             'bounds="[30,200][600,240]" /></hierarchy>')
    assert cursos_robo.lista_de_transferencias(lista)
    assert cursos_robo.lista_de_transferencias(lista.replace("Transferências", "Downloads"))
    # Com a página da internet (o WebView), o título é de um site, não da lista do Chrome.
    com_a_pagina = lista.replace("</hierarchy>", '<node class="android.webkit.WebView" bounds="[0,267][1080,2394]" />'
                                                 "</hierarchy>")
    assert not cursos_robo.lista_de_transferencias(com_a_pagina)
    assert not cursos_robo.lista_de_transferencias(lista.replace("Transferências", "Transferências de hoje"))


def test_os_avisos_que_tampam_a_pagina_do_link_sao_fechados_e_nada_mais(bm, monkeypatch, tmp_path):
    # P305 1 (26/11/2026, "mas pode aceitar os cookies"): a página do mapa mental veio tampada pela propaganda do app
    # do site e pelo aviso de cookies. O robô toca só no Fechar da propaganda e no Aceitar dos cookies, e a página
    # aparece; o Baixar do app, o Rejeitar e o resto da página ficam sem toque.
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    site = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True, avisos_no_link="cookies")
    ok, resumo = cursos_robo.curso_no_explorar(site, "guardar", **SEM_ESPERA)
    (pasta,) = os.listdir(tmp_path / "aulas")
    with open(os.path.join(tmp_path / "aulas", pasta, "link_01.txt"), encoding="utf-8") as arquivo:
        texto = arquivo.read()
    with open(os.path.join(tmp_path / "aulas", pasta, "links.json"), encoding="utf-8") as arquivo:
        (link,) = json.load(arquivo)
    assert ok and sorted(site.avisos_fechados) == ["Aceitar todos", "Fechar"] and site.toques_fora == []
    assert "Texto do começo da página" in texto and "Rodapé da página" in texto and link["avisos"] == 2
    with open(os.path.join(tmp_path / "aulas", pasta, "texto.txt"), encoding="utf-8") as arquivo:
        assert "2 aviso(s) fechado(s)" in arquivo.read()


def test_so_os_botoes_dos_avisos_de_dentro_da_pagina_e_o_aceitar_so_com_cookie():
    # O Aceitar sem a palavra cookie na página (uns termos, uma compra) nunca é tocado, nem o Fechar fora da página do
    # Chrome (a barra, o sistema); só o rótulo inteiro conta ("Fechar pedido" não é o Fechar de um aviso).
    def tela(*nos, cookie=True):
        aviso = ('<node class="android.widget.TextView" text="Usamos cookies." content-desc="" '
                 'bounds="[60,2000][1020,2080]" />' if cookie else "")
        botoes = "".join(f'<node class="android.widget.Button" clickable="true" text="{texto}" content-desc="" '
                         f'bounds="{caixa}" />' for texto, caixa in nos)
        return ('<hierarchy><node class="android.widget.ImageButton" clickable="true" text="" content-desc="Fechar" '
                'bounds="[0,120][120,267]" /><node class="android.webkit.WebView" text="" content-desc="" '
                f'bounds="[0,267][1080,2394]">{aviso}{botoes}</node></hierarchy>')
    com_cookie = tela(("Aceitar todos", "[560,2150][1020,2250]"), ("Rejeitar todos", "[60,2150][520,2250]"),
                      ("Fechar pedido", "[60,900][520,980]"))
    assert cursos_robo.avisos_que_tampam(com_cookie) == [("Aceitar todos", (790, 2200))]
    sem_cookie = tela(("Aceitar todos", "[560,2150][1020,2250]"), cookie=False)
    assert cursos_robo.avisos_que_tampam(sem_cookie) == []
    so_o_fechar = tela(("Fechar", "[940,320][1020,400]"), cookie=False)
    assert cursos_robo.avisos_que_tampam(so_o_fechar) == [("Fechar", (980, 360))]
    assert cursos_robo.avisos_que_tampam("") == []


def test_a_propaganda_do_app_sai_pelo_agora_nao_e_o_usar_o_app_nunca_e_tocado():
    # A propaganda do app por cima do documento do Google (29/11/2026) não tem o Fechar: ela sai pelo "Agora não", o
    # fechar dela (P305 1), em qualquer caixa de letra e só com a palavra app (ou aplicativo) na página; o "Usar o app"
    # nunca é tocado.
    def tela(*nos):
        botoes = "".join(f'<node class="android.widget.{classe}" clickable="{str(classe == "Button").lower()}" '
                         f'text="{texto}" content-desc="" bounds="{caixa}" />' for classe, texto, caixa in nos)
        return ('<hierarchy><node class="android.webkit.WebView" text="" content-desc="" '
                f'bounds="[0,267][1080,2394]">{botoes}</node></hierarchy>')
    assert cursos_robo.avisos_que_tampam(tela(*NOS_DOS_AVISOS["documentos"])) == [("AGORA NÃO", (290, 2035))]
    aplicativo = tela(("TextView", "Baixe o aplicativo.", "[60,1640][1020,1720]"),
                      ("Button", "Agora não", "[100,1990][480,2080]"))
    assert cursos_robo.avisos_que_tampam(aplicativo) == [("Agora não", (290, 2035))]
    # O "Agora não" sem a palavra na página (uma pergunta do site) não é o de uma propaganda do app: fica sem toque.
    pergunta = tela(("TextView", "Quer receber as novidades?", "[60,1640][1020,1720]"),
                    ("Button", "Agora não", "[100,1990][480,2080]"))
    assert cursos_robo.avisos_que_tampam(pergunta) == []


def test_so_o_documento_do_google_e_lido_todo_na_foto():
    for endereco in ("https://docs.google.com/document/d/teste/edit", "https://docs.google.com/spreadsheets/d/x",
                     "http://docs.google.com/presentation/d/y/edit"):
        assert cursos_robo.DOCUMENTO_DESENHADO.match(endereco), endereco
    for endereco in ("https://docs.google.com/forms/d/z/viewform", "https://docs.exemplo.pro/document/d/teste",
                     "https://exemplo.pro/?u=https://docs.google.com/document/d/teste"):
        assert not cursos_robo.DOCUMENTO_DESENHADO.match(endereco), endereco


def test_o_documento_do_google_do_link_e_lido_na_foto_ate_o_fim(bm, monkeypatch, tmp_path):
    # Na aula 6 do curso 5 (pacote de 29/11/2026), o link de dentro do documento da aula abriu um documento do Google,
    # e só a propaganda do app dele foi lida: ela tampava a página, com o "Agora não" no lugar do Fechar, e o documento
    # desenha o texto, sem nenhum nó à leitura da tela. A propaganda sai pelo "Agora não" (P305 1), o "Usar o app"
    # nunca é tocado, e cada tela do documento é lida na foto até o fim, rolando sem o embalo.
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    monkeypatch.setattr(cursos_robo, "TELAS_DO_DOCUMENTO", 10)
    site = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True, telas_do_documento=3)
    site.conteudo_do_pdf = _pdf_com_links(b"https://docs.google.com/document/d/teste/edit")
    monkeypatch.setattr(cursos_robo, "texto_da_tela",
                        lambda caminho: f"Parte {site.tela_do_link + 1} do documento" if site.no_documento else "")
    ok, _resumo = cursos_robo.curso_no_explorar(site, "guardar", **SEM_ESPERA)
    assert ok and site.avisos_fechados == ["AGORA NÃO"] and site.toques_fora == [] and site.na_frente == CHROME
    assert site.links_abertos == ["https://curto.exemplo.com/grupoDeTeste", "https://docs.google.com/document/d/teste/edit"]
    (pasta,) = os.listdir(tmp_path / "aulas")
    pasta = os.path.join(tmp_path / "aulas", pasta)
    with open(os.path.join(pasta, "link_02.txt"), encoding="utf-8") as arquivo:
        pagina = arquivo.read().split("\n\n", 1)[1]
    assert pagina == "".join(f"{cursos_robo.MARCA_DA_FOTO} Parte {n} do documento\n" for n in (1, 2, 3))
    with open(os.path.join(pasta, "links.json"), encoding="utf-8") as arquivo:
        documento = json.load(arquivo)[1]
    assert (documento["telas"], documento["pela_foto"], documento["avisos"]) == (3, 3, 1)
    assert documento["fechados"] == ["AGORA NÃO"]
    # O dedo para antes de sair da tela (arrastar_sem_embalo): o embalo passaria direto por um pedaço do documento.
    # Uma rolagem para cada tela e, no fim, a que não muda nada e a do dedo noutro lugar (DEDO_DE_NOVO).
    assert len(site.rolagens_do_documento) == 4
    assert [rolagem[3] + cursos_robo.PASSO_DEVAGAR for rolagem in site.rolagens_do_documento] == [
        900, 900, 900, cursos_robo.DEDO_DE_NOVO[2]]
    assert {f"link_02_tela_0{n}.jpg" for n in (1, 2, 3)} <= set(os.listdir(pasta))
    assert "link_02_tela_04.jpg" not in os.listdir(pasta)
    # Lido até o fim (a tela que não muda mais), o resumo não diz que faltou nada.
    assert not documento.get("pelo_endereco") and "pelo endereço" not in cursos_robo.resumo_do_link(documento)


def test_o_documento_do_google_que_nao_acaba_fica_para_o_claude_ler_pelo_endereco(bm, monkeypatch, tmp_path):
    # Na aula 3 do curso 28 (01/01/2027), a dica das guias por cima do documento se mexia sozinha: cada foto saía diferente da
    # anterior, e a leitura foi às 200 telas, 17 minutos sem sair da 2ª. O robô guarda as primeiras, e o endereço vai no pacote.
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    site = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True, telas_do_documento=2)
    site.conteudo_do_pdf = _pdf_com_links(b"https://docs.google.com/document/d/teste/edit")
    fotos = []
    monkeypatch.setattr(cursos_robo, "texto_da_tela",
                        lambda caminho: fotos.append(caminho) or f"A dica se mexe {len(fotos)}" if site.no_documento else "")
    ok, _resumo = cursos_robo.curso_no_explorar(site, "guardar", **SEM_ESPERA)
    (pasta,) = os.listdir(tmp_path / "aulas")
    with open(os.path.join(tmp_path / "aulas", pasta, "links.json"), encoding="utf-8") as arquivo:
        documento = json.load(arquivo)[1]
    assert ok and documento["telas"] == cursos_robo.TELAS_DO_DOCUMENTO == 3 and len(fotos) == 3
    assert documento["pelo_endereco"] is True and not documento.get("no_limite")
    assert documento["endereco"] == "https://docs.google.com/document/d/teste/edit"
    assert "3 tela(s), o documento inteiro, o Claude lê pelo endereço" in cursos_robo.resumo_do_link(documento)
    assert cursos_robo._lido_inteiro(documento)                         # nas aulas seguintes, o mesmo link não abre de novo


def test_o_guia_da_aula_e_lido_ate_o_fim_e_a_pagina_de_outro_site_diz_que_continua(bm, monkeypatch, tmp_path):
    # Nas aulas do curso 37 (28/12/2026), o guia que o professor escreveu tem cinco etapas, e as 6 telas acabavam na 2ª, com o resumo
    # dizendo "já lido inteiro" nas aulas seguintes: o guia vai até o fim, e a página de outro site, que para nas telas dela, diz isso.
    monkeypatch.setattr(cursos_robo, "TELAS_DO_LINK", 1)
    lidos = {}
    for aula, endereco in enumerate(("https://claude.ai/artifact/teste", "https://exemplo.pro/produto"), 8):
        monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / f"aulas{aula}"))
        site = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True)
        site.conteudo_do_pdf = _pdf_com_links(endereco.encode())
        pasta, _info = cursos_robo.guardar_a_aula_sem_video(site, 5, aula, **SEM_ESPERA)
        with open(os.path.join(pasta, "links.json"), encoding="utf-8") as arquivo:
            lidos[endereco] = json.load(arquivo)[1]
        with open(os.path.join(pasta, "link_02.txt"), encoding="utf-8") as arquivo:
            assert ("Rodapé da página" in arquivo.read()) == ("claude.ai" in endereco)
    guia, outro = lidos.values()
    assert guia["telas"] == 2 and not guia.get("continua") and not guia.get("no_limite")
    assert outro["telas"] == 1 and cursos_robo.resumo_do_link(outro).endswith("a página pode continuar depois da última tela")
    for endereco in ("https://claude.ai/public/artifacts/abc", "https://professor.notion.site/Guia-123", "https://www.notion.so/Guia-123"):
        assert cursos_robo.GUIA_DA_AULA.match(endereco), endereco
    for endereco in ("https://claude.com/download", "https://claude.ai/new", "https://exemplo.pro/?u=https://claude.ai/artifact/x"):
        assert not cursos_robo.GUIA_DA_AULA.match(endereco), endereco


def test_o_guia_que_para_no_meio_segue_com_o_dedo_noutro_lugar(bm, monkeypatch, tmp_path):
    # O guia da aula 37:19 (28/12/2026) parou no 2º dos 41 cartões: a rolagem pelo meio da tela não mudou nada em duas leituras, e a
    # leitura tomou a tela parada pelo fim da página, sem dizer nada. O dedo tenta de novo, noutro lugar, antes de a página acabar.
    class GuiaQuePara(SiteDoCurso):
        def swipe(self, x1, y1, x2, y2, duracao=None):
            if self.pagina_do_link and x1 == 540:
                self.rolagens.append((x1, y1, x2, y2))
                return
            super().swipe(x1, y1, x2, y2, duracao)
    lidos = {}
    for aula, classe in enumerate((GuiaQuePara, SiteDoCurso), 19):
        monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / f"aulas{aula}"))
        site = classe([AULA_DE_DOCUMENTO], no_alto=True)
        site.conteudo_do_pdf = _pdf_com_links(b"https://claude.ai/artifact/teste%d" % aula)
        pasta, _info = cursos_robo.guardar_a_aula_sem_video(site, 5, aula, **SEM_ESPERA)
        with open(os.path.join(pasta, "links.json"), encoding="utf-8") as arquivo:
            lidos[classe] = json.load(arquivo)[1]
        with open(os.path.join(pasta, "link_02.txt"), encoding="utf-8") as arquivo:
            assert "Rodapé da página" in arquivo.read()
        assert site.toques_fora == []
    assert (lidos[GuiaQuePara]["telas"], lidos[GuiaQuePara]["parou_no_meio"]) == (2, 1)
    assert "parou no meio 1 vez(es)" in cursos_robo.resumo_do_link(lidos[GuiaQuePara])
    # A página que acaba de verdade não diz nada disso.
    assert (lidos[SiteDoCurso]["telas"], lidos[SiteDoCurso]["parou_no_meio"]) == (2, 0)
    assert "parou no meio" not in cursos_robo.resumo_do_link(lidos[SiteDoCurso])


def test_o_guia_da_aula_so_conta_como_lido_com_a_leitura_que_chegou_ao_fim(bm, monkeypatch, tmp_path):
    # As leituras de antes, de 6 telas, seguem na memória dos links por 7 dias: elas valem para as páginas dos outros sites, e não para
    # o guia, que é lido de novo, agora inteiro.
    import db
    guia, outro = "https://claude.ai/artifact/teste", "https://exemplo.pro/produto"
    antes = {"curso": 37, "aula": 24, "em": cursos_robo._texto(cursos_robo._agora(None)), "telas": 6, "linhas": 90}
    db.salvar_config(cursos_robo.CHAVE_DOS_LINKS_LIDOS, {cursos_robo.marca_do_link(endereco): antes for endereco in (guia, outro)})
    abertos = []
    monkeypatch.setattr(cursos_robo, "abrir_o_link", lambda _d, endereco, *_: abertos.append(endereco) or {"telas": 30, "voltou": True})
    os.makedirs(tmp_path / "aula")
    achados = [("Guia", guia), ("Produto", outro)]
    itens, _porque = cursos_robo._abrir_os_links(None, str(tmp_path / "aula"), achados, lambda _s: None, lambda: "", memoria=True)
    assert abertos == [guia] and itens[1]["ja_lido"]["aula"] == 24
    with open(tmp_path / "aula" / "links.json", "w", encoding="utf-8") as saida:
        json.dump(itens, saida)
    assert cursos_robo.guardar_os_links_lidos(str(tmp_path / "aula"), 37, 26) == 1
    cursos_robo._abrir_os_links(None, str(tmp_path / "aula"), achados, lambda _s: None, lambda: "", memoria=True)
    assert abertos == [guia]


def test_o_video_curto_do_youtube_do_link_fica_so_na_1a_tela(bm, monkeypatch, tmp_path):
    # O vídeo curto do YouTube troca de vídeo a cada rolagem: rolar a página dele abria os curtos de outros canais,
    # sem nada a ver com a aula. Dele, só a 1ª tela, sem rolar.
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    site = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True)
    site.conteudo_do_pdf = _pdf_com_links(b"https://youtube.com/shorts/teste")
    ok, _resumo = cursos_robo.curso_no_explorar(site, "guardar", **SEM_ESPERA)
    (pasta,) = os.listdir(tmp_path / "aulas")
    pasta = os.path.join(tmp_path / "aulas", pasta)
    with open(os.path.join(pasta, "links.json"), encoding="utf-8") as arquivo:
        curto = json.load(arquivo)[1]
    with open(os.path.join(pasta, "link_02.txt"), encoding="utf-8") as arquivo:
        pagina = arquivo.read()
    assert ok and site.links_abertos[-1] == "https://youtube.com/shorts/teste" and curto["telas"] == 1
    assert "Texto do começo da página" in pagina and "Texto do fim da página" not in pagina
    assert cursos_robo.CURTO_DO_YOUTUBE.match("https://m.youtube.com/shorts/abc")
    assert not cursos_robo.CURTO_DO_YOUTUBE.match("https://youtu.be/abc")


def _guardar_a_aula_com_o_mapa(monkeypatch, tmp_path, **opcoes):
    """A aula de documento guardada (o passo curso:guardar) com o link num mapa mental: (ok, site, pasta, link)."""
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    site = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True, **opcoes)
    ok, _resumo = cursos_robo.curso_no_explorar(site, "guardar", **SEM_ESPERA)
    (pasta,) = os.listdir(tmp_path / "aulas")
    pasta = os.path.join(tmp_path / "aulas", pasta)
    with open(os.path.join(pasta, "links.json"), encoding="utf-8") as arquivo:
        links = json.load(arquivo)
    return ok, site, pasta, next(link for link in links if link.get("mapa"))


def test_o_mapa_mental_do_link_e_lido_pela_vista_em_lista_do_proprio_mapa(bm, monkeypatch, tmp_path):
    # P306 1 (26/11/2026): o mapa mental da aula 4 do curso 4 era maior que a tela (só o título e os números dos
    # tópicos apareciam). O robô toca na Vista do mapa e escolhe a vista em lista que o menu traz: o texto dos tópicos
    # vem inteiro, rolando a lista. O título do site com a palavra lista e o Organograma do menu ficam sem toque, e o
    # zoom e o arrasto não são usados.
    ok, site, pasta, link = _guardar_a_aula_com_o_mapa(monkeypatch, tmp_path, mapa_no_link="lista",
                                                       avisos_no_link="cookies")
    with open(os.path.join(pasta, "link_01.txt"), encoding="utf-8") as arquivo:
        texto = arquivo.read()
    assert ok and site.toques_fora == [] and site.zooms == [] and site.arrastos_do_mapa == []
    assert "1. Tópico um do mapa" in texto and "3. Tópico três do mapa" in texto and "Fim do mapa" in texto
    assert link["mapa"]["vista"] == "lista" and link["mapa"]["opcoes"] == ["Vista de esboço", "Organograma"]
    assert sorted(link["fechados"]) == ["Aceitar todos", "Fechar"] and link["avisos"] == 2
    assert os.path.exists(os.path.join(pasta, "link_01_menu.jpg"))
    with open(os.path.join(pasta, "texto.txt"), encoding="utf-8") as arquivo:
        assert "mapa mental na vista em lista" in arquivo.read()


def test_sem_a_vista_em_lista_o_mapa_vai_em_partes_com_o_zoom_menor(bm, monkeypatch, tmp_path):
    # Sem a lista no menu, ele fecha pelo mesmo botão, o menos do zoom vai até 60% e o mapa é arrastado pelo meio
    # (longe do alto e do pé da página), com um print de cada parte no tamanho inteiro da tela: o meio, a direita, a
    # esquerda, embaixo e em cima. O mais do zoom e o Organograma nunca são tocados.
    from PIL import Image
    ok, site, pasta, link = _guardar_a_aula_com_o_mapa(monkeypatch, tmp_path, mapa_no_link="sem lista")
    assert ok and site.toques_fora == [] and site.zooms == [80, 60] and not site.menu_do_mapa
    assert site.toques.count((190, 2270)) == 2 and (500, 2270) not in site.toques
    assert link["mapa"] == {"vista": "zoom", "opcoes": ["Organograma"], "zoom": "100% → 60%", "partes": 5}
    assert len(site.arrastos_do_mapa) == 7
    assert all(150 <= x <= 930 and 700 <= y <= 1900 for x1, y1, x2, y2 in site.arrastos_do_mapa
               for x, y in ((x1, y1), (x2, y2)))
    for parte in range(1, 6):
        with Image.open(os.path.join(pasta, f"link_01_mapa_{parte:02d}.jpg")) as imagem:
            assert imagem.size == (1080, 2400)
    with open(os.path.join(pasta, "texto.txt"), encoding="utf-8") as arquivo:
        assert "mapa mental em 5 parte(s), zoom 100% → 60%" in arquivo.read()


def test_a_vista_que_ja_vem_em_texto_nao_ganha_outro_toque(bm, monkeypatch, tmp_path):
    # O toque na Vista do mapa que já mostra os tópicos em texto (sem menu) basta: nenhum outro toque, para nunca
    # tocar num tópico com a palavra lista tomado por opção do menu.
    ok, site, pasta, link = _guardar_a_aula_com_o_mapa(monkeypatch, tmp_path, mapa_no_link="direta")
    with open(os.path.join(pasta, "link_01.txt"), encoding="utf-8") as arquivo:
        texto = arquivo.read()
    assert ok and site.toques_fora == [] and site.toques.count((190, 2270)) == 1 and site.zooms == []
    assert link["mapa"] == {"vista": "lista", "opcoes": [], "zoom": "", "partes": 0}
    assert "Tópico 9 do mapa" in texto and "Fim do mapa" in texto


def test_sem_o_numero_do_zoom_o_menos_e_tocado_so_duas_vezes(bm, monkeypatch, tmp_path):
    # Sem o número do zoom na tela, não dá para saber onde parar: o menos é tocado só duas vezes, e o mapa vai em
    # partes do mesmo jeito.
    ok, site, _pasta, link = _guardar_a_aula_com_o_mapa(monkeypatch, tmp_path, mapa_no_link="sem número")
    assert ok and site.toques_fora == [] and len(site.zooms) == 2
    assert link["mapa"] == {"vista": "zoom", "opcoes": ["Organograma"], "zoom": "", "partes": 5}


def _guardar_a_aula_com_o_mapa_na_foto(monkeypatch, tmp_path, **opcoes):
    """
    A aula de documento guardada com o link num mapa mental e o leitor da foto falso (a propaganda do app que só a
    foto mostra, PROPAGANDA_NA_FOTO): (ok, site, pasta, o 1º link).
    """
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    site = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True, **opcoes)
    monkeypatch.setattr(cursos_robo, "linhas_da_foto",
                        lambda imagem: PROPAGANDA_NA_FOTO[site.propaganda_na_foto] if site.propaganda_aberta else [])
    ok, _resumo = cursos_robo.curso_no_explorar(site, "guardar", **SEM_ESPERA)
    (pasta,) = os.listdir(tmp_path / "aulas")
    pasta = os.path.join(tmp_path / "aulas", pasta)
    with open(os.path.join(pasta, "links.json"), encoding="utf-8") as arquivo:
        return ok, site, pasta, json.load(arquivo)[0]


def test_o_mapa_mental_que_carrega_depois_da_1a_leitura_e_lido_na_tela_seguinte(bm, monkeypatch, tmp_path):
    # Aula 325 do curso 7 (12/12/2026): a tela de espera do site de mapas mentais ficou parada mais que a espera da
    # página, e o mapa só terminou de carregar depois da 1ª leitura; conferido só uma vez, antes dela, ele nunca era
    # lido. Conferido a cada tela, ele é lido na vista em lista quando chega, sem nenhum toque fora dos botões dele.
    ok, site, pasta, link = _guardar_a_aula_com_o_mapa_na_foto(monkeypatch, tmp_path, mapa_no_link="lista",
                                                              carregando=5)
    with open(os.path.join(pasta, "link_01.txt"), encoding="utf-8") as arquivo:
        texto = arquivo.read()
    assert ok and site.toques_fora == [] and site.zooms == []
    assert link["mapa"]["vista"] == "lista" and "Carregando o mapa…" in texto
    assert "1. Tópico um do mapa" in texto and "Fim do mapa" in texto
    assert cursos_robo._lido_inteiro(link)


def test_a_propaganda_do_app_que_so_a_foto_mostra_sai_pelo_continuar_antes_do_mapa(bm, monkeypatch, tmp_path):
    # Por cima do mapa da aula 325, a propaganda do app do site ("É melhor com o aplicativo", com o Baixar e o
    # Continuar) não aparecia à leitura da tela, e o toque na Vista do mapa cairia nela. Lida na foto, ela sai pelo
    # Continuar (a volta ao site; P305 1), e só depois o mapa é tocado. O Baixar do app nunca é tocado.
    ok, site, pasta, link = _guardar_a_aula_com_o_mapa_na_foto(monkeypatch, tmp_path, mapa_no_link="lista",
                                                              propaganda_na_foto="continuar")
    with open(os.path.join(pasta, "link_01.txt"), encoding="utf-8") as arquivo:
        texto = arquivo.read()
    assert ok and site.toques_fora == [] and not site.propaganda_aberta and (540, 2050) not in site.toques
    assert link["fechados"] == [cursos_robo.CONTINUAR_PELA_FOTO] and link["avisos"] == 1
    assert link["mapa"]["vista"] == "lista" and "Fim do mapa" in texto and not link.get("propaganda_por_cima")


def test_sem_o_continuar_na_foto_nada_e_tocado_e_o_link_nao_conta_como_lido(bm, monkeypatch, tmp_path):
    # A propaganda só com o botão do app: nenhum toque (nem nela, nem no mapa por baixo); o link fica marcado, o resumo
    # diz o porquê, e ele não entra na memória dos links lidos, para ser lido de novo noutra aula.
    ok, site, _pasta, link = _guardar_a_aula_com_o_mapa_na_foto(monkeypatch, tmp_path, mapa_no_link="lista",
                                                               propaganda_na_foto="sem continuar")
    assert ok and site.toques_fora == [] and site.zooms == [] and not site.menu_do_mapa and site.propaganda_aberta
    assert link["propaganda_por_cima"] is True and link["mapa"] is None and link["fechados"] == []
    assert cursos_robo.PROPAGANDA_POR_CIMA in cursos_robo.resumo_do_link(link)
    assert not cursos_robo._lido_inteiro(link)


def test_a_propaganda_na_foto_pelo_app_e_pelo_botao_do_app_e_o_continuar_so_na_linha_inteira():
    linha = lambda texto, y=100: (texto, (540, y))  # noqa: E731
    assert cursos_robo.continuar_da_propaganda([]) == (False, None)
    # Sem a palavra app, ou sem o botão de baixar ou abrir o app numa linha só dele, não é a propaganda.
    assert cursos_robo.continuar_da_propaganda([linha("Baixar"), linha("Continuar")]) == (False, None)
    assert cursos_robo.continuar_da_propaganda([linha("Baixe o aplicativo e continue")]) == (False, None)
    assert cursos_robo.continuar_da_propaganda(
        [linha("É melhor com o aplicativo."), linha("Baixar", 2050), linha("Continuar", 2170)]) == (True, (540, 2170))
    # O Continuar só na linha inteira: o "Continuar no app" é o botão do app, e nunca é tocado.
    assert cursos_robo.continuar_da_propaganda(
        [linha("Use o app"), linha("Abrir o app", 2050), linha("Continuar no app", 2170)]) == (True, None)
    assert cursos_robo.continuar_da_propaganda(
        [linha("Get the app"), linha("Install"), linha("Continue in browser", 2170)]) == (True, (540, 2170))


def test_as_linhas_do_leitor_juntam_as_palavras_e_voltam_ao_tamanho_da_foto():
    cabecalho = "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext"
    registros = [
        "1\t1\t0\t0\t0\t0\t0\t0\t2160\t4800\t-1\t",
        "5\t1\t2\t1\t1\t1\t400\t2360\t200\t60\t95\tÉ",
        "5\t1\t2\t1\t1\t2\t620\t2360\t300\t60\t93\tmelhor",
        "5\t1\t3\t1\t1\t1\t960\t4300\t200\t80\t96\tContinuar",
        "5\t1\t3\t1\t1\t2\t1000\t4300\t10\t10\t0\t ",
    ]
    linhas = cursos_robo.linhas_do_tsv("\n".join([cabecalho] + registros))
    assert linhas == [("É melhor", (330, 1195)), ("Continuar", (530, 2170))]
    assert cursos_robo.linhas_do_tsv("") == [] and cursos_robo.linhas_do_tsv("cabeçalho\nlixo") == []


def test_o_mapa_mental_so_pela_vista_e_o_zoom_de_dentro_da_pagina_e_a_lista_so_do_menu():
    def pagina(*rotulos, fora=()):
        botoes = "".join(f'<node class="android.widget.Button" clickable="true" text="{texto}" content-desc="" '
                         f'bounds="[{100 * n},2240][{100 * n + 90},2300]" />' for n, texto in enumerate(rotulos))
        de_fora = "".join(f'<node class="android.widget.Button" clickable="true" text="{texto}" content-desc="" '
                          'bounds="[0,120][120,267]" />' for texto in fora)
        return (f'<hierarchy>{de_fora}<node class="android.webkit.WebView" text="" content-desc="" '
                f'bounds="[0,267][1080,2394]">{botoes}</node></hierarchy>')
    assert cursos_robo.mapa_mental_na_tela(pagina("Vista do mapa", "Diminuir zoom", "100%"))
    assert not cursos_robo.mapa_mental_na_tela(pagina("Vista do mapa"))
    assert not cursos_robo.mapa_mental_na_tela(pagina("Diminuir zoom", fora=("Vista do mapa",)))
    assert cursos_robo.zoom_do_mapa(pagina("Vista do mapa", "85 %")) == 85
    assert cursos_robo.zoom_do_mapa(pagina("Vista do mapa")) is None
    antes = [("Lista de presentes", (10, 10)), ("Vista do mapa", (20, 20))]
    menu = antes + [("Vista do mapa", (30, 30)), ("Organograma", (40, 40)), ("Lista", (50, 50)),
                    ("Vista de esboço", (60, 60))]
    assert cursos_robo.opcao_da_lista(antes, menu) == ("Vista de esboço", (60, 60))
    assert cursos_robo.opcao_da_lista(antes, menu[:-1]) == ("Lista", (50, 50))
    assert cursos_robo.opcao_da_lista(antes, menu[:4]) is None


def test_o_link_que_nao_e_pagina_da_internet_so_fica_anotado(bm, monkeypatch, tmp_path):
    # O e-mail ou o telefone de um link não abre nada (abriria outro app para escrever ou ligar).
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    site = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True,
                       enderecos={"Clique aqui e entre no grupo": "mailto:suporte@exemplo.com"})
    assert cursos_robo.curso_no_explorar(site, "guardar", **SEM_ESPERA)[1].startswith(
        "aula sem vídeo guardada: 1 tela(s), 5 linha(s), 1 link(s) (0 aberto(s))")
    (pasta,) = os.listdir(tmp_path / "aulas")
    with open(os.path.join(tmp_path / "aulas", pasta, "links.json"), encoding="utf-8") as arquivo:
        assert json.load(arquivo)[0]["problema"] == cursos_robo.NAO_E_PAGINA
    assert site.links_abertos == []


@pytest.mark.parametrize("endereco, porque", [
    ("https://t.me/+grupo", "convite de grupo: nunca aberto"), ("https://forms.gle/abc", "formulário: nunca aberto"),
    ("https://api.whatsapp.com/send?phone=1", "conversa do WhatsApp: nunca aberta"),
    ("https://affiliate.shopee.com.br/open_api", "a página da conta de afiliado dele: nunca aberta")])
def test_o_link_que_pede_algo_a_conta_dele_so_fica_anotado(bm, monkeypatch, tmp_path, endereco, porque):
    # A 1ª aula do curso 8 (31/12/2026) só tem dois convites de grupo, e o robô abriu o Telegram do Rafael nos dois.
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    site = SiteDoCurso([AULA_DE_DOCUMENTO], no_alto=True, app_do_telegram=True,
                       enderecos={"Clique aqui e entre no grupo": endereco})
    ok, resumo = cursos_robo.curso_no_explorar(site, "guardar", **SEM_ESPERA)
    assert ok and "1 link(s) (0 aberto(s))" in resumo and site.links_abertos == [] and site.na_frente == CHROME
    (pasta,) = os.listdir(tmp_path / "aulas")
    with open(os.path.join(tmp_path / "aulas", pasta, "texto.txt"), encoding="utf-8") as arquivo:
        assert f"- Clique aqui e entre no grupo: {endereco}; {porque}\n" in arquivo.read()


def test_o_mesmo_endereco_achado_duas_vezes_abre_uma_vez_so(monkeypatch, tmp_path):
    # O mesmo link visto em duas telas seguidas é lido duas vezes, mas a página dele abre uma vez só, pelo endereço.
    abertos = []
    monkeypatch.setattr(cursos_robo, "abrir_o_link", lambda d, endereco, pasta, numero, pausa, vigiar, e_a_aula=None: abertos.append(
        (endereco, numero)) or {"telas": 1})
    achados = [("Assista aqui", "https://videos.exemplo.com/1"), ("Assista aqui", "https://videos.exemplo.com/1"),
               ("Assista aqui", "https://videos.exemplo.com/2"), ("Sem endereço", "")]
    resultado, porque = cursos_robo._abrir_os_links(None, str(tmp_path), achados, None, lambda: "")
    assert porque == "" and abertos == [("https://videos.exemplo.com/1", 1), ("https://videos.exemplo.com/2", 2)]
    assert [item.get("problema", "") for item in resultado] == ["", "", cursos_robo.SEM_O_MENU]


def test_o_robo_que_pede_o_celular_no_meio_dos_links_para_a_leitura(monkeypatch, tmp_path):
    # A preferência do robô (pedido do Rafael de 22/11/2026) vale também entre um link e outro.
    monkeypatch.setattr(cursos_robo, "abrir_o_link", lambda *a: {"telas": 1})
    vezes = []
    def vigiar():
        vezes.append(True)
        return "o robô pediu o celular" if len(vezes) > 1 else ""
    achados = [("Um", "https://a.exemplo.com"), ("Dois", "https://b.exemplo.com")]
    resultado, porque = cursos_robo._abrir_os_links(None, str(tmp_path), achados, None, vigiar)
    assert porque == "o robô pediu o celular" and len(resultado) == 1


def test_o_explorar_guarda_a_pagina_da_videoaula_sem_tocar_no_play(bm, monkeypatch, tmp_path):
    # O teste de dia da página da videoaula (curso:guardar): o texto e o link embaixo do vídeo, sem tocar no player.
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    vazia = SiteDoCurso(AULAS_DO_SITE, no_alto=True)
    assert cursos_robo.curso_no_explorar(vazia, "guardar", **SEM_ESPERA) == (
        False, "a página da videoaula não foi guardada (a página da aula não mostrou texto nem documento)")
    com_texto = SiteDoCurso(AULAS_DO_SITE, no_alto=True, texto_na_videoaula=True)
    assert cursos_robo.curso_no_explorar(com_texto, "guardar", **SEM_ESPERA) == (
        True, "página da videoaula guardada: 1 tela(s), 2 linha(s), 1 link(s) (1 aberto(s)), sem documento, sem "
              "comentário (a aba não apareceu)")
    (pasta,) = os.listdir(tmp_path / "aulas")
    # O único toque é o "Copiar endereço do link" do menu do Chrome (o dedo segurado no link): nada no player.
    assert pasta.endswith("-c00-a000") and com_texto.toques == [(540, 940)] and not com_texto._tocando()
    assert com_texto.toques_longos == [(414, 1322)]
    assert com_texto.links_abertos == ["https://docs.exemplo.com/planilha-de-apoio"]
    with open(os.path.join(tmp_path / "aulas", pasta, "aula.json"), encoding="utf-8") as arquivo:
        assert json.load(arquivo)["tipo"] == cursos_robo.PAGINA_DA_VIDEOAULA


def test_aula_guardada_so_com_a_fala_e_as_telas_e_o_video_sai(monkeypatch, tmp_path):
    # P290 1: o vídeo da aula sai logo depois de lido; ficam a fala e as telas, e o aula.json só de números. P331 1: as
    # fotos saem recortadas no vídeo da aula, pelo lugar dele anotado ao lado da gravação, que também sai.
    import json
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    monkeypatch.setattr(cursos_robo, "numeros",
                        lambda arquivo: {"segundos": 1800, "tem_som": True, "som": -20.0, "brilho": 90})
    monkeypatch.setattr(cursos_robo.videos, "tamanho_do_quadro", lambda arquivo: (864, 1920))
    pedidos = []

    def aula_para_o_claude(arquivo, pasta, recorte, numeros=None):
        pedidos.append(recorte)
        (tmp_path / "aulas").joinpath(os.path.basename(pasta), "fala.txt").write_text("[0.0s] texto da aula")
        numeros.update(candidatas=52, repetidas=7)
        return 18, 4100, 52

    monkeypatch.setattr(cursos_robo, "aula_para_o_claude", aula_para_o_claude)
    # P337 1: todos os segundos vão ao vídeo leve antes de a gravação sair, no mesmo recorte das fotos.
    segundos = []

    def guardar_os_segundos(arquivo, curso, aula, recorte, agora=None):
        segundos.append((os.path.exists(arquivo), curso, aula, recorte))
        return 12.5

    monkeypatch.setattr(cursos_robo, "guardar_os_segundos", guardar_os_segundos)
    # O som, do primeiro ao último segundo, medido antes de a gravação sair.
    monkeypatch.setattr(cursos_robo.videos, "trechos_sem_som", lambda arquivo, minimo: os.path.exists(arquivo) and [
        (0.0, 12.4), (59.6, 193.8), (1779.2, None)])
    video = tmp_path / "aula.mkv"
    video.write_bytes(b"video")
    player = tmp_path / "aula.mkv.player.json"
    player.write_text(json.dumps({"caixa": [0, 400, 1080, 1008], "largura": 1080}))
    pasta, info = cursos_robo.guardar_a_aula(str(video), 1, 7, "o vídeo parou", _br("2026-11-23 23:30"))
    assert os.path.basename(pasta) == "20261123-233000-c01-a007"
    assert not video.exists() and not player.exists() and pedidos == [(0, 320, 864, 486)]
    assert segundos == [(True, 1, 7, (0, 320, 864, 486))]
    assert info == {"curso": 1, "aula": 7, "gravada_em": "2026-11-23 23:30:00", "fim": "o vídeo parou",
                    "segundos": 1800, "som": -20.0, "brilho": 90, "folhas": 18, "fotos": 52, "fotos_candidatas": 52,
                    "fotos_repetidas": 7, "fotos_parecidas": None, "recortada": True, "deitada": False, "palavras": 4100, "problema": "",
                    "sem_som": [[0, 12], [60, 194], [1779, 1800]], "todos_os_segundos": 12.5}
    assert json.loads((tmp_path / "aulas" / os.path.basename(pasta) / "aula.json").read_text()) == info
    assert cursos_robo.aulas_guardadas() == ["20261123-233000-c01-a007"]
    # Sem o lugar anotado, a tela inteira.
    video.write_bytes(b"video")
    cursos_robo.guardar_a_aula(str(video), 1, 8, "o vídeo parou", _br("2026-11-23 23:40"))
    assert pedidos[-1] is None


def test_o_tutorial_sem_voz_na_pagina_fica_guardado(monkeypatch, tmp_path):
    # Em 1/01/2027, às 7h20, um tutorial do TikTok só com uma música bem baixa (-66,9) foi recusado como mudo, e a vez parou nele. A aula
    # de um curso com os mesmos números segue recusada: o player dela não deixou gravar.
    medidos = {"segundos": 95, "tem_som": True, "som": -66.9, "brilho": 120}
    calados = [[0, 7], [76, 95]]
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    monkeypatch.setattr(cursos_robo, "numeros", lambda arquivo: dict(medidos))
    monkeypatch.setattr(cursos_robo, "aula_para_o_claude", lambda *_a, **_k: (47, 0, 47))
    monkeypatch.setattr(cursos_robo, "guardar_os_segundos", lambda *_a: 1.9)
    monkeypatch.setattr(cursos_robo, "trechos_sem_som", lambda arquivo, segundos: calados)

    def guardada(curso):
        video = tmp_path / "aula.mkv"
        video.write_bytes(b"video")
        _pasta, info = cursos_robo.guardar_a_aula(str(video), curso, 7, "o vídeo parou", _br("2027-01-01 07:20"))
        return info["problema"], info.get("sem_voz")
    assert guardada(99) == ("", True)
    assert guardada(4) == (cursos_robo.SOM_MUDO, None)
    # Sem som nenhum, ou calado na maior parte, o som da página não ligou: o vídeo volta à fila.
    medidos["som"] = None
    assert guardada(99) == (cursos_robo.SOM_MUDO, None)
    medidos["som"], calados = -66.9, [[0, 60], [76, 95]]
    assert guardada(99) == (cursos_robo.SOM_MUDO, None)
    # A fala ouvida não muda nada, e a imagem preta continua recusada.
    medidos["brilho"] = 0
    assert guardada(99) == (cursos_robo.IMAGEM_PRETA, None)


# A tela do Chrome com a videoaula: o lugar do player inteiro, abaixo do alto da página.
TELA_COM_O_PLAYER = ('<hierarchy><node bounds="[0,0][1080,2400]" class="android.widget.FrameLayout">'
                     '<node bounds="[0,267][1080,2290]" class="android.webkit.WebView">'
                     '<node bounds="[0,400][1080,1008]" resource-id="video-player-container" '
                     'class="android.view.View"/></node></node></hierarchy>')


def test_o_lugar_do_video_da_aula_vira_o_recorte_das_fotos(monkeypatch, tmp_path):
    # P331 1: só o vídeo da aula nas fotos, na escala da gravação (a tela de 1080 gravada com 864 de largura).
    import json

    class Celular:
        def __init__(self, tela):
            self.tela = tela

        def dump_hierarchy(self):
            return self.tela

    (tmp_path / "gravacoes").mkdir()
    destino = str(tmp_path / "gravacoes" / "aula.mkv")
    assert cursos_robo.anotar_o_player(Celular(TELA_COM_O_PLAYER), destino) == [0, 400, 1080, 1008]
    assert json.loads(open(destino + ".player.json").read()) == {"caixa": [0, 400, 1080, 1008], "largura": 1080,
                                                                 "deitada": False}
    monkeypatch.setattr(cursos_robo.videos, "tamanho_do_quadro", lambda arquivo: (864, 1920))
    assert cursos_robo.recorte_do_player(destino) == (0, 320, 864, 486)
    # O player pela metade, acima do alto da página, não é anotado; sem a anotação, não há recorte.
    outro = str(tmp_path / "gravacoes" / "outra.mkv")
    assert cursos_robo.anotar_o_player(Celular(TELA_COM_O_PLAYER.replace("[0,400]", "[0,100]")), outro) is None
    assert cursos_robo.anotar_o_player(object(), outro) is None
    assert cursos_robo.recorte_do_player(outro) is None
    # O que fica ao lado da gravação sai com ela.
    for resto in (destino, destino + ".json"):
        open(resto, "w").close()
    cursos_robo.apagar_a_gravacao(destino)
    assert os.listdir(tmp_path / "gravacoes") == []


class AulaComOPlayer(AulaNoCelular):
    def dump_hierarchy(self):
        return TELA_COM_O_PLAYER


def test_a_gravacao_anota_o_lugar_do_video_e_grava_nitida(bm, tmp_path):
    # P331 1: com o vídeo tocando, o lugar dele fica ao lado da gravação; a tela é gravada com 1920 no lado maior e
    # 4 Mbps, para as letras dos slides ficarem legíveis no vídeo da aula.
    import json
    tempo = [0.0]
    feito, destino, gravadores = _gravar_a_aula(AulaComOPlayer(lambda: tempo[0], dura=60, volume=2), tmp_path, tempo)
    assert feito == (True, True, "o vídeo parou")
    assert json.loads(open(destino + ".player.json").read())["caixa"] == [0, 400, 1080, 1008]
    assert "--max-size=1920" in gravadores[0].comando and "--video-bit-rate=4M" in gravadores[0].comando


def test_telas_da_aula_com_o_minuto_a_fala_e_o_texto_de_cada_foto(monkeypatch, tmp_path):
    # P329 1 e P331 1: cada foto da tela em folhas, com o minuto, a frase falada nessa hora e o texto da tela; as fotos
    # soltas saem depois de postas nas folhas.
    from PIL import Image

    def fotos_da_tela(arquivo, pasta, recorte, numeros=None):
        assert recorte == (0, 320, 864, 486)
        fotos = []
        for segundo in (0, 75):
            nome = f"tela_{segundo:06d}.jpg"
            Image.new("RGB", (160, 90), "white").save(os.path.join(pasta, nome))
            fotos.append((segundo, nome))
        return fotos

    monkeypatch.setattr(cursos_robo.videos, "fotos_da_tela", fotos_da_tela)
    textos = {"tela_000000.jpg": "Aula 1 escolha dos produtos", "tela_000075.jpg": ""}
    pasta = tmp_path / "aula"
    pasta.mkdir()
    feito = cursos_robo.telas_para_o_claude("aula.mkv", str(pasta), (0, 320, 864, 486),
                                            [(0.0, "bom dia"), (70.5, "agora a planilha")],
                                            ler=lambda foto: textos[os.path.basename(foto)])
    assert feito == (1, 2)
    assert sorted(os.listdir(pasta)) == ["telas.txt", "telas_001.jpg"]
    texto = (pasta / "telas.txt").read_text()
    assert "[00:00] telas_001.jpg, foto 1\n  fala: bom dia\n  tela: Aula 1 escolha dos produtos\n" in texto
    assert "[01:15] telas_001.jpg, foto 2\n  fala: agora a planilha\n" in texto and texto.count("tela:") == 1


def test_na_aula_ao_vivo_fica_uma_foto_a_cada_10_s_e_o_que_aparece_escrito_volta_inteiro(monkeypatch, tmp_path):
    # A aula 25:304 (22/12/2026), 1h48 com o rosto da professora se mexendo, deu 3.058 fotos e levou 2 h para ser lida.
    from PIL import Image, ImageDraw
    pasta, fotos, textos = str(tmp_path), [], {}

    def foto(segundo, fundo, x=0, texto=""):
        nome = f"tela_{segundo:06d}.jpg"
        imagem = Image.new("RGB", (320, 180), fundo)
        ImageDraw.Draw(imagem).ellipse((90 + x, 30, 190 + x, 170), fill=(180, 140, 120))
        imagem.save(os.path.join(pasta, nome))
        fotos.append((segundo, nome))
        textos[nome] = texto
    for segundo in range(0, 40, 2):                                             # a professora, mexendo a cabeça
        foto(segundo, (90, 90, 90), x=segundo % 9)
    for segundo in range(40, 60, 2):                                            # o slide que ganha uma linha de cada vez
        foto(segundo, (250, 250, 250), texto="passo um " + " ".join(f"linha{n}" for n in range(segundo - 40)))
    foto(60, (10, 10, 10), texto="passo um")                                    # outra pessoa
    foto(63, (12, 10, 10), x=4, texto="passo um")
    foto(64, (12, 10, 10), x=8, texto="passo um")
    lidas = []

    def ler(caminho):
        lidas.append(os.path.basename(caminho))
        return textos[lidas[-1]]
    ficam, lidos = cursos_robo.fotos_com_novidade(fotos, pasta, ler)
    # Do slide, todas: também as linhas de depois da última olhada, que só a foto de antes da troca mostra.
    assert [s for s, _nome in ficam] == [0, 10, 20, 30, 38, 40, 42, 44, 46, 48, 50, 52, 54, 56, 58, 60, 64]
    assert sorted(lidas) == sorted(nome for _s, nome in ficam) and lidos[44] == textos["tela_000044.jpg"]
    # As que ficam de fora saem do disco, e o telas.txt diz quantas foram.
    monkeypatch.setattr(cursos_robo.videos, "fotos_da_tela", lambda *a, **k: list(fotos))
    numeros = {}
    folhas, quantas = cursos_robo.telas_para_o_claude("aula.mkv", pasta, None, [], ler=ler, numeros=numeros)
    assert quantas == len(ficam) and numeros["parecidas"] == len(fotos) - quantas > 10
    assert not [nome for nome in os.listdir(pasta) if nome.startswith("tela_")]
    assert f"{numeros['parecidas']} foto(s) da mesma cena" in open(os.path.join(pasta, "telas.txt")).read()


def test_telas_da_aula_com_os_segundos_das_fotos_que_passaram_da_trava(monkeypatch, tmp_path):
    # P337 1: a foto que passou da trava de fotos por minuto sai, mas o telas.txt diz o minuto dela, para o Claude puxar
    # do vídeo de todos os segundos.
    from PIL import Image

    def fotos_da_tela(arquivo, pasta, recorte, numeros=None):
        Image.new("RGB", (160, 90), "white").save(os.path.join(pasta, "tela_000000.jpg"))
        numeros.update(candidatas=3, repetidas=0, cortadas=[61, 3725])
        return [(0, "tela_000000.jpg")]

    monkeypatch.setattr(cursos_robo.videos, "fotos_da_tela", fotos_da_tela)
    pasta = tmp_path / "aula"
    pasta.mkdir()
    cursos_robo.telas_para_o_claude("aula.mkv", str(pasta), None, [], ler=lambda foto: "", numeros={})
    assert (pasta / "telas.txt").read_text().endswith(
        "\nFotos que passaram da trava de fotos por minuto (puxar do vídeo de todos os segundos): 01:01, 1:02:05\n")


def _video_de_teste(caminho, segundos=12):
    """Um vídeo de mentira de testes (o desenho que muda a cada quadro), pelo ffmpeg; False sem o ffmpeg."""
    import subprocess
    if not shutil.which("ffmpeg"):
        return False
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"testsrc=duration={segundos}:size=320x240:rate=10",
                    str(caminho)], check=True)
    return True


def test_todos_os_segundos_da_aula_ficam_ate_o_check_e_nunca_com_o_disco_cheio(bm, monkeypatch, tmp_path):
    # P337 1 (29/11/2026): todos os segundos da aula no vídeo leve, até o check ou o refazer; com o disco acima do
    # limite, não guarda (o servidor não pode lotar), e o que passou de DIAS_DOS_SEGUNDOS dias sai.
    video = tmp_path / "aula.mkv"
    if not _video_de_teste(video):
        return
    monkeypatch.setattr(cursos_robo, "disco_usado", lambda caminho=None: 30.0)
    megas = cursos_robo.guardar_os_segundos(str(video), 4, 10, (10, 20, 200, 120), _br("2026-11-29 00:30"))
    leve = cursos_robo.arquivo_dos_segundos(4, 10)
    assert megas is not None and os.path.basename(leve) == "c04-a010.mp4" and os.path.isfile(leve)
    assert cursos_robo.videos.tamanho_do_quadro(leve) == (200, 120)
    assert round(cursos_robo.videos.duracao(leve)) == 12
    # O check tira o vídeo da aula; o das outras fica.
    assert cursos_robo.guardar_os_segundos(str(video), 4, 11, None, _br("2026-11-29 00:40")) is not None
    _lista_no_mapa(4)
    cursos_robo.conferir_as_aulas(4, {10})
    assert not os.path.exists(leve) and os.path.isfile(cursos_robo.arquivo_dos_segundos(4, 11))
    cursos_robo.conferir_as_aulas(4, {11}, vistas=False)
    assert not os.path.exists(cursos_robo.arquivo_dos_segundos(4, 11))
    # O disco no limite: nada é guardado.
    monkeypatch.setattr(cursos_robo, "disco_usado", lambda caminho=None: float(cursos_robo.LIMITE_DO_DISCO))
    assert cursos_robo.guardar_os_segundos(str(video), 4, 12, None, _br("2026-11-29 00:50")) is None
    assert not os.path.exists(cursos_robo.arquivo_dos_segundos(4, 12))
    # O esquecido sai com DIAS_DOS_SEGUNDOS dias.
    velho = cursos_robo.arquivo_dos_segundos(5, 1)
    open(velho, "wb").close()
    antigo = _br("2026-11-21 00:00").timestamp()
    os.utime(velho, (antigo, antigo))
    assert cursos_robo.limpar_os_segundos(_br("2026-11-29 01:00")) == 1 and not os.path.exists(velho)


def test_os_segundos_pedidos_pelo_claude_so_em_numeros():
    assert cursos_robo.segundos_pedidos("4:10:750-752,790;4:11:60") == {(4, 10): [750, 751, 752, 790], (4, 11): [60]}
    assert cursos_robo.segundos_pedidos("4:10:5;4:10:3-4") == {(4, 10): [3, 4, 5]}
    for errado in ("4:10", "4:10:9-3", "4:10:abc", f"4:10:0-{cursos_robo.MAXIMO_DE_SEGUNDOS}"):
        with pytest.raises(ValueError):
            cursos_robo.segundos_pedidos(errado)


def test_o_claude_puxa_os_segundos_que_quiser_do_video_de_todos_os_segundos(monkeypatch, tmp_path, capsys):
    # P337 1: os segundos pedidos vão à pasta das aulas como uma aula (tipo SEGUNDOS_PEDIDOS), com as folhas, o minuto
    # e o texto da tela de cada um, e seguem no pacote seguinte; sem o vídeo (a aula já teve o check), nada.
    import json
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    video = tmp_path / "aula.mkv"
    if not _video_de_teste(video):
        return
    monkeypatch.setattr(cursos_robo, "disco_usado", lambda caminho=None: 30.0)
    assert cursos_robo.guardar_os_segundos(str(video), 4, 10) is not None
    feitos = cursos_robo.puxar_os_segundos("4:10:3-5,9,40;4:12:1", _br("2026-11-29 01:30"),
                                           ler=lambda foto: "Comissão de 12% no produto")
    assert feitos == [(4, 10, 4, ""), (4, 12, 0, cursos_robo.SEM_OS_SEGUNDOS)]
    pasta = tmp_path / "aulas" / "20261129-013000-c04-a010"
    assert cursos_robo.aulas_guardadas() == ["20261129-013000-c04-a010"]
    assert sorted(os.listdir(pasta)) == ["aula.json", "telas.txt", "telas_001.jpg"]
    info = json.loads((pasta / "aula.json").read_text())
    assert info["tipo"] == cursos_robo.SEGUNDOS_PEDIDOS and info["quadros"] == 4 and info["pedidos"] == 5
    texto = (pasta / "telas.txt").read_text()
    assert texto.count("tela: Comissão de 12% no produto") == 4
    assert "[00:03]" in texto and "[00:09]" in texto and "[00:40]" not in texto
    # Pela linha de comando do cursos_robo.yml: só números no log.
    assert cursos_robo.main(["aulas", "segundos", "4:10:1"]) == 0
    assert "curso 4, aula 10: 1 segundo(s) na pasta das aulas" in capsys.readouterr().out
    assert cursos_robo.main(["aulas", "segundos", "4:10:9-3"]) == 2


def test_a_aula_para_o_claude_com_a_fala_e_as_telas(monkeypatch, tmp_path):
    monkeypatch.setattr(cursos_robo.videos, "fala_em_trechos", lambda arquivo: [(0.0, "bom dia a todos")])
    pedidos = []
    monkeypatch.setattr(cursos_robo, "telas_para_o_claude",
                        lambda arquivo, pasta, recorte, trechos, numeros=None:
                        pedidos.append((recorte, trechos)) or (3, 9))
    assert cursos_robo.aula_para_o_claude("aula.mkv", str(tmp_path), (0, 2, 4, 6)) == (3, 4, 9)
    assert pedidos == [((0, 2, 4, 6), [(0.0, "bom dia a todos")])]
    assert (tmp_path / "fala.txt").read_text() == "[    0.0s] bom dia a todos\n"


def test_frase_falada_na_hora_de_cada_foto():
    trechos = [(0.0, "bom dia"), (12.5, "vamos ver a planilha"), (100.0, "fim")]
    assert cursos_robo.frase_na_hora(trechos, 0) == "bom dia"
    assert cursos_robo.frase_na_hora(trechos, 12) == "vamos ver a planilha"
    assert cursos_robo.frase_na_hora(trechos, 60) == ""
    assert cursos_robo.frase_na_hora(None, 10) == ""


def test_texto_da_tela_pelo_leitor_e_sem_ele(monkeypatch, tmp_path):
    # P329 1: o texto de cada foto, lido pelo próprio servidor; sem o leitor, a foto fica sem texto.
    from PIL import Image
    foto = tmp_path / "tela.jpg"
    Image.new("RGB", (40, 20), "white").save(foto)
    monkeypatch.setattr(cursos_robo.shutil, "which", lambda nome: None)
    assert cursos_robo.texto_da_tela(str(foto)) == ""
    monkeypatch.setattr(cursos_robo.shutil, "which", lambda nome: "/usr/bin/tesseract")
    pedidos = []

    def rodar(comando, **opcoes):
        with Image.open(comando[1]) as maior:
            pedidos.append((comando[2:], maior.size, maior.mode))
        return Feito(stdout="Como escolher\n o  produto   certo\n")

    assert cursos_robo.texto_da_tela(str(foto), rodar=rodar) == "Como escolher o produto certo"
    assert pedidos == [(["stdout", "-l", "por"], (80, 40), "L")]
    # Riscos soltos (de um rosto, de um produto) não viram texto, nem o leitor que falha.
    assert cursos_robo.texto_da_tela(str(foto), rodar=lambda c, **o: Feito(stdout="| ~ ee — Sl\n")) == ""
    assert cursos_robo.texto_da_tela(str(foto), rodar=lambda c, **o: Feito(1, stdout="Como escolher o produto")) == ""
    assert len(cursos_robo.texto_que_vale("palavra " * 200)) == cursos_robo.LETRAS_DO_TEXTO


def test_instalar_com_o_gravador_ja_instalado_poe_o_leitor_do_texto(monkeypatch, capsys):
    # P331 1: o leitor do texto das fotos entra também no servidor que já tem o gravador.
    leitor = {"instalado": False}
    monkeypatch.setattr(cursos_robo.shutil, "which", lambda nome: "/usr/local/bin/scrcpy" if nome == "scrcpy" else (
        "/usr/bin/tesseract" if leitor["instalado"] else None))
    chamados = []

    def rodar(comando, **opcoes):
        chamados.append(comando)
        if comando[-1] == "tesseract-ocr-por":
            leitor["instalado"] = True
        return Feito(stdout=f"scrcpy {cursos_robo.VERSAO_DO_GRAVADOR}\n")

    assert cursos_robo.instalar(rodar=rodar, abrir=None) is True
    assert chamados[1:] == [["sudo", "-n", "apt-get", "update", "-qq"],
                            ["sudo", "-n", "env", "DEBIAN_FRONTEND=noninteractive", "apt-get", "install", "-y", "-qq",
                             "tesseract-ocr", "tesseract-ocr-por"]]
    assert "leitor do texto: instalado" in capsys.readouterr().out
    chamados.clear()
    assert cursos_robo.instalar(rodar=rodar, abrir=None) is True and len(chamados) == 1


def test_pacote_das_aulas_ate_o_tamanho_e_o_apagar_so_das_que_foram(monkeypatch, tmp_path):
    pasta = tmp_path / "aulas"
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(pasta))
    monkeypatch.setattr(cursos_robo, "TAMANHO_DO_PACOTE", 250)
    nomes = ["20261123-230000-c01-a001", "20261123-233000-c01-a002", "20261124-001000-c01-a003"]
    for nome in nomes:
        (pasta / nome).mkdir(parents=True)
        (pasta / nome / "fala.txt").write_bytes(b"x" * 100)
        (pasta / nome / "aula.json").write_text("{}")
    (pasta / "outra-coisa").mkdir()
    assert cursos_robo.aulas_guardadas() == nomes
    assert cursos_robo.aulas_do_pacote() == nomes[:2]
    assert cursos_robo.aulas_do_pacote(ate=nomes[0]) == nomes[:1]
    monkeypatch.setattr(cursos_robo, "TAMANHO_DO_PACOTE", 10)
    assert cursos_robo.aulas_do_pacote() == nomes[:1]   # ao menos uma, mesmo maior que o pacote
    assert cursos_robo.apagar_aulas(nomes[1]) == 2
    assert cursos_robo.aulas_guardadas() == nomes[2:]


def _aula_com_folhas(pasta, nome, folhas, tamanho=300):
    (pasta / nome).mkdir(parents=True)
    (pasta / nome / "fala.txt").write_bytes(b"f" * 100)
    (pasta / nome / "telas.txt").write_bytes(b"t" * 50)
    (pasta / nome / "aula.json").write_text("{}")
    for numero in range(1, folhas + 1):
        (pasta / nome / f"telas_{numero:03d}.jpg").write_bytes(b"x" * tamanho)


def test_aula_grande_vai_em_partes_e_so_sai_do_servidor_na_ultima(monkeypatch, tmp_path, capsys):
    # Pedido do Rafael (28/11/2026): a aula de horas vai ao Claude em partes, cada uma num pacote, com os textos dela em
    # toda parte; o apagar de uma parte tira só as folhas dela, e a aula fica no servidor até a última parte.
    import io
    import re
    import zipfile
    pasta = tmp_path / "aulas"
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(pasta))
    monkeypatch.setattr(cursos_robo, "TAMANHO_DO_PACOTE", 1000)
    grande, pequena = "20261129-010000-c04-a010", "20261129-040000-c04-a011"
    _aula_com_folhas(pasta, grande, 5)
    _aula_com_folhas(pasta, pequena, 0)
    assert cursos_robo.partes_do_pacote() == [(grande, 2)]
    assert cursos_robo._aulas(["ultima"]) == 0
    ultima = capsys.readouterr().out.strip()
    # O nome passa pelo filtro do cursos_robo.yml (só números, a, c e o traço) sem mudar.
    assert ultima == f"{grande}-0002" and re.sub(r"[^0-9ac-]", "", ultima) == ultima
    with zipfile.ZipFile(io.BytesIO(cursos_robo.pacote_das_aulas(ultima))) as pacote:
        nomes = sorted(pacote.namelist())
        parte = json.loads(pacote.read(f"{grande}/parte.json"))
    assert nomes == [f"{grande}/{arquivo}" for arquivo in (
        "aula.json", "fala.txt", "parte.json", "telas.txt", "telas_001.jpg", "telas_002.jpg")] + ["mapa.json"]
    assert parte == {"folhas": [1, 2], "ficam_para_a_proxima": 3}
    assert cursos_robo._aulas(["apagar", ultima]) == 0
    assert "3 folha(s) dela ficam para a próxima parte" in capsys.readouterr().out
    assert sorted(os.listdir(pasta / grande)) == ["aula.json", "fala.txt", "telas.txt", "telas_003.jpg",
                                                  "telas_004.jpg", "telas_005.jpg"]
    assert cursos_robo.partes_do_pacote() == [(grande, 4)]
    cursos_robo.apagar_aulas(cursos_robo.nome_do_pacote((grande, 4)))
    # A última parte cabe com a aula seguinte: as duas vão inteiras, e só aí a aula grande sai do servidor.
    assert cursos_robo.partes_do_pacote() == [(grande, None), (pequena, None)]
    assert cursos_robo.apagar_aulas(pequena) == 2 and cursos_robo.aulas_guardadas() == []


def test_a_parte_leva_o_que_o_apagar_tira_junto_dela(monkeypatch, tmp_path):
    # A aula mais velha que o ajudante terminou entre o `ultima` e o `cifrado` sai no apagar da parte: ela vai no
    # mesmo pacote, para nada sair do servidor sem ter ido ao Claude.
    pasta = tmp_path / "aulas"
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(pasta))
    monkeypatch.setattr(cursos_robo, "TAMANHO_DO_PACOTE", 1000)
    velha, grande = "20261129-005000-c04-a009", "20261129-010000-c04-a010"
    _aula_com_folhas(pasta, grande, 5)
    ultima = cursos_robo.nome_do_pacote(cursos_robo.partes_do_pacote()[-1])
    _aula_com_folhas(pasta, velha, 1)
    assert cursos_robo.partes_do_pacote(ultima) == [(velha, None), (grande, 2)]
    assert cursos_robo.apagar_aulas(ultima) == 1
    assert cursos_robo.aulas_guardadas() == [grande] and len(cursos_robo._folhas_da_aula(grande)) == 3
    # A aula sem folhas para dividir vai inteira, mesmo maior que o pacote.
    monkeypatch.setattr(cursos_robo, "TAMANHO_DO_PACOTE", 10)
    assert cursos_robo.partes_do_pacote() == [(grande, 3)]
    sem_folhas = "20261129-020000-c04-a012"
    _aula_com_folhas(pasta, sem_folhas, 0)
    cursos_robo.apagar_aulas(grande)
    assert cursos_robo.partes_do_pacote() == [(sem_folhas, None)]


def _no_da_tela(classe, texto="", caixa=(0, 0, 10, 10), rid="", clicavel=False, filhos=""):
    x1, y1, x2, y2 = caixa
    return (f'<node class="android.{classe}" resource-id="{rid}" text="{texto}" content-desc="" '
            f'clickable="{"true" if clicavel else "false"}" bounds="[{x1},{y1}][{x2},{y2}]">{filhos}</node>')


def _comentario(iniciais, nome, hora, corpo, x, y, ver="Ver mais", menu=""):
    """
    Um comentário da aba Comentários como o Chrome o mostra (28/11/2026), num bloco só dele: o menu, iniciais, nome,
    hora, o texto inteiro e o "Ver mais" (aberto, "Ver menos").
    """
    return _no_da_tela("view.View", "", (x - 118, y - 23, 1013, y + 300), filhos=(
        menu
        + _no_da_tela("widget.TextView", iniciais, (x - 87, y, x - 63, y + 45))
        + _no_da_tela("widget.TextView", nome, (x, y - 23, x + 300, y + 30))
        + _no_da_tela("widget.TextView", hora, (x + 336, y - 18, x + 500, y + 21))
        + _no_da_tela("widget.TextView", corpo, (x, y + 24, 1013, y + 230))
        + _no_da_tela("widget.Button", ver, (x, y + 230, x + 147, y + 300), clicavel=True)))


def _pagina_com_comentarios(comentarios, aberta=True, abertos=()):
    """
    A página da aula no Chrome com as abas e, com a de Comentários aberta, a lista: [(resposta, corpo)]; abertos: os
    números dos comentários com o "Ver mais" já tocado.
    """
    abas = (_no_da_tela("view.View", "Módulos", (60, 765, 336, 957), "radix-_r_m_-trigger-modules", True)
            + _no_da_tela("view.View", "Comentários", (393, 765, 685, 957), "radix-_r_m_-trigger-coments", True)
            + _no_da_tela("view.View", "Anotações", (742, 765, 1021, 957), "radix-_r_m_-trigger-notes", True))
    painel = ""
    if aberta:
        itens = (_no_da_tela("widget.TextView", "XY", (60, 1010, 110, 1054))
                 + _no_da_tela("widget.EditText", "Escreva um comentário...", (196, 999, 942, 1068), clicavel=True)
                 + _no_da_tela("widget.Spinner", "", (861, 1173, 1039, 1220), clicavel=True,
                               filhos=_no_da_tela("widget.TextView", "Recentes", (861, 1173, 997, 1220))))
        y = 1350
        for numero, (resposta, corpo) in enumerate(comentarios):
            x = 280 if resposta else 160
            menu = _no_da_tela("widget.Button", "", (958, y - 20, 1013, y + 35), f"radix-menu-{numero}", True)
            itens += _comentario("AB", f"Pessoa {numero}", "há 2 meses", corpo, x, y,
                                 "Ver menos" if numero in abertos else "Ver mais", menu)
            if not resposta:
                itens += _no_da_tela("widget.Spinner", "", (160, y + 300, 375, y + 360), clicavel=True,
                                     filhos=_no_da_tela("widget.TextView", "Recentes", (160, y + 300, 333, y + 360)))
            y += 420
        painel = _no_da_tela("view.View", "", (42, 976, 1039, 1931), "radix-_r_m_-content-coments", filhos=itens)
    proximo = _no_da_tela("widget.Button", "Próximo: Aula dois Próxima aula:", (0, 2028, 1080, 2247), clicavel=True)
    pagina = _no_da_tela("webkit.WebView", "", (0, 270, 1080, 2394), filhos=abas + painel + proximo)
    return f"<hierarchy>{_no_da_tela('widget.FrameLayout', '', (0, 0, 1080, 2520), filhos=pagina)}</hierarchy>"


def _numeros(abertos, fechados, sem_o_fim=0, botoes=0, onde=None, respostas=(0, 0)):
    """
    Os números da leitura dos comentários (_ler_os_comentarios), como no aula.json; onde: com "Ver mais" fechado,
    {lugar: quantos} (cursos_robo.onde_ficaram_os_fechados); respostas: os "Visualizar respostas" (abertos, fechados).
    """
    numeros = {"ver_mais_abertos": abertos, "ver_mais_fechados": fechados, "comentarios_sem_o_fim": sem_o_fim,
               "botoes_sem_toque": botoes, "respostas_abertas": respostas[0], "respostas_fechadas": respostas[1]}
    if onde:
        numeros["ver_mais_fechados_onde"] = onde
    return numeros


COMENTARIOS_DA_AULA = [(False, "Quantas aulas tem o curso todo?"),
                       (True, "Bom dia! No módulo 1 são 3 aulas e no 2, mais 16.\n\nAtenciosamente,\nEquipe do curso")]


def test_comentarios_da_tela_so_os_textos_sem_nome_nem_hora():
    # Pedido do Rafael (28/11/2026): os comentários da aula lidos, também a parte do "Ver mais" (o Chrome dá o texto
    # inteiro), com a resposta embaixo da pergunta; o nome de quem escreveu, as iniciais e a hora saem.
    xml = _pagina_com_comentarios(COMENTARIOS_DA_AULA).replace("\n", "&#10;")
    assert cursos_robo.comentarios_da_tela(xml) == [
        "Quantas aulas tem o curso todo?",
        "↳ Bom dia! No módulo 1 são 3 aulas e no 2, mais 16.\n\nAtenciosamente,\nEquipe do curso"]
    lidos = cursos_robo.comentarios_da_tela(xml)
    assert not any("Pessoa" in comentario or "há 2" in comentario for comentario in lidos)
    # Sem a aba aberta, nada.
    assert cursos_robo.comentarios_da_tela(_pagina_com_comentarios(COMENTARIOS_DA_AULA, aberta=False)) == []
    assert cursos_robo.comentarios_da_tela("<hierarchy/>") == [] and cursos_robo.comentarios_da_tela("") == []


class AulaComComentarios:
    """
    O Chrome de mentira com a página da aula: a aba Comentários abre a lista (os 2 primeiros, e o 3º depois da 1ª
    rolagem, como uma lista que carrega aos poucos). toques: onde o dedo tocou; rolagens: quantas vezes a página rolou.
    """

    def __init__(self, comentarios, com_a_aba=True):
        self.comentarios, self.com_a_aba = comentarios, com_a_aba
        self.aberta, self.toques, self.rolagens, self.abertos = False, [], 0, set()

    def dump_hierarchy(self):
        if not self.com_a_aba:
            return "<hierarchy/>"
        vistos = self.comentarios[:2] if self.rolagens < 1 else self.comentarios
        return _pagina_com_comentarios(vistos, aberta=self.aberta, abertos=self.abertos).replace("\n", "&#10;")

    def click(self, x, y):
        self.toques.append((x, y))
        if 393 <= x <= 685 and 765 <= y <= 957:
            self.aberta = True
        for numero, (resposta, _corpo) in enumerate(self.comentarios):
            esquerda, alto = (280 if resposta else 160), 1350 + 420 * numero + 230
            if esquerda <= x <= esquerda + 147 and alto <= y <= alto + 70:
                self.abertos.add(numero)

    def swipe(self, *args):
        self.rolagens += 1

    def swipe_points(self, pontos, duracao=None):
        # O arrasto sem embalo (cursos_robo.arrastar_sem_embalo): do 1º ao último ponto, como o swipe.
        (x1, y1), (x2, y2) = pontos[0], pontos[-1]
        return self.swipe(x1, y1, x2, y2, duracao)


def test_os_comentarios_da_aula_so_lendo_no_comentarios_txt(tmp_path):
    # O único toque é na aba Comentários: nunca a caixa de escrever, o curtir, o responder, a ordem ou o menu de cada
    # um. A página rola até a lista parar de crescer.
    comentarios = COMENTARIOS_DA_AULA + [(False, "A planilha da aula 3 está no material?")]
    aula = AulaComComentarios(comentarios)
    feito = cursos_robo._ler_os_comentarios(aula, str(tmp_path), lambda segundos: None, lambda: "")
    # O "Ver mais" do comentário à vista também (pedido do Rafael, 28/11/2026, 22:1x); o que está fora do painel e atrás
    # do Próximo, não, e fica contado como fechado. A página que não anda mais (2 vezes) encerra a leitura.
    assert feito == (3, "", _numeros(1, 2, onde={cursos_robo.FECHADO_ATRAS_DO_PROXIMO: 2}))
    assert aula.toques == [(539, 861), (233, 1615)] and aula.rolagens == 3 and aula.abertos == {0}
    texto = (tmp_path / "comentarios.txt").read_text(encoding="utf-8")
    # Os 2 fechados vêm marcados no texto, e o cabeçalho diz onde ficaram (atrás do Próximo).
    assert texto.endswith("Quantas aulas tem o curso todo?\n\n↳ Bom dia! No módulo 1 são 3 aulas e no 2, mais "
                          "16.\n\nAtenciosamente,\nEquipe do curso [Ver mais fechado]\n\nA planilha da aula 3 está "
                          "no material? [Ver mais fechado]\n")
    assert '"Ver mais" abertos: 1; fechados: 2. Os fechados, no fim da leitura: 2 atrás do Próximo (marcados no ' \
        'texto).' in texto and "Pessoa" not in texto
    # Sem a aba na tela, nada é tocado nem escrito; o robô que pede o celular para a leitura no meio.
    sem_aba = AulaComComentarios(comentarios, com_a_aba=False)
    # O porquê vai nos números: sem ele, a aula de comentários desativados e a da aba que não foi tocada ficavam
    # iguais (aula 17 do curso 1, 30/11/2026).
    assert cursos_robo._ler_os_comentarios(sem_aba, str(tmp_path / "x"), lambda s: None, lambda: "") == (
        0, "", {**_numeros(0, 0), "sem_comentarios": cursos_robo.SEM_COMENTARIO_SEM_A_ABA})
    assert sem_aba.toques == [] and sem_aba.rolagens == 0
    parada = AulaComComentarios(comentarios)
    assert cursos_robo._ler_os_comentarios(parada, str(tmp_path), lambda s: None, lambda: "o robô pediu o celular") == (
        0, "o robô pediu o celular", _numeros(0, 0))


class AulaSemComentarios(AulaComComentarios):
    """
    A aula com a aba Comentários e nenhum comentário; desativados: o aviso do site no lugar da lista, com a aba aberta.
    """

    def __init__(self, desativados):
        super().__init__([])
        self.desativados = desativados

    def dump_hierarchy(self):
        tela = super().dump_hierarchy()
        if self.aberta and self.desativados:
            aviso = _no_da_tela("widget.TextView", "Comentários desativados", (60, 1010, 640, 1060))
            tela = tela.replace("</hierarchy>", aviso + "</hierarchy>")
        return tela


def test_a_aula_sem_comentario_diz_por_que(tmp_path, monkeypatch):
    # Na aula 17 do curso 1 (30/11/2026), 0 comentários e nenhum comentarios.txt: as telas guardadas não mostravam se a
    # aba foi tocada, e a aula de comentários desativados ficava igual à da aba que não abriu. Agora os números dizem.
    desativados = AulaSemComentarios(desativados=True)
    assert cursos_robo._ler_os_comentarios(desativados, str(tmp_path), lambda s: None, lambda: "") == (
        0, "", {**_numeros(0, 0), "sem_comentarios": cursos_robo.SEM_COMENTARIO_DESATIVADOS})
    assert desativados.toques == [(539, 861)] and not (tmp_path / "comentarios.txt").exists()
    vazia = AulaSemComentarios(desativados=False)
    assert cursos_robo._ler_os_comentarios(vazia, str(tmp_path), lambda s: None, lambda: "") == (
        0, "", {**_numeros(0, 0), "sem_comentarios": cursos_robo.SEM_COMENTARIO_LISTA_VAZIA})
    # A aba que existe mas não fica livre para o toque (atrás do Próximo, mesmo depois de a página rolar) não é tocada.
    monkeypatch.setattr(cursos_robo, "_livre_para_tocar", lambda xml, ponto: False)
    atras = AulaComComentarios(COMENTARIOS_DA_AULA)
    assert cursos_robo._ler_os_comentarios(atras, str(tmp_path), lambda s: None, lambda: "") == (
        0, "", {**_numeros(0, 0), "sem_comentarios": cursos_robo.SEM_COMENTARIO_FORA_DO_TOQUE})
    assert atras.toques == [] and atras.rolagens == cursos_robo.ROLAGENS_ATE_A_ABA
    # O registro da aula guardada diz o porquê, só com o texto fixo do código.
    info = {"telas": 1, "linhas": 1, "links": 0, "documento": None, "comentarios": 0,
            "sem_comentarios": cursos_robo.SEM_COMENTARIO_DESATIVADOS}
    assert cursos_robo.descrever_a_aula_guardada(info) == (
        "1 tela(s), 1 linha(s), 0 link(s), sem documento, sem comentário (comentários desativados)")


def test_so_o_ver_mais_dos_comentarios_a_vista_e_tocado():
    # Pedido do Rafael (28/11/2026, 22:1x, com a foto do celular): o comentário cortado na tela abre pelo "Ver mais".
    # Só ele, exato, dentro da aba Comentários: nunca a caixa de escrever, a ordem (Recentes), o menu de cada um, o
    # "Ver menos" do já aberto ou o "Ver mais" atrás do Próximo.
    tela = _pagina_com_comentarios(COMENTARIOS_DA_AULA).replace("\n", "&#10;")
    assert cursos_robo.ver_mais_dos_comentarios(tela) == [(233, 1615)]
    aberto = _pagina_com_comentarios(COMENTARIOS_DA_AULA, abertos={0}).replace("\n", "&#10;")
    assert cursos_robo.ver_mais_dos_comentarios(aberto) == []
    assert cursos_robo.ver_mais_dos_comentarios(_pagina_com_comentarios(COMENTARIOS_DA_AULA, aberta=False)) == []
    assert cursos_robo.ver_mais_dos_comentarios("") == []
    # O texto do comentário não muda com ele aberto (o Chrome já dava o texto inteiro).
    assert cursos_robo.comentarios_da_tela(aberto) == cursos_robo.comentarios_da_tela(tela)
    # No máximo VER_MAIS_DOS_COMENTARIOS na aula, e cada lugar uma vez só por tela.
    aula = AulaComComentarios(COMENTARIOS_DA_AULA)
    aula.aberta = True
    tela, tocados = cursos_robo._abrir_os_ver_mais(aula, aula.dump_hierarchy(), lambda s: None,
                                                   cursos_robo.VER_MAIS_DOS_COMENTARIOS)
    assert tocados == 0 and aula.toques == []
    tela, tocados = cursos_robo._abrir_os_ver_mais(aula, aula.dump_hierarchy(), lambda s: None, 0)
    assert tocados == 1 and aula.toques == [(233, 1615)] and cursos_robo.ver_mais_dos_comentarios(tela) == []


class ListaQueRolaPorDentro:
    """
    O Chrome de mentira com a aba Comentários como na tela guardada em 29/11/2026, às 00:39: a caixa de escrever e a
    ordem no alto do painel e, embaixo, a lista numa caixa que rola por dentro até o pé da tela, atrás da barra do
    Próximo. A leitura da tela só traz o que está na tela, e o comentário que rolou para cima da caixa vem com o lugar
    que teria, por cima da ordem e da caixa de escrever. O arrasto que começa dentro da parte da lista que se vê anda a
    lista o tanto do arrasto (o dedo parado no fim, swipe_points; embalo_parado, o tanto que ela anda assim mesmo, como
    a caixa da descrição em 29/11/2026, que andou 2,7 vezes) ou 2,5 vezes isso (o swipe, com o embalo); com a lista
    no fim, o arrasto anda a página, como no Chrome, até sobra_da_pagina (a página sobe com a caixa, e o pé da caixa
    sai de trás da barra do Próximo). longos: os comentários cortados, com o "Ver mais"; teimosos: os que não abrem com
    o toque. fora: os toques num "Ver mais" que não estava na parte que se vê (o dedo cairia em outra coisa);
    proibidos: os toques na caixa de escrever, na ordem, no Próximo ou em outra aba.
    """
    CAIXA, PROXIMO, ALTURA, BAIXO = (42, 1156, 1039, 2394), 2175, 420, 2394

    def __init__(self, quantos, longos, teimosos=(), sobra_da_pagina=0, embalo_parado=1):
        self.quantos, self.longos, self.teimosos = quantos, set(longos), set(teimosos)
        self.embalo_parado = embalo_parado
        self.deslocamento, self.abertos, self.toques = 0, set(), []
        self.fora, self.proibidos, self.arrastos = [], [], []
        self.pagina, self.sobra_da_pagina = 0, sobra_da_pagina

    def _alto(self, numero):
        return self.CAIXA[1] - self.pagina + 58 + numero * self.ALTURA - self.deslocamento

    def maximo(self):
        return max(0, 58 + self.quantos * self.ALTURA - (self.CAIXA[3] - self.CAIXA[1]))

    def _limites_da_caixa(self):
        return self.CAIXA[1] - self.pagina, self.CAIXA[3] - self.pagina

    def dump_hierarchy(self):
        itens, sobe = "", self.pagina
        for numero in range(self.quantos):
            y = self._alto(numero)
            if y + 300 <= 0 or y - 23 >= self.BAIXO:
                continue
            ver = ("Ver menos" if numero in self.abertos else "Ver mais") if numero in self.longos else ""
            itens += self._comentario_na_tela(numero, y, ver)
        alto, baixo = self._limites_da_caixa()
        caixa = ('<node class="android.view.View" resource-id="" text="" content-desc="" clickable="false" '
                 f'scrollable="true" bounds="[42,{alto}][1039,{baixo}]">{itens}</node>')
        abas = (_no_da_tela("view.View", "Módulos", (60, 590 - sobe, 336, 800 - sobe), "radix-_r_m_-trigger-modules",
                            True)
                + _no_da_tela("view.View", "Comentários", (398, 590 - sobe, 680, 800 - sobe),
                              "radix-_r_m_-trigger-coments", True)
                + _no_da_tela("view.View", "Anotações", (742, 590 - sobe, 1021, 800 - sobe),
                              "radix-_r_m_-trigger-notes", True))
        painel = _no_da_tela("view.View", "", (42, 847 - sobe, 1039, baixo), "radix-_r_m_-content-coments", filhos=(
            _no_da_tela("widget.EditText", "Escreva um comentário...", (196, 870 - sobe, 942, 978 - sobe),
                        clicavel=True)
            + _no_da_tela("widget.Spinner", "", (861, 1041 - sobe, 1039, 1091 - sobe), clicavel=True,
                          filhos=_no_da_tela("widget.TextView", "Recentes", (861, 1041 - sobe, 997, 1091 - sobe)))
            + caixa))
        proximo = _no_da_tela("widget.Button", "Próximo: Aula dois Próxima aula:", (0, 2175, 1080, 2394), clicavel=True)
        pagina = _no_da_tela("webkit.WebView", "", (0, 120, 1080, 2394), filhos=abas + painel + proximo)
        tela = _no_da_tela("widget.FrameLayout", "", (0, 0, 1080, 2520), filhos=pagina)
        return f"<hierarchy>{tela}</hierarchy>".replace("\n", "&#10;")

    def _comentario_na_tela(self, numero, y, ver):
        # O comentário que passa do pé da tela vem sem o pedaço de fora (o Chrome só dá o que está na tela).
        corpo = f"Comentário {numero} com o texto inteiro."
        return _comentario("AB", f"Pessoa {numero}", "há 2 meses", corpo if y + 300 <= self.BAIXO else corpo[:15],
                           160, y, ver)

    def _na_parte_que_se_ve(self, y):
        alto, baixo = self._limites_da_caixa()
        return alto <= y < min(self.PROXIMO, baixo)

    def click(self, x, y):
        self.toques.append((x, y))
        dentro, sobe = self._na_parte_que_se_ve(y), self.pagina
        for numero in self.longos:
            alto = self._alto(numero) + 230
            if 160 <= x <= 307 and alto <= y <= alto + 70:
                if not dentro:
                    self.fora.append((x, y))
                elif numero not in self.teimosos:
                    self.abertos.add(numero)
                return
        na_caixa_de_escrever = 196 <= x <= 942 and 870 - sobe <= y <= 978 - sobe
        na_ordem = 861 <= x <= 1039 and 1041 - sobe <= y <= 1091 - sobe
        if na_caixa_de_escrever or na_ordem or y >= self.PROXIMO or (590 - sobe <= y <= 800 - sobe
                                                                       and not 398 <= x <= 680):
            self.proibidos.append((x, y))

    def _arrastar(self, de, ate, embalo):
        self.arrastos.append((de, ate, embalo))
        if not self._na_parte_que_se_ve(de):
            return
        anda = int((de - ate) * embalo)
        # Como no Chrome: o arrasto fica com a lista enquanto ela pode andar para aquele lado; no fim dela, anda a
        # página.
        if (anda > 0 and self.deslocamento < self.maximo()) or (anda < 0 and self.deslocamento > 0):
            self.deslocamento = min(self.maximo(), max(0, self.deslocamento + anda))
        else:
            self.pagina = min(self.sobra_da_pagina, max(0, self.pagina + anda))

    def swipe(self, x1, y1, x2, y2, duracao=None):
        self._arrastar(y1, y2, 2.5)

    def swipe_points(self, pontos, duracao=None):
        self._arrastar(pontos[0][1], pontos[-1][1], self.embalo_parado)


class ListaQueCresce(ListaQueRolaPorDentro):
    """
    A mesma lista, com o comentário aberto pelo "Ver mais" crescendo (o texto inteiro em mais linhas) e empurrando para
    baixo os de baixo, como no Chrome: depois de cada toque, o "Ver mais" seguinte muda de lugar na mesma tela, às vezes
    para fora da parte da lista que se vê.
    """
    CRESCE = 0

    def _alto(self, numero):
        return super()._alto(numero) + self.CRESCE * len([aberto for aberto in self.abertos if aberto < numero])

    def maximo(self):
        return super().maximo() + self.CRESCE * len(self.abertos)


class ListaComParagrafos(ListaQueRolaPorDentro):
    """
    A mesma lista, com o texto de cada comentário em parágrafos, um nó para cada (paragrafos: {número: [parágrafos]}, o
    mais longo embaixo): o comentário que passa do pé da tela vem só com o 1º parágrafo e com o "Ver mais" junto, como
    na base. Com rotulo_como_texto, o "Ver mais" é um nó de texto que aceita toque, não um botão, e o rótulo dele vem na
    leitura da tela como os textos do comentário (o "Ver menos" que entrou no comentarios.txt da aula 6 do curso 5, em
    29/11/2026).
    """

    def __init__(self, quantos, longos, paragrafos, rotulo_como_texto=False, **outros):
        super().__init__(quantos, longos, **outros)
        self.paragrafos, self.rotulo_como_texto = paragrafos, rotulo_como_texto

    def _comentario_na_tela(self, numero, y, ver):
        partes = self.paragrafos.get(numero)
        if not partes:
            return super()._comentario_na_tela(numero, y, ver)
        if y + 300 > self.BAIXO:
            partes = partes[:1]
        x = 160
        textos = "".join(_no_da_tela("widget.TextView", parte, (x, y + 24 + 66 * vez, 1013, y + 84 + 66 * vez))
                         for vez, parte in enumerate(partes))
        classe = "view.View" if self.rotulo_como_texto else "widget.Button"
        return _no_da_tela("view.View", "", (x - 118, y - 23, 1013, y + 300), filhos=(
            _no_da_tela("widget.TextView", "AB", (x - 87, y, x - 63, y + 45))
            + _no_da_tela("widget.TextView", f"Pessoa {numero}", (x, y - 23, x + 300, y + 30))
            + _no_da_tela("widget.TextView", "há 2 meses", (x + 336, y - 18, x + 500, y + 21))
            + textos + _no_da_tela(classe, ver, (x, y + 230, x + 147, y + 300), clicavel=bool(ver))))


def _em_paragrafos(numero, comeco="Pergunta"):
    """Os parágrafos de um comentário de três, o mais longo embaixo e sem começar como o de cima."""
    return [f"{comeco} {numero}.", "Segue o passo a passo.",
            f"O material completo do módulo {numero} fica na aba de arquivos, logo abaixo do vídeo da aula."]


def test_o_comentario_cortado_no_pe_da_tela_e_o_mesmo_inteiro_com_o_paragrafo_mais_longo_embaixo(tmp_path):
    # Pacote das 10:13 de 29/11/2026 (aulas 2 e 6 do curso 5): "Ver mais" já abertos vieram contados como fechados,
    # "fora da tela". O comentário era reconhecido pelo texto mais longo junto do botão: no pé da tela, cortado, só o
    # parágrafo de cima; inteiro, o de baixo, mais longo. Os dois viravam dois comentários, e o do pedaço, que nunca
    # abria, ficava fechado. Agora é o texto inteiro do bloco do comentário: o pedaço é o começo do inteiro.
    aula = ListaComParagrafos(6, longos=range(6), paragrafos={numero: _em_paragrafos(numero) for numero in range(6)},
                              sobra_da_pagina=400)
    feito = cursos_robo._ler_os_comentarios(aula, str(tmp_path), lambda s: None, lambda: "")
    assert feito == (6, "", _numeros(6, 0))
    assert aula.abertos == set(range(6)) and aula.fora == [] and aula.proibidos == []
    texto = (tmp_path / "comentarios.txt").read_text(encoding="utf-8")
    assert texto.strip().split("\n\n")[1:] == ["\n".join(_em_paragrafos(numero)) for numero in range(6)]
    assert cursos_robo.MARCA_DO_FECHADO not in texto


def test_as_respostas_do_mesmo_modelo_sao_comentarios_diferentes_e_so_o_que_nao_abriu_fica_fechado(tmp_path):
    # As respostas da equipe do curso seguem um modelo, com os mesmos parágrafos: pelo parágrafo mais longo, duas
    # viravam uma, o aberto de uma escondia o fechado da outra, e a marca de um fechado caía nas duas (aula 6 do curso
    # 5, em 29/11/2026: 1 fechado contado e 2 marcados). Cada comentário é o texto inteiro do bloco dele.
    paragrafos = {0: _em_paragrafos(9, "Sim, pode usar"), 1: _em_paragrafos(9, "Não, só no módulo 2")}
    aula = ListaComParagrafos(4, longos={0, 1}, teimosos={1}, paragrafos=paragrafos)
    feito = cursos_robo._ler_os_comentarios(aula, str(tmp_path), lambda s: None, lambda: "")
    assert feito == (4, "", _numeros(1, 1, onde={cursos_robo.FECHADO_DENTRO_DA_LISTA: 1}))
    assert aula.abertos == {0} and aula.fora == [] and aula.proibidos == []
    comentarios = (tmp_path / "comentarios.txt").read_text(encoding="utf-8").strip().split("\n\n")[1:]
    assert [comentario.endswith(cursos_robo.MARCA_DO_FECHADO) for comentario in comentarios] == [
        False, True, False, False]


def test_o_rotulo_do_ver_mais_que_vem_como_texto_nao_entra_no_comentario(tmp_path):
    # Na aula 6 do curso 5 (29/11/2026), um "Ver menos" entrou no comentarios.txt como a última linha de uma resposta:
    # o rótulo do botão às vezes vem na leitura da tela como os textos do comentário. Ele nunca é parte do texto, e o
    # comentário aberto continua o mesmo do fechado.
    paragrafos = {numero: _em_paragrafos(numero) for numero in range(4)}
    aula = ListaComParagrafos(4, longos=range(4), paragrafos=paragrafos, rotulo_como_texto=True, sobra_da_pagina=400)
    assert cursos_robo.comentarios_da_tela(aula.dump_hierarchy())[0] == "\n".join(_em_paragrafos(0))
    assert [texto for _rotulo, _caixa, texto in cursos_robo.botoes_ver_dos_comentarios(aula.dump_hierarchy())][:1] == [
        "\n".join(_em_paragrafos(0))]
    feito = cursos_robo._ler_os_comentarios(aula, str(tmp_path), lambda s: None, lambda: "")
    assert feito == (4, "", _numeros(4, 0))
    texto = (tmp_path / "comentarios.txt").read_text(encoding="utf-8")
    assert texto.strip().split("\n\n")[1:] == ["\n".join(_em_paragrafos(numero)) for numero in range(4)]
    assert "\nVer m" not in texto


def test_o_rastro_de_cada_ver_mais_fechado_vai_ao_cabecalho_do_comentarios_txt(tmp_path):
    # Os fechados das aulas 2 e 6 do curso 5 (29/11/2026) vieram "fora da tela", sem como saber se o toque chegou a
    # eles: o cabeçalho diz, de cada fechado, em quantas leituras da tela o botão dele apareceu, em que lugar e quantos
    # toques levou (só números e palavras fixas).
    teimoso = ListaQueRolaPorDentro(4, longos={0, 1}, teimosos={1})
    cursos_robo._ler_os_comentarios(teimoso, str(tmp_path), lambda s: None, lambda: "")
    texto = (tmp_path / "comentarios.txt").read_text(encoding="utf-8").split("\n\n")[0]
    assert re.search(r"Cada fechado, na ordem do texto: o 1º, visto em \d+ leituras da tela \(\d+ dentro da lista\), "
                     r"[1-9]\d* toques?\.", texto)
    atras = ListaQueRolaPorDentro(4, longos={3})
    cursos_robo._ler_os_comentarios(atras, str(tmp_path), lambda s: None, lambda: "")
    texto = (tmp_path / "comentarios.txt").read_text(encoding="utf-8").split("\n\n")[0]
    assert re.search(r"o 1º, visto em \d+ leituras da tela \(\d+ atrás do Próximo\), 0 toques\.", texto)
    assert cursos_robo.rastro_em_palavras({}) == "visto em 0 leituras da tela, 0 toques"
    assert cursos_robo.rastro_em_palavras({"leituras": 1, "toques": 1, "dentro da lista": 1}) == (
        "visto em 1 leitura da tela (1 dentro da lista), 1 toque")


def test_o_mesmo_comentario_pelo_comeco_ou_pelo_trecho_unico():
    # O pedaço do pé da tela é o começo do inteiro; um texto dentro do outro só com pelo menos 40 letras e num só.
    modelo = "Qualquer dúvida, estamos à disposição por aqui mesmo!"
    assert cursos_robo._o_mesmo_comentario("Pergunta 1.", ["Outro.", "Pergunta 1.\nSegue."]) == 1
    assert cursos_robo._o_mesmo_comentario("Pergunta 1.\nSegue.", ["Pergunta 1."]) == 0
    assert cursos_robo._o_mesmo_comentario(modelo, [f"Sim.\n{modelo}"]) == 0
    assert cursos_robo._o_mesmo_comentario(modelo, [f"Sim.\n{modelo}", f"Não.\n{modelo}"]) is None
    assert cursos_robo._o_mesmo_comentario("à disposição", ["Sim, à disposição."]) is None
    assert cursos_robo._o_mesmo_comentario("", ["A"]) is None
    estados = {}
    assert cursos_robo._marcar_o_ver_mais(estados, "Pergunta 1.", "Ver mais") == "Pergunta 1."
    assert cursos_robo._marcar_o_ver_mais(estados, "Pergunta 1.\nSegue.", "Ver menos") == "Pergunta 1.\nSegue."
    assert estados == {"Pergunta 1.\nSegue.": "Ver menos"}


def test_so_o_ver_mais_de_dentro_da_lista_que_rola_por_dentro_e_tocado():
    # A tela guardada pelo explorar em 29/11/2026, às 00:39: o "Ver mais" de um comentário que rolou para cima da caixa
    # da lista vem na leitura da tela por cima da ordem e da caixa de escrever, e o dedo cairia nelas. Só o de dentro da
    # parte da lista que se vê (da ordem para baixo, até o Próximo) é tocado.
    aula = ListaQueRolaPorDentro(6, longos={1, 3})
    aula.deslocamento = 864
    tela = aula.dump_hierarchy()
    assert cursos_robo.janela_dos_comentarios(tela) == (42, 1156, 1039, 2175)
    assert [rotulo for rotulo, _caixa, _texto in cursos_robo.botoes_ver_dos_comentarios(tela)] == ["Ver mais"] * 2
    assert cursos_robo.ver_mais_dos_comentarios(tela) == [(233, 1875)]
    # O texto de cada comentário reconhece o "Ver mais" dele.
    assert [texto for _r, _c, texto in cursos_robo.botoes_ver_dos_comentarios(tela)] == [
        "Comentário 1 com o texto inteiro.", "Comentário 3 com o texto inteiro."]
    # Sem a aba aberta, nada.
    assert cursos_robo.janela_dos_comentarios("<hierarchy/>") is None
    assert cursos_robo.botoes_ver_dos_comentarios("") == []


def test_os_comentarios_da_lista_que_rola_por_dentro_sao_lidos_pelo_bloco_de_cada_um():
    # Na aula 10 do curso 4 (29/11/2026), as iniciais do comentário seguinte, em letra minúscula e maiúscula, entraram
    # no fim de uma resposta: na lista que rola por dentro, cada comentário é lido pelo bloco dele, do que vem depois da
    # hora; o bloco cortado no alto, sem a hora, fica para a leitura em que ele aparece inteiro.
    aula = ListaQueRolaPorDentro(3, longos=())
    tela = aula.dump_hierarchy()
    cortado = _no_da_tela("view.View", "", (42, 2300, 1013, 2394), filhos=(
        _no_da_tela("widget.TextView", "cN", (60, 2330, 110, 2375))
        + _no_da_tela("widget.TextView", "Pessoa 9", (160, 2310, 399, 2360))))
    sem_hora = _no_da_tela("view.View", "", (160, 1000, 1013, 1150), filhos=_no_da_tela(
        "widget.TextView", "o fim de uma resposta de cima", (280, 1000, 1013, 1150)))
    alto_da_lista, fim_da_lista = ('bounds="[42,1156][1039,2394]">',
                                   '</node></node><node class="android.widget.Button" resource-id="" text="Próximo')
    assert tela.count(alto_da_lista) == 1 and tela.count(fim_da_lista) == 1
    tela = tela.replace(alto_da_lista, alto_da_lista + sem_hora).replace(fim_da_lista, cortado + fim_da_lista)
    assert cursos_robo.comentarios_da_tela(tela) == [f"Comentário {numero} com o texto inteiro." for numero in range(3)]


def test_juntar_os_comentarios_fica_com_o_inteiro_do_que_passava_do_pe_da_tela():
    # O comentário cortado no pé de uma tela é o começo do mesmo na seguinte: fica o inteiro, sem repetir.
    assert cursos_robo.juntar_os_comentarios(["A", "B", "C, cor"], ["B", "C, cortado no pé", "D"]) == [
        "A", "B", "C, cortado no pé", "D"]
    # Dois comentários iguais seguidos (a mesma pergunta duas vezes) continuam dois.
    assert cursos_robo.juntar_os_comentarios(["X", "A"], ["A", "A", "B"]) == ["X", "A", "A", "B"]
    assert cursos_robo.juntar_os_comentarios(["A"], ["B"]) == ["A", "B"]
    assert cursos_robo.juntar_os_comentarios([], ["A"]) == ["A"]
    # A lista que voltou (ver_mais_que_passou) mostra de novo os do meio: nada se repete, e fica o inteiro.
    assert cursos_robo.juntar_os_comentarios(list("ABCDEF"), ["B", "C", "D"]) == list("ABCDEF")
    assert cursos_robo.juntar_os_comentarios(["A", "B", "C, cor", "D"], ["B", "C, cortado"]) == [
        "A", "B", "C, cortado", "D"]
    # A resposta que veio sem a marca numa tela e com ela na outra é a mesma: fica uma, com a marca (um comentário
    # nunca vem com ela), também na lista que voltou.
    assert cursos_robo.juntar_os_comentarios(["A", "↳ B", "↳ C, cor"], ["B", "↳ C, cortado", "↳ D"]) == [
        "A", "↳ B", "↳ C, cortado", "↳ D"]
    assert cursos_robo.juntar_os_comentarios(["A", "↳ B", "↳ C", "D"], ["B", "↳ C"]) == ["A", "↳ B", "↳ C", "D"]


class ListaComRespostasDeRespostas(ListaQueRolaPorDentro):
    """
    A mesma lista, com as respostas e as respostas a uma resposta mais à direita (niveis: {número: 1 ou 2}, o recuo do
    texto, como na aula 7 do curso 5 em 30/11/2026), sem as setas de abrir as respostas.
    """

    def __init__(self, quantos, niveis):
        super().__init__(quantos, longos=())
        self.niveis = niveis

    def _comentario_na_tela(self, numero, y, ver):
        corpo = f"Comentário {numero} com o texto inteiro."
        return _comentario("AB", f"Pessoa {numero}", "há 2 meses", corpo if y + 300 <= self.BAIXO else corpo[:15],
                           160 + 120 * self.niveis.get(numero, 0), y, ver)


def test_a_tela_so_de_respostas_no_meio_da_lista_nao_repete_os_comentarios(tmp_path):
    # Na aula 7 do curso 5 (30/11/2026), um bloco de 4 respostas entrou três vezes no comentarios.txt: a tela do meio
    # da lista com uma resposta e as respostas a ela, sem nenhum comentário, media a esquerda pela resposta, que
    # perdia a marca; o bloco não batia com o já lido e entrava de novo. A esquerda vem das telas de antes.
    niveis = {1: 1, **{numero: 2 for numero in range(2, 10)}}
    aula = ListaComRespostasDeRespostas(12, niveis)
    so_respostas = []
    for deslocamento in range(0, aula.maximo() + 1, 50):
        aula.deslocamento = deslocamento
        textos = [texto for _x, texto in cursos_robo._comentarios_e_o_x(aula.dump_hierarchy())]
        if textos and not any(texto.startswith(("Comentário 0 ", "Comentário 10 ")) for texto in textos):
            so_respostas.append(deslocamento)
    assert so_respostas, "o teste precisa de uma tela só de respostas"
    aula.deslocamento = so_respostas[0]
    tela = aula.dump_hierarchy()
    assert cursos_robo.comentarios_da_tela(tela)[0] == "Comentário 1 com o texto inteiro."
    esquerda = cursos_robo.esquerda_dos_comentarios(_pagina_com_comentarios(COMENTARIOS_DA_AULA))
    assert esquerda == 160 and cursos_robo.esquerda_dos_comentarios(tela, esquerda) == 160
    assert cursos_robo.comentarios_da_tela(tela, esquerda)[0] == "↳ Comentário 1 com o texto inteiro."
    assert cursos_robo.esquerda_dos_comentarios("<hierarchy/>") is None
    aula.deslocamento = 0
    feito = cursos_robo._ler_os_comentarios(aula, str(tmp_path), lambda s: None, lambda: "")
    assert feito == (12, "", _numeros(0, 0))
    comentarios = (tmp_path / "comentarios.txt").read_text(encoding="utf-8").strip().split("\n\n")[1:]
    assert comentarios == [("↳ " if numero in niveis else "") + f"Comentário {numero} com o texto inteiro."
                           for numero in range(12)]


def test_a_lista_dos_comentarios_rola_por_dentro_ate_o_fim_e_todo_ver_mais_abre(tmp_path):
    # Mensagem do Rafael (29/11/2026, 00:3x), vendo o celular: "vc viu os comentários mas não clicou nos ver mais dos
    # comentários, tinha vários comentários com isso". A lista anda por dentro da caixa dela, sem o embalo, uns 3/5 da
    # parte que se vê de cada vez, até parar de andar, e todo "Ver mais" passa por essa parte e é tocado lá.
    aula = ListaQueRolaPorDentro(9, longos={0, 2, 3, 5, 7})
    feito = cursos_robo._ler_os_comentarios(aula, str(tmp_path), lambda s: None, lambda: "")
    assert feito == (9, "", _numeros(5, 0))
    assert aula.abertos == {0, 2, 3, 5, 7} and aula.fora == [] and aula.proibidos == []
    assert aula.deslocamento == aula.maximo()
    # O dedo sempre dentro da parte da lista que se vê e parado antes de sair da tela.
    assert aula.arrastos and all(embalo == 1 and 1156 < de < 2175 and 1156 < ate < 2175
                                 for de, ate, embalo in aula.arrastos)
    texto = (tmp_path / "comentarios.txt").read_text(encoding="utf-8")
    assert texto.strip().split("\n\n")[1:] == [f"Comentário {numero} com o texto inteiro." for numero in range(9)]
    assert '"Ver mais" abertos: 5; fechados: 0.' in texto


def test_o_ver_mais_que_nao_abre_fica_contado_como_fechado(tmp_path):
    # O "Ver mais" que continua depois do toque (ou que nunca passou pela parte da lista que se vê) conta como fechado,
    # para o Claude ver na conferência e mandar a aula de novo.
    aula = ListaQueRolaPorDentro(4, longos={0, 1}, teimosos={1})
    feito = cursos_robo._ler_os_comentarios(aula, str(tmp_path), lambda s: None, lambda: "")
    assert feito == (4, "", _numeros(1, 1, onde={cursos_robo.FECHADO_DENTRO_DA_LISTA: 1}))
    assert aula.abertos == {0} and aula.fora == [] and aula.proibidos == []


@pytest.mark.parametrize("cresce", [140, 260])
def test_cada_ver_mais_abre_com_o_comentario_aberto_empurrando_os_de_baixo(tmp_path, cresce):
    # Lembrete do Rafael (29/11/2026, 01:1x): "nos comentários pode ter mais de um comentário com a opção de clicar em
    # ver mais". Com todos os comentários cortados, cada tela tem mais de um "Ver mais", e o comentário aberto cresce
    # e empurra o seguinte para baixo: com 140, o seguinte continua na parte que se vê, num lugar novo; com 260, sai
    # dela e só volta na tela seguinte. A tela é lida de novo depois de cada toque, e todos abrem, sem toque fora da
    # lista. O do último, atrás da barra do Próximo com a lista no fim, sai de trás dela quando o arrasto anda a página.
    aula = ListaQueCresce(7, longos=range(7), sobra_da_pagina=400)
    aula.CRESCE = cresce
    feito = cursos_robo._ler_os_comentarios(aula, str(tmp_path), lambda s: None, lambda: "")
    assert feito == (7, "", _numeros(7, 0))
    assert aula.abertos == set(range(7)) and aula.fora == [] and aula.proibidos == []
    # O toque na aba e um em cada "Ver mais", nenhum repetido.
    assert len(aula.toques) == 1 + 7 and aula.deslocamento == aula.maximo() and aula.pagina > 0
    texto = (tmp_path / "comentarios.txt").read_text(encoding="utf-8")
    assert texto.strip().split("\n\n")[1:] == [f"Comentário {numero} com o texto inteiro." for numero in range(7)]


def test_o_ultimo_ver_mais_atras_da_barra_do_proximo_sem_a_pagina_andar_fica_contado_como_fechado(tmp_path):
    # Com a lista no fim e a página sem como andar, o "Ver mais" do último comentário fica atrás da barra do Próximo: o
    # toque cairia no Próximo, então ele fica como está e conta como fechado, para o Claude ver na conferência (o texto
    # inteiro do comentário vem do mesmo jeito).
    aula = ListaQueRolaPorDentro(4, longos={3})
    feito = cursos_robo._ler_os_comentarios(aula, str(tmp_path), lambda s: None, lambda: "")
    assert feito == (4, "", _numeros(0, 1, onde={cursos_robo.FECHADO_ATRAS_DO_PROXIMO: 1}))
    assert aula.abertos == set() and aula.fora == [] and aula.proibidos == [] and aula.deslocamento == aula.maximo()
    assert "Comentário 3 com o texto inteiro." in (tmp_path / "comentarios.txt").read_text(encoding="utf-8")


@pytest.mark.parametrize("embalo", [2.7, 5.0, 8.0])
def test_a_lista_dos_comentarios_que_anda_mais_que_o_arrasto_abre_todo_ver_mais(tmp_path, embalo):
    # A lista dos comentários rola por dentro como a caixa da descrição, que andou 2,7 vezes o arrasto em 29/11/2026,
    # também com o dedo parado no fim: com os 3/5 de sempre, cada arrasto andava a lista mais que a parte que se vê, e
    # os "Ver mais" do meio passavam direto. Com o tanto medido, cada rolagem anda os 3/5; a 1ª, que supõe 3 vezes, anda
    # mais com 5 e com 8, e o "Ver mais" que passa direto por ela volta (a lista arrastada para baixo por dentro dela),
    # sem repetir no comentarios.txt os comentários que a volta mostra de novo.
    aula = ListaQueRolaPorDentro(12, longos=range(12), sobra_da_pagina=400, embalo_parado=embalo)
    feito = cursos_robo._ler_os_comentarios(aula, str(tmp_path), lambda s: None, lambda: "")
    assert feito == (12, "", _numeros(12, 0))
    assert aula.abertos == set(range(12)) and aula.fora == [] and aula.proibidos == []
    # O dedo sempre dentro da parte da lista que se vê; para baixo, só com texto da lista por cima dela.
    assert all(1156 < de < 2175 and 1156 < ate < 2175 for de, ate, _embalo in aula.arrastos)
    texto = (tmp_path / "comentarios.txt").read_text(encoding="utf-8")
    assert texto.strip().split("\n\n")[1:] == [f"Comentário {numero} com o texto inteiro." for numero in range(12)]


class ListaCortadaNoPe(ListaQueRolaPorDentro):
    """
    A mesma lista como o celular a dá (aulas 15 e 16 do curso 4, 29/11/2026): a caixa dela vai até o pé da tela, e o
    Chrome só dá o que está na tela; o comentário que passa do pé vem cortado ali, também a caixa dele.
    """

    def dump_hierarchy(self):
        def cortar(achado):
            x1, y1, x2, y2 = map(int, achado.groups())
            return f'bounds="[{x1},{min(y1, self.BAIXO)}][{x2},{min(y2, self.BAIXO)}]"'
        return re.sub(r'bounds="\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]"', cortar, super().dump_hierarchy())


def test_a_lista_cortada_no_pe_da_tela_anda_pelo_tanto_medido(tmp_path):
    # Aulas 15 e 16 do curso 4 (29/11/2026): a lista dos comentários vai até o pé da tela, e o Chrome só dá o que está
    # nela, então o texto parecia sempre no fim da caixa: a medida ficava nos 3 da 1ª vez, e a lista andava um terço do
    # pedido por arrasto (69 arrastos para 30 comentários), perto do limite de rolagens. A medida vale quando a
    # seguinte dá quase o mesmo tanto: a lista cortada anda como a inteira, e todo "Ver mais" abre.
    arrastos = {}
    for classe in (ListaQueRolaPorDentro, ListaCortadaNoPe):
        aula, rolagem = classe(30, longos=range(0, 30, 3)), cursos_robo.RolagemPorDentro()
        feito = cursos_robo._ler_os_comentarios(aula, str(tmp_path), lambda s: None, lambda: "", rolagem)
        assert feito == (30, "", _numeros(10, 0)) and aula.deslocamento == aula.maximo()
        assert rolagem.razao == pytest.approx(1.0) and aula.fora == [] and aula.proibidos == []
        arrastos[classe] = len(aula.arrastos)
    assert arrastos[ListaCortadaNoPe] <= arrastos[ListaQueRolaPorDentro] + 1 < 30
    texto = (tmp_path / "comentarios.txt").read_text(encoding="utf-8")
    assert texto.strip().split("\n\n")[1:] == [f"Comentário {numero} com o texto inteiro." for numero in range(30)]


def test_a_medida_da_caixa_cortada_no_pe_vale_com_a_seguinte_parecida():
    # Na caixa que vai até o pé da tela, a medida espera a seguinte e vale com ela quase igual (a maior das duas); a do
    # fim de verdade, que anda menos que o arrasto pediria, não acha a parecida, e a medida continua a de antes.
    aula, rolagem = ListaCortadaNoPe(30, longos=()), cursos_robo.RolagemPorDentro()
    limites, janela = (42, 1156, 1039, 2394), (42, 1156, 1039, 2175)
    assert rolagem.rolar(aula, aula.dump_hierarchy(), limites, janela, 563)
    assert rolagem.medir(aula.dump_hierarchy()) == 189 and rolagem.razao == 3.0
    assert rolagem.rolar(aula, aula.dump_hierarchy(), limites, janela, 563)
    assert rolagem.medir(aula.dump_hierarchy()) == 189 and rolagem.razao == pytest.approx(1.0)
    aula.deslocamento = aula.maximo() - 100
    assert rolagem.rolar(aula, aula.dump_hierarchy(), limites, janela, 563)
    assert rolagem.medir(aula.dump_hierarchy()) == 100 and rolagem.razao == pytest.approx(1.0)
    assert rolagem.medidas == [[189, 189], [189, 189], [565, 100]]
    # A leitura sem o arrasto antes não gasta a medida que espera a seguinte.
    outra = cursos_robo.RolagemPorDentro()
    aula.deslocamento = 0
    assert outra.rolar(aula, aula.dump_hierarchy(), limites, janela, 563) and outra.medir(aula.dump_hierarchy()) == 189
    assert outra.medir(aula.dump_hierarchy()) is None
    assert outra.rolar(aula, aula.dump_hierarchy(), limites, janela, 563) and outra.medir(aula.dump_hierarchy()) == 189
    assert outra.razao == pytest.approx(1.0)


def test_a_lista_que_ainda_anda_no_limite_de_rolagens_fica_anotada_sem_o_fim(monkeypatch, tmp_path):
    # A lista que não para de andar nas ROLAGENS_DOS_COMENTARIOS rolagens fica com o fim de fora: o aula.json, o
    # comentarios.txt e o registro dizem, para o Claude ver na conferência e mandar a aula de novo.
    monkeypatch.setattr(cursos_robo, "ROLAGENS_DOS_COMENTARIOS", 2)
    aula = ListaQueRolaPorDentro(30, longos=())
    quantos, porque, numeros = cursos_robo._ler_os_comentarios(aula, str(tmp_path), lambda s: None, lambda: "")
    assert porque == "" and 0 < quantos < 30 and numeros == _numeros(0, 0, sem_o_fim=1)
    texto = (tmp_path / "comentarios.txt").read_text(encoding="utf-8")
    assert "A lista ainda andava depois de 2 rolagens: faltou o fim dela." in texto
    info = {"telas": 1, "linhas": 2, "links": 0, "comentarios": quantos, **numeros}
    assert cursos_robo.descrever_a_aula_guardada(info) == (
        f"1 tela(s), 2 linha(s), 0 link(s), sem documento, {quantos} comentário(s), a lista dos comentários sem o fim")


def _aba_com_botoes():
    """A aba Comentários com um "Ver respostas" num comentário, um "Carregar mais" no fim e o nome com toque."""
    bloco = _no_da_tela("view.View", "", (42, 1177, 1013, 1560), filhos=(
        _no_da_tela("widget.Button", "", (958, 1180, 1013, 1235), "radix-menu-0", True)
        + _no_da_tela("widget.TextView", "AB", (73, 1200, 97, 1245))
        + _no_da_tela("widget.TextView", "Pessoa Um", (160, 1177, 460, 1230), clicavel=True)
        + _no_da_tela("widget.TextView", "há 2 meses", (496, 1182, 660, 1221))
        + _no_da_tela("widget.TextView", "Gostei da aula.", (160, 1224, 1013, 1430))
        + _no_da_tela("widget.Button", "Ver mais", (160, 1430, 307, 1500), clicavel=True)
        + _no_da_tela("widget.Button", "Ver respostas (2)", (160, 1500, 460, 1560), clicavel=True)))
    carregar = _no_da_tela("widget.Button", "Carregar mais", (160, 1600, 500, 1660), clicavel=True)
    caixa = ('<node class="android.view.View" resource-id="" text="" content-desc="" clickable="false" '
             f'scrollable="true" bounds="[42,1156][1039,2394]">{bloco + carregar}</node>')
    painel = _no_da_tela("view.View", "", (42, 847, 1039, 2394), "radix-_r_m_-content-coments", filhos=(
        _no_da_tela("widget.EditText", "Escreva um comentário...", (196, 870, 942, 978), clicavel=True)
        + _no_da_tela("widget.Spinner", "", (861, 1041, 1039, 1091), clicavel=True,
                      filhos=_no_da_tela("widget.TextView", "Recentes", (861, 1041, 997, 1091), clicavel=True))
        + caixa))
    aba = _no_da_tela("view.View", "Comentários", (398, 590, 680, 800), "radix-_r_m_-trigger-coments", True)
    pagina = _no_da_tela("webkit.WebView", "", (0, 120, 1080, 2394), filhos=aba + painel)
    return f"<hierarchy>{_no_da_tela('widget.FrameLayout', '', (0, 0, 1080, 2520), filhos=pagina)}</hierarchy>"


def test_os_botoes_da_aba_sem_o_toque_vao_ao_comentarios_txt_sem_os_nomes(tmp_path):
    # Um "carregar mais" no fim da lista esconde comentários: o rótulo de cada botão da aba que o robô não toca vai ao
    # comentarios.txt, para o Claude ver, e nenhum deles é tocado. O nome de quem escreveu nunca vai, nem quando aceita
    # toque; o menu sem rótulo, a ordem e a caixa de escrever também não. O "Ver respostas" de um comentário é tocado,
    # só para ler (P347 1, 30/11/2026), e conta à parte.
    tela = _aba_com_botoes()
    assert cursos_robo.botoes_sem_toque_dos_comentarios(tela) == {"Carregar mais"}
    assert cursos_robo.botoes_sem_toque_dos_comentarios("<hierarchy/>") == set()

    class Parada:
        def __init__(self):
            self.toques, self.arrastos = [], []

        def dump_hierarchy(self):
            return tela

        def click(self, x, y):
            self.toques.append((x, y))

        def swipe_points(self, pontos, duracao=None):
            self.arrastos.append(pontos)

    celular = Parada()
    quantos, porque, numeros = cursos_robo._ler_os_comentarios(celular, str(tmp_path), lambda s: None, lambda: "")
    assert (quantos, porque) == (1, "") and numeros == _numeros(
        0, 1, botoes=1, onde={cursos_robo.FECHADO_DENTRO_DA_LISTA: 1}, respostas=(0, 1))
    # Só a aba, o "Ver mais" e o "Ver respostas" (que nesta tela parada não abrem e ficam contados como fechados).
    assert celular.toques[0] == (539, 695) and set(celular.toques[1:]) == {(233, 1465), (310, 1530)}
    assert celular.toques.count((310, 1530)) <= cursos_robo.TOQUES_POR_RESPOSTAS
    texto = (tmp_path / "comentarios.txt").read_text(encoding="utf-8")
    assert 'Botões da aba sem o toque: "Carregar mais".' in texto and "Pessoa" not in texto
    assert '"Visualizar respostas" abertos: 0; fechados: 1.' in texto
    # O fechado vem marcado: o comentário é reconhecido pelo texto do bloco dele, não pelo rótulo mais longo junto do
    # botão (o "Ver respostas (2)" era mais longo que o comentário, e a marca não caía em nenhum).
    assert texto.endswith("\n\nGostei da aula. [Ver mais fechado]\n")


def test_o_ver_mais_que_passou_por_cima_da_lista_volta_so_o_texto_que_ela_tem_por_cima():
    # Na tela guardada às 00:39 de 29/11/2026, o comentário que rolou para cima da caixa continua na leitura da tela,
    # com o "Ver mais" por cima da ordem: a lista volta até ele ficar no meio da parte que se vê, no máximo
    # VOLTAS_POR_VER_MAIS vezes por comentário; com a lista no alto, nada volta.
    aula = ListaQueRolaPorDentro(6, longos={1, 3})
    aula.deslocamento = 864
    tela, voltas = aula.dump_hierarchy(), {}
    # O "Ver mais" do comentário 1 está em 1000 a 1070, e o meio da parte que se vê, em 1665.
    assert cursos_robo.ver_mais_que_passou(tela, voltas) == 1035 - 1665
    assert cursos_robo.ver_mais_que_passou(tela, voltas) == 1035 - 1665
    assert cursos_robo.ver_mais_que_passou(tela, voltas) == 0
    assert cursos_robo.ver_mais_que_passou(ListaQueRolaPorDentro(6, longos={1, 3}).dump_hierarchy(), {}) == 0
    assert cursos_robo.ver_mais_que_passou("<hierarchy/>", {}) == 0


def test_a_lista_quase_fora_da_tela_rola_pela_pagina():
    # Com pouco da lista à vista (a aba aberta no pé da tela), a página rola, sem o embalo; com a lista à vista, ela
    # anda por dentro, com o dedo dentro dela. Sem medida ainda, o arrasto supõe que a lista anda RAZAO_DA_CAIXA vezes
    # ele (os 3/5 da parte que se vê, 563 px, divididos por 3), e o dedo termina com o passo devagar de 2 px.
    class Dedo:
        def __init__(self):
            self.arrastos = []

        def swipe_points(self, pontos, duracao=None):
            self.arrastos.append((pontos[0], pontos[-1]))

    aula, dedo = ListaQueRolaPorDentro(6, longos=()), Dedo()
    cursos_robo.rolar_os_comentarios(dedo, aula.dump_hierarchy())
    assert dedo.arrastos == [((540, 2135), (540, 1946))]
    baixa = aula.dump_hierarchy().replace("[42,1156][1039,2394]", "[42,2000][1039,2394]")
    dedo.arrastos = []
    cursos_robo.rolar_os_comentarios(dedo, baixa)
    assert dedo.arrastos == [((540, 1800), (540, 898))]


def test_a_aula_guardada_leva_os_comentarios(monkeypatch, tmp_path):
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    monkeypatch.setattr(cursos_robo, "_ler_a_aula", lambda d, pasta, pausa, vigiar, rolagem=None,
                    memoria=False: (
        {"telas": 1, "slides": 0, "linhas": 2, "links": 0, "links_abertos": 0, "links_sem_endereco": 0,
         "documento": None}, ""))
    # A página de mentira dos comentários não tem o alto da página (a subida tem os testes dela).
    monkeypatch.setattr(cursos_robo, "subir_ao_andamento", lambda d, pausa: (True, ""))
    pasta, info = cursos_robo.guardar_a_aula_sem_video(AulaComComentarios(COMENTARIOS_DA_AULA), 4, 1, **SEM_ESPERA)
    assert info["comentarios"] == 2 and os.path.isfile(os.path.join(pasta, "comentarios.txt"))
    assert info["ver_mais_abertos"] == 1 and info["ver_mais_fechados"] == 1
    assert cursos_robo.descrever_a_aula_guardada(info) == "1 tela(s), 2 linha(s), 0 link(s), sem documento, " \
        "2 comentário(s) (1 Ver mais aberto(s), 1 fechado(s))"


def test_aula_ainda_sendo_escrita_fica_fora_do_pacote_e_do_apagar(monkeypatch, tmp_path):
    # P332 1: com o curso o dia todo, o exportar roda no meio da gravação; a pasta que o ajudante ainda escreve (sem o
    # aula.json, que vem por último) não vai ao pacote nem sai no apagar. A esquecida pela metade há mais de 6 h vai.
    pasta = tmp_path / "aulas"
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(pasta))
    pronta, esquecida, escrevendo = ("20261128-160000-c04-a001", "20261128-090000-c04-a002",
                                     "20261128-163000-c04-a003")
    for nome in (pronta, esquecida, escrevendo):
        (pasta / nome).mkdir(parents=True)
        (pasta / nome / "tela_000010.jpg").write_bytes(b"foto")
    (pasta / pronta / "aula.json").write_text("{}")
    # As horas dos arquivos vão pelo mesmo relógio da conferência (o --relogio dos testes muda o time.time()).
    agora = time.time()
    velho = agora - cursos_robo.PELA_METADE_ATE - 60
    for nome, hora in ((esquecida, velho), (escrevendo, agora)):
        for caminho in (pasta / nome / "tela_000010.jpg", pasta / nome):
            os.utime(caminho, (hora, hora))
    assert cursos_robo.aulas_guardadas() == [esquecida, pronta]
    assert cursos_robo.aulas_do_pacote() == [esquecida, pronta]
    assert cursos_robo.apagar_aulas(escrevendo) == 2
    assert sorted(os.listdir(pasta)) == [escrevendo]
    # Terminada (o aula.json gravado), ela vai no próximo pacote.
    (pasta / escrevendo / "aula.json").write_text("{}")
    assert cursos_robo.aulas_guardadas() == [escrevendo]


def test_pasta_pela_metade_com_a_aula_lida_de_novo_nao_segura_o_pacote(monkeypatch, tmp_path):
    # 13/12/2026: uma leitura parou no meio (a pasta sem o aula.json), a mesma aula foi lida de novo numa pasta mais
    # nova, e a esquecida segurou o pacote de todas as aulas seguintes por horas (até as 6 h do PELA_METADE_ATE). Com
    # a leitura nova pronta, a esquecida vai no pacote como está e sai no apagar.
    pasta = tmp_path / "aulas"
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(pasta))
    esquecida, de_novo, pagina_367, video_367 = ("20261213-062830-c07-a366", "20261213-064700-c07-a366",
                                                 "20261213-065200-c07-a367", "20261213-070300-c07-a367")
    for nome in (esquecida, de_novo, pagina_367, video_367):
        (pasta / nome).mkdir(parents=True)
        (pasta / nome / "fala.txt").write_text("[0.0s] conteúdo da aula")
    for nome in (de_novo, pagina_367, video_367):
        (pasta / nome / "aula.json").write_text("{}")
    # As horas dos arquivos vão pelo mesmo relógio da conferência (o --relogio dos testes muda o time.time()).
    agora = time.time()
    for caminho in (pasta / esquecida / "fala.txt", pasta / esquecida):
        os.utime(caminho, (agora - 3600, agora - 3600))
    assert cursos_robo.aulas_do_pacote() == [esquecida, de_novo, pagina_367, video_367]
    assert cursos_robo.apagar_aulas(video_367) == 4
    assert os.listdir(pasta) == []


def test_pasta_sem_o_resumo_e_sem_leitura_nova_da_aula_continua_esperando(monkeypatch, tmp_path):
    # A que o ajudante escreve agora segue fora do pacote: a pasta mais nova da mesma aula só conta pronta (com o
    # aula.json), e nunca a dos segundos pedidos pelo Claude, que não é uma leitura da gravação.
    pasta = tmp_path / "aulas"
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(pasta))
    pagina, escrevendo, segundos, outra_aula = ("20261213-062753-c07-a366", "20261213-062830-c07-a366",
                                               "20261213-063000-c07-a366", "20261213-063100-c07-a367")
    for nome in (pagina, escrevendo, segundos, outra_aula):
        (pasta / nome).mkdir(parents=True)
        (pasta / nome / "fala.txt").write_text("[0.0s] conteúdo da aula")
    (pasta / pagina / "aula.json").write_text(json.dumps({"tipo": cursos_robo.PAGINA_DA_VIDEOAULA}))
    (pasta / segundos / "aula.json").write_text(json.dumps({"tipo": cursos_robo.SEGUNDOS_PEDIDOS}))
    (pasta / outra_aula / "aula.json").write_text("{}")
    agora = time.time()
    for caminho in (pasta / escrevendo / "fala.txt", pasta / escrevendo):
        os.utime(caminho, (agora, agora))
    assert cursos_robo.aulas_do_pacote() == [pagina]
    assert cursos_robo.aulas_guardadas() == [pagina, segundos, outra_aula]


def test_a_pagina_relida_no_meio_da_leitura_do_video_nao_faz_ele_sair_no_apagar(monkeypatch, tmp_path):
    # 26/12/2026, 21h58: com o ajudante lendo o vídeo da aula 83 (a pasta ainda vazia), o Claude releu a página dela, que
    # ficou pronta numa pasta mais nova. A do vídeo pareceu esquecida, saiu no apagar, e a aula foi gravada de novo.
    pasta = tmp_path / "aulas"
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(pasta))
    lendo, pagina_82, pagina_83 = "20261226-213500-c26-a083", "20261226-215740-c26-a082", "20261226-215826-c26-a083"
    for nome in (lendo, pagina_82, pagina_83):
        (pasta / nome).mkdir(parents=True)
    for nome in (pagina_82, pagina_83):
        (pasta / nome / "aula.json").write_text(json.dumps({"tipo": cursos_robo.PAGINA_DA_VIDEOAULA}))
    agora = time.time()
    os.utime(pasta / lendo, (agora - 1500, agora - 1500))
    assert cursos_robo.aulas_do_pacote() == [] and cursos_robo.aulas_guardadas() == [pagina_82, pagina_83]
    cursos_robo.apagar_aulas(pagina_83)
    assert os.listdir(pasta) == [lendo]


def test_o_pacote_para_antes_da_aula_mais_velha_que_ainda_esta_sendo_escrita(monkeypatch, tmp_path):
    # 29/11/2026, 01:3x: o vídeo da aula 11 ainda estava no ajudante (a pasta com a hora em que ele começou, mais velha
    # que a da página da aula 12, já guardada) quando o pacote foi exportado até a página da 12; ficou pronto antes do
    # apagar, e o apagar, que tira tudo até a mais nova do pacote, tirou também ele, sem ele ter ido ao Claude. O
    # pacote para antes dele, e o apagar só tira o que foi no pacote.
    pasta = tmp_path / "aulas"
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(pasta))
    pagina_11, video_11, pagina_12 = ("20261129-011940-c04-a011", "20261129-012024-c04-a011",
                                      "20261129-012903-c04-a012")
    for nome in (pagina_11, video_11, pagina_12):
        (pasta / nome).mkdir(parents=True)
        (pasta / nome / "fala.txt").write_text("[0.0s] conteúdo da aula")
    for nome in (pagina_11, pagina_12):
        (pasta / nome / "aula.json").write_text("{}")
    # As horas dos arquivos vão pelo mesmo relógio da conferência (o --relogio dos testes muda o time.time()).
    agora = time.time()
    for caminho in (pasta / video_11 / "fala.txt", pasta / video_11):
        os.utime(caminho, (agora, agora))
    ultima = cursos_robo.nome_do_pacote(cursos_robo.partes_do_pacote()[-1])
    assert ultima == pagina_11 and cursos_robo.aulas_do_pacote(ultima) == [pagina_11]
    # O vídeo fica pronto entre o exportar e o apagar: o apagar tira só o que foi no pacote.
    (pasta / video_11 / "aula.json").write_text("{}")
    assert cursos_robo.apagar_aulas(ultima) == 1
    assert sorted(os.listdir(pasta)) == [video_11, pagina_12]
    # No pacote seguinte, os dois vão, na ordem.
    assert cursos_robo.aulas_do_pacote() == [video_11, pagina_12]


def test_aulas_vao_cifradas_e_so_abrem_com_a_chave(monkeypatch, tmp_path):
    from cryptography.fernet import Fernet
    import registro_privado
    pasta = tmp_path / "aulas"
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(pasta))
    (pasta / "20261123-230000-c01-a001").mkdir(parents=True)
    (pasta / "20261123-230000-c01-a001" / "fala.txt").write_text("[0.0s] conteúdo da aula")
    (pasta / "20261123-230000-c01-a001" / "aula.json").write_text("{}")
    chave = Fernet.generate_key()
    monkeypatch.setattr(registro_privado, "chave", lambda: chave)
    texto = cursos_robo.cifrado_das_aulas()
    assert texto.startswith("gAAAAA") and "conteúdo" not in texto
    destino = tmp_path / "aberto"
    assert cursos_robo.abrir_aulas(texto, chave.decode(), str(destino)) == ["20261123-230000-c01-a001"]
    assert (destino / "20261123-230000-c01-a001" / "fala.txt").read_text() == "[0.0s] conteúdo da aula"


def test_comando_das_aulas_do_workflow_so_com_contagens_e_nomes_de_pasta(monkeypatch, tmp_path, capsys):
    from cryptography.fernet import Fernet
    import registro_privado
    pasta = tmp_path / "aulas"
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(pasta))
    nomes = ["20261123-230000-c01-a001", "20261123-233000-c01-a002"]
    for nome in nomes:
        (pasta / nome).mkdir(parents=True)
        (pasta / nome / "fala.txt").write_text("[0.0s] conteúdo da aula")
        (pasta / nome / "aula.json").write_text("{}")
    chave = Fernet.generate_key()
    monkeypatch.setattr(registro_privado, "chave", lambda: chave)

    def rodar(*argumentos):
        codigo = cursos_robo.main(["aulas", *argumentos])
        return codigo, capsys.readouterr().out.strip()
    assert rodar("contar") == (0, "2")
    assert rodar("ultima") == (0, nomes[1])
    codigo, texto = rodar("cifrado", nomes[0])
    assert codigo == 0 and texto.startswith("gAAAAA") and "conteúdo" not in texto
    # O ler, no scratchpad do Claude, abre com a chave do ambiente dele.
    arquivo = tmp_path / "aulas.zip.cifrado"
    arquivo.write_text(texto)
    monkeypatch.setenv(registro_privado.VARIAVEL_CHAVE, chave.decode())
    codigo, saida = rodar("ler", str(arquivo), str(tmp_path / "aberto"))
    assert codigo == 0 and saida.splitlines()[0].startswith("1 aula(s)") and nomes[0] in saida
    assert "conteúdo" not in saida
    # O apagar só aceita o nome de uma aula, e tira só até ela.
    assert rodar("apagar", "../outra")[0] == 2 and cursos_robo.aulas_guardadas() == nomes
    assert rodar("apagar", nomes[0]) == (0, "1 aula(s) apagada(s) do servidor.")
    assert cursos_robo.aulas_guardadas() == nomes[1:]
    assert rodar("outra")[0] == 2


class CelularDosBaixados:
    """
    O celular de mentira com a pasta Download: cada leitura (o find depois da marca) devolve a próxima lista de
    leituras [(hora, bytes, caminho)], e o pull traz o arquivo ao servidor.
    """

    def __init__(self, leituras, conteudo=b"%PDF-1.4 documento"):
        self.leituras, self.conteudo, self.comandos, self.puxados = list(leituras), conteudo, [], []

    def shell(self, partes):
        import types
        self.comandos.append(partes)
        saida = ""
        if partes[:2] == ["find", cursos_robo.PASTA_DOS_BAIXADOS]:
            lista = self.leituras.pop(0) if len(self.leituras) > 1 else (self.leituras[0] if self.leituras else [])
            saida = "".join(f"{hora} {tamanho} {caminho}\n" for hora, tamanho, caminho in lista)
        return types.SimpleNamespace(output=saida, exit_code=0)

    def pull(self, remoto, local):
        self.puxados.append(remoto)
        with open(local, "wb") as arquivo:
            arquivo.write(self.conteudo)


def test_o_documento_baixado_e_o_mais_novo_ja_inteiro_depois_da_marca():
    celular = CelularDosBaixados([[(1700000100, 2048, "/sdcard/Download/Material da aula.pdf"),
                                   (1700000200, 10, "/sdcard/Download/.pending-1700-Outro.pdf"),
                                   (1700000300, 99, "/sdcard/Download/Planilha.xlsx.crdownload"),
                                   (1700000050, 512, "/sdcard/Download/Antigo.pdf")]])
    assert cursos_robo.baixados_depois_da_marca(celular) == [("/sdcard/Download/Material da aula.pdf", 2048),
                                                             ("/sdcard/Download/Antigo.pdf", 512)]
    comando = celular.comandos[0]
    assert comando[:6] == ["find", "/sdcard/Download", "-maxdepth", "1", "-type", "f"]
    assert comando[comando.index("-newer") + 1] == cursos_robo.MARCA_DO_CURSO
    assert cursos_robo.nome_do_documento("/sdcard/Download/Material da aula.PDF", 2) == "documento_2.pdf"
    assert cursos_robo.nome_do_documento("/sdcard/Download/sem extensao", 1) == "documento_1"


def test_o_documento_vem_ao_servidor_quando_para_de_crescer_e_sai_do_celular(tmp_path):
    caminho = "/sdcard/Download/Material da aula.pdf"
    celular = CelularDosBaixados([[], [(1700000100, 100, caminho)], [(1700000100, 2048, caminho)],
                                  [(1700000100, 2048, caminho)]])
    nome, tamanho, porque = cursos_robo.trazer_o_baixado(celular, str(tmp_path / "aula"), 1, **SEM_ESPERA)
    assert (nome, tamanho, porque) == ("documento_1.pdf", 2048, "")
    assert (tmp_path / "aula" / "documento_1.pdf").read_bytes() == b"%PDF-1.4 documento"
    assert celular.puxados == [caminho]
    # O baixado e a marca saem do celular, e a galeria fica sabendo.
    assert ["rm", "-f", caminho, cursos_robo.MARCA_DO_CURSO] in celular.comandos
    assert any(partes[:2] == ["am", "broadcast"] for partes in celular.comandos)


def test_o_documento_que_nao_aparece_ou_grande_demais_fica_so_anotado(tmp_path, monkeypatch):
    nada = CelularDosBaixados([[]])
    assert cursos_robo.trazer_o_baixado(nada, str(tmp_path / "a"), 1, espera=6, **SEM_ESPERA) == (
        None, 0, "o documento não apareceu no celular")
    assert nada.puxados == [] and not (tmp_path / "a").exists()
    monkeypatch.setattr(cursos_robo, "MAIOR_DOCUMENTO", 1000)
    caminho = "/sdcard/Download/Livro.pdf"
    grande = CelularDosBaixados([[(1700000100, 5000, caminho)]])
    assert cursos_robo.trazer_o_baixado(grande, str(tmp_path / "b"), 1, **SEM_ESPERA) == (
        None, 5000, "o documento é grande demais para o pacote")
    # Não vem ao servidor, mas sai do celular (a memória dele não enche).
    assert grande.puxados == [] and ["rm", "-f", caminho, cursos_robo.MARCA_DO_CURSO] in grande.comandos


def test_o_e_book_de_31_mb_vem_ao_claude_e_o_maior_cifrado_cabe_no_github(tmp_path):
    # 04/12/2026: o e-book de uma aula do curso 2, de 31,8 MB, passou do limite de 30 MB e ficou só anotado, sem o
    # Claude o ler. A pasta sem folhas que passa do pacote vai sozinha nele, e o cifrado cresce um terço: o maior
    # documento permitido, com a folga do resto da pasta, fica abaixo dos 100 MB que o GitHub aceita num arquivo.
    caminho = "/sdcard/Download/E-book.pdf"
    celular = CelularDosBaixados([[(1700000100, 32580313, caminho)]])
    nome, tamanho, porque = cursos_robo.trazer_o_baixado(celular, str(tmp_path / "aula"), 1, **SEM_ESPERA)
    assert (nome, tamanho, porque) == ("documento_1.pdf", 32580313, "") and celular.puxados == [caminho]
    assert cursos_robo.MAIOR_DOCUMENTO * 4 // 3 + 5 * 1024 * 1024 < 100 * 1024 * 1024
    # O que passa do limite fica marcado no resumo do link da aula, para o Claude saber que faltou.
    assert cursos_robo.resumo_do_link({"telas": 1, "linhas": 6, "documento": {"nome": "", "bytes": 70 * 1024 * 1024,
                                                                              "grande_demais": True}}) == (
        "1 tela(s), 6 linha(s), arquivo de 71680 KB, grande demais, só anotado")
    assert cursos_robo.resumo_do_link({"telas": 1, "linhas": 6, "documento": {"nome": "documento_link_01.pdf",
                                                                              "bytes": 49941}}) == (
        "1 tela(s), 6 linha(s), arquivo de 48 KB")


PAGINA_DE_TEXTO = """<?xml version='1.0' encoding='UTF-8' standalone='yes' ?>
<hierarchy rotation="0">
<node class="android.widget.FrameLayout" text="" content-desc="" bounds="[0,0][1080,2400]">
<node class="android.widget.EditText" resource-id="com.android.chrome:id/url_bar" text="escola.exemplo.pro/m/lessons/x"
 content-desc="" bounds="[211,120][691,267]" />
<node class="android.webkit.WebView" text="Escola" content-desc="" bounds="[0,270][1080,2400]">
<node class="android.view.View" text="" content-desc="" bounds="[0,270][1080,2400]">
<node class="android.widget.TextView" text="Sobre a aula" content-desc="" bounds="[60,300][900,360]" />
<node class="android.widget.TextView" text="Leia o   material   com atenção." content-desc=""
 bounds="[60,380][900,460]" />
<node class="android.widget.TextView" text="Leia o material com atenção." content-desc="" bounds="[60,380][900,460]" />
<node class="android.view.View" text="" content-desc="Material de apoio" bounds="[60,480][900,540]" />
</node>
</node>
<node class="android.widget.ImageButton" resource-id="com.android.chrome:id/menu_button" text=""
 content-desc="Personalizar e controlar o Google Chrome" bounds="[960,120][1080,267]" />
</node>
</hierarchy>"""


def test_o_texto_da_pagina_sem_a_barra_e_os_botoes_do_chrome():
    assert cursos_robo.textos_da_pagina(PAGINA_DE_TEXTO) == [
        "Escola", "Sobre a aula", "Leia o material com atenção.", "Material de apoio"]
    so_o_app = "<hierarchy><node class='android.widget.TextView' text='Eu' /></hierarchy>"
    assert cursos_robo.textos_da_pagina(so_o_app) == []
    assert cursos_robo.textos_da_pagina("") == []


class ListaDoSite:
    """
    O Chrome de mentira com a aba Módulos de uma aula aberta (24/11/2026): módulos [(nome, [(aula, "7:28" ou None)])],
    cada um um botão "N% Nome" que abre e fecha as aulas dele embaixo; um_aberto: abrir um fecha os outros, como um
    acordeão de um só; abertos: os módulos abertos no começo (o da aula aberta). A lista começa em `comeco` da página,
    embaixo das abas; rolagem: quanto a página já rolou para baixo. O arrasto com o dedo para cima rola a página para
    baixo (até o fim dela); o para baixo fica anotado em puxados (no alto, o Chrome recarregaria a página). A barra do
    Próximo e a bolha do chat ficam por cima da página, e cada toque fica anotado com o que estava embaixo dele.
    aba_aberta=False: outra aba (Comentários) aberta, sem a lista, até o toque na aba Módulos. aberta: a aula aberta,
    pela ordem da lista inteira (a barra do Próximo mostra a seguinte; na última, nenhuma); o toque numa linha abre a
    aula dela. sem_andamento: os módulos que vêm sem o "N%" na frente do nome (o 1º do curso 5, em 24/11/2026).
    numeros: cada linha de aula dentro do bloco com o número da aula no site (o id só de algarismos); atrasadas: as
    aulas cuja linha vem sem a duração nas primeiras `atraso` telas em que aparece (2, se não disser). margem: quanto
    de página sobra embaixo do último item da lista. altura_da_lista: a lista rola por dentro de uma caixa dessa
    altura (no curso 4, em 24/11/2026), e as linhas fora dela continuam na leitura da tela, com o lugar que teriam; o
    toque fora da caixa cai no que está embaixo dela ("fora da lista"); o arrasto para baixo dentro da caixa, com
    linha escondida por cima, volta a caixa (subidas), e o resto fica em puxados. vai_a_aberta: aberto o módulo da aula
    aberta, o site rola a caixa sozinho até ela. impulso: a rolagem por dentro da caixa anda essa vez o arrasto do dedo
    (o embalo da página). carrega_na_caixa: a duração de cada linha só aparece depois de uma leitura da tela com ela
    dentro da caixa (o site a põe quando a linha passa por ali, em 24/11/2026), e fica. vai_ao_endereco: (leitura,
    aula): na leitura da tela de número `leitura`, o site leva à aula `aula` (a do endereço pedido, depois de mostrar a
    aula em que parou, em 12/12/2026): a página troca de aula, volta ao alto e passa uma leitura sem a lista.
    modulo_leva_a_primeira: o toque que abre um módulo leva a página também à 1ª aula dele (o curso 7, desde
    12/12/2026), quando ela não está aberta: a página volta ao alto, sem a lista até o toque na aba Módulos, e o módulo
    fica fechado; o Próximo abre a aula seguinte, do alto da página. sem_encadear: o arrasto que começa dentro da caixa
    rolada até o fim não anda a página (o Chrome do curso 7, em 12/12/2026); só o que começa fora dela.
    """
    TOPO, FIM, PROXIMO = 267, 2394, 2175

    def __init__(self, modulos, abertos=(), um_aberto=False, comeco=1500, rolagem=0, aba_aberta=True, aberta=0,
                 total=None, sem_andamento=(), numeros=False, atrasadas=(), margem=400, altura_da_lista=None,
                 vai_a_aberta=False, impulso=1.0, atraso=2, carrega_na_caixa=False, vai_ao_endereco=None,
                 modulo_leva_a_primeira=False, sem_encadear=False):
        self.modulo_leva_a_primeira, self.sem_encadear = modulo_leva_a_primeira, sem_encadear
        self.carrega_na_caixa, self.carregadas = carrega_na_caixa, set()
        self.vai_ao_endereco, self.leituras, self.vindo = vai_ao_endereco, 0, False
        # total: o andamento no alto da página ("0% concluído · 0/T aulas"), que o site mostra com o total do curso.
        self.total, self.sem_andamento = total, set(sem_andamento)
        self.numeros, self.atrasadas, self.vezes, self.margem = numeros, set(atrasadas), {}, margem
        self.modulos, self.abertos, self.um_aberto = modulos, set(abertos), um_aberto
        self.comeco, self.rolagem, self.aba_aberta, self.aberta = comeco, rolagem, aba_aberta, aberta
        self.altura_da_lista, self.vai_a_aberta, self.dentro = altura_da_lista, vai_a_aberta, 0
        self.impulso, self.atraso = impulso, atraso
        self.toques, self.puxados, self.teclas, self.subidas = [], [], [], []
        self.todas = [aula for _modulo, aulas in modulos for aula, _tempo in aulas]

    def _conteudo(self):
        """(tipo, chave, texto, x1, x2, y1, y2 dentro da lista) de cada botão, e a altura da lista inteira."""
        itens, y = [], 0
        for numero, (nome, aulas) in enumerate(self.modulos):
            texto = nome if numero in self.sem_andamento else f"{10 * numero}% {nome}"
            itens.append(("módulo", numero, texto, 42, 1010, y, y + 124))
            y += 192
            if numero in self.abertos:
                for aula, tempo in aulas:
                    itens.append(("aula", aula, f"{aula} {tempo}" if tempo else aula, 178, 942, y, y + 86))
                    y += 150
        return itens, y

    def _caixa(self):
        """A altura da caixa da lista (a lista inteira, até o limite dela) e o quanto ela rola por dentro, no máximo."""
        _itens, altura = self._conteudo()
        caixa = min(altura, self.altura_da_lista) if self.altura_da_lista else altura
        return caixa, altura - caixa

    def _itens(self):
        """(tipo, chave, texto, x1, x2, y1, y2 na página) de cada botão da lista, e o fim da página."""
        conteudo, _altura = self._conteudo()
        caixa, maximo = self._caixa()
        self.dentro = max(0, min(self.dentro, maximo))
        itens = [(tipo, chave, texto, x1, x2, self.comeco + y1 - self.dentro, self.comeco + y2 - self.dentro)
                 for tipo, chave, texto, x1, x2, y1, y2 in conteudo]
        return itens, self.comeco + caixa + self.margem

    def _janela(self):
        """A caixa da lista na tela (de cima, de baixo)."""
        return self._na_tela(self.comeco, self.comeco + self._caixa()[0])

    def _na_tela(self, y1, y2):
        y1, y2 = y1 - self.rolagem + self.TOPO, y2 - self.rolagem + self.TOPO
        return max(y1, self.TOPO), min(y2, self.FIM)

    def dump_hierarchy(self):
        self.leituras += 1
        self.vindo = bool(self.vai_ao_endereco) and self.leituras == self.vai_ao_endereco[0]
        if self.vindo:
            self.aberta, self.rolagem, self.dentro = self.vai_ao_endereco[1], 0, 0
        itens, fim = self._itens()
        nos = []
        andamento = self._na_tela(80, 130)
        if self.total and andamento[1] > andamento[0]:
            nos.append('<node class="android.widget.TextView" resource-id="" clickable="false" '
                       f'text="0% concluído · 0/{self.total} aulas" content-desc="" '
                       f'bounds="[200,{andamento[0]}][840,{andamento[1]}]" />')
        aba = self._na_tela(self.comeco - 250, self.comeco - 60)
        if aba[1] > aba[0]:
            nos.append('<node class="android.view.View" resource-id="radix-_r_m_-trigger-modules" clickable="true" '
                       f'text="Módulos" content-desc="" bounds="[60,{aba[0]}][336,{aba[1]}]" />')
        lista = self._janela()
        if self.aba_aberta and lista[1] > lista[0] and not self.vindo:
            dentro, na_caixa = [], set()
            for tipo, chave, texto, x1, x2, y1, y2 in itens:
                topo, baixo = self._na_tela(y1, y2)
                if baixo <= topo:
                    continue
                ident = f"radix-_r_{chave}_" if tipo == "módulo" else ""
                if tipo == "módulo":
                    dentro.append(f'<node class="android.view.View" resource-id="" clickable="false" text="{texto}" '
                                  f'content-desc="" bounds="[{x1},{topo}][{x2},{baixo}]" />')
                if tipo == "aula" and chave in self.atrasadas:
                    self.vezes[chave] = self.vezes.get(chave, 0) + 1
                    texto = chave if self.vezes[chave] <= self.atraso else texto
                if tipo == "aula" and self.carrega_na_caixa:
                    if topo < lista[1] and baixo > lista[0]:
                        na_caixa.add(chave)
                    texto = texto if chave in self.carregadas else chave
                botao = (f'<node class="android.widget.Button" resource-id="{ident}" clickable="true" '
                         f'text="{texto}" content-desc="" bounds="[{x1},{topo}][{x2},{baixo}]" />')
                if tipo == "aula" and self.numeros:
                    botao = (f'<node class="android.view.View" resource-id="{4000 + self.todas.index(chave)}" '
                             f'clickable="false" text="" content-desc="" bounds="[110,{topo}][{x2},{baixo}]">'
                             + botao + "</node>")
                dentro.append(botao)
            self.carregadas |= na_caixa
            nos.append('<node class="android.view.View" resource-id="radix-_r_m_-content-modules" clickable="false" '
                       f'text="" content-desc="" bounds="[42,{lista[0]}][1039,{lista[1]}]">' + "".join(dentro)
                       + "</node>")
        pagina = ('<node class="android.webkit.WebView" resource-id="" text="" content-desc="" '
                  f'bounds="[0,{self.TOPO}][1080,{self.FIM}]">' + "".join(nos) + "</node>")
        proximo = ('<node class="android.widget.Button" resource-id="" clickable="true" content-desc="" '
                   f'text="Próximo: {self.todas[self.aberta + 1]} Próxima aula:" bounds="[0,2175][1080,2394]" />'
                   if self.aberta + 1 < len(self.todas) else "")
        return ('<hierarchy rotation="0">' + pagina + proximo
                + '<node class="android.widget.Button" resource-id="" clickable="true" text="" content-desc="" '
                  'bounds="[884,1999][1039,2157]" /></hierarchy>')

    def click(self, x, y):
        if y >= self.PROXIMO and self.aberta + 1 < len(self.todas):
            self.toques.append("o Próximo")
            if self.modulo_leva_a_primeira:
                self.aberta, self.rolagem, self.dentro = self.aberta + 1, 0, 0
            return
        if 884 <= x <= 1039 and 1999 <= y <= 2157:
            self.toques.append("a bolha do chat")
            return
        itens, _fim = self._itens()
        janela = self._janela()
        for tipo, chave, _texto, x1, x2, y1, y2 in itens:
            topo, baixo = self._na_tela(y1, y2)
            if x1 <= x <= x2 and topo <= y <= baixo:
                if not janela[0] <= y <= janela[1]:
                    self.toques.append("fora da lista")
                    return
                self.toques.append(f"{tipo} {chave}")
                if tipo == "aula":
                    self.aberta = self.todas.index(chave)
                if tipo == "módulo":
                    if chave in self.abertos:
                        self.abertos.discard(chave)
                    else:
                        self.abertos = ({chave} if self.um_aberto else self.abertos | {chave})
                        self._ir_a_aberta(chave)
                        self._levar_a_primeira(chave)
                return
        aba = self._na_tela(self.comeco - 250, self.comeco - 60)
        if 60 <= x <= 336 and aba[0] <= y <= aba[1]:
            self.toques.append("a aba Módulos")
            self.aba_aberta = True
            return
        self.toques.append("nada")

    def _levar_a_primeira(self, modulo):
        """Aberto um módulo, o site leva a página à 1ª aula dele, se não está nela (modulo_leva_a_primeira)."""
        aulas = [aula for aula, _tempo in self.modulos[modulo][1]]
        if not self.modulo_leva_a_primeira or not aulas or self.todas[self.aberta] == aulas[0]:
            return
        self.aberta, self.rolagem, self.dentro = self.todas.index(aulas[0]), 0, 0
        self.aba_aberta = False
        self.abertos.discard(modulo)

    def _ir_a_aberta(self, modulo):
        """Aberto o módulo da aula aberta, o site rola a caixa da lista até ela (vai_a_aberta)."""
        if not self.vai_a_aberta or not self.altura_da_lista:
            return
        aberta = self.todas[self.aberta]
        conteudo, _altura = self._conteudo()
        linha = next((item for item in conteudo if item[0] == "aula" and item[1] == aberta), None)
        if linha and any(aula == aberta for aula, _tempo in self.modulos[modulo][1]):
            self.dentro = max(0, min(linha[6] + 150 - self._caixa()[0], self._caixa()[1]))

    def swipe(self, x1, y1, x2, y2, duracao=None):
        janela = self._janela()
        na_caixa = bool(self.altura_da_lista) and janela[0] <= y1 <= janela[1]
        _caixa, maximo = self._caixa()
        if y2 > y1:
            if na_caixa and self.dentro > 0:
                self.subidas.append((x1, y1, x2, y2))
                self.dentro = max(0, self.dentro - int((y2 - y1) * self.impulso))
            else:
                self.puxados.append((x1, y1, x2, y2))
            return
        if na_caixa and self.dentro < maximo:
            self.dentro = min(maximo, self.dentro + int((y1 - y2) * self.impulso))
            return
        if na_caixa and self.sem_encadear:
            return
        _itens, fim = self._itens()
        self.rolagem = max(0, min(fim - (self.FIM - self.TOPO), self.rolagem + (y1 - y2)))

    def press(self, tecla):
        self.teclas.append(tecla)

    def swipe_points(self, pontos, tempo=None):
        """O arrasto sem o embalo (arrastar_sem_embalo): do 1º ao último ponto, como um arrasto só."""
        (x1, y1), (x2, y2) = pontos[0], pontos[-1]
        self.swipe(x1, y1, x2, y2, tempo)


MODULOS_DO_CURSO = [
    ("Comece por aqui", [("Boas vindas", "7:28")]),
    ("Primeiros passos", [("Sobre o suporte", None), ("Como escolher o produto", "12:05"), ("Regras", "3:10")]),
    ("Módulo sem aula", []),
    ("Semana 01", [(f"Dia {numero:02d}", None) for numero in range(1, 15)]),
    ("Encontros ao vivo", [("Encontro gravado", "1:02:03")]),
]
LISTA_DO_CURSO = [{"modulo": modulo, "nome": aula, "segundos": cursos_robo.segundos_do_tempo(tempo) if tempo else None}
                  for modulo, aulas in MODULOS_DO_CURSO for aula, tempo in aulas]


@pytest.mark.parametrize("um_aberto", [False, True])
def test_a_lista_das_aulas_lida_pela_aba_modulos_na_ordem_sem_tocar_numa_aula(um_aberto):
    # Pedido do Rafael de 24/11/2026 (00:17): os nomes de todas as aulas, na ordem, para o check de cada uma. O módulo
    # da aula aberta já vem aberto; os outros abrem pelo botão; o vazio fica sem aula; o comprido passa de uma tela.
    site = ListaDoSite(MODULOS_DO_CURSO, abertos={0}, um_aberto=um_aberto)
    lista, porque = cursos_robo.ler_a_lista(site, pausa=lambda segundos: None)
    assert (lista, porque) == (LISTA_DO_CURSO, "")
    # Só os botões dos módulos fechados, um toque em cada; nenhuma aula, nem o Próximo, nem a bolha do chat.
    assert site.toques == ["módulo 1", "módulo 2", "módulo 3", "módulo 4"]
    # A página só rolou para baixo (no alto, o arrasto para baixo recarregaria a 1ª aula).
    assert site.puxados == []


@pytest.mark.parametrize("sem_andamento", [{0}, {3}])
def test_o_modulo_sem_o_andamento_no_nome_tambem_e_aberto_e_lido(sem_andamento):
    # O 1º módulo do curso 5 (em 24/11/2026) vem sem o "0%" na frente do nome, e a lista do curso ficava com uma aula
    # a menos (a do curso 7 também, com 401 das 402): ele também é um módulo, aberto pelo botão dele. A aula cujo
    # nome começa por um número com % continua uma aula.
    modulos = MODULOS_DO_CURSO + [("Bônus", [("50% de desconto na loja", "4:00")])]
    site = ListaDoSite(modulos, sem_andamento=sem_andamento)
    lista, porque = cursos_robo.ler_a_lista(site, pausa=lambda segundos: None)
    assert porque == "" and lista == LISTA_DO_CURSO + [
        {"modulo": "Bônus", "nome": "50% de desconto na loja", "segundos": 240}]
    assert site.toques == [f"módulo {numero}" for numero in range(len(modulos))] and site.puxados == []


def test_a_lista_com_a_pagina_no_alto_e_a_aba_de_comentarios_aberta():
    # A página no alto (o player em cima): a lista aparece rolando para baixo; com outra aba aberta, a aba Módulos é
    # tocada uma vez.
    site = ListaDoSite(MODULOS_DO_CURSO[:2], comeco=2600, aba_aberta=False)
    lista, porque = cursos_robo.ler_a_lista(site, pausa=lambda segundos: None)
    assert (lista, porque) == (LISTA_DO_CURSO[:4], "")
    assert site.toques == ["a aba Módulos", "módulo 0", "módulo 1"] and site.puxados == []


def test_a_lista_recomeca_quando_a_pagina_troca_de_aula_no_meio_da_leitura():
    # 12/12/2026, curso 7: o endereço guardado abriu a aula em que o site parou e, uns segundos depois, a do endereço;
    # a leitura, que já tinha tocado o 2º módulo, se perdia ("o módulo aberto saiu da lista e não voltou"). Com o
    # Próximo trocado, a leitura recomeça do começo da lista, na página nova, e a lista sai inteira.
    site = ListaDoSite(MODULOS_DO_CURSO, abertos={0}, aberta=5, vai_ao_endereco=(3, 0))
    lista, porque = cursos_robo.ler_a_lista(site, pausa=lambda segundos: None)
    assert (lista, porque) == (LISTA_DO_CURSO, "")
    assert site.puxados == [] and "o Próximo" not in site.toques


def test_a_lista_desiste_da_pagina_que_troca_de_aula_sem_parar():
    # A página que troca de aula a cada leitura (nada da lista avança entre um recomeço e outro): a leitura desiste,
    # com o porquê, em vez de recomeçar até o fim das voltas.
    class SemParar(ListaDoSite):
        def dump_hierarchy(self):
            self.aberta = (self.aberta + 1) % 3
            return super().dump_hierarchy()

    site = SemParar(MODULOS_DO_CURSO, abertos={0})
    assert cursos_robo.ler_a_lista(site, pausa=lambda segundos: None) == (None, cursos_robo.PAGINA_TROCADA)


def test_o_botao_do_modulo_so_e_tocado_parado_quando_o_site_rola_a_caixa_depois_de_abrir_um():
    # 12/12/2026, às 15:00, curso 7: a leitura da lista terminou numa aula aberta sem querer e desistiu com a página
    # trocando de aula (PAGINA_TROCADA). O site rola a caixa da lista sozinho logo depois de abrir um módulo, entre a
    # leitura da tela e o toque seguinte, e o toque feito no lugar da leitura de antes caía em outra linha. O botão só
    # é tocado no mesmo lugar em duas leituras seguidas: um toque em cada módulo fechado, nunca noutra linha.
    class RolaDepoisDeAbrir(ListaDoSite):
        rolar = 0

        def click(self, x, y):
            abertos = set(self.abertos)
            super().click(x, y)
            if self.abertos - abertos:
                # A caixa rola um pouco depois do toque: a leitura seguinte ainda mostra o lugar de antes.
                self.rolar = 2

        def dump_hierarchy(self):
            xml = super().dump_hierarchy()
            if self.rolar:
                self.rolar -= 1
                if not self.rolar:
                    self.dentro += 200
            return xml

    pausas = []
    site = RolaDepoisDeAbrir(MODULOS_DO_CURSO, abertos={0}, altura_da_lista=1100)
    lista, porque = cursos_robo.ler_a_lista(site, pausa=pausas.append)
    assert (lista, porque) == (LISTA_DO_CURSO, "")
    assert site.toques == ["módulo 1", "módulo 2", "módulo 3", "módulo 4"] and site.puxados == []
    assert cursos_robo.ESPERA_DO_TOQUE_PARADO in pausas


def test_a_lista_e_lida_quando_o_toque_no_modulo_leva_a_pagina_a_1a_aula_dele():
    # 12/12/2026, curso 7: o toque no botão de um módulo fechado levava a página à 1ª aula dele (o Próximo mudava, a
    # aba Módulos sumia e o módulo voltava fechado), e a leitura recomeçava do começo até desistir (PAGINA_TROCADA).
    # A troca logo depois do toque no módulo é o site: a leitura segue de onde estava, toca a aba Módulos e o módulo
    # de novo, já com a página nele, e a lista sai inteira.
    site = ListaDoSite(MODULOS_DO_CURSO, abertos={0}, modulo_leva_a_primeira=True)
    lista, porque = cursos_robo.ler_a_lista(site, pausa=lambda segundos: None)
    assert (lista, porque) == (LISTA_DO_CURSO, "")
    # Cada módulo com aula leva a página uma vez (o toque, a aba e o toque de novo); o vazio só abre.
    assert site.toques == ["módulo 1", "a aba Módulos", "módulo 1", "módulo 2", "módulo 3", "a aba Módulos",
                           "módulo 3", "módulo 4", "a aba Módulos", "módulo 4"]
    assert site.puxados == []
    # Sem o toque no módulo, a página que troca de aula continua recomeçando a leitura (a que troca sem parar desiste).
    assert cursos_robo.VEZES_QUE_O_MODULO_LEVA >= 1


def test_a_aula_abre_pelo_proximo_quando_o_toque_no_modulo_leva_a_pagina_a_1a_aula_dele(bm, monkeypatch):
    # 12/12/2026, às 16:42 e 16:54, curso 7: a noite parou com "a aula não apareceu na lista" (as aulas 327 e 339): o
    # toque no módulo da aula levava a página à 1ª aula dele. Com a página nessa 1ª aula, a aula pedida é aberta pelo
    # Próximo, uma por uma, cada aula conferida pelo nome da seguinte na lista guardada.
    cursos_robo.guardar_a_primeira_aula(4, AULAS_DO_SITE[0][2])
    cursos_robo.guardar_a_lista(4, LISTA_DO_CURSO)
    monkeypatch.setattr(cursos_robo, "ir_para_o_endereco", lambda d, endereco, pausa=None: (cursos_robo.COM_VIDEO, ""))
    monkeypatch.setattr(cursos_robo, "pausar_o_que_toca", lambda d, pausa=None: True)
    # A 4ª da lista (Regras), a 3ª do módulo "Primeiros passos", fechado: o toque nele leva à 1ª, e o Próximo duas vezes.
    site = ListaDoSite(MODULOS_DO_CURSO, abertos={0}, aberta=0, modulo_leva_a_primeira=True)
    assert cursos_robo.abrir_pela_lista(site, 4, 4, pausa=lambda segundos: None) == (True, "")
    assert site.toques == ["módulo 1", "o Próximo", "o Próximo"]
    assert site.todas[site.aberta] == "Regras"
    # A 1ª do módulo (Sobre o suporte): o toque no módulo já a abre.
    site = ListaDoSite(MODULOS_DO_CURSO, abertos={0}, aberta=0, modulo_leva_a_primeira=True)
    assert cursos_robo.abrir_pela_lista(site, 4, 2, pausa=lambda segundos: None) == (True, "")
    assert site.toques == ["módulo 1"] and site.todas[site.aberta] == "Sobre o suporte"
    # O Próximo que abre outra aula (a lista guardada diferente da do site) para, com o porquê.
    trocada = [dict(aula) for aula in LISTA_DO_CURSO]
    trocada[4]["nome"] = "Aula que mudou de nome"
    cursos_robo.guardar_a_lista(4, trocada)
    site = ListaDoSite(MODULOS_DO_CURSO, abertos={0}, aberta=0, modulo_leva_a_primeira=True)
    assert cursos_robo.abrir_pela_lista(site, 4, 4, pausa=lambda segundos: None) == (False, cursos_robo.OUTRA_AULA)


@pytest.mark.parametrize("sem_encadear", [False, True])
def test_o_ultimo_modulo_meio_escondido_pelo_proximo_e_tocado_na_parte_a_vista(sem_encadear):
    # 12/12/2026, às 18:39, curso 7 pelo explorar: a caixa da lista desce por trás da barra do Próximo no fim da
    # página e, com a caixa rolada até o fim, o botão do último módulo ficou com só 32 px à vista (de 2143 a 2175); nem
    # a página nem a caixa andavam mais, e a lista parava ("o botão de um módulo ficou fora do alcance"). O toque vai
    # ao meio da parte à vista, nunca ao Próximo. Às 20:04, o arrasto que começa dentro da caixa já no fim não andou a
    # página (sem_encadear), que parou uns 200 px antes do fim, com o botão inteiro embaixo da barra: a página é
    # arrastada com o dedo fora da caixa até o fim dela.
    site = ListaDoSite(MODULOS_DO_CURSO, altura_da_lista=963, margem=59, sem_encadear=sem_encadear)
    lista, porque = cursos_robo.ler_a_lista(site, pausa=lambda segundos: None)
    assert (lista, porque) == (LISTA_DO_CURSO, "")
    assert site.toques == ["módulo 0", "módulo 1", "módulo 2", "módulo 3", "módulo 4"] and site.puxados == []
    # O ponto do toque: o meio da parte à vista do botão (2143 a 2175); com menos de BOTAO_A_VISTA à vista, nenhum.
    tela = site.dump_hierarchy()
    assert cursos_robo._ponto_do_toque(tela, (42, 2143, 1010, 2267)) == (526, 2159)
    assert cursos_robo._ponto_do_toque(tela, (42, 2160, 1010, 2284)) is None


@pytest.mark.parametrize("sem_encadear", [False, True])
def test_a_noite_abre_a_aula_do_ultimo_modulo_meio_escondido_pelo_proximo(bm, monkeypatch, sem_encadear):
    # O mesmo último módulo na noite: a caixa não sobe mais, e o botão é tocado na parte à vista (sem_encadear: depois
    # de a página ir ao fim com o dedo fora da caixa); o site leva a página à 1ª aula dele (desde 12/12/2026), e a aula
    # pedida abre daí pelo Próximo.
    modulos = MODULOS_DO_CURSO[:-1] + [("Encontros ao vivo", [("Encontro 1", "1:02:03"), ("Encontro 2", "58:10"),
                                                              ("Encontro 3", "1:10:00")])]
    lista = [{"modulo": modulo, "nome": aula, "segundos": cursos_robo.segundos_do_tempo(tempo) if tempo else None}
             for modulo, aulas in modulos for aula, tempo in aulas]
    cursos_robo.guardar_a_primeira_aula(4, AULAS_DO_SITE[0][2])
    cursos_robo.guardar_a_lista(4, lista)
    monkeypatch.setattr(cursos_robo, "ir_para_o_endereco", lambda d, endereco, pausa=None: (cursos_robo.COM_VIDEO, ""))
    monkeypatch.setattr(cursos_robo, "pausar_o_que_toca", lambda d, pausa=None: True)
    site = ListaDoSite(modulos, abertos={0}, aberta=0, altura_da_lista=963, margem=59, modulo_leva_a_primeira=True,
                       sem_encadear=sem_encadear)
    assert cursos_robo.abrir_pela_lista(site, 4, len(lista) - 1, pausa=lambda segundos: None) == (True, "")
    assert site.toques == ["módulo 4", "o Próximo"] and site.todas[site.aberta] == "Encontro 2"


def test_a_aula_abre_pela_lista_tambem_com_a_aba_de_comentarios_aberta(bm, monkeypatch):
    # Nas gravações da noite de 24/11/2026, a aba aberta embaixo da aula era a de Comentários (o site lembra a última
    # escolhida): sem a lista na tela, a aba Módulos é tocada uma vez, e a aula abre pela lista como sempre.
    cursos_robo.guardar_a_primeira_aula(4, AULAS_DO_SITE[0][2])
    cursos_robo.guardar_a_lista(4, LISTA_DO_CURSO)
    monkeypatch.setattr(cursos_robo, "ir_para_o_endereco", lambda d, endereco, pausa=None: (cursos_robo.COM_VIDEO, ""))
    monkeypatch.setattr(cursos_robo, "pausar_o_que_toca", lambda d, pausa=None: True)
    site = ListaDoSite(MODULOS_DO_CURSO, comeco=2600, aba_aberta=False, aberta=4)
    assert cursos_robo.abrir_pela_lista(site, 4, 2, pausa=lambda segundos: None) == (True, "")
    assert site.toques == ["a aba Módulos", "módulo 1", "aula Sobre o suporte"] and site.puxados == []


class AbaQueDemora(ListaDoSite):
    """
    A aba Módulos que não pega nos primeiros toques (perdidos): o site desenha as abas antes de elas aceitarem o toque
    (10/12/2026, curso 7, com a aba Comentários aberta).
    """

    def __init__(self, *args, perdidos=1, **kwargs):
        super().__init__(*args, **kwargs)
        self.perdidos = perdidos

    def click(self, x, y):
        aba = self._na_tela(self.comeco - 250, self.comeco - 60)
        if not self.aba_aberta and self.perdidos and 60 <= x <= 336 and aba[0] <= y <= aba[1]:
            self.perdidos -= 1
            self.toques.append("a aba Módulos, sem pegar")
            return
        super().click(x, y)


def test_a_aba_modulos_que_nao_pegou_e_tocada_de_novo(bm, monkeypatch):
    # 10/12/2026, curso 7: a página veio com a aba Comentários aberta, e o toque único em Módulos, logo que a página
    # chegou, não pegou; a noite rolava a página, curta, até desistir. Sem a lista depois do toque, a aba é tocada de
    # novo, até VEZES_DA_ABA, na leitura da lista e na aula aberta pela lista.
    site = AbaQueDemora(MODULOS_DO_CURSO[:2], comeco=1500, aba_aberta=False)
    lista, porque = cursos_robo.ler_a_lista(site, pausa=lambda segundos: None)
    assert (lista, porque) == (LISTA_DO_CURSO[:4], "")
    assert site.toques[:2] == ["a aba Módulos, sem pegar", "a aba Módulos"]
    cursos_robo.guardar_a_primeira_aula(4, AULAS_DO_SITE[0][2])
    cursos_robo.guardar_a_lista(4, LISTA_DO_CURSO)
    monkeypatch.setattr(cursos_robo, "ir_para_o_endereco", lambda d, endereco, pausa=None: (cursos_robo.COM_VIDEO, ""))
    monkeypatch.setattr(cursos_robo, "pausar_o_que_toca", lambda d, pausa=None: True)
    site, esperas = AbaQueDemora(MODULOS_DO_CURSO, comeco=1500, aba_aberta=False, aberta=4, perdidos=2), []
    assert cursos_robo.abrir_pela_lista(site, 4, 2, pausa=esperas.append) == (True, "")
    assert site.toques == ["a aba Módulos, sem pegar"] * 2 + ["a aba Módulos", "módulo 1", "aula Sobre o suporte"]
    # Antes do 2º e do 3º toque, a espera a mais (o site acabando de chegar).
    assert esperas.count(cursos_robo.ESPERA_DA_ABA) >= 2
    # A aba que nunca pega para em VEZES_DA_ABA toques, e a aula fica sem a lista, como antes.
    site = AbaQueDemora(MODULOS_DO_CURSO, comeco=1500, aba_aberta=False, aberta=4, perdidos=9)
    assert cursos_robo.abrir_pela_lista(site, 4, 2, pausa=lambda segundos: None) == (False, cursos_robo.SEM_A_LISTA)
    assert site.toques.count("a aba Módulos, sem pegar") == cursos_robo.VEZES_DA_ABA


def test_a_lista_que_comeca_cortada_no_alto_nao_vale():
    # A página já rolada para o meio da lista: o começo dela ficou para trás, e a página não sobe (nada é guardado).
    site = ListaDoSite(MODULOS_DO_CURSO, abertos={0, 1, 3}, rolagem=2000)
    assert cursos_robo.ler_a_lista(site, pausa=lambda segundos: None) == (None, cursos_robo.LISTA_SEM_O_COMECO)
    assert site.toques == [] and site.puxados == []


def test_os_itens_da_lista_so_de_dentro_da_aba_modulos():
    # Os botões do leitor de PDF ("100%"), o Próximo e a bolha do chat ficam fora da aba Módulos; o botão cortado pela
    # beira da tela não é tocado.
    site = ListaDoSite(MODULOS_DO_CURSO, abertos={1}, rolagem=500)
    tela = site.dump_hierarchy().replace(
        '<node class="android.view.View" resource-id="radix-_r_m_-trigger-modules"',
        '<node class="android.widget.Button" resource-id="" clickable="true" text="100%" content-desc="" '
        'bounds="[322,400][435,450]" /><node class="android.view.View" resource-id="radix-_r_m_-trigger-modules"')
    caixa, itens = cursos_robo.itens_da_lista(tela)
    assert caixa[1] == 1267
    assert [(item["tipo"], item["nome"], item["segundos"]) for item in itens] == [
        ("módulo", "Comece por aqui", None), ("módulo", "Primeiros passos", None), ("aula", "Sobre o suporte", None),
        ("aula", "Como escolher o produto", 725), ("aula", "Regras", 190), ("módulo", "Módulo sem aula", None),
        ("módulo", "Semana 01", None)]
    # Embaixo da barra do Próximo (e cortado pela beira da tela), nenhum botão é tocado.
    assert [cursos_robo._tocavel(tela, item["caixa"]) for item in itens] == [True] * 5 + [False, False]
    assert cursos_robo.itens_da_lista("<quebrado") is None
    assert cursos_robo.itens_da_lista(tela.replace("-content-modules", "-content-coments")) is None


def test_a_lista_pelo_explorar_fica_no_mapa_e_vai_ao_claude_sem_os_enderecos(bm, monkeypatch):
    cursos_robo.guardar_a_primeira_aula(4, AULAS_DO_SITE[0][2])
    abertos = []
    monkeypatch.setattr(cursos_robo, "ir_para_o_endereco",
                        lambda d, endereco, pausa=None: abertos.append(endereco) or (cursos_robo.COM_VIDEO, ""))
    monkeypatch.setattr(cursos_robo, "pausar_o_que_toca", lambda d, pausa=None: True)
    casos = []
    monkeypatch.setattr(cursos_robo, "guardar_o_caso", lambda d, motivo, resultado="", passo="": casos.append(
        (motivo, resultado, passo)))
    # O passo toca a aula (o endereço abre a aula em que o site parou): o celular fica mudo, também de dia.
    assert cursos_robo.toca_aula("curso", "lista:4")
    site = ListaDoSite(MODULOS_DO_CURSO, abertos={0})
    ok, texto = cursos_robo.curso_no_explorar(site, "lista:4", pausa=lambda segundos: None)
    assert ok and abertos == [AULAS_DO_SITE[0][2]]
    # Só números no log público: nem os nomes dos módulos, nem os das aulas.
    assert texto == ("lista do curso 4: 4 módulo(s) com aula, 19 aula(s), 4 com a duração (84 min de vídeo) e 15 sem, "
                     "sem o total do site")
    # O começo da lista vai ao Claude pelos casos (o print e a forma da tela, cifrados).
    assert casos == [("o começo da lista", "lista das aulas", "ler a lista das aulas")]
    assert not any(modulo in texto for modulo, _aulas in MODULOS_DO_CURSO)
    curso = cursos_robo.mapa_das_aulas()["cursos"]["4"]
    assert curso["lista"] == LISTA_DO_CURSO and curso["lista_em"]
    # O pacote do Claude leva o mapa sem os endereços, mesmo sem aula guardada.
    assert cursos_robo.tem_lista()
    import io, json, zipfile
    with zipfile.ZipFile(io.BytesIO(cursos_robo.pacote_das_aulas())) as pacote:
        assert pacote.namelist() == ["mapa.json"]
        mapa = json.loads(pacote.read("mapa.json"))
    # Os cursos da plataforma nova vão juntos, depois dos de antes (P403 1).
    assert mapa["ordem"] == list(cursos_robo.TODOS_OS_CURSOS) and mapa["cursos"]["4"]["lista"] == LISTA_DO_CURSO
    assert "lessons" not in json.dumps(mapa)
    # A lista que não chega ao fim não troca a do mapa, e a tela dela vai ao Claude pelos casos.
    casos.clear()
    ok, texto = cursos_robo.curso_no_explorar(ListaDoSite(MODULOS_DO_CURSO, rolagem=2000), "lista:4",
                                              pausa=lambda segundos: None)
    assert not ok and texto == f"a lista do curso 4 não foi lida ({cursos_robo.LISTA_SEM_O_COMECO})"
    assert casos == [(cursos_robo.LISTA_SEM_O_COMECO, "lista não lida", "ler a lista das aulas")]
    assert cursos_robo.mapa_das_aulas()["cursos"]["4"]["lista"] == LISTA_DO_CURSO


def test_a_aula_que_ganha_a_duracao_na_leitura_seguinte_nao_se_repete():
    # 24/11/2026, curso 1: logo depois do toque no módulo, as últimas linhas vieram sem a duração, e a tela seguinte
    # mostrou o módulo inteiro de novo, já com ela: 13 aulas repetidas. O pedaço repetido é reconhecido pelos nomes, e
    # a duração que faltava vem da leitura nova.
    lidas = [("Aula 01", 330), ("Aula 02", 1167), ("Aula 07", None), ("Aula 08", None)]
    vistas = [("Aula 01", 330), ("Aula 02", 1167), ("Aula 07", 277), ("Aula 08", 302), ("Aula 09", 7389)]
    assert cursos_robo._juntar_as_aulas(lidas, vistas) == vistas
    # A aula sem vídeo, que nenhuma leitura mostra com a duração, continua sem ela.
    assert cursos_robo._juntar_as_aulas([("Dia 01", None)], [("Dia 01", None), ("Dia 02", None)]) == [
        ("Dia 01", None), ("Dia 02", None)]


def test_a_aula_e_reconhecida_pelo_numero_do_site_tambem_quando_o_texto_muda():
    # Cada linha de aula fica num bloco com o número da aula no site ("4981", em 24/11/2026): é a identidade dela em
    # toda leitura. O nome que termina como uma hora ("Mentoria 20:00"), antes de a duração aparecer, é lido como
    # "Mentoria" e 20 min; na leitura seguinte, com a duração, é a mesma aula, e não outra (a lista do curso 7 veio
    # com 2 aulas a mais que o site).
    mentorias = ("Mentorias ao vivo", [("Mentoria 20:00", "1:30:00"), ("Mentoria 21:00", "1:10:00")])
    site = ListaDoSite([MODULOS_DO_CURSO[0], mentorias, MODULOS_DO_CURSO[1]], abertos={0, 1}, numeros=True,
                       atrasadas={"Mentoria 20:00", "Mentoria 21:00"}, comeco=1600)
    lista, porque = cursos_robo.ler_a_lista(site, pausa=lambda segundos: None)
    assert porque == ""
    assert [(aula["modulo"], aula["nome"], aula["segundos"]) for aula in lista] == [
        ("Comece por aqui", "Boas vindas", 448), ("Mentorias ao vivo", "Mentoria 20:00", 5400),
        ("Mentorias ao vivo", "Mentoria 21:00", 4200), ("Primeiros passos", "Sobre o suporte", None),
        ("Primeiros passos", "Como escolher o produto", 725), ("Primeiros passos", "Regras", 190)]
    # O número da aula vem com cada linha (e fica na lista guardada, ao lado do nome).
    assert [aula["aula"] for aula in lista] == ["4000", "4001", "4002", "4003", "4004", "4005"]


def test_o_ultimo_modulo_no_fim_da_pagina_e_aberto_na_lista_e_pela_noite(bm, monkeypatch):
    # 24/11/2026, curso 6: o último módulo ficou no fim da página, sem lugar embaixo para as aulas, e a lista parou
    # ("o botão de um módulo ficou fora do alcance"). Sem aula à vista no fim da página, ele está fechado: é tocado
    # uma vez, na leitura da lista e na abertura de uma aula dele pela noite.
    ultima = len(LISTA_DO_CURSO) - 1
    site = ListaDoSite(MODULOS_DO_CURSO, margem=50, aberta=ultima)
    lista, porque = cursos_robo.ler_a_lista(site, pausa=lambda segundos: None)
    assert (lista, porque) == (LISTA_DO_CURSO, "")
    assert site.toques == ["módulo 0", "módulo 1", "módulo 2", "módulo 3", "módulo 4"] and site.puxados == []
    cursos_robo.guardar_a_primeira_aula(4, AULAS_DO_SITE[0][2])
    cursos_robo.guardar_a_lista(4, LISTA_DO_CURSO)
    monkeypatch.setattr(cursos_robo, "ir_para_o_endereco", lambda d, endereco, pausa=None: (cursos_robo.COM_VIDEO, ""))
    monkeypatch.setattr(cursos_robo, "pausar_o_que_toca", lambda d, pausa=None: True)
    site = ListaDoSite(MODULOS_DO_CURSO, abertos={0, 1, 2, 3}, margem=50, aberta=ultima)
    assert cursos_robo.abrir_pela_lista(site, 4, ultima + 1, pausa=lambda segundos: None) == (True, "")
    assert site.toques == ["módulo 4", "aula Encontro gravado"] and site.puxados == []


# O curso 4, em 24/11/2026: 2 módulos, um aberto de cada vez, e a lista rolando por dentro da caixa dela.
MODULOS_QUE_PULAM = [("Módulo de abertura", [(f"Abertura {numero}", "1:07") for numero in range(1, 4)]),
                     ("Módulo do método", [(f"Aula {numero:02d}", "4:54" if numero > 5 else None)
                                           for numero in range(1, 17)])]


def _lista_que_pula():
    todas = [(modulo, aula, tempo) for modulo, aulas in MODULOS_QUE_PULAM for aula, tempo in aulas]
    return [{"modulo": modulo, "nome": aula, "segundos": cursos_robo.segundos_do_tempo(tempo) if tempo else None,
             "aula": str(4000 + indice)} for indice, (modulo, aula, tempo) in enumerate(todas)]


def test_a_lista_que_rola_por_dentro_e_pula_sozinha_ate_a_aula_aberta():
    # 24/11/2026, curso 4: a lista rola por dentro de uma caixa, e o site abre um módulo de cada vez; aberto o 2º, ele
    # rolou a caixa sozinho até a aula aberta na página, perto do fim do módulo: o botão dele e as primeiras aulas
    # saíram por cima, e a lista vinha com 14 das 19 aulas, todas no 1º módulo. A caixa volta, por dentro, até o botão
    # do módulo aberto, e nenhum toque cai fora dela.
    site = ListaDoSite(MODULOS_QUE_PULAM, um_aberto=True, altura_da_lista=963, vai_a_aberta=True, aberta=17,
                       numeros=True)
    lista, porque = cursos_robo.ler_a_lista(site, pausa=lambda segundos: None)
    assert (lista, porque) == (_lista_que_pula(), "")
    assert site.toques == ["módulo 0", "módulo 1"] and site.subidas and site.puxados == []


def test_a_noite_acha_a_aula_que_rolou_por_cima_da_caixa_da_lista(bm, monkeypatch):
    # A noite abre a 2ª aula do 2º módulo com a página na aula em que o site parou (a 15ª dele): aberto o módulo, o site
    # rola a caixa da lista sozinho até ela, e a aula da vez fica por cima da caixa, na leitura da tela, por cima das
    # abas (o toque ali cairia nelas). Pela ordem da lista (o número da aula no site), a caixa volta até ela, por
    # dentro, e só a linha dentro da caixa é tocada.
    cursos_robo.guardar_a_primeira_aula(4, AULAS_DO_SITE[0][2])
    cursos_robo.guardar_a_lista(4, _lista_que_pula())
    monkeypatch.setattr(cursos_robo, "ir_para_o_endereco", lambda d, endereco, pausa=None: (cursos_robo.COM_VIDEO, ""))
    monkeypatch.setattr(cursos_robo, "pausar_o_que_toca", lambda d, pausa=None: True)
    site = ListaDoSite(MODULOS_QUE_PULAM, um_aberto=True, altura_da_lista=963, vai_a_aberta=True, aberta=17,
                       numeros=True)
    assert cursos_robo.abrir_pela_lista(site, 4, 5, pausa=lambda segundos: None) == (True, "")
    assert site.toques == ["módulo 1", "aula Aula 02"] and site.subidas and site.puxados == []


def test_a_noite_nao_passa_ao_curso_seguinte_sem_a_lista_do_curso_da_vez(bm):
    # Pedido do Rafael de 24/11/2026: curso por curso, na ordem. Sem a lista do curso da vez (o 4, o 1º da ordem), a
    # noite para nele, em vez de gravar as aulas do curso seguinte.
    cursos_robo.guardar_a_lista(5, LISTA_DO_CURSO)
    assert cursos_robo.proxima_aula() is None and cursos_robo.curso_sem_a_lista() == 4
    cursos_robo.guardar_a_lista(4, LISTA_DO_CURSO[:1])
    assert cursos_robo.proxima_aula() == (4, 1) and cursos_robo.curso_sem_a_lista() is None
    cursos_robo.anotar_a_aula_gravada(4, 1)
    assert cursos_robo.proxima_aula() == (5, 1)

def test_a_aula_da_noite_achada_pelo_numero_dela():
    # Com o número da aula na lista e na tela, a linha certa é a do número, também com duas aulas de mesmo nome; sem
    # ele, pelo nome.
    alvo = {"modulo": "Lives", "nome": "Live", "aula": "4002"}
    itens = [{"tipo": "módulo", "nome": "Lives", "caixa": (42, 300, 1010, 420)},
             {"tipo": "aula", "nome": "Live", "aula": "4001", "caixa": (178, 500, 942, 580)},
             {"tipo": "aula", "nome": "Live", "aula": "4002", "caixa": (178, 650, 942, 730)}]
    assert cursos_robo._linha_na_tela(itens, alvo, False)[0]["aula"] == "4002"
    assert cursos_robo._linha_na_tela(itens, {"modulo": "Lives", "nome": "Live"}, False)[0]["aula"] == "4001"


def test_juntar_as_aulas_pelo_numero_da_aula():
    # Com o número da aula, o pedaço repetido é reconhecido por ele, e a linha nova vale quando traz a duração.
    lidas = [("Aula 01", 330, "11"), ("Mentoria", 1200, "12")]
    vistas = [("Mentoria 20:00", 5400, "12"), ("Aula 03", 60, "13")]
    assert cursos_robo._juntar_as_aulas(lidas, vistas) == [
        ("Aula 01", 330, "11"), ("Mentoria 20:00", 5400, "12"), ("Aula 03", 60, "13")]
    # Sem a duração na leitura nova, fica a linha de antes; duas aulas de mesmo nome e números diferentes são duas.
    assert cursos_robo._juntar_as_aulas([("Dia", 60, "1")], [("Dia", None, "1"), ("Dia", None, "2")]) == [
        ("Dia", 60, "1"), ("Dia", None, "2")]


def test_ler_a_lista_de_novo_mantem_as_marcas_das_aulas(bm):
    # Ler a lista de novo (para consertar uma lista errada, como as de 24/11/2026) não apaga o que a noite gravou nem o
    # check do Claude: as marcas passam para a lista nova pelo módulo e pelo nome, também com uma aula nova no meio.
    cursos_robo.guardar_a_lista(4, LISTA_DO_CURSO)
    cursos_robo.anotar_a_aula_gravada(4, 2)
    cursos_robo.anotar_a_aula_gravada(4, 3, sem_video=True)
    cursos_robo.conferir_as_aulas(4, [3])
    nova = LISTA_DO_CURSO[:1] + [{"modulo": LISTA_DO_CURSO[0]["modulo"], "nome": "Aula nova", "segundos": 60}]
    cursos_robo.guardar_a_lista(4, nova + LISTA_DO_CURSO[1:])
    lista = cursos_robo.lista_do_curso(4)
    assert [aula["nome"] for aula in lista] == [aula["nome"] for aula in nova + LISTA_DO_CURSO[1:]]
    assert not lista[0].get("gravada_em") and not lista[1].get("gravada_em")
    assert lista[2].get("gravada_em") and not lista[2].get("vista_em")
    assert lista[3].get("gravada_em") and lista[3].get("sem_video") and lista[3].get("vista_em")


def test_a_lista_que_nao_bate_com_o_total_do_site_nao_e_guardada(bm, monkeypatch):
    # O alto da página diz o total de aulas do curso ("0% concluído · 0/T aulas"): a lista lida tem de bater com ele.
    # Em 24/11/2026, a do curso 1 veio com 41 linhas para 28 aulas, e a do curso 5, com 34 para 35.
    cursos_robo.guardar_a_primeira_aula(4, AULAS_DO_SITE[0][2])
    monkeypatch.setattr(cursos_robo, "ir_para_o_endereco", lambda d, endereco, pausa=None: (cursos_robo.COM_VIDEO, ""))
    monkeypatch.setattr(cursos_robo, "pausar_o_que_toca", lambda d, pausa=None: True)
    casos = []
    monkeypatch.setattr(cursos_robo, "guardar_o_caso", lambda d, motivo, resultado="", passo="": casos.append(
        resultado))
    ok, texto = cursos_robo.curso_no_explorar(ListaDoSite(MODULOS_DO_CURSO, abertos={0}, total=20), "lista:4",
                                              pausa=lambda segundos: None)
    assert not ok and texto == ("a lista do curso 4 tem 19 aula(s), 0 com o número da aula, e o site diz 20: a lista "
                                "não foi guardada, só a cópia para o Claude conferir")
    assert casos == ["lista das aulas", "lista não bate"] and not cursos_robo.lista_do_curso(4)
    # A lista que não bate fica à parte, só para o Claude conferir (vai no pacote das aulas, com o total do site); a
    # noite não a usa. A lista que bate, guardada depois, a tira.
    copia = cursos_robo.mapa_para_o_claude()["cursos"]["4"]["lista_sem_bater"]
    assert copia["total"] == 20 and len(copia["lista"]) == 19 and cursos_robo.tem_lista()
    assert cursos_robo.proxima_aula() is None
    cursos_robo.guardar_a_lista(4, LISTA_DO_CURSO)
    assert "lista_sem_bater" not in cursos_robo.mapa_para_o_claude()["cursos"]["4"]
    ok, texto = cursos_robo.curso_no_explorar(ListaDoSite(MODULOS_DO_CURSO, abertos={0}, total=19), "lista:4",
                                              pausa=lambda segundos: None)
    assert ok and texto.endswith(", o mesmo total do site") and len(cursos_robo.lista_do_curso(4)) == 19


@pytest.mark.parametrize("numero, toques", [
    (1, []), (3, ["módulo 1", "aula Como escolher o produto"]), (5, ["módulo 3", "aula Dia 01"]),
    (18, ["módulo 3", "aula Dia 14"]), (19, ["módulo 4", "aula Encontro gravado"])])
def test_a_aula_aberta_pelo_nome_na_lista_e_conferida_pelo_proximo(bm, monkeypatch, numero, toques):
    # O caminho da noite (pedido do Rafael de 24/11/2026, as aulas em ordem): o curso abre pelo endereço (a aula em
    # que o site parou), a página rola até a linha da aula, o módulo dela abre pelo botão, e a linha é tocada; o Próximo
    # confere que abriu a aula certa. Só o módulo da aula é aberto; a 1ª, no módulo já aberto, é tocada direto.
    cursos_robo.guardar_a_primeira_aula(4, AULAS_DO_SITE[0][2])
    cursos_robo.guardar_a_lista(4, LISTA_DO_CURSO)
    monkeypatch.setattr(cursos_robo, "ir_para_o_endereco", lambda d, endereco, pausa=None: (cursos_robo.COM_VIDEO, ""))
    monkeypatch.setattr(cursos_robo, "pausar_o_que_toca", lambda d, pausa=None: True)
    site = ListaDoSite(MODULOS_DO_CURSO, abertos={0}, aberta=2)
    assert cursos_robo.abrir_pela_lista(site, 4, numero, pausa=lambda segundos: None) == (True, "")
    nome = LISTA_DO_CURSO[numero - 1]["nome"]
    assert site.todas[site.aberta] == nome
    assert site.toques == (toques or [f"aula {nome}"]) and site.puxados == []


MODULOS_FECHADOS = [(f"Módulo {numero}", [(f"Aula {numero}.{aula}", "5:00") for aula in range(1, 4)])
                    for numero in range(1, 9)]


def test_o_modulo_fechado_e_cortado_no_alto_da_caixa_volta_inteiro_e_abre(bm, monkeypatch):
    # 29/11/2026, curso 1: a página da aula em que o site parou veio com todos os módulos fechados e a caixa da lista
    # rolada até o módulo da aula da vez, com o botão dele cortado no alto da caixa; sem nenhuma aula à vista para
    # dizer o lado, a noite rolava a lista para baixo até "a aula não apareceu na lista" (6 vezes, das 17:09 às 17:40).
    # A caixa volta, por dentro, até o botão inteiro, que é tocado uma vez, e a aula abre pelo nome.
    lista = [{"modulo": modulo, "nome": aula, "segundos": 300} for modulo, aulas in MODULOS_FECHADOS
             for aula, _tempo in aulas]
    cursos_robo.guardar_a_primeira_aula(4, AULAS_DO_SITE[0][2])
    cursos_robo.guardar_a_lista(4, lista)
    monkeypatch.setattr(cursos_robo, "ir_para_o_endereco", lambda d, endereco, pausa=None: (cursos_robo.COM_VIDEO, ""))
    monkeypatch.setattr(cursos_robo, "pausar_o_que_toca", lambda d, pausa=None: True)
    site = ListaDoSite(MODULOS_FECHADOS, comeco=848, altura_da_lista=963, aberta=9)
    # O botão do 3º módulo (de 384 a 508 na lista) com 56 px por cima da caixa, como na tela das 17:39.
    site.dentro = 440
    assert cursos_robo.abrir_pela_lista(site, 4, 8, pausa=lambda segundos: None) == (True, "")
    assert site.toques == ["módulo 2", "aula Aula 3.2"] and site.subidas and site.puxados == []


def test_sem_aula_a_vista_os_modulos_da_caixa_dizem_que_a_aula_esta_acima(bm, monkeypatch):
    # 10/12/2026, curso 7: a página da aula em que o site parou veio com todos os módulos fechados e a caixa da lista
    # rolada até o fim, sem nenhuma aula à vista e com o módulo da aula da vez tão acima que nem vinha na leitura da
    # tela; a noite rolava a página e desistia ("a aula não apareceu na lista"), e a gravação ficou parada na aula 21.
    # Os módulos dentro da caixa, todos depois do da aula na lista, dizem que ela está acima: a caixa volta, por dentro,
    # até o botão do módulo dela, e a aula abre pelo nome.
    modulos = [(f"Módulo {numero}", [(f"Aula {numero}.{aula}", "5:00") for aula in range(1, 4)])
               for numero in range(1, 31)]
    lista = [{"modulo": modulo, "nome": aula, "segundos": 300} for modulo, aulas in modulos for aula, _tempo in aulas]
    cursos_robo.guardar_a_primeira_aula(4, AULAS_DO_SITE[0][2])
    cursos_robo.guardar_a_lista(4, lista)
    monkeypatch.setattr(cursos_robo, "ir_para_o_endereco", lambda d, endereco, pausa=None: (cursos_robo.COM_VIDEO, ""))
    monkeypatch.setattr(cursos_robo, "pausar_o_que_toca", lambda d, pausa=None: True)
    site = ListaDoSite(modulos, comeco=848, rolagem=84, altura_da_lista=963, aberta=85)
    site.dentro = 10 ** 6
    janela, itens = cursos_robo.itens_da_lista(site.dump_hierarchy())
    assert {item["tipo"] for item in itens} == {"módulo"} and "Módulo 2" not in [item["nome"] for item in itens]
    assert any(not cursos_robo._na_janela(janela, item["caixa"]) for item in itens)
    assert cursos_robo.abrir_pela_lista(site, 4, 5, pausa=lambda segundos: None) == (True, "")
    assert site.todas[site.aberta] == "Aula 2.2" and site.subidas and site.toques[-1] == "aula Aula 2.2"
    assert "módulo 1" in site.toques and not site.puxados


def test_com_a_barra_de_baixo_do_chrome_a_pagina_termina_acima_dela():
    # O Chrome 158 (10/12/2026) ganhou uma barra embaixo, com o início, a nova guia, as guias e o menu; à vista, a página
    # encolhe por cima dela, e a bolha do chat e o Próximo do site sobem junto. Nenhum toque cai na barra nem na bolha.
    sem_a_barra = ('<hierarchy rotation="0"><node class="android.webkit.WebView" resource-id="" text="" '
                   'content-desc="" bounds="[0,120][1080,2394]" /></hierarchy>')
    com_a_barra = ('<hierarchy rotation="0"><node class="android.webkit.WebView" resource-id="" text="" '
                   'content-desc="" bounds="[0,120][1080,2247]" /><node class="android.widget.FrameLayout" '
                   'resource-id="com.android.chrome:id/bottom_app_bar_container" text="" content-desc="" '
                   'bounds="[0,2226][1080,2394]" /></hierarchy>')
    assert cursos_robo._fim_da_pagina(sem_a_barra) == cursos_robo.BAIXO_DA_TELA
    assert cursos_robo._topo_do_proximo(com_a_barra) == 2226
    assert cursos_robo._bolha_do_chat(sem_a_barra) == cursos_robo.BOLHA_DO_CHAT
    x1, y1, x2, y2 = cursos_robo._bolha_do_chat(com_a_barra)
    assert (x1, x2, y2) == (884, 1039, 2157) and y1 == 1999 - (2394 - 2226)
    assert cursos_robo._livre_para_tocar(sem_a_barra, (540, 2300))
    assert not cursos_robo._livre_para_tocar(com_a_barra, (540, 2300))
    assert cursos_robo._livre_para_tocar(sem_a_barra, (950, 1900))
    assert not cursos_robo._livre_para_tocar(com_a_barra, (950, 1900))


def test_a_versao_do_chrome_vai_ao_registro_so_quando_muda(bm):
    # 10/12/2026: a atualização para o Chrome 158 mudou a página da aula, e nada no registro dizia que o Chrome tinha
    # mudado. A 1ª versão lida e cada atualização vão ao registro, só com os números.
    import registro_processos

    def anotados():
        return [(resultado, detalhe) for _momento, _processo, resultado, detalhe, _origem
                in registro_processos.sequencia("curso", cursos_robo.PROCESSO_DO_CHROME, "2000-01-01")]

    assert cursos_robo.anotar_a_versao_do_chrome(None, "157.0.7900.12") == "157.0.7900.12"
    assert cursos_robo.anotar_a_versao_do_chrome(None, "157.0.7900.12") == "157.0.7900.12"
    assert cursos_robo.anotar_a_versao_do_chrome(None, "158.0.8127.107") == "158.0.8127.107"
    assert anotados() == [("versão lida", "157.0.7900.12"), ("atualizado", "157.0.7900.12 para 158.0.8127.107")]
    # Sem a leitura, ou com algo que não é só número, nada muda.
    assert cursos_robo.anotar_a_versao_do_chrome(None, "") is None
    assert cursos_robo.anotar_a_versao_do_chrome(None, "158 beta") is None
    assert cursos_robo.estado_da_noite()["versao_do_chrome"] == "158.0.8127.107" and len(anotados()) == 2


def test_o_lado_pela_ordem_dos_modulos_na_caixa():
    lista = [{"modulo": modulo, "nome": aula} for modulo, aulas in MODULOS_FECHADOS for aula, _tempo in aulas]
    janela = (0, 1000, 1080, 2000)

    def modulo(nome, y):
        return {"tipo": "módulo", "nome": nome, "caixa": (42, y, 1010, y + 124)}

    # Só os módulos dentro da caixa contam; o de cima, fora dela, não.
    abaixo_da_2 = [modulo("Módulo 1", 600), modulo("Módulo 4", 1100), modulo("Módulo 5", 1300)]
    assert cursos_robo._onde_esta_a_aula(abaixo_da_2, lista, 5, None, janela) == "acima"
    acima_da_20 = [modulo("Módulo 2", 1100), modulo("Módulo 3", 1300)]
    assert cursos_robo._onde_esta_a_aula(acima_da_20, lista, 20, None, janela) == "abaixo"
    em_volta = [modulo("Módulo 1", 1100), modulo("Módulo 4", 1300)]
    assert cursos_robo._onde_esta_a_aula(em_volta, lista, 5, None, janela) == ""
    # O nome de módulo que se repete na lista (dois trechos com o mesmo nome) não diz o lado.
    repetido = [dict(aula, modulo="Módulo 1") if aula["modulo"] == "Módulo 6" else aula for aula in lista]
    so_o_repetido = [modulo("Módulo 1", 1100)]
    assert cursos_robo._onde_esta_a_aula(so_o_repetido, repetido, 5, None, janela) == ""


@pytest.mark.parametrize("um_aberto, impulso, numeros", [
    (False, 1.0, False), (True, 1.0, False), (False, 2.7, False), (False, 1.0, True), (True, 2.7, True)])
def test_o_modulo_de_cima_com_a_caixa_baixa_na_tela_sobe_por_dentro_dela_e_abre(bm, monkeypatch, um_aberto, impulso,
                                                                                 numeros):
    # 03/12/2026, às 16:52 (curso:tocar:2:90 no explorar): a página no fim, com a caixa da lista baixa na tela e o pé
    # dela embaixo da barra do Próximo. A caixa volta até o botão do módulo da aula (fechado), que chega na parte de
    # baixo dela, sem lugar embaixo para as aulas; a rolagem da página, começada dentro da caixa, a levava de volta, e
    # a volta e a rolagem se repetiam até "a aula não apareceu na lista". O botão sobe por dentro da caixa, num
    # arrasto curto sem o embalo, até o alto dela, e é tocado; a aula abre pelo nome. impulso: a caixa que anda mais
    # que o arrasto (2,7 vezes, como a da descrição em 29/11/2026); numeros: as linhas com o número da aula no site.
    lista = [{"modulo": modulo, "nome": aula, "segundos": 300} for modulo, aulas in MODULOS_FECHADOS
             for aula, _tempo in aulas]
    if numeros:
        lista = [dict(aula, aula=str(4000 + indice)) for indice, aula in enumerate(lista)]
    cursos_robo.guardar_a_primeira_aula(4, AULAS_DO_SITE[0][2])
    cursos_robo.guardar_a_lista(4, lista)
    monkeypatch.setattr(cursos_robo, "ir_para_o_endereco", lambda d, endereco, pausa=None: (cursos_robo.COM_VIDEO, ""))
    monkeypatch.setattr(cursos_robo, "pausar_o_que_toca", lambda d, pausa=None: True)
    # A aula aberta no 6º módulo, o único aberto; a caixa de 700 px no fim da página (de 1694 a 2394 na tela, o pé
    # embaixo do Próximo, a partir de 2175) e rolada até o fim dela.
    site = ListaDoSite(MODULOS_FECHADOS, abertos={5}, aberta=15, comeco=2000, altura_da_lista=700, margem=0,
                       rolagem=573, um_aberto=um_aberto, impulso=impulso, numeros=numeros)
    site.dentro = 1286
    assert cursos_robo.abrir_pela_lista(site, 4, 8, pausa=lambda segundos: None) == (True, "")
    assert site.todas[site.aberta] == "Aula 3.2"
    assert site.toques == ["módulo 2", "aula Aula 3.2"] and site.puxados == []


def test_o_modulo_de_cima_a_vista_com_o_aberto_embaixo_e_tocado(bm, monkeypatch):
    # A aula da vez no módulo de cima (fechado, com o botão inteiro na caixa) e o módulo da aula aberta logo embaixo,
    # com as aulas dele à vista: elas vêm depois da aula da vez na lista, mas o botão do módulo dela está ali; ele é
    # tocado, em vez de a caixa voltar sem fim (a noite de 03/12/2026 parou assim, com a 283 aberta e a 282 no módulo de
    # cima).
    lista = [{"modulo": modulo, "nome": aula, "segundos": 300} for modulo, aulas in MODULOS_FECHADOS
             for aula, _tempo in aulas]
    cursos_robo.guardar_a_primeira_aula(4, AULAS_DO_SITE[0][2])
    cursos_robo.guardar_a_lista(4, lista)
    monkeypatch.setattr(cursos_robo, "ir_para_o_endereco", lambda d, endereco, pausa=None: (cursos_robo.COM_VIDEO, ""))
    monkeypatch.setattr(cursos_robo, "pausar_o_que_toca", lambda d, pausa=None: True)
    # Como no site, cada linha com o número da aula (o id do bloco dela), também na lista guardada.
    cursos_robo.guardar_a_lista(4, [dict(aula, aula=str(4000 + indice)) for indice, aula in enumerate(lista)])
    site = ListaDoSite(MODULOS_FECHADOS, abertos={3}, aberta=9, comeco=848, altura_da_lista=963, numeros=True)
    assert cursos_robo.abrir_pela_lista(site, 4, 5, pausa=lambda segundos: None) == (True, "")
    assert site.toques == ["módulo 1", "aula Aula 2.2"] and site.puxados == []


def test_a_aula_embaixo_do_proximo_sobe_por_dentro_da_caixa(bm, monkeypatch):
    # A linha da aula à vista na caixa baixa na tela, mas embaixo da barra do Próximo: sobe por dentro da caixa, sem
    # a página, e é tocada (nunca o Próximo).
    lista = [{"modulo": modulo, "nome": aula, "segundos": 300} for modulo, aulas in MODULOS_FECHADOS
             for aula, _tempo in aulas]
    cursos_robo.guardar_a_primeira_aula(4, AULAS_DO_SITE[0][2])
    cursos_robo.guardar_a_lista(4, lista)
    monkeypatch.setattr(cursos_robo, "ir_para_o_endereco", lambda d, endereco, pausa=None: (cursos_robo.COM_VIDEO, ""))
    monkeypatch.setattr(cursos_robo, "pausar_o_que_toca", lambda d, pausa=None: True)
    site = ListaDoSite(MODULOS_FECHADOS, abertos={5}, aberta=15, comeco=2000, altura_da_lista=700, margem=0,
                       rolagem=573)
    # A linha da Aula 6.3 de 2146 a 2232 na tela: dentro da caixa, com o pé embaixo do Próximo (2175).
    site.dentro = 1000
    assert cursos_robo.abrir_pela_lista(site, 4, 18, pausa=lambda segundos: None) == (True, "")
    assert site.toques == ["aula Aula 6.3"] and site.puxados == []


def test_a_caixa_baixa_que_nao_anda_nao_prende_a_noite(bm, monkeypatch):
    # A caixa baixa na tela que não anda com o dedo: a aula fica para a vez seguinte, sem um toque fora da caixa nem no
    # Próximo, e com poucas tentativas.
    lista = [{"modulo": modulo, "nome": aula, "segundos": 300} for modulo, aulas in MODULOS_FECHADOS
             for aula, _tempo in aulas]
    cursos_robo.guardar_a_primeira_aula(4, AULAS_DO_SITE[0][2])
    cursos_robo.guardar_a_lista(4, lista)
    monkeypatch.setattr(cursos_robo, "ir_para_o_endereco", lambda d, endereco, pausa=None: (cursos_robo.COM_VIDEO, ""))
    monkeypatch.setattr(cursos_robo, "pausar_o_que_toca", lambda d, pausa=None: True)

    class CaixaPresa(ListaDoSite):
        arrastos = 0

        def swipe(self, x1, y1, x2, y2, duracao=None):
            self.arrastos += 1

    # O botão do 3º módulo (fechado) na parte de baixo da caixa, sem lugar embaixo para as aulas.
    site = CaixaPresa(MODULOS_FECHADOS, abertos={5}, aberta=15, comeco=2000, altura_da_lista=700, margem=0,
                      rolagem=573)
    site.dentro = 161
    assert cursos_robo.abrir_pela_lista(site, 4, 8, pausa=lambda segundos: None) == (
        False, cursos_robo.SEM_A_AULA_NA_LISTA)
    # O botão, sem subir, é tocado assim mesmo; a linha da aula fica embaixo do Próximo e não é tocada.
    assert site.toques == ["módulo 2"] and site.arrastos <= 5


def test_a_caixa_que_nao_volta_nao_prende_a_noite(bm, monkeypatch):
    # A caixa que não anda para cima com o dedo (o botão continua cortado): uma subida por posição da lista, e a aula
    # fica para a vez seguinte, sem um toque fora da caixa.
    lista = [{"modulo": modulo, "nome": aula, "segundos": 300} for modulo, aulas in MODULOS_FECHADOS
             for aula, _tempo in aulas]
    cursos_robo.guardar_a_primeira_aula(4, AULAS_DO_SITE[0][2])
    cursos_robo.guardar_a_lista(4, lista)
    monkeypatch.setattr(cursos_robo, "ir_para_o_endereco", lambda d, endereco, pausa=None: (cursos_robo.COM_VIDEO, ""))
    monkeypatch.setattr(cursos_robo, "pausar_o_que_toca", lambda d, pausa=None: True)

    class CaixaParada(ListaDoSite):
        def swipe(self, x1, y1, x2, y2, duracao=None):
            if y2 > y1:
                self.subidas.append((x1, y1, x2, y2))
                return
            super().swipe(x1, y1, x2, y2, duracao)
    site = CaixaParada(MODULOS_FECHADOS, comeco=848, altura_da_lista=963, aberta=9)
    site.dentro = 440
    assert cursos_robo.abrir_pela_lista(site, 4, 8, pausa=lambda segundos: None) == (
        False, cursos_robo.SEM_A_AULA_NA_LISTA)
    assert 1 <= len(site.subidas) <= 3 and "fora da lista" not in site.toques


def test_a_aula_que_nao_aparece_na_lista_ou_abre_outra_nao_vale(bm, monkeypatch):
    cursos_robo.guardar_a_primeira_aula(4, AULAS_DO_SITE[0][2])
    monkeypatch.setattr(cursos_robo, "ir_para_o_endereco", lambda d, endereco, pausa=None: (cursos_robo.COM_VIDEO, ""))
    monkeypatch.setattr(cursos_robo, "pausar_o_que_toca", lambda d, pausa=None: True)
    sem_pausa = {"pausa": lambda segundos: None}
    # Antes do curso:lista:N, nenhuma aula abre pela lista.
    assert cursos_robo.abrir_pela_lista(ListaDoSite(MODULOS_DO_CURSO), 4, 1, **sem_pausa) == (
        False, cursos_robo.FORA_DA_LISTA)
    cursos_robo.guardar_a_lista(4, LISTA_DO_CURSO)
    assert cursos_robo.abrir_pela_lista(ListaDoSite(MODULOS_DO_CURSO), 4, 20, **sem_pausa) == (
        False, cursos_robo.FORA_DA_LISTA)
    # O site mudou a lista: a aula não está mais no módulo dela.
    outra = [(modulo, [aula for aula in aulas if aula[0] != "Regras"]) for modulo, aulas in MODULOS_DO_CURSO]
    site = ListaDoSite(outra, abertos={0})
    assert cursos_robo.abrir_pela_lista(site, 4, 4, **sem_pausa) == (False, cursos_robo.SEM_A_AULA_NA_LISTA)
    assert site.puxados == [] and not any(toque.startswith("aula") for toque in site.toques)

    # A linha tocada que não abre a aula (o Próximo não muda): a página não é a da aula da vez.
    class SemAbrir(ListaDoSite):
        def click(self, x, y):
            aberta = self.aberta
            super().click(x, y)
            self.aberta = aberta
    assert cursos_robo.abrir_pela_lista(SemAbrir(MODULOS_DO_CURSO, abertos={0}, aberta=9), 4, 3, **sem_pausa) == (
        False, cursos_robo.OUTRA_AULA)


def test_o_explorar_abre_a_aula_pela_lista_e_guarda_a_tela_para_o_claude(bm, monkeypatch):
    cursos_robo.guardar_a_primeira_aula(4, AULAS_DO_SITE[0][2])
    monkeypatch.setattr(cursos_robo, "ir_para_o_endereco", lambda d, endereco, pausa=None: (cursos_robo.COM_VIDEO, ""))
    monkeypatch.setattr(cursos_robo, "pausar_o_que_toca", lambda d, pausa=None: True)
    monkeypatch.setattr(cursos_robo, "midia_do_chrome", lambda d: None)
    casos = []
    monkeypatch.setattr(cursos_robo, "guardar_o_caso", lambda d, motivo, resultado="", passo="": casos.append(
        (motivo, resultado, passo)))
    site = ListaDoSite(MODULOS_DO_CURSO, abertos={0})
    assert cursos_robo.toca_aula("curso", "tocar:4:3")
    assert cursos_robo.curso_no_explorar(site, "tocar:4:3", pausa=lambda s: None) == (
        False, "o curso 4 ainda não tem a lista das aulas (curso:lista:4)")
    cursos_robo.guardar_a_lista(4, LISTA_DO_CURSO)
    assert cursos_robo.curso_no_explorar(site, "tocar:4:3", pausa=lambda s: None) == (
        True, "aula 3 do curso 4 aberta pela lista: sem o player à vista; sem vídeo no Chrome")
    assert casos == [("aula aberta pela lista", "aula pela lista", "abrir a aula pela lista")]
    assert cursos_robo.curso_no_explorar(site, "tocar:4:30", pausa=lambda s: None) == (
        False, f"a aula 30 do curso 4 não abriu pela lista ({cursos_robo.FORA_DA_LISTA})")
    assert not cursos_robo.curso_no_explorar(site, "tocar:12:1", pausa=lambda s: None)[0]


class CursoComLista(SiteDoCurso):
    """
    O site do curso com a aba Módulos embaixo da aula (24/11/2026): as aulas do SiteDoCurso, na ordem, nos módulos
    [(nome, quantas aulas)]. A página rola (rolagem: quanto ela desceu; 0 no alto, com a tela do SiteDoCurso e o
    player): o arrasto com o dedo para cima a desce, o com o dedo para baixo a sobe e, começado com ela no alto,
    recarrega o endereço da barra (recarregadas). Rolada, a tela mostra a lista: o botão de cada módulo ("N% Nome")
    abre e fecha as aulas dele embaixo, e o módulo da aula aberta fica aberto; o toque no nome de uma aula a abre sem
    mudar a rolagem (a página fica na lista; tocadas), e o Próximo e o Enter abrem a aula do alto. passa_no_fim: no fim
    do vídeo (fim_do_video), o site abre sozinho a aula seguinte, do alto, e o vídeo dela começa. recarga_no_toque: o
    toque na lista recarrega a página, do alto (a noite de 25/11/2026), e em tantas leituras da tela ela vem sem o
    player, só com o lugar dele, as abas e o Próximo; o "puxar para atualizar" a recarrega do mesmo jeito.
    abre_descida: as aulas (pelo número na lista, do 0) que o Próximo e o fim do vídeo abrem com a página descida até a
    descrição delas (a que tem um link) e as abas, sem o player na tela (a noite de 26/11/2026); o arrasto com o dedo
    para baixo a sobe até o player inteiro, sem recarregar. player_preto: {aula (do 0): leituras} as aulas que o
    Próximo abre no alto com o player ainda preto, só o lugar dele, as abas e o Próximo, por tantas leituras da tela
    (as aulas 246 e 247 do curso 2, em 03/12/2026).
    """
    COMECO, TOPO, ALTURA = 2300, 267, 2127

    def __init__(self, aulas, modulos=None, passa_no_fim=False, recarga_no_toque=0, abre_descida=(), player_preto=None,
                 **opcoes):
        self.player_preto = dict(player_preto or {})
        super().__init__(aulas, **opcoes)
        self.modulos = modulos or [("Módulo único", len(aulas))]
        self.rolagem, self.recarregadas, self.tocadas, self.passa_no_fim = 0, 0, [], passa_no_fim
        self.recarga_no_toque, self.carregando = recarga_no_toque, 0
        self.abre_descida, self.descida = frozenset(abre_descida), False
        self.modulos_abertos = {self._modulo_de(self.aberta)}

    def _modulo_de(self, numero):
        fim = 0
        for indice, (_nome, quantas) in enumerate(self.modulos):
            fim += quantas
            if numero < fim:
                return indice
        return len(self.modulos) - 1

    def _abrir(self, numero, do_alto=True):
        super()._abrir(numero)
        if do_alto:
            self.rolagem = 0
        self.descida = do_alto and numero in getattr(self, "abre_descida", ())
        self.no_alto = not self.rolagem and not self.descida
        if self.player_preto:
            self.carregando = self.player_preto.get(numero, 0)
        self.modulos_abertos = getattr(self, "modulos_abertos", set()) | {self._modulo_de(numero)}

    def fim_do_video(self):
        if self.passa_no_fim and self.aberta + 1 < len(self.aulas):
            self.aberturas.append((self.volume, self.gravando))
            self._abrir(self.aberta + 1)
            if self._com_video(self.aberta):
                self.midia = _sessao_do_chrome(3, 0)

    def _itens(self):
        itens, y, numero = [], self.COMECO, 0
        for indice, (nome, quantas) in enumerate(self.modulos):
            itens.append(("módulo", indice, f"{10 * indice}% {nome}", 42, 1010, y, y + 124))
            y += 192
            for _ in range(quantas):
                if indice in self.modulos_abertos:
                    aula, segundos = self.aulas[numero][0], self.aulas[numero][1]
                    texto = f"{aula} {segundos // 60}:{segundos % 60:02d}" if segundos else aula
                    itens.append(("aula", numero, texto, 178, 942, y, y + 86))
                    y += 150
                numero += 1
        return itens, y + 400

    def _na_tela(self, y1, y2):
        return max(y1 - self.rolagem + self.TOPO, self.TOPO), min(y2 - self.rolagem + self.TOPO, 2394)

    def _vindo(self):
        """A página recarregada, ainda sem o player: o lugar dele, as abas e o Próximo (o teste de 25/11, à 01:24)."""
        self.carregando -= 1
        nos = ['<node class="android.view.View" resource-id="video-player-container" clickable="false" text="" '
               'content-desc="" bounds="[0,487][1080,1096]" />',
               '<node class="android.view.View" resource-id="radix-_r_m_-trigger-modules" clickable="true" '
               'text="Módulos" content-desc="" bounds="[60,1466][336,1658]" />']
        if self.aberta + 1 < len(self.aulas):
            nos.append('<node class="android.widget.Button" resource-id="" clickable="true" content-desc="" '
                       f'text="Próximo: {self.aulas[self.aberta + 1][0]} Próxima aula:" '
                       'bounds="[0,2175][1080,2394]" />')
        return ('<hierarchy rotation="0"><node class="android.widget.EditText" '
                'resource-id="com.android.chrome:id/url_bar" clickable="true" focused="false" '
                f'text="{self.endereco_na_barra.removeprefix("https://")}" content-desc="" '
                'bounds="[211,120][691,267]" /><node class="android.webkit.WebView" resource-id="" text="" '
                'content-desc="" bounds="[0,267][1080,2394]">' + "".join(nos) + "</node></hierarchy>")

    def dump_hierarchy(self):
        tela = super().dump_hierarchy()
        if self.na_frente != CHROME or self.pagina or self.nova_guia or self.barra_em_foco:
            return tela
        if self.carregando and not self.rolagem:
            return self._vindo()
        if not self.rolagem:
            return tela
        itens, fim = self._itens()
        botoes = []
        for tipo, chave, texto, x1, x2, y1, y2 in itens:
            topo, baixo = self._na_tela(y1, y2)
            if baixo > topo:
                ident = f"radix-_r_{chave}_" if tipo == "módulo" else ""
                botoes.append(f'<node class="android.widget.Button" resource-id="{ident}" clickable="true" '
                              f'text="{texto}" content-desc="" bounds="[{x1},{topo}][{x2},{baixo}]" />')
        nos = []
        topo, baixo = self._na_tela(self.COMECO, fim - 400)
        if baixo > topo:
            nos.append('<node class="android.view.View" resource-id="radix-_r_m_-content-modules" clickable="false" '
                       f'text="" content-desc="" bounds="[42,{topo}][1039,{baixo}]">' + "".join(botoes) + "</node>")
        if self.aberta + 1 < len(self.aulas):
            nos.append('<node class="android.widget.Button" resource-id="" clickable="true" content-desc="" '
                       f'text="Próximo: {self.aulas[self.aberta + 1][0]} Próxima aula:" '
                       'bounds="[0,2175][1080,2394]" />')
        barra = ('<node class="android.widget.EditText" resource-id="com.android.chrome:id/url_bar" clickable="true" '
                 f'text="{self.endereco_na_barra.removeprefix("https://")}" content-desc="" '
                 'bounds="[211,120][691,267]" />')
        return ('<hierarchy rotation="0">' + barra + '<node class="android.webkit.WebView" resource-id="" text="" '
                'content-desc="" bounds="[0,267][1080,2394]">' + "".join(nos) + "</node></hierarchy>")

    def swipe(self, x1, y1, x2, y2, duracao=None):
        if self.pagina or self.nova_guia or self.barra_escondida:
            return super().swipe(x1, y1, x2, y2, duracao)
        self.rolagens.append((x1, y1, x2, y2))
        if y2 > y1 and self.descida and not self.rolagem:
            # A página descida até a descrição sobe: o player volta inteiro à tela, sem recarregar.
            self.descida, self.no_alto = False, True
            return
        if y2 > y1 and not self.rolagem:
            # No alto da página, o arrasto para baixo é o "puxar para atualizar": ela recarrega o endereço da barra.
            self.recarregadas += 1
            self._abrir(next(n for n, aula in enumerate(self.aulas) if aula[2] == self.endereco_na_barra))
            self.carregando = self.recarga_no_toque
            return
        _itens, fim = self._itens()
        self.rolagem = max(0, min(fim - self.ALTURA, self.rolagem + y1 - y2))
        self.no_alto = not self.rolagem

    def click(self, x, y):
        if not self.rolagem or y >= 2175 or y <= 267 or self.pagina:
            return super().click(x, y)
        self.toques.append((x, y))
        itens, _fim = self._itens()
        for tipo, chave, _texto, x1, x2, y1, y2 in itens:
            topo, baixo = self._na_tela(y1, y2)
            if x1 <= x <= x2 and topo <= y <= baixo:
                if tipo == "aula":
                    self.tocadas.append(chave)
                    self.aberturas.append((self.volume, self.gravando))
                    self._abrir(chave, do_alto=bool(self.recarga_no_toque))
                    self.carregando = self.recarga_no_toque
                else:
                    self.modulos_abertos ^= {chave}
                return


# O curso da noite: 2 módulos, a 3ª aula um documento; o endereço guardado abre a 4ª (onde o site parou).
AULAS_DA_LISTA = [("Aula um", 300, "https://escola.exemplo.pro/m/lessons/aaa111"),
                  ("Aula dois", 600, "https://escola.exemplo.pro/m/lessons/bbb222"),
                  AULA_DE_DOCUMENTO,
                  ("Aula quatro", 120, "https://escola.exemplo.pro/m/lessons/ddd444")]
MODULOS_DA_LISTA = [("Comece por aqui", 2), ("Prática", 2)]


def _lista_no_mapa(posicao, aulas=AULAS_DA_LISTA, modulos=MODULOS_DA_LISTA, retomada=3):
    """O curso com o endereço guardado (o da aula `retomada`, onde o site parou) e a lista das aulas no mapa."""
    assert cursos_robo.guardar_a_primeira_aula(posicao, aulas[retomada][2])
    nomes = [nome for nome, quantas in modulos for _ in range(quantas)]
    cursos_robo.guardar_a_lista(posicao, [{"modulo": modulo, "nome": aula[0], "segundos": aula[1] or None}
                                          for modulo, aula in zip(nomes, aulas)])


def _curso_da_noite(aulas=AULAS_DA_LISTA, modulos=MODULOS_DA_LISTA, retomada=3, **opcoes):
    """O site com o endereço guardado aberto antes numa aula qualquer do curso (a da retomada, sem o login)."""
    return CursoComLista(aulas, modulos, aberta=retomada, **opcoes)


def _registro_das_aulas():
    import registro_processos
    return [(linha[2], linha[3]) for linha in
            registro_processos.sequencia("curso", "aula do curso", "2000-01-01 00:00:00")]


def test_o_mapa_das_aulas_pela_lista_na_ordem_e_o_check_do_claude(bm):
    # Pedidos do Rafael de 24/11/2026: aula por aula, da 1ª à última de cada curso, curso por curso (P293 1), e o check
    # de cada aula só depois de o Claude conferir que ela foi vista inteira e que algo foi aprendido.
    assert cursos_robo.proxima_aula() is None
    assert not cursos_robo.guardar_a_primeira_aula(12, AULAS_DA_LISTA[0][2])
    assert not cursos_robo.guardar_a_primeira_aula(4, "x/y")
    _lista_no_mapa(5)
    _lista_no_mapa(4)
    assert cursos_robo.proxima_aula() == (4, 1)
    # O endereço guardado só leva ao curso; ele pode ser trocado a qualquer hora, e a lista fica.
    assert cursos_robo.guardar_a_primeira_aula(4, AULAS_DA_LISTA[1][2])
    assert cursos_robo.endereco_do_curso(4) == AULAS_DA_LISTA[1][2] and len(cursos_robo.lista_do_curso(4)) == 4
    # Guardada pela noite, a aula espera a conferência, e a noite segue para a seguinte; a que não ficou guardada nesta
    # noite fica para a seguinte.
    cursos_robo.anotar_a_aula_gravada(4, 1, _br("2026-11-25 00:30"))
    assert cursos_robo.proxima_aula() == (4, 2) and cursos_robo.proxima_aula(pular={(4, 2)}) == (4, 3)
    cursos_robo.anotar_a_aula_gravada(4, 3, sem_video=True)
    assert cursos_robo.lista_do_curso(4)[2]["sem_video"]
    assert cursos_robo.resumo_do_mapa().startswith(
        "curso 4: 0 de 4 aula(s) vista(s), 2 esperando a conferência; curso 5: 0 de 4 aula(s) vista(s)")
    # O check do Claude; a que não serviu volta inteira para a noite (P295 1).
    assert cursos_robo.conferir_as_aulas(4, {1, 3}) == 2
    assert cursos_robo.conferir_as_aulas(4, {3}, vistas=False) == 1
    lista = cursos_robo.lista_do_curso(4)
    assert lista[0]["vista_em"] and not {"gravada_em", "sem_video", "vista_em"} & set(lista[2])
    assert cursos_robo.proxima_aula() == (4, 2)
    assert cursos_robo.resumo_do_mapa().startswith("curso 4: 1 de 4 aula(s) vista(s), 0 esperando a conferência")
    # A gravada que não serviu (preta ou muda) volta a ficar por gravar; o curso todo visto passa ao seguinte.
    cursos_robo.anotar_a_aula_gravada(4, 2)
    cursos_robo.desmarcar_a_aula(4, 2)
    assert cursos_robo.proxima_aula() == (4, 2)
    cursos_robo.conferir_as_aulas(4, range(1, 5))
    assert cursos_robo.proxima_aula() == (5, 1)
    assert "curso 1: sem a lista das aulas" in cursos_robo.resumo_do_mapa()


def test_sem_aula_nova_as_regravacoes_da_p379_voltam_a_fila_uma_vez_so(bm, monkeypatch):
    # P379 1 (11/12/2026): depois da última aula nova guardada, as aulas das regravações voltam à fila como no refazer,
    # na ordem dos cursos, e a vez segue nelas; uma vez só.
    import registro_processos
    monkeypatch.setattr(cursos_robo, "ORDEM_DOS_CURSOS", (4, 5))
    monkeypatch.setattr(cursos_robo, "REGRAVAR_DEPOIS_DO_CURSO", {4: "1-2", 5: "2"})
    monkeypatch.setattr(cursos_robo, "LISTAS_DAS_REGRAVACOES", {4: 4, 5: 4})
    _lista_no_mapa(4)
    _lista_no_mapa(5)
    cursos_robo.conferir_as_aulas(4, range(1, 5))
    cursos_robo.conferir_as_aulas(5, range(1, 4))
    # Com aula nova por gravar, ela vem antes, e nada volta à fila.
    assert cursos_robo.aula_por_gravar() == (5, 4)
    assert cursos_robo.regravacoes_na_fila() == 0
    assert not bm.db.ler_config(cursos_robo.CHAVE_DAS_REGRAVACOES, {}).get("na_fila_em")
    # A última aula nova guardada, ainda sem o check: as regravações voltam à fila.
    cursos_robo.anotar_a_aula_gravada(5, 4)
    assert cursos_robo.aula_por_gravar() == (4, 1)
    lista4, lista5 = cursos_robo.lista_do_curso(4), cursos_robo.lista_do_curso(5)
    assert [bool(aula.get("vista_em")) for aula in lista4] == [False, False, True, True]
    assert not lista5[1].get("vista_em") and lista5[0].get("vista_em") and lista5[3].get("gravada_em")
    assert bm.db.ler_config(cursos_robo.CHAVE_DAS_REGRAVACOES, {})["aulas"] == 3
    assert [(linha[2], linha[3]) for linha in registro_processos.sequencia(
        "curso", cursos_robo.PROCESSO_DAS_REGRAVACOES, "2000-01-01 00:00:00")] == [("na fila", "3 aula(s)")]
    # Gravadas as regravações, nada volta de novo.
    for posicao, numero in ((4, 1), (4, 2), (5, 2)):
        cursos_robo.anotar_a_aula_gravada(posicao, numero)
    assert cursos_robo.aula_por_gravar() is None and cursos_robo.regravacoes_na_fila() == 0
    assert cursos_robo.lista_do_curso(4)[0].get("gravada_em")


def test_o_curso_achado_depois_so_entra_na_fila_com_a_lista(bm, monkeypatch):
    """
    Os dois do carrossel da página inicial (31/12/2026) não estavam na lista de Turmas: sem a lista das aulas, a vez segue para os cursos
    seguintes, em vez de parar neles; com ela, as aulas deles são gravadas.
    """
    assert set(cursos_robo.CURSOS_ACHADOS_DEPOIS) < set(cursos_robo.ORDEM_DOS_CURSOS)
    monkeypatch.setattr(cursos_robo, "ORDEM_DOS_CURSOS", (4, 8, 9))
    assert cursos_robo.curso_sem_a_lista() == 4                                  # os de sempre continuam parando a vez
    _lista_no_mapa(4)
    cursos_robo.conferir_as_aulas(4, range(1, 5))
    assert cursos_robo.proxima_aula() is None and cursos_robo.curso_sem_a_lista() is None
    _lista_no_mapa(9)
    assert cursos_robo.proxima_aula() == (9, 1) and cursos_robo.curso_sem_a_lista() is None
    assert cursos_robo.guardar_a_primeira_aula(8, AULAS_DO_SITE[0][2])


def test_a_aula_repetida_e_a_de_mesmo_nome_e_mesma_duracao_no_segundo_ja_vista(bm, monkeypatch):
    # O curso 8 (31/12/2026) repete 65 vídeos dos outros cursos do site; a data muda de lugar no nome de um deles.
    monkeypatch.setattr(cursos_robo, "ORDEM_DOS_CURSOS", (4, 8, 9))
    aulas = [("Aula um", 300, "https://escola.exemplo.pro/m/lessons/aaa111"),
             ("01.04.2026 - Como vender mais", 7340, "https://escola.exemplo.pro/m/lessons/bbb222"),
             ("Boas-vindas", None, "https://escola.exemplo.pro/m/lessons/ccc333"),
             ("Aula quatro", 120, "https://escola.exemplo.pro/m/lessons/ddd444")]
    _lista_no_mapa(4, aulas)
    _lista_no_mapa(8, [("AULA UM.", 300, aulas[0][2]), ("Como vender mais - 01.04.2026", 7340, aulas[1][2]),
                       ("Boas vindas", None, aulas[2][2]), ("Aula quatro", 121, aulas[3][2])])
    # Sem o check, nenhuma é tomada por já vista.
    assert [cursos_robo.repetida_de(8, numero) for numero in (1, 2, 3, 4)] == [None] * 4
    cursos_robo.conferir_as_aulas(4, range(1, 5))
    # A página de texto e a de 1 s a mais seguem como novas; o curso de sempre nunca é repetido.
    assert [cursos_robo.repetida_de(8, numero) for numero in (1, 2, 3, 4)] == [(4, 1), (4, 2), None, None]
    assert cursos_robo.repetida_de(4, 1) is None and cursos_robo.repetida_de(cursos_robo.CURSO_DO_YOUTUBE, 1) is None
    # A que o Claude manda gravar vai inteira, e a lista lida de novo não perde a marca da que já teve a página guardada.
    cursos_robo.conferir_as_aulas(8, [1], vistas=False)
    assert cursos_robo.repetida_de(8, 1) is None
    cursos_robo.anotar_a_aula_gravada(8, 2, sem_video=True, repetida=(4, 2))
    lista = cursos_robo.lista_do_curso(8)
    cursos_robo.guardar_a_lista(8, [{chave: aula[chave] for chave in ("modulo", "nome", "segundos")} for aula in lista])
    assert cursos_robo.lista_do_curso(8)[1][cursos_robo.REPETIDA] == "4:2"


def test_as_regravacoes_esperam_a_lista_de_todo_curso_e_o_curso_em_andamento(bm, monkeypatch):
    monkeypatch.setattr(cursos_robo, "ORDEM_DOS_CURSOS", (4, 5))
    monkeypatch.setattr(cursos_robo, "REGRAVAR_DEPOIS_DO_CURSO", {4: "1-2"})
    monkeypatch.setattr(cursos_robo, "LISTAS_DAS_REGRAVACOES", {4: 4})
    _lista_no_mapa(4)
    cursos_robo.conferir_as_aulas(4, range(1, 5))
    # O curso 5 sem a lista: a noite para nele, e nada volta à fila.
    assert cursos_robo.curso_sem_a_lista() == 5
    assert cursos_robo.aula_por_gravar() is None and cursos_robo.regravacoes_na_fila() == 0
    _lista_no_mapa(5)
    cursos_robo.conferir_as_aulas(5, range(1, 5))
    # Com o curso terminado (o robô de volta), nada volta à fila.
    monkeypatch.setattr(cursos_robo, "CURSO_EM_ANDAMENTO", False)
    assert cursos_robo.regravacoes_na_fila() == 0 and cursos_robo.lista_do_curso(4)[0].get("vista_em")
    monkeypatch.setattr(cursos_robo, "CURSO_EM_ANDAMENTO", True)
    assert cursos_robo.regravacoes_na_fila() == 2


def test_a_noite_comeca_nas_regravacoes_quando_acabam_as_aulas_novas(bm, monkeypatch):
    monkeypatch.setattr(cursos_robo, "ORDEM_DOS_CURSOS", (4,))
    monkeypatch.setattr(cursos_robo, "REGRAVAR_DEPOIS_DO_CURSO", {4: "3"})
    monkeypatch.setattr(cursos_robo, "LISTAS_DAS_REGRAVACOES", {4: 4})
    monkeypatch.setattr(cursos_robo, "na_madrugada", lambda config, agora=None: True)
    monkeypatch.setattr(cursos_robo, "disco_usado", lambda caminho=None: 20)
    _lista_no_mapa(4)
    cursos_robo.conferir_as_aulas(4, range(1, 5))
    assert cursos_robo.pode_comecar_a_noite() and cursos_robo.proxima_aula() == (4, 3)


def test_a_regravacao_segue_a_aula_quando_a_lista_relida_muda_os_numeros(bm, monkeypatch):
    # 12/12/2026: a lista do curso 7 relida ganhou 6 aulas novas no meio (os encontros ao vivo), e as de depois delas
    # mudaram de número. A marca da regravação, posta uma vez com a lista do tamanho das faixas, passa para a lista
    # nova com a aula: volta à fila a mesma aula, pelo número novo, depois das aulas novas.
    monkeypatch.setattr(cursos_robo, "ORDEM_DOS_CURSOS", (4,))
    monkeypatch.setattr(cursos_robo, "REGRAVAR_DEPOIS_DO_CURSO", {4: "3-4"})
    monkeypatch.setattr(cursos_robo, "LISTAS_DAS_REGRAVACOES", {4: 4})
    _lista_no_mapa(4)
    cursos_robo.conferir_as_aulas(4, range(1, 5))
    assert cursos_robo.marcar_as_regravacoes() == [4] and cursos_robo.marcar_as_regravacoes() == []
    assert [bool(aula.get("regravar")) for aula in cursos_robo.lista_do_curso(4)] == [False, False, True, True]
    nomes = [nome for nome, quantas in MODULOS_DA_LISTA for _ in range(quantas)]
    antigas = [{"modulo": modulo, "nome": aula[0], "segundos": aula[1] or None}
               for modulo, aula in zip(nomes, AULAS_DA_LISTA)]
    novas = [{"modulo": "Prática", "nome": f"Encontro {numero}", "segundos": 3600} for numero in (1, 2)]
    cursos_robo.guardar_a_lista(4, antigas[:2] + novas + antigas[2:])
    lista = cursos_robo.lista_do_curso(4)
    assert [bool(aula.get("regravar")) for aula in lista] == [False, False, False, False, True, True]
    assert [bool(aula.get("vista_em")) for aula in lista] == [True, True, False, False, True, True]
    # As novas vêm antes; gravadas, as marcadas voltam à fila pelos números novos.
    assert cursos_robo.aula_por_gravar() == (4, 3)
    cursos_robo.anotar_a_aula_gravada(4, 3)
    cursos_robo.anotar_a_aula_gravada(4, 4)
    assert cursos_robo.aula_por_gravar() == (4, 5)
    assert [bool(aula.get("vista_em") or aula.get("gravada_em")) for aula in cursos_robo.lista_do_curso(4)] == [
        True, True, True, True, False, False]


def test_sem_a_lista_do_tamanho_das_faixas_as_regravacoes_esperam_e_o_registro_diz(bm, monkeypatch):
    # A lista de outro tamanho já não tem as aulas nos números das faixas: nenhuma marca, nada volta à fila (a vez não
    # regrava a aula errada), e o registro diz o curso, uma vez por dia, para o Claude acertar as faixas.
    import registro_processos
    monkeypatch.setattr(cursos_robo, "ORDEM_DOS_CURSOS", (4,))
    monkeypatch.setattr(cursos_robo, "REGRAVAR_DEPOIS_DO_CURSO", {4: "3"})
    monkeypatch.setattr(cursos_robo, "LISTAS_DAS_REGRAVACOES", {4: 5})
    _lista_no_mapa(4)
    cursos_robo.conferir_as_aulas(4, range(1, 5))
    assert cursos_robo.aula_por_gravar() is None and cursos_robo.aula_por_gravar() is None
    assert not any(aula.get("regravar") for aula in cursos_robo.lista_do_curso(4))
    assert [(linha[2], linha[3]) for linha in registro_processos.sequencia(
        "curso", cursos_robo.PROCESSO_DAS_REGRAVACOES, "2000-01-01 00:00:00")] == [
        ("sem a marca", "curso 4: a lista tem 4 aula(s), e as faixas contam na de 5")]
    # As faixas acertadas: a marca entra, e a aula volta à fila.
    monkeypatch.setattr(cursos_robo, "LISTAS_DAS_REGRAVACOES", {4: 4})
    assert cursos_robo.aula_por_gravar() == (4, 3)


def test_as_regravacoes_sao_as_156_das_notas_perdidas_e_as_163_de_outras_plataformas_do_curso_7():
    numeros = cursos_robo.numeros_das_aulas(
        ";".join(f"{curso}:{faixas}" for curso, faixas in cursos_robo.REGRAVAR_DEPOIS_DO_CURSO.items()))
    # P379 1: as 156 da P354 1; P378 2 e P380 1: as 115 e as 48 do curso 7 (fora as 2 do fim da semana 4), na lista
    # de 408 aulas de 12/12/2026 (as de antes, da 26 em diante, andaram 6 com os encontros ao vivo novos).
    assert sum(len(numeros[curso]) for curso in (4, 5, 1, 2)) == 156 and len(numeros[7]) == 163
    assert not {96, 97, 138, 139, 171, 172, 223, 224} & numeros[7] and {86, 140, 170, 225, 231, 256} <= numeros[7]
    # Cada faixa conta na lista do tamanho dela, e nenhuma passa do fim.
    assert set(cursos_robo.LISTAS_DAS_REGRAVACOES) == set(cursos_robo.REGRAVAR_DEPOIS_DO_CURSO)
    assert cursos_robo.LISTAS_DAS_REGRAVACOES[7] == 408
    assert all(max(numeros[curso]) <= cursos_robo.LISTAS_DAS_REGRAVACOES[curso] for curso in numeros)
    # Na ordem dos cursos, as 156 das notas perdidas vêm antes das de outras plataformas.
    ordem = cursos_robo.ORDEM_DOS_CURSOS
    assert max(ordem.index(curso) for curso in (4, 5, 1, 2)) < ordem.index(7)


def test_os_numeros_da_conferencia_so_em_numeros():
    assert cursos_robo.numeros_das_aulas("4:15,16;5:2-4") == {4: {15, 16}, 5: {2, 3, 4}}
    assert cursos_robo.numeros_das_aulas(" 1: 3 - 5 , 9 ; ") == {1: {3, 4, 5, 9}}
    assert cursos_robo.numeros_das_aulas("") == {}
    for errado in ("4", "12:1", "4:a", "4:5-2", "4:0", "Aula um"):
        with pytest.raises(ValueError):
            cursos_robo.numeros_das_aulas(errado)


def test_a_conferencia_pelo_workflow_marca_as_vistas_e_manda_refazer(bm, capsys):
    _lista_no_mapa(4)
    assert cursos_robo.main(["aulas", "vistas", "4:1-2"]) == 0
    saida = capsys.readouterr().out
    assert saida.startswith("curso 4: 2 aula(s) marcada(s) como vista(s)\ncurso 4: 2 de 4 aula(s) vista(s)")
    assert cursos_robo.main(["aulas", "refazer", "4:2"]) == 0
    assert capsys.readouterr().out.startswith("curso 4: 1 aula(s) para a noite gravar de novo")
    assert cursos_robo.proxima_aula() == (4, 2)
    # Fora da lista ou fora do formato, nada muda.
    assert cursos_robo.main(["aulas", "vistas", "4:9"]) == 2
    assert "a 9 não existe. Nada mudou." in capsys.readouterr().out
    assert cursos_robo.main(["aulas", "vistas", "Aula um"]) == 2
    assert [bool(aula.get("vista_em")) for aula in cursos_robo.lista_do_curso(4)] == [True, False, False, False]
    # O workflow manda ao servidor só os números e os separadores.
    with open(os.path.join(os.path.dirname(__file__), "..", ".github", "workflows", "cursos_robo.yml"),
              encoding="utf-8") as arquivo:
        workflow = arquivo.read()
    assert "tr -dc '0-9:;,-'" in workflow and "servidor \"$PEDIDO '$NUMEROS'\"" in workflow


def test_a_gravada_que_espera_a_leitura_do_ajudante_nao_vai_ao_refazer(bm, monkeypatch, tmp_path, capsys):
    # Em 19/12/2026, a aula 3 da mentoria, gravada às 19:58 e na fila do ajudante atrás da 2, saía como gravada sem a
    # pasta e ia ao refazer: a gravação boa seria jogada fora. A que espera o ajudante sai à parte, fora do refazer.
    import json
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_GRAVACOES", str(tmp_path / "brutas"))
    _lista_no_mapa(5)
    cursos_robo.anotar_a_aula_gravada(5, 1, _br("2026-12-06 13:00"))
    brutas = tmp_path / "brutas"
    brutas.mkdir()
    (brutas / "20261206-130000-c05-a001.mkv").write_bytes(b"gravado")
    (brutas / "20261206-130000-c05-a001.mkv.json").write_text(json.dumps({"posicao": 5, "numero": 1, "fim": ""}),
                                                              encoding="utf-8")
    feito = cursos_robo.checar_as_gravacoes("2026-12-05")
    assert feito["sem_pasta"] == [] and feito["no_ajudante"] == [(5, 1, "2026-12-06 13:00:00")]
    assert cursos_robo.main(["aulas", "checar", "2026-12-05"]) == 0
    saida = capsys.readouterr().out
    assert "Esperando a leitura do ajudante no servidor: curso 5, aula 1 (gravada 06/12 13:00)" in saida
    assert "Para refazer pelo cursos_robo.yml" not in saida
    # Lida e sumida da fila sem a pasta (a leitura que falhou), aí sim vai ao refazer.
    os.remove(brutas / "20261206-130000-c05-a001.mkv.json")
    assert cursos_robo.checar_as_gravacoes("2026-12-05")["sem_pasta"] == [(5, 1, "2026-12-06 13:00:00")]


def test_a_conferencia_das_gravacoes_aponta_o_que_refazer_e_o_que_olhar(bm, monkeypatch, tmp_path, capsys):
    # Pedido do Rafael (10/12/2026): na volta do Claude depois de o crédito acabar, as aulas gravadas nesse meio são
    # conferidas pelos números, e a que não serve volta para a noite gravar de novo (o refazer).
    import json
    import registro_processos
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    _lista_no_mapa(4)
    _lista_no_mapa(5)

    def pasta(nome, **info):
        caminho = tmp_path / "aulas" / nome
        caminho.mkdir(parents=True)
        (caminho / "aula.json").write_text(json.dumps(info), encoding="utf-8")

    # A aula 1 (300 s na lista), inteira, com fala e fotos, e a página dela: ok. A gravação mais velha que a data e os
    # segundos pedidos pelo Claude ficam de fora.
    cursos_robo.anotar_a_aula_gravada(4, 1, _br("2026-12-06 10:00"))
    pasta("20261206-100000-c04-a001", curso=4, aula=1, gravada_em="2026-12-06 10:00:00", segundos=298,
          palavras=600, folhas=12, problema="")
    pasta("20261206-100500-c04-a001", curso=4, aula=1, gravada_em="2026-12-06 10:05:00",
          tipo=cursos_robo.PAGINA_DA_VIDEOAULA, telas=3, problema="")
    pasta("20261201-090000-c04-a001", curso=4, aula=1, gravada_em="2026-12-01 09:00:00", segundos=10,
          problema="a imagem saiu preta")
    pasta("20261206-150000-c04-a001", curso=4, aula=1, gravada_em="2026-12-06 15:00:00",
          tipo=cursos_robo.SEGUNDOS_PEDIDOS)
    # A aula 2 (600 s), com metade gravada: refazer. A 4 (120 s), inteira e quase sem fala: olhar. A 3 (o documento)
    # ficou sem gravar, antes da última gravada: a noite passou dela.
    cursos_robo.anotar_a_aula_gravada(4, 2, _br("2026-12-06 11:00"))
    pasta("20261206-110000-c04-a002", curso=4, aula=2, gravada_em="2026-12-06 11:00:00", segundos=300,
          palavras=900, folhas=10, problema="")
    cursos_robo.anotar_a_aula_gravada(4, 4, _br("2026-12-06 12:00"))
    pasta("20261206-120000-c04-a004", curso=4, aula=4, gravada_em="2026-12-06 12:00:00", segundos=121,
          palavras=2, folhas=3, problema="")
    registro_processos.registrar("curso", cursos_robo.PROCESSO_DA_AULA, "não abriu", "curso 4, aula 3: sem o Chrome",
                                 ok=False)
    # A aula 1 do curso 5, gravada no mapa, sem a pasta no servidor: refazer.
    cursos_robo.anotar_a_aula_gravada(5, 1, _br("2026-12-06 13:00"))
    # A aula 2 do curso 5, preta nas duas vezes, com a fala e o som (a aula 21 do curso 7, em 10/12/2026, 80 vezes): uma
    # linha só, com quantas foram; a noite não a marcou como gravada, e ela fica fora do refazer (já volta sozinha).
    for minuto in ("14:00", "16:00"):
        pasta(f"20261206-{minuto.replace(':', '')}00-c05-a002", curso=5, aula=2, gravada_em=f"2026-12-06 {minuto}:00",
              segundos=622, palavras=1500, som=-19.5, brilho=0, folhas=0, problema="a imagem saiu preta")

    feito = cursos_robo.checar_as_gravacoes("2026-12-05")
    assert feito["cursos"] == {4: {"aulas": 3, "pastas": 4, "ok": 1, "refazer": 1, "olhar": 1},
                               5: {"aulas": 1, "pastas": 2, "ok": 0, "refazer": 1, "olhar": 0}}
    assert feito["buracos"] == [(4, 3, "não abriu: sem o Chrome")]
    assert feito["sem_pasta"] == [(5, 1, "2026-12-06 13:00:00")]
    assert cursos_robo.main(["aulas", "checar", "2026-12-05"]) == 0
    saida = capsys.readouterr().out
    assert saida.startswith("Gravações conferidas desde 2026-12-05: 4 aula(s) em 6 pasta(s) no servidor\n"
                            "curso 4: 3 aula(s) em 4 pasta(s): 1 ok, 1 para refazer, 1 para olhar\n"
                            "curso 5: 1 aula(s) em 2 pasta(s): 0 ok, 1 para refazer, 0 para olhar\n")
    assert ("Para refazer: curso 4, aula 2 (vídeo, gravada 06/12 11:00): mais curta que a lista (50%); 300 s de "
            "600 s da lista; fala: 900 palavra(s)") in saida
    assert "Para olhar: curso 4, aula 4 (vídeo, gravada 06/12 12:00): quase sem fala (2 palavra(s) em 2 min)" in saida
    assert ("Para refazer: curso 5, aula 2 (vídeo, 2 gravações, a última 06/12 16:00): a imagem saiu preta; sem as "
            "fotos da tela; 622 s de 600 s da lista; fala: 1500 palavra(s); som: -19.5 LUFS; brilho: 0 de 255\n") in saida
    assert "A noite passou sem gravar: curso 4, aula 3 (a última tentativa: não abriu: sem o Chrome)" in saida
    assert "Gravada sem a pasta no servidor: curso 5, aula 1 (gravada 06/12 13:00)" in saida
    assert saida.rstrip().endswith("Para refazer pelo cursos_robo.yml: 4:2;5:1")
    # Sem a data, todas as guardadas: a preta de 01/12 da aula 1 não conta, porque a de 06/12 serve; a data fora do
    # formato não confere nada.
    assert cursos_robo.checar_as_gravacoes()["cursos"][4] == {"aulas": 3, "pastas": 5, "ok": 1, "refazer": 1,
                                                              "olhar": 1}
    assert cursos_robo.main(["aulas", "checar", "6/12"]) == 2
    # O workflow manda ao servidor só a data (números e hífens).
    with open(os.path.join(os.path.dirname(__file__), "..", ".github", "workflows", "cursos_robo.yml"),
              encoding="utf-8") as arquivo:
        workflow = arquivo.read()
    assert "DESDE=$(printf '%s' \"$AULAS\" | tr -dc '0-9-')" in workflow and 'servidor "checar $DESDE"' in workflow


def test_a_conferencia_separa_as_regravacoes_que_ainda_esperam_a_vez(bm, monkeypatch, tmp_path, capsys):
    # 17/12/2026: com a vez das regravações (P379 1) no curso 1, a conferência dava as 237 aulas dos cursos 2 e 7, que a
    # fila ainda não alcançou, como aulas que a noite passou sem gravar. A que ficou para trás da vez continua contando.
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    monkeypatch.setattr(cursos_robo, "ORDEM_DOS_CURSOS", (4, 5))
    monkeypatch.setattr(cursos_robo, "REGRAVAR_DEPOIS_DO_CURSO", {4: "1-3", 5: "1-2"})
    monkeypatch.setattr(cursos_robo, "LISTAS_DAS_REGRAVACOES", {4: 4, 5: 4})
    _lista_no_mapa(4)
    _lista_no_mapa(5)
    cursos_robo.conferir_as_aulas(4, range(1, 5))
    cursos_robo.conferir_as_aulas(5, range(1, 5))
    # Antes de a vez gravar alguma, as marcadas esperam: nenhuma passou.
    assert cursos_robo.aula_por_gravar() == (4, 1)
    feito = cursos_robo.checar_as_gravacoes()
    assert feito["buracos"] == [] and feito["na_fila"] == {4: 3, 5: 2}
    # A vez gravou a 1 e a 3 do curso 4: a 2 ficou para trás, e as do curso 5 ainda esperam.
    cursos_robo.anotar_a_aula_gravada(4, 1)
    cursos_robo.anotar_a_aula_gravada(4, 3)
    feito = cursos_robo.checar_as_gravacoes()
    assert [(curso, aula) for curso, aula, _tentativa in feito["buracos"]] == [(4, 2)]
    assert feito["na_fila"] == {5: 2}
    assert cursos_robo.main(["aulas", "checar", "2000-01-01"]) == 0
    saida = capsys.readouterr().out
    assert "A noite passou sem gravar: curso 4, aula 2 (sem tentativa nos últimos 3 dias)" in saida
    assert "A noite passou sem gravar: curso 5" not in saida
    assert "Na fila das regravações, ainda sem a vez: curso 5: 2 aula(s)" in saida


def test_as_escuras_com_fala_recusadas_antes_ficam_como_gravadas(bm, monkeypatch, tmp_path):
    # P373 1 (10/12/2026): a aula 21 do curso 7 foi recusada como preta 80 vezes (brilho 6, com a fala inteira). No
    # começo da vez, a gravação mais nova da aula que a regra de agora aceita fica como a da aula, as outras recusadas
    # como pretas saem do servidor, e a aula fica como gravada; a aula já gravada não muda.
    import json
    import registro_processos
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    _lista_no_mapa(5)

    def pasta(nome, **info):
        caminho = tmp_path / "aulas" / nome
        caminho.mkdir(parents=True)
        (caminho / "aula.json").write_text(json.dumps(info), encoding="utf-8")
        return caminho

    escura = dict(curso=5, aula=2, segundos=622, palavras=1500, som=-40.0, brilho=6, problema="a imagem saiu preta")
    pasta("20261205-170000-c05-a002", gravada_em="2026-12-05 17:00:00", **escura)
    nova = pasta("20261206-090000-c05-a002", gravada_em="2026-12-06 09:00:00", **escura)
    pasta("20261206-120000-c05-a002", gravada_em="2026-12-06 12:00:00", **dict(escura, brilho=0))
    # A aula 4, já gravada, com uma recusada antiga: não muda.
    cursos_robo.anotar_a_aula_gravada(5, 4, _br("2026-12-06 13:00"))
    antiga = pasta("20261205-180000-c05-a004", gravada_em="2026-12-05 18:00:00", **dict(escura, aula=4))
    assert cursos_robo.aceitar_as_escuras() == [(5, 2, 2)]
    assert sorted(os.listdir(tmp_path / "aulas")) == ["20261205-180000-c05-a004", "20261206-090000-c05-a002"]
    guardada = json.loads((nova / "aula.json").read_text(encoding="utf-8"))
    assert guardada["problema"] == "" and guardada["escura"] is True
    assert cursos_robo.lista_do_curso(5)[1]["gravada_em"] == "2026-12-06 09:00:00"
    assert json.loads((antiga / "aula.json").read_text(encoding="utf-8"))["problema"] == "a imagem saiu preta"
    assert [(resultado, detalhe) for _m, _p, resultado, detalhe, _o in registro_processos.sequencia(
        "curso", cursos_robo.PROCESSO_DA_AULA, "2000-01-01") if resultado == "aceita escura"] == [
        ("aceita escura", "curso 5, aula 2: escura com a fala ouvida (P373 1); 2 gravação(ões) recusada(s) apagada(s)")]
    # Na vez seguinte, nada mais a aceitar.
    assert cursos_robo.aceitar_as_escuras() == []


def test_as_suspeitas_de_cada_gravacao_pelos_numeros():
    lista = 600
    assert cursos_robo.suspeitas_da_gravacao({"segundos": 590, "palavras": 900, "folhas": 9}, lista) == []
    assert cursos_robo.suspeitas_da_gravacao({"segundos": 700, "palavras": 900, "folhas": 9}, lista) == [
        ("olhar", "mais longa que a lista (117%)")]
    # O gravador liga antes do vídeo e para depois dele (uns 25 s a mais em toda aula): na aula curta, não conta.
    assert cursos_robo.suspeitas_da_gravacao({"segundos": 157, "palavras": 300, "folhas": 4}, 133) == []
    assert cursos_robo.suspeitas_da_gravacao({"segundos": 65, "palavras": 100, "folhas": 2}, 42) == []
    assert cursos_robo.suspeitas_da_gravacao({"segundos": 590, "palavras": 900, "folhas": 0}, lista) == [
        ("olhar", "sem as fotos da tela")]
    assert cursos_robo.suspeitas_da_gravacao({"segundos": 590, "palavras": 0, "folhas": 9,
                                              "problema": "o som saiu mudo"}, None) == [
        ("refazer", "o som saiu mudo"), ("olhar", "quase sem fala (0 palavra(s) em 10 min)")]
    # A aula sem vídeo e a página da videoaula: só as telas contam.
    assert cursos_robo.suspeitas_da_gravacao({"tipo": cursos_robo.SEM_VIDEO, "telas": 0}) == [
        ("refazer", "sem as telas da página")]
    assert cursos_robo.suspeitas_da_gravacao({"tipo": cursos_robo.PAGINA_DA_VIDEOAULA, "telas": 4}) == []


def test_a_aula_tem_de_ter_som_do_primeiro_ao_ultimo_segundo():
    # Pedido do Rafael (31/12): "tenha garantia de que teve áudio a aula inteira, que às vezes pode pegar que no começo não saiu áudio".
    def gravada(sem_som, segundos=625):
        return {"segundos": segundos, "palavras": 900, "folhas": 9, "sem_som": sem_som}

    # O gravador liga antes do play e para depois do fim: a aula de 600 s inteira com som.
    inteira = gravada([[0, 5], [605, 625]])
    assert cursos_robo.falta_de_som(inteira, 600) == cursos_robo.falta_de_som(inteira) == (0, None)
    assert cursos_robo.suspeitas_da_gravacao(inteira, 600) == cursos_robo.suspeitas_da_gravacao(inteira) == []
    # O começo mudo, com o som ligado só na metade: a gravação não serve, com ou sem a duração da lista.
    metade = gravada([[0, 305], [605, 625]])
    assert cursos_robo.falta_de_som(metade, 600) == (290, [0, 305]) and cursos_robo.falta_de_som(metade) == (290, [0, 305])
    assert cursos_robo.suspeitas_da_gravacao(metade, 600) == [("refazer", "290 s da aula sem som, o maior trecho de 0 a 305 s")]
    # O som que some no fim, e o que some por pouco tempo no meio, que o Claude olha.
    assert cursos_robo.suspeitas_da_gravacao(gravada([[0, 5], [400, 625]]), 600) == [
        ("refazer", "180 s da aula sem som, o maior trecho de 400 a 625 s")]
    assert cursos_robo.suspeitas_da_gravacao(gravada([[0, 5], [100, 130], [300, 312], [605, 625]]), 600) == [
        ("olhar", "42 s da aula sem som, o maior trecho de 100 a 130 s")]
    # O vídeo que parou para carregar seguiu do mesmo ponto: o que tem som ainda fecha com a duração da aula. Sem a duração certa, é olhado.
    carregou = gravada([[0, 5], [66, 194], [733, 753]], 753)
    assert cursos_robo.falta_de_som(carregou, 600) == (0, None) and cursos_robo.suspeitas_da_gravacao(carregou, 600)[1:] == []
    assert ("refazer", "128 s da aula sem som, o maior trecho de 66 a 194 s") in cursos_robo.suspeitas_da_gravacao(carregou, 600, exata=False)
    # A gravação de antes dessa medida, e a que não deu para medir.
    assert cursos_robo.falta_de_som({"segundos": 625}, 600) == cursos_robo.falta_de_som(gravada(None), 600) == (0, None)


@pytest.fixture
def le(bm, monkeypatch, tmp_path):
    """Lê uma gravação de mentira de uma aula, com os trechos sem som dados: (a pasta que ficou ou None, a aula na lista)."""
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    monkeypatch.setattr(cursos_robo, "PASTA_DOS_SEGUNDOS", str(tmp_path / "segundos"))
    vezes = []

    def ler(sem_som, posicao=5, numero=2, segundos=625):
        vezes.append(1)
        pasta = tmp_path / "aulas" / f"20261231-1700{len(vezes):02d}-c{posicao:02d}-a{numero:03d}"

        def guardar(arquivo, curso, aula, fim):
            pasta.mkdir(parents=True)
            info = {"curso": curso, "aula": aula, "gravada_em": "2026-12-31 17:00:00", "segundos": segundos, "palavras": 1500, "folhas": 9,
                    "problema": "", "sem_som": sem_som}
            (pasta / "aula.json").write_text(json.dumps(info))
            return str(pasta), info
        cursos_robo.anotar_a_aula_gravada(posicao, numero)
        assert cursos_robo.ler_a_gravacao(str(tmp_path / "x.mkv"), posicao, numero, "o fim", guardar) == ""
        lista = cursos_robo.videos_recomendados() if posicao == cursos_robo.CURSO_DO_YOUTUBE else cursos_robo.lista_do_curso(posicao)
        return pasta if pasta.exists() else None, lista[numero - 1]
    return ler


def _uma_lista(posicao, **da_aula):
    import db
    db.atualizar_config(cursos_robo.CHAVE_DO_MAPA, lambda mapa: mapa.setdefault("cursos", {}).update({str(posicao): {
        "lista": [{"modulo": "M", "nome": "Aula 1", "segundos": 300}, {"modulo": "M", "nome": "Aula 2", "segundos": 600, **da_aula}]}}))


def test_a_aula_sem_som_num_pedaco_e_gravada_de_novo_sozinha(le):
    import db
    # Pedido do Rafael (31/12): o som do primeiro ao último segundo, e a que falhou gravada de novo, sem ele nem o Claude pedirem.
    _uma_lista(5)
    pasta, aula = le([[0, 305], [605, 625]])
    assert pasta is None and "gravada_em" not in aula
    assert consultar("SELECT detalhe FROM registro_processos WHERE resultado = ?", cursos_robo.DE_NOVO_PELO_SOM)[0].endswith(
        "290 s, de 0 a 305 s")
    # A seguinte, com o som inteiro, fica, e a conta zera.
    pasta, aula = le([[0, 5], [605, 625]])
    assert pasta and aula["gravada_em"] and db.ler_config(cursos_robo.CHAVE_SEM_SOM, {}) == {}
    # Pouco tempo sem som não volta à fila: o Claude olha.
    pasta, aula = le([[0, 5], [100, 150], [605, 625]])
    assert pasta and aula["gravada_em"]


def test_o_mesmo_silencio_nas_duas_gravacoes_e_da_propria_aula(le):
    _uma_lista(5)
    assert le([[0, 4], [200, 290], [605, 625]])[0] is None
    pasta, aula = le([[0, 5], [202, 293], [605, 625]])
    info = json.loads((pasta / "aula.json").read_text())
    assert aula["gravada_em"] and info["som_da_aula"] is True
    assert cursos_robo.suspeitas_da_gravacao(info, 600) == [("olhar", "91 s da aula sem som, o maior trecho de 202 a 293 s")]


def test_a_aula_que_nunca_vem_com_o_som_inteiro_para_na_terceira_gravacao(le):
    _uma_lista(5)
    assert le([[0, 100], [605, 625]])[0] is None and le([[300, 400], [605, 625]])[0] is None
    pasta, aula = le([[0, 5], [500, 625]])
    assert pasta and aula["gravada_em"]                      # fica para o Claude, com o porquê na conferência
    suspeitas = cursos_robo.checar_as_gravacoes()["suspeitas"]
    assert [(s["curso"], s["aula"], s["suspeitas"][0][0]) for s in suspeitas] == [(5, 2, "refazer")]


def test_na_plataforma_nova_a_duracao_em_minutos_cheios_nao_perdoa_o_silencio(le):
    # A lista dela vem em minutos: 10 min podem ser 9:31, e o pedaço que falta sumiria na conta.
    calado = [[0, 5], [300, 380], [605, 625]]
    _uma_lista(26)
    assert le(calado, posicao=26, segundos=700)[0] is None
    # Com a duração do próprio player, o que tem som fecha com a aula: foi o vídeo que parou para carregar.
    _uma_lista(26, exata=True)
    pasta, _aula = le(calado, posicao=26, segundos=705)
    (suspeita,) = cursos_robo.checar_as_gravacoes()["suspeitas"]
    assert pasta and suspeita["suspeitas"] == [("olhar", "mais longa que a lista (118%)")]


def test_o_claude_guarda_o_endereco_de_cada_curso_pelo_explorar(bm):
    # O passo curso:primeira:N lê o endereço na barra do Chrome e o guarda no banco; o log diz só números.
    site = SiteDoCurso(AULAS_DO_SITE, aberta=1)
    assert cursos_robo.curso_no_explorar(site, "primeira:4") == (True, "endereço do curso 4 guardado")
    assert cursos_robo.endereco_do_curso(4) == AULAS_DO_SITE[1][2]
    assert cursos_robo.curso_no_explorar(site, "primeira:12") == (
        False, "o curso vai de 1 a 9 (a posição na lista de Turmas)")
    assert not cursos_robo.curso_no_explorar(site, "primeira:x")[0]
    assert not cursos_robo.curso_no_explorar(site, "segunda:4")[0]
    fora = SiteDoCurso([("Cursos", 0, "https://escola.exemplo.pro/m/courses")])
    assert cursos_robo.curso_no_explorar(fora, "primeira:5") == (False, "a tela não é a de uma aula do curso")
    ok, resumo = cursos_robo.curso_no_explorar(site, "")
    assert ok and resumo.startswith("curso 4: sem a lista das aulas; curso 5: sem a lista das aulas")
    assert "escola" not in resumo and "Aula" not in resumo


@pytest.fixture
def noite_do_curso(bm, monkeypatch, tmp_path):
    """
    A madrugada do curso com o celular livre, o disco folgado e a gravação de mentira, na ordem da de verdade (o
    gravador, o volume, a página, o play e a conferência da aula): fim_da(nome) diz como o vídeo acabou; no fim dele,
    o site pode passar sozinho para a aula seguinte. Anota as aulas gravadas e a duração que cada uma levou.
    """
    import contextlib
    import celular_robo
    # O Menu de acessibilidade já ligado (P333 1), com a leitura da tela que não o desliga: o celular de mentira da
    # noite não tem as configurações do Android nem o servidor do uiautomator2.
    monkeypatch.setattr(celular_robo, "ligar_o_menu", lambda d=None: celular_robo.MENU_JA_LIGADO)
    monkeypatch.setattr(celular_robo, "leitura_sem_desligar_os_servicos", lambda d: False)
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_GRAVACOES", str(tmp_path / "brutas"))
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    monkeypatch.setattr(cursos_robo, "disco_usado", lambda caminho=None: 20)
    monkeypatch.setattr(cursos_robo, "_madrugada_agora", lambda: True)
    # A madrugada mal começou: cabe qualquer aula da lista de mentira.
    monkeypatch.setattr(cursos_robo, "resto_da_madrugada", lambda config, agora=None: 4 * 60 * 60, raising=False)
    sem_deploy_no_meio(monkeypatch)
    gravadas, duracoes, casos = [], [], []
    monkeypatch.setattr(cursos_robo, "guardar_o_caso",
                        lambda d, motivo, resultado="não abriu", passo="": casos.append((motivo, resultado)),
                        raising=False)

    def rodar(site, ajudante, fim_da=lambda nome: (True, "o vídeo parou"), conectado=lambda: True, reconectar=None):
        def gravar(d, alvo, destino, ir_para_a_aula, tocar, pausa=None, duracao=None, na_aula_certa=None, **_):
            d.gravando = True
            try:
                cursos_robo.subir_o_volume(d)
                tipo, porque = ir_para_a_aula(d)
                if not tipo:
                    return False, False, (porque if porque in cursos_robo.PARADAS_DA_AULA
                                          else f"a aula não abriu ({porque})")
                if tipo == cursos_robo.SEM_VIDEO:
                    return True, False, tipo
                assert tocar(d)
                if na_aula_certa and not na_aula_certa(d):
                    return True, False, cursos_robo.OUTRA_PAGINA
                gravadas.append(d.aulas[d.aberta][0])
                duracoes.append(duracao)
                with open(destino, "wb") as arquivo:
                    arquivo.write(b"aula")
                feito = (True,) + tuple(fim_da(gravadas[-1]))
                if feito[2] in ("o vídeo parou", "outro vídeo começou"):
                    d.fim_do_video()
                return feito
            finally:
                cursos_robo.pausar_o_que_toca(d, pausa)
                cursos_robo.devolver_o_volume(d, pausa)
                d.gravando = False

        monkeypatch.setattr(cursos_robo, "gravar_a_aula", gravar, raising=False)

        @contextlib.contextmanager
        def trava():
            yield True
        return cursos_robo.noite(conectar=lambda: site, pausa=lambda s: None, ajudante=ajudante, trava=trava,
                                 conectado=conectado, reconectar=reconectar or (lambda: (False, "fora")))
    rodar.gravadas, rodar.duracoes, rodar.casos = gravadas, duracoes, casos
    return rodar


def test_a_ligacao_que_cai_na_pagina_da_videoaula_nao_derruba_a_vez(noite_do_curso, monkeypatch):
    # 12/12/2026, às 02:27: a ligação com o servidor da leitura da tela caiu num toque (RemoteDisconnected), na página
    # de uma videoaula, e a vez inteira caiu. A videoaula gravada inteira vale; só a página fica sem guardar, e a noite
    # segue para as aulas seguintes.
    import http.client
    _lista_no_mapa(4)
    site, ajudante = _curso_da_noite(), AjudanteNaHora()
    original, quedas = cursos_robo._guardar_a_pagina_da_videoaula, []

    def pagina(d, posicao, numero, pausa, vigiar):
        if not quedas:
            quedas.append(numero)
            raise http.client.RemoteDisconnected("Remote end closed connection without response")
        return original(d, posicao, numero, pausa, vigiar)
    monkeypatch.setattr(cursos_robo, "_guardar_a_pagina_da_videoaula", pagina)
    resumo = noite_do_curso(site, ajudante)
    assert quedas and resumo.startswith("3 aula(s) gravada(s)")
    assert noite_do_curso.gravadas == ["Aula um", "Aula dois", "Aula quatro"]
    sem_pagina = [detalhe for resultado, detalhe in _registro_das_aulas() if resultado == cursos_robo.PAGINA_SEM_GUARDAR]
    assert len(sem_pagina) == 1 and cursos_robo.LIGACAO_CAIU in sem_pagina[0]
    assert "RemoteDisconnected em" in sem_pagina[0]


def test_a_ligacao_que_cai_ao_abrir_a_aula_tenta_a_aula_de_novo(noite_do_curso, monkeypatch):
    # A queda antes de a aula ficar gravada: a aula é tentada de novo, do começo, pela ligação nova, e nenhuma é pulada.
    import http.client
    _lista_no_mapa(4)
    site, ajudante = _curso_da_noite(), AjudanteNaHora()
    original, quedas = cursos_robo.abrir_a_aula_da_vez, []

    def abrir(d, posicao, numero, pausa, vigiar=None, ja_aberta=False):
        if not quedas:
            quedas.append(numero)
            raise ConnectionResetError("a conexão caiu")
        return original(d, posicao, numero, pausa, vigiar, ja_aberta=ja_aberta)
    monkeypatch.setattr(cursos_robo, "abrir_a_aula_da_vez", abrir)
    resumo = noite_do_curso(site, ajudante)
    assert quedas and resumo.startswith("3 aula(s) gravada(s)")
    assert noite_do_curso.gravadas == ["Aula um", "Aula dois", "Aula quatro"]
    caidas = [(resultado, detalhe) for resultado, detalhe in _registro_das_aulas() if cursos_robo.LIGACAO_CAIU in detalhe]
    assert len(caidas) == 1 and caidas[0][0] == "não abriu"
    assert cursos_robo.ligacao_caiu(http.client.RemoteDisconnected("caiu"))


def test_erro_do_codigo_na_aula_continua_derrubando_a_vez(noite_do_curso, monkeypatch):
    # Só a ligação que cai é tratada: o erro do código continua aparecendo (o rastro no journal e o "caiu" no registro).
    _lista_no_mapa(4)
    site, ajudante = _curso_da_noite(), AjudanteNaHora()
    monkeypatch.setattr(cursos_robo, "abrir_a_aula_da_vez", lambda *a, **k: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        noite_do_curso(site, ajudante)
    assert not cursos_robo.ligacao_caiu(ZeroDivisionError()) and cursos_robo.ligacao_caiu(BrokenPipeError())


def test_a_resposta_cortada_da_leitura_da_tela_e_a_ligacao_caindo():
    # 16/12/2026, 20:43: o dump_hierarchy de entrar_na_tela_cheia saiu com JSONDecodeError de dentro do uiautomator2, e a
    # vez do curso caiu inteira. Vindo de dentro da biblioteca, é a ligação que caiu (a aula é tentada de novo); vindo do
    # código do projeto, continua um erro.
    import json

    def erro_em(arquivo):
        lugar = {}
        exec(compile("def ler():\n    import json\n    return json.loads('')\n", arquivo, "exec"), lugar)
        try:
            lugar["ler"]()
        except json.JSONDecodeError as e:
            return e
    assert cursos_robo.ligacao_caiu(erro_em("/srv/venv/lib/python3.12/site-packages/uiautomator2/core.py"))
    assert not cursos_robo.ligacao_caiu(erro_em("/home/ubuntu/shopee/cursos_robo.py"))


def test_a_noite_grava_as_aulas_na_ordem_da_lista_e_nao_pula_nenhuma(noite_do_curso):
    # Vídeo do Rafael de 24/11/2026, 00:17: o endereço guardado abre a aula em que o site parou, e a noite pulava
    # aulas. A 1ª do curso abre pela lista (o toque no nome dela, com o gravador gravando), e cada uma das outras pelo
    # Próximo da de antes, conferida pelo nome dela na lista; o documento é guardado com a página, e a página nunca é
    # arrastada para baixo no alto (o Chrome a recarregaria).
    _lista_no_mapa(4)
    site, ajudante = _curso_da_noite(), AjudanteNaHora()
    resumo = noite_do_curso(site, ajudante)
    # Só o curso 4 tem a lista: a noite para no 5, o da vez, sem passar ao seguinte.
    assert resumo == ("3 aula(s) gravada(s), 3 guardada(s), 0 pela metade, 1 sem vídeo guardada(s); parou: o curso 5 "
                      "sem a lista das aulas")
    assert noite_do_curso.gravadas == ["Aula um", "Aula dois", "Aula quatro"]
    assert noite_do_curso.duracoes == [300, 600, 120]
    assert ajudante.lidas == [(4, 1, "o vídeo parou"), (4, 2, "o vídeo parou"), (4, 4, "o vídeo parou")]
    assert site.tocadas == [0] and site.recarregadas == 0
    lista = cursos_robo.lista_do_curso(4)
    assert all(aula["gravada_em"] for aula in lista) and [bool(aula.get("sem_video")) for aula in lista] == [
        False, False, True, False]
    assert not any(aula.get("vista_em") for aula in lista)
    assert _registro_das_aulas() == [("guardada sem vídeo",
                                      "curso 4, aula 3: 1 tela(s), 5 linha(s), 1 link(s) (1 aberto(s)), "
                                      "documento de 2 KB, sem comentário (a aba não apareceu)")]
    (pasta,) = os.listdir(cursos_robo.PASTA_DAS_AULAS)
    assert pasta.endswith("-c04-a003") and not cursos_robo.gravando()
    # O documento saiu do celular, e nenhum link foi tocado.
    assert site.baixados == [] and (464, 1942) not in site.toques


def test_a_vez_reconecta_o_celular_fora_antes_de_parar(noite_do_curso):
    # 06/12/2026: com a Postagem pausada pelo curso, ninguém reconectava o celular, e a gravação ficou parada até o
    # Retomar Postagem, mesmo com a Depuração por Wi-Fi ligada de novo. A vez tenta pela rede antes de parar.
    _lista_no_mapa(4)
    site, ajudante = _curso_da_noite(), AjudanteNaHora()
    no_ar, tentativas = iter([False] + [True] * 50), []
    noite_do_curso(site, ajudante, conectado=lambda: next(no_ar),
                   reconectar=lambda: tentativas.append(1) or (True, ""))
    assert tentativas == [1] and noite_do_curso.gravadas == ["Aula um", "Aula dois", "Aula quatro"]
    assert consultar("SELECT COUNT(*) FROM registro_processos WHERE robo = 'curso' AND processo = ? AND resultado = ?",
                     cursos_robo.PROCESSO_DO_CELULAR_NO_CURSO, "reconectado")[0] == 1


def test_a_vez_para_quando_o_celular_nao_volta_pela_rede(noite_do_curso):
    _lista_no_mapa(4)
    tentativas = []
    resumo = noite_do_curso(_curso_da_noite(), AjudanteNaHora(), conectado=lambda: False,
                            reconectar=lambda: tentativas.append(1) or (False, "a Depuração por Wi-Fi está desligada"))
    assert resumo.endswith("parou: o celular desconectado") and tentativas == [1]
    assert noite_do_curso.gravadas == []


def test_a_aula_que_nao_cabe_no_resto_da_madrugada_fica_para_a_noite_seguinte(noite_do_curso, monkeypatch):
    # A 1ª aula (5 min, com a folga de 5 min) cabe nos 700 s que faltam; a 2ª (10 min) não: a noite para nela, sem
    # abri-la e sem pular para a seguinte, e ela é a 1ª da noite seguinte.
    _lista_no_mapa(4)
    monkeypatch.setattr(cursos_robo, "resto_da_madrugada", lambda config, agora=None: 700)
    resumo = noite_do_curso(_curso_da_noite(), AjudanteNaHora())
    assert resumo == ("1 aula(s) gravada(s), 1 guardada(s), 0 pela metade, 0 sem vídeo guardada(s); parou: "
                      + cursos_robo.NAO_CABE)
    assert noite_do_curso.gravadas == ["Aula um"] and cursos_robo.proxima_aula() == (4, 2)


def test_a_vez_que_acaba_porque_a_aula_nao_cabe_deixa_a_seguinte_comecar_logo(noite_do_curso, monkeypatch):
    # No curso o dia todo (P332 1), a vez que acaba só porque a aula seguinte não cabe no resto dela avisa o painel,
    # que liga a seguinte em até 1 min (pedido do Rafael, 29/11/2026: o celular ficava até 15 min parado na página do
    # curso, esperando a volta do agendador). O aviso vale VEZ_SEGUINTE_VALE s.
    from datetime import timedelta
    _lista_no_mapa(4)
    monkeypatch.setattr(cursos_robo, "CURSO_O_DIA_TODO", True)
    monkeypatch.setattr(cursos_robo, "resto_da_madrugada", lambda config, agora=None: 700)
    resumo = noite_do_curso(_curso_da_noite(), AjudanteNaHora())
    assert resumo.endswith(cursos_robo.NAO_CABE) and cursos_robo.vez_seguinte_logo()
    depois = cursos_robo._agora() + timedelta(seconds=cursos_robo.VEZ_SEGUINTE_VALE + 60)
    assert not cursos_robo.vez_seguinte_logo(depois)
    # A vez que não grava nada (a 2ª aula não cabe nem no começo dela) espera a volta de sempre: ligada a cada
    # minuto, ela pararia a cada minuto do mesmo jeito.
    resumo = noite_do_curso(_curso_da_noite(), AjudanteNaHora())
    assert resumo.startswith("0 aula(s) gravada(s)") and resumo.endswith(cursos_robo.NAO_CABE)
    assert not cursos_robo.vez_seguinte_logo()
    # Fora do curso o dia todo (a madrugada de antes da P332 1), a mesma parada espera a volta de sempre, e a vez que
    # começa apaga o aviso da de antes.
    monkeypatch.setattr(cursos_robo, "CURSO_O_DIA_TODO", False)
    resumo = noite_do_curso(_curso_da_noite(), AjudanteNaHora())
    assert resumo.endswith(cursos_robo.NAO_CABE) and not cursos_robo.vez_seguinte_logo()
    assert cursos_robo.estado_da_noite()["seguinte_logo"] is False


def test_a_vez_que_para_por_outro_motivo_espera_a_volta_de_sempre(noite_do_curso, monkeypatch):
    # O curso 5, o da vez, sem a lista das aulas: a vez para, e a seguinte só vem na volta do agendador (uma parada que
    # se repetiria a cada minuto).
    _lista_no_mapa(4)
    monkeypatch.setattr(cursos_robo, "CURSO_O_DIA_TODO", True)
    resumo = noite_do_curso(_curso_da_noite(), AjudanteNaHora())
    assert resumo.endswith("o curso 5 sem a lista das aulas") and not cursos_robo.vez_seguinte_logo()


def test_o_olho_no_codigo_ve_o_arquivo_que_o_deploy_trocou(tmp_path):
    # Pacote do curso de 29/11/2026: a aula 6 do curso 5 foi guardada às 21:54 por uma vez começada antes do deploy das
    # 20:19, com o limite antigo de 40 telas do documento do link. Entre uma aula e outra, a vez confere se o código que
    # ela carregou mudou no disco.
    a, b, c, d = (tmp_path / f"{nome}.py" for nome in "abcd")
    antes = time.time() - 3600
    for arquivo in (a, b, c, d):
        arquivo.write_text("x = 1\n")
        os.utime(arquivo, (antes, antes))
    carregados = {str(a), str(b)}
    olho = cursos_robo.OlhoNoCodigo(arquivos=lambda: set(carregados), comeco=time.time() - 60)
    assert not olho.mudou()
    # O módulo que a vez só carrega depois de começar, sem mudar desde antes dela: a cópia na memória é a do disco.
    carregados.add(str(c))
    assert not olho.mudou()
    # O deploy reescreve um arquivo carregado: a vez vê, e vê de novo na conferência seguinte.
    agora = time.time()
    os.utime(a, (agora, agora))
    assert olho.mudou() and olho.mudou()
    # O módulo carregado depois do começo, com o arquivo trocado depois dele, também conta (a cópia pode ser antiga).
    tardio = cursos_robo.OlhoNoCodigo(arquivos=lambda: set(carregados) - {str(a)}, comeco=time.time() - 60)
    assert not tardio.mudou()
    os.utime(d, (agora, agora))
    carregados.add(str(d))
    assert tardio.mudou()
    # O arquivo que sumiu também.
    sumiu = cursos_robo.OlhoNoCodigo(arquivos=lambda: {str(b)}, comeco=time.time() - 60)
    os.remove(b)
    assert sumiu.mudou()


def test_a_vez_para_antes_da_aula_seguinte_quando_o_deploy_troca_o_codigo(noite_do_curso, monkeypatch):
    # A vez segue com o código que carregou ao começar: a aula 6 do curso 5, guardada por uma vez começada antes do
    # deploy das 20:19 de 29/11/2026, leu o documento do link só até o limite antigo. Trocado o código no disco, a vez
    # para antes de abrir a aula seguinte (a que grava não é cortada), e a seguinte começa logo, já com o código novo,
    # também quando a vez ainda não gravou nada.
    _lista_no_mapa(4)
    monkeypatch.setattr(cursos_robo, "CURSO_O_DIA_TODO", True)
    conferencias = []

    class Olho:
        mudar_na = 2

        def __init__(self, *args, **kwargs):
            conferencias.clear()

        def mudou(self):
            conferencias.append(1)
            return len(conferencias) == Olho.mudar_na

    monkeypatch.setattr(cursos_robo, "OlhoNoCodigo", Olho)
    resumo = noite_do_curso(_curso_da_noite(), AjudanteNaHora())
    assert resumo == ("1 aula(s) gravada(s), 1 guardada(s), 0 pela metade, 0 sem vídeo guardada(s); parou: "
                      + cursos_robo.CODIGO_NOVO)
    assert noite_do_curso.gravadas == ["Aula um"] and cursos_robo.proxima_aula() == (4, 2)
    assert cursos_robo.vez_seguinte_logo()
    Olho.mudar_na = 1
    resumo = noite_do_curso(_curso_da_noite(), AjudanteNaHora())
    assert resumo.startswith("0 aula(s) gravada(s)") and resumo.endswith(cursos_robo.CODIGO_NOVO)
    assert cursos_robo.vez_seguinte_logo()


def test_a_vez_para_entre_as_aulas_para_a_saude_do_dia(noite_do_curso, monkeypatch):
    # P348 2 (30/11/2026): com o robô pausado pelo curso, a Saúde do Vídeo do dia sai de manhã, entre uma aula e outra.
    # Pedido o celular enquanto a 1ª aula grava, ela acaba inteira, e a vez para antes da seguinte; com o pedido
    # aberto, nenhuma vez começa, e, solto o pedido (lida a Saúde), a seguinte começa logo.
    _lista_no_mapa(4)
    monkeypatch.setattr(cursos_robo, "CURSO_O_DIA_TODO", True)
    marcar = cursos_robo.anotar_a_aula_gravada

    def marcar_e_pedir(*args, **kwargs):
        marcar(*args, **kwargs)
        cursos_robo.pedir_entre_as_aulas()
    monkeypatch.setattr(cursos_robo, "anotar_a_aula_gravada", marcar_e_pedir)
    resumo = noite_do_curso(_curso_da_noite(), AjudanteNaHora())
    assert resumo == ("1 aula(s) gravada(s), 1 guardada(s), 0 pela metade, 0 sem vídeo guardada(s); parou: "
                      + cursos_robo.ENTRE_AS_AULAS)
    assert noite_do_curso.gravadas == ["Aula um"] and cursos_robo.proxima_aula() == (4, 2)
    assert cursos_robo.vez_seguinte_logo() and cursos_robo.pedido_entre_as_aulas()
    assert not cursos_robo.pode_comecar_a_noite()
    cursos_robo.soltar_o_pedido_entre_as_aulas()
    assert cursos_robo.pode_comecar_a_noite()


def test_a_vez_volta_sozinha_uns_minutos_depois_do_explorar(noite_do_curso, monkeypatch):
    # 24/12/2026: às 20h41, acabou o último de nove explorar seguidos entre as aulas, e o celular ficou 11 min parado, até a
    # volta do agendador do robô. A vez seguinte espera uns minutos (o explorar costuma voltar com os passos seguintes) e
    # começa sozinha; começada, o painel não liga outra por causa dele.
    from datetime import timedelta
    _lista_no_mapa(4)
    monkeypatch.setattr(cursos_robo, "CURSO_O_DIA_TODO", True)
    fim = cursos_robo._agora()
    assert not cursos_robo.vez_seguinte_logo(fim) and cursos_robo.pode_comecar_a_noite(fim)
    cursos_robo.anotar_o_fim_do_explorar(fim)
    logo = fim + timedelta(seconds=cursos_robo.ESPERA_DEPOIS_DO_EXPLORAR - 30)
    assert not cursos_robo.vez_seguinte_logo(logo) and not cursos_robo.pode_comecar_a_noite(logo)
    depois = fim + timedelta(seconds=cursos_robo.ESPERA_DEPOIS_DO_EXPLORAR + 30)
    assert cursos_robo.vez_seguinte_logo(depois) and cursos_robo.pode_comecar_a_noite(depois)
    assert not cursos_robo.vez_seguinte_logo(fim + timedelta(seconds=cursos_robo.VEZ_SEGUINTE_VALE + 60))
    monkeypatch.setattr(cursos_robo, "CURSO_O_DIA_TODO", False)
    assert not cursos_robo.vez_seguinte_logo(depois)
    monkeypatch.setattr(cursos_robo, "CURSO_O_DIA_TODO", True)
    cursos_robo.anotar_o_fim_do_explorar(fim - timedelta(minutes=10))
    noite_do_curso(_curso_da_noite(), AjudanteNaHora())
    assert not cursos_robo.estado_da_noite().get("explorar_acabou_em")


def test_a_noite_que_comeca_com_a_shopee_na_frente_e_a_sessao_vencida(noite_do_curso, monkeypatch):
    # A rodada do robô deixa a Shopee no Eu: o Chrome vem antes da 1ª aula. Com a sessão do site vencida, o login fica
    # fora da gravação (o curso abre antes, mudo e sem o gravador).
    _lista_no_mapa(4)
    monkeypatch.setattr(cursos_robo, "_entrar", _login_de_mentira(), raising=False)
    site = _curso_da_noite(na_frente="com.shopee.br", sessao_vencida=True, volume=6)
    resumo = noite_do_curso(site, AjudanteNaHora())
    assert resumo.startswith("3 aula(s) gravada(s)") and noite_do_curso.gravadas[0] == "Aula um"
    # O Chrome vem à frente antes da 1ª aula e de novo depois da guia do link do documento (fechada, ela o tira da
    # frente).
    assert site.abertos == [CHROME, CHROME] and site.logins == [(0, False)]


def test_a_aula_so_abre_muda_ou_com_o_gravador_gravando(noite_do_curso):
    # O vídeo pode começar a tocar sozinho quando a página da aula abre, e o celular fica no quarto do Rafael (pedido
    # dele, 22/11): cada aula aberta antes da gravação abre com o volume de mídia em 0; a da gravação, com o volume da
    # aula só com o gravador gravando (o som vai só ao servidor). O de antes fica guardado, e o robô o devolve.
    _lista_no_mapa(4)
    site = _curso_da_noite(volume=6, autoplay=True)
    assert noite_do_curso(site, AjudanteNaHora()).startswith("3 aula(s) gravada(s)")
    assert all(volume == 0 or gravando for volume, gravando in site.aberturas)
    assert (0, False) in site.aberturas and (8, True) in site.aberturas
    assert cursos_robo.estado_da_noite()["volume_antes"] == 6
    # O vídeo que começou sozinho não leva o toque no play (seria a pausa): só a 1ª aula, pausada enquanto a página
    # subia da lista, volta pelo play.
    assert site.toques.count((539, 793)) == 1 and site.recarregadas == 0


def test_a_aula_que_nao_abre_fica_no_registro_com_o_porque(noite_do_curso):
    # O porquê de a aula não abrir vai ao registro de cada aula, para o relatório da manhã; 2 seguidas param a noite.
    _lista_no_mapa(4)
    site = _curso_da_noite(na_frente="com.android.systemui", abre_o_chrome=False)
    resumo = noite_do_curso(site, AjudanteNaHora())
    assert resumo == ("0 aula(s) gravada(s), 0 guardada(s), 0 pela metade, 0 sem vídeo guardada(s); parou: a aula não "
                      "abriu (o Chrome não veio para a frente)")
    assert _registro_das_aulas() == [
        ("não abriu", "curso 4, aula 1: a aula não abriu (o Chrome não veio para a frente)")] * 2
    # A tela da 1ª que não abriu fica guardada para o Claude achar o porquê (só uma por noite).
    assert noite_do_curso.casos == [("a aula não abriu (o Chrome não veio para a frente)", "não abriu")]


def test_sem_a_leitura_do_volume_a_aula_nao_abre(noite_do_curso):
    # Sem a certeza de o celular estar mudo, a aula não abre: nada é tocado, e a noite para.
    _lista_no_mapa(4)
    surdo = _curso_da_noite(responde=False)
    resumo = noite_do_curso(surdo, AjudanteNaHora())
    assert resumo.endswith("parou: o celular não ficou mudo antes de abrir a aula") and surdo.toques == []


def test_a_noite_poe_a_tela_em_pe_antes_de_abrir_a_aula(noite_do_curso):
    # Madrugada de 26/11/2026: com o celular de lado e a rotação automática ligada, o Chrome veio deitado, e a lista de
    # aulas do site não aparecia (as duas tentativas pararam). P301 2: a rotação automática desligada de vez e a tela
    # em pé, antes de qualquer toque, e o registro diz que a noite a pôs em pé.
    import registro_processos
    _lista_no_mapa(4)
    deitado = _curso_da_noite(rotacao={"accelerometer_rotation": "1", "user_rotation": "1"})
    resumo = noite_do_curso(deitado, AjudanteNaHora())
    assert resumo.startswith("3 aula(s) gravada(s)")
    assert deitado.rotacao == {"accelerometer_rotation": "0", "user_rotation": "0"}
    mudancas = [c for c in deitado.comandos if c[:2] == ["settings", "put"]]
    assert mudancas == [["settings", "put", "system", "accelerometer_rotation", "0"],
                        ["settings", "put", "system", "user_rotation", "0"]]
    # Antes do 1º toque e do celular mudo: a tela em pé é a primeira coisa da aula.
    assert deitado.comandos.index(mudancas[-1]) < next(n for n, c in enumerate(deitado.comandos)
                                                       if c[:3] == ["cmd", "media_session", "volume"])
    assert [(linha[2], linha[3]) for linha in registro_processos.sequencia(
        "curso", "tela do celular", "2000-01-01 00:00:00")] == [("posta em pé", "rotação automática desligada")]


def test_a_noite_esconde_as_notificacoes_antes_de_abrir_a_aula(noite_do_curso):
    # P344 (30/11/2026): nas gravações das aulas 16 e 19 do curso 1, a notificação que desceu no alto tampou o vídeo
    # da aula por uns segundos. Antes de cada aula, a noite deixa as notificações sem descer por cima da tela (também
    # depois do curso, pela rodada do robô), e o registro diz quando as escondeu; a aula segue.
    import registro_processos
    _lista_no_mapa(4)
    celular = _curso_da_noite(globais={"heads_up_notifications_enabled": "1"})
    resumo = noite_do_curso(celular, AjudanteNaHora())
    assert resumo.startswith("3 aula(s) gravada(s)")
    assert celular.globais == {"heads_up_notifications_enabled": "0"}
    assert [c for c in celular.comandos if c[:3] == ["settings", "put", "global"]] == [
        ["settings", "put", "global", "heads_up_notifications_enabled", "0"]]
    assert [(linha[2], linha[3]) for linha in registro_processos.sequencia(
        "curso", "tela do celular", "2000-01-01 00:00:00")] == [("notificações escondidas", "por cima da tela")]


def test_a_tela_que_nao_fica_em_pe_para_a_noite_sem_tocar_em_nada(noite_do_curso):
    # O Android que não muda a rotação: deitada, a aula não abriria; a noite para antes de tocar, com o porquê.
    _lista_no_mapa(4)
    teimoso = _curso_da_noite(rotacao={"accelerometer_rotation": "1", "user_rotation": "1"}, gira=False)
    resumo = noite_do_curso(teimoso, AjudanteNaHora())
    assert resumo == ("0 aula(s) gravada(s), 0 guardada(s), 0 pela metade, 0 sem vídeo guardada(s); parou: a tela do "
                      "celular não ficou em pé")
    assert teimoso.toques == [] and not cursos_robo.lista_do_curso(4)[0].get("gravada_em")


class ChromeQueGira:
    """
    O Motorola de mentira com o Chrome na frente (26/11/2026): a rotação da tela pelo uiautomator2, a de cada leitura
    (a última fica), o que o Android diz (o pedido do app no dumpsys window e as duas rotações das configurações), a
    trava em pé (comandos) e o Chrome fechado e aberto de novo (apps). A tela não é a de uma aula.
    """

    def __init__(self, *rotacoes, na_frente=CHROME):
        self.rotacoes, self.na_frente, self.comandos, self.apps = list(rotacoes), na_frente, [], []

    @property
    def info(self):
        return {"displayRotation": self.rotacoes.pop(0) if len(self.rotacoes) > 1 else self.rotacoes[0]}

    def app_current(self):
        return {"package": self.na_frente, "activity": ""}

    def dump_hierarchy(self):
        return '<hierarchy rotation="1"></hierarchy>'

    def shell(self, partes):
        import types
        self.comandos.append(partes)
        saida = ""
        if partes == ["dumpsys", "window", "displays"]:
            saida = "  DisplayRotation\n    mCurrentAppOrientation=SCREEN_ORIENTATION_SENSOR_LANDSCAPE\n"
        elif partes[:3] == ["settings", "get", "system"]:
            saida = "0\n"
        return types.SimpleNamespace(output=saida)

    def app_stop(self, pacote):
        self.apps.append(("fechado", pacote))

    def app_start(self, pacote, wait=False):
        self.apps.append(("aberto", pacote))
        self.na_frente = pacote


def _registro_da_tela():
    """(resultado, detalhe, ok) da última linha da tela do celular no registro; None sem ela."""
    import registro_processos
    if not registro_processos.sequencia("curso", "tela do celular", "2000-01-01 00:00:00"):
        return None
    return consultar("SELECT resultado, detalhe, ok FROM registro_processos WHERE robo = 'curso' "
                     "AND processo = 'tela do celular' ORDER BY id DESC")


PORQUE_DO_CHROME_DEITADO = "o app pede sensor_landscape, rotação automática 0, rotação do usuário 0"


def test_o_chrome_em_pe_fica_como_esta(bm):
    # Em pé, sem a leitura da rotação ou com outro app na frente, nada é mexido nem vai ao registro.
    for celular in (ChromeQueGira(0), ChromeQueGira(1, na_frente="com.shopee.br"), Chrome("<hierarchy/>")):
        assert cursos_robo.chrome_em_pe(celular, lambda s: None) == ""
        assert celular.comandos == [] and getattr(celular, "apps", []) == []
    assert _registro_da_tela() is None


def test_o_chrome_deitado_fica_em_pe_pela_trava_do_android(bm):
    # 26/11/2026: o Chrome deitado com a rotação em pé pelas configurações (P301 2). A trava em pé do Android vem
    # primeiro, e o registro guarda o que o Android disse (o pedido do app e as duas rotações).
    celular = ChromeQueGira(1, 0)
    assert cursos_robo.chrome_em_pe(celular, lambda s: None) == cursos_robo.CHROME_POSTO_EM_PE
    assert cursos_robo.TRAVAR_EM_PE in celular.comandos and celular.apps == []
    assert _registro_da_tela() == ("chrome posto em pé", f"a rotação da tela era 1; {PORQUE_DO_CHROME_DEITADO}", 1)


def test_o_chrome_que_insiste_em_ficar_deitado_e_fechado_e_aberto_de_novo(bm):
    celular = ChromeQueGira(3, 3, 0)
    assert cursos_robo.chrome_em_pe(celular, lambda s: None) == cursos_robo.CHROME_REABERTO
    assert celular.apps == [("fechado", CHROME), ("aberto", CHROME)]
    assert _registro_da_tela() == ("chrome fechado e aberto de novo",
                                   f"a rotação da tela era 3; {PORQUE_DO_CHROME_DEITADO}", 1)


def test_o_chrome_que_continua_deitado_vai_ao_registro_e_aos_casos(bm, monkeypatch):
    casos = []
    monkeypatch.setattr(cursos_robo, "guardar_o_caso",
                        lambda d, motivo, resultado="não abriu", passo="": casos.append((motivo, resultado, passo)))
    celular = ChromeQueGira(1)
    assert cursos_robo.chrome_em_pe(celular, lambda s: None) == cursos_robo.CHROME_DEITADO
    assert _registro_da_tela() == ("chrome continuou deitado", f"a rotação da tela era 1; {PORQUE_DO_CHROME_DEITADO}",
                                   0)
    assert casos == [(f"chrome continuou deitado ({PORQUE_DO_CHROME_DEITADO})", "tela deitada", "pôr o chrome em pé")]


def test_o_chrome_trazido_para_a_frente_vem_em_pe(bm):
    # A rodada do robô deixa a Shopee no Eu: o Chrome vem para a frente e, deitado, fica em pé.
    celular = ChromeQueGira(1, 0, na_frente="com.shopee.br")
    assert cursos_robo.trazer_o_chrome(celular, lambda s: None) == cursos_robo.CHROME_POSTO_EM_PE
    assert celular.apps == [("aberto", CHROME)] and celular.na_frente == CHROME


def test_o_chrome_que_continua_deitado_nao_escreve_o_endereco_nem_procura_a_lista(bm, monkeypatch):
    # Deitado, a página da aula não mostra a lista (26/11/2026): nada é escrito na barra nem tocado, e o porquê volta.
    monkeypatch.setattr(cursos_robo, "guardar_o_caso", lambda *args, **kwargs: None)
    celular = ChromeQueGira(1)
    assert cursos_robo.ir_para_o_endereco(celular, AULAS_DA_LISTA[0][2], lambda s: None) == (
        None, cursos_robo.CHROME_DEITADO)
    _lista_no_mapa(4)
    assert cursos_robo.abrir_pela_lista(celular, 4, 2, lambda s: None, no_curso=True) == (
        False, cursos_robo.CHROME_DEITADO)
    assert not [comando for comando in celular.comandos if comando[:1] == ["input"]]


def test_o_passo_curso_do_explorar_poe_o_chrome_em_pe_antes(bm, monkeypatch):
    # O teste de dia da manhã de 26/11/2026 parou com o Chrome deitado: cada passo curso:... endireita o Chrome antes,
    # e o log diz o que mudou; o curso sozinho (o mapa em números) não mexe no celular.
    monkeypatch.setattr(cursos_robo, "guardar_o_caso", lambda *args, **kwargs: None)
    celular = ChromeQueGira(1, 0)
    assert cursos_robo.curso_no_explorar(celular, "guardar", lambda s: None) == (
        False, "a tela não é a de uma aula do curso (chrome posto em pé)")
    assert cursos_robo.curso_no_explorar(ChromeQueGira(1), "guardar", lambda s: None) == (
        False, cursos_robo.CHROME_DEITADO)
    parado = ChromeQueGira(1)
    cursos_robo.curso_no_explorar(parado, "", lambda s: None)
    assert parado.comandos == []


class CursoComOChromeDeitado(CursoComLista):
    """
    O site da noite com o Chrome deitado na frente (26/11/2026), com a tela em pé pelas configurações (P301 2): o
    Chrome pede a tela deitada, e a trava em pé do Android não o endireita; fechado e aberto de novo, ele volta em pé
    (endireita=False: continua deitado).
    """

    def __init__(self, *args, endireita=True, **opcoes):
        super().__init__(*args, rotacao={"accelerometer_rotation": "0", "user_rotation": "0"}, **opcoes)
        self.deitado, self.endireita, self.fechados = True, endireita, []

    @property
    def info(self):
        return {"displayRotation": 1 if self.deitado and self.na_frente == CHROME else 0}

    def shell(self, partes):
        if partes == ["dumpsys", "window", "displays"]:
            import types
            self.comandos.append(partes)
            return types.SimpleNamespace(output="    mCurrentAppOrientation=SCREEN_ORIENTATION_LANDSCAPE\n")
        return super().shell(partes)

    def dump_hierarchy(self):
        # Deitado, a página não mostra o que a noite procura (a barra, a lista das aulas, o Próximo), como na noite de
        # 26/11/2026.
        if self.deitado and self.na_frente == CHROME:
            return '<hierarchy rotation="1"></hierarchy>'
        return super().dump_hierarchy()

    def app_stop(self, pacote):
        self.fechados.append(pacote)
        if pacote == CHROME:
            self.na_frente, self.deitado = "com.motorola.launcher3", not self.endireita


def test_a_noite_poe_o_chrome_deitado_em_pe_e_grava_as_aulas(noite_do_curso):
    # A noite de 26/11/2026 inteira teve o Chrome deitado, e nenhuma aula abriu: o Chrome deitado é fechado e aberto de
    # novo antes da aula, e a noite segue pelo caminho de sempre.
    _lista_no_mapa(4)
    site = CursoComOChromeDeitado(AULAS_DA_LISTA, MODULOS_DA_LISTA, aberta=3)
    resumo = noite_do_curso(site, AjudanteNaHora())
    assert resumo.startswith("3 aula(s) gravada(s)")
    assert noite_do_curso.gravadas == ["Aula um", "Aula dois", "Aula quatro"] and site.fechados == [CHROME]
    assert _registro_da_tela() == (
        "chrome fechado e aberto de novo",
        "a rotação da tela era 1; o app pede landscape, rotação automática 0, rotação do usuário 0", 1)


def test_o_chrome_que_continua_deitado_para_a_noite_sem_tocar_em_nada(noite_do_curso):
    _lista_no_mapa(4)
    site = CursoComOChromeDeitado(AULAS_DA_LISTA, MODULOS_DA_LISTA, aberta=3, endireita=False)
    resumo = noite_do_curso(site, AjudanteNaHora())
    assert resumo == ("0 aula(s) gravada(s), 0 guardada(s), 0 pela metade, 0 sem vídeo guardada(s); parou: chrome "
                      "continuou deitado")
    assert site.toques == [] and not cursos_robo.lista_do_curso(4)[0].get("gravada_em")
    assert noite_do_curso.casos == [("chrome continuou deitado (o app pede landscape, rotação automática 0, rotação do "
                                     "usuário 0)", "tela deitada")]


def test_a_aula_sem_video_que_nao_fica_guardada_volta_e_a_noite_segue(noite_do_curso):
    # Nenhuma aula é pulada (23/11/2026): o documento que não vem deixa a aula para a noite seguinte, e nesta a noite
    # segue pelo Próximo dela, que volta pela lista (muda e sem o gravador).
    _lista_no_mapa(4)
    site = _curso_da_noite(baixa=False)
    resumo = noite_do_curso(site, AjudanteNaHora())
    assert resumo.startswith("3 aula(s) gravada(s), 3 guardada(s), 0 pela metade, 0 sem vídeo guardada(s)")
    assert noite_do_curso.gravadas == ["Aula um", "Aula dois", "Aula quatro"]
    assert _registro_das_aulas() == [("não guardada", "curso 4, aula 3: o documento não apareceu no celular")]
    assert noite_do_curso.casos == [("o documento não apareceu no celular", "não guardada")]
    assert cursos_robo.proxima_aula() == (4, 3) and site.tocadas == [0, 2] and site.recarregadas == 0


def test_o_robo_que_pede_o_celular_deixa_a_aula_para_a_noite_seguinte(noite_do_curso):
    # O robô da Shopee Vídeo tem a preferência (22/11): a aula fica pela metade, o vídeo dela sai, e ela volta depois,
    # inteira, do início (P295 1).
    _lista_no_mapa(4)
    ajudante = AjudanteNaHora()
    # O resumo da vez diz quem pediu o celular (o robô, o explorar ou o Flow): o checkup mostra de onde vêm as vezes
    # cortadas, em que o celular fica parado até a vez seguinte.
    cursos_robo._anotar(pedido_por="robô")
    resumo = noite_do_curso(_curso_da_noite(), ajudante,
                            fim_da=lambda nome: (True, "o vídeo parou") if nome == "Aula um"
                            else (False, "o robô pediu o celular"))
    assert resumo == ("1 aula(s) gravada(s), 1 guardada(s), 1 pela metade, 0 sem vídeo guardada(s); parou: o robô "
                      "pediu o celular (quem pediu: robô)")
    # O vídeo da aula pela metade sai; na pasta, só pode ficar o da aula inteira, que foi ao ajudante (o nome de cada
    # um é o segundo em que a gravação começou, e as duas daqui podem cair no mesmo segundo ou não).
    assert cursos_robo.proxima_aula() == (4, 2) and len(ajudante.arquivos) == 1
    assert set(os.listdir(cursos_robo.PASTA_DAS_GRAVACOES)) <= set(ajudante.arquivos)
    # O registro diz qual aula ficou pela metade e por quê, só com números (o relatório da manhã, pedido de 23/11).
    assert _registro_das_aulas() == [("pela metade", "curso 4, aula 2: o robô pediu o celular")]


def test_o_robo_que_pede_o_celular_no_caminho_pela_lista_tem_o_celular_logo(noite_do_curso, monkeypatch):
    # A lista do curso de centenas de aulas leva minutos: a cada tela dela, a noite renova o sinal ao robô e para na
    # hora em que ele pede o celular.
    _lista_no_mapa(4)
    sinais = []
    monkeypatch.setattr(cursos_robo, "anotar_o_sinal", lambda agora=None: sinais.append(1))
    monkeypatch.setattr(cursos_robo, "pediram_o_celular", lambda inicio: len(sinais) > 2)
    cursos_robo._anotar(pedido_por="explorar")
    site = _curso_da_noite()
    resumo = noite_do_curso(site, AjudanteNaHora())
    assert resumo.endswith("parou: o robô pediu o celular (quem pediu: explorar)") and noite_do_curso.gravadas == []
    assert site.tocadas == [] and cursos_robo.proxima_aula() == (4, 1)


def test_a_noite_guarda_tambem_a_pagina_de_cada_videoaula(noite_do_curso):
    # Pedidos do Rafael de 23/11 (08:44 e 09:12): tudo o que está nas aulas vai ao Claude, também o texto e os links
    # embaixo de cada videoaula. Gravada a aula inteira, a página dela é guardada à parte, com o celular mudo e sem
    # tocar em nada, e a noite segue para a seguinte pelo Próximo.
    aulas = [aula for aula in AULAS_DA_LISTA if aula is not AULA_DE_DOCUMENTO]
    _lista_no_mapa(4, aulas, [("Comece por aqui", 3)], retomada=2)
    site = _curso_da_noite(aulas, [("Comece por aqui", 3)], retomada=2, texto_na_videoaula=True)
    resumo = noite_do_curso(site, AjudanteNaHora())
    assert resumo.startswith("3 aula(s) gravada(s), 3 guardada(s), 0 pela metade, 0 sem vídeo guardada(s)")
    paginas = sorted(os.listdir(cursos_robo.PASTA_DAS_AULAS))
    assert [nome[-8:] for nome in paginas] == ["c04-a001", "c04-a002", "c04-a003"]
    for nome in paginas:
        with open(os.path.join(cursos_robo.PASTA_DAS_AULAS, nome, "aula.json"), encoding="utf-8") as arquivo:
            info = json.load(arquivo)
        assert (info["tipo"], info["linhas"], info["links"], info["documento"]) == (
            cursos_robo.PAGINA_DA_VIDEOAULA, 2, 1, None)
    # Cada página com um print dela e dois da página do link (a 2ª depois de rolar), todos com o celular mudo.
    assert site.volumes_das_telas == [0] * 9
    assert _registro_das_aulas() == [
        ("página guardada", f"curso 4, aula {numero}: 1 tela(s), 2 linha(s), 1 link(s) (1 aberto(s)), sem documento"
                            ", sem comentário (a aba não apareceu)")
        for numero in (1, 2, 3)]
    assert site.links_abertos == ["https://docs.exemplo.com/planilha-de-apoio"] * 3 and site.toques_fora == []


def _curso_que_repete(monkeypatch):
    """O curso 8, de três videoaulas, com a 1ª e a 3ª iguais às do curso 4, que o Claude já viu; a 2ª é nova."""
    monkeypatch.setattr(cursos_robo, "ORDEM_DOS_CURSOS", (4, 8))
    aulas, modulos = [aula for aula in AULAS_DA_LISTA if aula is not AULA_DE_DOCUMENTO], [("Comece por aqui", 3)]
    _lista_no_mapa(4, aulas, modulos, retomada=2)
    cursos_robo.conferir_as_aulas(4, (1, 3))
    _lista_no_mapa(8, aulas, modulos, retomada=2)
    cursos_robo.conferir_as_aulas(4, (2,))
    cursos_robo._mudar_o_curso(4, lambda curso: cursos_robo._a_aula(curso, 2, lambda aula: aula.update(segundos=599)))
    return _curso_da_noite(aulas, modulos, retomada=2, texto_na_videoaula=True)


def test_o_video_ja_visto_noutro_curso_nao_e_gravado_de_novo_e_a_pagina_dele_e_guardada(noite_do_curso, monkeypatch):
    site = _curso_que_repete(monkeypatch)
    resumo = noite_do_curso(site, AjudanteNaHora())
    assert resumo.startswith("1 aula(s) gravada(s), 1 guardada(s), 0 pela metade, 2 sem vídeo guardada(s), 2 dela(s) com "
                             "o vídeo já visto noutro curso; parou: ")
    assert noite_do_curso.gravadas == ["Aula dois"]
    # A página das três vai ao Claude, com o texto e os links, e o que ficou na lista diz de que aula é o vídeo.
    assert [nome[-8:] for nome in sorted(os.listdir(cursos_robo.PASTA_DAS_AULAS))] == ["c08-a001", "c08-a002", "c08-a003"]
    assert [aula.get(cursos_robo.REPETIDA) for aula in cursos_robo.lista_do_curso(8)] == ["4:1", None, "4:3"]
    assert [(linha[0], linha[1].split(";")[0]) for linha in _registro_das_aulas() if linha[0] == cursos_robo.SO_A_PAGINA] == [
        (cursos_robo.SO_A_PAGINA, "curso 8, aula 1: o vídeo é o da aula 1 do curso 4"),
        (cursos_robo.SO_A_PAGINA, "curso 8, aula 3: o vídeo é o da aula 3 do curso 4")]
    assert site.toques_fora == [] and site.volumes_das_telas == [0] * 9


def test_o_robo_que_pede_o_celular_na_pagina_da_repetida_a_deixa_na_fila(noite_do_curso, monkeypatch):
    site, pedidos = _curso_que_repete(monkeypatch), []
    guardar = cursos_robo.guardar_a_aula_sem_video

    def cortada(d, posicao, numero, pausa, vigiar=None, tipo=None):
        pedidos.append(numero)
        return guardar(d, posicao, numero, pausa, vigiar, tipo=tipo)
    monkeypatch.setattr(cursos_robo, "guardar_a_aula_sem_video", cortada)
    monkeypatch.setattr(cursos_robo, "pediram_o_celular", lambda inicio: bool(pedidos))
    resumo = noite_do_curso(site, AjudanteNaHora())
    assert resumo.startswith("0 aula(s) gravada(s)") and "parou: o robô pediu o celular" in resumo
    assert cursos_robo.proxima_aula() == (8, 1) and os.listdir(cursos_robo.PASTA_DAS_AULAS) == []


def test_o_robo_que_pede_o_celular_na_pagina_da_videoaula_para_a_noite_com_a_aula_gravada(noite_do_curso, monkeypatch):
    # Pedido o celular enquanto a página é lida, a noite para, e a aula gravada inteira vale (a página pela metade sai).
    _lista_no_mapa(4)
    ajudante, gravou = AjudanteNaHora(), []
    monkeypatch.setattr(cursos_robo, "pediram_o_celular", lambda inicio: bool(gravou))

    def fim_da(nome):
        gravou.append(nome)
        return True, "o vídeo parou"
    resumo = noite_do_curso(_curso_da_noite(texto_na_videoaula=True), ajudante, fim_da=fim_da)
    # Sem o nome de quem pediu guardado, o resumo diz "?".
    assert resumo == ("1 aula(s) gravada(s), 1 guardada(s), 0 pela metade, 0 sem vídeo guardada(s); parou: o robô "
                      "pediu o celular (quem pediu: ?)")
    assert ajudante.lidas == [(4, 1, "o vídeo parou")] and cursos_robo.proxima_aula() == (4, 2)
    assert os.listdir(cursos_robo.PASTA_DAS_AULAS) == []


@pytest.mark.parametrize("autoplay, fim", [(False, "o vídeo parou"), (True, "outro vídeo começou")])
def test_o_site_que_passa_sozinho_para_a_seguinte_nao_faz_a_noite_pular_uma_aula(noite_do_curso, autoplay, fim):
    # Na noite de 24/11/2026, o site passou sozinho para a aula seguinte no fim de quase todas as videoaulas. A página
    # da aula gravada volta pela lista (muda e pausada) e é guardada; a seguinte vem pelo Próximo dela, cada aula com o
    # número dela, e nenhuma fica de fora.
    _lista_no_mapa(4)
    site = _curso_da_noite(texto_na_videoaula=True, autoplay=autoplay, passa_no_fim=True)
    resumo = noite_do_curso(site, AjudanteNaHora(), fim_da=lambda nome: (True, fim))
    # Só o curso 4 tem a lista: a noite para no 5, o da vez, sem passar ao seguinte.
    assert resumo == ("3 aula(s) gravada(s), 3 guardada(s), 0 pela metade, 1 sem vídeo guardada(s); parou: o curso 5 "
                      "sem a lista das aulas")
    assert noite_do_curso.gravadas == ["Aula um", "Aula dois", "Aula quatro"]
    linhas = _registro_das_aulas()
    assert [linha[0] for linha in linhas] == ["página guardada", "página guardada", "guardada sem vídeo",
                                              "página guardada"]
    assert [linha[1].split(":")[0] for linha in linhas] == [f"curso 4, aula {numero}" for numero in (1, 2, 3, 4)]
    # A 1ª e a 2ª voltam pela lista para guardar a página (a 4ª, a última, fica na tela); a página nunca recarrega.
    assert site.tocadas == [0, 0, 1] and site.recarregadas == 0


def test_a_pagina_que_nao_volta_pela_lista_nao_e_guardada_e_a_aula_gravada_vale(bm, monkeypatch, tmp_path):
    # A página de outra aula não é guardada como a da videoaula: sem voltar à aula gravada, o registro diz o porquê.
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    _lista_no_mapa(4)
    site = _curso_da_noite(retomada=2, texto_na_videoaula=True)
    monkeypatch.setattr(cursos_robo, "_tocar_na_lista", lambda d, lista, numero, pausa, vigiar: (
        False, cursos_robo.SEM_A_AULA_NA_LISTA))
    assert cursos_robo._guardar_a_pagina_da_videoaula(site, 4, 2, lambda s: None, lambda: "") == ("", None)
    assert not os.path.exists(tmp_path / "aulas")
    assert _registro_das_aulas() == [
        ("página não guardada", f"curso 4, aula 2: {cursos_robo.SAIU_DA_AULA} (a aula não apareceu na lista)")]
    # Na aula certa, a mesma página é guardada; a videoaula sem nada embaixo do vídeo não vai ao registro.
    site._abrir(1)
    assert cursos_robo._guardar_a_pagina_da_videoaula(site, 4, 2, lambda s: None, lambda: "") == ("", (4, 2))
    (pasta,) = os.listdir(tmp_path / "aulas")
    assert pasta.endswith("-c04-a002")
    site.texto_na_videoaula = False
    assert cursos_robo._guardar_a_pagina_da_videoaula(site, 4, 2, lambda s: None, lambda: "") == ("", (4, 2))
    assert len(_registro_das_aulas()) == 2


def test_a_gravacao_preta_para_a_noite_e_a_aula_volta_a_ficar_por_gravar(noite_do_curso):
    # P288 3: preta ou muda, o player não deixa gravar, e a gravação para.
    _lista_no_mapa(4)
    resumo = noite_do_curso(_curso_da_noite(), AjudanteNaHora(problema_na=1))
    assert resumo.endswith("parou: a imagem saiu preta") and noite_do_curso.gravadas == ["Aula um"]
    assert cursos_robo.proxima_aula() == (4, 1)


def test_o_video_que_nao_toca_do_inicio_ao_fim_volta_numa_noite_seguinte(noite_do_curso):
    # Pedido do Rafael de 24/11/2026: nunca achar que viu a aula sem tê-la visto. O vídeo que começou adiantado (o site
    # lembra onde a pessoa parou, nas aulas que o Rafael viu à mão) não é falha do caminho: a noite segue, e a aula
    # volta numa noite seguinte. O que parou antes do fim da duração da lista conta como falha.
    _lista_no_mapa(4)

    def fim_da(nome):
        if nome == "Aula um":
            return False, f"{cursos_robo.NAO_DO_INICIO} (em 200 s de 300 s)"
        if nome == "Aula dois":
            return False, f"{cursos_robo.NAO_DO_INICIO} (em 90 s de 600 s)"
        return False, f"{cursos_robo.ANTES_DO_FIM} (em 60 s de 120 s)"
    resumo = noite_do_curso(_curso_da_noite(), AjudanteNaHora(), fim_da=fim_da)
    assert resumo.startswith("0 aula(s) gravada(s), 0 guardada(s), 3 pela metade, 1 sem vídeo guardada(s)")
    assert [linha for linha in _registro_das_aulas() if linha[0] == "pela metade"] == [
        ("pela metade", "curso 4, aula 1: o vídeo não começou do início (em 200 s de 300 s)"),
        ("pela metade", "curso 4, aula 2: o vídeo não começou do início (em 90 s de 600 s)"),
        ("pela metade", "curso 4, aula 4: o vídeo parou antes do fim (em 60 s de 120 s)")]
    assert cursos_robo.proxima_aula() == (4, 1) and os.listdir(cursos_robo.PASTA_DAS_GRAVACOES) == []


def test_a_pagina_de_outra_aula_com_o_video_tocando_nao_e_gravada_como_a_da_vez(noite_do_curso, monkeypatch):
    # A página que, com o vídeo já tocando, não é a da aula da vez (o Próximo dela não mostra a seguinte da lista) não
    # vira a gravação dessa aula: ela fica para a noite seguinte, e 2 seguidas param a noite.
    _lista_no_mapa(4)
    monkeypatch.setattr(cursos_robo, "na_aula", lambda d, posicao, numero, pausa: numero != 1 or d.aberta != 0)
    resumo = noite_do_curso(_curso_da_noite(), AjudanteNaHora())
    assert noite_do_curso.gravadas[:1] != ["Aula um"]
    assert ("pela metade", "curso 4, aula 1: a página não é a da aula da vez") in _registro_das_aulas()
    assert cursos_robo.proxima_aula() == (4, 1) and "parou" in resumo


def test_nenhuma_noite_gira_sem_fim(noite_do_curso, monkeypatch):
    _lista_no_mapa(4)
    monkeypatch.setattr(cursos_robo, "VOLTAS_DA_NOITE", 0)
    assert noite_do_curso(_curso_da_noite(), AjudanteNaHora()).endswith("parou: a noite passou de 0 voltas")


def test_a_pagina_que_ainda_carrega_nao_passa_por_a_ultima_aula():
    # O Próximo pode demorar a aparecer na página da aula: sem a conferência, a noite tomaria a aula pela última.
    carregando = SiteDoCurso(AULAS_DO_SITE, no_alto=True)
    carregando.sem_o_proximo = 2
    assert cursos_robo.passar_para_a_seguinte(carregando, **SEM_ESPERA) == ("com vídeo", "", "Aula dois")
    # Fora da página da aula (sem as abas), a falta do Próximo não é o fim do curso.
    fora = SiteDoCurso(AULAS_DO_SITE)
    fora.pagina = "documento"
    assert cursos_robo.passar_para_a_seguinte(fora, **SEM_ESPERA) == (None, "a página da aula não está na tela", "")


def test_a_ultima_aula_conferida_com_a_pagina_rolada_na_lista(bm):
    # A última aula do curso não tem o Próximo: tocada lá embaixo da lista, com as abas fora da tela, a página dela é
    # reconhecida pela lista à vista; sem página de aula nenhuma, não.
    _lista_no_mapa(4)
    site = _curso_da_noite(retomada=0)
    assert cursos_robo.abrir_pela_lista(site, 4, 4, **SEM_ESPERA) == (True, "")
    assert site.aberta == 3 and site.rolagem and cursos_robo.na_aula(site, 4, 4, lambda s: None)
    assert not cursos_robo._mostra_a_seguinte('<hierarchy rotation="0"></hierarchy>', "")


def test_a_pagina_sobe_ate_o_player_inteiro_sem_recarregar(bm):
    # A aula aberta pela lista fica com a página lá embaixo: ela sobe meia tela por vez até o player inteiro à vista
    # (o play do meio dele a meia altura do player do alto da página) e nunca é arrastada para baixo no alto.
    _lista_no_mapa(4)
    site = _curso_da_noite(retomada=0)
    assert cursos_robo.abrir_pela_lista(site, 4, 2, **SEM_ESPERA) == (True, "")
    assert site.rolagem > 0 and not cursos_robo.botao_do_play(site.dump_hierarchy())
    aula = cursos_robo.lista_do_curso(4)[1]
    assert cursos_robo.subir_ate_o_alto(site, aula, lambda s: None)
    assert site.rolagem == 0 and site.recarregadas == 0 and cursos_robo.botao_do_play(site.dump_hierarchy())
    # Já no alto, nada é arrastado.
    rolagens = len(site.rolagens)
    assert cursos_robo.subir_ate_o_alto(site, aula, lambda s: None) and len(site.rolagens) == rolagens
    # O play cortado no alto da tela ainda não é o alto; o player tocando (sem o play) para a subida ali.
    cortado = ('<hierarchy rotation="0"><node class="android.webkit.WebView" bounds="[0,267][1080,2394]">'
               '<node class="android.widget.ToggleButton" clickable="true" text="" content-desc="Tocar vídeo" '
               'bounds="[475,300][603,428]" /></node></hierarchy>')
    assert not cursos_robo.alto_da_aula(cortado, "Aula dois")
    tocando = cortado.replace('class="android.widget.ToggleButton" clickable="true" text="" content-desc="Tocar '
                              'vídeo"', 'class="android.widget.SeekBar" resource-id="plyr-seek-1" clickable="true" '
                              'text="" content-desc=""')
    assert cursos_robo.alto_da_aula(tocando, "Aula dois")
    # Na aula sem vídeo, o nome dela no alto basta; na videoaula, não.
    titulo = ('<hierarchy rotation="0"><node class="android.webkit.WebView" bounds="[0,267][1080,2394]">'
              '<node class="android.widget.TextView" text="Dia 01" bounds="[42,500][1000,560]" /></node></hierarchy>')
    assert cursos_robo.alto_da_aula(titulo, "Dia 01", com_video=False)
    assert not cursos_robo.alto_da_aula(titulo, "Dia 01", com_video=True)


class TelasEmSequencia:
    """O celular de mentira que mostra as telas em sequência (a última fica) e anota os arrastos."""

    def __init__(self, telas):
        self.telas, self.rolagens = list(telas), []

    def dump_hierarchy(self):
        return self.telas.pop(0) if len(self.telas) > 1 else self.telas[0]

    def swipe(self, *arrasto):
        self.rolagens.append(arrasto[:4])

    def press(self, tecla):
        pass

    def shell(self, partes):
        import types
        return types.SimpleNamespace(output="", exit_code=0)


def _pagina(*nos, andamento=False):
    """A tela do Chrome com a página (os nós dela) e, com andamento, a barra de andamento no alto."""
    barra = ('<node class="android.widget.ProgressBar" resource-id="com.android.chrome:id/toolbar_progress_bar" '
             'bounds="[0,268][1080,273]" />') if andamento else ""
    return ('<hierarchy rotation="0">' + barra + '<node class="android.webkit.WebView" bounds="[0,267][1080,2394]">'
            + "".join(nos) + "</node></hierarchy>")


LUGAR_DO_PLAYER = ('<node class="android.view.View" resource-id="video-player-container" '
                   'bounds="[0,487][1080,1096]" />')
PLAY_DO_MEIO = ('<node class="android.widget.ToggleButton" clickable="true" text="" content-desc="Tocar vídeo" '
                'bounds="[475,729][603,857]" />')
ABA_MODULOS = ('<node class="android.view.View" resource-id="radix-_r_m_-trigger-modules" clickable="true" '
               'text="Módulos" bounds="[60,1466][336,1658]" />')


def test_a_pagina_recarregada_no_alto_com_o_lugar_do_player_nao_e_arrastada():
    # Noite de 25/11/2026: tocada na lista, a 1ª aula do curso (já aberta pelo endereço) recarregou a página, que voltou
    # sozinha ao alto com o lugar do player antes do play; a subida arrastava a página no alto, o Chrome a recarregava
    # de novo, e a aula não abriu (o alto da aula não apareceu). Na videoaula, o lugar do player inteiro já é o alto, e,
    # com a página vindo (a barra de andamento ou a guia sem nada), a subida espera, sem arrastar.
    aula = {"nome": "Aula um", "segundos": 300}
    assert cursos_robo.alto_da_aula(_pagina(LUGAR_DO_PLAYER, ABA_MODULOS), "Aula um")
    assert not cursos_robo.alto_da_aula(_pagina(LUGAR_DO_PLAYER, ABA_MODULOS), "Aula um", com_video=False)
    cortado = LUGAR_DO_PLAYER.replace("[0,487][1080,1096]", "[0,120][1080,729]")
    assert not cursos_robo.alto_da_aula(_pagina(cortado, ABA_MODULOS), "Aula um")
    pequeno = LUGAR_DO_PLAYER.replace("[0,487][1080,1096]", "[0,487][1080,700]")
    assert not cursos_robo.alto_da_aula(_pagina(pequeno, ABA_MODULOS), "Aula um")
    vindo = TelasEmSequencia([_pagina(andamento=True), _pagina(ABA_MODULOS, andamento=True),
                              _pagina(PLAY_DO_MEIO, LUGAR_DO_PLAYER, ABA_MODULOS)])
    assert cursos_robo.subir_ate_o_alto(vindo, aula, lambda s: None) and vindo.rolagens == []
    # Na videoaula, o play que ainda não chegou ao lugar do player é esperado, e a página nunca passa por uma aula sem
    # vídeo.
    sem_play = TelasEmSequencia([_pagina(LUGAR_DO_PLAYER, ABA_MODULOS)])
    assert cursos_robo._tipo_no_alto(sem_play, lambda s: None, com_video=True) == (
        None, "a página não mostrou o player; sem vídeo no Chrome")
    assert cursos_robo._tipo_no_alto(sem_play, lambda s: None) == (cursos_robo.SEM_VIDEO, "")
    chega = TelasEmSequencia([_pagina(LUGAR_DO_PLAYER, ABA_MODULOS)] * 8
                             + [_pagina(PLAY_DO_MEIO, LUGAR_DO_PLAYER, ABA_MODULOS)])
    assert cursos_robo._tipo_no_alto(chega, lambda s: None, com_video=True) == (cursos_robo.COM_VIDEO, "")


def test_a_1a_aula_que_recarrega_ao_ser_tocada_na_lista_e_gravada(noite_do_curso):
    # A noite de 25/11/2026 com a página que recarrega do alto ao toque na 1ª aula da lista: ela é gravada, e nenhum
    # arrasto no alto recarrega a página de novo.
    _lista_no_mapa(4)
    site = _curso_da_noite(recarga_no_toque=4)
    resumo = noite_do_curso(site, AjudanteNaHora())
    assert resumo.startswith("3 aula(s) gravada(s), 3 guardada(s), 0 pela metade, 1 sem vídeo guardada(s)")
    assert noite_do_curso.gravadas == ["Aula um", "Aula dois", "Aula quatro"]
    assert site.tocadas == [0] and site.recarregadas == 0


def test_o_player_inteiro_na_tela_pelo_play_do_meio_ou_pelo_lugar_dele():
    assert cursos_robo.player_inteiro_na_tela(_pagina(PLAY_DO_MEIO, LUGAR_DO_PLAYER, ABA_MODULOS))
    # O vídeo tocando, sem o play: o lugar do player inteiro basta.
    assert cursos_robo.player_inteiro_na_tela(_pagina(LUGAR_DO_PLAYER, ABA_MODULOS))
    # Um pedaço do player no alto da tela (o play da barra dele à vista) não é o player inteiro, nem as abas sozinhas.
    cortado = LUGAR_DO_PLAYER.replace("[0,487][1080,1096]", "[0,267][1080,400]")
    play_da_barra = PLAY_DO_MEIO.replace("[475,729][603,857]", "[191,300][280,387]")
    assert not cursos_robo.player_inteiro_na_tela(_pagina(cortado, play_da_barra, ABA_MODULOS))
    assert not cursos_robo.player_inteiro_na_tela(_pagina(ABA_MODULOS))


def _vendo_o_player(monkeypatch):
    """Anota, a cada play da gravação, a aula e se o player dela estava inteiro na tela."""
    vistas, tocar = [], cursos_robo.tocar_pelo_play

    def tocar_vendo(d, pausa=None):
        vistas.append((d.aulas[d.aberta][0], cursos_robo.player_inteiro_na_tela(d.dump_hierarchy())))
        return tocar(d, pausa)
    monkeypatch.setattr(cursos_robo, "tocar_pelo_play", tocar_vendo)
    return vistas


def test_a_videoaula_aberta_com_a_pagina_descida_nunca_vira_aula_sem_video(noite_do_curso, monkeypatch):
    # A noite de 26/11/2026: o Próximo abriu as aulas 13 e 14 do curso 4 com a página descida até a descrição delas
    # (que tem um link) e as abas, sem o player na tela, e a noite as guardou como aulas sem vídeo. A videoaula (a da
    # lista com a duração) nunca vira aula sem vídeo: a página sobe até o player inteiro, sem recarregar, e é gravada.
    _lista_no_mapa(4)
    vistas = _vendo_o_player(monkeypatch)
    site = _curso_da_noite(abre_descida={1})
    resumo = noite_do_curso(site, AjudanteNaHora())
    assert resumo.startswith("3 aula(s) gravada(s), 3 guardada(s), 0 pela metade, 1 sem vídeo guardada(s)")
    assert noite_do_curso.gravadas == ["Aula um", "Aula dois", "Aula quatro"]
    assert vistas == [("Aula um", True), ("Aula dois", True), ("Aula quatro", True)] and site.recarregadas == 0


def test_a_videoaula_que_comeca_sozinha_com_a_pagina_descida_e_gravada_com_o_player_inteiro(noite_do_curso,
                                                                                            monkeypatch):
    # A aula 17 do curso 4, na mesma noite: o vídeo começou sozinho com a página descida e foi gravado com o player
    # fora da tela (o som inteiro, a imagem não). Ele pausa enquanto a página sobe, e o play o retoma já à vista.
    _lista_no_mapa(4)
    vistas = _vendo_o_player(monkeypatch)
    site = _curso_da_noite(abre_descida={1, 3}, autoplay=True)
    resumo = noite_do_curso(site, AjudanteNaHora())
    assert resumo.startswith("3 aula(s) gravada(s), 3 guardada(s), 0 pela metade, 1 sem vídeo guardada(s)")
    assert vistas == [("Aula um", True), ("Aula dois", True), ("Aula quatro", True)] and site.recarregadas == 0


def test_a_videoaula_com_o_player_preto_nunca_vira_aula_sem_video(noite_do_curso):
    # As aulas 246 e 247 do curso 2, gravadas em 03/12/2026: o Próximo abriu a videoaula no alto com o player ainda
    # preto (só o lugar dele, sem o player nem o play), e a noite a guardou como aula sem vídeo. A videoaula (a da lista
    # com a duração) espera o play, e é gravada quando ele chega.
    _lista_no_mapa(4)
    site = _curso_da_noite(player_preto={1: 6})
    resumo = noite_do_curso(site, AjudanteNaHora())
    assert resumo.startswith("3 aula(s) gravada(s), 3 guardada(s), 0 pela metade, 1 sem vídeo guardada(s)")
    assert noite_do_curso.gravadas == ["Aula um", "Aula dois", "Aula quatro"]
    assert not cursos_robo.lista_do_curso(4)[1].get("sem_video")


def test_a_videoaula_sem_o_player_fica_para_a_noite_seguinte_e_a_noite_segue(noite_do_curso):
    # Com o player que nunca chega, ela não vira aula sem vídeo nem para a vez: fica para a noite seguinte, sem marca
    # no mapa, e a noite segue pelo Próximo dela.
    _lista_no_mapa(4)
    site = _curso_da_noite(player_preto={1: 10 ** 6})
    resumo = noite_do_curso(site, AjudanteNaHora())
    assert resumo.startswith("2 aula(s) gravada(s), 2 guardada(s), 0 pela metade, 1 sem vídeo guardada(s)")
    assert noite_do_curso.gravadas == ["Aula um", "Aula quatro"]
    assert not {"gravada_em", "sem_video"} & set(cursos_robo.lista_do_curso(4)[1])
    assert any(resultado == "não abriu" and cursos_robo.SEM_O_PLAYER in detalhe
               for resultado, detalhe in _registro_das_aulas())


def test_a_aula_que_a_lista_nao_mostra_fica_para_depois_e_a_noite_segue(noite_do_curso, monkeypatch):
    # A aula 21 do curso 7 (10/12/2026): a lista não mostrava a aula de antes dela, e cada vez parava ali, sem gravar
    # as seguintes. Ela fica para a vez seguinte, sem marca no mapa, e a noite segue para as outras.
    _lista_no_mapa(4)
    de_antes = cursos_robo._aula_de_antes_na_tela

    def sem_a_2_na_lista(d, posicao, numero, *args, **opcoes):
        if numero == 2:
            return None, cursos_robo.SEM_A_AULA_NA_LISTA
        return de_antes(d, posicao, numero, *args, **opcoes)

    monkeypatch.setattr(cursos_robo, "_aula_de_antes_na_tela", sem_a_2_na_lista)
    resumo = noite_do_curso(_curso_da_noite(), AjudanteNaHora())
    assert resumo.startswith("2 aula(s) gravada(s), 2 guardada(s), 0 pela metade, 1 sem vídeo guardada(s)")
    assert noite_do_curso.gravadas == ["Aula um", "Aula quatro"]
    assert not {"gravada_em", "sem_video"} & set(cursos_robo.lista_do_curso(4)[1])
    assert ("não abriu", f"curso 4, aula 2: a aula não abriu ({cursos_robo.SEM_A_AULA_NA_LISTA})") in (
        _registro_das_aulas())


def test_uma_serie_de_videoaulas_sem_o_player_para_a_vez():
    # O site sem os vídeos: a página abre e o player nunca chega, aula após aula. A vez para depois de algumas.
    assert cursos_robo.sem_o_player(False, f"a aula não abriu ({cursos_robo.SEM_O_PLAYER}; sem vídeo no Chrome)")
    assert not cursos_robo.sem_o_player(True, cursos_robo.SEM_O_PLAYER)
    assert not cursos_robo.sem_o_player(False, "a aula não abriu (o Próximo não abriu a aula seguinte)")
    assert cursos_robo.SEM_O_PLAYER_SEGUIDAS > cursos_robo.FALHAS_SEGUIDAS


def _aula_guardada(numero):
    """O aula.json da aula `numero` do curso 4 guardada na pasta das aulas."""
    for nome in sorted(os.listdir(cursos_robo.PASTA_DAS_AULAS)):
        if nome.endswith(f"-c04-a{numero:03d}"):
            with open(os.path.join(cursos_robo.PASTA_DAS_AULAS, nome, "aula.json"), encoding="utf-8") as arquivo:
                return json.load(arquivo)
    return None


def test_a_aula_sem_video_aberta_com_a_pagina_descida_e_lida_do_alto(noite_do_curso, monkeypatch):
    # Aula 118 do curso 2, gravada em 02/12/2026: a aula sem vídeo aberta pelo Próximo veio com a página descida (o
    # site guarda a rolagem da aula de antes), e o link do alto dela ficou de fora da leitura. A leitura sobe antes até
    # o andamento do curso, a primeira coisa da página, sem recarregar.
    _lista_no_mapa(4)
    site = _curso_da_noite(abre_descida={2})
    resumo = noite_do_curso(site, AjudanteNaHora())
    assert resumo.startswith("3 aula(s) gravada(s), 3 guardada(s), 0 pela metade, 1 sem vídeo guardada(s)")
    assert site.recarregadas == 0 and (540, 900, 540, 1400) in site.rolagens
    assert _aula_guardada(3)["alto_da_pagina"] is True
    # A página da videoaula não sobe pelo andamento (ela já vem do player).
    assert "alto_da_pagina" not in (_aula_guardada(1) or {})


def test_a_aula_sem_video_ja_no_alto_nao_e_arrastada():
    # Com o andamento à vista, a página já está no alto: o arrasto para baixo seria o "puxar para atualizar".
    no_alto = TelasEmSequencia([_pagina(ANDAMENTO_NO_ALTO.format(total=4), ABA_MODULOS)])
    assert cursos_robo.subir_ao_andamento(no_alto, lambda s: None) == (True, "") and no_alto.rolagens == []
    # Com a página vindo, a subida espera, sem arrastar.
    vindo = TelasEmSequencia([_pagina(andamento=True), _pagina(ANDAMENTO_NO_ALTO.format(total=4), ABA_MODULOS)])
    assert cursos_robo.subir_ao_andamento(vindo, lambda s: None) == (True, "") and vindo.rolagens == []


def test_a_subida_comeca_fora_da_caixa_que_rola_por_dentro():
    # A aula 118 do curso 2: a caixa da descrição, no alto da tela, rola por dentro; o dedo que começasse nela rolaria
    # a caixa, não a página. A subida começa logo abaixo dela, longe do Próximo.
    proximo = ('<node class="android.widget.Button" resource-id="" clickable="true" content-desc="" '
               'text="Próximo: Rotina do grupo Próxima aula:" bounds="[0,2030][1080,2394]" />')
    caixa = ('<node class="android.view.View" resource-id="" scrollable="true" clickable="false" text="" '
             'content-desc="" bounds="[42,267][1039,985]"><node class="android.widget.TextView" resource-id="" '
             'text="Aqui acima está a ferramenta" content-desc="" bounds="[70,267][1000,330]" /></node>')
    barra = ('<node class="android.widget.EditText" resource-id="com.android.chrome:id/url_bar" clickable="true" '
             'text="escola.exemplo.pro/m/lessons/x" content-desc="" bounds="[211,120][691,267]" />')
    descida = _pagina(caixa, ABA_MODULOS, proximo).replace('<hierarchy rotation="0">', '<hierarchy rotation="0">'
                                                            + barra)
    site = TelasEmSequencia([descida, _pagina(ANDAMENTO_NO_ALTO.format(total=4), caixa, ABA_MODULOS, proximo)])
    assert cursos_robo.subir_ao_andamento(site, lambda s: None) == (True, "")
    assert site.rolagens == [(540, 985 + cursos_robo.MARGEM_DA_CAIXA, 540,
                              985 + cursos_robo.MARGEM_DA_CAIXA + cursos_robo.SUBIDA_DA_AULA_SEM_VIDEO)]


def test_a_aula_lida_sem_o_andamento_fica_anotada_e_a_subida_tem_fim():
    # Sem o andamento em nenhuma subida (e a mesma aula no Próximo), a página sobe só VEZES_DA_SUBIDA vezes, e a aula,
    # lida dali, fica anotada no registro como lida sem o alto da página.
    proximo = ('<node class="android.widget.Button" resource-id="" clickable="true" content-desc="" '
               'text="Próximo: Aula seguinte Próxima aula:" bounds="[0,2175][1080,2394]" />')
    parada = TelasEmSequencia([_pagina(ABA_MODULOS, proximo)])
    assert cursos_robo.subir_ao_andamento(parada, lambda s: None) == (False, "")
    assert len(parada.rolagens) == cursos_robo.VEZES_DA_SUBIDA
    info = {"telas": 1, "linhas": 2, "links": 0, "alto_da_pagina": False}
    assert cursos_robo.descrever_a_aula_guardada(info).endswith(", sem o alto da página")
    assert "alto" not in cursos_robo.descrever_a_aula_guardada({**info, "alto_da_pagina": True})


def test_a_aula_sem_video_que_recarrega_na_subida_nao_e_guardada(monkeypatch, tmp_path):
    # Sem o andamento reconhecido no alto, o arrasto recarregaria o endereço da barra, que volta à aula em que o site
    # parou: com o Próximo mostrando outra aula, a página já não é a da aula, e ela não é guardada (volta depois).
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))

    class SemAndamento(CursoComLista):
        def dump_hierarchy(self):
            return re.sub(r'<node [^>]*concluído[^>]*/>', "", super().dump_hierarchy())

    site = SemAndamento(AULAS_DA_LISTA, MODULOS_DA_LISTA, aberta=1)
    assert cursos_robo.passar_para_a_seguinte(site, **SEM_ESPERA)[0] == cursos_robo.SEM_VIDEO
    assert cursos_robo.guardar_a_aula_sem_video(site, 4, 3, **SEM_ESPERA) == (
        None, {"problema": cursos_robo.OUTRA_PAGINA})
    assert site.recarregadas == 1 and os.listdir(cursos_robo.PASTA_DAS_AULAS) == []


@pytest.fixture
def teste_de_dia(bm, monkeypatch, tmp_path):
    """
    O passo curso:gravar:N[:K] de dia, com a gravação de mentira na ordem da de verdade: fim(site) diz como a aula
    acabou (com o arquivo gravado). Anota o máximo, a madrugada e a duração de cada gravação e o que foi lido de cada
    uma.
    """
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_GRAVACOES", str(tmp_path / "brutas"))
    monkeypatch.setattr(cursos_robo, "_madrugada_agora", lambda: False)
    gravacoes, lidas, casos = [], [], []
    monkeypatch.setattr(cursos_robo, "guardar_o_caso",
                        lambda d, motivo, resultado="", passo="": casos.append((motivo, resultado)), raising=False)

    def rodar(site, passo="gravar:4", fim=lambda site: (True, "o vídeo parou")):
        def gravar(d, alvo, destino, ir_para_a_aula, tocar, pausa=None, madrugada=None, maximo=None, duracao=None,
                   na_aula_certa=None, **_):
            gravacoes.append((maximo, madrugada(), duracao))
            d.gravando = True
            try:
                cursos_robo.subir_o_volume(d)
                tipo, porque = ir_para_a_aula(d)
                if not tipo:
                    return False, False, f"a aula não abriu ({porque})"
                if tipo == cursos_robo.SEM_VIDEO:
                    return True, False, tipo
                assert tocar(d) and na_aula_certa(d)
                with open(destino, "wb") as arquivo:
                    arquivo.write(b"aula")
                return (True,) + tuple(fim(d))
            finally:
                cursos_robo.pausar_o_que_toca(d, pausa)
                cursos_robo.devolver_o_volume(d, pausa)
                d.gravando = False

        def guardar(arquivo, curso, aula, como_acabou, agora=None):
            lidas.append((os.path.exists(arquivo), curso, aula, como_acabou))
            os.remove(arquivo)
            return "pasta", {"segundos": 95, "som": -21.4, "palavras": 230, "folhas": 2, "fotos": 5, "recortada": True,
                             "problema": ""}

        monkeypatch.setattr(cursos_robo, "gravar_a_aula", gravar, raising=False)
        monkeypatch.setattr(cursos_robo, "guardar_a_aula", guardar, raising=False)
        # O explorar deixa o celular mudo antes dos passos que tocam uma aula, e o volume volta no fim dele.
        assert cursos_robo.toca_aula("curso", passo) and cursos_robo.calar_o_celular(site)[0] == 0
        return cursos_robo.curso_no_explorar(site, passo, **SEM_ESPERA)
    rodar.gravacoes, rodar.lidas, rodar.casos, rodar.brutas = gravacoes, lidas, casos, tmp_path / "brutas"
    return rodar


def test_o_teste_de_dia_grava_uma_aula_da_lista_como_a_noite(teste_de_dia):
    # O teste de dia da gravação da noite: a 1ª aula do curso pela lista, com o curso aberto antes, mudo e sem o
    # gravador; a 2ª pelo Próximo da 1ª, que vem antes pela lista. A gravação tem no máximo 10 min, leva a duração da
    # lista e é lida como a aula 0 do curso 0; depois, o celular fica mudo até o explorar devolver o volume.
    _lista_no_mapa(4)
    site = _curso_da_noite(volume=6)
    assert teste_de_dia(site) == (
        True, "aula 1 do curso 4 gravada inteira (o vídeo parou): 95 s, som -21.4 LUFS, 230 palavra(s), 5 foto(s) da "
              "tela em 2 folha(s), recortadas no vídeo da aula, o vídeo em pé, sem problema; para ler: "
              "cursos_robo.yml exportar")
    assert teste_de_dia.gravacoes == [(cursos_robo.GRAVACAO_DO_TESTE, True, 300)]
    assert teste_de_dia.lidas == [(True, 0, 0, "o vídeo parou")] and not os.listdir(teste_de_dia.brutas)
    assert site.aberturas == [(0, False), (8, True)] and site.aberta == 0 and site.tocadas == [0]
    assert site.volume == 0 and cursos_robo.estado_da_noite()["volume_antes"] == 6
    site = _curso_da_noite(volume=6)
    assert teste_de_dia(site, "gravar:4:2")[1].startswith("aula 2 do curso 4 gravada inteira")
    assert site.aberturas == [(0, False), (0, False), (8, True)] and site.aberta == 1 and site.tocadas == [0]
    # O mapa não muda: a aula do teste não conta como gravada.
    assert cursos_robo.proxima_aula() == (4, 1)


def test_o_teste_de_dia_recusa_a_madrugada_o_curso_sem_lista_e_a_aula_sem_video(teste_de_dia, monkeypatch):
    site = _curso_da_noite()
    assert teste_de_dia(site) == (False, "o curso 4 ainda não tem a lista das aulas (curso:lista:4)")
    _lista_no_mapa(4)
    assert teste_de_dia(site, "gravar:4:9") == (False, "a lista do curso 4 tem 4 aula(s)")
    assert teste_de_dia(_curso_da_noite(), "gravar:4:3") == (False, "a aula 3 do curso 4 não tem vídeo")
    assert teste_de_dia.casos == [(cursos_robo.SEM_VIDEO, "teste da gravação")]
    monkeypatch.setattr(cursos_robo, "_madrugada_agora", lambda: True)
    assert teste_de_dia(site) == (False, "de madrugada, quem grava as aulas é a noite")
    assert not cursos_robo.curso_no_explorar(site, "gravar:12", **SEM_ESPERA)[0]
    assert not cursos_robo.curso_no_explorar(site, "gravar:12:1", **SEM_ESPERA)[0]


def test_o_teste_de_dia_com_o_curso_o_dia_todo_so_recusa_a_madrugada_de_verdade(teste_de_dia, monkeypatch, relogio):
    # 31/12/2026: com o celular no curso o dia todo, toda hora contava como madrugada, e o teste nunca gravava.
    _lista_no_mapa(4)
    monkeypatch.setattr(cursos_robo, "curso_o_dia_todo", lambda *a: True)
    monkeypatch.setattr(cursos_robo, "_madrugada_agora", lambda: True)
    relogio("20:45")
    assert teste_de_dia(_curso_da_noite())[1].startswith("aula 1 do curso 4 gravada inteira")
    relogio("02:10")
    assert teste_de_dia(_curso_da_noite()) == (False, "de madrugada, quem grava as aulas é a noite")


def test_o_robo_que_pede_o_celular_no_teste_de_dia_tem_o_celular_na_hora(teste_de_dia):
    # O robô da Shopee Vídeo tem a preferência também no teste: a gravação para e sai sem ser lida (a leitura da fala
    # seguraria o celular), e o celular fica mudo.
    _lista_no_mapa(4)
    site = _curso_da_noite(volume=6)
    assert teste_de_dia(site, fim=lambda d: (False, "o robô pediu o celular")) == (
        False, "a gravação parou (o robô pediu o celular) e saiu sem ser lida")
    assert teste_de_dia.lidas == [] and not os.listdir(teste_de_dia.brutas) and site.volume == 0
    # A aula que não começou a tocar também não tem o que ler, e a tela dela vai ao Claude.
    assert teste_de_dia(_curso_da_noite(), fim=lambda d: (False, cursos_robo.NAO_TOCOU)) == (
        False, "a gravação parou (a aula não começou a tocar) e saiu sem ser lida")
    assert teste_de_dia.lidas == [] and teste_de_dia.casos == [(cursos_robo.NAO_TOCOU, "teste da gravação")]


def _gravacao_esperando(pasta, nome, numero):
    """Uma gravação pronta para o ajudante: o vídeo e o .json que o fim da gravação escreve ao lado."""
    video = pasta / nome
    video.write_bytes(b"aula")
    (pasta / (nome + ".json")).write_text(json.dumps({"posicao": 4, "numero": numero, "fim": "o vídeo parou"}))
    return str(video)


def test_o_ajudante_le_as_gravacoes_que_esperam_na_unidade_dele(bm, monkeypatch, tmp_path):
    brutas = tmp_path / "brutas"
    brutas.mkdir()
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_GRAVACOES", str(brutas))
    _lista_no_mapa(4)
    for numero in (1, 2, 3):
        cursos_robo.anotar_a_aula_gravada(4, numero)
    lidas = []

    def guardar(arquivo, posicao, numero, fim):
        lidas.append((posicao, numero))
        if numero == 2:
            # A que chega enquanto o ajudante lê (a vez seguinte gravando) também é lida, na mesma unidade.
            _gravacao_esperando(brutas, "20261124-013000.mkv", 3)
        return None, {"problema": "o som saiu mudo" if numero == 2 else ""}

    # A que sobrou de uma vez de antes e a desta; o vídeo ainda sem o .json está gravando e fica.
    _gravacao_esperando(brutas, "20261124-010000.mkv", 1)
    _gravacao_esperando(brutas, "20261124-012000.mkv", 2)
    (brutas / "20261124-014000.mkv").write_bytes(b"gravando")
    assert [dados["numero"] for _caminho, dados in cursos_robo.gravacoes_esperando()] == [1, 2]
    assert cursos_robo.ler_as_gravacoes(guardar=guardar) == 3
    assert lidas == [(4, 1), (4, 2), (4, 3)] and os.listdir(brutas) == ["20261124-014000.mkv"]
    # A muda volta a ficar por gravar, e o problema fica no banco para a vez que grava parar.
    assert cursos_robo.proxima_aula() == (4, 2)
    assert cursos_robo.estado_da_noite()["problema_da_leitura"] == "o som saiu mudo"
    assert _registro_das_aulas() == [("guardada", "curso 4, aula 1"),
                                     ("não serviu", "curso 4, aula 2: o som saiu mudo"),
                                     ("guardada", "curso 4, aula 3")]


def test_o_ajudante_nao_le_duas_vezes_a_gravacao_que_nao_saiu_da_pasta(bm, monkeypatch, tmp_path):
    # O apagar que falha (o arquivo preso) deixaria a mesma gravação na fila para sempre: cada uma é lida uma vez por
    # unidade, e o ajudante acaba.
    brutas = tmp_path / "brutas"
    brutas.mkdir()
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_GRAVACOES", str(brutas))
    monkeypatch.setattr(cursos_robo, "apagar_a_gravacao", lambda arquivo: None)
    _lista_no_mapa(4)
    _gravacao_esperando(brutas, "20261124-010000.mkv", 1)
    lidas = []
    assert cursos_robo.ler_as_gravacoes(guardar=lambda *a: lidas.append(a[2]) or (None, {})) == 1
    assert lidas == [1]
    # Passado o tempo das leituras, a unidade não começa outra: a seguinte continua de onde ela parou.
    relogio = iter([0, cursos_robo.LEITURAS_ATE + 1])
    assert cursos_robo.ler_as_gravacoes(guardar=lambda *a: (None, {}), relogio=lambda: next(relogio)) == 0


def test_o_ajudante_recomeca_com_o_codigo_novo_entre_uma_leitura_e_outra(bm, monkeypatch, tmp_path):
    # 22/12/2026: com a fila sempre cheia, o ajudante seguia por horas com o código de antes do deploy.
    brutas, modulo = tmp_path / "brutas", tmp_path / "modulo.py"
    brutas.mkdir()
    modulo.write_text("antes")
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_GRAVACOES", str(brutas))
    monkeypatch.setattr(cursos_robo, "_codigo_carregado", lambda: {str(modulo)})
    _lista_no_mapa(4)
    _gravacao_esperando(brutas, "20261124-010000.mkv", 1)
    _gravacao_esperando(brutas, "20261124-012000.mkv", 2)
    lidas, recomecos = [], []

    def ler(caminho, posicao, numero, fim, guardar=None):
        lidas.append(numero)
        os.remove(caminho)
        os.remove(caminho + ".json")
        os.utime(modulo, (1, 1))                    # o deploy troca o código no meio da leitura
    monkeypatch.setattr(cursos_robo, "ler_a_gravacao", ler)
    monkeypatch.setattr(cursos_robo.os, "execv", lambda programa, argumentos: recomecos.append(argumentos[-1]))
    assert cursos_robo.main(["ajudante"]) == 0
    assert (lidas, recomecos) == ([1], ["ajudante"])
    # Sem gravação esperando, ele só acaba: a vez liga outro na aula seguinte.
    assert cursos_robo.main(["ajudante"]) == 0
    assert (lidas, recomecos) == ([1, 2], ["ajudante"])


def test_o_leitor_das_aulas_recomeca_pelo_workflow(bm, monkeypatch, tmp_path, capsys):
    brutas, comandos = tmp_path / "brutas", []
    brutas.mkdir()
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_GRAVACOES", str(brutas))

    def rodar(argumentos):
        comandos.append(argumentos)
        return 3 if "is-active" in argumentos else 0            # parado: o systemctl diz que não está ativo
    monkeypatch.setattr(cursos_robo, "_rodar", rodar)
    assert cursos_robo.main(["aulas", "ajudante"]) == 0
    assert capsys.readouterr().out == "Leitor das aulas: sem gravação esperando\n" and len(comandos) == 1
    _gravacao_esperando(brutas, "20261124-010000.mkv", 1)
    assert cursos_robo.main(["aulas", "ajudante"]) == 0
    assert capsys.readouterr().out == "Leitor das aulas: recomeçou\n"
    assert comandos[1][-2:] == ["stop", cursos_robo.UNIDADE_DO_AJUDANTE] and comandos[-1][-1] == "ajudante"
    monkeypatch.setattr(cursos_robo, "_rodar", lambda argumentos: 1)
    assert cursos_robo.main(["aulas", "ajudante"]) == 1


def test_o_ajudante_liga_numa_unidade_propria_so_com_gravacao_esperando(bm, monkeypatch, tmp_path):
    brutas = tmp_path / "brutas"
    brutas.mkdir()
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_GRAVACOES", str(brutas))
    pedidos, ativa = [], [False]

    def rodar(argumentos):
        pedidos.append(argumentos)
        if "is-active" in argumentos:
            return 0 if ativa[0] else 3
        return 0

    # Sem gravação esperando, nem pergunta ao systemd.
    assert not cursos_robo.ligar_o_ajudante(rodar) and pedidos == []
    _gravacao_esperando(brutas, "20261124-010000.mkv", 1)
    assert cursos_robo.ligar_o_ajudante(rodar)
    criar = pedidos[-1]
    assert criar[:3] == ["sudo", "-n", "systemd-run"] and "--unit=curso-ajudante" in criar
    assert "--property=Nice=10" in criar and criar[-1] == "ajudante" and criar[-2].endswith("cursos_robo.py")
    # A leitura dá a vez dos núcleos à edição dos vídeos.
    assert f"--property=CPUWeight={cursos_robo.PESO_DO_AJUDANTE}" in criar and cursos_robo.PESO_DO_AJUDANTE < 100
    assert f"--property=RuntimeMaxSec={cursos_robo.TEMPO_DO_AJUDANTE}" in criar
    assert "--property=SyslogIdentifier=curso_ajudante" in criar
    # Já rodando, não liga outra (o nome da unidade é um só).
    pedidos.clear()
    ativa[0] = True
    assert not cursos_robo.ligar_o_ajudante(rodar) and len(pedidos) == 1
    from conftest import consultar
    assert consultar("SELECT resultado, ok FROM registro_processos WHERE processo = 'ajudante do curso'") == (
        "ligado", 1)


def test_as_sobras_da_gravacao_saem_e_a_que_grava_ou_espera_o_ajudante_fica(bm, monkeypatch, tmp_path):
    # 11/12/2026: a pasta das gravações tinha 24 arquivos e 872 MB, o mais antigo de 12 dias: a vez que cai no meio
    # da aula deixa o vídeo sem o .json, que nenhuma leitura pega (o servidor não pode lotar, pedido do Rafael).
    brutas = tmp_path / "brutas"
    brutas.mkdir()
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_GRAVACOES", str(brutas))
    agora = 1_800_000_000
    antigo = agora - cursos_robo.SOBRA_DA_GRAVACAO - 60

    def arquivo(nome, mexido=antigo, conteudo=b"aula"):
        caminho = brutas / nome
        caminho.write_bytes(conteudo)
        os.utime(caminho, (mexido, mexido))

    arquivo("20261211-051811.mkv", conteudo=b"x" * 3000)          # a vez caiu no meio dela
    arquivo("20261211-051811.mkv" + cursos_robo.PLAYER_DA_GRAVACAO)
    arquivo("20261211-040000.mkv")                                  # pronta, espera o ajudante
    arquivo("20261211-040000.mkv.json", conteudo=json.dumps({"posicao": 7, "numero": 222}).encode())
    arquivo("20261211-061400.mkv", mexido=agora - 5)                # a vez de agora grava nela
    arquivo("20261211-061400.mkv" + cursos_robo.PLAYER_DA_GRAVACAO)
    arquivo("20261210-230000.mkv.json")                             # o .json sem o vídeo
    arquivo("anotacao.txt")                                         # o que não é da gravação fica
    assert cursos_robo.apagar_as_sobras_da_gravacao(agora) == (3, 3000 + 4 + 4)
    assert sorted(os.listdir(brutas)) == [
        "20261211-040000.mkv", "20261211-040000.mkv.json", "20261211-061400.mkv",
        "20261211-061400.mkv" + cursos_robo.PLAYER_DA_GRAVACAO, "anotacao.txt"]
    assert [dados["numero"] for _caminho, dados in cursos_robo.gravacoes_esperando()] == [222]
    assert cursos_robo.apagar_as_sobras_da_gravacao(agora) == (0, 0)


def test_a_vez_que_comeca_apaga_as_sobras_de_uma_vez_que_caiu(noite_do_curso, monkeypatch):
    _lista_no_mapa(4)
    brutas = cursos_robo.PASTA_DAS_GRAVACOES
    os.makedirs(brutas, exist_ok=True)
    sobra = os.path.join(brutas, "20261211-051811.mkv")
    with open(sobra, "wb") as saida:
        saida.write(b"aula")
    antigo = time.time() - cursos_robo.SOBRA_DA_GRAVACAO - 60
    os.utime(sobra, (antigo, antigo))
    monkeypatch.setattr(cursos_robo, "ligar_o_ajudante", lambda rodar=None: False)
    noite_do_curso(_curso_da_noite(), None)
    assert not os.path.exists(sobra)
    assert consultar("SELECT detalhe, ok FROM registro_processos WHERE resultado = ?",
                     cursos_robo.SOBRAS_APAGADAS) == ("1 arquivo(s), 0 MB", None)


def test_a_vez_que_cai_fica_no_registro_com_o_tipo_e_o_lugar_do_erro(bm, monkeypatch):
    # 11/12/2026: a vez de 05:12 parou no meio de uma aula sem o registro do fim. A que cai anota o tipo do erro e o
    # lugar do código, nunca a mensagem; o rastro inteiro segue para o journal (o erro sobe).
    def cai():
        raise KeyError("conteúdo secreto")

    monkeypatch.setattr(cursos_robo, "noite", cai)
    with pytest.raises(KeyError):
        cursos_robo.main(["noite"])
    monkeypatch.setattr(cursos_robo, "ler_as_gravacoes", lambda codigo=None: cai())
    with pytest.raises(KeyError):
        cursos_robo.main(["ajudante"])
    import db
    with db.conexao() as conexao:
        linhas = conexao.execute("SELECT processo, resultado, detalhe, ok FROM registro_processos ORDER BY id").fetchall()
    assert [linha[:2] for linha in linhas] == [(cursos_robo.PROCESSO_DA_NOITE, cursos_robo.CAIU),
                                                (cursos_robo.PROCESSO_DO_AJUDANTE, cursos_robo.CAIU)]
    for _processo, _resultado, detalhe, ok in linhas:
        assert re.fullmatch(r"KeyError em test_cursos_robo\.py:\d+", detalhe) and ok == 0
        assert "secreto" not in detalhe


def test_a_vez_nao_espera_a_leitura_das_gravacoes(noite_do_curso, monkeypatch):
    # 29/11/2026: a aula de 3 h 11 min terminou de gravar às 13:40, e às 15:50 o servidor ainda lia a fala e as fotos
    # dela; a vez seguinte esperava a leitura, e o celular ficou parado. A vez só grava: cada aula fica na pasta com
    # o .json ao lado, o ajudante é ligado na unidade dele, e a vez acaba sem esperar nada.
    _lista_no_mapa(4)
    ligadas = []
    from datetime import datetime, timedelta
    from fuso import fuso_horario
    # Um minuto a cada olhada no relógio: cada gravação ganha o nome dela (na vida real, cada uma leva minutos).
    minutos = iter(range(10_000))
    comeco = datetime(2026, 11, 29, 10, 0, tzinfo=fuso_horario)
    monkeypatch.setattr(cursos_robo, "_agora", lambda agora=None: agora or comeco + timedelta(minutes=next(minutos)))
    monkeypatch.setattr(cursos_robo, "ligar_o_ajudante", lambda rodar=None: ligadas.append(True) or False)
    monkeypatch.setattr(cursos_robo, "guardar_a_aula",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("a vez não lê a gravação")))
    resumo = noite_do_curso(_curso_da_noite(), None)
    assert resumo.startswith("3 aula(s) gravada(s), 0 guardada(s), 0 pela metade, 1 sem vídeo guardada(s)")
    assert [dados["numero"] for _caminho, dados in cursos_robo.gravacoes_esperando()] == [1, 2, 4]
    assert len(ligadas) >= 3


def test_a_gravacao_preta_lida_pelo_ajudante_para_a_vez_que_grava(noite_do_curso, monkeypatch):
    # P288 3: o ajudante, na unidade dele, anota no banco a gravação preta ou muda; a vez que começou antes dela para
    # na aula seguinte. O problema de uma vez de antes não para a de agora.
    _lista_no_mapa(4)
    cursos_robo._anotar(problema_da_leitura="a imagem saiu preta", problema_da_leitura_em="2000-01-01 00:00:00")
    fila = cursos_robo.FilaDoAjudante(ligar=lambda: False)
    assert fila.problema == ""

    def ligar():
        if cursos_robo.gravacoes_esperando():
            cursos_robo._anotar(problema_da_leitura="a imagem saiu preta",
                                problema_da_leitura_em=cursos_robo._texto(cursos_robo._agora()))
        return False

    resumo = noite_do_curso(_curso_da_noite(), cursos_robo.FilaDoAjudante(ligar=ligar))
    assert resumo.endswith("parou: a imagem saiu preta") and noite_do_curso.gravadas == ["Aula um"]


def test_o_modulo_que_a_rolagem_passou_por_cima_da_caixa_volta_e_e_aberto():
    # O curso 7, em 24/11/2026 (às 09:09): a rolagem por dentro da caixa da lista anda mais que o dedo, e o botão do
    # módulo seguinte, meio escondido embaixo da caixa, pulou por cima dela; o leitor descia até o fim e parava ("o
    # botão de um módulo ficou fora do alcance"). A caixa volta um pedaço, por dentro, e o módulo é aberto.
    modulos = [("Módulo Um", [(f"Aula 1.{n}", "3:00") for n in range(5)]),
               ("Módulo Dois", [("Aula 2.0", "2:00"), ("Aula 2.1", "2:00")])]
    modulos += [(f"Módulo {n}", [(f"Aula {n}.0", "1:00")]) for n in range(3, 9)]
    site = ListaDoSite(modulos, um_aberto=True, comeco=848, margem=0, altura_da_lista=960, impulso=1.25)
    lista, porque = cursos_robo.ler_a_lista(site, pausa=lambda s: None)
    assert porque == ""
    assert [aula["nome"] for aula in lista] == [aula for _modulo, aulas in modulos for aula, _tempo in aulas]
    assert site.subidas and "fora da lista" not in site.toques and site.puxados == []
    assert [toque for toque in site.toques if toque.startswith("módulo")] == [f"módulo {n}" for n in range(8)]


def test_a_duracao_que_aparece_depois_da_linha_e_lida_antes_de_seguir(monkeypatch):
    # 24/11/2026, 2ª leitura dos cursos 3 e 4: as primeiras aulas do módulo aberto vieram sem a duração, que o site
    # põe um instante depois da linha; aberto o módulo, o de antes fecha e a página pula, e as linhas saíram da tela
    # sem ela (sem a duração, a noite não confere se gravou o vídeo inteiro). A tela é lida de novo antes de seguir.
    modulos = [("Módulo Um", [(f"Aula 1.{n}", "3:00") for n in range(3)]),
               ("Módulo Dois", [(f"Aula 2.{n}", "4:00") for n in range(16)])]
    marcas = (0.101, 0.102, 0.103, 0.104)
    monkeypatch.setattr(cursos_robo, "ESPERAS_DA_DURACAO", marcas)
    esperas = []
    site = ListaDoSite(modulos, um_aberto=True, numeros=True, atrasadas={"Aula 2.0", "Aula 2.1"}, atraso=3)
    lista, porque = cursos_robo.ler_a_lista(site, pausa=esperas.append)
    assert porque == ""
    assert [(aula["nome"], aula["segundos"]) for aula in lista] == (
        [(f"Aula 1.{n}", 180) for n in range(3)] + [(f"Aula 2.{n}", 240) for n in range(16)])
    assert sum(espera in marcas for espera in esperas) <= cursos_robo.RELEITURAS_DA_DURACAO
    # A aula sem vídeo, que nunca tem a duração, ganha só as releituras da primeira tela em que aparece.
    sem_video = [("Materiais", [(f"Texto {n}", None) for n in range(12)])]
    esperas = []
    lista, porque = cursos_robo.ler_a_lista(ListaDoSite(sem_video, abertos={0}, numeros=True), pausa=esperas.append)
    assert porque == "" and [aula["segundos"] for aula in lista] == [None] * 12
    assert 1 <= sum(espera in marcas for espera in esperas) <= 3 * cursos_robo.RELEITURAS_DA_DURACAO


def test_a_duracao_que_demora_nas_primeiras_aulas_do_modulo_aberto_e_lida():
    # 24/11/2026, 3ª leitura dos cursos 1, 3 e 4: nas primeiras aulas do módulo que acabou de abrir, a duração demorou
    # mais que as 2 releituras de 1 s, e o módulo seguinte, aberto logo depois, fechou o de antes: as aulas ficaram sem
    # ela. A tela é lida de novo com esperas maiores (ESPERAS_DA_DURACAO) antes de a leitura seguir.
    modulos = [("Módulo Um", [("Aula 1.0", "2:01"), ("Aula 1.1", "4:31")]), ("Módulo Dois", [("Aula 2.0", "1:08")])]
    site = ListaDoSite(modulos, um_aberto=True, numeros=True, atrasadas={"Aula 1.0", "Aula 1.1"}, atraso=5)
    lista, porque = cursos_robo.ler_a_lista(site, pausa=lambda s: None)
    assert porque == "" and [aula["segundos"] for aula in lista] == [121, 271, 68]
    assert site.toques == ["módulo 0", "módulo 1"]


# Três módulos como os do curso 4 (24/11/2026), com a duração de cada linha só depois de ela passar pela caixa.
MODULOS_COM_DURACAO = [("Módulo de abertura", [(f"Abertura {n}", "1:07") for n in range(1, 4)]),
                       ("Módulo do método", [(f"Aula {n:02d}", "2:01") for n in range(1, 17)]),
                       ("Módulo final", [(f"Final {n}", "0:58") for n in range(1, 9)])]


@pytest.mark.parametrize("impulso", [1.0, 1.6])
def test_a_aula_por_cima_da_caixa_sem_passar_por_dentro_dela_e_lida_com_a_duracao(impulso):
    # 24/11/2026, cursos 3, 4 e 7: a duração da linha só aparece depois de a linha passar por dentro da caixa da lista
    # (a 4ª aula do curso 4, de 2:01, nas leituras das 10:45 e das 12:09). Aberto o 2º módulo, o site rolou a caixa
    # até a aula aberta, e as primeiras aulas do módulo ficaram por cima da caixa sem passar por dentro dela; e a
    # rolagem por dentro da caixa, que anda mais que o dedo, passou linhas por cima dela (a 1ª aula de um módulo do
    # curso 7). A lista as guardava sem a duração. A caixa volta, por dentro, até cada uma, e a duração é lida; nenhum
    # toque cai fora da caixa, e a página não é puxada.
    site = ListaDoSite(MODULOS_COM_DURACAO, um_aberto=True, altura_da_lista=963, vai_a_aberta=True, aberta=17,
                       numeros=True, carrega_na_caixa=True, impulso=impulso)
    lista, porque = cursos_robo.ler_a_lista(site, pausa=lambda s: None)
    assert porque == ""
    assert [aula["segundos"] for aula in lista] == [67] * 3 + [121] * 16 + [58] * 8
    assert not any(aula.get("sem_conferir") for aula in lista)
    assert site.subidas and "fora da lista" not in site.toques and site.puxados == []
    assert [toque for toque in site.toques if toque.startswith("módulo")] == ["módulo 0", "módulo 1", "módulo 2"]


def test_a_aula_que_a_caixa_nao_traz_para_dentro_fica_com_a_duracao_da_leitura_anterior(bm, monkeypatch):
    # A caixa que não volta (o arrasto por dentro dela não a mexe) e a rolagem que passa linhas por cima dela: depois de
    # VOLTAS_SEM_AVANCO voltas seguidas sem trazer a aula para dentro, a leitura segue, e a aula vem sem a duração
    # conferida. Guardada, a lista fica com a duração da leitura anterior da mesma aula (pelo número dela no site), e o
    # log do explorar diz quantas ficaram assim.
    class CaixaPresa(ListaDoSite):
        def swipe(self, x1, y1, x2, y2, duracao=None):
            if y2 > y1:
                self.subidas.append((x1, y1, x2, y2))
                return
            super().swipe(x1, y1, x2, y2, duracao)

    def site():
        return CaixaPresa([MODULOS_COM_DURACAO[1]], abertos={0}, altura_da_lista=963, numeros=True,
                          carrega_na_caixa=True, impulso=2.0)

    caixa = site()
    lista, porque = cursos_robo.ler_a_lista(caixa, pausa=lambda s: None)
    presas = [indice for indice, aula in enumerate(lista) if aula.get("sem_conferir")]
    assert porque == "" and len(lista) == 16 and presas
    assert all(aula["segundos"] == (None if indice in presas else 121) for indice, aula in enumerate(lista))
    assert len(caixa.subidas) == cursos_robo.VOLTAS_SEM_AVANCO and caixa.puxados == []
    cursos_robo.guardar_a_primeira_aula(4, AULAS_DO_SITE[0][2])
    cursos_robo.guardar_a_lista(4, [{"modulo": MODULOS_COM_DURACAO[1][0], "nome": aula, "segundos": 121,
                                     "aula": str(4000 + indice)}
                                    for indice, (aula, _tempo) in enumerate(MODULOS_COM_DURACAO[1][1])])
    monkeypatch.setattr(cursos_robo, "ir_para_o_endereco", lambda d, endereco, pausa=None: (cursos_robo.COM_VIDEO, ""))
    monkeypatch.setattr(cursos_robo, "pausar_o_que_toca", lambda d, pausa=None: True)
    monkeypatch.setattr(cursos_robo, "guardar_o_caso", lambda *a, **k: None)
    ok, texto = cursos_robo.curso_no_explorar(site(), "lista:4", pausa=lambda s: None)
    assert ok and texto.endswith(f" ({len(presas)} sem a linha lida dentro da caixa), sem o total do site; "
                                 f"{len(presas)} aula(s) com a duração da leitura anterior")
    guardada = cursos_robo.lista_do_curso(4)
    assert [aula["segundos"] for aula in guardada] == [121] * 16
    assert not any("sem_conferir" in aula for aula in guardada)


def test_a_aula_lida_sem_a_duracao_fica_com_a_da_leitura_anterior(bm):
    # A duração só aparece na linha da aula com vídeo: a leitura que não a viu (a linha fora da caixa, ou a duração que
    # demorou a aparecer, nos cursos 1, 3 e 4 em 24/11/2026) fica com a da leitura anterior da mesma aula, pelo número
    # dela no site ou, sem ele, pelo módulo e pelo nome; guardar_a_lista diz quantas. A aula que nenhuma leitura viu com
    # a duração continua sem ela.
    cursos_robo.guardar_a_lista(4, [{"modulo": "Módulo", "nome": "Aula", "segundos": 121, "aula": "3156"},
                                    {"modulo": "Módulo", "nome": "Outra", "segundos": 90},
                                    {"modulo": "Módulo", "nome": "Texto", "segundos": None, "aula": "3142"}])
    de_antes = cursos_robo.guardar_a_lista(4, [
        {"modulo": "Módulo", "nome": "Aula", "segundos": None, "aula": "3156"},
        {"modulo": "Módulo", "nome": "Outra", "segundos": None, "sem_conferir": True},
        {"modulo": "Módulo", "nome": "Texto", "segundos": None, "aula": "3142"}])
    assert de_antes == 2 and [aula["segundos"] for aula in cursos_robo.lista_do_curso(4)] == [121, 90, None]
    assert cursos_robo.guardar_a_lista(4, cursos_robo.lista_do_curso(4)) == 0


# --- O link escondido embaixo da caixa que rola por dentro (curso 1, aulas 1 e 5, noite de 27/11/2026) ---

def _tela_com_a_caixa(deslocamento=0):
    """
    A página da aula com a descrição numa caixa que rola por dentro, como a do curso 1: o Chrome dá o link da descrição
    com a caixa sem o corte dela, embaixo da caixa, em cima do título da aula. deslocamento: quanto a caixa já rolou.
    """
    def no(classe, caixa, texto="", descricao="", clicavel=False, rolavel=False, ident="", filhos=""):
        x1, y1, x2, y2 = caixa
        return (f'<node class="{classe}" text="{texto}" content-desc="{descricao}" resource-id="{ident}" '
                f'clickable="{str(clicavel).lower()}" scrollable="{str(rolavel).lower()}" '
                f'bounds="[{x1},{y1}][{x2},{y2}]">{filhos}</node>')

    def y(valor):
        return valor - deslocamento
    caixa = no("android.view.View", (65, 408, 1039, 1411), rolavel=True, filhos=(
        no("android.widget.TextView", (65, y(450), 971, y(508)), texto="Texto do começo da aula")
        + no("android.widget.TextView", (65, y(1059), 971, y(1117)), texto="Regras do grupo:")
        + no("android.view.View", (65, y(1479), 790, y(1527)), descricao="[Link de teste]", clicavel=True,
             filhos=no("android.widget.TextView", (65, y(1479), 790, y(1527)), texto="[Link de teste]"))))
    titulo = no("android.widget.TextView", (42, 1579, 1021, 1674), texto="Aula 7 - Título da aula")
    abas = no("android.view.View", (42, 1880, 1038, 2060), ident="trigger-modules",
              filhos=no("android.widget.TextView", (100, 1950, 300, 2000), texto="Módulos"))
    proximo = no("android.widget.Button", (0, 2175, 1080, 2394), texto="Próximo: Aula seguinte", clicavel=True)
    pagina = no("android.webkit.WebView", (0, 120, 1080, 2394), rolavel=True, filhos=caixa + titulo + abas + proximo)
    return f"<hierarchy>{pagina}</hierarchy>"


def test_o_link_escondido_embaixo_da_caixa_que_rola_nao_e_segurado_onde_o_chrome_diz():
    # O Chrome dá a caixa do link sem o corte da caixa da descrição: embaixo dela, em cima do título da aula. O dedo
    # segurado ali selecionou o título (aula 5) ou nem foi tentado (aula 1). O link escondido continua na lista do
    # texto da aula, e a caixa com ele embaixo é a que rola.
    escondido = _tela_com_a_caixa()
    assert cursos_robo.links_na_tela(escondido) == []
    assert cursos_robo.links_da_aula(escondido) == ["[Link de teste]"]
    (caixa,) = cursos_robo.caixas_da_aula(escondido)
    assert caixa["limites"] == caixa["livre"] == (65, 408, 1039, 1411) and not caixa["no_fim"]
    assert caixa["links"] == [{"chave": (0, "[Link de teste]", 0), "texto": "[Link de teste]", "centro": (427, 1503)}]
    assert cursos_robo.link_a_trazer(escondido, [caixa], set()) == (caixa, caixa["links"][0])
    # Rolada a caixa, o link aparece dentro dela e é o único ponto para o dedo; nada mais a trazer.
    a_vista = _tela_com_a_caixa(deslocamento=600)
    assert cursos_robo.links_na_tela(a_vista) == [("[Link de teste]", (427, 903))]
    assert cursos_robo.link_a_trazer(a_vista, cursos_robo.caixas_da_aula(a_vista), set()) == (None, None)
    # A chave do link é a mesma nas duas leituras: o segurado não volta a ser trazido.
    assert cursos_robo.link_a_trazer(escondido, [caixa], {(0, "[Link de teste]", 0)}) == (None, None)


class PaginaComACaixa:
    """O celular com a página da aula da caixa que rola por dentro: o dedo subindo dentro da caixa a rola."""

    def __init__(self):
        self.deslocamento, self.arrastos = 0, []

    def dump_hierarchy(self):
        return _tela_com_a_caixa(self.deslocamento)

    def screenshot(self):
        from PIL import Image
        return Image.new("RGB", (1080, 2400), (20, 20, 20))

    def swipe(self, x1, y1, x2, y2, duracao=None):
        self.arrastos.append((x1, y1, x2, y2))
        if 65 <= x1 <= 1039 and 408 <= y1 <= 1411 and y2 < y1:
            self.deslocamento = 600

    def swipe_points(self, pontos, duracao=None):
        # O arrasto sem embalo (cursos_robo.arrastar_sem_embalo): do 1º ao último ponto, como o swipe.
        (x1, y1), (x2, y2) = pontos[0], pontos[-1]
        return self.swipe(x1, y1, x2, y2, duracao)


def test_a_aula_rola_a_caixa_ate_o_link_aparecer_e_so_entao_o_dedo_o_segura(monkeypatch, tmp_path):
    # Curso 1, aula 5 (noite de 27/11/2026): as abas já estavam na tela, e a leitura parava sem o link; o dedo caía no
    # título. Agora a caixa rola por dentro (o dedo subindo dentro dela, nunca a página para baixo) até o link
    # aparecer, e só então o dedo o segura, no lugar em que ele aparece.
    segurados = []
    monkeypatch.setattr(cursos_robo, "endereco_do_link",
                        lambda d, ponto, pausa, ao_falhar=None: segurados.append(ponto) or "https://exemplo.com/ficha")
    monkeypatch.setattr(cursos_robo, "_abrir_os_links", lambda d, pasta, achados, pausa, vigiar,
                    memoria=False: (
        [{"texto": texto, "endereco": endereco, "telas": 1, "linhas": 2, "app": "chrome"}
         for texto, endereco in achados], ""))
    celular = PaginaComACaixa()
    info, porque = cursos_robo._ler_a_aula(celular, str(tmp_path), SEM_ESPERA["pausa"], lambda: "")
    assert porque == "" and segurados == [(427, 903)]
    assert (info["links"], info["links_abertos"], info["telas"]) == (1, 1, 2)
    ((x1, y1, x2, y2),) = celular.arrastos
    assert 65 <= x1 <= 1039 and 408 <= y1 <= 1411 and y2 < y1 and x1 == x2
    with open(tmp_path / "texto.txt", encoding="utf-8") as arquivo:
        texto = arquivo.read()
    assert texto.count("Regras do grupo:") == 1 and "[Link de teste]: https://exemplo.com/ficha" in texto


def _tela_com_tres_links(deslocamento=0):
    """
    A página da aula com a caixa da descrição que rola por dentro e três links nela, um embaixo do outro, como a da
    aula 1 do curso 4 (um link no meio do texto). deslocamento: quanto a caixa já rolou.
    """
    def no(classe, caixa, texto="", descricao="", clicavel=False, rolavel=False, ident="", filhos=""):
        x1, y1, x2, y2 = caixa
        return (f'<node class="{classe}" text="{texto}" content-desc="{descricao}" resource-id="{ident}" '
                f'clickable="{str(clicavel).lower()}" scrollable="{str(rolavel).lower()}" '
                f'bounds="[{x1},{y1}][{x2},{y2}]">{filhos}</node>')

    def link(nome, alto):
        caixa = (65, alto - deslocamento, 790, alto + 48 - deslocamento)
        return no("android.view.View", caixa, descricao=nome, clicavel=True,
                  filhos=no("android.widget.TextView", caixa, texto=nome))
    caixa = no("android.view.View", (65, 408, 1039, 1411), rolavel=True, filhos=(
        no("android.widget.TextView", (65, 450 - deslocamento, 971, 508 - deslocamento), texto="Texto do começo")
        + link("[Link A]", 1479) + link("[Link B]", 2050) + link("[Link C]", 2600)))
    abas = no("android.view.View", (42, 1880, 1038, 2060), ident="trigger-modules",
              filhos=no("android.widget.TextView", (100, 1950, 300, 2000), texto="Módulos"))
    proximo = no("android.widget.Button", (0, 2175, 1080, 2394), texto="Próximo: Aula seguinte", clicavel=True)
    pagina = no("android.webkit.WebView", (0, 120, 1080, 2394), rolavel=True, filhos=caixa + abas + proximo)
    return f"<hierarchy>{pagina}</hierarchy>"


class CaixaComEmbalo:
    """
    O Chrome de mentira da caixa que rola por dentro com o embalo de verdade: a caixa anda 2,5 vezes o arrasto, com o
    dedo saindo da tela ainda andando (o swipe) e também com ele parado no fim (o swipe_points): na regravação da aula
    1 do curso 4, em 29/11/2026, a caixa andou 2,7 vezes o arrasto com o dedo parado.
    """

    def __init__(self):
        self.deslocamento, self.com_embalo = 0, 0

    def dump_hierarchy(self):
        return _tela_com_tres_links(self.deslocamento)

    def screenshot(self):
        from PIL import Image
        return Image.new("RGB", (1080, 2400), (20, 20, 20))

    def _rolar(self, y1, y2, embalo):
        if y2 < y1:
            self.com_embalo += embalo
            self.deslocamento = min(1800, self.deslocamento + int((y1 - y2) * (2.5 if embalo else 1)))

    def swipe(self, x1, y1, x2, y2, duracao=None):
        if 65 <= x1 <= 1039 and 408 <= y1 <= 1411:
            self._rolar(y1, y2, embalo=True)

    def swipe_points(self, pontos, duracao=None):
        (x1, y1), y2 = pontos[0], pontos[-1][1]
        if 65 <= x1 <= 1039 and 408 <= y1 <= 1411:
            self._rolar(y1, y2, embalo=True)


def test_a_caixa_rolada_sem_embalo_nao_passa_direto_por_nenhum_link(monkeypatch, tmp_path):
    # Curso 4, aula 1 (noites de 28 e 29/11/2026): a caixa da descrição andava mais que o dobro do arrasto, também com
    # o dedo parado no fim, e passava direto por um link do meio do texto, que nunca ficou à vista para o dedo. Com o
    # tanto que ela anda por arrasto medido, cada link é trazido para a parte livre dela e segurado, um a um.
    segurados = []
    monkeypatch.setattr(cursos_robo, "endereco_do_link",
                        lambda d, ponto, pausa, ao_falhar=None: f"https://exemplo.com/{len(segurados)}")
    monkeypatch.setattr(cursos_robo, "_abrir_os_links", lambda d, pasta, achados, pausa, vigiar,
                    memoria=False: (
        segurados.extend(texto for texto, _endereco in achados) or [], ""))
    celular = CaixaComEmbalo()
    info, porque = cursos_robo._ler_a_aula(celular, str(tmp_path), SEM_ESPERA["pausa"], lambda: "")
    assert porque == "" and segurados == ["[Link A]", "[Link B]", "[Link C]"]
    assert info["links"] == 3 and info["links_fora_da_tela"] == 0


class CaixaQueNaoAnda(PaginaComACaixa):
    """A caixa da descrição que não rola: o link escondido embaixo dela nunca fica à vista."""

    def swipe(self, x1, y1, x2, y2, duracao=None):
        self.arrastos.append((x1, y1, x2, y2))


def test_o_link_que_nunca_fica_a_vista_e_contado_e_marcado_no_texto(monkeypatch, tmp_path):
    # Sem o dedo no link, o endereço não vem e o link não é aberto: o texto da aula o marca, e o aula.json e o
    # registro contam, para o Claude ver na conferência e mandar a aula de novo.
    monkeypatch.setattr(cursos_robo, "endereco_do_link", lambda d, ponto, pausa, ao_falhar=None: pytest.fail(ponto))
    monkeypatch.setattr(cursos_robo, "_abrir_os_links", lambda d, pasta, achados, pausa, vigiar,
                    memoria=False: ([], ""))
    info, porque = cursos_robo._ler_a_aula(CaixaQueNaoAnda(), str(tmp_path), SEM_ESPERA["pausa"], lambda: "")
    assert porque == "" and (info["links"], info["links_abertos"], info["links_fora_da_tela"]) == (1, 0, 1)
    with open(tmp_path / "texto.txt", encoding="utf-8") as arquivo:
        assert f"- [Link de teste]{cursos_robo.LINK_FORA_DA_TELA}\n" in arquivo.read()
    assert "1 link(s) (0 aberto(s), 1 fora da tela)" in cursos_robo.descrever_a_aula_guardada(info)


def _tela_atras_do_proximo(pagina=0, caixa=0, link_na_pagina=False):
    """
    A página da aula 1 do curso 4 como na tela regravada às 04:25 de 29/11/2026: a caixa da descrição, que rola por
    dentro, vai de logo abaixo do título até atrás da barra do Próximo, e os dois links dela começam escondidos embaixo
    da parte que se vê; as abas vêm depois da caixa, fora da tela. pagina e caixa: quanto a página e a caixa rolaram.
    link_na_pagina: mais um link, na página, entre o título e a caixa.
    """
    def no(classe, limites, texto="", descricao="", clicavel=False, rolavel=False, ident="", filhos=""):
        x1, y1, x2, y2 = limites
        return (f'<node class="{classe}" text="{texto}" content-desc="{descricao}" resource-id="{ident}" '
                f'clickable="{str(clicavel).lower()}" scrollable="{str(rolavel).lower()}" '
                f'bounds="[{x1},{y1}][{x2},{y2}]">{filhos}</node>')

    def dentro(alto, nome="", texto=""):
        y = alto - pagina - caixa
        if nome:
            return no("android.view.View", (40, y, 700, y + 48), descricao=nome, clicavel=True,
                      filhos=no("android.widget.TextView", (40, y, 700, y + 48), texto=nome))
        return no("android.widget.TextView", (40, y, 1000, y + 48), texto=texto)
    conteudo = (dentro(1400, texto="Seja bem-vinda") + dentro(1800, texto="Leia as orientações")
                + dentro(2262, nome="[Ficha]") + dentro(2700, texto="Um abraço")
                + dentro(3100, nome="[Entrar]") + dentro(3212, texto="Até logo"))
    descricao = no("android.view.View", (0, 1378 - pagina, 1080, 2250 - pagina), rolavel=True, filhos=conteudo)
    titulo = no("android.widget.TextView", (40, 1200 - pagina, 600, 1260 - pagina), texto="Boas Vindas")
    if link_na_pagina:
        titulo += no("android.view.View", (100, 1280 - pagina, 500, 1328 - pagina), descricao="[Material]",
                     clicavel=True)
    abas = no("android.view.View", (42, 2300 - pagina, 1038, 2400 - pagina), ident="trigger-modules",
              filhos=no("android.widget.TextView", (100, 2320 - pagina, 300, 2380 - pagina), texto="Módulos"))
    proximo = no("android.widget.Button", (0, 2033, 1080, 2240), texto="Próximo: Aula seguinte", clicavel=True)
    tela = no("android.webkit.WebView", (0, 280, 1080, 2250), rolavel=True, filhos=titulo + descricao + abas + proximo)
    return f"<hierarchy>{tela}</hierarchy>"


class CaixaAtrasDoProximo:
    """
    O Chrome de mentira da tela de _tela_atras_do_proximo: o arrasto que começa dentro da parte da caixa que se vê anda
    a caixa 2,7 vezes ele, também com o dedo parado no fim, até o fim dela; com a caixa no fim (ou começado fora dela),
    anda a página, só o arrasto. proibidos: o arrasto começado no Próximo e o da página para baixo.
    """
    CAIXA_MAXIMA, PAGINA_MAXIMA, EMBALO = 1010, 900, 2.7

    def __init__(self, link_na_pagina=False):
        self.pagina, self.caixa, self.proibidos, self.arrastos = 0, 0, [], []
        self.link_na_pagina = link_na_pagina

    def dump_hierarchy(self):
        return _tela_atras_do_proximo(self.pagina, self.caixa, self.link_na_pagina)

    def screenshot(self):
        from PIL import Image
        return Image.new("RGB", (1080, 2400), (20, 20, 20))

    def swipe_points(self, pontos, duracao=None):
        de, ate = pontos[0][1], pontos[-1][1]
        self.arrastos.append((de, ate))
        if de >= 2033:
            self.proibidos.append((de, ate))
            return
        anda = de - ate
        na_caixa = 1378 - self.pagina <= de <= 2250 - self.pagina
        if na_caixa and ((anda > 0 and self.caixa < self.CAIXA_MAXIMA) or (anda < 0 and self.caixa > 0)):
            self.caixa = min(self.CAIXA_MAXIMA, max(0, self.caixa + int(anda * self.EMBALO)))
        elif anda < 0:
            self.proibidos.append((de, ate))
        else:
            self.pagina = min(self.PAGINA_MAXIMA, self.pagina + anda)


def test_os_links_da_caixa_que_anda_mais_que_o_arrasto_e_vai_atras_do_proximo_sao_segurados(monkeypatch, tmp_path):
    # Curso 4, aula 1, regravada às 04:25 de 29/11/2026 (links_fora_da_tela: 2): a caixa da descrição vai até atrás da
    # barra do Próximo e andou 2,7 vezes o arrasto, também com o dedo parado no fim. O 1º link passou direto pela parte
    # à vista; o 2º ficou atrás do Próximo, que contava como à vista, e a rolagem da página, começada dentro da caixa,
    # a andou até o fim sem o dedo nele. Agora a caixa anda pelo tanto medido até cada link ficar no meio da parte
    # livre dela; o último, atrás do Próximo com a caixa no fim, sobe com a página, rolada com o dedo fora da caixa.
    segurados = []
    monkeypatch.setattr(cursos_robo, "endereco_do_link",
                        lambda d, ponto, pausa, ao_falhar=None: segurados.append(ponto) or "https://exemplo.com/x")
    monkeypatch.setattr(cursos_robo, "_abrir_os_links", lambda d, pasta, achados, pausa, vigiar,
                    memoria=False: ([], ""))
    celular, rolagem = CaixaAtrasDoProximo(), cursos_robo.RolagemPorDentro()
    info, porque = cursos_robo._ler_a_aula(celular, str(tmp_path), SEM_ESPERA["pausa"], lambda: "", rolagem)
    assert porque == "" and (info["links"], info["links_fora_da_tela"]) == (2, 0) and len(segurados) == 2
    assert all(y < 2033 for _x, y in segurados) and celular.proibidos == [] and celular.pagina > 0
    # A 1ª rolagem supõe 3 vezes o arrasto (andou menos que o pedido); a 2ª já usa os 2,7 medidos.
    (arrasto, andou), (arrasto_2, andou_2) = rolagem.medidas[:2]
    assert int(arrasto * 2.7) == andou and rolagem.razao == pytest.approx(2.7, abs=0.05)
    assert arrasto == int(393 / 3.0) + 2 and arrasto_2 == int(393 / (andou / arrasto)) + 2
    assert andou_2 == int(arrasto_2 * 2.7)
    assert "\n- [Entrar]\n" in (tmp_path / "texto.txt").read_text(encoding="utf-8")


def test_o_link_da_pagina_e_segurado_de_novo_so_quando_a_pagina_anda(monkeypatch, tmp_path):
    # O link da página, fora da caixa, não muda de lugar quando só a caixa anda: o dedo o segura de novo só depois de
    # a página andar (o mesmo endereço sai depois); os da caixa, uma vez cada.
    segurados = []
    monkeypatch.setattr(cursos_robo, "endereco_do_link",
                        lambda d, ponto, pausa, ao_falhar=None: segurados.append(ponto) or "https://exemplo.com/x")
    monkeypatch.setattr(cursos_robo, "_abrir_os_links", lambda d, pasta, achados, pausa, vigiar,
                    memoria=False: ([], ""))
    celular = CaixaAtrasDoProximo(link_na_pagina=True)
    info, porque = cursos_robo._ler_a_aula(celular, str(tmp_path), SEM_ESPERA["pausa"], lambda: "")
    assert porque == "" and (info["links"], info["links_fora_da_tela"]) == (3, 0) and celular.pagina == 900
    assert [ponto for ponto in segurados if ponto[0] == 300] == [(300, 1304), (300, 404)] and len(segurados) == 4


def test_a_rolagem_da_caixa_mede_quanto_ela_anda_e_nao_conta_a_do_fim_dela():
    # A 1ª rolagem supõe RAZAO_DA_CAIXA; a medida da leitura seguinte vale para a próxima, menos a que chegou ao fim da
    # caixa (ali o texto anda menos que o arrasto pediria).
    class Dedo:
        def __init__(self):
            self.caixa, self.arrastos = 0, []

        def swipe_points(self, pontos, duracao=None):
            self.arrastos.append((pontos[0][1], pontos[-1][1]))
            self.caixa = min(1010, self.caixa + int((pontos[0][1] - pontos[-1][1]) * 2.7))

    dedo, rolagem = Dedo(), cursos_robo.RolagemPorDentro()
    limites, livre = (0, 1378, 1080, 2250), (0, 1378, 1080, 2033)
    # 300 px pedidos: o arrasto de 100 (mais o passo devagar de 2) anda o texto 275.
    assert rolagem.rolar(dedo, _tela_atras_do_proximo(), limites, livre, 300)
    assert rolagem.medir(_tela_atras_do_proximo(caixa=dedo.caixa)) == dedo.caixa == 275
    assert rolagem.razao == pytest.approx(2.7, abs=0.01) and rolagem.medidas == [[102, 275]]
    assert rolagem.medir(_tela_atras_do_proximo(caixa=dedo.caixa)) is None
    # Com a medida, o arrasto dos 540 pedidos é de 200, e o texto anda os 540.
    assert rolagem.rolar(dedo, _tela_atras_do_proximo(caixa=dedo.caixa), limites, livre, 540)
    assert dedo.arrastos[-1][0] - dedo.arrastos[-1][1] == 202
    assert rolagem.medir(_tela_atras_do_proximo(caixa=dedo.caixa)) == 545 and dedo.caixa == 820
    # A caixa chega ao fim (andou 190): a medida fica anotada, e a razão continua a de antes.
    razao = rolagem.razao
    assert rolagem.rolar(dedo, _tela_atras_do_proximo(caixa=dedo.caixa), limites, livre, 540)
    assert rolagem.medir(_tela_atras_do_proximo(caixa=dedo.caixa)) == 190 and dedo.caixa == 1010
    assert rolagem.razao == razao and rolagem.medidas[-1] == [202, 190]
    # Sem lugar para o dedo (a parte livre pequena demais) ou sem nada a andar, nada é arrastado.
    assert not rolagem.rolar(dedo, _tela_atras_do_proximo(), limites, (0, 1900, 1080, 2033), 300)
    assert not rolagem.rolar(dedo, _tela_atras_do_proximo(), limites, livre, 0)


def test_a_pagina_da_aula_rola_com_o_dedo_fora_da_caixa_que_rola_por_dentro():
    # O dedo que começa dentro da caixa da descrição rola a caixa, não a página: com a caixa no lugar de sempre do
    # dedo, ele sai de logo acima dela; sem caixa, do lugar de sempre.
    class Dedo:
        def __init__(self):
            self.arrastos = []

        def swipe_points(self, pontos, duracao=None):
            self.arrastos.append((pontos[0], pontos[-1]))

    dedo = Dedo()
    cursos_robo.rolar_a_pagina_da_aula(dedo, _tela_atras_do_proximo())
    assert dedo.arrastos == [((540, 1338), (540, 436))]
    caixa_rolavel = 'scrollable="true" bounds="[0,1378]'
    sem_caixa = _tela_atras_do_proximo().replace(caixa_rolavel, caixa_rolavel.replace("true", "false"))
    dedo.arrastos = []
    cursos_robo.rolar_a_pagina_da_aula(dedo, sem_caixa)
    assert dedo.arrastos == [((540, 1800), (540, 898))]


def test_a_aula_guardada_diz_quanto_a_caixa_andou_por_arrasto():
    info = {"telas": 3, "linhas": 21, "links": 2, "links_abertos": 2, "documento": None,
            "rolagens_da_caixa": [[131, 353], [145, 391], [146, 266]], "razao_da_caixa": 2.7}
    assert cursos_robo.descrever_a_aula_guardada(info) == ("3 tela(s), 21 linha(s), 2 link(s) (2 aberto(s)), sem "
                                                           "documento, caixa rolada 3 vez(es) (o texto andou 2,7 "
                                                           "vez(es) o arrasto)")


# --- O texto da caixa da descrição que o Chrome dá só até um tanto abaixo da tela (curso 2, aula 57, 01/12/2026) ---

ALTO_DA_PAGINA = ["Curso de teste", "Andamento 10%", "Módulo de teste", "Aula 57 - Título da aula", "Descrição"]


def _tela_com_o_texto_longo(deslocamento=0):
    """
    A página da aula com a descrição numa caixa que rola por dentro, sem link, como a da aula 57 do curso 2: 30 linhas,
    mais do que cabe nela, com o alto da página (5 linhas) em cima e as abas já à vista. O Chrome dá só as linhas da
    caixa de um tanto acima a um tanto abaixo da parte que se vê (de 200 a 1800 px na tela). deslocamento: quanto a
    caixa já rolou.
    """
    def no(classe, limites, texto="", clicavel=False, rolavel=False, ident="", filhos=""):
        x1, y1, x2, y2 = limites
        return (f'<node class="{classe}" text="{texto}" content-desc="" resource-id="{ident}" '
                f'clickable="{str(clicavel).lower()}" scrollable="{str(rolavel).lower()}" '
                f'bounds="[{x1},{y1}][{x2},{y2}]">{filhos}</node>')

    alto = "".join(no("android.widget.TextView", (40, 200 + 60 * vez, 1000, 248 + 60 * vez), texto=texto)
                   for vez, texto in enumerate(ALTO_DA_PAGINA))
    linhas = "".join(no("android.widget.TextView", (60, y, 1000, y + 48), texto=f"Linha {vez + 1:02d} do texto")
                     for vez, y in ((vez, 520 + 60 * vez - deslocamento) for vez in range(30)) if 200 <= y <= 1800)
    caixa = no("android.view.View", (40, 500, 1040, 1500), rolavel=True, filhos=linhas)
    abas = no("android.view.View", (42, 1560, 1038, 1700), ident="trigger-modules",
              filhos=no("android.widget.TextView", (100, 1600, 300, 1650), texto="Módulos"))
    proximo = no("android.widget.Button", (0, 2175, 1080, 2394), texto="Próximo: Aula seguinte", clicavel=True)
    pagina = no("android.webkit.WebView", (0, 120, 1080, 2394), rolavel=True, filhos=alto + caixa + abas + proximo)
    return f"<hierarchy>{pagina}</hierarchy>"


class CaixaDeTextoLongo:
    """
    O Chrome de mentira da tela de _tela_com_o_texto_longo: o arrasto que começa dentro da caixa a anda o mesmo tanto,
    até o fim do texto (FIM); com anda=False, a caixa não rola; com passo, ela anda só esse tanto por arrasto.
    """
    FIM = 840

    def __init__(self, anda=True, passo=None):
        self.deslocamento, self.anda, self.passo, self.arrastos = 0, anda, passo, []

    def dump_hierarchy(self):
        return _tela_com_o_texto_longo(self.deslocamento)

    def screenshot(self):
        from PIL import Image
        return Image.new("RGB", (1080, 2400), (20, 20, 20))

    def swipe_points(self, pontos, duracao=None):
        (x, de), ate = pontos[0], pontos[-1][1]
        self.arrastos.append((de, ate))
        if self.anda and 40 <= x <= 1040 and 500 <= de <= 1500:
            self.deslocamento = max(0, min(self.FIM, self.deslocamento + (self.passo or de - ate)))


def test_o_texto_da_caixa_sem_link_rola_por_dentro_ate_o_fim(monkeypatch, tmp_path):
    # Curso 2, aula 57 (01/12/2026): a descrição, numa caixa que rola por dentro e sem link, veio até o meio: o Chrome
    # dá o texto dela só até um tanto abaixo da tela, e a caixa sem link nunca rolava (as abas já estavam à vista).
    # Agora a caixa com texto embaixo do pé dela rola por dentro até ele acabar dentro dela, e o texto sai inteiro, na
    # ordem, sem repetir o alto da página nem o pedaço que duas leituras mostram.
    monkeypatch.setattr(cursos_robo, "_abrir_os_links", lambda d, pasta, achados, pausa, vigiar,
                        memoria=False: ([], ""))
    celular = CaixaDeTextoLongo()
    info, porque = cursos_robo._ler_a_aula(celular, str(tmp_path), SEM_ESPERA["pausa"], lambda: "")
    assert porque == "" and celular.deslocamento == CaixaDeTextoLongo.FIM
    linhas = (tmp_path / "texto.txt").read_text(encoding="utf-8").splitlines()
    assert linhas == ALTO_DA_PAGINA + [f"Linha {vez:02d} do texto" for vez in range(1, 31)]
    assert all(de > ate for de, ate in celular.arrastos)
    assert (info["rolagens_do_texto"], info["caixas_sem_o_fim"]) == (len(celular.arrastos), 0) == (3, 0)
    assert "3 rolagem(ns) pelo texto da caixa" in cursos_robo.descrever_a_aula_guardada(info)


def test_a_caixa_de_texto_que_nao_rola_fica_contada_sem_o_fim(monkeypatch, tmp_path):
    # A caixa com texto embaixo do pé que não anda com o dedo: a leitura segue com o que o Chrome deu, e o aula.json e
    # o registro contam a caixa sem o fim do texto, para o Claude ver na conferência e mandar a aula de novo.
    monkeypatch.setattr(cursos_robo, "_abrir_os_links", lambda d, pasta, achados, pausa, vigiar,
                        memoria=False: ([], ""))
    celular = CaixaDeTextoLongo(anda=False)
    info, porque = cursos_robo._ler_a_aula(celular, str(tmp_path), SEM_ESPERA["pausa"], lambda: "")
    assert porque == "" and len(celular.arrastos) == 1
    assert (info["rolagens_do_texto"], info["caixas_sem_o_fim"]) == (1, 1)
    assert "1 caixa(s) sem o fim do texto" in cursos_robo.descrever_a_aula_guardada(info)


def test_a_caixa_de_texto_rola_no_maximo_o_limite_de_vezes(monkeypatch, tmp_path):
    # A caixa que anda só um pouco a cada arrasto (o texto não acaba dentro dela) para no limite de rolagens pelo
    # texto e fica contada sem o fim.
    monkeypatch.setattr(cursos_robo, "_abrir_os_links", lambda d, pasta, achados, pausa, vigiar,
                        memoria=False: ([], ""))
    monkeypatch.setattr(cursos_robo, "ROLAGENS_DO_TEXTO_DA_CAIXA", 2)
    celular = CaixaDeTextoLongo(passo=10)
    info, porque = cursos_robo._ler_a_aula(celular, str(tmp_path), SEM_ESPERA["pausa"], lambda: "")
    assert porque == "" and len(celular.arrastos) == 2 and celular.deslocamento == 20
    assert (info["rolagens_do_texto"], info["caixas_sem_o_fim"]) == (2, 1)


def test_juntar_depois_do_alto_nao_repete_o_alto_nem_o_pedaco_das_duas_leituras():
    alto = ["Curso", "Aula 57"]
    primeira = alto + ["a", "b", "c", "d"]
    # A caixa rolada: o começo dela saiu da leitura, e o alto da página continua.
    assert cursos_robo.juntar_depois_do_alto(primeira, alto + ["c", "d", "e", "f"]) == alto + list("abcdef")
    # A mesma leitura, ou só o começo dela, não muda nada.
    assert cursos_robo.juntar_depois_do_alto(primeira, primeira) == primeira
    assert cursos_robo.juntar_depois_do_alto(primeira, alto + ["a"]) == primeira
    # A caixa com o começo dela ainda na leitura e mais texto embaixo.
    assert cursos_robo.juntar_depois_do_alto(primeira, primeira + ["e"]) == primeira + ["e"]
    # Sem o alto em comum (a página rolou), é a junção de sempre.
    assert cursos_robo.juntar_depois_do_alto(primeira, ["c", "d", "e"]) == primeira + ["e"]


def test_o_curso_o_dia_todo_grava_a_qualquer_hora_em_vezes(monkeypatch):
    # P332 1: com o celular só no curso, a madrugada é o dia inteiro, em vezes de até TEMPO_DA_VEZ; a aula que não cabe
    # no resto da vez espera a seguinte. Terminado o curso, volta a madrugada de sempre.
    monkeypatch.setattr(cursos_robo, "CURSO_EM_ANDAMENTO", True)
    monkeypatch.setattr(cursos_robo, "CURSO_O_DIA_TODO", True)
    monkeypatch.setattr(cursos_robo, "_comeco_da_vez", None)
    config, tarde = {"robo_inicio": 0, "robo_fim": 24}, _br("2026-11-28 15:00")
    assert cursos_robo.na_madrugada(config, tarde)
    assert cursos_robo.resto_da_madrugada(config, tarde) == cursos_robo.TEMPO_DA_VEZ
    monkeypatch.setattr(cursos_robo, "_comeco_da_vez", _br("2026-11-28 10:00"))
    assert cursos_robo.resto_da_madrugada(config, tarde) == 3600
    assert cursos_robo.aula_fora_da_madrugada(2 * 3600, config, tarde) == cursos_robo.NAO_CABE
    assert cursos_robo.aula_fora_da_madrugada(30 * 60, config, tarde) == ""
    assert cursos_robo.aula_fora_da_madrugada(7 * 3600, config, tarde) == cursos_robo.MAIOR_QUE_A_MADRUGADA
    monkeypatch.setattr(cursos_robo, "CURSO_EM_ANDAMENTO", False)
    assert not cursos_robo.na_madrugada(config, tarde)


def test_pagina_vazia_reabre_o_chrome_uma_vez_com_o_menu_e_abre_a_aula(monkeypatch, bm):
    # 28/11/2026: o Chrome 158 deixou a "Visualização na Web" vazia para a leitura da tela. Na página vazia, o
    # Menu de acessibilidade é ligado (P333 1), o Chrome é fechado e aberto de novo uma vez, e o endereço vai de novo.
    respostas = [(None, cursos_robo.EM_BRANCO, ""), (cursos_robo.COM_VIDEO, "", "")]
    feitos = []
    monkeypatch.setattr(cursos_robo, "_abrir_pela_barra", lambda d, endereco, pausa: respostas.pop(0))
    monkeypatch.setattr(cursos_robo, "reabrir_o_chrome", lambda d, pausa: feitos.append("reaberto"))
    monkeypatch.setattr(cursos_robo, "menu_do_curso", lambda d, pausa=None: feitos.append("menu"))
    endereco = "https://curso.exemplo/aulas/1"
    assert cursos_robo.ir_para_o_endereco(object(), endereco, pausa=lambda s: None) == (cursos_robo.COM_VIDEO, "")
    assert feitos == ["menu", "reaberto"]
    assert consultar("SELECT resultado, detalhe FROM registro_processos WHERE processo = ?",
                     cursos_robo.PROCESSO_DA_TELA) == (cursos_robo.CHROME_REABERTO, cursos_robo.EM_BRANCO)
    # Vazia de novo depois de reaberto: uma vez só, e a aula não abriu.
    respostas[:] = [(None, cursos_robo.EM_BRANCO, ""), (None, cursos_robo.EM_BRANCO, "")]
    feitos.clear()
    assert cursos_robo.ir_para_o_endereco(object(), endereco, pausa=lambda s: None) == (None, cursos_robo.EM_BRANCO)
    assert feitos == ["menu", "reaberto"]


def test_menu_do_curso_ligado_vai_ao_registro_e_o_ja_ligado_nao(monkeypatch, bm):
    import celular_robo
    respostas = [celular_robo.MENU_LIGADO, celular_robo.MENU_JA_LIGADO, celular_robo.SEM_O_MENU, None]
    monkeypatch.setattr(celular_robo, "ligar_o_menu", lambda d=None: respostas.pop(0))
    monkeypatch.setattr(celular_robo, "leitura_sem_desligar_os_servicos", lambda d: False)
    monkeypatch.setattr(celular_robo, "servicos_rodando", lambda d=None: 1)
    pausas = []
    for esperado in list(respostas):
        assert cursos_robo.menu_do_curso(object(), pausas.append) == esperado
    assert pausas == [cursos_robo.ESPERA_DO_MENU]
    assert consultar("SELECT COUNT(*), SUM(ok) FROM registro_processos WHERE processo = ?",
                     cursos_robo.PROCESSO_DA_TELA) == (4, 2)
    # Sem a chave (ou com o curso terminado), nada é ligado.
    monkeypatch.setattr(celular_robo, "MENU_PARA_O_CURSO", False)
    assert cursos_robo.menu_do_curso(object(), pausas.append) == ""


class AparelhoQueLe:
    """O aparelho de mentira do menu do curso: só conta as leituras da tela."""

    def __init__(self):
        self.leituras = 0

    def dump_hierarchy(self):
        self.leituras += 1
        return "<hierarchy/>"


def test_menu_do_curso_poe_a_leitura_da_tela_sem_desligar_o_menu(monkeypatch, bm):
    # 28/11/2026, 18:03: com o menu ligado, a aula seguiu em branco. A leitura da tela do uiautomator2 desligava o
    # menu (o log do Chrome: ligado, mas nenhum serviço rodando). O menu do curso troca a opção da leitura, lê a
    # tela uma vez para ela reconectar, espera e anota quantos serviços ficaram rodando; já trocada, não mexe.
    import celular_robo
    import registro_processos
    menus = [celular_robo.MENU_JA_LIGADO, celular_robo.MENU_JA_LIGADO, celular_robo.MENU_JA_LIGADO]
    leituras = [True, False, None]
    monkeypatch.setattr(celular_robo, "ligar_o_menu", lambda d=None: menus.pop(0))
    monkeypatch.setattr(celular_robo, "leitura_sem_desligar_os_servicos", lambda d: leituras.pop(0))
    monkeypatch.setattr(celular_robo, "servicos_rodando", lambda d=None: 1)
    aparelho, pausas = AparelhoQueLe(), []
    for _ in range(3):
        assert cursos_robo.menu_do_curso(aparelho, pausas.append) == celular_robo.MENU_JA_LIGADO
    assert aparelho.leituras == 1 and pausas == [cursos_robo.ESPERA_DO_MENU]
    assert [(linha[2], linha[3]) for linha in registro_processos.sequencia(
        "curso", "tela do celular", "2000-01-01 00:00:00")] == [
        (cursos_robo.LEITURA_SEM_DESLIGAR_O_MENU, "a opção do uiautomator2 que deixa o menu rodando (P333 1)"),
        (cursos_robo.SERVICOS_RODANDO, "1"),
        (cursos_robo.LEITURA_DESLIGANDO_O_MENU, "sem a resposta do servidor do uiautomator2")]
    assert consultar("SELECT ok FROM registro_processos WHERE resultado = ?",
                     cursos_robo.SERVICOS_RODANDO) == (1,)
    # O menu que não roda (0 serviços) fica como falha no registro, para o checkup mostrar.
    monkeypatch.setattr(celular_robo, "ligar_o_menu", lambda d=None: celular_robo.MENU_LIGADO)
    monkeypatch.setattr(celular_robo, "leitura_sem_desligar_os_servicos", lambda d: False)
    monkeypatch.setattr(celular_robo, "servicos_rodando", lambda d=None: 0)
    assert cursos_robo.menu_do_curso(aparelho, pausas.append) == celular_robo.MENU_LIGADO
    assert consultar("SELECT detalhe, ok FROM registro_processos WHERE resultado = ? ORDER BY rowid DESC LIMIT 1",
                     cursos_robo.SERVICOS_RODANDO) == ("0", 0)


def test_a_noite_liga_o_menu_de_acessibilidade_antes_de_abrir_a_aula(noite_do_curso, monkeypatch):
    # 28/11/2026: com o Chrome 158, a página do curso só aparece à leitura da tela com um serviço de acessibilidade
    # ligado. A noite liga o Menu de acessibilidade (P333 1) antes do 1º toque, e o registro diz que ligou.
    import celular_robo
    import registro_processos
    _lista_no_mapa(4)
    site = _curso_da_noite()
    toques_antes = []

    def ligar(d=None):
        toques_antes.append(len(site.toques))
        return celular_robo.MENU_LIGADO if len(toques_antes) == 1 else celular_robo.MENU_JA_LIGADO
    monkeypatch.setattr(celular_robo, "ligar_o_menu", ligar)
    leituras = [True]
    monkeypatch.setattr(celular_robo, "leitura_sem_desligar_os_servicos", lambda d: bool(leituras and leituras.pop()))
    monkeypatch.setattr(celular_robo, "servicos_rodando", lambda d=None: 1)
    assert noite_do_curso(site, AjudanteNaHora()).startswith("3 aula(s) gravada(s)")
    assert toques_antes[0] == 0
    assert [(linha[2], linha[3]) for linha in registro_processos.sequencia(
        "curso", "tela do celular", "2000-01-01 00:00:00")] == [
        (celular_robo.MENU_LIGADO, "o Chrome 158 só mostra a página com ele (P333 1)"),
        (cursos_robo.LEITURA_SEM_DESLIGAR_O_MENU, "a opção do uiautomator2 que deixa o menu rodando (P333 1)"),
        (cursos_robo.SERVICOS_RODANDO, "1")]


class ListaComRespostas(ListaQueRolaPorDentro):
    """
    A lista dos comentários com respostas escondidas atrás do "Visualizar respostas" (P347 1; na aula 7 do curso 5, em
    30/11/2026, 3 botões assim): o botão fica no bloco do comentário, embaixo do texto, e o toque nele mostra as
    respostas embaixo do comentário, mais para a direita, e troca o botão pelo "Ocultar respostas". respostas: {número
    do comentário: quantas}; teimosas: os comentários cujas respostas não abrem com o toque; rotulo_como_texto: o botão
    é um nó de texto que aceita toque. ocultados: os toques no "Ocultar respostas" (nunca deve haver).
    """

    def __init__(self, quantos, respostas, teimosas=(), rotulo_como_texto=False, reticencias="", **k):
        self.comentarios, self.respostas, self.com_respostas = quantos, dict(respostas), set()
        self.reticencias = reticencias
        super().__init__(quantos, longos=(), **k)
        self.teimosas, self.rotulo_como_texto = set(teimosas), rotulo_como_texto
        self.ocultados, self.toques_nas_respostas = [], []

    def _linhas(self):
        linhas = []
        for numero in range(self.comentarios):
            linhas.append((numero, None))
            if numero in self.com_respostas:
                linhas += [(numero, vez) for vez in range(self.respostas[numero])]
        return linhas

    @property
    def quantos(self):
        return len(self._linhas())

    @quantos.setter
    def quantos(self, _valor):
        pass

    def _comentario_na_tela(self, vez, y, ver):
        numero, resposta = self._linhas()[vez]
        if resposta is not None:
            corpo = f"Resposta {resposta} ao comentário {numero}."
            return _comentario("EQ", "Equipe", "há 1 mês", corpo if y + 300 <= self.BAIXO else corpo[:12], 280, y, "")
        corpo = f"Comentário {numero} com o texto inteiro."
        botao = ""
        if numero in self.respostas:
            rotulo = "Ocultar respostas" if numero in self.com_respostas else "Visualizar respostas"
            rotulo += self.reticencias
            classe = "widget.TextView" if self.rotulo_como_texto else "widget.Button"
            botao = _no_da_tela(classe, rotulo, (160, y + 240, 460, y + 300), clicavel=True)
        return _no_da_tela("view.View", "", (42, y - 23, 1013, y + 300), filhos=(
            _no_da_tela("widget.TextView", "AB", (73, y, 97, y + 45))
            + _no_da_tela("widget.TextView", f"Pessoa {numero}", (160, y - 23, 460, y + 30))
            + _no_da_tela("widget.TextView", "há 2 meses", (496, y - 18, 660, y + 21))
            + _no_da_tela("widget.TextView", corpo if y + 300 <= self.BAIXO else corpo[:15],
                          (160, y + 24, 1013, y + 230))
            + botao))

    def click(self, x, y):
        for vez, (numero, resposta) in enumerate(self._linhas()):
            alto = self._alto(vez)
            if resposta is None and numero in self.respostas and 160 <= x <= 460 and alto + 240 <= y <= alto + 300:
                self.toques.append((x, y))
                if not self._na_parte_que_se_ve(y):
                    self.fora.append((x, y))
                elif numero in self.com_respostas:
                    self.ocultados.append(numero)
                else:
                    self.toques_nas_respostas.append(numero)
                    if numero not in self.teimosas:
                        self.com_respostas.add(numero)
                return
        super().click(x, y)


@pytest.mark.parametrize("rotulo_como_texto, reticencias", [(False, ""), (True, ""), (False, "..."), (True, "…")])
def test_o_visualizar_respostas_e_tocado_so_para_ler_e_as_respostas_vem_embaixo_do_comentario(tmp_path,
                                                                                             rotulo_como_texto,
                                                                                             reticencias):
    # P347 1 (30/11/2026): na aula 7 do curso 5, 3 comentários tinham as respostas escondidas atrás do "Visualizar
    # respostas", e elas não chegavam ao Claude. O robô toca nele, só para ler, como no "Ver mais": as respostas vêm
    # embaixo do comentário, com a marca da resposta, e o "Ocultar respostas" que fica no lugar nunca é tocado. O
    # rótulo do botão nunca entra no texto do comentário, também quando ele vem como texto. Na aula 7 do curso 5,
    # gravada de novo às 15:57 de 30/11/2026, o rótulo vinha com reticências ("Visualizar respostas..."), e nenhum foi
    # tocado.
    aula = ListaComRespostas(5, {1: 2, 3: 1}, rotulo_como_texto=rotulo_como_texto, reticencias=reticencias,
                             sobra_da_pagina=400)
    feito = cursos_robo._ler_os_comentarios(aula, str(tmp_path), lambda s: None, lambda: "")
    assert feito == (8, "", _numeros(0, 0, respostas=(2, 0)))
    assert aula.toques_nas_respostas == [1, 3] and aula.ocultados == []
    assert aula.fora == [] and aula.proibidos == []
    texto = (tmp_path / "comentarios.txt").read_text(encoding="utf-8")
    assert texto.strip().split("\n\n")[1:] == [
        "Comentário 0 com o texto inteiro.", "Comentário 1 com o texto inteiro.", "↳ Resposta 0 ao comentário 1.",
        "↳ Resposta 1 ao comentário 1.", "Comentário 2 com o texto inteiro.", "Comentário 3 com o texto inteiro.",
        "↳ Resposta 0 ao comentário 3.", "Comentário 4 com o texto inteiro."]
    assert '"Visualizar respostas" abertos: 2; fechados: 0.' in texto and "Ocultar" not in texto
    assert "Botões da aba sem o toque" not in texto


def test_o_visualizar_respostas_que_nao_abre_e_tocado_no_maximo_2_vezes_e_conta_como_fechado(tmp_path):
    aula = ListaComRespostas(4, {1: 2}, teimosas={1}, sobra_da_pagina=400)
    feito = cursos_robo._ler_os_comentarios(aula, str(tmp_path), lambda s: None, lambda: "")
    assert feito == (4, "", _numeros(0, 0, respostas=(0, 1)))
    assert 1 <= len(aula.toques_nas_respostas) <= cursos_robo.TOQUES_POR_RESPOSTAS
    assert aula.fora == [] and aula.proibidos == [] and aula.ocultados == []
    texto = (tmp_path / "comentarios.txt").read_text(encoding="utf-8")
    assert '"Visualizar respostas" abertos: 0; fechados: 1.' in texto


def test_o_visualizar_respostas_atras_da_barra_do_proximo_nao_e_tocado(tmp_path):
    # Com a lista no fim e a página sem como andar, o botão do último comentário fica atrás da barra do Próximo: o toque
    # cairia no Próximo, então ele fica como está e conta como fechado, para o Claude ver na conferência.
    aula = ListaComRespostas(4, {3: 1})
    feito = cursos_robo._ler_os_comentarios(aula, str(tmp_path), lambda s: None, lambda: "")
    assert feito == (4, "", _numeros(0, 0, respostas=(0, 1)))
    assert aula.toques_nas_respostas == [] and aula.fora == [] and aula.proibidos == []


def test_o_visualizar_respostas_nao_conta_como_botao_sem_o_toque_e_acha_o_comentario_dele():
    aula = ListaComRespostas(3, {0: 1})
    tela = aula.dump_hierarchy()
    assert cursos_robo.botoes_sem_toque_dos_comentarios(tela) == set()
    assert [(tipo, dono) for tipo, _caixa, dono in cursos_robo.botoes_das_respostas(tela)] == [
        (cursos_robo.ABRIR_AS_RESPOSTAS, "Comentário 0 com o texto inteiro.")]
    assert cursos_robo.comentarios_da_tela(tela)[0] == "Comentário 0 com o texto inteiro."
    assert cursos_robo._rotulo_das_respostas("Visualizar 3 respostas") == cursos_robo.ABRIR_AS_RESPOSTAS
    assert cursos_robo._rotulo_das_respostas("Ocultar respostas") == cursos_robo.OCULTAR_AS_RESPOSTAS
    assert cursos_robo._rotulo_das_respostas("Ver mais") is None
    assert cursos_robo._rotulo_das_respostas("Responder") is None


def test_as_respostas_abertas_entre_comentarios_ja_lidos_entram_no_lugar_delas():
    # P347 1: o toque no "Visualizar respostas" põe as respostas entre comentários já lidos; a tela seguinte mostra os
    # já lidos com elas no meio, e o comentário cortado no pé da tela vem inteiro: nada se repete.
    lidos = ["Comentário 2.", "Comentário 3.", "Comentário 4 co"]
    novos = ["Comentário 2.", "Comentário 3.", "↳ Resposta ao 3.", "Comentário 4 com o texto inteiro."]
    assert cursos_robo.juntar_os_comentarios(lidos, novos) == [
        "Comentário 2.", "Comentário 3.", "↳ Resposta ao 3.", "Comentário 4 com o texto inteiro."]
    # A resposta empurrou o comentário de baixo para fora da tela: ele continua depois dela.
    assert cursos_robo.juntar_os_comentarios(lidos, novos[:3]) == [
        "Comentário 2.", "Comentário 3.", "↳ Resposta ao 3.", "Comentário 4 co"]
    # Um comentário (não resposta) fora do lugar não entra no meio: fica no fim, como antes.
    assert cursos_robo.juntar_os_comentarios(lidos, ["Comentário 3.", "Outro.", "Comentário 4 co"]) == (
        lidos + ["Comentário 3.", "Outro.", "Comentário 4 co"])


def _tela_de_uma_aula(titulo, proximo):
    """A página de uma aula no Chrome: o título embaixo do player e a barra do Próximo."""
    return ('<hierarchy rotation="0"><node class="android.webkit.WebView" resource-id="" text="" content-desc="" '
            'bounds="[0,267][1080,2394]">'
            f'<node class="android.widget.TextView" resource-id="" clickable="false" text="{titulo}" '
            'content-desc="" bounds="[42,1196][1021,1246]" />'
            '<node class="android.widget.Button" resource-id="" clickable="true" content-desc="" '
            f'text="Próximo: {proximo} Próxima aula:" bounds="[0,2175][1080,2394]" /></node></hierarchy>')


class _CelularNaAula:
    def __init__(self, xml):
        self.xml = xml
        self.toques = []

    def dump_hierarchy(self):
        return self.xml

    def click(self, x, y):
        self.toques.append((x, y))


# Duas aulas de mesmo nome no fim de cada módulo, como no site.
AULAS_COM_NOME_REPETIDO = [{"nome": nome, "aula": str(500 + indice), "modulo": "Módulo"} for indice, nome in
                           enumerate(["Abertura", "Tarefa", "Fim do módulo", "Abertura de novo", "Outra tarefa",
                                      "Fim do módulo"])]


def test_a_vez_que_comeca_com_a_de_antes_na_tela_segue_dela_sem_a_lista(monkeypatch):
    # De 01/12 a 02/12/2026, cada vez nova ia à lista buscar a de antes, já na tela, e a lista, rolada abaixo do módulo
    # dela, não voltava: 84 vezes seguidas na mesma aula.
    monkeypatch.setattr(cursos_robo, "lista_do_curso", lambda posicao, mapa=None: AULAS_COM_NOME_REPETIDO)
    monkeypatch.setattr(cursos_robo, "abrir_pela_lista", lambda *a, **k: pytest.fail("foi buscar a aula na lista"))
    pausados = []
    monkeypatch.setattr(cursos_robo, "pausar_o_que_toca", lambda d, pausa: pausados.append(True))
    d = _CelularNaAula(_tela_de_uma_aula("Outra tarefa", "Fim do módulo"))
    assert cursos_robo._aula_de_antes_na_tela(d, 2, 6, None, lambda segundos: None) == ((2, 5), "")
    assert d.toques == [] and pausados == [True]


def test_a_vez_que_comeca_com_a_da_vez_na_tela_segue_dela_sem_a_lista(monkeypatch):
    # Noite de 03/12/2026: a vez parada pelo código novo deixou a da vez aberta, e cada vez seguinte foi à lista buscar
    # a de antes, de um módulo de cima, sem achá-la. A da vez na tela (pelo título e pelo Próximo com a seguinte) segue
    # dela: a página só sobe até o alto, sem o Próximo nem a lista.
    monkeypatch.setattr(cursos_robo, "lista_do_curso", lambda posicao, mapa=None: AULAS_COM_NOME_REPETIDO)
    monkeypatch.setattr(cursos_robo, "abrir_pela_lista", lambda *a, **k: pytest.fail("foi buscar a aula na lista"))
    monkeypatch.setattr(cursos_robo, "passar_para_a_seguinte", lambda *a, **k: pytest.fail("tocou no Próximo"))
    pausados, subidas = [], []
    monkeypatch.setattr(cursos_robo, "pausar_o_que_toca", lambda d, pausa: pausados.append(True))
    monkeypatch.setattr(cursos_robo, "subir_ate_o_alto", lambda d, aula, pausa: subidas.append(aula["nome"]) or True)
    monkeypatch.setattr(cursos_robo, "_tipo_no_alto", lambda d, pausa, com_video=False: (cursos_robo.SEM_VIDEO, ""))
    d = _CelularNaAula(_tela_de_uma_aula("Abertura de novo", "Outra tarefa"))
    # A 4ª é a da vez: a de antes (a 3ª) não está na tela, a da vez está.
    assert not cursos_robo.a_de_antes_na_tela(d, 2, 4, lambda segundos: None)
    assert cursos_robo.a_da_vez_na_tela(d, 2, 4, lambda segundos: None)
    assert cursos_robo._aula_de_antes_na_tela(d, 2, 4, None, lambda segundos: None) == ((2, 4), "")
    tipo = cursos_robo.abrir_a_aula_da_vez(d, 2, 4, lambda segundos: None, ja_aberta=True)
    assert tipo == (cursos_robo.SEM_VIDEO, "")
    assert d.toques == [] and pausados == [True, True] and subidas == ["Abertura de novo"]
    # O título de outra aula de mesmo Próximo, ou a última do curso (sem a seguinte para conferir), não passam por ela.
    assert not cursos_robo.a_da_vez_na_tela(_CelularNaAula(_tela_de_uma_aula("Tarefa", "Outra tarefa")), 2, 4,
                                            lambda segundos: None)
    assert not cursos_robo.a_da_vez_na_tela(_CelularNaAula(_tela_de_uma_aula("Fim do módulo", "")), 2, 6,
                                            lambda segundos: None)
    # No meio da noite (a aula de antes conhecida), nada muda: a de antes vem pela lista, como antes.
    pedidas = []
    monkeypatch.setattr(cursos_robo, "abrir_pela_lista",
                        lambda d, posicao, numero, pausa, **k: (pedidas.append(numero), (True, ""))[1])
    assert cursos_robo._aula_de_antes_na_tela(d, 2, 4, (2, 1), lambda segundos: None) == ((2, 3), "")
    assert pedidas == [3]


def test_a_aula_de_mesmo_nome_de_outro_modulo_nao_passa_pela_de_antes(monkeypatch):
    monkeypatch.setattr(cursos_robo, "lista_do_curso", lambda posicao, mapa=None: AULAS_COM_NOME_REPETIDO)
    pedidas = []
    monkeypatch.setattr(cursos_robo, "abrir_pela_lista",
                        lambda d, posicao, numero, pausa, **k: (pedidas.append(numero), (True, ""))[1])
    monkeypatch.setattr(cursos_robo, "pausar_o_que_toca", lambda d, pausa: None)
    # Na tela, a 2ª, cujo Próximo é a 3ª, de mesmo nome que a 6ª, a da vez: o título não é o da 5ª, e ela vem pela lista.
    d = _CelularNaAula(_tela_de_uma_aula("Tarefa", "Fim do módulo"))
    assert not cursos_robo.a_de_antes_na_tela(d, 2, 6, lambda segundos: None)
    assert cursos_robo.a_de_antes_na_tela(d, 2, 3, lambda segundos: None)
    assert cursos_robo._aula_de_antes_na_tela(d, 2, 6, None, lambda segundos: None) == ((2, 5), "")
    assert pedidas == [5]


def test_sem_o_proximo_ou_na_1a_aula_a_de_antes_nao_esta_na_tela(monkeypatch):
    monkeypatch.setattr(cursos_robo, "lista_do_curso", lambda posicao, mapa=None: AULAS_COM_NOME_REPETIDO)
    sem_o_proximo = _CelularNaAula(_tela_de_uma_aula("Outra tarefa", "Fim do módulo").replace("Próximo: ", "Ver "))
    assert not cursos_robo.a_de_antes_na_tela(sem_o_proximo, 2, 6, lambda segundos: None)
    assert not cursos_robo.a_de_antes_na_tela(_CelularNaAula(_tela_de_uma_aula("Abertura", "Tarefa")), 2, 1,
                                              lambda segundos: None)


# --- As anotações do Claude no servidor (P354 1) ---

def _notas_cifradas(chave, texto):
    import bz2
    from cryptography.fernet import Fernet
    return Fernet(chave).encrypt(bz2.compress(texto.encode())).decode()


def test_as_anotacoes_do_claude_ficam_no_banco_e_voltam_no_pacote_das_aulas(bm, tmp_path, monkeypatch, capsys):
    # A pasta do Claude some quando a máquina da sessão troca: o lote cifrado fica no banco (que vai no backup) e volta
    # aberto em todo pacote das aulas. O lote que não abre (cortado, outra chave) não troca o que estava.
    import io
    import zipfile
    import registro_privado
    from cryptography.fernet import Fernet
    chave = Fernet.generate_key()
    monkeypatch.setattr(registro_privado, "chave", lambda: chave)
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    cifrado = _notas_cifradas(chave, "## 25:190 (a aula) — ação")
    assert cursos_robo.main(["aulas", "notas", "c25_270", cifrado]) == 0
    assert "Anotações guardadas: 25 letra(s); 1 lote(s) no servidor." in capsys.readouterr().out
    for nome, texto in (("c25_270", cifrado[:-9] + cifrado[-8:]), ("c25_270", _notas_cifradas(Fernet.generate_key(), "x")),
                        ("../fora", cifrado), ("", cifrado), ("c25_270", "")):
        assert cursos_robo.main(["aulas", "notas", nome, texto]) == 2
    guardado = consultar("SELECT nome, cifrado FROM notas_do_claude")
    assert guardado == ("c25_270", cifrado) and "ação" not in guardado[1]
    assert cursos_robo.guardar_as_notas("c25_270", _notas_cifradas(chave, "de novo")) == 7
    with zipfile.ZipFile(io.BytesIO(cursos_robo.pacote_das_aulas())) as pacote:
        assert pacote.read("notas_c25_270.md").decode() == "de novo" and "mapa.json" in pacote.namelist()


# --- Os vídeos do YouTube que as aulas recomendam (P349 1 e P350 1) ---

def _listas_para_os_videos():
    """Os cursos 3 e 1 com a lista das aulas no mapa (30 aulas cada), como os que recomendam os vídeos."""
    for posicao in (3, 1):
        cursos_robo.guardar_a_lista(posicao, [{"modulo": "Módulo", "nome": f"Aula {numero}", "segundos": 60}
                                              for numero in range(1, 31)])


def _lista_cifrada(chave, videos):
    from cryptography.fernet import Fernet
    return Fernet(chave).encrypt(json.dumps({"videos": videos}).encode()).decode()


def test_os_videos_do_youtube_guardados_cifrados_e_conferidos(bm):
    from cryptography.fernet import Fernet
    _listas_para_os_videos()
    chave = Fernet.generate_key()
    videos = [{"endereco": "https://youtu.be/abcdefghijk", "aulas": ["3:23", "3:25", "1:27"]},
              {"endereco": "https://www.youtube.com/shorts/ABCDEFGHIJK", "aulas": ["1:13"]}]
    assert cursos_robo.guardar_os_videos(_lista_cifrada(chave, videos), chave) == 2
    assert [video["aulas"] for video in cursos_robo.videos_recomendados()] == [["3:23", "3:25", "1:27"], ["1:13"]]
    # A lista mandada de novo fica com o que a vez já anotou do mesmo vídeo.
    def gravado(valor):
        valor["videos"][0]["gravado_em"] = "2026-12-19 10:00:00"
    db = cursos_robo.db
    db.atualizar_config(cursos_robo.CHAVE_DOS_VIDEOS, gravado)
    assert cursos_robo.guardar_os_videos(_lista_cifrada(chave, videos[:1]), chave) == 1
    assert cursos_robo.videos_recomendados()[0]["gravado_em"] == "2026-12-19 10:00:00"
    # O que não vale fica de fora, com o porquê fixo, e a lista de antes não muda.
    for errados, porque in [
            ([{"endereco": "https://exemplo.com/video", "aulas": ["3:23"]}], "não é o de um vídeo do YouTube"),
            ([{"endereco": "https://youtu.be/abcdefghijk", "aulas": ["3:20", "12:1"]}], "fora do formato"),
            ([{"endereco": "https://youtu.be/abcdefghijk", "aulas": ["3:99"]}], "não está na lista do curso"),
            ([{"endereco": "https://youtu.be/abcdefghijk", "aulas": []}], "sem a aula"),
            ([videos[0], dict(videos[0])], "repetido"),
            ([], "de 1 a")]:
        with pytest.raises(cursos_robo.VideosRecusados, match=porque):
            cursos_robo.guardar_os_videos(_lista_cifrada(chave, errados), chave)
    with pytest.raises(cursos_robo.VideosRecusados, match="não abre"):
        cursos_robo.guardar_os_videos(_lista_cifrada(Fernet.generate_key(), videos), chave)
    assert len(cursos_robo.videos_recomendados()) == 1


def test_o_tutorial_do_tiktok_entra_na_lista_e_a_vez_o_grava(bm):
    # A aula 5 do curso 38 indica 20 tutoriais, 13 deles no TikTok (28/12/2026): a lista só aceitava os 7 primeiros cursos e o YouTube.
    from cryptography.fernet import Fernet
    cursos_robo.guardar_a_lista(38, [{"modulo": "AULAS", "nome": f"Aula {numero}", "segundos": 60} for numero in range(1, 11)])
    chave = Fernet.generate_key()
    tiktok = {"endereco": "https://www.tiktok.com/@um.editor_br/video/7340706678914092294", "aulas": ["38:5"]}
    youtube = {"endereco": "https://www.youtube.com/watch?v=abcdefghijk", "aulas": ["38:5"]}
    assert cursos_robo.guardar_os_videos(_lista_cifrada(chave, [tiktok, youtube, dict(tiktok, endereco=tiktok["endereco"][:-1] + "9")]), chave) == 3
    # A vez grava os do TikTok na ordem da lista, como os do YouTube (31/12/2026), e a lista só com eles a liga.
    assert cursos_robo.video_por_gravar() == (1, tiktok) and cursos_robo.video_por_gravar(pular=(1,)) == (2, youtube)
    assert cursos_robo.video_por_gravar(pular=(1, 2))[0] == 3
    for endereco in ("https://www.tiktok.com/@um.editor_br", "https://exemplo.com/@um/video/7340706678914092294",
                     "https://www.tiktok.com/@um/video/7340706678914092294/../../x"):
        with pytest.raises(cursos_robo.VideosRecusados, match="nem do TikTok"):
            cursos_robo.guardar_os_videos(_lista_cifrada(chave, [dict(tiktok, endereco=endereco)]), chave)


def test_o_video_que_o_claude_ja_viu_sai_da_fila(bm):
    # Em 1/01/2027, o tutorial sem voz, lido pelas telas da gravação recusada, seguia na fila e parava a vez.
    _videos_na_lista(["https://youtu.be/abcdefghijk", "https://youtube.com/shorts/ABCDEFGHIJK"])
    assert cursos_robo.video_por_gravar()[0] == 1
    assert cursos_robo.conferir_os_videos([1]) == 1
    assert cursos_robo.video_por_gravar()[0] == 2
    # O refazer o devolve à fila.
    assert cursos_robo.conferir_os_videos([1], vistas=False) == 1
    assert cursos_robo.video_por_gravar()[0] == 1


def test_comando_youtube_do_workflow_so_com_a_contagem(bm, monkeypatch, capsys):
    from cryptography.fernet import Fernet
    import registro_privado
    _listas_para_os_videos()
    chave = Fernet.generate_key()
    monkeypatch.setattr(registro_privado, "chave", lambda: chave)
    cifrado = _lista_cifrada(chave, [{"endereco": "https://youtu.be/abcdefghijk", "aulas": ["3:30"]}])
    assert cursos_robo.main(["aulas", "youtube", cifrado]) == 0
    saida = capsys.readouterr().out
    assert saida.strip() == "1 vídeo(s) recomendado(s) guardado(s)." and "youtu" not in saida
    assert cursos_robo.main(["aulas", "youtube", "lixo"]) == 2
    assert capsys.readouterr().out.strip() == ("A lista dos vídeos não foi guardada: o texto não abre com a chave do "
                                               "servidor.")


def test_o_passo_youtube_do_explorar_abre_o_video_sem_tocar_e_guarda_a_tela(bm, monkeypatch):
    from cryptography.fernet import Fernet
    _listas_para_os_videos()
    chave = Fernet.generate_key()
    cursos_robo.guardar_os_videos(_lista_cifrada(chave, [
        {"endereco": "https://youtu.be/abcdefghijk", "aulas": ["3:30"]},
        {"endereco": "https://youtu.be/CwArKw5KQBg", "aulas": ["1:13"]}]), chave)
    escritos, casos, pausas = [], [], []
    monkeypatch.setattr(cursos_robo, "escrever_o_endereco",
                        lambda d, endereco, pausa: (escritos.append(endereco), (True, "", ""))[1])
    monkeypatch.setattr(cursos_robo, "guardar_o_caso", lambda d, motivo, resultado, passo: casos.append(passo))
    monkeypatch.setattr(cursos_robo, "midia_do_chrome", lambda d: {"estado": "tocando", "posicao": 7})
    ok, texto = cursos_robo._passo_do_curso(object(), ["youtube", "2"], pausas.append)
    assert ok and texto == "vídeo 2 aberto: vídeo do Chrome: tocando, em 7 s" and "youtu" not in texto
    assert escritos == ["https://youtu.be/CwArKw5KQBg"] and casos == ["abrir o vídeo do YouTube"]
    assert pausas == [cursos_robo.ESPERA_DO_VIDEO]
    # O celular fica mudo no passo, como nas aulas (o quarto do Rafael).
    assert cursos_robo.toca_aula("curso", "youtube:2")
    assert cursos_robo._passo_do_curso(object(), ["youtube", "3"], pausas.append) == (
        False, "o vídeo vai de 1 a 2 (a ordem da lista)")
    monkeypatch.setattr(cursos_robo, "escrever_o_endereco", lambda d, endereco, pausa: (False, "sem a barra", ""))
    assert cursos_robo._passo_do_curso(object(), ["youtube", "1"], pausas.append) == (
        False, "o endereço do vídeo 1 não foi escrito (sem a barra)")


def _videos_na_lista(enderecos, aula="3:30"):
    """A lista dos vídeos do YouTube guardada como o Claude manda, com os cursos que os recomendam no mapa."""
    from cryptography.fernet import Fernet
    _listas_para_os_videos()
    chave = Fernet.generate_key()
    cursos_robo.guardar_os_videos(_lista_cifrada(chave, [{"endereco": endereco, "aulas": [aula]}
                                                        for endereco in enderecos]), chave)


def test_o_video_da_vez_na_ordem_com_as_tentativas_o_check_e_o_refazer(bm):
    # P349 1: cada vídeo da lista é gravado uma vez, na ordem; o que não fica gravado volta, até 3 vezes, e o Claude o
    # manda gravar de novo (refazer com 99:K) ou marca o check (conferir com 99:K) depois de vê-lo.
    import registro_processos
    youtube = cursos_robo.CURSO_DO_YOUTUBE
    assert cursos_robo.video_por_gravar() is None
    _videos_na_lista(["https://youtu.be/abcdefghijk", "https://youtu.be/CwArKw5KQBg"])
    assert cursos_robo.video_por_gravar()[0] == 1 and cursos_robo.video_por_gravar(pular={1})[0] == 2
    cursos_robo.anotar_a_aula_gravada(youtube, 1)
    assert cursos_robo.video_por_gravar()[0] == 2
    # O ajudante que recusa a gravação (preta ou muda) a devolve à fila, e conta como uma tentativa.
    cursos_robo.desmarcar_a_aula(youtube, 1)
    assert cursos_robo.video_por_gravar()[0] == 1 and cursos_robo.videos_recomendados()[0]["tentativas"] == 1
    # Na 3ª tentativa, o vídeo fica de lado, e o registro diz qual, só com números.
    assert [cursos_robo.anotar_a_tentativa_do_video(1) for _ in range(2)] == [2, 3]
    assert cursos_robo.video_por_gravar()[0] == 2
    de_lado = registro_processos.sequencia("curso", cursos_robo.PROCESSO_DO_VIDEO, "2000-01-01 00:00:00")
    assert [(linha[2], linha[3]) for linha in de_lado] == [("de lado", "vídeo 1 do YouTube: 3 tentativa(s)")]
    # Nenhum curso novo aparece no mapa das aulas.
    assert str(youtube) not in cursos_robo.mapa_das_aulas()["cursos"]
    assert cursos_robo.qual_aula(youtube, 2) == "vídeo 2 do YouTube"
    # O refazer do Claude devolve o vídeo à fila do zero; o conferir marca o check.
    assert cursos_robo.conferir_as_aulas(youtube, [1], vistas=False) == 1
    assert cursos_robo.video_por_gravar()[0] == 1 and "tentativas" not in cursos_robo.videos_recomendados()[0]
    for numero in (1, 2):
        cursos_robo.anotar_a_aula_gravada(youtube, numero)
    assert cursos_robo.video_por_gravar() is None
    assert cursos_robo.conferir_as_aulas(youtube, [1, 2]) == 2
    assert all(video.get("vista_em") for video in cursos_robo.videos_recomendados())
    assert cursos_robo.resumo_dos_videos() == "vídeos do YouTube: 2 de 2 gravado(s), 2 visto(s)"


def test_conferir_e_refazer_os_videos_pelo_workflow_so_com_numeros(bm, capsys):
    _videos_na_lista(["https://youtu.be/abcdefghijk", "https://youtu.be/CwArKw5KQBg"])
    assert cursos_robo.numeros_das_aulas("99:1-2;3:5") == {99: {1, 2}, 3: {5}}
    assert cursos_robo._conferir("99:3", True) == 2
    assert capsys.readouterr().out.strip() == "A lista dos vídeos do YouTube tem 2: o 3 não existe. Nada mudou."
    assert cursos_robo._conferir("99:1-2", True) == 0
    saida = capsys.readouterr().out
    assert "vídeos do YouTube: 2 vídeo(s) marcado(s) como visto(s)" in saida and "youtu" not in saida
    assert saida.strip().endswith("vídeos do YouTube: 0 de 2 gravado(s), 2 visto(s)")
    assert cursos_robo._conferir("99:2", False) == 0
    assert "vídeos do YouTube: 1 vídeo(s) para a vez gravar de novo" in capsys.readouterr().out


def test_o_endereco_do_video_pede_o_comeco_menos_no_short():
    # O YouTube, com a conta do celular, abriria o vídeo já tocado no ponto em que ele parou (o mapa de 19/12/2026).
    comeco = cursos_robo.endereco_do_comeco
    assert comeco("https://youtu.be/abcdefghijk") == "https://youtu.be/abcdefghijk?t=1s"
    assert comeco("https://www.youtube.com/watch?v=abcdefghijk") == "https://www.youtube.com/watch?v=abcdefghijk&t=1s"
    assert comeco("https://youtube.com/shorts/ABCDEFGHIJK") == "https://youtube.com/shorts/ABCDEFGHIJK"
    assert comeco("https://youtu.be/abcdefghijk?t=30") == "https://youtu.be/abcdefghijk?t=30"
    tiktok = "https://www.tiktok.com/@um.editor_br/video/7340706678914092294"
    assert comeco(tiktok) == tiktok


TELA_DO_YOUTUBE = (
    '<hierarchy><node class="android.widget.FrameLayout" bounds="[0,0][1080,2400]">'
    '<node class="android.webkit.WebView" bounds="[0,267][1080,2400]">'
    '<node class="android.view.View" resource-id="movie_player" bounds="[0,393][1080,1002]" clickable="false">'
    '<node class="android.widget.Button" text="TOQUE PARA ATIVAR SOM" content-desc="" bounds="[0,393][664,584]" '
    'clickable="true"/></node>'
    '<node class="android.widget.Button" text="TOQUE PARA ATIVAR SOM" bounds="[0,1500][664,1600]" clickable="true"/>'
    '</node></node></hierarchy>')
TELA_DO_YOUTUBE_COM_SOM = TELA_DO_YOUTUBE.replace("TOQUE PARA ATIVAR SOM", "", 1)


def test_o_aviso_de_som_so_dentro_do_player_do_youtube():
    # O mapa de 19/12/2026: o botão no alto do player, o único toque da P350 1.
    assert cursos_robo.caixa_do_youtube(TELA_DO_YOUTUBE) == [0, 393, 1080, 1002]
    assert cursos_robo.aviso_de_som(TELA_DO_YOUTUBE) == (332, 488)
    # O mesmo texto fora do player não é o aviso; sem o player, também não.
    assert cursos_robo.aviso_de_som(TELA_DO_YOUTUBE_COM_SOM) is None
    assert cursos_robo.aviso_de_som(TELA_DO_YOUTUBE.replace("movie_player", "outro")) is None


class YoutubeNoCelular:
    """O vídeo do YouTube de mentira no Chrome: começa mudo, sem a sessão de mídia, e o aviso de som liga o som."""

    def __init__(self, com_som=False, pausa_depois=False, tela=TELA_DO_YOUTUBE):
        self.com_som, self.tocando, self.pausa_depois, self.tela = com_som, com_som, pausa_depois, tela
        self.toques, self.teclas = [], []

    def dump_hierarchy(self):
        return TELA_DO_YOUTUBE_COM_SOM if self.com_som else self.tela

    def click(self, x, y):
        self.toques.append((x, y))
        self.com_som, self.tocando = True, not self.pausa_depois

    def shell(self, partes):
        saida = ""
        if partes[:2] == ["dumpsys", "media_session"]:
            saida = _sessao_do_chrome(3 if self.tocando else 2, 12) if self.com_som else SEM_SESSOES
        elif partes[:2] == ["input", "keyevent"]:
            self.teclas.append(partes[2])
            self.tocando = self.tocando or partes[2] == "KEYCODE_MEDIA_PLAY"
        return type("Saida", (), {"output": saida})()


def test_o_som_do_video_liga_so_pelo_aviso_de_som():
    # P350 1: no YouTube do Chrome, o único toque é o aviso de som; o que ficou pausado volta pela tecla de mídia.
    mudo = YoutubeNoCelular()
    assert cursos_robo.ligar_o_som(mudo, lambda s: None)
    assert mudo.toques == [(332, 488)] and mudo.teclas == []
    com_som = YoutubeNoCelular(com_som=True)
    assert cursos_robo.ligar_o_som(com_som, lambda s: None) and com_som.toques == []
    pausado = YoutubeNoCelular(pausa_depois=True)
    assert cursos_robo.ligar_o_som(pausado, lambda s: None)
    assert pausado.toques == [(332, 488)] and pausado.teclas == ["KEYCODE_MEDIA_PLAY"]
    # Sem o aviso e sem o som, nada é tocado, e o vídeo não tocou.
    sem_aviso = YoutubeNoCelular(tela="<hierarchy/>")
    assert not cursos_robo.ligar_o_som(sem_aviso, lambda s: None) and sem_aviso.toques == []


def test_o_video_abre_pelo_endereco_com_o_comeco_e_espera_o_player(monkeypatch):
    escritos, calados = [], []
    monkeypatch.setattr(cursos_robo, "calar_o_celular", lambda d: (calados.append(d), (0, 15))[1])
    monkeypatch.setattr(cursos_robo, "escrever_o_endereco",
                        lambda d, endereco, pausa, enter=True: (escritos.append((endereco, enter)), (True, "", ""))[1])
    telas = iter(["<hierarchy/>", TELA_DO_YOUTUBE])
    celular = type("Celular", (), {"dump_hierarchy": lambda self: next(telas)})()
    assert cursos_robo.abrir_o_video(celular, "https://youtu.be/abcdefghijk", lambda s: None) == (
        cursos_robo.COM_VIDEO, "")
    assert escritos == [("https://youtu.be/abcdefghijk?t=1s", True)] and calados == [celular]
    vazio = type("Celular", (), {"dump_hierarchy": lambda self: "<hierarchy/>"})()
    assert cursos_robo.abrir_o_video(vazio, "https://youtu.be/abcdefghijk", lambda s: None) == (
        None, cursos_robo.SEM_O_PLAYER_DO_YOUTUBE)
    monkeypatch.setattr(cursos_robo, "escrever_o_endereco", lambda d, endereco, pausa, enter=True: (False, "sem a barra", ""))
    assert cursos_robo.abrir_o_video(vazio, "https://youtu.be/abcdefghijk", lambda s: None) == (None, "sem a barra")
    # O vídeo começa sozinho: sem o celular mudo, nada é escrito.
    escritos.clear()
    monkeypatch.setattr(cursos_robo, "calar_o_celular", lambda d: None)
    assert cursos_robo.abrir_o_video(vazio, "https://youtu.be/abcdefghijk", lambda s: None) == (
        None, cursos_robo.SEM_O_VOLUME)
    assert escritos == []


def test_o_olho_do_youtube_ve_o_short_em_laco_e_o_video_seguinte():
    assert cursos_robo.OlhoNoYoutube.confere_o_comeco and not cursos_robo.OlhoNaAula.confere_o_comeco
    short = cursos_robo.OlhoNoYoutube()
    for segundos, posicao in ((3, 1), (9, 7), (15, 13), (21, 19)):
        assert short.olhar({"estado": "tocando", "posicao": posicao}, segundos) is None
    # O Short de 20 s recomeça sozinho: a volta até o começo é o fim, mesmo sem a duração.
    assert short.olhar({"estado": "tocando", "posicao": 2}, 24) is None
    assert short.olhar({"estado": "tocando", "posicao": 5}, 27) == "outro vídeo começou"
    # No meio do vídeo longo, a volta pequena do carregamento não conta, nem a que não chega ao começo.
    longo = cursos_robo.OlhoNoYoutube()
    for segundos, posicao in ((3, 300), (6, 303), (9, 299), (12, 280)):
        assert longo.olhar({"estado": "tocando", "posicao": posicao}, segundos) is None
    # O seguinte, da reprodução automática, começa do zero: é o fim.
    assert longo.olhar({"estado": "tocando", "posicao": 1}, 15) is None
    assert longo.olhar({"estado": "tocando", "posicao": 4}, 18) == "outro vídeo começou"


class ShortNoCelular(AulaNoCelular):
    """O Short de mentira: recomeça sozinho do começo, em laço, como no YouTube."""

    def _midia(self):
        if self.comeco is None:
            return SEM_SESSOES
        return _sessao_do_chrome(3, (self.relogio() - self.comeco) % self.dura)


def test_o_short_gravado_ate_recomecar_e_o_video_adiantado_pela_metade(bm, tmp_path):
    # Sem a duração da lista, o Short em laço acaba quando recomeça (com o olho das aulas, a volta de 19 s não
    # contaria, e a gravação seguiria até o limite do gravador).
    tempo = [0.0]
    short = ShortNoCelular(lambda: tempo[0], dura=20, volume=2)
    feito, _destino, _gravadores = _gravar_a_aula(short, tmp_path, tempo, olho_do_video=cursos_robo.OlhoNoYoutube)
    assert feito == (True, True, "outro vídeo começou") and tempo[0] < 40
    # O vídeo que abriu adiantado (o YouTube lembrou onde ele parou) não fica inteiro, também sem a duração.
    tempo = [0.0]
    adiantado = AulaNoCelular(lambda: tempo[0], dura=600, comeca_em=85, volume=2)
    feito, _destino, _gravadores = _gravar_a_aula(adiantado, tmp_path, tempo,
                                                  olho_do_video=cursos_robo.OlhoNoYoutube)
    assert feito == (True, False, f"{cursos_robo.NAO_DO_INICIO} (em 88 s)")


def test_gravar_o_video_liga_as_pecas_do_youtube(monkeypatch):
    pedidos = {}

    def gravar(d, alvo, destino, ir_para_a_aula, tocar, **opcoes):
        pedidos.update(opcoes, antes=opcoes["antes_do_gravador"](d), aberto=ir_para_a_aula(d), tocou=tocar(d))
        return True, True, "o vídeo parou"
    monkeypatch.setattr(cursos_robo, "gravar_a_aula", gravar)
    monkeypatch.setattr(cursos_robo, "escrever_o_video", lambda d, endereco, pausa: (True, endereco))
    monkeypatch.setattr(cursos_robo, "esperar_o_player", lambda d, pausa: (cursos_robo.COM_VIDEO, ""))
    monkeypatch.setattr(cursos_robo, "ligar_o_som", lambda d, pausa: True)
    assert cursos_robo.gravar_o_video(object(), "celular:5555", "video.mkv", "https://youtu.be/abcdefghijk",
                                      pausa=lambda s: None) == (True, True, "o vídeo parou")
    # O endereço vai antes de o gravador ligar, e o player é esperado já gravando (19/12).
    assert pedidos["antes"] == (True, "https://youtu.be/abcdefghijk")
    assert pedidos["aberto"] == (cursos_robo.COM_VIDEO, "") and pedidos["tocou"]
    assert pedidos["olho_do_video"] is cursos_robo.OlhoNoYoutube
    assert pedidos["caixa_do_video"] is cursos_robo.caixa_do_youtube and pedidos["duracao"] is None
    # Só o aviso de som: sem a tela cheia, sem o Reiniciar e sem a conferência da página do curso.
    assert not {"deitar", "endireitar", "reiniciar", "na_aula_certa"} & set(pedidos)


# A página de 31/12/2026: o vídeo com o aviso de som no alto dele; o convite do aplicativo tampa a página, com o
# "Continuar na web" em cima do "Abrir aplicativo"; e a do fim do vídeo, só com o botão de repetir, que não é texto.
TELA_DO_TIKTOK = (
    '<hierarchy><node class="android.widget.FrameLayout" bounds="[0,0][1080,2520]">'
    '<node class="android.webkit.WebView" bounds="[0,267][1080,2394]">'
    '<node class="android.view.View" bounds="[750,290][1015,398]" content-desc="" text="Abrir aplicativo" clickable="true"/>'
    '<node class="android.view.View" resource-id="sharing-main-video-el" bounds="[0,267][1080,1889]" clickable="false">'
    '<node class="android.widget.TextView" text="Cancelar silenciamento" bounds="[133,456][540,550]" clickable="false"/></node>'
    '<node class="android.widget.TextView" text="Aprenda a Cancelar silenciamento no seu vídeo" bounds="[28,1498][892,1592]"/>'
    '<node class="android.widget.TextView" text="Cancelar silenciamento" bounds="[28,2100][500,2200]" clickable="true"/>'
    '</node></node></hierarchy>')
TELA_DO_TIKTOK_SEM_AVISO = TELA_DO_TIKTOK.replace("Cancelar silenciamento", "", 1)
TELA_DO_TIKTOK_COM_O_CONVITE = TELA_DO_TIKTOK.replace(
    '<node class="android.widget.TextView" text="Aprenda',
    '<node class="android.widget.TextView" text="Continuar na web" bounds="[761,330][1018,372]" clickable="false"/>'
    '<node class="android.widget.TextView" text="Aprenda')
ENDERECO_DE_UM_TIKTOK = "https://www.tiktok.com/@um.editor_br/video/7340706678914092294"


def test_os_toques_no_tiktok_sao_so_o_convite_e_o_aviso_de_som():
    assert cursos_robo.caixa_do_tiktok(TELA_DO_TIKTOK) == [0, 267, 1080, 1889]
    assert cursos_robo.toque_do_tiktok(TELA_DO_TIKTOK) == ("Cancelar silenciamento", (336, 503))
    # Com o convite por cima, primeiro ele sai, pelo "Continuar na web", nunca pelo "Abrir aplicativo" de baixo.
    assert cursos_robo.toque_do_tiktok(TELA_DO_TIKTOK_COM_O_CONVITE) == ("Continuar na web", (889, 351))
    # O texto do post que fala dele e o igual fora do vídeo não são o aviso, nem com a página sem o vídeo.
    assert cursos_robo.toque_do_tiktok(TELA_DO_TIKTOK_SEM_AVISO) is None
    assert cursos_robo.toque_do_tiktok(TELA_DO_TIKTOK.replace("sharing-main-video-el", "outro")) is None


class TiktokNoCelular(AulaNoCelular):
    """
    O tutorial do TikTok de mentira no Chrome: com o Enter, a página vem em `demora` s, e o vídeo toca sozinho, mudo e uma vez
    só; sem o som, não há a sessão de mídia do Chrome, e no fim ela some.
    """

    def __init__(self, relogio, dura=45, demora=4, convite=False, **opcoes):
        super().__init__(relogio, dura=dura, **opcoes)
        self.demora, self.convite, self.aberta_em, self.com_som, self.toques = demora, convite, None, False, []

    def shell(self, partes):
        if partes == ["input", "keyevent", "KEYCODE_ENTER"]:
            self.eventos.append("enter")
            self.aberta_em = self.relogio()
        return super().shell(partes)

    def _no_ar(self):
        """Há quantos segundos o vídeo começou, ou None antes da página."""
        if self.aberta_em is None or self.relogio() - self.aberta_em < self.demora:
            return None
        return self.relogio() - self.aberta_em - self.demora

    def _midia(self):
        posicao = self._no_ar()
        if posicao is None or not self.com_som or posicao >= self.dura:
            return SEM_SESSOES
        return _sessao_do_chrome(2 if self.pausada else 3, posicao)

    def dump_hierarchy(self):
        posicao = self._no_ar()
        if posicao is None:
            return "<hierarchy/>"
        if self.convite:
            return TELA_DO_TIKTOK_COM_O_CONVITE
        return TELA_DO_TIKTOK_SEM_AVISO if self.com_som or posicao >= self.dura else TELA_DO_TIKTOK

    def click(self, x, y):
        self.toques.append((x, y))
        if (x, y) == (889, 351):
            self.convite = False
        elif (x, y) == (336, 503) and self._no_ar() < self.dura:
            self.com_som = True


def _gravar_o_tiktok(celular, tmp_path, tempo, monkeypatch):
    """O tutorial gravado pelo gravar_o_video, com o endereço de mentira: (o resultado, a gravação, os gravadores)."""
    original, gravadores = cursos_robo.GravacaoEmFundo, []
    destino = str(tmp_path / "tiktok.mkv")

    def gravacao(*args, **opcoes):
        celular.eventos.append("gravador ligou")
        return original(*args, **opcoes)
    monkeypatch.setattr(cursos_robo, "GravacaoEmFundo", gravacao)

    def escrever(d, endereco, pausa, enter=True):
        celular.eventos.append(f"escrito {endereco[-6:]}")
        if enter:
            cursos_robo.dar_o_enter(d)
        return True, "", ""
    monkeypatch.setattr(cursos_robo, "escrever_o_endereco", escrever)

    def abrir(comando, **opcoes):
        processo = ProcessoDoGravador(comando, **opcoes)
        gravadores.append(processo)
        return processo

    def pausa(segundos):
        tempo[0] += segundos
    feito = cursos_robo.gravar_o_video(celular, "celular:5555", destino, ENDERECO_DE_UM_TIKTOK, pausa=pausa,
                                       relogio=lambda: tempo[0], abrir=abrir, madrugada=lambda: True)
    return feito, destino, gravadores


def test_o_tutorial_do_tiktok_abre_com_o_gravador_ligado(bm, tmp_path, monkeypatch):
    # 31/12/2026: o vídeo do TikTok toca uma vez só e para; gravado depois de aberto, já tinha acabado, e as três
    # gravações do teste saíram mudas. O endereço fica escrito antes, e o Enter vem com o gravador já gravando.
    tempo = [0.0]
    celular = TiktokNoCelular(lambda: tempo[0], volume=2)
    feito, destino, _gravadores = _gravar_o_tiktok(celular, tmp_path, tempo, monkeypatch)
    assert feito == (True, True, "o vídeo parou")
    assert celular.eventos[:5] == ["volume 0", "escrito 092294", "gravador ligou", "volume 8", "enter"]
    # Só o aviso de som, uma vez, e logo que a página abre: o vídeo passa mudo só nos primeiros segundos.
    assert celular.toques == [(336, 503)]
    assert os.path.exists(destino) and tempo[0] < 45 + 60


def test_o_convite_do_aplicativo_do_tiktok_sai_antes_do_aviso_de_som(bm, tmp_path, monkeypatch):
    tempo = [0.0]
    celular = TiktokNoCelular(lambda: tempo[0], volume=2, convite=True)
    feito, _destino, _gravadores = _gravar_o_tiktok(celular, tmp_path, tempo, monkeypatch)
    assert feito == (True, True, "o vídeo parou") and celular.toques == [(889, 351), (336, 503)]
    # A página que não abre não toca em nada, e a que nunca liga o som não conta como gravada.
    tempo = [0.0]
    sem_pagina = TiktokNoCelular(lambda: tempo[0], volume=2, demora=10_000)
    feito, _destino, _gravadores = _gravar_o_tiktok(sem_pagina, tmp_path, tempo, monkeypatch)
    assert feito == (False, False, f"a aula não abriu ({cursos_robo.SEM_O_VIDEO_DO_TIKTOK})") and sem_pagina.toques == []
    tempo = [0.0]
    sem_som = TiktokNoCelular(lambda: tempo[0], volume=2, dura=0)
    feito, _destino, _gravadores = _gravar_o_tiktok(sem_som, tmp_path, tempo, monkeypatch)
    assert feito == (True, False, cursos_robo.NAO_TOCOU)


def test_o_endereco_so_escrito_fica_sem_o_enter(monkeypatch):
    # O Enter do tutorial do TikTok vem só com o gravador ligado; nos outros, logo depois de escrito, como sempre.
    monkeypatch.setattr(cursos_robo, "trazer_o_chrome", lambda d, pausa: "")
    monkeypatch.setattr(cursos_robo, "_fechar_a_folha_do_chrome", lambda d, pausa: "<hierarchy/>")
    monkeypatch.setattr(cursos_robo, "barra_na_tela", lambda tela: {"id": "url_bar", "caixa": [0, 0, 100, 50]})
    monkeypatch.setattr(cursos_robo, "pausar_o_que_toca", lambda d, pausa: True)
    edicao = iter([False, True] * 2)
    monkeypatch.setattr(cursos_robo, "barra_em_edicao", lambda tela: next(edicao))
    monkeypatch.setattr(cursos_robo, "escrever_na_barra", lambda d, endereco, pausa: (True, ""))

    class Celular:
        def __init__(self):
            self.teclas = []

        def dump_hierarchy(self):
            return "<hierarchy/>"

        def click(self, x, y):
            pass

        def shell(self, partes):
            self.teclas.append(partes[-1])
            return type("Saida", (), {"output": ""})()
    celular = Celular()
    assert cursos_robo.escrever_o_endereco(celular, ENDERECO_DE_UM_TIKTOK, lambda s: None, enter=False)[0]
    assert celular.teclas == []
    assert cursos_robo.escrever_o_endereco(celular, ENDERECO_DE_UM_TIKTOK, lambda s: None)[0]
    assert celular.teclas == ["KEYCODE_ENTER"]


def test_o_passo_de_antes_do_gravador_roda_com_ele_desligado(bm, tmp_path, monkeypatch):
    # 19/12: o gravador ligava antes da barra de endereço, e o começo da gravação do 1º vídeo do YouTube levou ao
    # Claude a tela do app que estava na frente e as sugestões da barra do Chrome. O passo de antes do gravador (o
    # endereço escrito) roda com ele desligado, e o player é esperado já gravando.
    tempo = [0.0]
    celular = AulaNoCelular(lambda: tempo[0], dura=60, volume=2)
    original = cursos_robo.GravacaoEmFundo

    def gravacao(*args, **opcoes):
        celular.eventos.append("gravador ligou")
        return original(*args, **opcoes)
    monkeypatch.setattr(cursos_robo, "GravacaoEmFundo", gravacao)

    def escrever(d):
        celular.eventos.append("endereço escrito")
        return True, ""
    feito, destino, _gravadores = _gravar_a_aula(celular, tmp_path, tempo, antes_do_gravador=escrever)
    assert feito == (True, True, "o vídeo parou")
    assert celular.eventos == ["endereço escrito", "gravador ligou", "volume 8", "abriu gravando", "play", "volume 2",
                               "gravador parou"]
    assert os.path.exists(destino)
    # Sem o endereço escrito, o gravador nem liga, e a aula não abriu.
    tempo = [0.0]
    celular = AulaNoCelular(lambda: tempo[0], dura=60, volume=2)
    feito, destino, gravadores = _gravar_a_aula(celular, tmp_path, tempo,
                                                antes_do_gravador=lambda d: (False, "sem a barra"))
    assert feito == (False, False, "a aula não abriu (sem a barra)")
    assert celular.eventos == [] and gravadores == []


def test_a_vez_grava_os_videos_do_youtube_antes_da_aula_seguinte(noite_do_curso, monkeypatch):
    # P349 1: o vídeo que uma aula recomenda é gravado logo depois dela, antes da aula seguinte, e vai ao ajudante
    # como o curso 99 (o vídeo K da lista é a aula K). O que não fica inteiro volta na vez seguinte, e a vez segue.
    from cryptography.fernet import Fernet
    _lista_no_mapa(4)
    # O curso o dia todo: a vez pode começar a qualquer hora.
    monkeypatch.setattr(cursos_robo, "CURSO_O_DIA_TODO", True)
    chave = Fernet.generate_key()
    cursos_robo.guardar_os_videos(_lista_cifrada(chave, [
        {"endereco": "https://youtu.be/abcdefghijk", "aulas": ["4:1"]},
        {"endereco": "https://www.youtube.com/shorts/ABCDEFGHIJK", "aulas": ["4:2"]}]), chave)
    assert cursos_robo.pode_comecar_a_noite()
    gravados = []

    def gravar_o_video(d, alvo, destino, endereco, pausa=None, duracao=None):
        gravados.append(endereco)
        if len(gravados) == 1:
            return True, False, f"{cursos_robo.NAO_DO_INICIO} (em 88 s)"
        with open(destino, "wb") as arquivo:
            arquivo.write(b"video")
        return True, True, "outro vídeo começou"
    monkeypatch.setattr(cursos_robo, "gravar_o_video", gravar_o_video)
    ajudante = AjudanteNaHora()
    resumo = noite_do_curso(_curso_da_noite(), ajudante)
    assert gravados == ["https://youtu.be/abcdefghijk", "https://www.youtube.com/shorts/ABCDEFGHIJK"]
    assert ajudante.lidas[0] == (99, 2, "outro vídeo começou")
    assert noite_do_curso.gravadas == ["Aula um", "Aula dois", "Aula quatro"]
    assert resumo.startswith("3 aula(s) gravada(s)") and ", 1 vídeo(s) do YouTube gravado(s); parou:" in resumo
    assert "youtu" not in resumo
    videos = cursos_robo.videos_recomendados()
    assert videos[0]["tentativas"] == 1 and not videos[0].get("gravado_em") and videos[1]["gravado_em"]
    assert ("pela metade", f"vídeo 1 do YouTube: {cursos_robo.NAO_DO_INICIO} (em 88 s)") in _registro_das_aulas()
    # Na vez seguinte, só o que ficou por gravar: o vídeo 1, gravado inteiro.
    resumo = noite_do_curso(_curso_da_noite(), AjudanteNaHora())
    assert gravados[-1] == "https://youtu.be/abcdefghijk" and len(gravados) == 3
    assert resumo.startswith("0 aula(s) gravada(s)") and "1 vídeo(s) do YouTube gravado(s)" in resumo
    assert cursos_robo.video_por_gravar() is None and not cursos_robo.pode_comecar_a_noite()


def test_a_conferencia_das_gravacoes_mostra_os_videos_do_youtube(bm, monkeypatch, tmp_path, capsys):
    # A pasta do vídeo K da lista é a aula K do curso 99: a conferência a mostra à parte, e o refazer sai com 99:K.
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    _videos_na_lista(["https://youtu.be/abcdefghijk", "https://youtube.com/shorts/ABCDEFGHIJK"])

    def pasta(nome, **info):
        caminho = tmp_path / "aulas" / nome
        caminho.mkdir(parents=True)
        (caminho / "aula.json").write_text(json.dumps(info), encoding="utf-8")
    cursos_robo.anotar_a_aula_gravada(99, 1, _br("2026-12-19 12:00"))
    pasta("20261219-120000-c99-a001", curso=99, aula=1, gravada_em="2026-12-19 12:00:00", segundos=3600,
          palavras=9000, folhas=40, problema="")
    cursos_robo.anotar_a_aula_gravada(99, 2, _br("2026-12-19 13:00"))
    pasta("20261219-130000-c99-a002", curso=99, aula=2, gravada_em="2026-12-19 13:00:00", segundos=30,
          palavras=0, folhas=2, problema="o som saiu mudo")
    feito = cursos_robo.checar_as_gravacoes("2026-12-19")
    assert feito["cursos"] == {99: {"aulas": 2, "pastas": 2, "ok": 1, "refazer": 1, "olhar": 0}}
    assert feito["buracos"] == [] and feito["sem_pasta"] == []
    assert cursos_robo.main(["aulas", "checar", "2026-12-19"]) == 0
    saida = capsys.readouterr().out
    assert "vídeos do YouTube: 2 aula(s) em 2 pasta(s): 1 ok, 1 para refazer, 0 para olhar\n" in saida
    assert "Para refazer: vídeo 2 do YouTube (vídeo, gravada 19/12 13:00): o som saiu mudo" in saida
    assert saida.rstrip().endswith("Para refazer pelo cursos_robo.yml: 99:2") and "youtu." not in saida


# --- A gravação em andamento, vista sem parar (27/12/2026) ---
def test_espiar_a_gravacao_so_le_e_diz_so_numeros(monkeypatch, tmp_path):
    import io
    from datetime import datetime

    from PIL import Image

    import android_virtual as av
    import casos_robo
    import celular_robo
    brutas = tmp_path / "brutas"
    brutas.mkdir()
    (brutas / "20261227-194436.mkv").write_bytes(b"x" * 3_000_000)
    (brutas / "20261227-120000.mkv").write_bytes(b"x")
    (brutas / "20261227-120000.mkv.json").write_text("{}")      # esta já espera o ajudante
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_GRAVACOES", str(brutas))
    monkeypatch.setattr(cursos_robo, "_agora", lambda: datetime(2026, 12, 27, 20, 14, 36, tzinfo=cursos_robo.fuso_horario))
    monkeypatch.setattr(celular_robo, "endereco", lambda: "100.1.2.3:5555")
    tela, comandos = io.BytesIO(), []
    Image.new("RGB", (1080, 2400), (30, 60, 90)).save(tela, "PNG")

    def rodar_no_adb(*partes, timeout=0):
        comandos.append(partes[3:])
        return 0, "5000.00 1.0" if "cat" in partes else (
            "  package=com.shopee.br\n  state=PlaybackState {state=2, position=9, speed=1.0, updated=9}\n  package=com.android.chrome\n"
            "  metadata: size=3, description=O nome da aula, null\n"
            "  state=PlaybackState {state=PLAYING(3), position=0, buffered position=0, speed=0.0, updated=4990000, actions=6}")
    monkeypatch.setattr(av, "_rodar", rodar_no_adb)
    monkeypatch.setattr(av, "_rodar_bytes", lambda *partes, timeout=0: comandos.append(partes[3:]) or (0, tela.getvalue(), b""))
    linhas = cursos_robo.espiar_a_gravacao(pausa=lambda _s: None)
    assert linhas[0] == "gravação: 20261227-194436.mkv, 3 MB, começou há 30 min"
    assert linhas[1] == "sessão do Chrome: estado 3, posição 0 ms, velocidade 0.0, anotada há 10 s"
    assert linhas[-1] == "prints da tela no caso: 3" and "O nome da aula" not in " ".join(linhas)
    assert {comando[0] for comando in comandos} == {"shell", "exec-out"} and not any("input" in comando for comando in comandos)
    (caso,) = casos_robo.casos()
    assert sorted(n for n in os.listdir(os.path.join(casos_robo.PASTA, caso)) if n.endswith(".jpg")) == [
        "agora_1.jpg", "agora_2.jpg", "agora_3.jpg"]
