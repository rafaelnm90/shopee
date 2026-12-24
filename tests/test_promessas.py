"""
promessas: o que nenhum texto nosso dos vídeos da Shopee Vídeo promete (a frase do começo, a vantagem, a capa, os textos da
Zoeira e do Dinâmico e a narração por voz de IA).
"""
import edicao_video
import estilos_da_edicao
import promessas


def test_o_que_quem_assiste_nao_tem_como_conferir_e_promessa():
    for texto, porque in (("Meu pé não cansa o dia todo", promessas.PROMETE_SAUDE),
                          ("Alivia o cansaço dos pés", promessas.PROMETE_SAUDE),
                          ("Chega de dor nas costas", promessas.PROMETE_SAUDE),
                          ("Dura o dia todo", promessas.PROMETE_DEMAIS),
                          ("Garante o sono do bebê", promessas.PROMETE_DEMAIS),
                          ("Não escorrega nem no molhado", promessas.PROMETE_DEMAIS),
                          ("Dobra sem deformar", promessas.PROMETE_DEMAIS),
                          ("Dá pra dobrar o chinelo sem medo de estragar", promessas.PROMETE_DEMAIS),
                          ("A base fixa bem até em piso molhado", promessas.PROMETE_DEMAIS),
                          ("Caminhe sem medo de dar aquela escorregada", promessas.PROMETE_DEMAIS),
                          ("Finalmente um chinelo macio e seguro", promessas.PROMETE_DEMAIS),
                          ("Suba a escada sem risco de cair", promessas.PROMETE_DEMAIS),
                          ("Dá segurança para andar no chão molhado da área de serviço", promessas.PROMETE_DEMAIS),
                          ("Traz segurança na hora do banho", promessas.PROMETE_DEMAIS),
                          ("A sola aguenta o tranco", promessas.PROMETE_DEMAIS),
                          ("Cílios de boneca que duram o dia todo", promessas.PROMETE_DEMAIS),
                          ("Pisa tranquila no chão molhado", promessas.PROMETE_DEMAIS),
                          ("Comida sequinha sem uma gota de óleo", promessas.PROMETE_DEMAIS),
                          ("O branco não mancha", promessas.PROMETE_DEMAIS), ("Não aperta o pé", promessas.PROMETE_DEMAIS),
                          ("Achei o chinelo que não marca os pés", promessas.PROMETE_DEMAIS)):
        assert promessas.promessa(texto) == porque, texto
    for texto in ("Já sei com que roupa eu vou na festa", "Garanta o seu aqui embaixo", "Arruma tudo sem dor de cabeça",
                  "Seca até o chão molhado", "Durante a chuva, a roupa seca", "Conforto o dia todo", "", None,
                  "O chinelo velho escorrega no piso molhado", "Monta sem quebrar a cabeça", "Troca o piso sem quebradeira",
                  "Segura firme o celular", "Vem com a trava de segurança para o armário", "Prepare com menos óleo", "Aguenta 20 kg na parede",
                  "A alça segura a bolsa no ombro", "Tira a mancha do sofá", "Aperta o botão e pronto", "Não amassa na mala",
                  "Não marca a roupa por baixo"):
        assert promessas.promessa(texto) == "", texto


def test_o_que_o_produto_faz_pelo_nome_dele_nao_e_promessa():
    assert promessas.promessa("Ele massageia o pescoço", "Massageador de Pescoço Elétrico") == ""
    assert promessas.promessa("Alinha a postura", "Corretor Postural") == ""
    assert promessas.promessa("O travesseiro ortopédico", "Travesseiro Ortopédico") == ""
    assert promessas.promessa("Não marca o corpo", "Calcinha Sem Marcar") == ""
    # A promessa por cima do que ele faz continua sendo uma.
    assert promessas.promessa("Massageia e alivia a dor", "Massageador de Pescoço") == promessas.PROMETE_SAUDE
    assert promessas.promessa("Massageia os pés", "Chinelo Slide") == promessas.PROMETE_SAUDE


def test_a_frase_do_comeco_a_vantagem_e_a_capa_nao_prometem(monkeypatch):
    # "Meu pé não cansa o dia todo" abriu a amostra de um chinelo do servidor, em 24/12/2026.
    anotados = []
    monkeypatch.setattr(edicao_video.registro_processos, "registrar",
                        lambda robo, processo, resultado, detalhe="", ok=True, **_: anotados.append((processo, resultado, detalhe)))
    porque = edicao_video.por_que_a_frase_do_comeco_nao_serve
    assert porque("Meu pé não cansa o dia todo", "Chinelo") == promessas.PROMETE_SAUDE
    assert porque("Agora eu tiro o sapato na porta", "Chinelo") == ""
    assert edicao_video.por_que_a_frase_nao_serve("Chinelo Que Alivia", "Chinelo") == promessas.PROMETE_SAUDE
    textos = edicao_video._sem_promessa_nos_textos(
        {"vantagem": "Alivia o cansaço", "gancho": "O pé fica livre", "chamada": "Garanta o seu"}, "Chinelo")
    assert textos == {"vantagem": "", "gancho": "O pé fica livre", "chamada": "Garanta o seu"}
    assert anotados == [(edicao_video.PROCESSO_DA_PROMESSA, edicao_video.PROMESSA_TIRADA, "a vantagem")]


def test_os_textos_dos_estilos_nao_prometem():
    bruto = [{"inicio": 1, "texto": "Massageia o pescoço"}, {"inicio": 4, "texto": "Alivia a dor"},
             {"inicio": 7, "texto": "Cabe na bolsa"}, {"inicio": 10, "texto": "Garanta o seu"}]
    do_produto = estilos_da_edicao._textos_curtos(bruto, 15, nome="Massageador de Pescoço")
    assert [texto["texto"] for texto in do_produto] == ["Massageia o pescoço", "Cabe na bolsa"]
    assert [texto["texto"] for texto in estilos_da_edicao._textos_curtos(bruto, 15)] == ["Cabe na bolsa"]
