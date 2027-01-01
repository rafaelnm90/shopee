"""apelacoes_shopee_video.py: cada punição da Shopee Vídeo ganha o texto do recurso e é lembrada de hora em hora até o Rafael decidir."""
import io
import os
import shutil
import subprocess
from datetime import datetime, timedelta

import pytest

import apelacoes_shopee_video as ap
import db
from conftest import rodar
from fuso import fuso_horario

AGORA = datetime(2026, 10, 23, 20, 0, tzinfo=fuso_horario)
TEXTO = ("O vídeo mostra o mesmo produto do anúncio: botijão térmico com torneira, que é um garrafão para bebidas, "
         "não botijão de gás.")


def _punicao(status="Não Recorrido", **campos):
    return ap.guardar("Produto Irrelevante", "23/10/2026 19:04:25", status,
                      **{"titulo": "Botijão Térmico com Torneira", "postado_em": "18:46:10 2026-10-23",
                         "texto": TEXTO, "agora": AGORA, **campos})


def test_punicao_e_lembrada_de_hora_em_hora_ate_um_dos_botoes():
    # Pedido do Rafael (23/10): o mesmo lembrete das perguntas, até ele recorrer ou desistir.
    ident = _punicao()
    enviados = []

    async def enviar(texto, p):
        enviados.append((texto, ap.botoes(p)))
        return True
    assert rodar(ap.lembrar(enviar, AGORA)) == 1
    texto, teclado = enviados[0]
    assert "dá para recorrer" in texto and "Produto Irrelevante" in texto and f"<code>{TEXTO}</code>" in texto
    assert "Apelar aqui" in texto and len(texto) < 4096
    dados = [b.callback_data for b in teclado.inline_keyboard[0]]
    assert dados == [f"apel_ok:{ident}", f"apel_nao:{ident}"]
    assert rodar(ap.lembrar(enviar, AGORA + timedelta(minutes=59))) == 0
    assert rodar(ap.lembrar(enviar, AGORA + timedelta(hours=1))) == 1 and "Lembrete 2" in enviados[-1][0]
    assert ap.marcar(ident, ap.NAO_VAI) and not ap.marcar(ident, ap.RECORRIDA)
    assert rodar(ap.lembrar(enviar, AGORA + timedelta(hours=5))) == 0


def test_aviso_do_produto_irrelevante_pede_para_apagar():
    # A Central de Ajuda pede que o vídeo marcado como Produto Irrelevante seja apagado (P183). O robô apaga sozinho o
    # vídeo da punição com o título, que ele confere na legenda (pelo caminho do vídeo do Rafael de 30/11/2026): o que
    # ele postou (P183 2) e também o que ele não postou (P351 1, 30/11/2026); sem o título, o Rafael apaga à mão. A
    # gravação da tela que o aviso pedia já veio (30/11): o pedido saiu.
    p = ap.pegar(_punicao())
    aviso = ap.montar_aviso(p)
    assert "seja apagado" in aviso and "só se a Shopee recusar o recurso" in aviso and len(aviso) < 4096
    assert "grave a tela" not in aviso
    # O vídeo que o robô não postou (sem o rascunho), com o título: o robô o apaga sozinho, conferindo o título.
    assert not p["rascunho"] and ap.robo_apaga(p)
    assert "O robô o apaga sozinho na hora certa, conferindo o título." in aviso
    pedido = ap.pedido_para_apagar(p)
    assert "apaga sozinho" in pedido and "pode apagar agora" not in pedido
    com_rascunho = ap.pegar(ap.guardar("Produto Irrelevante", "23/10/2026 10:00:00", "Não Recorrido", titulo="Vaso",
                                       rascunho=7, agora=AGORA))
    assert "apaga sozinho" in ap.pedido_para_apagar(com_rascunho)
    assert "O robô o apaga sozinho" in ap.montar_aviso(com_rascunho)
    # Sem o título, não há como conferir o vídeo: o Rafael apaga à mão, pelo caminho.
    sem_titulo = ap.pegar(ap.guardar("Produto Irrelevante", "24/10/2026 10:00:00", "Não Recorrido", agora=AGORA))
    assert not ap.robo_apaga(sem_titulo) and "robô" not in ap.montar_aviso(sem_titulo)
    assert "pode apagar agora" in ap.pedido_para_apagar(sem_titulo)
    assert ap.CAMINHO_PARA_APAGAR in ap.pedido_para_apagar(sem_titulo)
    # As outras punições não pedem para apagar.
    outra = ap.pegar(ap.guardar("Violação de Propriedade Intelectual", "22/10/2026 10:00:00", "Não Recorrido",
                                titulo="Garrafa", agora=AGORA))
    assert "seja apagado" not in ap.montar_aviso(outra)
    assert ap.pedido_para_apagar(outra) == "" and not ap.robo_apaga(outra)


def test_recorrida_no_app_para_o_lembrete_e_a_mesma_punicao_nao_duplica():
    ident = _punicao()
    assert ap.conhecida("Produto Irrelevante", "23/10/2026  19:04:25")
    assert _punicao(status="Em análise") == ident
    assert ap.pegar(ident)["situacao"] == ap.RECORRIDA and ap.vencidas(AGORA) == []
    # Punição que o robô já acha recorrida nunca é lembrada; "Bem-sucedido" é o recurso aceito.
    outra = ap.guardar("Contrafeito", "06/10/2026 22:44:53", "Bem-sucedido", agora=AGORA)
    assert ap.pegar(outra)["situacao"] == ap.ACEITA and len(ap.todas()) == 2
    assert _punicao(status="Bem-sucedido") == ident and ap.pegar(ident)["situacao"] == ap.ACEITA


def test_punicao_que_some_da_saude_foi_tirada_pela_shopee_e_a_antiga_saiu_da_janela():
    # Pedido do Rafael (24/10): com o recurso aceito, a Shopee pode tirar a punição da lista.
    pendente = _punicao()
    nao_vai = ap.guardar("Produto Irrelevante", "18/10/2026 14:33:18", "Não Recorrido", agora=AGORA)
    ap.marcar(nao_vai, ap.NAO_VAI)
    antiga = ap.guardar("Contrafeito", "20/09/2026 10:00:00", "Não Recorrido", agora=AGORA)
    fica = ap.guardar("Violação de Propriedade Intelectual", "18/10/2026 20:20:56", "Não Recorrido", agora=AGORA)
    vistas = {ap.chave("Violação de Propriedade Intelectual", "18/10/2026 20:20:56")}
    retiradas = ap.retirar_ausentes(vistas, AGORA)
    assert [p["id"] for p in retiradas] == [pendente]          # só a que ele esperava ganha aviso
    assert ap.pegar(pendente)["situacao"] == ap.RETIRADA and ap.pegar(nao_vai)["situacao"] == ap.RETIRADA
    assert ap.pegar(antiga)["situacao"] == ap.FORA_DA_JANELA and ap.pegar(fica)["situacao"] == ap.PENDENTE
    assert [p["id"] for p in ap.vencidas(AGORA)] == [fica]


