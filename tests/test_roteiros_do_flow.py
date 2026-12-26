"""Os roteiros da propaganda de TV que o robô pede ao Google Flow (roteiros_do_flow.py): o sorteio e o pedido de cada um."""
import random

import pytest

import flow_shopee_video as flow
import roteiros_do_flow as r

NOVOS = [chave for chave in r.ROTEIROS if chave != r.DE_SEMPRE]
FALA = "Vestido soltinho, de alcinha, para o calor. Garanta o seu."


def _variacao(roteiro="de_perto", **campos):
    luz = {} if roteiro in r.COM_A_LUZ_DELE else {"luz": "tarde"}
    return dict({"roteiro": roteiro, "voz": "mulher_calma", "trilha": "violao", **luz}, **campos)


def test_o_roteiro_de_sempre_tem_o_pedido_que_tinha():
    # O Rafael (25/12/2026, 12h45): "não quero que mude o que a gente estava fazendo com o prompt daquele vídeo".
    for variacao in (None, {}, {"roteiro": r.DE_SEMPRE}, {"roteiro": r.STORYBOARD}, {"roteiro": "outro"}):
        assert not r.muda(variacao)
        assert r.no_pedido_da_foto(flow.PEDIDO_DA_PROPAGANDA, variacao, 10) == flow.PEDIDO_DA_PROPAGANDA
        assert r.no_pedido_da_pessoa(flow.PEDIDO_DA_PROPAGANDA_PELA_IMAGEM, variacao, 10) == flow.PEDIDO_DA_PROPAGANDA_PELA_IMAGEM
    assert flow.PEDIDO_DA_PROPAGANDA.count(r.PLANOS_DE_SEMPRE) == 1
    assert "a revelação do produto" in flow.PEDIDO_DA_PROPAGANDA and "Escreva no pedido: premium TV commercial" in flow.PEDIDO_DA_PROPAGANDA


def test_o_sorteio_nao_repete_o_que_saiu_ha_pouco(monkeypatch):
    sorteio, ultimas = random.Random(8), []
    for _ in range(300):
        variacao = r.sortear(ultimas, sorteio)
        if r.muda(variacao):
            assert variacao["voz"] in r.VOZES and variacao["trilha"] in r.TRILHAS
            assert ("luzes" in variacao) != (variacao["roteiro"] in r.COM_A_LUZ_DELE)
            for luz in variacao.get("luzes", ()):
                assert luz not in [ultima.get("luz") for ultima in ultimas[-r.SEM_REPETIR["luz"]:]]
        else:
            assert variacao in ({"roteiro": r.DE_SEMPRE}, {"roteiro": r.STORYBOARD})
        for parte in ("roteiro", "voz", "trilha"):
            recentes = [ultima.get(parte) for ultima in ultimas[-r.SEM_REPETIR[parte]:]]
            assert parte not in variacao or variacao[parte] not in recentes
        ultimas.append(r.com_a_luz(variacao, ""))
    # O do Reel entra com os outros (P471 1, 25/12/2026); fora do sorteio, ele não sai.
    assert {variacao["roteiro"] for variacao in ultimas} == {*r.ROTEIROS, r.STORYBOARD} and len(r.nomes()) == len(r.ROTEIROS)
    assert {variacao.get("luz") for variacao in ultimas} >= set(r.LUZES)
    monkeypatch.setattr(r, "STORYBOARD_NO_SORTEIO", False)
    assert r.STORYBOARD not in {r.sortear((), sorteio)["roteiro"] for _ in range(80)} and len(r.nomes()) == len(r.ROTEIROS) - 1


