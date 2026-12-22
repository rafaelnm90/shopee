"""
O envio dos pacotes cifrados (cursos_robo.yml e casos_robo.yml): o texto cifrado é aleatório e, por acaso, pode
parecer a chave de algum serviço, e a proteção de envio do GitHub recusa o envio (GH013). O workflow cifra de novo
(a cifra tem um vetor aleatório a cada vez) e envia de novo, até 5 vezes, num commit só; outra falha para na hora.
"""
import os
import subprocess
from pathlib import Path

import pytest
import yaml

RAIZ = Path(__file__).resolve().parent.parent

# O que o servidor falso responde a cada pedido do workflow, e o ramo e o arquivo de cada um.
FLUXOS = {
    "cursos_robo.yml": ("aulas-curso", "ultima_aula.txt", "20261213-040818-c07-a031",
                        'contar) echo 3;; tem-lista) echo 1;; ultima) echo 20261213-040818-c07-a031;;'),
    "casos_robo.yml": ("casos-robo", "ultimo_caso.txt", "20261213-101500-flow",
                       'contar) echo 2;; ultimo) echo 20261213-101500-flow;;'),
}


def _envio(arquivo, remoto):
    """O trecho do workflow do `git init -q ramo` em diante, com o servidor e o remoto falsos."""
    fluxo = yaml.safe_load((RAIZ / ".github" / "workflows" / arquivo).read_text(encoding="utf-8"))
    run = next(passo["run"] for trabalho in fluxo["jobs"].values() for passo in trabalho["steps"] if "run" in passo)
    corpo = run[run.index("git init -q ramo"):]
    linha_do_remoto = next(linha for linha in corpo.splitlines() if "git remote add origin" in linha)
    corpo = corpo.replace(linha_do_remoto, 'git remote add origin "$REMOTO"')
    respostas = FLUXOS[arquivo][3]
    return ("set -euo pipefail\nACAO=exportar\n"
            f"REMOTO='{remoto}'\n"
            "servidor() {\n  case \"$1\" in\n    " + respostas + "\n"
            "    cifrado*) echo \"gAAAAA$RANDOM$RANDOM$RANDOM\";;\n  esac\n}\n" + corpo)


def _remoto(pasta, recusas, motivo="GH013: Repository rule violations found"):
    """Um remoto local que recusa os primeiros envios com o motivo dado."""
    remoto = pasta / "remoto.git"
    subprocess.run(["git", "init", "-q", "--bare", str(remoto)], check=True)
    conta = pasta / "conta"
    gancho = remoto / "hooks" / "pre-receive"
    gancho.write_text(f"""#!/bin/bash
CONTA=$(cat '{conta}' 2>/dev/null || echo 0)
CONTA=$((CONTA+1)); echo $CONTA > '{conta}'
if [ $CONTA -le {recusas} ]; then echo "error: {motivo}" >&2; exit 1; fi
exit 0
""")
    gancho.chmod(0o755)
    return remoto


def _rodar(pasta, script):
    caminho = pasta / "envio.sh"
    caminho.write_text(script)
    ambiente = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
    return subprocess.run(["bash", str(caminho)], cwd=pasta, capture_output=True, text=True, env=ambiente,
                          timeout=120)


@pytest.mark.parametrize("arquivo", sorted(FLUXOS))
def test_o_falso_segredo_cifra_de_novo_e_envia_num_commit_so(arquivo, tmp_path):
    ramo, nome, ultimo, _ = FLUXOS[arquivo]
    remoto = _remoto(tmp_path, recusas=2)
    saida = _rodar(tmp_path, _envio(arquivo, remoto))
    assert saida.returncode == 0, saida.stdout + saida.stderr
    assert saida.stdout.count("achou um falso segredo no texto cifrado") == 2
    assert "✅" in saida.stdout
    commits = subprocess.run(["git", "--git-dir", str(remoto), "rev-list", "--count", ramo],
                             capture_output=True, text=True, check=True).stdout.strip()
    assert commits == "1"
    guardado = subprocess.run(["git", "--git-dir", str(remoto), "show", f"{ramo}:{nome}"],
                              capture_output=True, text=True, check=True).stdout.strip()
    assert guardado == ultimo