def test_texto_da_ia_cabe_em_200_caracteres(monkeypatch):
    import api_gemini
    respostas = iter(["x " * 150, TEXTO])

    async def gerar(prompt):
        assert "botijão de gás" in prompt and "Botijão Térmico" in prompt
        return next(respostas)
    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", gerar)
    texto, observacao = rodar(ap.gerar_texto("Produto Irrelevante", titulo="Botijão Térmico com Torneira",
                                             produtos=["Botijão Térmico 5L"], fonte="viral"))
    assert texto == TEXTO and observacao == ""
    longo = "Primeira frase do recurso explica o produto. " * 8
    assert len(ap._encurtar(longo)) <= ap.TAMANHO_DO_TEXTO and ap._encurtar(longo).endswith(".")


def test_propriedade_intelectual_de_video_de_outro_canal_ganha_texto_sem_autoria(monkeypatch):
    # Escolha do Rafael (25/10, P31): o recurso sai com um texto verdadeiro, que não diz que o
    # vídeo é dele nem que é original, só que ele é afiliado e divulga o produto da Shopee.
    import api_gemini

    async def gerar(prompt):
        raise AssertionError("não devia pedir texto à IA")
    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", gerar)
    texto, observacao = rodar(ap.gerar_texto("Violação de Propriedade Intelectual", fonte="viral",
                                             produtos=["Mesa de Jantar Redonda com 4 Cadeiras"]))
    assert texto.startswith("Sou afiliado da Shopee.") and "Mesa de Jantar Redonda com 4 Cadeiras" in texto
    assert "outro canal" in observacao and len(texto) <= ap.TAMANHO_DO_TEXTO
    assert not any(palavra in texto.casefold() for palavra in ("original", "meu vídeo", "autor", "gravei"))
    # Sem produto, o título sem as hashtags; nome longo é cortado numa palavra, dentro dos 200.
    pelo_titulo = ap.texto_sem_autoria(titulo="Mesa de Jantar Redonda #mesajantar #sala")
    assert "o produto Mesa de Jantar Redonda," in pelo_titulo and "#" not in pelo_titulo
    longo = ap.texto_sem_autoria(["Conjunto Mesa " + "Cadeira Madeira Maciça " * 10])
    assert len(longo) <= ap.TAMANHO_DO_TEXTO and longo.endswith("anexado ao vídeo.")
    # Sem pedir a revisão: o recurso já é o pedido (pedido do Rafael, 03/11).
    assert not ap.PEDIDO_DE_REVISAO.search(longo) and not ap.PEDIDO_DE_REVISAO.search(ap.texto_sem_autoria())
    assert ap.texto_sem_autoria() == ap.TEXTO_SEM_AUTORIA.format(produto="o produto do vídeo")
    assert ap.so_com_autoria_verdadeira("Violação de Propriedade Intelectual", "autorais")


def test_tela_saude_mostra_o_texto_de_cada_punicao_sem_recurso():
    # Pedido do Rafael (25/10): "onde que eu posso ver?" o texto para recorrer, a qualquer hora.
    import robo_shopee_video as robo
    _punicao()
    sem_texto = ap.guardar("Violação de Propriedade Intelectual", "25/10/2026 14:41:08", "Não Recorrido",
                           titulo="Mesa de Jantar Redonda #mesajantar", fonte="viral", agora=AGORA)
    texto = ap.texto_saude({**robo.PADRAO}, {}, AGORA)
    assert "Para recorrer" in texto and f"<code>{TEXTO}</code>" in texto
    # A guardada sem texto (antes da P31) ganha o texto sem autoria pelo título, aqui e no aviso.
    sem_autoria = ap.texto_sem_autoria(titulo="Mesa de Jantar Redonda #mesajantar")
    assert f"<code>{sem_autoria}</code>" in texto and "Apelar aqui" in texto and "Já recorri" in texto
    assert sem_autoria in ap.montar_aviso(ap.pegar(sem_texto))
    ap.marcar(sem_texto, ap.RECORRIDA, AGORA)
    assert sem_autoria not in ap.texto_saude({**robo.PADRAO}, {}, AGORA)


def test_tela_saude_mostra_suspensao_e_punicoes():
    import robo_shopee_video as robo
    _punicao()
    config = {**robo.PADRAO, "robo_suspenso_ate": "2026-10-26 19:04:26"}
    texto = ap.texto_saude(config, {"saude_lida_em": "2026-10-23 20:00:00", "saude_pontos": 6}, AGORA)
    assert "suspensa pela Shopee até <b>26/10 às 19:04</b>" in texto and "23/10 às 20:00" in texto
    # A tabela oficial da Saúde da conta (03/11): o que os pontos de agora dão e o próximo degrau.
    assert ("Pontos de penalidade: <b>6</b> (cada alerta novo, 3 dias sem postar; com 9, 7 dias sem postar; "
            "zeram em 01/01") in texto
    assert "um quarto da sua faixa, até <b>6 por dia</b>, só com o produto do vídeo" in texto
    texto = ap.texto_saude({**robo.PADRAO}, {"saude_pontos": 5}, AGORA)
    assert "nenhuma restrição; com 6, 3 dias sem postar" in texto and "Conta sem suspensão" in texto
    assert "Punições dos últimos 30 dias: 1" in texto and "não recorrida" in texto and "Botijão" in texto
    assert "Gerar Apelação" in texto
    assert ap.ler_explicacao("Conteúdos   publicados devem promover. Apelar aqui.") == "Conteúdos publicados devem promover."