@pytest.mark.parametrize("roteiro", NOVOS)
def test_cada_roteiro_novo_leva_os_planos_dele_no_pedido_a_ia(roteiro):
    variacao = dict(_variacao(roteiro), **({} if roteiro in r.COM_A_LUZ_DELE else {"luzes": ["noite", "clara"]}))
    da_foto = r.no_pedido_da_foto(flow.PEDIDO_DA_PROPAGANDA, variacao, 10)
    pronto = da_foto.format(nome="Vestido", proibidos="")
    assert r.ROTEIROS[roteiro]["foto"] in pronto and r.PLANOS_DE_SEMPRE not in pronto
    # Quantos planos e que cortes, só o roteiro diz: com o "2 ou 3 com cortes limpos" antes, a IA pedia "3 clean cuts" no dia que passa.
    assert "2 ou 3 planos" not in pronto and "feito por IA: com luz de estúdio ou de cena" in pronto
    # As regras de sempre continuam; as frases que enchiam o pedido, não: o servidor as põe, curtas.
    for trecho in ("idêntico ao da foto em todos os planos", "nenhum plano só de cenário", "serve", "letras_no_produto",
                   "2 frases curtas com até 10 palavras ao todo", "Sem a fala do locutor"):
        assert trecho in pronto, trecho
    assert "shot on a cinema camera" not in pronto and "Escreva no pedido" not in pronto and "Portuguese diction" not in pronto
    com_luz = roteiro not in r.COM_A_LUZ_DELE
    assert ('"noite" (noite aconchegante), "clara" (tudo claro)' in pronto) == com_luz == ('"luz": "..."' in pronto)
    da_pessoa = r.no_pedido_da_pessoa(flow.PEDIDO_DA_PROPAGANDA_PELA_IMAGEM, variacao, 10)
    pronto = da_pessoa.format(nome="Vestido", quem="a pessoa da imagem", em_cada_plano=", com ela")
    assert r.ROTEIROS[roteiro]["pessoa"] in pronto and r.FIM_DO_ROTEIRO in pronto
    assert "2 ou 3" not in pronto and "feito por IA: com luz de comercial" in pronto
    assert "a mesma pessoa da imagem em todos os planos" in pronto
    assert pronto.index(r.ROTEIROS[roteiro]["pessoa"]) < pronto.index(r.RESPONDA) and '"luz"' not in pronto


@pytest.mark.parametrize("roteiro", NOVOS)
@pytest.mark.parametrize("pessoa, no_corpo", [(False, False), (True, False), (True, True)])
def test_o_pedido_ao_flow_cabe_e_o_que_passa_sai_dos_planos(roteiro, pessoa, no_corpo):
    # O pedido guarda 1.000 letras, e as frases de sempre enchiam mais de 700: aos planos sobrava pouco.
    fala = "Vestido soltinho, de alcinha, bem fresco para o calor. Garanta já o seu."
    planos = "Slow dolly over the floral print, " * 40 + f'the announcer says "{fala}"'
    pedido = r.prompt(planos, fala, _variacao(roteiro), pessoa, no_corpo)
    assert len(pedido) <= flow.LETRAS_DO_PROMPT and pedido.index(r.ROTEIROS[roteiro]["ingles"]) >= 330
    assert pedido.count(f'"{fala}"') == 1 and pedido.endswith(r.SEM_TEXTO + ".")
    assert (r.NO_CORPO if no_corpo else r.O_PRODUTO) in pedido and (r.BOCA_FECHADA if pessoa else r.NINGUEM_FALA) in pedido
    assert "warm calm female voice" in pedido and "Music: soft acoustic guitar" in pedido
    assert ("Light: golden late-afternoon sun" in pedido) == (roteiro not in r.COM_A_LUZ_DELE)
    # Os planos curtos vão inteiros, e o texto entre aspas não vira letra no vídeo.
    curto = r.prompt('Close-up of the print with "Garanta" written on it.', fala, _variacao(roteiro))
    assert curto.startswith("Close-up of the print with written on it. ") and curto.count('"') == 2


def test_a_luz_serve_dentro_e_fora_de_casa():
    # O vestido na praia saía com a luz "through a window": a luz diz como é, nunca de onde vem.
    assert not [luz for luz, (_, ingles) in r.LUZES.items() if "window" in ingles]


def test_a_luz_e_a_que_a_ia_escolheu_entre_as_sorteadas():
    variacao = {"roteiro": "de_perto", "luzes": ["noite", "clara"], "voz": "homem_grave", "trilha": "pop"}
    assert r.com_a_luz(variacao, " Clara ") == {"roteiro": "de_perto", "luz": "clara", "voz": "homem_grave", "trilha": "pop"}
    # A que ela inventa, ou a que saiu há pouco, dá lugar à primeira das sorteadas.
    assert r.com_a_luz(variacao, "manha")["luz"] == r.com_a_luz(variacao, None)["luz"] == "noite"
    assert r.com_a_luz({"roteiro": r.DE_SEMPRE}, "manha") == {"roteiro": r.DE_SEMPRE} and r.com_a_luz(None, "manha") is None
    assert r.luz_da_imagem(_variacao()) == ", golden late-afternoon sun, long shadows"
    assert r.luz_da_imagem(_variacao("o_dia_passa")) == r.luz_da_imagem(None) == r.luz_da_imagem({"roteiro": r.DE_SEMPRE}) == ""