@pytest.mark.parametrize("arquivo", sorted(FLUXOS))
def test_cinco_falsos_segredos_seguidos_param_com_erro(arquivo, tmp_path):
    remoto = _remoto(tmp_path, recusas=99)
    saida = _rodar(tmp_path, _envio(arquivo, remoto))
    assert saida.returncode == 1
    assert saida.stdout.count("achou um falso segredo no texto cifrado") == 5
    assert "pareceu um segredo em 5 tentativas seguidas" in saida.stdout


@pytest.mark.parametrize("arquivo", sorted(FLUXOS))
def test_outra_falha_no_envio_para_sem_cifrar_de_novo(arquivo, tmp_path):
    remoto = _remoto(tmp_path, recusas=99, motivo="sem permissão")
    saida = _rodar(tmp_path, _envio(arquivo, remoto))
    assert saida.returncode == 1
    assert "achou um falso segredo" not in saida.stdout
    assert "não foi a proteção de envio" in saida.stdout


def _edicao_do_claude(acao, remoto, pasta, pedaco=""):
    """O workflow edicao_claude.yml do `git init -q ramo` em diante, com o servidor e o remoto falsos (com `pedaco`,
    o tamanho de cada pedaço do pacote no lugar dos 45 MB, para o teste ver o pacote em vários pedaços)."""
    fluxo = yaml.safe_load((RAIZ / ".github" / "workflows" / "edicao_claude.yml").read_text(encoding="utf-8"))
    run = next(passo["run"] for trabalho in fluxo["jobs"].values() for passo in trabalho["steps"] if "run" in passo)
    corpo = run[run.index("git init -q ramo"):]
    linha_do_remoto = next(linha for linha in corpo.splitlines() if "git remote add origin" in linha)
    corpo = corpo.replace(linha_do_remoto, 'git remote add origin "$REMOTO"')
    if pedaco:
        assert corpo.count("split -b 45m ") == 1
        corpo = corpo.replace("split -b 45m ", f"split -b {pedaco} ")
    return (f"set -euo pipefail\nACAO={acao}\nREMOTO='{remoto}'\n"
            "servidor() {\n  case \"$1\" in\n"
            "    contar) echo 2;;\n    faxina) echo 0;;\n"
            "    cifrado*) echo \"gAAAAA$RANDOM$RANDOM$RANDOM\";;\n"
            f"    'receber -') cat > '{pasta}/recebido'; "
            "echo 'Editados recebidos: 1; recusados: 0; sem quem espere: 0.';;\n"
            "    teste) echo '✅ Teste guardado: 1 vídeo(s) esperando a edição do Claude.'; "
            "echo 'linha do servidor com o produto';;\n"
            "    amostra) echo 'linha do servidor com o produto'; "
            "echo 'Amostras do teste no privado: 1; ainda esperando o editado: 0; falhas: 0.';;\n"
            "  esac\n}\n"
            # O aviso no PR de avisos (a chamada na hora, P426 1): aqui, só a linha do que iria ao PR.
            "avisar() { echo \"AVISO NO PR: $1\"; }\n" + corpo)


def _pasta_nova(tmp_path, nome):
    """Cada rodada do workflow numa máquina nova, como no GitHub."""
    pasta = tmp_path / nome
    pasta.mkdir()
    return pasta