def test_recurso_nao_gasta_caracteres_pedindo_a_revisao(monkeypatch):
    # Print do Rafael de 03/11, 07:05: o texto terminava com "Solicito a revisao da punicao.", e quem
    # recorre já está pedindo a revisão; o espaço vai para os fatos, com os acentos certos.
    import api_gemini
    pedidos = []
    respostas = iter(["O vídeo mostra o removedor de fiapos do anúncio. Solicito a revisao da punicao.",
                      "O vídeo mostra o removedor de fiapos elétrico do anúncio tirando bolinhas de roupas."])

    async def gerar(prompt):
        pedidos.append(prompt)
        return next(respostas)
    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", gerar)
    texto, observacao = rodar(ap.gerar_texto("Diretrizes da Comunidade", titulo="Removedor de Fiapos"))
    # A resposta que pede a revisão vai de novo à IA.
    assert texto == "O vídeo mostra o removedor de fiapos elétrico do anúncio tirando bolinhas de roupas."
    assert len(pedidos) == 2 and observacao == ""
    assert "Não peça a revisão" in pedidos[0] and "acentuação" in pedidos[0] and "termine pedindo" not in pedidos[0]
    # As duas pedindo: sai só a frase do pedido.
    respostas = iter(["O vídeo mostra o removedor de fiapos do anúncio. Peço a revisão da penalidade."] * 2)
    texto, _ = rodar(ap.gerar_texto("Diretrizes da Comunidade", titulo="Removedor de Fiapos"))
    assert texto == "O vídeo mostra o removedor de fiapos do anúncio."
    # O texto guardado antes, com o pedido, vai para copiar sem ele; o que só pede fica como está.
    guardado = _punicao(texto="O vídeo mostra o garrafão térmico do anúncio. Solicito a revisão da punição.")
    assert ap.texto_para_copiar(ap.pegar(guardado)) == "O vídeo mostra o garrafão térmico do anúncio."
    assert ap.so_os_fatos("Peço a revisão.") == "Peço a revisão."
    assert ap.so_os_fatos(TEXTO) == TEXTO


def test_o_recurso_so_diz_o_que_quem_le_confere_na_tela(monkeypatch):
    # 26/12/2026: metade do recurso recusado dizia que o vídeo "foi comparado com a foto do anúncio antes de ser publicado", o que a pessoa
    # da Shopee não tem como conferir.
    fato = "Aos 8 s, de perto: recortes cinza, etiqueta rosa e sola branca com frisos, iguais aos da foto do anúncio."
    vagas = ("O vídeo foi comparado com a foto do anúncio.", "A publicação foi checada antes de ir ao ar.", "Tenho certeza de que é ele.",
             "Houve um engano na punição.", "O produto foi olhado antes de o vídeo ser postado.", "A punição é injusta.")
    for vaga in vagas:
        assert ap.so_os_fatos(f"{fato} {vaga}") == fato, vaga
    assert ap.so_os_fatos(fato) == fato
    pedidos = _ia_que_compara(monkeypatch, f"{fato} {vagas[0]}", fato)
    assert rodar(ap.gerar_texto("Produto Irrelevante", produtos=["Tênis"])) == (fato, "") and len(pedidos) == 2
    assert "quem lê é uma pessoa da shopee" in pedidos[0][0].casefold() and "que ninguém confere na tela" in pedidos[0][0]
    # As duas com a frase: sai só ela.
    _ia_que_compara(monkeypatch, *[f"{fato} {vagas[0]}"] * 2)
    assert rodar(ap.gerar_texto("Produto Irrelevante", produtos=["Tênis"])) == (fato, "")


def test_os_recursos_ja_respondidos_ensinam_o_proximo(monkeypatch):
    # Pedido do Rafael (26/12/2026): "é um aprendizado constante". A IA vê, da mesma regra, o que a Shopee aceitou e o que recusou.
    assert ap.exemplos_dos_recursos("Produto Irrelevante") == ""
    for dia, tipo, status, texto in ((1, "Produto Irrelevante", "Bem-sucedido", "O 1º aceito."),
                                     (2, "Produto Irrelevante", "Bem-sucedido", "O 2º aceito."),
                                     (3, "Produto Irrelevante", "Bem-sucedido", "O 3º  aceito."),
                                     (4, "Produto Irrelevante", "Recusado", "O recusado."),
                                     (5, "Produto Irrelevante", "Em andamento", "O sem resposta."),
                                     (6, "Contrafeito", "Recusado", "O de outra regra."),
                                     (7, "Produto Irrelevante", "Recusado", "")):
        ap.guardar(tipo, f"0{dia}/10/2026 10:00:00", status, texto=texto, agora=AGORA)
    linhas = ap.exemplos_dos_recursos("Produto Irrelevante").strip().splitlines()
    assert linhas[1:] == ["- A Shopee aceitou: O 3º aceito.", "- A Shopee aceitou: O 2º aceito.", "- A Shopee recusou: O recusado."]
    assert ap.exemplos_dos_recursos("contrafeito").strip().splitlines()[1:] == ["- A Shopee recusou: O de outra regra."]
    assert ap.exemplos_dos_recursos("Diretrizes da Comunidade") == "" == ap.exemplos_dos_recursos(None)
    pedidos = _ia_que_compara(monkeypatch, TEXTO, TEXTO)
    rodar(ap.gerar_texto("Produto Irrelevante", produtos=["Tênis"]))
    rodar(ap.gerar_texto("Diretrizes da Comunidade", produtos=["Tênis"]))
    assert "- A Shopee recusou: O recusado.\n\nPunição: Produto Irrelevante" in pedidos[0][0]
    assert "já respondeu" not in pedidos[1][0]


