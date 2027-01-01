"""
promessas: o que nenhum texto nosso dos vídeos da Shopee Vídeo promete (a frase do começo, a vantagem, a capa, os textos da
Zoeira e do Dinâmico e a narração por voz de IA).
"""
import edicao_video
import estilos_da_edicao
import narracao_shopee_video
import promessas


def test_a_vida_inteira_que_cabe_e_exagero_e_a_que_dura_e_promessa():
    # A mochila de 27/12/2026: "Cabe a vida inteira" saía, e a historinha sem graça ganhava por uma linha.
    for texto in ("Cabe a vida inteira", "Coube a vida toda aqui", "Levo a vida inteira nas costas"):
        assert promessas.promessa(texto) == "", texto
    for texto in ("Dura a vida inteira", "Pra uma vida toda", "É companheira pra vida toda, a vida inteira"):
        assert promessas.promessa(texto) == promessas.PROMETE_DEMAIS, texto


def test_nenhum_texto_faz_graca_de_enganar_alguem():
    # O vídeo do piso que o Rafael pediu na Fábrica (27/12/2026, 19h22), no estilo Zoeira.
    for texto in ("Decidi enganar o proprietário do imóvel", "Enganei a dona do apartamento", "Menti pro meu marido sobre o preço",
                  "Passei a perna no síndico"):
        assert promessas.promessa(texto, "Piso Vinílico") == promessas.ENGANA_ALGUEM, texto
    for texto in ("Parece madeira e engana todo mundo", "Meu marido jura que é madeira", "Mostrei pro proprietário e ele amou"):
        assert promessas.promessa(texto, "Piso Vinílico") == "", texto
    assert promessas.ENGANA_ALGUEM in narracao_shopee_video.PROIBIDAS


def test_a_funcao_que_ninguem_mostrou_so_vai_com_prova():
    # O relógio de 27/12/2026: "Ouço som sem o celular", com a tela só no controle da música.
    for texto in ("Ouço som sem o celular", "Funciona sem internet", "Não precisa de celular", "Ligo sem usar o telefone"):
        assert promessas.sem_prova(texto, "Relógio Smartwatch Bluetooth", a_imagem_confere=True), texto
        assert not promessas.sem_prova(texto, "Relógio 4G com Chip e Memória", a_imagem_confere=True), texto
    for texto in ("Dirijo sem o celular na mão", "Controlo a música no pulso", "Ando sem o celular no bolso"):
        assert not promessas.sem_prova(texto, "Suporte Veicular", a_imagem_confere=True), texto


def test_o_kit_so_vai_no_que_vem_em_kit():
    # O blush de 28/12/2026: "Ganhei este kit de presente", com um blush só na caixa.
    for nome in ("Blush Laranja 6,5g", "Garrafa Térmica 500 ml", "Aspirador 3 em 1 120W", "Relógio Smartwatch 5.3", ""):
        for texto in ("Ganhei este kit de presente", "Meu conjunto chegou", "Montei o jogo completo"):
            assert promessas.sem_prova(texto, nome, a_imagem_confere=True), (texto, nome)
    for nome in ("Kit 7 Peças Bowl", "Aparelho de Jantar 20 Peças", "6 Taças de Vidro", "2 Cadeiras de Jantar", "Conjunto de Moletom",
                 "Jogo de Panelas", "10x Caneta Gel", "Três Potes Herméticos"):
        assert promessas.sem_prova("Ganhei este kit de presente", nome, a_imagem_confere=True) == "", nome
    assert promessas.sem_prova("O jogo prende a família toda", "Quebra-cabeça") == ""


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
                          ("Achei o chinelo que não marca os pés", promessas.PROMETE_DEMAIS),
                          ("A cor firme não sai", promessas.PROMETE_DEMAIS), ("A cor do tecido não solta", promessas.PROMETE_DEMAIS),
                          ("Tem sola que gruda", promessas.PROMETE_DEMAIS),
                          # As da amostra das 17h02 de 24/12/2026.
                          ("O tecido estica sem apertar nada", promessas.PROMETE_DEMAIS),
                          ("As alças não machucam os ombros", promessas.PROMETE_DEMAIS),
                          ("Nenhum elástico marca a minha pele", promessas.PROMETE_DEMAIS),
                          ("O fundo aguenta até tijolo", promessas.PROMETE_DEMAIS),
                          # As do perfume de 26/12/2026.
                          ("Achei o perfume que fixa o dia todo", promessas.PROMETE_DEMAIS), ("Alta fixação", promessas.PROMETE_DEMAIS),
                          ("Achei na Shopee o perfume que fixa", promessas.PROMETE_DEMAIS),
                          ("Fica cheirosa a noite toda", promessas.PROMETE_DEMAIS), ("Esse batom não sai", promessas.PROMETE_DEMAIS)):
        assert promessas.promessa(texto) == porque, texto
    for texto in ("Já sei com que roupa eu vou na festa", "Garanta o seu aqui embaixo", "Arruma tudo sem dor de cabeça",
                  "Seca até o chão molhado", "Durante a chuva, a roupa seca", "Conforto o dia todo", "", None,
                  "O chinelo velho escorrega no piso molhado", "Monta sem quebrar a cabeça", "Troca o piso sem quebradeira",
                  "Segura firme o celular", "Vem com a trava de segurança para o armário", "Prepare com menos óleo",
                  "Aguenta 20 kg na parede", "Aguenta até 20 kg", "Liga sem apertar o botão", "Marca a página do livro",
                  "A alça segura a bolsa no ombro", "Tira a mancha do sofá", "Aperta o botão e pronto", "Não amassa na mala",
                  "Não marca a roupa por baixo", "A cor que não sai de moda", "O pó gruda no pano", "Uma cor para cada roupa",
                  "Fixa na parede sem furo", "Fixa em segundos", "Um cheirinho bom na casa", "Combina com o batom"):
        assert promessas.promessa(texto) == "", texto


