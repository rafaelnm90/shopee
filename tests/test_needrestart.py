"""
servicos_linux/needrestart_shopee.conf: a atualização automática do Ubuntu não reinicia a gravação de uma aula nem a rodada do
robô no meio, e segue reiniciando os cinco robôs.
"""
import os
import shutil
import subprocess

import pytest

import cursos_robo
import painel_shopee_video

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REGRAS = os.path.join(RAIZ, "servicos_linux", "needrestart_shopee.conf")
# O que o needrestart faz com um arquivo do conf.d dele, e com as regras na mão para cada serviço.
PERL = """our %nrconf = (override_rc => {q(^dbus) => 0}); my $fn = shift @ARGV;
eval do { local(@ARGV, $/) = $fn; <> }; die "erro: $@" if $@;
for my $rc (@ARGV) {
    my $fora = grep { $rc =~ /$_/ && !$nrconf{override_rc}->{$_} } keys %{$nrconf{override_rc}};
    print $rc, " ", ($fora ? "fora" : "reinicia"), "\\n";
}"""


@pytest.mark.skipif(not shutil.which("perl"), reason="sem o perl, a linguagem das regras do needrestart")
def test_a_atualizacao_do_ubuntu_nao_reinicia_a_gravacao_da_aula():
    # Em 24/12/2026, às 6h37, a aula de 4 horas do curso 25 voltou do zero; em 23/12, às 6h43, outra.
    fora = [cursos_robo.UNIDADE_DA_NOITE, cursos_robo.UNIDADE_DO_AJUDANTE, painel_shopee_video.UNIDADE_DO_AJUDANTE_DO_CELULAR,
            f"{painel_shopee_video.UNIDADE_DA_RODADA}-20261224063700"]
    robos = sorted(nome[:-len(".service")] for nome in os.listdir(os.path.dirname(REGRAS)) if nome.endswith(".service"))
    assert len(robos) == 5
    feito = subprocess.run(["perl", "-e", PERL, REGRAS, *(f"{nome}.service" for nome in fora + robos), "dbus.service"],
                           capture_output=True, text=True, timeout=30)
    assert feito.returncode == 0, feito.stderr
    assert dict(linha.split() for linha in feito.stdout.splitlines()) == {
        **{f"{nome}.service": "fora" for nome in fora}, **{f"{nome}.service": "reinicia" for nome in robos}, "dbus.service": "fora"}


def test_o_deploy_e_o_servidor_novo_poem_a_regra_no_lugar():
    for arquivo in (".github/workflows/deploy.yml", "servicos_linux/instalar_servidor.sh"):
        with open(os.path.join(RAIZ, arquivo), encoding="utf-8") as texto:
            assert "needrestart_shopee.conf" in texto.read(), arquivo