def test_escada_dos_posts_pelos_pontos_da_tabela_oficial():
    # Escolha do Rafael (03/11, P144 e P145): de 0 a 3 pontos, a faixa do painel; de 4 a 5, metade
    # dela, até 8 por dia; de 6 a 8, um quarto (a metade da metade, sempre da faixa do painel e não
    # do teto do degrau anterior), até 6; de 9 a 11, até 2; de 12 a 14, nenhum post.
    assert ap.faixa_pelos_pontos(6, 10, 0) == ap.faixa_pelos_pontos(6, 10, 3) == (6, 10, None)
    assert ap.faixa_pelos_pontos(6, 10, 4) == ap.faixa_pelos_pontos(6, 10, 5) == (3, 5, 8)
    assert ap.faixa_pelos_pontos(6, 10, 6) == ap.faixa_pelos_pontos(6, 10, 8) == (2, 3, 6)
    # Com a faixa de 20, o degrau de 4 a 5 dá 8 (o teto), e o de 6 a 8 dá 5: o quarto dos 20, não a metade dos 8.
    assert ap.faixa_pelos_pontos(20, 20, 4) == (8, 8, 8) and ap.faixa_pelos_pontos(20, 20, 6) == (5, 5, 6)
    # "Sempre pensando na faixa" (03/11): a parte que passa do teto vai do mínimo até o teto, e o
    # sorteio corre nela inteira (antes, o sorteio na metade cortado no teto dava quase sempre o teto).
    assert ap.faixa_pelos_pontos(12, 20, 4) == (6, 8, 8) and ap.faixa_pelos_pontos(8, 12, 6) == (2, 3, 6)
    assert ap.faixa_pelos_pontos(1, 2, 7) == (1, 1, 6)
    assert ap.faixa_pelos_pontos(6, 10, 9) == ap.faixa_pelos_pontos(6, 10, 11) == (2, 2, 2)
    assert ap.faixa_pelos_pontos(6, 10, 12)[2] == ap.faixa_pelos_pontos(6, 10, 15)[2] == 0
    dias = [f"2026-11-{dia:02d}" for dia in range(1, 31)]
    assert all(2 <= ap.quantos_pelos_pontos("x", dia, 6, 10, 7) <= 3 for dia in dias)
    assert all(ap.quantos_pelos_pontos("x", dia, 20, 20, 7) == 5 for dia in dias)
    assert {ap.quantos_pelos_pontos("x", dia, 12, 20, 4) for dia in dias} == {6, 7, 8}
    assert all(ap.quantos_pelos_pontos("x", dia, 16, 20, 4) == 8 for dia in dias)
    assert all(ap.quantos_pelos_pontos("x", dia, 6, 10, 9) == 2 for dia in dias)
    assert all(ap.quantos_pelos_pontos("x", dia, 6, 10, 12) == 0 for dia in dias)
    # De 0 a 3 pontos, o mesmo sorteio de antes da escada.
    from motor_filas import sortear_teto_do_dia
    assert all(ap.quantos_pelos_pontos("x", dia, 6, 10, 3) == sortear_teto_do_dia("x", dia, 6, 10) for dia in dias)
    assert ap.aviso_acima_do_teto(3, 3, 7) and not ap.aviso_acima_do_teto(2, 3, 7)
    assert not ap.aviso_acima_do_teto(9, 3, 3)


def test_pontos_zeram_no_comeco_de_cada_trimestre():
    # A Shopee zera os pontos no 1º de janeiro, abril, julho e outubro (Central de Ajuda do
    # Afiliado, lida em 03/11): a leitura de antes disso vale 0, como a falta de leitura.
    novembro = datetime(2026, 11, 3, 10, 0, tzinfo=fuso_horario)
    assert ap.pontos_de_agora({"saude_pontos": 7, "saude_lida_em": "2026-10-01 00:10:00"}, novembro) == 7
    assert ap.pontos_de_agora({"saude_pontos": 7, "saude_lida_em": "2026-09-30 23:50:00"}, novembro) == 0
    assert ap.pontos_de_agora({"saude_pontos": 7}, novembro) == ap.pontos_de_agora({}, novembro) == 0
    janeiro = datetime(2027, 1, 1, 0, 30, tzinfo=fuso_horario)
    assert ap.pontos_de_agora({"saude_pontos": 9, "saude_lida_em": "2026-12-31 20:00:00"}, janeiro) == 0
    assert ap.quando_zeram(novembro) == "01/01" and ap.quando_zeram(janeiro) == "01/04"
    assert "zerarem em <b>01/01</b>" in ap.rotulo_dos_pontos(7, novembro) and ap.rotulo_dos_pontos(3, novembro) == ""
    assert "nenhum post" in ap.rotulo_dos_pontos(12, novembro)
    assert "até <b>6 por dia</b> (fica <b>2 a 3</b>)" in ap.rotulo_dos_pontos(7, novembro, 8, 12)
    assert "até <b>2 por dia</b> (fica <b>2</b>)" in ap.rotulo_dos_pontos(9, novembro, 8, 12)


@pytest.mark.parametrize("dia, pontos, falta", [("2026-12-24", 8, True), ("2026-12-22", 6, True), ("2026-12-21", 8, False),
                                                ("2026-12-24", 5, False), ("2027-01-01", 8, False), ("2026-06-25", 9, True)])
def test_falta_pouco_para_os_pontos_zerarem(bm, dia, pontos, falta):
    quando = datetime.strptime(dia, "%Y-%m-%d").replace(hour=12, tzinfo=fuso_horario)
    db.salvar_config(ap.CHAVE_DA_SAUDE, {"saude_pontos": pontos, "saude_lida_em": f"{min(dia, '2026-12-31')} 08:00:00"})
    assert ap.falta_pouco_para_zerar(quando) is falta


def test_medicao_separa_os_posts_com_o_produto_achado_pela_ia():
    # Escolha do Rafael (06/11, P158 2): o robô procura o produto do vídeo quando o do link é outro;
    # a medição de quais posts levam punição (P146 2) separa os posts com o produto achado.
    import robo_shopee_video as robo
    agora = datetime(2026, 11, 6, 15, 0, tzinfo=fuso_horario)
    achado = robo.criar("v1", agora)
    robo.atualizar(achado, estado="postado", fonte="viral", postado_em="2026-11-06 10:00:00", achado="1")
    sem = robo.criar("v2", agora)
    robo.atualizar(sem, estado="postado", fonte="viral", postado_em="2026-11-06 11:00:00", achado="0")
    antigo = robo.criar("v3", agora)                                       # de antes: não anotou
    robo.atualizar(antigo, estado="postado", fonte="viral", postado_em="2026-11-05 11:00:00")
    ap.guardar("Produto Irrelevante", "2026-11-06", "Em análise", rascunho=achado)
    medicao = ap.punicoes_por_tipo_de_post()
    contas = {c[0]: list(c[1:]) for c in medicao["caracteristicas"]}
    assert contas["produto achado pela IA"] == [1, 1, 1, 0]
    texto = "\n".join(ap.linhas_das_punicoes_por_post(medicao))
    assert "• Com produto achado pela IA: 1 de 1 (100%) · sem: 0 de 1 (0%) (anotada desde 06/11)" in texto