def test_o_espelho_so_vai_no_que_se_veste_e_fora_do_sorteio_ate_a_amostra(monkeypatch):
    # Aula 78 do curso 26 (26/12/2026): a pessoa se filmando no espelho, com o celular tapando o rosto, onde a IA mais erra.
    sorteio, sorteada = random.Random(5), _variacao(luz="noite")
    assert not r.ESPELHO_NO_SORTEIO and r.no_que_se_veste(sorteada, (), "mulher", sorteio) is sorteada
    assert "espelho" not in " ".join(r.nomes())
    monkeypatch.setattr(r, "ESPELHO_NO_SORTEIO", True)
    assert any("espelho" in nome for nome in r.nomes()) and r.ESPELHO not in {r.sortear((), sorteio)["roteiro"] for _ in range(80)}
    ultimas, saidas = [], []
    for _ in range(400):
        saida = r.no_que_se_veste(sorteada, ultimas, "homem", sorteio)
        assert not (r.no_espelho(saida) and r.ESPELHO in [ultima["roteiro"] for ultima in ultimas[-r.SEM_REPETIR["roteiro"]:]])
        ultimas.append(saida)
        saidas.append(saida)
    do_espelho = [saida for saida in saidas if r.no_espelho(saida)]
    assert 60 < len(do_espelho) < 140 and all(saida is sorteada for saida in saidas if not r.no_espelho(saida))
    # A voz é a de quem aparece, e a luz, a de casa.
    assert {saida["voz"] for saida in do_espelho} == set(r.VOZES_DE["homem"])
    assert {saida["luz"] for saida in do_espelho} == set(r.LUZES_DO_ESPELHO) <= set(r.LUZES)
    assert set(sum(r.VOZES_DE.values(), ())) == set(r.VOZES)
    assert r.do_espelho((), "", sorteio)["voz"] in r.VOZES


def test_o_pedido_do_espelho_e_o_de_um_video_de_celular():
    variacao = {"roteiro": r.ESPELHO, "luz": "manha", "voz": "mulher_animada", "trilha": "pop"}
    # Só na imagem da pessoa: pela foto do anúncio, fica o pedido de sempre.
    assert r.muda(variacao) and r.no_pedido_da_foto(flow.PEDIDO_DA_PROPAGANDA, variacao, 10) == flow.PEDIDO_DA_PROPAGANDA
    pronto = r.no_pedido_da_pessoa(flow.PEDIDO_DA_PROPAGANDA_PELA_IMAGEM, variacao, 10).format(
        nome="Vestido", quem="a pessoa da imagem", em_cada_plano=", com ela")
    assert r.DE_VESTIR[r.ESPELHO]["pessoa"] in pronto and "vídeo de celular de verdade" in pronto and r.FIM_DO_ROTEIRO in pronto
    assert "propaganda de TV de verdade" not in pronto and "travelling" not in pronto and "2 ou 3 planos" not in pronto
    fala = "Olha o caimento desse vestido. Garanta o seu."
    pedido = r.prompt("The person turns slowly in front of the mirror, " * 30, fala, variacao, com_pessoa=True, no_corpo=True)
    assert len(pedido) <= flow.LETRAS_DO_PROMPT and pedido.count(f'"{fala}"') == 1
    for trecho in (r.DE_CELULAR, r.CELULAR_NO_ROSTO, r.NO_CORPO, "like telling a friend", "young cheerful female voice", "mirror video"):
        assert trecho in pedido, trecho
    for trecho in (r.COMERCIAL, r.BOCA_FECHADA, "announcer", "cinema"):
        assert trecho not in pedido, trecho
    assert r.linha(variacao) == "🎬 Roteiro: se filmando no espelho (luz da manhã, mulher animada, pop leve)"


def test_o_aviso_diz_o_roteiro():
    assert r.linha(_variacao("sem_corte")) == "🎬 Roteiro: um plano só, sem corte (fim de tarde dourado, mulher de voz calma, violão)"
    assert r.linha({"roteiro": r.DE_SEMPRE}) == "🎬 Roteiro: o de sempre: o produto surge, alguém usa e ele sozinho no fim"
    assert "Reel" in r.linha({"roteiro": r.STORYBOARD}) and r.linha(None) == r.linha({}) == ""
    assert len(r.nomes()) == len(NOVOS) + 1 and "de perto para longe" in r.nomes() and "Reel" in r.nomes()[-1]