def test_resultado_no_corpo_de_quem_usa_e_promessa():
    # A amostra das 15h11 de 24/12/2026, com o vídeo de um kit de cabelo: a frase do começo e a capa.
    for texto in ("Meu cabelo parou de cair no banho", "Kit para crescer cabelo", "O cabelo não cai mais", "Chega de queda de cabelo",
                  "Os fios caem no pente", "Os fios crescem mais rápido", "Barba que cresce cheia", "Tônico para o crescimento dos cílios",
                  "Clareia a pele em casa", "Clareou as axilas", "Dentes mais brancos", "Some com as manchas do rosto",
                  "Acaba com as espinhas", "Adeus olheiras", "Perdi 5 quilos", "Seca barriga", "Queima a gordura toda", "Barriga chapada",
                  "Aumenta a imunidade", "Baixa o colesterol"):
        assert promessas.promessa(texto) == promessas.PROMETE_NO_CORPO, texto
    for texto in ("O cabelo não cai no rosto", "Prende o cabelo todo", "Shampoo, máscara e tônico num kit só", "Cheiro de cravo da Índia",
                  "Seca 8 quilos de roupa", "Um kit inteiro pro meu cabelo", "Tira a gordura do fogão", "A planta cresce na sala",
                  "O quarto fica mais claro", "Queima devagar e perfuma", "O fio não embola", "Esconde os fios da TV"):
        assert promessas.promessa(texto) == "", texto
    # A chamada do achadinho das 12h21 de 25/12/2026, um sérum para o cabelo.
    for texto in ("Acorde com o cabelo mais forte e cheio", "Cabelo forte e saudável em casa", "Fortalece os fios", "Seus cílios mais longos",
                  "Pele lisinha e sem manchas", "O rosto mais firme e jovem", "Unhas bem mais fortes"):
        assert promessas.promessa(texto) == promessas.PROMETE_NO_CORPO, texto
    for texto in ("Deixe a barba sempre bem alinhada e pronta", "Prende até o cabelo cheio", "Seca o cabelo grosso", "Um cheiro forte no cabelo não",
                  "Prende bem forte", "O rosto fica fresquinho", "A pele fica cheirosa", "Fio mais longo, alcança a tomada",
                  "O fio é forte e não embola"):
        assert promessas.promessa(texto) == "", texto
    # O corpo mais fino ou mais firme também, na amostra das 16h41 de 24/12/2026, com um conjunto de calcinha e sutiã.
    for texto in ("A cintura alta firma o corpo", "O bojo molda bem no corpo", "Modela a cintura", "Levanta bumbum",
                  "Afina a barriga"):
        assert promessas.promessa(texto) == promessas.PROMETE_NO_CORPO, texto
    for texto in ("Firma a prateleira na parede", "Levanta a tampa e pronto", "O modelo azul veste bem", "A cinta abraça a cintura"):
        assert promessas.promessa(texto) == "", texto
    assert promessas.promessa("Modela a cintura", "Cinta Modeladora") == "" != promessas.promessa("Modela a cintura", "Modelo Novo")
    assert promessas.promessa("Tira o cravo de primeira", "Removedor de Cravos Elétrico") == ""
    # O nome do produto não libera o resultado: quem vê o vídeo não tem como conferir.
    assert promessas.promessa("Faz o cabelo crescer", "Tônico do Crescimento Capilar") == promessas.PROMETE_NO_CORPO