def test_medicao_separa_as_capas_com_letras_na_foto_do_anuncio():
    # Escolha do Rafael (08/11, P181 2): a foto do anúncio vai inteira à capa, com as letras que
    # tiver; a medição de quais posts levam punição (P146 2) separa as capas com e sem letras.
    import checkup
    import robo_shopee_video as robo
    agora = datetime(2026, 11, 8, 21, 0, tzinfo=fuso_horario)
    com = robo.criar("v1", agora)
    robo.atualizar(com, estado="postado", fonte="viral", postado_em="2026-11-08 21:00:00", letras="1")
    sem = robo.criar("v2", agora)
    robo.atualizar(sem, estado="postado", fonte="viral", postado_em="2026-11-08 22:00:00", letras="0")
    sem_resposta = robo.criar("v3", agora)                     # a IA não respondeu: não anotou
    robo.atualizar(sem_resposta, estado="postado", fonte="viral", postado_em="2026-11-08 23:00:00", letras="")
    antigo = robo.criar("v4", agora)                           # de antes: não anotou
    robo.atualizar(antigo, estado="postado", fonte="viral", postado_em="2026-11-07 11:00:00")
    ap.guardar("Produto Irrelevante", "2026-11-08", "Em análise", rascunho=com)
    medicao = ap.punicoes_por_tipo_de_post()
    contas = {c[0]: list(c[1:]) for c in medicao["caracteristicas"]}
    assert contas["letras na capa"] == [1, 1, 1, 0]
    texto = "\n".join(ap.linhas_das_punicoes_por_post(medicao))
    assert "• Com letras na capa: 1 de 1 (100%) · sem: 0 de 1 (0%) (anotada desde 08/11)" in texto
    assert "letras na capa: com 1/1, sem 0/1" in checkup.linha_das_punicoes_por_post(medicao)


def test_saude_mostra_quais_posts_levaram_punicao():
    # P146 2: cada punição ligada ao post do robô é cruzada com o que o post tinha.
    import checkup
    import robo_shopee_video as robo
    agora = datetime(2026, 11, 3, 15, 0, tzinfo=fuso_horario)

    def post(fonte, postado_em, **campos):
        ident = robo.criar("v", agora)
        robo.atualizar(ident, estado="postado", fonte=fonte, postado_em=postado_em, **campos)
        return ident

    com_a_mais = post("viral", "2026-10-30 10:00:00", trocado="1",
                      itens=[{"item": "1", "a_mais": False}, {"item": "2", "a_mais": True}])
    post("viral", "2026-10-31 10:00:00", itens=[{"item": "3", "a_mais": False}], trocado="0", chamada="1")
    post("autorais", "2026-10-29 10:00:00", itens=[{"item": "4", "a_mais": False}])  # antes da troca anotada
    post("viral", "2026-11-01 10:00:00", links_dos_produtos=["x"], outra_cor=[2])     # Ver Produtos
    rascunho_pulado = robo.criar("w", agora)
    robo.atualizar(rascunho_pulado, estado="pulado", fonte="viral")
    ap.guardar("Produto Irrelevante", "2026-10-31", "Em análise", rascunho=com_a_mais)
    ap.guardar("Conteúdo repetido", "2026-11-01", "Em análise", "Outro vídeo", "10:00:00 2026-11-01")  # não é do robô
    ap.guardar("Propriedade intelectual", "2026-10-25", "Recorrida")                  # o robô não leu a tela do vídeo

    medicao = ap.punicoes_por_tipo_de_post()
    assert (medicao["posts"], medicao["punidos"], medicao["fora_do_robo"], medicao["desde"]) == (4, 1, 2, "2026-10-29")
    assert medicao["fora_sem_a_tela"] == 1
    contas = {c[0]: list(c[1:]) for c in medicao["caracteristicas"]}
    assert contas["produtos a mais"] == [1, 1, 3, 0]
    assert contas["troca de loja"] == [1, 1, 1, 0]          # o antigo e o Ver Produtos não anotaram
    assert contas["chamada na capa"] == [1, 0, 3, 1]
    assert contas["outra cor"] == [1, 0, 3, 1]
    assert contas["Ver Produtos"] == [1, 0, 3, 1]
    assert contas["rótulo de IA"] == [0, 0, 4, 1]
    assert medicao["fontes"] == [("autorais", 1, 0), ("viral", 3, 1)]
    assert dict(medicao["tipos"]) == {"Produto Irrelevante": 1, "Conteúdo repetido": 1, "Propriedade intelectual": 1}

    texto = "\n".join(ap.linhas_das_punicoes_por_post(medicao))
    assert "4 posts do robô desde 29/10; 1 punidos" in texto
    assert "• Com produtos a mais: 1 de 1 (100%) · sem: 0 de 3 (0%)" in texto
    assert "• Com troca de loja: 1 de 1 (100%) · sem: 0 de 1 (0%) (anotada desde 03/11)" in texto
    assert "rótulo de IA" not in texto                       # nenhum post teve
    assert "• Por fonte: autorais 0 de 1 (0%) · viral 1 de 3 (33%)" in texto
    # Sem post do robô ligado não quer dizer vídeo de fora: o robô pode não ter lido a tela dele.
    assert "• Punições sem post do robô ligado: 2 (de 1, o robô não leu a tela do vídeo" in texto
    assert "Quais posts levaram punição" in ap.texto_saude({}, {}, agora)

    linha = checkup.linha_das_punicoes_por_post(medicao)
    assert linha.startswith("Punições por tipo de post (P146 2): posts do robô 4, punidos 1, "
                            "punições sem post do robô ligado 2 (sem a tela do vídeo lida 1)")
    assert "produtos a mais: com 1/1, sem 0/3" in linha and "fontes: autorais 0/1, viral 1/3" in linha


def test_sem_posts_do_robo_a_medicao_nao_aparece():
    medicao = ap.punicoes_por_tipo_de_post()
    assert medicao["posts"] == 0 and ap.linhas_das_punicoes_por_post(medicao) == []


