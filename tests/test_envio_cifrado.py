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