def test_a_boca_e_a_pele_que_param_de_ressecar_sao_promessa():
    # As frases do óleo labial na amostra das 5h43 de 27/12/2026.
    for texto in ("Pare de sofrer com a boca descamando", "Meus lábios não ressecam mais", "Minha boca nunca mais descascou",
                  "Nunca mais fiquei com a boca seca", "Acabou a boca rachada no frio", "Adeus, calcanhar rachado",
                  "Chega de ressecamento na pele", "Meu cabelo não resseca mais"):
        assert promessas.promessa(texto, "Óleo Labial Hidratante") == promessas.PROMETE_NO_CORPO, texto
    for texto in ("Lábios hidratados o dia inteiro", "POV: você come no carro sem derrubar nada", "Cozinhe sem sujar quase nada"):
        assert promessas.promessa(texto) == promessas.PROMETE_DEMAIS, texto
    for texto in ("Minha boca ficou macia e hidratada", "Descasca o alho sem sujar a mão", "Descasca o fio em um segundo",
                  "A mão segura firme e descasca tudo", "A roupa seca na varanda", "Eu: derrubo o lanche no banco do carro",
                  "O cabelo seca enquanto eu me arrumo"):
        assert promessas.promessa(texto) == "", texto


def test_resultado_com_prazo_e_promessa():
    # A aula 137 do curso 26 (27/12/2026): "elimine", "acabe com" e "em 12 dias" são o que mais dá vídeo restrito.
    for texto in ("Elimine manchas em 12 dias", "Resultado em 7 dias", "Cabelo novo em três lavagens", "Mudou em só uma semana",
                  "Senti diferença já no primeiro uso", "Brilha desde a primeira aplicação", "Resultado imediato", "Em 1 mês já não parece o mesmo"):
        assert promessas.promessa(texto) == promessas.PROMETE_COM_PRAZO, texto
    for texto in ("Coube a roupa de 3 dias", "Foi comigo em 5 dias de praia", "Pipoca pronta em 5 minutos", "Usei no primeiro dia de aula",
                  "Paguei e chegou", "Em casa todo mundo quer um", "Um para cada dia da semana"):
        assert promessas.promessa(texto) == "", texto
    # "Mancha", sozinha: a do sofá pode, a da pele não.
    assert promessas.promessa("Some com as manchas", "Escova Elétrica Limpa Estofado") == ""
    assert promessas.promessa("Some com as manchas", "Creme Clareador de Axilas 60g") == promessas.PROMETE_NO_CORPO


def test_o_que_o_produto_faz_pelo_nome_dele_nao_e_promessa():
    assert promessas.promessa("Ele massageia o pescoço", "Massageador de Pescoço Elétrico") == ""
    assert promessas.promessa("Alinha a postura", "Corretor Postural") == ""
    assert promessas.promessa("O travesseiro ortopédico", "Travesseiro Ortopédico") == ""
    assert promessas.promessa("Não marca o corpo", "Calcinha Sem Marcar") == ""
    # A promessa por cima do que ele faz continua sendo uma.
    assert promessas.promessa("Massageia e alivia a dor", "Massageador de Pescoço") == promessas.PROMETE_SAUDE
    # Com o acento também: "Alívio imediato do estresse" passou no brinquedo de apertar de 27/12/2026, que tem o alívio no nome.
    for texto in ("Alívio imediato do estresse", "Um alivio para as costas", "Aliviou na hora"):
        assert promessas.promessa(texto, "Brinquedo Sensorial de Alívio de Estresse") == promessas.PROMETE_SAUDE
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