def test_recurso_enviado_pelo_robo_entra_recorrido_sem_lembrete_e_com_o_aviso_do_texto():
    # Pedido do Rafael (30/11/2026): o robô recorre sozinho; a punição já entra recorrida, sem os lembretes.
    ident = _punicao(rascunho=7, recorrida_pelo_robo=True)
    p = ap.pegar(ident)
    assert p["situacao"] == ap.RECORRIDA and p["recorrida_por"] == ap.PELO_ROBO and p["recorrida_em"]
    assert ap.vencidas(AGORA + timedelta(hours=5)) == [] and ap.esperando_resultado(AGORA + timedelta(hours=1))
    aviso = ap.aviso_do_recurso(p)
    assert "recorri sozinho" in aviso and TEXTO in aviso and f"{len(TEXTO)} de 200" in aviso
    assert "apago sozinho" in aviso
    assert "recorrida pelo robô" in ap.texto_saude({}, agora=AGORA)
    # O do vídeo que o robô não postou também (P351 1): se o recurso for recusado, ele o apaga, conferindo o título.
    outra = ap.pegar(ap.guardar("Produto Irrelevante", "24/10/2026 10:00:00", "Não Recorrido", titulo="Vaso",
                                texto=TEXTO, agora=AGORA, recorrida_pelo_robo=True))
    assert "apago sozinho" in ap.aviso_do_recurso(outra)
    # Sem o título na punição, não há como conferir: o Rafael apaga à mão.
    sem_titulo = ap.pegar(ap.guardar("Produto Irrelevante", "25/10/2026 10:00:00", "Não Recorrido", texto=TEXTO,
                                     agora=AGORA, recorrida_pelo_robo=True))
    assert "apagar à mão" in ap.aviso_do_recurso(sem_titulo) and "apago sozinho" not in ap.aviso_do_recurso(sem_titulo)


def _imagem(cor=(200, 40, 60), formato="JPEG"):
    from PIL import Image
    saida = io.BytesIO()
    Image.new("RGB", (60, 80), cor).save(saida, formato)
    return saida.getvalue()


def _ia_que_compara(monkeypatch, *respostas):
    import api_gemini
    pedidos, respostas = [], list(respostas)

    async def gerar(prompt, imagens=None):
        pedidos.append((prompt, imagens or []))
        return respostas.pop(0)
    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", gerar)
    return pedidos


def test_a_comparacao_do_video_punido_diz_o_que_e_igual_e_o_que_nao_bate(monkeypatch):
    # 26/12/2026: o recurso só dizia "é o mesmo produto", e o Rafael perguntou em que parte do vídeo ele não batia.
    pedidos = _ia_que_compara(monkeypatch, """Aqui está: {"iguais": ["cinza com o contorno rosa", "sola branca em ondas.",
        "cinza com o contorno rosa"], "diferentes": ["na língua, uma seta na foto e um nome no vídeo"]}""")
    quadros = [_imagem((n, n, n)) for n in range(6)]
    comparacao = rodar(ap.comparar(quadros, _imagem(formato="PNG"), "Tênis Casual"))
    assert comparacao == {"iguais": ["cinza com o contorno rosa", "sola branca em ondas"],
                          "diferentes": ["na língua, uma seta na foto e um nome no vídeo"]}
    ((prompt, imagens),) = pedidos
    # Os quadros na ordem e a foto do anúncio por último, em JPG, venha como vier.
    assert [dados for dados, _ in imagens[:6]] == quadros and len(imagens) == 7
    assert imagens[6][0][:2] == b"\xff\xd8" and {tipo for _, tipo in imagens} == {"image/jpeg"}
    assert "As 6 primeiras imagens" in prompt and '"Tênis Casual"' in prompt and "Seja honesto" in prompt
    # A etiqueta de mesma cor e letras trocadas ia ao recurso como igual, e era justamente o que não batia.
    assert "Cada parte do produto entra numa lista só" in prompt
    assert ap.em_palavras(comparacao) == ("Igual nos dois: cinza com o contorno rosa; sola branca em ondas. "
                                          "Não bate: na língua, uma seta na foto e um nome no vídeo.")


def test_a_comparacao_sem_resposta_ou_sem_detalhe_fica_vazia(monkeypatch):
    _ia_que_compara(monkeypatch, None, "não sei", '{"iguais": [], "diferentes": []}', '{"iguais": "a cor"}')
    for _ in range(4):
        assert rodar(ap.comparar([_imagem()], _imagem(), "Tênis")) == {}
    assert ap.em_palavras({}) == ""


def test_a_segunda_olhada_separa_o_outro_produto_da_luz_e_do_angulo(monkeypatch):
    # 01/01/2027: a comparação achou 9 dos 10 vídeos de outro produto da amostra, e também "a mão está mexendo nos lápis".
    pedidos = _ia_que_compara(monkeypatch, """{"pontos": [{"ponto": 1, "o_que_e": "imagem", "porque": "só a mão"},
        {"ponto": 2, "o_que_e": "outro produto", "porque": "três botões no  vídeo e um na foto"}, {"ponto": 3, "o_que_e": "igual"}]}""")
    quadros, diferentes = [_imagem((n, n, n)) for n in range(3)], ["a mão mexe nos lápis", "os botões", "a alça"]
    assert rodar(ap.segunda_olhada(quadros, _imagem(formato="PNG"), "Ralador", diferentes)) == [
        ("os botões", "três botões no vídeo e um na foto")]
    ((prompt, imagens),) = pedidos
    assert "1. a mão mexe nos lápis\n2. os botões\n3. a alça\n" in prompt and "As 3 primeiras imagens" in prompt and '"Ralador"' in prompt
    assert [dados for dados, _ in imagens[:3]] == quadros and imagens[3][0][:2] == b"\xff\xd8"
    # Nada de outro produto: nenhum ponto. Sem a resposta dela, None, para quem chama não tomar a falta por um vídeo certo.
    _ia_que_compara(monkeypatch, '{"pontos": [{"ponto": 1, "o_que_e": "imagem"}]}', None, "não sei", '{"pontos": "nenhum"}', '{"pontos": [')
    assert rodar(ap.segunda_olhada(quadros, _imagem(), "Ralador", ["a mão"])) == []
    for _ in range(4):
        assert rodar(ap.segunda_olhada(quadros, _imagem(), "Ralador", ["a mão"])) is None