def test_a_edicao_do_claude_vai_num_commit_so_e_volta_pela_entrada_do_servidor(tmp_path):
    # P421 1: os vídeos que esperam a edição do Claude vão cifrados ao ramo videos-para-o-claude, num commit só, com o
    # falso segredo cifrado de novo; os editados voltam pelo ramo videos-editados, entram no servidor pela entrada
    # padrão, e o ramo sai.
    remoto = _remoto(tmp_path, recusas=1)
    saida = _rodar(tmp_path, _edicao_do_claude("exportar", remoto, tmp_path))
    assert saida.returncode == 0, saida.stdout + saida.stderr
    assert saida.stdout.count("achou um falso segredo no texto cifrado") == 1 and "✅" in saida.stdout
    commits = subprocess.run(["git", "--git-dir", str(remoto), "rev-list", "--count", "videos-para-o-claude"],
                             capture_output=True, text=True, check=True).stdout.strip()
    assert commits == "1"
    arquivos = subprocess.run(["git", "--git-dir", str(remoto), "ls-tree", "--name-only", "videos-para-o-claude"],
                              capture_output=True, text=True, check=True).stdout.split()
    assert arquivos == ["README.md", "videos.zip.cifrado.00"]
    # A volta: o Claude sobe o pacote ao ramo videos-editados (aqui, um clone local faz o papel dele).
    clone = tmp_path / "claude"
    subprocess.run(["git", "init", "-q", str(clone)], check=True)
    (clone / "editados.zip.cifrado").write_text("gAAAAAeditados")
    ambiente = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
    for comando in (["checkout", "-q", "--orphan", "videos-editados"], ["add", "editados.zip.cifrado"],
                    ["-c", "user.name=c", "-c", "user.email=c@c", "commit", "-q", "-m", "editados"],
                    ["push", "-q", str(remoto), "videos-editados"]):
        subprocess.run(["git", "-C", str(clone)] + comando, check=True, env=ambiente)
    saida = _rodar(_pasta_nova(tmp_path, "receber"), _edicao_do_claude("receber", remoto, tmp_path))
    assert saida.returncode == 0, saida.stdout + saida.stderr
    assert "Editados recebidos: 1; recusados: 0; sem quem espere: 0." in saida.stdout
    assert (tmp_path / "recebido").read_text().strip() == "gAAAAAeditados"
    ramos = subprocess.run(["git", "--git-dir", str(remoto), "branch", "--list"], capture_output=True, text=True,
                           check=True).stdout
    assert "videos-editados" not in ramos and "videos-para-o-claude" in ramos
    # Sem o ramo, nada a receber; o apagar tira o ramo de ida.
    saida = _rodar(_pasta_nova(tmp_path, "receber_de_novo"), _edicao_do_claude("receber", remoto, tmp_path))
    assert saida.returncode == 0 and "Nada para receber" in saida.stdout
    saida = _rodar(_pasta_nova(tmp_path, "apagar"), _edicao_do_claude("apagar", remoto, tmp_path))
    assert saida.returncode == 0 and "apagado" in saida.stdout
    ramos = subprocess.run(["git", "--git-dir", str(remoto), "branch", "--list"], capture_output=True, text=True,
                           check=True).stdout
    assert "videos-para-o-claude" not in ramos


def test_o_pacote_grande_vai_e_volta_em_pedacos(tmp_path):
    # P428 1: o vídeo que o Rafael manda ao bot pode passar do que o GitHub aceita num arquivo. O pacote vai ao ramo
    # em pedaços (videos.zip.cifrado.00, .01...), que o Claude junta na ordem dos nomes, e os editados podem voltar
    # do mesmo jeito (editados.zip.cifrado.00, .01...), que o receber junta antes de mandar ao servidor.
    remoto = _remoto(tmp_path, recusas=0)
    saida = _rodar(_pasta_nova(tmp_path, "exportar"), _edicao_do_claude("exportar", remoto, tmp_path, pedaco="8"))
    assert saida.returncode == 0, saida.stdout + saida.stderr
    arquivos = subprocess.run(["git", "--git-dir", str(remoto), "ls-tree", "--name-only", "videos-para-o-claude"],
                              capture_output=True, text=True, check=True).stdout.split()
    pedacos = [nome for nome in arquivos if nome.startswith("videos.zip.cifrado.")]
    assert len(pedacos) >= 2 and pedacos == sorted(pedacos) and "videos.zip.cifrado" not in arquivos
    juntado = "".join(subprocess.run(["git", "--git-dir", str(remoto), "show", f"videos-para-o-claude:{nome}"],
                                     capture_output=True, text=True, check=True).stdout for nome in pedacos)
    assert juntado.startswith("gAAAAA") and juntado.strip()[6:].isdigit()
    # A volta em pedaços, fora da ordem em que foram escritos: o receber junta pela ordem dos nomes.
    clone = tmp_path / "claude"
    subprocess.run(["git", "init", "-q", str(clone)], check=True)
    for nome, texto in (("editados.zip.cifrado.01", "-parte2"), ("editados.zip.cifrado.00", "gAAAAAparte1"),
                        ("editados.zip.cifrado.02", "-parte3")):
        (clone / nome).write_text(texto)
    ambiente = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
    for comando in (["checkout", "-q", "--orphan", "videos-editados"], ["add", "-A", "."],
                    ["-c", "user.name=c", "-c", "user.email=c@c", "commit", "-q", "-m", "editados"],
                    ["push", "-q", str(remoto), "videos-editados"]):
        subprocess.run(["git", "-C", str(clone)] + comando, check=True, env=ambiente)
    saida = _rodar(_pasta_nova(tmp_path, "receber"), _edicao_do_claude("receber", remoto, tmp_path))
    assert saida.returncode == 0, saida.stdout + saida.stderr
    assert (tmp_path / "recebido").read_text() == "gAAAAAparte1-parte2-parte3"
    ramos = subprocess.run(["git", "--git-dir", str(remoto), "branch", "--list"], capture_output=True, text=True,
                           check=True).stdout
    assert "videos-editados" not in ramos