def test_a_frase_so_afirma_o_que_alguem_disse_ou_mostrou():
    # O vestido de tecido fluido de 26/12/2026 abriu com "o vestido com fenda que estica", e ninguém tinha dito nem mostrado isso.
    vestido = "Vestido Longo Feminino Fenda Plus Size Acinturado Forro Tecido Fluido"
    frase, porque = "Achei na Shopee o vestido com fenda que estica", edicao_video.por_que_a_frase_do_comeco_nao_serve
    assert porque(frase, vestido, True) == promessas.AFIRMA_SEM_PROVA
    assert porque(frase, vestido + " Malha Canelada", True) == "" == porque(frase, vestido, True, dito=vestido + " ele estica bem")
    assert porque(frase, vestido, True, visto="as mãos puxam o tecido") == ""
    for texto, prova in (("Impermeável de verdade", "Bolsa Impermeável"), ("Não fica transparente", "Calça com Forro"),
                         ("Seca rápido no varal", "Toalha Dry Fit"), ("À prova d'água", "Caixa de Som À Prova d'Água")):
        assert promessas.sem_prova(texto, "Produto Novo") == promessas.AFIRMA_SEM_PROVA and promessas.sem_prova(texto, prova) == "", texto
    assert promessas.sem_prova("O vestido para a festa", vestido) == "" == promessas.sem_prova(None)
    # O material e o que imagem nenhuma prova: só com o nome ou a fala dizendo.
    for texto, prova in (("Bolsa de couro de verdade", "Bolsa Feminina Couro Ecológico"), ("Tecido 100% algodão", "Camiseta de Algodao"),
                         ("Água gelada por 24 horas", "Garrafa Térmica 24 horas"), ("Fica fresquinha a noite toda", "Pijama 12h Fresco"),
                         ("Não vaza na mochila", "Pote Hermético"), ("Dispensa ferro", "Camisa Que Não Amassa"),
                         ("Toque acetinado que não faz bolinha", "Jogo de Lençol Anti Bolinhas")):
        assert promessas.sem_prova(texto, "Produto Novo") == promessas.AFIRMA_SEM_PROVA and promessas.sem_prova(texto, prova) == "", texto
    # A garrafa virada um segundo na imagem não prova que ela não vaza na bolsa (26/12/2026).
    vaza, virada = "Não vaza nada dentro da bolsa", "a garrafa de cabeça para baixo, sem vazar"
    assert promessas.sem_prova(vaza, "Garrafa Térmica 1L", virada) == promessas.AFIRMA_SEM_PROVA
    assert promessas.sem_prova(vaza, "Garrafa Térmica 1L", virada, a_imagem_confere=True) == promessas.AFIRMA_SEM_PROVA
    assert promessas.sem_prova(vaza, "Garrafa Térmica 1L Tampa Vedada") == ""
    # O pote vazio na mão também não (01/01/2027, no kit de marmitas com travas laterais).
    marmitas = "Kit 10 Marmita Potes 800ml com Travas Laterais BPA FREE"
    for frase in ("Trava firme e nada vaza", "Nunca vaza na mochila"):
        assert promessas.sem_prova(frase, marmitas, "a mão fecha o pote vazio", a_imagem_confere=True) == promessas.AFIRMA_SEM_PROVA
        assert promessas.sem_prova(frase, marmitas + " e Vedação", a_imagem_confere=True) == ""
    for texto in ("Tira as bolinhas da roupa", "Conforto o dia todo", "Estojo com elásticos", "Corta piso e cerâmica", "Guarda sem amarrotar", "Vazio cabe na gaveta"):
        assert promessas.sem_prova(texto, "Produto Novo") == "", texto
    # A da 1ª resposta e a vantagem também saem; com a fala dizendo, ficam.
    textos = {"gancho": "O tecido estica", "vantagem": "Estica e volta"}
    assert edicao_video._sem_promessa_nos_textos(dict(textos), vestido) == {"gancho": "", "vantagem": ""}
    com_a_fala = dict(textos, legendas=[(0.0, 2.0, "ele estica bastante")])
    assert edicao_video._sem_promessa_nos_textos(dict(com_a_fala), vestido) == com_a_fala