def test_a_foto_do_anuncio_e_o_quadro_vao_lado_a_lado_da_mesma_altura():
    # Com as duas numa imagem só, a IA olha uma e outra como no jogo dos erros, no lugar de descrever o que o nome do anúncio diz.
    from PIL import Image

    def imagem(largura, altura, cor):
        saida = io.BytesIO()
        Image.new("RGB", (largura, altura), cor).save(saida, "PNG")
        return saida.getvalue()
    junta = Image.open(io.BytesIO(ap.lado_a_lado(imagem(500, 500, "red"), imagem(720, 1280, "blue"))))
    assert junta.size == (900 + ap.VAO_ENTRE_AS_DUAS + 506, 900)
    cores = [junta.getpixel((x, 450)) for x in (450, 900 + ap.VAO_ENTRE_AS_DUAS // 2, 1200)]
    assert [max(range(3), key=cor.__getitem__) for cor in (cores[0], cores[2])] == [0, 2] and min(cores[1]) > 240


def test_o_video_da_fonte_e_olhado_desde_o_comeco():
    # O editado começa pela foto do anúncio, que não conta; o da fonte já abre no produto, e o começo dele também é conferido.
    assert ap._tempos_dos_quadros(20)[0] > 3.5 and len(ap._tempos_dos_quadros(20)) == ap.QUADROS_DO_VIDEO
    assert ap._tempos_dos_quadros(20, 8, False) == [1.25, 3.75, 6.25, 8.75, 11.25, 13.75, 16.25, 18.75]


def test_a_comparacao_diz_em_que_segundo_o_produto_aparece_de_perto(monkeypatch):
    # Quem lê o recurso tem pouco tempo: o texto diz onde olhar. Sem o segundo do quadro, ou com um número que a IA inventou, não diz.
    quadros = [ap.Quadro.no_segundo(_imagem((n, n, n)), 4 * n) for n in range(1, 4)]
    respostas = {"2": 8, "0": None, "4": None, '"2"': None, "true": None, "null": None}
    for perto, segundo in respostas.items():
        _ia_que_compara(monkeypatch, f'{{"iguais": ["sola branca"], "diferentes": [], "perto": {perto}}}')
        assert rodar(ap.comparar(quadros, _imagem(), "Tênis")).get("segundo") == segundo, perto
    _ia_que_compara(monkeypatch, *['{"iguais": ["sola branca"], "diferentes": [], "perto": 2}',
                                   '{"iguais": [], "diferentes": ["a língua"], "perto": 2}'])
    assert "segundo" not in rodar(ap.comparar([_imagem()] * 3, _imagem(), "Tênis"))
    assert "segundo" not in rodar(ap.comparar(quadros, _imagem(), "Tênis"))
    assert ap.em_palavras({"iguais": ["sola branca"], "diferentes": [], "segundo": 8}) == \
        "De perto aos 8 s do vídeo. Igual nos dois: sola branca."


def test_a_comparacao_diz_quando_nenhum_outro_produto_aparece_no_video(monkeypatch):
    # Os textos dos recursos que o Rafael escreveu à mão até agosto (mensagem dele de 26/12/2026) diziam todos que só aquele produto
    # aparece no vídeo: é a regra da punição, e quem lê confere na tela. Só vai quando a IA viu isso.
    for so_ele, dito in (("true", True), ("false", None), ('"sim"', None), ("null", None)):
        _ia_que_compara(monkeypatch, f'{{"iguais": ["sola branca"], "diferentes": [], "perto": 0, "so_ele": {so_ele}}}')
        comparacao = rodar(ap.comparar([_imagem()], _imagem(), "Tênis"))
        assert comparacao.get("so_ele") is dito and (ap.SO_ELE in ap.em_palavras(comparacao)) is bool(dito)
    _ia_que_compara(monkeypatch, '{"iguais": [], "diferentes": [], "so_ele": true}')
    assert rodar(ap.comparar([_imagem()], _imagem(), "Tênis")) == {}
    pedidos = _ia_que_compara(monkeypatch, TEXTO)
    rodar(ap.gerar_texto("Produto Irrelevante", comparacao=f"Igual nos dois: sola branca. {ap.SO_ELE}"))
    assert "não há outro produto em destaque no vídeo, diga isso também" in pedidos[0][0]


def test_o_texto_sem_a_ia_cabe_no_campo_com_o_maximo_de_detalhes():
    longos = ["branco com recortes cinza claro nas laterais", "detalhe rosa no topo do calcanhar", "sola branca com frisos nas pontas",
              "etiqueta rosa inclinada na lateral"]
    texto = ap.texto_da_comparacao({"iguais": longos, "segundo": 6, "so_ele": True})
    # Os detalhes valem mais que a frase do produto sozinho, que só vai quando ainda cabe.
    assert texto == f"Aos 6 s dá para ver de perto: {longos[0]}, {longos[1]} e {longos[2]}, como na foto do anúncio." and len(texto) <= 200
    maior = "a" * ap.LETRAS_DO_DETALHE
    assert ap.texto_da_comparacao({"iguais": [maior] * 3}) == f"O vídeo mostra: {maior}, como na foto do anúncio. {ap.QUEM_COMPRA}"
    assert ap.texto_da_comparacao({"iguais": ["sola branca"], "so_ele": True}) == \
        f"O vídeo mostra: sola branca, como na foto do anúncio. {ap.SO_ELE} {ap.QUEM_COMPRA}"
    # Com um detalhe diferente, quem compra não recebe exatamente o que viu: o texto não diz isso.
    assert ap.texto_da_comparacao({"iguais": ["sola branca"], "diferentes": ["a língua"]}) == \
        "O vídeo mostra: sola branca, como na foto do anúncio."
    assert ap.texto_da_comparacao({}) == ap.texto_da_comparacao({"iguais": [], "diferentes": ["a língua"], "so_ele": True}) == ""


def test_o_texto_do_recurso_leva_o_que_e_igual_e_nunca_diz_que_e_identico_com_o_que_nao_bate(monkeypatch):
    pedidos = _ia_que_compara(monkeypatch, TEXTO, TEXTO)
    rodar(ap.gerar_texto("Produto Irrelevante", produtos=["Tênis"], comparacao="Igual nos dois: sola branca em ondas."))
    rodar(ap.gerar_texto("Produto Irrelevante", produtos=["Tênis"]))
    com, sem = (prompt for prompt, _ in pedidos)
    # Os argumentos que o Rafael pedia à outra IA (mensagem dele de 26/12/2026): o parágrafo só, o tom de gente e ninguém enganado, este só
    # quando nada difere.
    assert "num parágrafo só" in com and "no tom de uma pessoa falando" in com and ap.QUEM_COMPRA in com and ap.QUEM_COMPRA not in sem
    pedidos = _ia_que_compara(monkeypatch, TEXTO)
    rodar(ap.gerar_texto("Produto Irrelevante", produtos=["Tênis"], comparacao="Igual nos dois: sola branca. Não bate: a língua."))
    assert ap.QUEM_COMPRA not in pedidos[0][0]
    assert "Comparação do vídeo com a foto do anúncio anexado: Igual nos dois: sola branca em ondas." in com
    assert "não diz que o produto é idêntico" in com and "como na foto do anúncio" in com
    assert "Comparação do vídeo com a foto do anúncio anexado: —" in sem


def test_o_aviso_do_recurso_enviado_diz_o_que_bate_e_o_que_nao_bate():
    observacao = "Comparei o vídeo com a foto do anúncio. Igual nos dois: sola branca. Não bate: a língua."
    p = ap.pegar(_punicao(recorrida_pelo_robo=True, observacao=observacao))
    assert f"🔎 {observacao}" in ap.aviso_do_recurso(p)
    outra = ap.pegar(ap.guardar("Produto Irrelevante", "24/10/2026 10:00:00", "Não Recorrido", texto=TEXTO, agora=AGORA,
                                recorrida_pelo_robo=True))
    assert "🔎" not in ap.aviso_do_recurso(outra)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="sem o ffmpeg")
def test_os_quadros_do_post_ficam_15_dias_e_pulam_a_foto_do_comeco(tmp_path):
    # O vídeo editado começa pela foto do anúncio (aqui, 3 s de vermelho): comparada com ela mesma, ela seria sempre igual.
    from PIL import Image
    video, foto = tmp_path / "v.mp4", tmp_path / "capa.png"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=red:s=270x480:d=3", "-f", "lavfi", "-i",
                    "color=blue:s=270x480:d=7", "-filter_complex", "[0][1]concat=n=2:v=1[v]", "-map", "[v]", "-pix_fmt", "yuv420p",
                    str(video)], check=True)
    foto.write_bytes(_imagem(formato="PNG"))
    assert ap.guardar_os_quadros(7, str(video), str(foto), AGORA) == 6
    quadros, do_anuncio = ap.quadros_guardados(7)
    assert len(quadros) == 6 and do_anuncio == foto.read_bytes()
    # Cada quadro volta com o segundo dele no vídeo postado, para o recurso dizer onde olhar.
    segundos = [quadro.segundo for quadro in quadros]
    assert segundos == sorted(segundos) and 3 <= segundos[0] and segundos[-1] <= 10
    for quadro in quadros:
        vermelho, _verde, azul = Image.open(io.BytesIO(quadro)).convert("RGB").getpixel((100, 100))
        assert azul > 200 > 60 > vermelho
    assert sum(map(len, quadros)) < 600_000
    # Os velhos saem no post seguinte; o que não abre não deixa pasta vazia.
    antiga = os.path.join(ap.PASTA_DOS_QUADROS, "7")
    os.utime(antiga, (AGORA.timestamp() - 16 * 86400,) * 2)
    assert ap.guardar_os_quadros(8, str(foto), agora=AGORA) == 0
    assert ap.quadros_guardados(7) == ([], None) and not os.path.exists(os.path.join(ap.PASTA_DOS_QUADROS, "8"))