def test_o_teste_do_caminho_mostra_so_as_contagens_no_log(tmp_path):
    # P424 1: o teste guarda o vídeo do Flow como se esperasse a edição, e a amostra manda o vídeo ao privado do
    # Rafael. O log do Actions é público: só a linha das contagens de cada ação, nunca o resto da saída do servidor.
    remoto = _remoto(tmp_path, recusas=0)
    for acao, linha in (("teste", "✅ Teste guardado: 1 vídeo(s) esperando a edição do Claude."),
                        ("amostra", "Amostras do teste no privado: 1; ainda esperando o editado: 0; falhas: 0.")):
        saida = _rodar(_pasta_nova(tmp_path, acao), _edicao_do_claude(acao, remoto, tmp_path))
        assert saida.returncode == 0, saida.stdout + saida.stderr
        assert linha in saida.stdout and "com o produto" not in saida.stdout
    fluxo = yaml.safe_load((RAIZ / ".github" / "workflows" / "edicao_claude.yml").read_text(encoding="utf-8"))
    gatilho = fluxo.get("on") or fluxo.get(True)   # o YAML lê o "on:" como True
    assert {"teste", "amostra"} <= set(gatilho["workflow_dispatch"]["inputs"]["acao"]["options"])


def test_a_chamada_exporta_e_deixa_o_aviso_so_com_a_contagem(tmp_path):
    # P426 1: o servidor dispara o edicao_claude.yml com a ação chamar quando guarda um vídeo novo; o workflow exporta
    # como o exportar e, com vídeo exportado, deixa no PR de avisos o aviso que acorda o Claude, só com a contagem. O
    # exportar à mão não avisa, e o testar-chamada só deixa o aviso de teste.
    remoto = _remoto(tmp_path, recusas=0)
    saida = _rodar(_pasta_nova(tmp_path, "chamar"), _edicao_do_claude("chamar", remoto, tmp_path))
    assert saida.returncode == 0, saida.stdout + saida.stderr
    avisos = [linha for linha in saida.stdout.splitlines() if linha.startswith("AVISO NO PR:")]
    assert avisos == ["AVISO NO PR: 🎬 2 vídeo(s) esperando a edição do Claude (aviso automático do servidor, "
                      "P426 1)."]
    saida = _rodar(_pasta_nova(tmp_path, "exportar"), _edicao_do_claude("exportar", remoto, tmp_path))
    assert saida.returncode == 0 and "AVISO NO PR" not in saida.stdout
    saida = _rodar(_pasta_nova(tmp_path, "testar"), _edicao_do_claude("testar-chamada", remoto, tmp_path))
    assert saida.returncode == 0 and saida.stdout.count("AVISO NO PR: 🔔 Teste da chamada na hora") == 1
    # O "volta N" do Rafael a uma mudança do Claude (P449 1): só o aviso, sem o texto dele.
    saida = _rodar(_pasta_nova(tmp_path, "resposta"), _edicao_do_claude("resposta", remoto, tmp_path))
    assert saida.returncode == 0 and saida.stdout.count("AVISO NO PR: 🔔 O Rafael respondeu a uma mudança") == 1
    fluxo = yaml.safe_load((RAIZ / ".github" / "workflows" / "edicao_claude.yml").read_text(encoding="utf-8"))
    gatilho = fluxo.get("on") or fluxo.get(True)
    assert {"chamar", "testar-chamada", "resposta"} <= set(gatilho["workflow_dispatch"]["inputs"]["acao"]["options"])
    assert fluxo["permissions"].get("pull-requests") == "write"