def test_a_queixa_do_produto_dos_outros_promete_que_o_nosso_nao_tem_o_defeito():
    # Os exemplos do relógio de 27/12/2026: as duas primeiras abriram o vídeo, e a terceira foi para a tela no meio dele. O anúncio não
    # falava da bateria, da pulseira nem do material.
    relogio, porque = "Relógio Inteligente Smartwatch Pulseira Silicone", edicao_video.por_que_a_frase_do_comeco_nao_serve
    for frase in ("Chega de relógio que trava no pulso", "Chega de relógio que descarrega rápido", "Eu: meu relógio vive descarregando",
                  "Pare de comprar relógio que quebra", "Cansada de ficar com o relógio sem bateria", "Nunca mais comprei fone que falha"):
        assert porque(frase, relogio, frase.startswith("Eu:"), dito=relogio) == promessas.AFIRMA_SEM_PROVA, frase
    assert promessas.promessa("O material resiste ao uso diário") == promessas.PROMETE_DEMAIS
    assert promessas.promessa("Aguenta o dia a dia") == promessas.PROMETE_DEMAIS == promessas.promessa("A bateria dura dias")
    assert promessas.promessa("Cansada de sandália que machuca") == promessas.PROMETE_DEMAIS
    # A pergunta que abre o vídeo diz a mesma coisa.
    for frase in ("Seu relógio descarrega rápido? Olha isso", "O seu guarda-chuva quebra com vento? Olha isso"):
        assert porque(frase, relogio, dito=relogio) == promessas.AFIRMA_SEM_PROVA, frase
    assert porque("Sua mochila machuca o ombro? Olha isso", "Mochila Escolar") == promessas.PROMETE_DEMAIS
    # Com o nome do anúncio ou a fala dizendo, a frase pode.
    for frase, prova in (("Chega de relógio que descarrega rápido", relogio + " Bateria 10 Dias"),
                         ("Pulseira resistente", "Relógio Resistente à Água"), ("Chega de sacola que rasga", "Sacola Reforçada 30kg"),
                         ("Chega de garrafa que vaza", "Garrafa Com Vedação"), ("Alça reforçada", "Mochila Alça Reforcada")):
        assert promessas.sem_prova(frase, "Produto Novo") == promessas.AFIRMA_SEM_PROVA and promessas.sem_prova(frase, prova) == "", frase
    assert porque("Chega de relógio que descarrega rápido", relogio, dito=relogio + " e a bateria dele dura") == ""
    # O incômodo que o vídeo mostra resolvido continua valendo.
    for frase in ("Pare de torcer o pano na mão", "Chega de gaveta bagunçada", "Eu: nunca acho nada nesta gaveta", "Pare de furar a parede",
                  "Quem resiste a essa mochila", "Não resisti a essa mochila", "Pare de quebrar a cabeça com fio solto",
                  "Achei na Shopee a serra que não trava", "A alça solta vira pochete", "Seu gelo nunca sai da forma? Olha isso",
                  "Sua gaveta não fecha? Olha isso", "Sua casa sem fio solto"):
        assert promessas.promessa(frase) == "" == promessas.sem_prova(frase, "Produto Novo"), frase
    # Nem os textos dos estilos nem a voz, e a IA já recebe a regra.
    curtos = [{"inicio": n * 3, "texto": texto} for n, texto in enumerate(("O material resiste a tudo", "Alça reforçada", "Cabe na bolsa"))]
    assert [texto["texto"] for texto in estilos_da_edicao._textos_curtos(curtos, 15, nome=relogio)] == ["Cabe na bolsa"]
    assert narracao_shopee_video.por_que_a_voz_nao_diz("Chega de relógio que trava.", relogio) == promessas.AFIRMA_SEM_PROVA
    assert "Chega de relógio que descarrega" in edicao_video.PROMPT_DA_FRASE_DO_COMECO


def test_os_outros_textos_tambem_pedem_a_prova():
    # A capa só tem o nome; os textos dos estilos e a voz passam depois pelos quadros da hora deles, que provam o tecido esticando,
    # mas não o que imagem nenhuma mostra.
    assert edicao_video.por_que_a_frase_nao_serve("Vestido Que Estica", "Vestido Longo") == promessas.AFIRMA_SEM_PROVA
    assert edicao_video.por_que_a_frase_nao_serve("Vestido Que Estica", "Vestido Longo Canelado") == ""
    curtos = [{"inicio": n * 3, "texto": texto} for n, texto in enumerate(("Estica de verdade", "Seca rápido no varal", "Bolsa de couro"))]
    assert [texto["texto"] for texto in estilos_da_edicao._textos_curtos(curtos, 15, nome="Vestido Longo")] == ["Estica de verdade"]
    assert narracao_shopee_video.por_que_a_voz_nao_diz("Olha só, seca rápido.", "Vestido") == promessas.AFIRMA_SEM_PROVA
    assert {promessas.AFIRMA_SEM_PROVA, promessas.PROMETE_COM_PRAZO} <= set(narracao_shopee_video.PROIBIDAS)


def test_os_textos_dos_estilos_nao_prometem():
    bruto = [{"inicio": 1, "texto": "Massageia o pescoço"}, {"inicio": 4, "texto": "Alivia a dor"},
             {"inicio": 7, "texto": "Cabe na bolsa"}, {"inicio": 10, "texto": "Garanta o seu"}]
    do_produto = estilos_da_edicao._textos_curtos(bruto, 15, nome="Massageador de Pescoço")
    assert [texto["texto"] for texto in do_produto] == ["Massageia o pescoço", "Cabe na bolsa"]
    assert [texto["texto"] for texto in estilos_da_edicao._textos_curtos(bruto, 15)] == ["Cabe na bolsa"]