def test_os_quadros_guardados_contam_o_segundo_pelo_video_postado(monkeypatch):
    # Os quadros saem do original, e a edição põe a capa e a cena da frase antes dele; sem saber quanto, o quadro fica sem o segundo.
    monkeypatch.setattr(ap, "quadros_do_video", lambda arquivo: [ap.Quadro.no_segundo(b"a", 2), ap.Quadro.no_segundo(b"b", 11), b"c"])
    for ident, atraso, segundos in ((1, 0, [2, 11, None]), (2, 3.6, [6, 15, None]), (3, None, [None] * 3)):
        assert ap.guardar_os_quadros(ident, "v.mp4", agora=AGORA, atraso=atraso) == 3
        quadros, foto = ap.quadros_guardados(ident)
        assert [quadro.segundo for quadro in quadros] == segundos and quadros == [b"a", b"b", b"c"] and foto is None


def test_video_com_o_recurso_recusado_e_sem_outro_em_andamento_e_apagado():
    # P183 2 e P351 1: o vídeo do robô e também o que ele não postou, com o título, só depois do recurso recusado (ou do
    # Não vou recorrer, P185 1), e nunca enquanto outra punição do mesmo vídeo espera o recurso ou teve o recurso
    # aceito: o vídeo pode voltar.
    recusada = _punicao("Malsucedido", rascunho=7)
    assert [p["id"] for p in ap.para_apagar()] == [recusada]
    # O mesmo vídeo punido de novo, com o recurso em andamento: espera.
    nova = ap.guardar("Produto Irrelevante", "30/11/2026 13:15:08", "Em andamento",
                      titulo="Botijão Térmico com Torneira", postado_em="18:46:10 2026-10-23", agora=AGORA)
    assert ap.para_apagar() == []
    with ap.db.conexao() as con:
        con.execute("UPDATE shopee_video_punicoes SET situacao = ? WHERE id = ?", (ap.RECUSADA, nova))
    # As duas recusadas do mesmo vídeo: um vídeo só para apagar.
    assert [p["id"] for p in ap.para_apagar()] == [recusada]
    # O vídeo que o robô não postou também entra, pelo título (P351 1); a punição que não é a de produto, não.
    vaso = ap.guardar("Produto Irrelevante", "01/11/2026 10:00:00", "Malsucedido", titulo="Vaso", agora=AGORA)
    ap.guardar("Contrafeito", "02/11/2026 10:00:00", "Malsucedido", titulo="Tênis", rascunho=9, agora=AGORA)
    assert [p["id"] for p in ap.para_apagar()] == [recusada, vaso]
    # A recusada sem o título (de que vídeo é?) não entra: o Rafael apaga à mão.
    ap.guardar("Produto Irrelevante", "01/11/2026 11:00:00", "Malsucedido", agora=AGORA)
    assert [p["id"] for p in ap.para_apagar()] == [recusada, vaso]
    # Uma punição sem título esperando o recurso (de que vídeo é?) segura todas.
    sem_titulo = ap.guardar("Produto Irrelevante", "03/11/2026 10:00:00", "Em andamento", agora=AGORA)
    assert ap.para_apagar() == []
    with ap.db.conexao() as con:
        con.execute("DELETE FROM shopee_video_punicoes WHERE id = ?", (sem_titulo,))
    # Apagado, o vídeo sai, com as duas punições dele.
    ap.marcar_apagado(ap.pegar(recusada), AGORA)
    assert ap.pegar(nova)["apagado_em"] and [p["id"] for p in ap.para_apagar()] == [vaso]


def test_tentativas_de_apagar_param_no_limite_e_de_vez():
    ident = _punicao("Malsucedido", rascunho=7)
    p = ap.pegar(ident)
    assert ap.contar_tentativa_de_apagar(p) == 1 and ap.para_apagar()
    assert ap.contar_tentativa_de_apagar(p, de_vez=True) == ap.TENTATIVAS_DE_APAGAR and ap.para_apagar() == []
