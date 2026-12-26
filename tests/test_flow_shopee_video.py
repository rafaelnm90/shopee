"""flow_shopee_video: o teste da P229 1 monta o pedido no Flow como mapeado, só gera com tudo conferido e o log público não tem o produto."""
import contextlib
import io
import json
import os
from xml.sax.saxutils import quoteattr

import pytest
from PIL import Image

import db
import flow_shopee_video as flow

CUSTOS = {"Omni 1.2 Flash": 24, "Omni 1.1 Flash": 12, "Veo 3.1 - Lite": 10}
SELETOR = flow.PACOTE_DO_SELETOR
# O arquivo que o Baixar do Flow deixa no celular (o nome é o título que o Flow dá ao vídeo).
BAIXADO = "/sdcard/Download/Mulher usando o copo.mp4"
MENU_DO_VIDEO = (("Gostei", 278, ""), ("Renomear", 425, ""), ("Reutilizar comando", 530, ""), ("Favorito", 635, ""),
                 ("Baixar", 740, "baixar"), ("Enviar", 845, ""), ("Compartilhar", 950, ""),
                 ("Compartilhar no YouTube", 1055, ""), ("Enviar feedback", 1202, ""))
# A imagem do modo Imagem (19/11): o arquivo que o Baixar deixa no celular e o menu do Mais opções dela.
IMAGEM_BAIXADA = "/sdcard/Download/Retrato.png"
MENU_DA_IMAGEM = (("Gostei", 278, ""), ("Renomear", 425, ""), ("Reutilizar comando", 530, ""), ("Favorito", 635, ""),
                  ("Copiar", 740, ""), ("Baixar", 845, "baixar_imagem"), ("Enviar", 950, ""),
                  ("Compartilhar", 1055, ""), ("Enviar feedback", 1202, ""))


def _no(caixa, classe="android.view.View", desc="", texto="", pacote=flow.PACOTE, clicavel=True, rid="", marcado=False,
        foco=False, ligado=True):
    x1, y1, x2, y2 = caixa
    return (f'<node index="0" text={quoteattr(texto)} resource-id={quoteattr(rid)} class="{classe}" '
            f'package="{pacote}" content-desc={quoteattr(desc)} clickable="{str(clicavel).lower()}" '
            f'checked="{str(marcado).lower()}" focused="{str(foco).lower()}" enabled="{str(ligado).lower()}" '
            f'visible-to-user="true" bounds="[{x1},{y1}][{x2},{y2}]" />')


class Campo:
    def __init__(self, celular):
        self.celular, self.exists = celular, True

    def set_text(self, texto):
        # O campo em foco: o nome do projeto no Renomear, ou o texto do pedido.
        if self.celular.tela == "renomear":
            if not self.celular.nome_nao_entra:
                self.celular.nome_no_campo = texto
        elif self.celular.tela == "estender":
            self.celular.texto_do_estender = texto
        else:
            self.celular.texto = texto


class Resposta:
    def __init__(self, output=""):
        self.output = output


class Flow:
    """O celular de mentira com o Flow: as telas mapeadas em 15/11/2026 e o que cada toque faz."""

    def __init__(self, custos=CUSTOS, termos=False):
        self.custos, self.termos = custos, termos
        self.tela, self.texto, self.modelo, self.foto = "fora", "", "Omni 1.2 Flash", False
        self.folha = self.lista = self.marcada = self.gerado = False
        self.na_galeria, self.comandos, self.toques = "", [], []
        # Depois do Gerar: quantas leituras o quadrado mostra "Gerando…", de que modelo é o vídeo pronto
        # e o que o Baixar faz.
        self.gerando_leituras, self.modelo_do_video, self.filtro = 0, "", False
        # Quantas leituras o "Gerando…" dura e em qual delas ele some da tela (como no vídeo 3, 15/11).
        self.leituras_ao_gerar, self.piscar_na_leitura = 2, None
        # Um vídeo gerado antes no projeto (o modelo dele), mais abaixo na grade, e se o robô o abriu.
        self.video_de_antes, self.abriu_o_de_antes = "", False
        self.falha_ao_gerar = self.baixado = False
        # A janela "Baixar vídeo" (15/11): o 720p "Tamanho original" vem marcado e o 1080p fica livre
        # (sem custo na tela); o 4K pede outro plano. Os toques no plano ficam em toques_proibidos.
        self.original_marcado, self.maior_marcado, self.toques_proibidos = True, False, []
        self.sem_1080p = self.custo_no_1080p = self.aviso_de_credito = self.maior_nao_marca = False
        self.geracoes, self.puxados = 0, []
        # A lista do início, de cima para baixo (o projeto novo entra no alto), quantos projetos cabem na
        # tela e quanto ela rolou; o projeto aberto, o nome no campo do Renomear e os toques fora do
        # projeto do robô (o Novo e outro projeto). O do robô o Rafael renomeou em 15/11.
        self.projetos, self.cabem, self.rolagem = ["nov. 15, 12:09\u202fPM", "Shopee Video"], 4, 0
        self.aberto, self.nome_no_campo, self.nome_nao_entra = "", "", False
        self.fora_do_projeto = []
        # As versões do vídeo aberto (o modelo de cada uma) e a que aparece; vazio = só a do vídeo gerado.
        self.versoes, self.versao = [], 0
        # Como no app (15/11): a coluna das versões só aparece algumas leituras depois do player.
        self.atraso_das_versoes, self.leituras_do_video = 2, 0
        # Quantas vezes o vídeo aberto mostra "Falha ao carregar o vídeo" no player (visto em 16/11) e se
        # a abertura de agora é uma delas.
        self.falhas_ao_carregar, self.falha_no_player = 0, False
        # O Estender (P246 1, mapeado em 16/11): o texto na caixa do painel, o rótulo da duração, quantas vezes o
        # Gerar do painel foi tocado (com o texto que levou), quantas leituras do projeto a versão estendida leva
        # para ficar pronta e as versões que cada Baixar baixou.
        self.texto_do_estender, self.rotulo_da_duracao, self.extensoes, self.texto_estendido = "", "Estender 8s", 0, ""
        self.leituras_ao_estender, self.estendendo_leituras, self.baixadas = 2, 0, []
        # Depois do Gerar do Estender, quantas leituras do vídeo aberto o Flow leva para mostrar a continuação sendo
        # gerada ("2 de 2", "Gerando…"); fechado à força antes disso, ele a perde, e o vídeo fica com uma versão só
        # (visto no 1º vídeo de IA de 16 s da produção, 17/11).
        self.atraso_da_continuacao, self.continuacao_pendente, self.continuacao_perdida = 0, 0, False
        # A tela Conta (a foto da conta no alto do início, como na gravação do Rafael de 14/11): o saldo do Flow e
        # quantas vezes ela foi aberta.
        self.saldo, self.contas_abertas = 1050, 0
        # O modo Imagem (P253 1, mapeado em 18/11 e 19/11): o modo do pedido, o custo que a folha mostra na imagem
        # (0 no app), quantas leituras o "Gerando…" da imagem dura, os textos dos Gerar da imagem, se a janela
        # "Baixar imagem" vem com o tamanho original marcado e se o arquivo da imagem está no celular.
        self.modo, self.custo_da_imagem, self.imagem_leituras, self.textos_das_imagens = "video", 0, 0, []
        # Se cada Gerar da imagem levou a foto de referência (a imagem de teste da P253 1) e se o Adicionar deixa de pôr
        # a foto no pedido.
        self.fotos_das_imagens, self.foto_nao_entra = [], False
        self.imagem_pronta = self.imagem_baixada = self.imagem_nao_baixa = self.imagem_falha = False
        self.imagens_feitas = 0
        # Como no app (a amostra nº 10, 21/11): o Flow dá o mesmo nome às imagens do mesmo pedido, e a de antes continua
        # no projeto, abaixo da nova.
        self.nome_fixo_das_imagens = False
        self.original_da_imagem = True
        # O vídeo gerado depois de uma imagem (P260 1) fica no 1º lugar da grade, e a imagem passa ao 2º, como no app.
        self.video_depois_da_imagem = False
        # O modelo marcado no modo Imagem e os da lista dele.
        self.modelo_da_imagem, self.lista_da_imagem = "Nano Banana 2.1", ("Nano Banana 2.1", "Outra Imagem")

    def modelo_atual(self):
        return self.modelo_da_imagem if self.modo == "imagem" else self.modelo

    def continuacao_registrada(self):
        return self.extensoes > 0 and not self.continuacao_perdida and self.continuacao_pendente <= 0

    def estendendo(self):
        return self.continuacao_registrada() and self.estendendo_leituras > 0

    def extensao_pronta(self):
        return self.continuacao_registrada() and self.estendendo_leituras <= 0

    def versoes_do_gerado(self):
        return self.versoes or ([self.modelo_do_video, ""] if self.extensao_pronta() else [self.modelo_do_video])

    # --- o que o uiautomator2 faz
    def app_start(self, pacote, stop=False, wait=False):
        if stop and self.continuacao_pendente > 0:
            self.continuacao_pendente, self.continuacao_perdida = 0, True
        self.tela, self.rolagem = "inicio", 0

    def screen_on(self):
        pass

    def press(self, tecla):
        # O voltar do Android: da tela Conta, de volta ao início.
        if tecla == "back" and self.tela == "conta":
            self.tela = "inicio"

    def window_size(self):
        return 1080, 2400

    def swipe(self, x1, y1, x2, y2, duracao=0):
        # O dedo de baixo para cima desce a lista do início, 3 projetos por vez, até o fim dela.
        if self.tela == "inicio" and y2 < y1:
            self.rolagem = min(self.rolagem + 3, max(0, len(self.projetos) - self.cabem))

    def __call__(self, **seletor):
        return Campo(self)

    def push(self, origem, destino):
        self.na_galeria = destino.rsplit("/", 1)[-1]

    def shell(self, partes):
        self.comandos.append(partes)
        if partes and partes[0] == "rm" and IMAGEM_BAIXADA in partes:
            self.imagem_baixada = False
        if partes and partes[0] == "find" and "*.png" in partes:
            return Resposta(f"1763216000 345678 {IMAGEM_BAIXADA}\n" if self.imagem_baixada else "")
        if partes and partes[0] == "find" and "*.mp4" not in partes:
            return Resposta("")
        if partes and partes[0] == "find":
            return Resposta(f"1763216000 2345678 {BAIXADO}\n" if self.baixado else "")
        return Resposta(self.na_galeria if "content" in partes else "")

    def pull(self, origem, destino):
        self.puxados.append(origem)
        if origem == IMAGEM_BAIXADA:
            Image.new("RGB", (96, 172), (90, 120, 200)).save(destino, "PNG")
            return
        # Cada Baixar traz o arquivo da versão que estava à vista.
        with open(destino, "wb") as arquivo:
            arquivo.write(b"\0" * 2048 + str(self.baixadas[-1] if self.baixadas else 0).encode())

    def nos(self):
        """(caixa, xml do nó, o que o toque faz) da tela de agora."""
        nos = []
        if self.tela == "inicio":
            # A foto da conta no alto do início (mapeada no celular do robô em 19/11): a descrição começa com "Perfil".
            nos.append(((936, 163, 1034, 265), _no((936, 163, 1034, 265), "android.widget.ImageView",
                                                   "Perfil, Maria Exemplo"), "conta"))
            nos.append(((775, 908, 1038, 1034), _no((775, 908, 1038, 1034), "android.widget.Button", "Novo"), "novo"))
            for i, nome in enumerate(self.projetos[self.rolagem:self.rolagem + self.cabem]):
                # Como no Flow (15/11): a descrição diz o título e, com algo dentro, quantos vídeos e
                # imagens o projeto tem; cada linha tem o seu Mais opções à direita.
                y = 1076 + 273 * i
                desc = f"O título do projeto é {nome}" + (", 1 vídeo, 4 imagens" if nome == "Shopee Video" else "")
                nos += [((42, y, 891, y + 252), _no((42, y, 891, y + 252), desc=desc, clicavel=False), f"abrir:{nome}"),
                        ((912, y + 63, 1038, y + 189), _no((912, y + 63, 1038, y + 189), "android.widget.Button",
                                                           "Mais opções"), "proibido")]
            if self.termos:
                nos.append(((0, 2300, 1080, 2400), _no((0, 2300, 1080, 2400), texto="Aceitar os Termos de Serviço"), ""))
        elif self.tela == "conta":
            # A tela Conta, como no celular do robô (19/11): a conta (com a foto dela, que também diz "Perfil"), o
            # saldo na descrição de uma View e o Ver atividade (que o robô nunca toca).
            nos += [((42, 152, 168, 278), _no((42, 152, 168, 278), "android.widget.Button", "Voltar"), "inicio"),
                    ((42, 420, 1038, 588), _no((42, 420, 1038, 588), desc="Maria Exemplo\nmaria@exemplo.com\nPRO"),
                     "proibido"),
                    ((84, 456, 190, 554), _no((84, 456, 190, 554), "android.widget.ImageView",
                                              "Perfil, Maria Exemplo"), "proibido"),
                    ((126, 760, 1038, 828), _no((126, 760, 1038, 828), desc=f"{self.saldo} créditos do Google Flow",
                                                clicavel=False), ""),
                    ((84, 852, 996, 936), _no((84, 852, 996, 936), "android.widget.Button", "Ver atividade"),
                     "proibido"),
                    # Mais abaixo, os links dos termos e da privacidade: não são a tela de termos.
                    ((42, 2140, 1038, 2210), _no((42, 2140, 1038, 2210), "android.widget.Button",
                                                 "Termos de Serviço"), "proibido"),
                    ((42, 2270, 1038, 2354), _no((42, 2270, 1038, 2354), "android.widget.Button",
                                                 "Aviso de Privacidade"), "proibido")]
        elif self.tela == "menu_projeto":
            # O menu do Mais opções do alto do projeto (15/11): o robô só pode tocar no Renomear.
            nos.append(((0, 0, 1080, 2520), _no((0, 0, 1080, 2520), desc="Dispensar menu"), "projeto"))
            nos += [((565, y1, 975, y2), _no((565, y1, 975, y2), "android.widget.Button", nome), acao)
                    for nome, y1, y2, acao in (("Renomear", 278, 383, "renomear"), ("Grade: Grande", 383, 488, ""),
                                                ("Ver lixeira", 530, 635, "proibido"),
                                                ("Excluir projeto", 677, 782, "proibido"))]
        elif self.tela == "renomear":
            # O Renomear (15/11): o nome num campo no alto, em foco, com o ✓ e o ✕ sem descrição ao lado.
            nos += [((0, 152, 1080, 278), _no((0, 152, 1080, 278), "android.widget.EditText", texto=self.nome_no_campo,
                                               foco=True), ""),
                    ((765, 152, 891, 278), _no((765, 152, 891, 278), "android.widget.Button"), "ok_nome"),
                    ((912, 152, 1038, 278), _no((912, 152, 1038, 278), "android.widget.Button"), "cancelar_nome")]
        elif self.tela == "projeto":
            nos += [((0, 152, 1080, 278), _no((0, 152, 1080, 278), desc=self.aberto, clicavel=False), ""),
                    ((42, 152, 168, 278), _no((42, 152, 168, 278), "android.widget.Button", "Voltar"), "inicio"),
                    ((912, 152, 1038, 278), _no((912, 152, 1038, 278), "android.widget.Button", "Mais opções"),
                     "menu_projeto"),
                    ((42, 330, 191, 425), _no((42, 330, 191, 425), "android.widget.Button", "Tudo", clicavel=False), ""),
                    ((500, 330, 737, 425), _no((500, 330, 737, 425), "android.widget.Button", "Vídeos", clicavel=False),
                     "filtro"),
                    ((403, 2171, 677, 2339), _no((403, 2171, 677, 2339), "android.widget.Button", "Criar"), "pedido")]
            if self.gerado and self.gerando_leituras > 0:
                if self.gerando_leituras != self.piscar_na_leitura:
                    nos.append(((0, 466, 537, 1422), _no((0, 466, 537, 1422), desc="1%\nGerando…"), ""))
            elif self.gerado:
                if self.estendendo():
                    nos.append(((0, 466, 537, 1422), _no((0, 466, 537, 1422), desc="1%\nGerando…", clicavel=False), ""))
                quantas = len(self.versoes_do_gerado())
                itens = f"{quantas} itens" if quantas > 1 else "1 item"
                quadro = _no((0, 466, 537, 1422), desc=f"Mulher usando o copo, {itens}")
                nos.append(((0, 466, 537, 1422), quadro, "video"))
            # Cada imagem com o nome que o Flow dá (outro a cada uma); a que falha não aparece.
            if self.imagem_leituras > 0:
                nos.append(((0, 466, 537, 1422), _no((0, 466, 537, 1422), desc="1%\nGerando…", clicavel=False), ""))
            elif self.imagem_pronta:
                nome = "Retrato, 1 item" if self.nome_fixo_das_imagens else f"Retrato {self.imagens_feitas}, 1 item"
                caixa = (543, 466, 1080, 1004) if self.video_depois_da_imagem else (0, 466, 537, 1422)
                nos.append((caixa, _no(caixa, desc=nome), "imagem"))
                if self.nome_fixo_das_imagens and self.imagens_feitas > 1:
                    nos.append(((543, 1009, 1080, 1547), _no((543, 1009, 1080, 1547), desc=nome), ""))
            if self.video_de_antes:
                nos.append(((0, 1427, 537, 1964), _no((0, 1427, 537, 1964), desc="Copo de antes, 1 item"), "antes"))
            if not self.filtro:
                nos.append(((543, 466, 1080, 1004), _no((543, 466, 1080, 1004), desc="Copo na mesa, 1 item"), "foto"))
        elif self.tela == "video":
            versoes = [self.video_de_antes] if self.abriu_o_de_antes else self.versoes_do_gerado()
            # A versão estendida (a 2ª em diante) tem só o nome no título, sem o modelo.
            titulo = f"Mulher usando o copo\n{versoes[self.versao]}\n720p" if self.versao == 0 else "Mulher usando o copo"
            nos += [((0, 131, 1080, 299), _no((0, 131, 1080, 299), desc=titulo, clicavel=False), ""),
                    ((42, 152, 168, 278), _no((42, 152, 168, 278), "android.widget.Button", "Fechar"), "projeto"),
                    ((891, 152, 1017, 278), _no((891, 152, 1017, 278), "android.widget.Button", "Mais opções"), "menu_video"),
                    ((0, 309, 1080, 2184), _no((0, 309, 1080, 2184), desc=(
                        # Como no app (17/11): a continuação sendo gerada no lugar do player, logo depois do Gerar.
                        "2 de 2\n2%\nGerando…" if self.estendendo() and not self.abriu_o_de_antes
                        else f"{self.versao + 1} de {len(versoes)}\nFalha ao carregar o vídeo" if self.falha_no_player
                        else f"Vídeo tocando, {self.versao + 1} de {len(versoes)}\n0:08")), ""),
                    ((42, 2216, 530, 2363), _no((42, 2216, 530, 2363), "android.widget.Button", "Editar"), ""),
                    ((551, 2216, 1038, 2363), _no((551, 2216, 1038, 2363), "android.widget.Button", "Estender"),
                     "estender")]
            if len(versoes) > 1 and self.leituras_do_video >= self.atraso_das_versoes:
                nos += [((962, y, 1025, y + 63), _no((962, y, 1025, y + 63), "android.widget.ImageView"), f"versao:{i}")
                        for i, y in enumerate(range(1178, 1178 + 74 * len(versoes), 74))]
        elif self.tela == "estender":
            # O painel do Estender como no Motorola (16/11): o Gerar fica desligado com a caixa vazia.
            nos += [((42, 152, 168, 278), _no((42, 152, 168, 278), "android.widget.Button", "Voltar"), "video"),
                    ((0, 152, 1080, 1096), _no((0, 152, 1080, 1096), desc=f"1 de {len(self.versoes_do_gerado())}"), ""),
                    ((45, 1319, 1035, 1445), _no((45, 1319, 1035, 1445), "android.widget.EditText",
                                                 texto=self.texto_do_estender, foco=True), ""),
                    ((45, 1445, 171, 1571), _no((45, 1445, 171, 1571), "android.widget.Button", "Adicionar mídia"), ""),
                    ((620, 1445, 867, 1571), _no((620, 1445, 867, 1571), "android.widget.Button",
                                                 self.rotulo_da_duracao), "proibido"),
                    ((888, 1445, 1014, 1571), _no((888, 1445, 1014, 1571)), "gerar_estender"),
                    ((888, 1445, 1014, 1571), _no((888, 1445, 1014, 1571), "android.widget.Button", "Gerar",
                                                  clicavel=False, ligado=bool(self.texto_do_estender)),
                     "gerar_estender")]
        elif self.tela == "imagem":
            nos += [((0, 131, 1080, 299), _no((0, 131, 1080, 299), clicavel=False,
                                               desc=f"Retrato {self.imagens_feitas}\n.. Nano Banana 2.1\n768p"), ""),
                    ((42, 152, 168, 278), _no((42, 152, 168, 278), "android.widget.Button", "Fechar"), "projeto"),
                    ((891, 152, 1017, 278), _no((891, 152, 1017, 278), "android.widget.Button", "Mais opções"),
                     "menu_imagem"),
                    ((0, 309, 1080, 2184), _no((0, 309, 1080, 2184), "android.widget.ImageView", "1 de 1"), ""),
                    ((42, 2216, 530, 2363), _no((42, 2216, 530, 2363), "android.widget.Button", "Editar"), "proibido"),
                    ((551, 2216, 1038, 2363), _no((551, 2216, 1038, 2363), "android.widget.Button", "Animar"),
                     "proibido")]
        elif self.tela == "menu_imagem":
            nos.append(((0, 0, 1080, 2520), _no((0, 0, 1080, 2520), desc="Dispensar menu"), "imagem"))
            nos += [((341, y, 954, y + 105), _no((341, y, 954, y + 105), "android.widget.Button", nome), acao)
                    for nome, y, acao in MENU_DA_IMAGEM]
        elif self.tela == "tamanho_imagem":
            # A janela "Baixar imagem" como no celular do robô (19/11): 1K (o tamanho original), 2K e o 4K do plano.
            nos += [((0, 0, 1080, 2520), _no((0, 0, 1080, 2520), desc="Dispensar"), "imagem"),
                    ((168, 874, 912, 947), _no((168, 874, 912, 947), desc="Baixar imagem", clicavel=False), ""),
                    ((168, 989, 912, 1451), _no((168, 989, 912, 1451), "android.widget.RadioGroup", clicavel=False,
                                                desc="Escolha uma resolução para fazer o download.\n4K"), ""),
                    ((168, 1136, 912, 1241), _no((168, 1136, 912, 1241), desc="1K\nTamanho original"),
                     "original_imagem"),
                    ((168, 1165, 215, 1212), _no((168, 1165, 215, 1212), "android.widget.RadioButton",
                                                 marcado=self.original_da_imagem), "original_imagem"),
                    ((168, 1241, 912, 1346), _no((168, 1241, 912, 1346), desc="2K\nAumentar a resolução"), "proibido"),
                    ((168, 1270, 215, 1317), _no((168, 1270, 215, 1317), "android.widget.RadioButton",
                                                 marcado=not self.original_da_imagem), "proibido"),
                    ((302, 1378, 807, 1420), _no((302, 1378, 807, 1420), desc="Assine um plano com IA do Google"),
                     "plano"),
                    ((677, 1514, 912, 1640), _no((677, 1514, 912, 1640), "android.widget.Button", "Baixar"),
                     "confirmar_imagem")]
        elif self.tela == "menu_video":
            nos.append(((0, 0, 1080, 2520), _no((0, 0, 1080, 2520), desc="Dispensar menu"), "video"))
            nos += [((341, y, 954, y + 105), _no((341, y, 954, y + 105), "android.widget.Button", nome), acao)
                    for nome, y, acao in MENU_DO_VIDEO]
        elif self.tela == "tamanho":
            nos += [((0, 0, 1080, 2520), _no((0, 0, 1080, 2520), desc="Dispensar"), "video"),
                    ((168, 874, 912, 947), _no((168, 874, 912, 947), desc="Baixar vídeo", clicavel=False), ""),
                    ((168, 989, 912, 1451), _no((168, 989, 912, 1451), "android.widget.RadioGroup", clicavel=False,
                                                desc="Escolha uma resolução para fazer o download.\n4K"), ""),
                    ((168, 1136, 912, 1241), _no((168, 1136, 912, 1241), desc="720p\nTamanho original"), "original"),
                    ((168, 1165, 215, 1212), _no((168, 1165, 215, 1212), "android.widget.RadioButton",
                                                 marcado=self.original_marcado), "original")]
            if self.aviso_de_credito:
                nos.append(((168, 947, 912, 989), _no((168, 947, 912, 989), clicavel=False,
                                                      desc="Aumentar a resolução usa 10 créditos de IA"), ""))
            if not self.sem_1080p:
                maior = "1080p\nAumentar a resolução" + ("\n10 créditos" if self.custo_no_1080p else "")
                nos += [((168, 1241, 912, 1346), _no((168, 1241, 912, 1346), desc=maior), "maior"),
                        ((168, 1270, 215, 1317), _no((168, 1270, 215, 1317), "android.widget.RadioButton",
                                                     marcado=self.maior_marcado), "maior")]
            nos.append(((302, 1378, 807, 1420), _no((302, 1378, 807, 1420), desc="Assine um plano com IA do Google"), "plano"))
            # Como no app (15/11): com o 1080p marcado, o botão vira "Aumentar resolução e baixar", mais largo.
            if self.maior_marcado:
                nos.append(((290, 1514, 912, 1640), _no((290, 1514, 912, 1640), "android.widget.Button",
                                                        "Aumentar resolução e baixar"), "confirmar"))
            else:
                nos.append(((677, 1514, 912, 1640), _no((677, 1514, 912, 1640), "android.widget.Button", "Baixar"), "confirmar"))
        elif self.tela == "seletor":
            nos += [((0, 630, 354, 984), _no((0, 630, 354, 984), "android.widget.FrameLayout",
                                              "Item Foto criado em 15 de nov. de 2026 9:48:38 AM", pacote=SELETOR), "marcar"),
                    ((700, 2230, 1070, 2330), _no((700, 2230, 1070, 2330), "android.widget.Button", texto="Adicionar (1)",
                                                   pacote=SELETOR, rid=f"{SELETOR}:id/button_add"), "adicionar")]
        elif self.tela in ("pedido", "menu"):
            nos += [((272, 900, 398, 1000), _no((272, 900, 398, 1000), "android.widget.Button", "Imagem"),
                     "modo:imagem"),
                    ((419, 900, 661, 1000), _no((419, 900, 661, 1000), "android.widget.Button", "Vídeo"), "modo:video"),
                    ((45, 1100, 1035, 1200), _no((45, 1100, 1035, 1200), "android.widget.EditText", texto=self.texto), ""),
                    ((45, 1200, 171, 1300), _no((45, 1200, 171, 1300), "android.widget.Button", "Adicionar mídia"), "menu"),
                    ((548, 1200, 867, 1300), _no((548, 1200, 867, 1300), "android.widget.Button",
                                                 f"{self.modelo_atual()}\nx1"), "folha"),
                    ((888, 1200, 1014, 1300), _no((888, 1200, 1014, 1300), "android.widget.Button", "Gerar"), "gerar")]
            if self.foto:
                nos.append(((66, 1000, 213, 1095), _no((66, 1000, 213, 1095), "android.widget.ImageView"), ""))
            if self.tela == "menu":
                nos += [((63, 700, 383, 790), _no((63, 700, 383, 790), "android.widget.Button", "Capturar"), ""),
                        ((63, 790, 383, 880), _no((63, 790, 383, 880), "android.widget.Button", "Imagens"), "seletor")]
            if self.folha:
                custo = self.custo_da_imagem if self.modo == "imagem" else self.custos[self.modelo]
                nos += [((259, 1400, 823, 1460), _no((259, 1400, 823, 1460), desc="A geração vai usar ", clicavel=False), ""),
                        ((535, 1460, 823, 1520), _no((535, 1460, 823, 1520), "android.widget.Button",
                                                      f"{custo} créditos de IA"), ""),
                        ((540, 1550, 1051, 1650), _no((540, 1550, 1051, 1650), desc="9:16\nGuia 2 de 2"), "")]
                # Como no app (15/11): o Veo 3.1 - Lite não tem a escolha da resolução, nem a imagem.
                if self.modo == "video" and self.modelo != "Veo 3.1 - Lite":
                    nos.append(((540, 1660, 1051, 1760), _no((540, 1660, 1051, 1760), desc="720p\nGuia 2 de 2"), ""))
                nos += [((29, 1770, 284, 1870), _no((29, 1770, 284, 1870), desc="x1\nGuia 1 de 4"), ""),
                        ((24, 2244, 1056, 2370), _no((24, 2244, 1056, 2370), desc=self.modelo_atual()), "lista")]
            if self.lista and self.modo == "imagem":
                nos += [((24, y, 1056, y + 100), _no((24, y, 1056, y + 100), desc=f"{nome}\n0 créditos / imagem"),
                         f"img:{nome}") for y, nome in zip(range(1880, 2240, 110), self.lista_da_imagem)]
            elif self.lista:
                nos += [((24, 1880, 1056, 1990), _no((24, 1880, 1056, 1990), desc="Omni 1.1 Flash\n12 créditos / video"),
                         "Omni 1.1 Flash"),
                        ((24, 2000, 1056, 2100), _no((24, 2000, 1056, 2100), desc="Veo 3.1 - Lite\n10 créditos / video"),
                         "Veo 3.1 - Lite"),
                        ((24, 2110, 1056, 2230), _no((24, 2110, 1056, 2230), desc="Omni 1.2 Flash\n24 créditos / video"),
                         "Omni 1.2 Flash")]
        return nos

    def dump_hierarchy(self):
        xml = '<?xml version="1.0" ?><hierarchy rotation="0">' + "".join(no for _, no, _ in self.nos()) + "</hierarchy>"
        if self.tela == "projeto" and self.gerando_leituras > 0:
            self.gerando_leituras -= 1
        if self.tela == "projeto" and self.imagem_leituras > 0:
            self.imagem_leituras -= 1
        if self.tela == "projeto" and self.estendendo():
            self.estendendo_leituras -= 1
        if self.tela == "video":
            self.leituras_do_video += 1
            if self.continuacao_pendente > 0:
                self.continuacao_pendente -= 1
        return xml

    def click(self, x, y):
        self.toques.append((x, y))
        # O de cima ganha: a folha e a lista vêm depois na tela.
        for (x1, y1, x2, y2), _no_xml, acao in reversed(self.nos()):
            if x1 <= x <= x2 and y1 <= y <= y2:
                break
        else:
            return
        if acao in ("projeto", "pedido", "menu", "seletor"):
            self.tela = acao
        elif acao == "folha":
            self.folha = True
        elif acao == "lista":
            self.lista = True
        elif acao in CUSTOS:
            self.modelo, self.lista = acao, False
        elif acao == "marcar":
            self.marcada = True
        elif acao == "adicionar" and self.marcada:
            self.tela, self.foto = "pedido", not self.foto_nao_entra
        elif acao == "gerar" and self.modo == "imagem":
            # Como no app (19/11): o pedido fecha vazio, e a imagem aparece no alto do projeto, "Gerando…" antes.
            self.textos_das_imagens.append(self.texto)
            self.fotos_das_imagens.append(self.foto)
            self.tela, self.texto, self.folha, self.imagem_leituras = "projeto", "", False, 2
            self.foto = self.marcada = False
            if not self.imagem_falha:
                self.imagem_pronta, self.imagens_feitas = True, self.imagens_feitas + 1
        elif acao.startswith("modo:"):
            self.modo = acao.split(":", 1)[1]
        elif acao.startswith("img:"):
            self.modelo_da_imagem, self.lista = acao.split(":", 1)[1], False
        elif acao in ("imagem", "menu_imagem"):
            self.tela = acao
        elif acao == "baixar_imagem":
            self.tela = "tamanho_imagem"
        elif acao == "original_imagem":
            self.original_da_imagem = True
        elif acao == "confirmar_imagem":
            self.tela, self.imagem_baixada = "imagem", not self.imagem_nao_baixa
        elif acao == "gerar":
            self.geracoes += 1
            self.tela, self.video_depois_da_imagem = "projeto", self.imagem_pronta
            if not self.falha_ao_gerar:
                self.gerado, self.gerando_leituras, self.modelo_do_video = True, self.leituras_ao_gerar, self.modelo
        elif acao == "estender":
            self.tela = "estender"
        elif acao == "gerar_estender":
            # Desligado com a caixa vazia: o toque não faz nada.
            if self.texto_do_estender:
                self.extensoes += 1
                self.texto_estendido, self.texto_do_estender = self.texto_do_estender, ""
                self.estendendo_leituras, self.tela = self.leituras_ao_estender, "video"
                self.continuacao_pendente = self.atraso_da_continuacao
        elif acao == "proibido":
            self.toques_proibidos.append((x, y))
        elif acao.startswith("versao:"):
            self.versao = int(acao.split(":")[1])
        elif acao.startswith("abrir:"):
            self.aberto, self.tela = acao.split(":", 1)[1], "projeto"
            if self.aberto != "Shopee Video":
                self.fora_do_projeto.append("outro")
        elif acao == "novo":
            # Como no Flow (15/11): o Novo cria um projeto vazio com o nome do dia e já o abre.
            self.projetos.insert(0, "nov. 15, 4:30\u202fPM")
            self.aberto, self.tela = "nov. 15, 4:30\u202fPM", "projeto"
            self.fora_do_projeto.append("novo")
        elif acao in ("inicio", "menu_projeto"):
            self.tela = acao
        elif acao == "conta":
            self.tela, self.contas_abertas = "conta", self.contas_abertas + 1
        elif acao == "renomear":
            self.tela, self.nome_no_campo = "renomear", self.aberto
        elif acao == "ok_nome":
            self.projetos[self.projetos.index(self.aberto)] = self.nome_no_campo
            self.aberto, self.tela = self.nome_no_campo, "projeto"
        elif acao == "cancelar_nome":
            self.tela = "projeto"
        elif acao == "filtro":
            self.filtro = True
        elif acao == "antes":
            self.tela, self.abriu_o_de_antes, self.leituras_do_video = "video", True, 0
        elif acao in ("video", "menu_video"):
            if acao == "video" and self.tela != "menu_video":
                self.leituras_do_video = 0
            if acao == "video" and self.tela == "projeto":
                self.falha_no_player = self.falhas_ao_carregar > 0
                self.falhas_ao_carregar -= int(self.falha_no_player)
            self.tela = acao
        elif acao == "baixar":
            self.tela = "tamanho"
        elif acao == "maior":
            if not self.maior_nao_marca:
                self.maior_marcado, self.original_marcado = True, False
        elif acao == "original":
            self.maior_marcado, self.original_marcado = False, True
        elif acao == "plano":
            self.toques_proibidos.append((x, y))
        elif acao == "confirmar":
            self.tela = "video"
            self.baixado = "1080p" if self.maior_marcado else "720p" if self.original_marcado else False
            self.baixadas.append(self.versao)


@pytest.fixture
def celular(bm, monkeypatch, tmp_path):
    aparelho = Flow()
    guardados = []
    monkeypatch.setattr(flow.time, "sleep", lambda segundos: None)
    monkeypatch.setattr(flow.celular_robo, "tela_acesa", lambda: True)
    monkeypatch.setattr(flow.celular_robo, "tela_de_bloqueio", lambda: False)
    monkeypatch.setattr(flow.ps, "conectar", lambda celular=False: aparelho)
    monkeypatch.setattr(flow.casos_robo, "guardar",
                        lambda d, acao, resultado, motivo, passo="", **extra: guardados.append((resultado, motivo)) or "caso")
    monkeypatch.setattr(flow, "ESPERA_DA_TELA", 0.2)
    monkeypatch.setattr(flow, "ESPERA_DA_LISTA", 0.2)
    monkeypatch.setattr(flow, "ESPERA_DA_GERACAO", 30)
    monkeypatch.setattr(flow, "ESPERA_DA_VERSAO", 0.2)
    monkeypatch.setattr(flow, "ESPERA_DO_PLAYER", 0.2)
    monkeypatch.setattr(flow, "ESPERA_DA_CONTINUACAO", 0.3)
    monkeypatch.setattr(flow, "ESPERA_SEM_CONTINUACAO", 0.2)
    monkeypatch.setattr(flow, "PASTA", str(tmp_path / "flow"))
    # A pasta das fotos dos personagens sai da PASTA na importação: sem isto, o teste grava na casa do usuário.
    monkeypatch.setattr(flow, "PASTA_DOS_PERSONAGENS", str(tmp_path / "flow" / "personagens"))
    monkeypatch.setattr(flow.celular_robo, "conectado", lambda: True)
    monkeypatch.setattr(flow.ps, "no_horario_das_rodadas", lambda: True)
    monkeypatch.setattr(flow.celular_robo, "trava", contextlib.contextmanager(lambda: (yield True)))
    aparelho.mandados, aparelho.conferidos, aparelho.fotos = [], [], []

    async def conferir(caminho, prompt, imagens=None):
        aparelho.conferidos.append((caminho, imagens[0][1]))
        return '{"mesmo_produto": true, "diferencas": "", "defeitos": "a mão muda de forma no fim"}'

    monkeypatch.setattr(flow.api_gemini, "analisar_video_gemini", conferir)
    # O anúncio que o Rafael abre para comparar (sem rede nos testes): o link curto vira o do produto.
    async def converter(link):
        return "https://shopee.com.br/produto-i.123.456?sp_atk=x"

    monkeypatch.setattr(flow.api_shopee, "link_para_converter", converter)
    monkeypatch.setattr(flow.avisar_rafael, "mandar_foto",
                        lambda caminho, legenda="": aparelho.fotos.append((caminho, legenda)) or True)
    monkeypatch.setattr(flow.avisar_rafael, "mandar_video",
                        lambda caminho, legenda="": aparelho.mandados.append((caminho, legenda)) or True)
    foto = tmp_path / "foto.jpg"
    foto.write_bytes(_jpeg())
    aparelho.guardados = guardados
    aparelho.teste = {"link": "https://s.shopee.com.br/abc", "nome": "Copo Térmico Inox", "foto": str(foto),
                      "prompt": "The exact stainless steel tumbler from the photo on a kitchen counter, slow push-in.",
                      "cena": "O copo na bancada da cozinha.", "videos": {}}
    return aparelho


def _jpeg():
    saida = io.BytesIO()
    Image.new("RGB", (64, 64), (200, 30, 30)).save(saida, "JPEG")
    return saida.getvalue()


def test_sem_gerar_monta_o_pedido_inteiro_e_nao_toca_no_gerar(celular, capsys):
    assert flow.no_celular(celular.teste, "Veo 3.1 - Lite", 10, sem_gerar=True) == 0
    assert not celular.gerado
    assert celular.foto and celular.modelo == "Veo 3.1 - Lite" and celular.texto == celular.teste["prompt"]
    assert ("tela", "pedido pronto, sem gerar") in celular.guardados
    # A foto do produto sai da galeria no fim.
    assert any(partes[:2] == ["rm", "-f"] for partes in celular.comandos)
    assert celular.fora_do_projeto == []
    saida = capsys.readouterr().out
    assert "Veo 3.1 - Lite, 10 créditos" in saida and "Copo" not in saida and "tumbler" not in saida


def test_gera_com_tudo_conferido_espera_pronto_e_baixa_o_video(celular, capsys):
    flow.guardar(teste=celular.teste)
    assert flow.no_celular(celular.teste, "Omni 1.1 Flash", 12, sem_gerar=False) == 0
    assert celular.gerado and celular.geracoes == 1
    videos = db.ler_config(flow.CHAVE, {})["teste"]["videos"]
    assert videos["Omni 1.1 Flash"]["estado"] == "baixado" and videos["Omni 1.1 Flash"]["custo"] == 12
    assert videos["Omni 1.1 Flash"]["arquivo"].endswith("video_2.mp4")
    assert any("esperando o vídeo" in motivo for _, motivo in celular.guardados)
    # O arquivo veio do celular, e o celular ficou sem ele e sem a marca do Baixar.
    assert celular.puxados == [BAIXADO]
    assert ["rm", "-f", BAIXADO, flow.MARCA_DO_BAIXAR] in celular.comandos
    saida = capsys.readouterr().out
    assert "Gerar tocado (Omni 1.1 Flash, 12 créditos)" in saida and "Flow: vídeo baixado (1080p, 0.0 MB" in saida
    assert "Mulher" not in saida and ".mp4" not in saida
    assert flow.proximo_modelo(db.ler_config(flow.CHAVE, {})["teste"]) == ("Veo 3.1 - Lite", 10)


def test_os_testes_do_flow_pedem_o_celular_a_aula_do_curso_antes_da_trava(celular, monkeypatch):
    # A gravação do curso de madrugada solta o celular para o robô e para os testes do Flow (pedido de 22/11/2026),
    # depois de o teste ver que vai usar o celular.
    ordem = []
    monkeypatch.setattr(flow.cursos_robo, "liberar_para_o_robo",
                        lambda quem="robô", **_: ordem.append(quem) or True)

    @contextlib.contextmanager
    def trava():
        ordem.append("trava")
        yield True
    monkeypatch.setattr(flow.celular_robo, "trava", trava)
    monkeypatch.setattr(flow, "no_celular", lambda *a, **k: ordem.append("celular") or 1)
    flow.guardar(teste=celular.teste)
    monkeypatch.setattr(flow.ps, "no_horario_das_rodadas", lambda: False)
    assert flow.teste() == 1 and ordem == []
    monkeypatch.setattr(flow.ps, "no_horario_das_rodadas", lambda: True)
    assert flow.teste() == 1 and ordem == ["flow", "trava", "celular"]


def test_teste_gera_baixa_confere_e_manda_no_privado(celular, capsys):
    flow.guardar(teste=celular.teste)
    assert flow.teste() == 0
    assert celular.geracoes == 1 and celular.modelo_do_video == "Veo 3.1 - Lite"
    assert len(celular.mandados) == 1 and celular.conferidos[0][1] == "image/jpeg"
    caminho, legenda = celular.mandados[0]
    assert caminho.endswith("video_1.mp4")
    for trecho in ("vídeo 1 de 3", "Veo 3.1 - Lite (10 créditos de IA)", "Copo Térmico Inox", "O copo na bancada",
                   "o produto é o mesmo da foto do anúncio", "a mão muda de forma no fim", "Nada foi postado"):
        assert trecho in legenda
    video = db.ler_config(flow.CHAVE, {})["teste"]["videos"]["Veo 3.1 - Lite"]
    assert video["estado"] == "enviado" and video["mesmo_produto"] is True
    # Pedido do Rafael (15/11): logo depois do vídeo, a foto do anúncio com o link dele, para comparar.
    assert celular.fotos == [(celular.teste["foto"], "🖼️ Foto do anúncio, para comparar com o vídeo 1 de 3 do teste "
                                                     "do Flow\n🔗 Anúncio: https://shopee.com.br/product/123/456")]
    saida = capsys.readouterr().out
    assert "conferência da IA: mesmo produto" in saida and "vídeo mandado no privado do Rafael" in saida
    assert "foto e link do anúncio mandados" in saida and "shopee.com.br" not in saida
    assert "Copo" not in saida and "tumbler" not in saida and "Mulher" not in saida


def test_foto_do_anuncio_que_nao_vai_nao_desfaz_o_envio_do_video(celular, monkeypatch, capsys):
    def falha(caminho, legenda=""):
        raise OSError("sem rede")

    monkeypatch.setattr(flow.avisar_rafael, "mandar_foto", falha)
    flow.guardar(teste=celular.teste)
    assert flow.teste() == 0
    assert len(celular.mandados) == 1
    assert db.ler_config(flow.CHAVE, {})["teste"]["videos"]["Veo 3.1 - Lite"]["estado"] == "enviado"
    assert "a foto do anúncio não foi ao privado" in capsys.readouterr().out


def test_link_do_anuncio_sem_o_produto_fica_o_da_fonte(monkeypatch):
    async def falha(link):
        raise OSError("sem rede")

    monkeypatch.setattr(flow.api_shopee, "link_para_converter", falha)
    assert flow.link_do_anuncio("https://s.shopee.com.br/abc") == "https://s.shopee.com.br/abc"

    async def busca(link):
        return "https://shopee.com.br/search?keyword=copo"

    monkeypatch.setattr(flow.api_shopee, "link_para_converter", busca)
    assert flow.link_do_anuncio("https://s.shopee.com.br/abc") == "https://s.shopee.com.br/abc"


def test_video_ja_gerado_e_baixado_e_mandado_sem_gerar_outro(celular):
    celular.teste["videos"] = {"Veo 3.1 - Lite": {"custo": 10, "estado": "gerando"}}
    flow.guardar(teste=celular.teste)
    celular.gerado, celular.modelo_do_video = True, "Veo 3.1 - Lite"
    assert flow.teste() == 0
    assert celular.geracoes == 0 and celular.na_galeria == ""
    assert len(celular.mandados) == 1
    teste = db.ler_config(flow.CHAVE, {})["teste"]
    assert teste["videos"]["Veo 3.1 - Lite"]["estado"] == "enviado"
    assert flow.proximo_modelo(teste) == ("Omni 1.1 Flash", 12)


def test_video_mais_novo_de_outro_modelo_nao_e_baixado_nem_mandado(celular):
    celular.teste["videos"] = {"Veo 3.1 - Lite": {"custo": 10, "estado": "gerando"}}
    flow.guardar(teste=celular.teste)
    celular.gerado, celular.modelo_do_video = True, "Omni 1.1 Flash"
    assert flow.teste() == 1
    assert ("parou", "baixar: o vídeo mais novo não é do modelo do teste") in celular.guardados
    assert not celular.baixado and celular.mandados == []
    assert db.ler_config(flow.CHAVE, {})["teste"]["videos"]["Veo 3.1 - Lite"]["estado"] == "gerando"


def test_baixar_marca_o_1080p_e_confirma(celular):
    # O Rafael (15/11): "Mas se podemos baixar 1080 pq vou baixar 720?". Na janela da resolução, o robô
    # marca o 1080p, confere que ficou marcado e só então toca no Baixar dela; nunca no plano do 4K.
    flow.guardar(teste=celular.teste)
    assert flow.teste() == 0
    assert celular.baixado == "1080p" and celular.toques_proibidos == [] and len(celular.mandados) == 1
    video = db.ler_config(flow.CHAVE, {})["teste"]["videos"]["Veo 3.1 - Lite"]
    assert video["resolucao"] == "1080p" and video["estado"] == "enviado"
    assert "📐 Resolução: 1080p (aumentada pelo Flow no Baixar)" in celular.mandados[0][1]


def test_baixar_com_custo_no_1080p_baixa_o_tamanho_original(celular):
    # Com crédito na linha do 1080p (ou na janela), o robô não o escolhe: o tamanho original vem marcado.
    celular.custo_no_1080p = True
    flow.guardar(teste=celular.teste)
    assert flow.teste() == 0
    assert celular.baixado == "720p" and (191, 1293) not in celular.toques and celular.toques_proibidos == []
    assert db.ler_config(flow.CHAVE, {})["teste"]["videos"]["Veo 3.1 - Lite"]["resolucao"] == "720p"
    assert "📐 Resolução: 720p (o tamanho original)" in celular.mandados[0][1]


def test_aviso_de_credito_na_janela_tira_o_1080p():
    aparelho = Flow()
    aparelho.tela = "tamanho"
    assert flow.janela_do_baixar(aparelho.dump_hierarchy())["1080p"] == {
        "centro": (191, 1293), "marcada": False, "texto": "1080p aumentar a resolução "}
    aparelho.maior_marcado, aparelho.original_marcado = True, False
    janela = flow.janela_do_baixar(aparelho.dump_hierarchy())
    assert janela["1080p"]["marcada"] and not janela["original"]["marcada"] and janela["baixar"] == (601, 1577)
    aparelho.maior_marcado, aparelho.original_marcado = False, True
    aparelho.aviso_de_credito = True
    janela = flow.janela_do_baixar(aparelho.dump_hierarchy())
    assert janela["1080p"] is None and janela["original"]["marcada"] and janela["baixar"] == (794, 1577)


def test_baixar_sem_o_1080p_baixa_o_tamanho_original(celular):
    celular.sem_1080p = True
    flow.guardar(teste=celular.teste)
    assert flow.teste() == 0
    assert celular.baixado == "720p" and celular.toques_proibidos == [] and len(celular.mandados) == 1


def test_baixar_com_o_1080p_que_nao_fica_marcado_para(celular, monkeypatch):
    monkeypatch.setattr(flow, "ESPERA_DA_JANELA_DO_BAIXAR", 0.2)
    celular.maior_nao_marca = True
    flow.guardar(teste=celular.teste)
    assert flow.teste() == 1
    assert celular.tela == "tamanho" and not celular.baixado and celular.mandados == []
    assert ("parou", "baixar: o 1080p não ficou marcado; o robô não baixa sem conferir a resolução") \
        in celular.guardados
    assert db.ler_config(flow.CHAVE, {})["teste"]["videos"]["Veo 3.1 - Lite"]["estado"] == "gerando"


def test_baixar_sem_nada_marcado_para_sem_escolher(celular):
    celular.sem_1080p, celular.original_marcado = True, False
    flow.guardar(teste=celular.teste)
    assert flow.teste() == 1
    assert celular.tela == "tamanho" and celular.mandados == [] and celular.toques_proibidos == []
    assert ("parou", "baixar: nem o 1080p nem o tamanho original estão marcados; o robô não escolhe outra resolução") \
        in celular.guardados
    assert db.ler_config(flow.CHAVE, {})["teste"]["videos"]["Veo 3.1 - Lite"]["estado"] == "gerando"


def test_gerar_sem_o_gerando_para_e_guarda_a_tela(celular, monkeypatch):
    monkeypatch.setattr(flow, "ESPERA_DO_GERANDO", 0.05)
    celular.falha_ao_gerar = True
    flow.guardar(teste=celular.teste)
    assert flow.no_celular(celular.teste, "Veo 3.1 - Lite", 10, sem_gerar=False) == 1
    assert ("parou", "gerar: o Flow não mostrou o vídeo sendo gerado") in celular.guardados
    assert celular.puxados == []


def test_baixado_que_nao_chegou_ao_rafael_vai_sem_o_celular(celular, monkeypatch, tmp_path):
    arquivo = tmp_path / "video_1.mp4"
    arquivo.write_bytes(b"\0" * 2048)
    celular.teste["videos"] = {"Veo 3.1 - Lite": {"custo": 10, "estado": "baixado", "arquivo": str(arquivo)}}
    flow.guardar(teste=celular.teste)
    monkeypatch.setattr(flow.celular_robo, "conectado", lambda: False)
    assert flow.teste() == 0
    assert celular.toques == [] and celular.mandados[0][0] == str(arquivo)


def test_envio_recusado_fica_para_o_proximo_teste(celular, monkeypatch, capsys):
    flow.guardar(teste=celular.teste)
    monkeypatch.setattr(flow.avisar_rafael, "mandar_video", lambda caminho, legenda="": False)
    assert flow.teste() == 1
    assert db.ler_config(flow.CHAVE, {})["teste"]["videos"]["Veo 3.1 - Lite"]["estado"] == "baixado"
    assert "o próximo teste manda de novo" in capsys.readouterr().out


def test_conferencia_e_legenda():
    assert flow.ler_conferencia('ok {"mesmo_produto": false, "diferencas": "a  tampa\\nmudou", "defeitos": ""}') == \
        {"mesmo": False, "diferencas": "a tampa mudou", "outro": None, "qual_outro": "", "boca": None, "muda": None,
         "solto": None, "pessoa_errada": None, "marca_falada": "", "defeitos": ""}
    assert flow.ler_conferencia("sem json") == {"mesmo": None, "diferencas": "", "outro": None, "qual_outro": "",
                                                "boca": None, "muda": None, "solto": None, "pessoa_errada": None,
                                                "marca_falada": "", "defeitos": ""}
    assert flow.ler_conferencia('{"mesmo_produto": "sim"}')["mesmo"] is None
    teste = {"nome": "Copo Térmico Inox", "cena": "O copo na bancada.", "estilo": "fala"}
    diferente = flow.legenda_do_video(teste, "Omni 1.1 Flash", 12, {"mesmo": False, "diferencas": "a tampa mudou",
                                                                     "defeitos": ""})
    assert "vídeo 2 de 3" in diferente and "o produto muda: a tampa mudou" in diferente
    assert "🎭 Estilo: pessoa falando do produto" in diferente
    # O teste de antes, sem o estilo guardado, foi uma demonstração.
    assert "🎭 Estilo: demonstração" in flow.legenda_do_video({"nome": "Copo"}, "Omni 1.1 Flash", 12,
                                                              {"mesmo": True, "diferencas": "", "defeitos": ""})
    assert "O que parece IA" not in diferente and "último dos 3" not in diferente
    ultimo = flow.legenda_do_video(dict(teste, nome="X" * 2000), "Omni 1.2 Flash", 24,
                                   {"mesmo": None, "diferencas": "", "defeitos": ""})
    assert "vídeo 3 de 3" in ultimo and len(ultimo) <= 1000
    assert "último dos 3" in flow.legenda_do_video(teste, "Omni 1.2 Flash", 24,
                                                   {"mesmo": True, "diferencas": "", "defeitos": ""})


def test_leitura_das_telas_depois_do_gerar():
    projeto = ('<hierarchy>' + _no((0, 466, 537, 1422), desc="1%\nGerando…")
               + _no((543, 466, 1080, 1004), desc="Copo na mesa, 1 item") + '</hierarchy>')
    assert flow.gerando(projeto) and flow.quadro_mais_novo(projeto) == (811, 735)
    pronto = projeto.replace("1%&#10;Gerando…", "Mulher usando o copo, 1 item")
    assert not flow.gerando(pronto) and flow.quadro_mais_novo(pronto) == (268, 944)
    aberto = ('<hierarchy>' + _no((0, 131, 1080, 299), desc="Mulher usando o copo\nVeo 3.1 - Lite\n720p", clicavel=False)
              + _no((0, 309, 1080, 2184), desc="Vídeo tocando, 1 de 1\n0:07") + '</hierarchy>')
    assert flow.titulo_do_video(aberto) == ["Mulher usando o copo", "Veo 3.1 - Lite", "720p"]
    assert flow.titulo_do_video(projeto) is None
    assert not flow.pede_escolha(aberto)
    assert flow.janela_do_baixar(aberto) is None
    assert flow.pede_escolha('<hierarchy>' + _no((100, 1000, 980, 1100), "android.widget.Button", "1080p") + '</hierarchy>')
    assert flow.pede_escolha('<hierarchy>' + _no((0, 0, 10, 10), texto="Permitir",
                                                 pacote="com.google.android.permissioncontroller") + '</hierarchy>')


def test_arquivos_novos_do_baixar():
    class Celular:
        def shell(self, partes):
            assert partes[0] == "find" and flow.MARCA_DO_BAIXAR in partes and "*.mp4" in partes
            return Resposta("find: /sdcard/Movies: No such file or directory\n"
                            "1763216000 100 /sdcard/Download/velho.mp4\n"
                            "1763216200 512 /sdcard/Download/.pending-1763216200-Vídeo novo.mp4\n"
                            "1763216100 2048 /sdcard/Download/Vídeo com espaço.mp4\n")

    assert flow.arquivos_novos(Celular()) == [("/sdcard/Download/Vídeo com espaço.mp4", 2048),
                                              ("/sdcard/Download/velho.mp4", 100)]


def test_gerando_que_some_numa_leitura_nao_conta_como_pronto(celular):
    # O vídeo 3 do teste (15/11): o "Gerando…" sumiu de uma leitura no meio da geração e o robô abriu
    # o vídeo de antes. Agora o pronto pede 3 leituras seguidas do projeto sem ele.
    celular.leituras_ao_gerar, celular.piscar_na_leitura, celular.video_de_antes = 6, 5, "Omni 1.1 Flash"
    flow.guardar(teste=celular.teste)
    assert flow.no_celular(celular.teste, "Omni 1.2 Flash", 24, sem_gerar=False) == 0
    assert celular.baixado and celular.modelo_do_video == "Omni 1.2 Flash" and not celular.abriu_o_de_antes
    assert not any(resultado == "parou" for resultado, _ in celular.guardados)


def test_flow_aberto_no_veo_lite_troca_o_modelo_antes_das_opcoes(celular):
    # O vídeo 2 do teste (15/11): o Flow abriu no último modelo usado, o Veo 3.1 - Lite, que não tem
    # a escolha da resolução; o robô parava procurando o 720p. Agora escolhe o modelo e depois as opções.
    celular.modelo = "Veo 3.1 - Lite"
    flow.guardar(teste=celular.teste)
    assert flow.no_celular(celular.teste, "Omni 1.1 Flash", 12, sem_gerar=False) == 0
    assert celular.gerado and celular.modelo_do_video == "Omni 1.1 Flash"
    assert not any(resultado == "parou" for resultado, _ in celular.guardados)


def test_custo_diferente_na_tela_nao_gera(celular, capsys):
    celular.custos = dict(CUSTOS, **{"Omni 1.2 Flash": 30})
    assert flow.no_celular(celular.teste, "Omni 1.2 Flash", 24, sem_gerar=False) == 1
    assert not celular.gerado
    assert ("parou", "antes do Gerar: o custo na tela não é o esperado") in celular.guardados
    assert "Flow: parou: antes do Gerar: o custo na tela não é o esperado" in capsys.readouterr().out


def test_tela_de_termos_para_sem_tocar(celular):
    celular.termos = True
    assert flow.no_celular(celular.teste, "Veo 3.1 - Lite", 10, sem_gerar=False) == 1
    assert not celular.gerado and celular.toques == []
    assert any("termos" in motivo for resultado, motivo in celular.guardados if resultado == "parou")


def test_pedido_com_foto_de_antes_para_sem_por_outra_e_sem_gerar(celular):
    celular.foto = True
    assert flow.no_celular(celular.teste, "Veo 3.1 - Lite", 10, sem_gerar=False) == 1
    assert not celular.gerado and celular.tela == "pedido" and not celular.marcada
    assert ("parou", "pedido: já tinha foto ou texto de antes") in celular.guardados


def test_tela_de_bloqueio_nao_toca_em_nada(celular, monkeypatch, capsys):
    monkeypatch.setattr(flow.celular_robo, "tela_de_bloqueio", lambda: True)
    assert flow.no_celular(celular.teste, "Veo 3.1 - Lite", 10, sem_gerar=False) == 1
    assert celular.toques == [] and celular.na_galeria == ""
    assert "tela de bloqueio" in capsys.readouterr().out


class Subindo:
    """O pedido que sobe com o teclado: o Vídeo aparece embaixo e, na leitura seguinte, já no lugar."""

    def __init__(self, dialogo=False):
        self.leituras, self.toques, self.dialogo = 0, [], dialogo

    def dump_hierarchy(self):
        self.leituras += 1
        y = 1900 if self.leituras == 1 else 900
        nos = _no((419, y, 661, y + 100), "android.widget.Button", "Vídeo")
        if self.dialogo:
            nos += _no((154, 1335, 435, 1461), "android.widget.Button", texto="Cancelar", pacote=flow.PACOTE_DO_TECLADO)
        return f'<hierarchy>{nos}</hierarchy>'

    def click(self, x, y):
        self.toques.append((x, y))


def test_toca_so_quando_o_botao_para_de_subir(monkeypatch):
    monkeypatch.setattr(flow.time, "sleep", lambda segundos: None)
    celular = Subindo()
    flow.tocar(celular, "Vídeo", "modo vídeo")
    assert celular.toques == [(540, 950)] and celular.leituras >= 3


def test_aviso_do_teclado_para_sem_tocar(monkeypatch):
    monkeypatch.setattr(flow.time, "sleep", lambda segundos: None)
    celular = Subindo(dialogo=True)
    with pytest.raises(flow.Parada, match="aviso do teclado"):
        flow.tocar(celular, "Vídeo", "modo vídeo")
    assert celular.toques == []


def test_ordem_dos_modelos_do_mais_barato_ao_mais_caro():
    assert flow.proximo_modelo({}) == ("Veo 3.1 - Lite", 10)
    assert flow.proximo_modelo({"videos": {"Veo 3.1 - Lite": {}}}) == ("Omni 1.1 Flash", 12)
    assert flow.proximo_modelo({"videos": {"Veo 3.1 - Lite": {}, "Omni 1.1 Flash": {}}}) == ("Omni 1.2 Flash", 24)
    assert flow.proximo_modelo({"videos": dict.fromkeys(CUSTOS, {})}) is None
    assert sum(custo for _, custo in flow.MODELOS_DO_TESTE) <= 50


def test_resposta_da_ia():
    texto = 'Claro!\n{"serve": true, "motivo": "", "prompt": "Slow orbit  around\\nthe mug", "cena": "A caneca na mesa."}'
    # Sem o muda_na_ia na resposta, o produto não sai pela IA de vídeo (P245 1): só o true conta.
    assert flow.ler_resposta(texto) == {"serve": True, "muda_na_ia": False, "letras": "", "marca": "", "motivo": "",
                                        "estilo": "demonstracao", "prompt": "Slow orbit around the mug",
                                        "cena": "A caneca na mesa."}
    assert flow.ler_resposta('{"serve": true, "muda_na_ia": "talvez", "prompt": "p"}')["muda_na_ia"] is False
    assert flow.ler_resposta('{"serve": true, "muda_na_ia": true, "prompt": "p"}')["muda_na_ia"] is True
    # P444 1 (e P245 1): o que está escrito no produto o tira da escolha, mesmo com o muda_na_ia false (o climatizador
    # de 19/12 passou com a marca no corpo, e o locutor a falou); o "nada" da IA no lugar do "" não conta.
    escrito = flow.ler_resposta('{"serve": true, "muda_na_ia": false, "letras_no_produto": " MARCA  X ", '
                                '"marca": "Marca", "prompt": "p"}')
    assert escrito["muda_na_ia"] is True and escrito["letras"] == "MARCA X" and escrito["marca"] == "Marca"
    for nada in ("", "nenhuma", "Nada.", "sem letras", "N/A", "não há"):
        limpo = flow.ler_resposta(json.dumps({"serve": True, "muda_na_ia": False, "letras_no_produto": nada,
                                              "marca": nada, "prompt": "p"}))
        assert limpo["muda_na_ia"] is False and limpo["letras"] == "" and limpo["marca"] == "", nada
    # O estilo como a IA escrever, com ou sem acento; o que não é nenhum vira a demonstração.
    for escrito, estilo in (("Comédia", "comedia"), ("fala", "fala"), ("inusitado", "inusitado"),
                            ("demonstração", "demonstracao"), ("dança", "demonstracao")):
        resposta = flow.ler_resposta(json.dumps({"serve": True, "estilo": escrito, "prompt": "p", "cena": "c"}))
        assert resposta["estilo"] == estilo, escrito
    assert flow.ler_resposta('{"serve": false, "motivo": "colagem de fotos"}')["serve"] is False
    assert flow.ler_resposta('{"serve": true, "prompt": ""}') is None
    assert flow.ler_resposta("não sei") is None and flow.ler_resposta(None) is None


def test_escolhe_o_primeiro_produto_com_foto_boa_e_o_log_nao_tem_o_produto(bm, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(flow, "PASTA", str(tmp_path))
    monkeypatch.setattr(flow.assistente, "candidatos_nao_usados",
                        lambda fonte: [("a", "a.mp4", "https://s.shopee.com.br/sem-foto", ""),
                                       ("b", "b.mp4", "https://s.shopee.com.br/com-foto", "")])
    monkeypatch.setattr(flow.ps, "anuncio_do_produto",
                        lambda video: {"foto": _jpeg(), "nome": "Copo Térmico Inox"} if "com-foto" in video["link"] else {})

    pedidos = []

    async def ia(prompt, imagens=None):
        assert "Copo Térmico Inox" in prompt and imagens[0][1] == "image/jpeg"
        pedidos.append(prompt)
        return json.dumps({"serve": True, "motivo": "", "estilo": "comedia", "prompt": "The exact tumbler, slow push-in.",
                           "cena": "O copo na bancada."})

    monkeypatch.setattr(flow.api_gemini, "gerar_texto_gemini", ia)
    monkeypatch.setattr(flow.celular_robo, "conectado", lambda: False)
    assert flow.main(["teste", "--sem-gerar"]) == 1
    saida = capsys.readouterr().out
    assert "o 2º dos próximos vídeos da fonte" in saida and "celular: desconectado" in saida
    assert "Copo" not in saida and "tumbler" not in saida
    teste = db.ler_config(flow.CHAVE, {})["teste"]
    assert teste["nome"] == "Copo Térmico Inox" and teste["link"].endswith("com-foto") and teste["videos"] == {}
    # A foto do teste fica guardada para os 3 vídeos serem do mesmo produto.
    assert flow.teste_guardado()["foto"].endswith("foto_do_teste.jpg")
    # Pedido do Rafael (15/11): o vídeo pode ter fala em português, ser inusitado ou de comédia, sem zombar de
    # ninguém; o estilo fica guardado e entra na lista dos últimos, e o próximo pedido pede outro.
    assert "português do Brasil" in pedidos[0] and "zombar" in pedidos[0] and "comedia" in pedidos[0]
    assert "prefira outro estilo" not in pedidos[0]
    assert teste["estilo"] == "comedia" and db.ler_config(flow.CHAVE, {})["estilos"] == ["comedia"]
    db.atualizar_config(flow.CHAVE, lambda dados: dados.pop("teste"))
    flow.escolher_o_produto()
    assert 'Os últimos vídeos foram "comedia": prefira outro estilo' in pedidos[-1]


def test_foto_contada_com_as_opcoes_do_modelo_abertas():
    # Como no ensaio de 15/11: com as opções abertas, a caixa do pedido ocupa a tela toda, e a
    # miniatura da foto fica dentro dela, acima do +.
    aberta = ('<hierarchy>' + _no((0, 950, 1080, 2394), "android.widget.EditText", texto="The exact product, slow push-in.")
              + _no((63, 992, 210, 1118), "android.widget.ImageView")
              + _no((42, 1643, 168, 1769), "android.widget.Button", "Adicionar mídia")
              + _no((573, 1643, 870, 1769), "android.widget.Button", "Veo 3.1 - Lite\nx1")
              + _no((536, 1866, 820, 1929), "android.widget.Button", "10 créditos de IA") + '</hierarchy>')
    assert flow.fotos_no_pedido(aberta) == 1
    assert flow.pronto_para_gerar(aberta, "The exact product, slow push-in.", "Veo 3.1 - Lite", 10) == ""
    # Sem as opções: a miniatura acima da caixa do pedido, e o + embaixo dela.
    fechada = ('<hierarchy>' + _no((66, 1950, 213, 2076), "android.widget.ImageView")
               + _no((45, 2076, 1035, 2202), "android.widget.EditText")
               + _no((45, 2202, 171, 2328), "android.widget.Button", "Adicionar mídia") + '</hierarchy>')
    assert flow.fotos_no_pedido(fechada) == 1
    duas = fechada.replace('</hierarchy>', _no((230, 1950, 377, 2076), "android.widget.ImageView") + '</hierarchy>')
    assert flow.fotos_no_pedido(duas) == 2


def test_leitura_das_telas():
    folha = ('<hierarchy>' + _no((535, 1460, 823, 1520), "android.widget.Button", "24 créditos de IA")
             + _no((548, 1200, 867, 1300), "android.widget.Button", "Omni 1.2 Flash\nx1")
             + _no((24, 2110, 1056, 2230), desc="Veo 3.1 - Lite\n10 créditos / video") + '</hierarchy>')
    assert flow.custo_na_tela(folha) == 24 and flow.modelo_no_pedido(folha) == "Omni 1.2 Flash"
    inicio = ('<hierarchy>' + _no((42, 900, 1038, 1080), desc="O título do projeto é nov. 15, 12:09 PM")
              + _no((42, 1100, 1038, 1300), desc="O título do projeto é Shopee Video, 1 vídeo, 4 imagens")
              + '</hierarchy>')
    assert flow.projeto_na_lista(inicio) == (540, 1200)
    assert flow.projeto_na_lista(inicio.replace("Shopee Video,", "Shopee Video 2,")) is None
    assert flow.projeto_na_lista(inicio.replace("O título do projeto é Shopee Video", "shopee video")) == (540, 1200)
    assert flow.projeto_na_lista('<hierarchy>' + _no((42, 1100, 1038, 1300), desc="Shopee Video") + '</hierarchy>') \
        == (540, 1200)
    assert flow.custo_na_tela('<hierarchy></hierarchy>') is None


def test_sem_o_projeto_shopee_video_cria_um_com_o_nome_e_usa(celular, capsys):
    # Pedido do Rafael (15/11): sem o projeto Shopee Video na lista (apagado), o robô cria outro com esse
    # nome e o usa de padrão. O Novo abre um projeto vazio com o nome do dia; o Renomear o troca.
    celular.projetos.remove("Shopee Video")
    assert flow.no_celular(celular.teste, "Veo 3.1 - Lite", 10, sem_gerar=True) == 0
    assert celular.projetos == ["Shopee Video", "nov. 15, 12:09\u202fPM"]
    assert celular.fora_do_projeto == ["novo"] and celular.toques_proibidos == []
    assert celular.aberto == "Shopee Video" and celular.foto and celular.texto == celular.teste["prompt"]
    assert db.ler_config(flow.CHAVE, {})["projeto_criado_em"][:10] == flow.agora()[:10]
    assert f"o projeto {flow.PROJETO_DO_ROBO} não estava na lista; criado" in capsys.readouterr().out


def test_projeto_ja_criado_hoje_nao_vira_outro(celular):
    # O projeto criado que não ficou com o nome (ou que sumiu de novo) não vira outro no mesmo dia.
    celular.projetos.remove("Shopee Video")
    flow.guardar(projeto_criado_em=flow.agora())
    assert flow.no_celular(celular.teste, "Veo 3.1 - Lite", 10, sem_gerar=True) == 1
    assert celular.fora_do_projeto == [] and celular.projetos == ["nov. 15, 12:09\u202fPM"]
    assert any("já criou um projeto hoje" in motivo for _, motivo in celular.guardados)


def test_nome_que_nao_entra_no_campo_nao_e_confirmado(celular):
    celular.projetos.remove("Shopee Video")
    celular.nome_nao_entra = True
    assert flow.no_celular(celular.teste, "Veo 3.1 - Lite", 10, sem_gerar=True) == 1
    assert (828, 215) not in celular.toques and celular.projetos[0] == "nov. 15, 4:30\u202fPM"
    assert ("parou", "renomear o projeto: o nome não entrou no campo") in celular.guardados
    assert not celular.gerado and celular.toques_proibidos == []


def test_projeto_mais_abaixo_na_lista_e_achado_rolando_sem_criar_outro(celular):
    # O projeto novo entra no alto da lista e empurra o do robô para baixo, para fora da tela.
    celular.projetos[:0] = [f"nov. {dia}, 10:00\u202fAM" for dia in range(16, 22)]
    assert flow.no_celular(celular.teste, "Veo 3.1 - Lite", 10, sem_gerar=True) == 0
    assert celular.fora_do_projeto == [] and celular.aberto == "Shopee Video" and celular.rolagem == 4
    assert len(celular.projetos) == 8


def test_leitura_do_alto_do_projeto_e_do_renomear():
    # Como no Flow (15/11): o título do projeto no alto; no Renomear, o campo com o ✓ e o ✕ à direita.
    projeto = ('<hierarchy>' + _no((0, 152, 1080, 278), desc="Shopee Video", clicavel=False)
               + _no((42, 152, 168, 278), "android.widget.Button", "Voltar")
               + _no((912, 152, 1038, 278), "android.widget.Button", "Mais opções")
               + _no((0, 466, 537, 1422), desc="Copo na mesa, 1 item")
               + _no((891, 1300, 1017, 1400), "android.widget.Button", "Mais opções") + '</hierarchy>')
    assert flow.titulo_do_projeto(projeto) == "Shopee Video"
    assert flow.botao_do_alto(projeto, "Mais opções") == (975, 215)
    renomear = ('<hierarchy>' + _no((0, 152, 1080, 278), "android.widget.EditText", texto="nov. 15", foco=True)
                + _no((912, 152, 1038, 278), "android.widget.Button") + _no((765, 152, 891, 278), "android.widget.Button")
                + _no((400, 1200, 680, 1300), "android.widget.Button") + '</hierarchy>')
    assert flow.campo_do_nome(renomear)["texto"] == "nov. 15"
    assert flow.botoes_do_nome(renomear) == [(828, 215), (975, 215)]
    assert flow.titulo_do_projeto(renomear) == "" and flow.botoes_do_nome(projeto) == []


def test_video_com_a_versao_estendida_escolhe_a_do_modelo_do_teste(celular):
    # O Estender que o Rafael fez no vídeo do teste (15/11) ficou junto do original: no celular dele, o
    # vídeo abriu na versão estendida (Omni 1.2 Flash). O robô passa para a versão do Veo antes de baixar.
    celular.teste["videos"] = {"Veo 3.1 - Lite": {"custo": 10, "estado": "gerando"}}
    flow.guardar(teste=celular.teste)
    celular.gerado, celular.versoes, celular.versao = True, ["Veo 3.1 - Lite", "Omni 1.2 Flash"], 1
    assert flow.teste() == 0
    assert celular.versao == 0 and celular.baixado and len(celular.mandados) == 1
    assert db.ler_config(flow.CHAVE, {})["teste"]["videos"]["Veo 3.1 - Lite"]["estado"] == "enviado"


def test_video_que_nao_carrega_no_player_e_fechado_e_aberto_de_novo(celular, capsys):
    # Amostra nº 2 (16/11): o vídeo ficou pronto, mas abriu com "Falha ao carregar o vídeo" no player, e
    # o robô parou sem baixar. Agora ele fecha e abre de novo, como uma pessoa faria, e baixa.
    flow.comecar_producao("2026-11-16", _escolhido(), 1)
    flow.guardar_producao(estado="gerando", gerado_em="2026-11-16 08:00:00")
    celular.gerado, celular.modelo_do_video, celular.falhas_ao_carregar = True, "Omni 1.2 Flash", 2
    assert flow.producao_no_celular(celular, flow.producao()) is True
    assert celular.falhas_ao_carregar == 0 and celular.baixado and celular.geracoes == 0
    assert capsys.readouterr().out.count("o vídeo não carregou no player; fechado para abrir de novo") == 2


def test_video_que_nunca_carrega_no_player_para_sem_baixar(celular):
    flow.comecar_producao("2026-11-16", _escolhido(), 1)
    flow.guardar_producao(estado="gerando", gerado_em="2026-11-16 08:00:00")
    celular.gerado, celular.modelo_do_video, celular.falhas_ao_carregar = True, "Omni 1.2 Flash", 99
    with pytest.raises(flow.Parada, match="o Flow não carregou o vídeo"):
        flow.producao_no_celular(celular, flow.producao())
    # Três aberturas, nenhum Baixar; o vídeo continua "gerando" para a próxima rodada baixar.
    assert celular.falhas_ao_carregar == 99 - flow.ABERTURAS_DO_VIDEO
    assert not celular.baixado and flow.producao()["estado"] == "gerando"


def test_versoes_sem_a_do_modelo_do_teste_nao_baixam(celular):
    celular.teste["videos"] = {"Veo 3.1 - Lite": {"custo": 10, "estado": "gerando"}}
    flow.guardar(teste=celular.teste)
    celular.gerado, celular.versoes = True, ["Omni 1.2 Flash", "Omni 1.1 Flash"]
    assert flow.teste() == 1
    assert not celular.baixado and celular.mandados == []
    assert ("parou", "baixar: o vídeo mais novo não é do modelo do teste") in celular.guardados


# --- A produção: 1 vídeo de IA por dia, que vira rascunho do robô (P232 1) ---

def _escolhido():
    return {"id": "ia:2026-11-16", "link": "https://s.shopee.com.br/abc", "nome": "Copo Térmico Inox", "foto": _jpeg(),
            "estilo": "comedia", "prompt": "The exact stainless steel tumbler from the photo, a funny kitchen scene.",
            "cena": "O copo na bancada da cozinha.", "item": "456", "valor": 3.5,
            "origem": "os produtos em alta da Shopee"}


def test_producao_gera_no_omni_1_2_baixa_e_confere_sem_mandar_ao_privado(celular, capsys):
    # Escolha do Rafael (15/11, P232 1): 1 vídeo por dia no Omni 1.2 Flash, que vira rascunho do robô.
    atual = flow.comecar_producao("2026-11-16", _escolhido(), 1)
    assert atual["estado"] == "escolhido" and (atual["modelo"], atual["custo"]) == ("Omni 1.2 Flash", 24)
    assert atual["foto"].endswith("producao_2026-11-16.jpg") and atual["id_video"] == "ia:2026-11-16"
    # De que lista da API de afiliado o produto veio (P234 1) fica no andamento, para o aviso do rascunho.
    assert atual["origem"] == "os produtos em alta da Shopee"
    assert flow.estilos_recentes()[-1] == "comedia"
    # Até o Gerar, o produto ainda pode voltar à escolha; tocado o Gerar, ele não ganha outro vídeo (P234 1).
    assert flow.itens_gerados() == []
    assert flow.producao_no_celular(celular, atual) is True
    assert celular.geracoes == 1 and celular.modelo == "Omni 1.2 Flash"
    assert flow.itens_gerados() == ["456"]
    atual = flow.producao()
    assert atual["estado"] == "baixado" and atual["arquivo"].endswith("producao_2026-11-16.mp4")
    assert atual["gerado_em"] and atual["custo"] == 24
    assert flow.video_pronto() is None
    assert flow.conferir_a_producao() == "pronto"
    assert flow.video_pronto()["conferencia"]["mesmo"] is True
    # A foto sai da galeria, e nada vai ao privado: o vídeo vira um rascunho do robô.
    assert any(partes[:2] == ["rm", "-f"] for partes in celular.comandos) and celular.mandados == []
    # A espera do vídeo não guarda a tela de minuto em minuto: os casos ficam para as falhas.
    assert not any("esperando o vídeo" in motivo for _, motivo in celular.guardados)
    saida = capsys.readouterr().out
    assert "Gerar tocado (Omni 1.2 Flash, 24 créditos)" in saida and "Copo" not in saida and "tumbler" not in saida


def test_producao_com_outro_produto_no_video_e_descartada(celular, monkeypatch):
    async def conferir(caminho, prompt, imagens=None):
        return '{"mesmo_produto": false, "diferencas": "a tampa é outra", "defeitos": ""}'

    monkeypatch.setattr(flow.api_gemini, "analisar_video_gemini", conferir)
    atual = flow.comecar_producao("2026-11-16", _escolhido(), 1)
    assert flow.producao_no_celular(celular, atual) is True
    assert flow.conferir_a_producao() == "descartado" and flow.video_pronto() is None
    assert "o produto muda: a tampa é outra" in flow.legenda_da_producao(flow.producao())


def test_producao_com_mais_um_produto_em_destaque_e_descartada(celular, monkeypatch):
    # O vídeo de IA de 27/11/2026: o produto do anúncio estava no comercial, mas o plano final mostrava um panetone,
    # e a conferência, que só comparava o produto com a foto, deixou passar. O outro produto, comida ou bebida em
    # destaque descarta o vídeo, como o de outro produto (P245 1 e P247 1).
    pedidos = []

    async def conferir(caminho, prompt, imagens=None):
        pedidos.append(prompt)
        return ('{"mesmo_produto": true, "diferencas": "", "outro_produto": true, "qual_outro": "um  panetone na '
                'mesa", "boca_nao_combina_com_a_voz": false, "defeitos": ""}')

    monkeypatch.setattr(flow.api_gemini, "analisar_video_gemini", conferir)
    atual = flow.comecar_producao("2026-11-27", _escolhido(), 1)
    assert flow.producao_no_celular(celular, atual) is True
    assert flow.conferir_a_producao() == "descartado" and flow.video_pronto() is None
    assert '"outro_produto": true ou false' in pedidos[0]
    assert '"boca_nao_combina_com_a_voz": true ou false' in pedidos[0]
    atual = flow.producao()
    assert atual["conferencia"]["outro"] is True and atual["conferencia"]["qual_outro"] == "um panetone na mesa"
    assert "aparece outro produto no vídeo: um panetone na mesa" in flow.legenda_da_producao(atual)


def test_conferencia_le_o_outro_produto_e_a_boca_e_avisa_a_boca_so_na_propaganda():
    lido = flow.ler_conferencia('{"mesmo_produto": true, "diferencas": "", "outro_produto": false, '
                                '"qual_outro": "", "boca_nao_combina_com_a_voz": true, "defeitos": ""}')
    assert (lido["mesmo"], lido["outro"], lido["boca"]) == (True, False, True)
    assert flow.ler_conferencia('{"mesmo_produto": true, "outro_produto": "talvez"}')["outro"] is None
    assert not flow.com_outro_produto(lido) and not flow.com_outro_produto({}) and not flow.com_outro_produto(None)
    assert flow.com_outro_produto({"mesmo": False}) and flow.com_outro_produto({"mesmo": True, "outro": True})
    assert flow.texto_da_conferencia(lido) == "o produto é o mesmo da foto do anúncio"
    assert flow.texto_da_conferencia({"mesmo": None, "outro": True}) == "aparece outro produto no vídeo: sem detalhes"
    assert flow.texto_da_conferencia({}) == "não deu para conferir"
    # Na propaganda de TV, a voz é a do locutor (P270 1): a boca que não combina com ela vai no aviso; nos outros
    # formatos, quem aparece fala com a própria voz, e nada é dito.
    propaganda = {"formato": flow.ESTILO_DA_PROPAGANDA, "estilo": flow.ESTILO_DA_PROPAGANDA, "conferencia": lido,
                  "fala": "Sua casa mais bonita. Garanta a sua!", "cena": "c", "modelo": "Omni 1.2 Flash"}
    assert flow.BOCA_NA_PROPAGANDA in flow.legenda_da_producao(propaganda)
    assert flow.linha_da_boca(dict(propaganda, formato=flow.ESTILO_DO_VENDEDOR)) == ""
    assert flow.linha_da_boca(dict(propaganda, conferencia=dict(lido, boca=False))) == ""
    assert flow.BOCA_NA_PROPAGANDA in flow.legenda_da_amostra(dict(propaganda, com_personagem=True), lido)


def test_conferencia_marca_a_boca_que_nao_combina_com_a_voz_e_nao_a_pessoa_que_fala_a_frase_inteira():
    # O vídeo de IA de 27/11/2026: a voz do locutor, de um homem novo, saiu na boca de uma senhora, e só em metade da
    # frase. O Rafael: o problema não é ela falar, é a voz não combinar com ela e a boca mexer só numa parte da fala;
    # falando a frase inteira, com uma voz que combina com ela, faria sentido manter.
    pedido = flow.PEDIDO_DA_CONFERENCIA
    # O produto do vídeo e o da imagem são olhados detalhe por detalhe, pela lista da Central de Ajuda (23/12/2026).
    for conferencia in (pedido, flow.PEDIDO_DA_CONFERENCIA_DA_IMAGEM,
                        flow.PEDIDO_DA_CONFERENCIA_DA_PESSOA_SORTEADA.format(pessoa="uma mulher de uns 40 anos",
                                                                              no_corpo="")):
        assert flow.ps.DETALHES_QUE_A_IA_MUDA in conferencia
    assert "a voz é de outro gênero, de outra idade ou de outro porte" in pedido
    assert "a boca mexe só numa parte da fala e fica fechada no resto" in pedido
    assert "quem fala a frase inteira, com uma voz que combina com ele, não conta" in pedido
    assert "boca_mexendo" not in pedido and "mexe a boca como se falasse" not in pedido
    # A resposta antiga, da boca que só mexe, não vira o aviso.
    so_mexe = flow.ler_conferencia('{"mesmo_produto": true, "outro_produto": false, "boca_mexendo": true}')
    assert so_mexe["boca"] is None
    propaganda = {"formato": flow.ESTILO_DA_PROPAGANDA, "conferencia": so_mexe}
    assert flow.linha_da_boca(propaganda) == ""
    fora_da_voz = flow.ler_conferencia('{"mesmo_produto": true, "boca_nao_combina_com_a_voz": true}')
    assert flow.linha_da_boca(dict(propaganda, conferencia=fora_da_voz)) == flow.BOCA_NA_PROPAGANDA
    assert "não combina com a voz" in flow.BOCA_NA_PROPAGANDA and "só numa parte da fala" in flow.BOCA_NA_PROPAGANDA


def test_propaganda_com_a_boca_fora_da_voz_e_descartada_so_na_propaganda(celular, monkeypatch, tmp_path):
    # Escolha do Rafael (27/11/2026, P316 1): na propaganda de TV, a boca de quem aparece que não combina com a voz
    # (a voz do locutor, de um homem novo, na boca de uma senhora, e só em metade da frase) descarta o vídeo, como o de
    # outro produto: ele não vira rascunho, e o aviso do descartado diz por quê.
    flow.comecar_producao("2026-11-27", _escolhido_da_propaganda(), 1)
    arquivo = tmp_path / "producao_2026-11-27.mp4"
    arquivo.write_bytes(b"video")
    flow.guardar_producao(estado="baixado", arquivo=str(arquivo))
    boca = {"mesmo": True, "diferencas": "", "outro": False, "qual_outro": "", "boca": True, "defeitos": ""}
    monkeypatch.setattr(flow, "conferir_o_video", lambda caminho, foto: dict(boca))
    assert flow.conferir_a_producao() == "descartado" and flow.video_pronto() is None
    assert flow.BOCA_NA_PROPAGANDA in flow.legenda_da_producao(flow.producao())
    # A conferência que não marca a boca deixa a propaganda seguir; fora da propaganda (as amostras dos outros
    # formatos), quem aparece fala com a própria voz, e nada é descartado por isso.
    assert flow.boca_fora_da_voz({"formato": flow.ESTILO_DA_PROPAGANDA, "conferencia": boca})
    assert not flow.boca_fora_da_voz({"formato": flow.ESTILO_DA_PROPAGANDA, "conferencia": dict(boca, boca=False)})
    assert not flow.boca_fora_da_voz({"formato": flow.ESTILO_DA_PROPAGANDA, "conferencia": dict(boca, boca=None)})
    assert not flow.boca_fora_da_voz({"formato": flow.ESTILO_DO_VENDEDOR, "conferencia": boca})


def test_prompt_da_propaganda_termina_com_os_planos_do_produto_e_a_boca_fechada():
    # As frases vão fixas no fim do prompt, mesmo que a IA que escreve o pedido as esqueça; a da boca, só com o
    # personagem em cena (P278 1).
    so_o_produto = flow.prompt_da_propaganda("Premium TV commercial of the tree.")
    assert so_o_produto == (f"Premium TV commercial of the tree. {flow.PLANOS_DO_PRODUTO} {flow.DICCAO_CLARA}")
    com_pessoa = flow.prompt_da_propaganda("Premium TV commercial of the tree.", com_pessoa=True)
    assert com_pessoa.endswith(f"{flow.PLANOS_DO_PRODUTO} {flow.BOCA_FECHADA} {flow.DICCAO_CLARA}")
    # Sem repetir a frase que o prompt já tem, sem mudar o que já está pronto e sem passar das letras do prompt.
    assert flow.prompt_da_propaganda(com_pessoa, com_pessoa=True) == com_pessoa
    assert flow.prompt_da_propaganda("") == ""
    comprido = flow.prompt_da_propaganda("word " * 300, com_pessoa=True)
    assert len(comprido) <= flow.LETRAS_DO_PROMPT
    assert flow.BOCA_FECHADA in comprido and flow.PLANOS_DO_PRODUTO in comprido
    assert comprido.endswith(flow.DICCAO_CLARA)


def test_producao_ja_gerada_so_baixa_sem_gerar_outro(celular):
    flow.comecar_producao("2026-11-16", _escolhido(), 1)
    flow.guardar_producao(estado="gerando", gerado_em="2026-11-16 08:00:00")
    celular.gerado, celular.modelo_do_video = True, "Omni 1.2 Flash"
    assert flow.producao_no_celular(celular, flow.producao()) is True
    assert celular.geracoes == 0 and flow.producao()["estado"] == "baixado"


def test_producao_parada_no_flow_guarda_o_caso(celular, monkeypatch):
    monkeypatch.setattr(flow, "ESPERA_DO_GERANDO", 0.05)
    celular.falha_ao_gerar = True
    atual = flow.comecar_producao("2026-11-16", _escolhido(), 1)
    with pytest.raises(flow.Parada):
        flow.producao_no_celular(celular, atual)
    assert ("parou", "gerar: o Flow não mostrou o vídeo sendo gerado") in celular.guardados
    assert flow.producao()["estado"] == "gerando"
    # O Gerar foi tocado (o crédito pode ter sido gasto): o produto já fica de fora das próximas escolhas.
    assert flow.itens_gerados() == ["456"]


def test_producao_nova_tira_os_arquivos_da_de_antes(celular):
    flow.comecar_producao("2026-11-15", _escolhido(), 1)
    antiga = flow.producao()["foto"]
    flow.comecar_producao("2026-11-16", _escolhido(), 1)
    import os
    assert not os.path.exists(antiga) and os.path.exists(flow.producao()["foto"])


def test_legenda_da_producao_e_bebida_em_espera_no_pedido(monkeypatch):
    legenda = flow.legenda_da_producao({"modelo": "Omni 1.2 Flash", "custo": 24, "estilo": "fala",
                                        "cena": "Uma moça mostra o copo.",
                                        "conferencia": {"mesmo": True, "diferencas": "", "defeitos": "a mão muda"}})
    for trecho in ("Omni 1.2 Flash (24 créditos de IA)", "pessoa falando do produto", "Uma moça mostra o copo.",
                   "o produto é o mesmo da foto do anúncio", "O que parece IA: a mão muda"):
        assert trecho in legenda
    # Bebida alcoólica em espera (P111): a IA diz que a foto não serve, antes de gastar o crédito do vídeo.
    pedidos = []

    async def ia(prompt, imagens=None):
        pedidos.append(prompt)
        return json.dumps({"serve": False, "motivo": "bebida", "estilo": "", "prompt": "", "cena": ""})

    monkeypatch.setattr(flow.ps, "anuncio_do_produto", lambda video: {"foto": _jpeg(), "nome": "Vinho Tinto"})
    monkeypatch.setattr(flow.api_gemini, "gerar_texto_gemini", ia)
    monkeypatch.setattr(flow.assistente, "BEBIDA_EM_ESPERA", True)
    assert flow.pedido_para_o_produto("https://s.shopee.com.br/vinho") is None
    assert flow.TRECHO_DA_BEBIDA in pedidos[0]
    # Os produtos proibidos na Shopee Vídeo vão junto, pela lista das diretrizes, também com a bebida liberada.
    assert "planta de verdade" in pedidos[0] and "canivete" in pedidos[0]
    monkeypatch.setattr(flow.assistente, "BEBIDA_EM_ESPERA", False)
    flow.pedido_para_o_produto("https://s.shopee.com.br/vinho")
    assert flow.TRECHO_DA_BEBIDA not in pedidos[1] and "canivete" in pedidos[1]


def test_pedido_pelo_anuncio_diz_se_a_foto_serve(monkeypatch):
    # A escolha pela lista da API de afiliado (P234 1) já tem o nome e a foto do anúncio, e precisa saber se a IA
    # recusou a foto (o produto não volta à escolha) ou se não deu para saber (ele volta).
    respostas = []

    async def ia(prompt, imagens=None):
        assert "Copo Térmico Inox" in prompt and imagens[0][1] == "image/jpeg"
        return respostas.pop(0)

    monkeypatch.setattr(flow.api_gemini, "gerar_texto_gemini", ia)
    link = "https://s.shopee.com.br/copo"
    respostas.append(json.dumps({"serve": True, "motivo": "", "estilo": "fala", "prompt": "The exact tumbler.",
                                 "cena": "Uma moça mostra o copo."}))
    pedido, serve = flow.pedido_para_o_anuncio(link, "Copo Térmico Inox", _jpeg())
    assert serve is True and pedido["link"] == link and pedido["nome"] == "Copo Térmico Inox"
    assert pedido["estilo"] == "fala" and pedido["prompt"] == "The exact tumbler." and pedido["foto"]
    respostas.append(json.dumps({"serve": False, "motivo": "colagem de fotos"}))
    assert flow.pedido_para_o_anuncio(link, "Copo Térmico Inox", _jpeg()) == (None, False)
    # Sem a resposta da IA, sem a foto ou sem o nome, não dá para saber: None, e a IA nem é chamada sem a foto.
    respostas.append("não sei")
    assert flow.pedido_para_o_anuncio(link, "Copo Térmico Inox", _jpeg()) == (None, None)
    assert flow.pedido_para_o_anuncio(link, "Copo Térmico Inox", None) == (None, None)
    assert flow.pedido_para_o_anuncio(link, "Copo Térmico Inox", b"nao e imagem") == (None, None)


def test_produto_que_a_ia_de_video_muda_sai_da_escolha_mesmo_com_a_foto_boa(monkeypatch):
    # Escolha do Rafael (16/11, P245 1): em 16/11, os 2 vídeos de IA pedidos no De IA ✨ foram gerados e descartados
    # pelas conferências (a TV não saiu igual à da foto). A IA que olha a foto diz também se o produto tem o que a IA
    # de vídeo costuma mudar (tela, marca ou letras no corpo, muitos botões), e ele sai antes de gastar o crédito.
    respostas, pedidos = [], []

    async def ia(prompt, imagens=None):
        pedidos.append(prompt)
        return respostas.pop(0)

    monkeypatch.setattr(flow.api_gemini, "gerar_texto_gemini", ia)
    link = "https://s.shopee.com.br/tv"
    respostas.append(json.dumps({"serve": True, "muda_na_ia": True, "motivo": "tela e marca", "estilo": "fala",
                                 "prompt": "The exact TV.", "cena": "Uma família vê a TV."}))
    assert flow.pedido_para_o_anuncio(link, "Smart TV 50", _jpeg()) == (None, flow.MUDA_NA_IA)
    assert '"muda_na_ia"' in pedidos[0] and "tela (TV, celular" in pedidos[0] and "letras no corpo" in pedidos[0]
    # Com a marca falsa (ou sem ela, como antes), vale a foto boa.
    respostas.append(json.dumps({"serve": True, "muda_na_ia": False, "motivo": "", "estilo": "fala",
                                 "prompt": "The exact tumbler.", "cena": "Uma moça mostra o copo."}))
    pedido, serve = flow.pedido_para_o_anuncio(link, "Copo Térmico Inox", _jpeg())
    assert serve is True and pedido["prompt"] == "The exact tumbler."
    # A foto que não serve continua recusada pela foto, mesmo com a marca.
    respostas.append(json.dumps({"serve": False, "muda_na_ia": True, "motivo": "colagem de fotos"}))
    assert flow.pedido_para_o_anuncio(link, "Smart TV 50", _jpeg()) == (None, False)
    # O aviso do vídeo que outra conferência descartou vai sem a do Flow, que o deixou passar.
    atual = {"modelo": "Omni 1.2 Flash", "custo": 24, "estilo": "fala", "cena": "Uma família vê a TV.",
             "conferencia": {"mesmo": True, "diferencas": "", "defeitos": ""}}
    assert "🔎" in flow.legenda_da_producao(atual)
    assert "🔎" not in flow.legenda_da_producao(atual, com_a_conferencia=False)
    assert "Omni 1.2 Flash (24 créditos de IA)" in flow.legenda_da_producao(atual, com_a_conferencia=False)
    assert flow.pedido_para_o_anuncio(link, "", _jpeg()) == (None, None) and respostas == []


def test_produto_gerado_guarda_a_hora_do_gerar_e_volta_depois_do_prazo(bm, monkeypatch):
    # P312 1 (26/11): o produto que teve um vídeo de IA ganha outro, novo, depois do prazo que o robô passa (os 7 dias
    # da P307), contado da hora do Gerar. O gerado antes de a hora ser guardada conta como do fim de 26/11: nenhum
    # ganha outro vídeo antes dos 7 dias.
    flow.lembrar_item_gerado("11", "2026-11-20 09:00:00")
    flow.lembrar_item_gerado("22", "2026-11-25 10:00:00")
    db.atualizar_config(flow.CHAVE, lambda dados: dados["itens_gerados"].insert(0, "33"))
    assert flow.itens_gerados() == ["33", "11", "22"]
    assert flow.itens_gerados("2026-11-19 12:00:00") == ["33", "11", "22"]
    assert flow.itens_gerados("2026-11-20 09:00:00") == ["33", "22"]
    assert flow.itens_gerados("2026-11-26 12:00:00") == ["33"]
    assert flow.itens_gerados(flow.GERADO_SEM_A_HORA) == []
    # Gerado de novo, ganha a hora nova e vai para o fim; a hora sai junto com o produto que sai da lista.
    flow.lembrar_item_gerado("11", "2026-11-27 09:00:00")
    assert flow.itens_gerados() == ["33", "22", "11"] and flow.itens_gerados("2026-11-26 12:00:00") == ["33", "11"]
    monkeypatch.setattr(flow, "ITENS_LEMBRADOS", 2)
    flow.lembrar_item_gerado("44")
    dados = db.ler_config(flow.CHAVE)
    assert dados["itens_gerados"] == ["11", "44"] and set(dados["gerados_em"]) == {"11", "44"}
    # Sem a hora, vale a de agora ("AAAA-MM-DD HH:MM:SS").
    assert dados["gerados_em"]["44"] == flow.agora() or len(dados["gerados_em"]["44"]) == 19


def test_memoria_dos_produtos_que_nao_voltam_a_escolha(bm, monkeypatch):
    # P234 1: a lista da API muda pouco de um dia para o outro. O produto que já teve um vídeo gerado e o de foto
    # que a IA recusou ficam lembrados (só os números), sem repetir, os mais novos por último.
    assert flow.itens_gerados() == [] and flow.fotos_recusadas() == []
    flow.lembrar_item_gerado("11")
    flow.lembrar_item_gerado(22)
    flow.lembrar_item_gerado("11")
    flow.lembrar_item_gerado("")
    flow.lembrar_foto_recusada("33")
    assert flow.itens_gerados() == ["22", "11"] and flow.fotos_recusadas() == ["33"]
    # O resto da chave do Flow (o andamento do dia, os estilos) fica como estava.
    flow.guardar_producao(estado="pronto")
    flow.lembrar_foto_recusada("44")
    assert flow.producao()["estado"] == "pronto" and flow.fotos_recusadas() == ["33", "44"]
    monkeypatch.setattr(flow, "ITENS_LEMBRADOS", 2)
    flow.lembrar_foto_recusada("55")
    assert flow.fotos_recusadas() == ["44", "55"]


# --- As amostras: vídeos de teste da produção, só no privado do Rafael (P236 1) ---

def _escolha_da_amostra(monkeypatch):
    """A escolha do robô (P234 1) de mentira: cada pedido dá o próximo produto; guarda o que foi deixado de fora."""
    import robo_shopee_video as robo
    pedidos = []

    def escolher(agora=None, fora=(), amostra=False, longo=False, fala_inteira=False, maos_e_voz=False):
        pedidos.append((list(fora), amostra))
        item = str(455 + len(pedidos))
        return ({"id": "ia:2026-11-16", "link": f"https://s.shopee.com.br/curto{item}", "nome": "Copo Térmico Inox",
                 "foto": _jpeg(), "estilo": "fala", "prompt": "The exact tumbler from the photo, a woman talks.",
                 "cena": "Uma moça mostra o copo.", "item": item, "valor": 6.5, "posicao": 1,
                 "origem": "os produtos em alta da Shopee"}, "os produtos em alta da Shopee", True)

    monkeypatch.setattr(robo, "escolher_para_o_video_de_ia", escolher)
    return pedidos


def test_amostra_gera_no_modelo_da_producao_e_vai_so_ao_privado(celular, monkeypatch, capsys):
    # Pedido do Rafael (16/11, P236 1): ver como os vídeos de IA estão ficando sem esperar o do dia. A amostra é um
    # vídeo como o da produção, que vai só ao privado dele; roda fora do Horário do Robô, porque ele pediu.
    pedidos = _escolha_da_amostra(monkeypatch)
    monkeypatch.setattr(flow.ps, "no_horario_das_rodadas", lambda: False)
    assert flow.main(["amostra"]) == 0
    assert pedidos == [([], True)] and celular.geracoes == 1 and celular.modelo == "Omni 1.2 Flash"
    (caminho, legenda), = celular.mandados
    assert caminho.endswith("amostra.mp4")
    for trecho in ("Amostra do vídeo de IA nº 1", "Omni 1.2 Flash (24 créditos de IA)", "Copo Térmico Inox",
                   "Paga R$ 6,50 por venda", "os produtos em alta da Shopee", "Uma moça mostra o copo.",
                   "pessoa falando do produto", "o produto é o mesmo da foto do anúncio", "Nada foi postado"):
        assert trecho in legenda, trecho
    assert len(celular.fotos) == 1 and "amostra nº 1" in celular.fotos[0][1]
    assert "Anúncio: https://shopee.com.br/product/123/456" in celular.fotos[0][1]
    # Não vira rascunho nem muda o vídeo do dia: a produção fica como estava, e o produto pode ser o do dia.
    assert flow.producao() == {} and flow.itens_gerados() == [] and flow.amostras_feitas() == ["456"]
    assert flow.estilos_recentes()[-1] == "fala"
    # A próxima amostra deixa de fora o produto da anterior.
    monkeypatch.setattr(flow.ps, "conectar", lambda celular=False, novo=Flow(): novo)
    assert flow.main(["amostra"]) == 0
    assert pedidos[-1] == (["456"], True) and flow.amostras_feitas() == ["456", "457"]
    assert len(celular.mandados) == 2 and "Amostra do vídeo de IA nº 2" in celular.mandados[-1][1]
    # O log público não tem o produto, o pedido nem o link.
    saida = capsys.readouterr().out
    assert "Gerar tocado (Omni 1.2 Flash, 24 créditos)" in saida and "Amostra nº 2: vídeo mandado" in saida
    for privado in ("Copo", "tumbler", "shopee.com.br", "6,50"):
        assert privado not in saida, privado


def test_amostra_ja_gerada_so_baixa_e_a_que_nao_foi_ao_privado_vai_sem_gerar(celular, monkeypatch, capsys):
    pedidos = _escolha_da_amostra(monkeypatch)
    # A rodada de antes tocou no Gerar e o vídeo não ficou pronto a tempo: esta só baixa e manda, sem outro Gerar.
    no_celular = flow._amostra_no_celular
    monkeypatch.setattr(flow, "_amostra_no_celular", lambda atual, sem_gerar, so_baixar: 1)
    assert flow.main(["amostra"]) == 1 and len(pedidos) == 1
    flow.marcar_amostra(estado="gerando", gerado_em="2026-11-16 00:30:00")
    monkeypatch.setattr(flow, "_amostra_no_celular", no_celular)
    celular.gerado, celular.modelo_do_video = True, "Omni 1.2 Flash"
    assert flow.amostra() == 0
    assert len(pedidos) == 1 and celular.geracoes == 0 and len(celular.mandados) == 1
    assert "já gerada; falta baixar e mandar" in capsys.readouterr().out
    # O vídeo baixado que o Telegram recusou vai na próxima vez, sem o celular.
    flow.marcar_amostra(estado="baixado")
    monkeypatch.setattr(flow.celular_robo, "conectado", lambda: pytest.fail("não precisa do celular"))
    assert flow.amostra() == 0 and len(pedidos) == 1 and len(celular.mandados) == 2
    assert flow.amostra_guardada()["estado"] == "enviado" and flow.amostras_feitas() == ["456"]


def test_amostra_sem_produto_ou_com_a_lista_negada_nao_toca_no_celular(celular, monkeypatch, capsys):
    import robo_shopee_video as robo

    def negada(agora=None, fora=(), amostra=False, longo=False, fala_inteira=False, maos_e_voz=False):
        raise robo.api_shopee.BuscaNegada("código 10.000")

    monkeypatch.setattr(robo, "escolher_para_o_video_de_ia", negada)
    assert flow.amostra() == 1
    monkeypatch.setattr(robo, "escolher_para_o_video_de_ia",
                        lambda agora=None, fora=(), amostra=False, longo=False, fala_inteira=False, maos_e_voz=False: (
                            None, "os produtos em alta da Shopee", False))
    assert flow.amostra() == 1
    saida = capsys.readouterr().out
    assert "negou a lista de produtos (código 10.000)" in saida and "nenhum produto da lista serviu" in saida
    assert celular.toques == [] and celular.geracoes == 0 and celular.mandados == []


def test_os_gerar_do_dia_passam_de_um_andamento_ao_outro(monkeypatch, tmp_path):
    # O limite de vídeos de IA do dia (P243) conta o do robô e os do Preparar 1 Agora ⚡: cada Gerar soma uma vez, e a
    # conta passa ao andamento seguinte do mesmo dia; o do botão guarda se o do robô já tinha saído.
    monkeypatch.setattr(flow, "PASTA", str(tmp_path))
    # No servidor a tabela já existe (o bot_mestre cria).
    with db.conexao() as con:
        con.execute("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    flow.recomecar_producao("2026-10-22", estado="escolhido", item="1")
    assert flow.gerados_no_dia("2026-10-22") == 0
    flow._marcar_a_producao(estado="gerando", gerado_em="2026-10-22 08:00:00")
    assert flow.gerados_no_dia("2026-10-22") == 1
    # O mesmo Gerar anotado de novo não conta duas vezes.
    flow._marcar_a_producao(gerado_em="2026-10-22 08:00:05")
    assert flow.gerados_no_dia("2026-10-22") == 1
    flow.guardar_producao(estado="usado")
    flow.recomecar_producao("2026-10-22", estado="escolhido", item="2", do_botao=True)
    atual = flow.producao()
    assert atual["do_botao"] is True and atual["do_robo_fechado"] is True
    assert flow.gerados_no_dia("2026-10-22") == 1 and flow.o_do_robo_saiu("2026-10-22")
    flow._marcar_a_producao(estado="gerando", gerado_em="2026-10-22 15:00:00")
    assert flow.gerados_no_dia("2026-10-22") == 2
    # Outro dia, outra conta, e o do robô ainda não saiu nele.
    assert flow.gerados_no_dia("2026-10-23") == 0 and not flow.o_do_robo_saiu("2026-10-23")
    flow.recomecar_producao("2026-10-23", estado="escolhido", item="3")
    assert flow.gerados_no_dia("2026-10-23") == 0 and flow.producao().get("do_botao") is None


# --- O vídeo de IA de 16 s com uma pessoa vendendo o produto (P246 1) ---

CONTINUACAO = "She keeps talking while using the exact tumbler, shows it keeps ice and ends with a call to buy."


def _escolha_longa(monkeypatch):
    """A escolha do robô de mentira para a amostra de 16 s: o pedido com a continuação do Estender e a fala."""
    import robo_shopee_video as robo
    pedidos = []

    def escolher(agora=None, fora=(), amostra=False, longo=False, fala_inteira=False, maos_e_voz=False):
        pedidos.append((list(fora), amostra, longo) + (("fala inteira",) if fala_inteira else ())
                       + (("mãos e voz",) if maos_e_voz else ()))
        item = str(455 + len(pedidos))
        return ({"id": "ia:2026-11-16", "link": f"https://s.shopee.com.br/curto{item}", "nome": "Copo Térmico Inox",
                 "foto": _jpeg(), "estilo": flow.ESTILO_DAS_MAOS_E_VOZ if maos_e_voz else flow.ESTILO_DO_VENDEDOR,
                 "prompt": "A woman holds the exact tumbler and says the hook.", "continuacao": CONTINUACAO,
                 "fala": "Gelo que dura o dia todo? Olha esse copo! Garanta já o seu!",
                 "cena": "Uma moça vende o copo na cozinha.", "item": item, "valor": 6.5, "posicao": 1,
                 "origem": "os produtos em alta da Shopee"}, "os produtos em alta da Shopee", True)

    monkeypatch.setattr(robo, "escolher_para_o_video_de_ia", escolher)
    return pedidos


def _duracoes(monkeypatch, celular, estendida):
    """A duração de cada vídeo baixado (a versão estendida com `estendida` s, a original com 8) e o juntar falso."""
    juntados = []

    def duracao(caminho, timeout=30):
        if juntados and caminho == juntados[-1][1]:
            return 16.0
        return float(estendida) if celular.baixadas and celular.baixadas[-1] == 1 else 8.0

    def juntar(partes, destino, espera=300):
        juntados.append(([p.rsplit(".", 2)[-2] for p in partes], destino))
        with open(destino, "wb") as arquivo:
            arquivo.write(b"\0" * 4096)
        return ""

    monkeypatch.setattr(flow.videos, "duracao", duracao)
    monkeypatch.setattr(flow.videos, "juntar", juntar)
    return juntados


def test_amostra_de_16_s_gera_estende_baixa_a_versao_estendida_e_vai_so_ao_privado(celular, monkeypatch, capsys):
    # Escolha do Rafael (16/11, P246 1): os vídeos de IA estavam "fracos e sem graça, além de curtos"; a amostra do
    # formato novo tem 16 s, os 8 s gerados pela foto e mais 8 s do Estender, com uma pessoa vendendo o produto.
    pedidos = _escolha_longa(monkeypatch)
    juntados = _duracoes(monkeypatch, celular, estendida=16)
    estilos = flow.estilos_recentes()
    assert flow.main(["amostra", "--longa"]) == 0
    assert pedidos == [([], True, True)]
    # Um Gerar para os 8 s e um para o Estender, com a continuação escrita no painel; o botão da duração nunca é tocado.
    assert celular.geracoes == 1 and celular.extensoes == 1 and celular.texto_estendido == CONTINUACAO
    assert celular.toques_proibidos == [] and celular.baixadas == [1] and juntados == []
    (caminho, legenda), = celular.mandados
    assert caminho.endswith("amostra.mp4")
    for trecho in ("Amostra nº 1 do vídeo de IA de 16 s", "48 créditos de IA: 24 dos 8 s gerados e 24 do Estender",
                   "Gelo que dura o dia todo? Olha esse copo! Garanta já o seu!", "Copo Térmico Inox",
                   "o produto é o mesmo da foto do anúncio", "16 s",
                   "como os vídeos de IA de 16 s estão ficando. O vídeo de IA do dia sai normalmente"):
        assert trecho in legenda, trecho
    atual = flow.amostra_guardada()
    assert atual["estado"] == "enviado" and atual["custo"] == 48 and atual["duracao"] == 16 and atual["longa"]
    # O jeito do vídeo de 16 s fica fora da variação dos estilos dos vídeos de 8 s.
    assert flow.estilos_recentes() == estilos
    saida = capsys.readouterr().out
    for trecho in ("Gerar dos 8 s tocado (Omni 1.2 Flash, 24 créditos)", "Gerar do Estender tocado (8 s, 24 créditos)",
                   "versão estendida pronta", "vídeo de 16 s baixado"):
        assert trecho in saida, trecho
    for privado in ("Copo", "tumbler", "Gelo", "shopee.com.br", "6,50"):
        assert privado not in saida, privado


def test_amostra_de_16_s_com_so_a_continuacao_baixa_a_original_e_junta_as_duas(celular, monkeypatch, capsys):
    # A versão estendida que o Flow baixa com menos de 12 s é só a continuação: a original vem também, e as duas são
    # juntadas no servidor, a original primeiro.
    _escolha_longa(monkeypatch)
    juntados = _duracoes(monkeypatch, celular, estendida=8)
    assert flow.main(["amostra", "--longa"]) == 0
    assert celular.baixadas == [1, 0]
    (partes, destino), = juntados
    assert partes == ["original", "continuacao"] and destino.endswith("amostra.mp4")
    assert flow.amostra_guardada()["duracao"] == 16
    assert "a original e a continuação foram juntadas" in capsys.readouterr().out
    assert [n for n in __import__("os").listdir(flow.PASTA) if "continuacao" in n or "original" in n] == []


def test_baixar_que_traz_a_mesma_versao_duas_vezes_nao_junta(celular, monkeypatch):
    # Se o Baixar do menu trouxesse sempre a mesma versão, a "continuação" curta seria a própria original: o robô
    # para em vez de mandar um vídeo com a original repetida.
    _escolha_longa(monkeypatch)
    juntados = _duracoes(monkeypatch, celular, estendida=8)
    monkeypatch.setattr(flow.videos, "calcular_hash_video", lambda caminho: "mesmo")
    assert flow.main(["amostra", "--longa"]) == 1
    assert juntados == [] and celular.mandados == [] and flow.amostra_guardada()["estado"] == "estendendo"
    assert celular.guardados[-1] == ("parou", "juntar as duas partes: o Baixar trouxe a mesma versão duas vezes")


def test_estender_so_gera_com_tudo_conferido_e_continua_de_onde_parou(celular, monkeypatch, capsys):
    _escolha_longa(monkeypatch)
    _duracoes(monkeypatch, celular, estendida=16)
    # O painel com outra duração: o robô não toca no Gerar do Estender, e os 8 s já gerados ficam esperando.
    celular.rotulo_da_duracao = "Estender 10s"
    assert flow.main(["amostra", "--longa"]) == 1
    assert celular.geracoes == 1 and celular.extensoes == 0
    assert flow.amostra_guardada()["estado"] == "gerando" and celular.mandados == []
    assert "antes do Gerar do Estender: a duração não é a de 8 s" in capsys.readouterr().out
    # A próxima vez não gera os 8 s de novo: só estende. A versão estendida que não fica pronta a tempo é baixada na
    # vez seguinte, sem outro Gerar nem outro Estender.
    celular.rotulo_da_duracao, celular.texto_do_estender = "Estender 8s", ""
    celular.leituras_ao_estender = 10 ** 6
    monkeypatch.setattr(flow, "ESPERA_DA_GERACAO", 0.3)
    assert flow.main(["amostra", "--longa"]) == 1
    assert celular.geracoes == 1 and celular.extensoes == 1 and flow.amostra_guardada()["estado"] == "estendendo"
    assert "já gerada; falta estender, baixar e mandar" in capsys.readouterr().out
    celular.estendendo_leituras = 0
    monkeypatch.setattr(flow, "ESPERA_DA_GERACAO", 30)
    assert flow.main(["amostra", "--longa"]) == 0
    assert celular.geracoes == 1 and celular.extensoes == 1 and len(celular.mandados) == 1
    assert "já estendida; falta baixar e mandar" in capsys.readouterr().out


def test_video_que_ja_tem_a_versao_estendida_nao_e_estendido_de_novo(celular, monkeypatch):
    # A vez que caiu logo depois do Gerar do Estender, antes de anotar: o vídeo já tem a 2ª versão, e o robô segue
    # para baixar sem tocar no Estender outra vez.
    _escolha_longa(monkeypatch)
    _duracoes(monkeypatch, celular, estendida=16)
    celular.versoes = ["Omni 1.2 Flash", ""]
    assert flow.main(["amostra", "--longa"]) == 0
    assert celular.geracoes == 1 and celular.extensoes == 0 and len(celular.mandados) == 1


def test_estender_so_sai_do_video_com_a_continuacao_a_vista(celular, monkeypatch, capsys):
    # Visto no 1º vídeo de IA de 16 s da produção (17/11): o Flow fechado logo depois do Gerar do Estender, antes de
    # mostrar a continuação sendo gerada, a perdeu, e o vídeo ficou com uma versão só. O robô só sai do vídeo (o Flow
    # é aberto de novo, do zero) com a continuação à vista, e o vídeo de 16 s sai na mesma vez.
    _escolha_longa(monkeypatch)
    _duracoes(monkeypatch, celular, estendida=16)
    celular.atraso_da_continuacao = 3
    assert flow.main(["amostra", "--longa"]) == 0
    assert not celular.continuacao_perdida and celular.extensoes == 1 and len(celular.mandados) == 1
    assert flow.amostra_guardada()["duracao"] == 16
    assert "Flow: a continuação está sendo gerada" in capsys.readouterr().out


def test_continuacao_que_nao_aparece_para_e_a_vez_seguinte_nao_estende_de_novo(celular, monkeypatch, capsys):
    # Sem a continuação à vista depois do Gerar do Estender, a vez para ali, já anotada como "estendendo" (o crédito
    # pode ter ido): a seguinte nunca toca no Estender de novo. Com o vídeo de uma versão só e nada sendo gerado no
    # projeto, ela acaba em ESPERA_SEM_CONTINUACAO, sem esperar a ESPERA_DA_GERACAO inteira, e anota o porquê.
    _escolha_longa(monkeypatch)
    _duracoes(monkeypatch, celular, estendida=16)
    celular.atraso_da_continuacao = 10 ** 6
    assert flow.main(["amostra", "--longa"]) == 1
    assert flow.amostra_guardada()["estado"] == "estendendo" and celular.extensoes == 1
    assert celular.guardados[-1] == ("parou", "estender: a continuação não apareceu sendo gerada no vídeo")
    capsys.readouterr()
    monkeypatch.setattr(flow, "ESPERA_DA_GERACAO", 600)
    inicio = flow.time.monotonic()
    assert flow.main(["amostra", "--longa"]) == 1
    assert flow.time.monotonic() - inicio < 60
    assert celular.continuacao_perdida and celular.extensoes == 1 and celular.mandados == []
    atual = flow.amostra_guardada()
    assert atual["estado"] == "estendendo" and atual["espera"] == flow.SEM_CONTINUACAO
    assert "a versão estendida não ficou pronta (a continuação não veio)" in capsys.readouterr().out


class _Tela:
    """Um celular de mentira que mostra sempre a mesma tela."""

    def __init__(self, *nos):
        self.xml = "<hierarchy>" + "".join(nos) + "</hierarchy>"

    def dump_hierarchy(self):
        return self.xml


def test_espera_da_extensao_diz_por_que_acabou(monkeypatch):
    # O quadro mais novo de uma versão só e nada sendo gerado (a tela do projeto em 17/11, com a foto do anúncio no
    # quadro ao lado): a continuação não vem. Com o "Gerando…" na tela, a espera vai até a ESPERA_DA_GERACAO.
    monkeypatch.setattr(flow.time, "sleep", lambda segundos: None)
    monkeypatch.setattr(flow, "ESPERA_SEM_CONTINUACAO", 0.05)
    monkeypatch.setattr(flow, "ESPERA_DA_GERACAO", 0.3)
    uma = _no((0, 466, 537, 1422), desc="Mulher usando o copo, 1 item")
    duas = _no((0, 466, 537, 1422), desc="Mulher usando o copo, 2 itens")
    gerando = _no((0, 466, 537, 1422), desc="1%\nGerando…", clicavel=False)
    foto = _no((543, 466, 1080, 1004), desc="Copo na mesa, 1 item")
    assert flow.esperar_a_extensao(_Tela(uma, foto), guardar_telas=False) == (None, flow.SEM_CONTINUACAO)
    assert flow.esperar_a_extensao(_Tela(gerando, uma, foto), guardar_telas=False) == (None, flow.ESPERA_DA_EXTENSAO)
    segundos, porque = flow.esperar_a_extensao(_Tela(duas, foto), guardar_telas=False)
    assert segundos is not None and porque == ""


class _Telas:
    """Um celular de mentira que mostra as telas da lista, uma por leitura (a última fica)."""

    def __init__(self, *telas):
        self.telas, self.lidas = list(telas), 0

    def dump_hierarchy(self):
        self.lidas += 1
        return "<hierarchy>" + "".join(self.telas[min(self.lidas, len(self.telas)) - 1]) + "</hierarchy>"


def test_porcentagem_no_quadro_e_a_continuacao_ainda_sendo_gerada(monkeypatch):
    # No projeto, o quadro do vídeo que o Flow estende mostra a porcentagem (roteiro, 1ª amostra de 16 s, 17/11). Sem o
    # "Gerando…" escrito, a espera não pode concluir que a continuação não veio (o vídeo de IA pedido sairia sem
    # rascunho): espera o quadro ficar com as 2 versões.
    monkeypatch.setattr(flow.time, "sleep", lambda segundos: None)
    monkeypatch.setattr(flow, "ESPERA_SEM_CONTINUACAO", 0)
    monkeypatch.setattr(flow, "ESPERA_DA_GERACAO", 30)
    uma = _no((0, 466, 537, 1422), desc="Mulher usando o copo, 1 item")
    duas = _no((0, 466, 537, 1422), desc="Mulher usando o copo, 2 itens")
    porcentagem = _no((0, 466, 537, 1422), desc="45%", clicavel=False)
    foto = _no((543, 466, 1080, 1004), desc="Copo na mesa, 1 item")
    celular = _Telas(*[(porcentagem, uma, foto)] * 6, (duas, foto))
    segundos, porque = flow.esperar_a_extensao(celular, guardar_telas=False)
    assert segundos is not None and porque == "" and celular.lidas >= 6 + flow.PRONTO_SEGUIDAS
    # A porcentagem no quadro do projeto conta, com ou sem o "Gerando…"; a barra do player e a bateria, não.
    barra = _no((271, 2058, 397, 2184), "android.widget.SeekBar", desc="23%")
    bateria = _no((888, 49, 959, 96), texto="81%", pacote="com.android.systemui")
    gerando = _no((0, 466, 537, 1422), desc="1%\nGerando…", clicavel=False)
    assert flow.porcentagem_no_projeto("<hierarchy>" + porcentagem + "</hierarchy>")
    assert flow.porcentagem_no_projeto("<hierarchy>" + gerando + "</hierarchy>")
    assert not flow.porcentagem_no_projeto("<hierarchy>" + barra + bateria + uma + foto + "</hierarchy>")


def test_leitura_do_painel_do_estender():
    painel = ('<hierarchy>' + _no((0, 152, 1080, 1096), desc="1 de 1")
              + _no((45, 1319, 1035, 1445), "android.widget.EditText", texto=CONTINUACAO)
              + _no((620, 1445, 867, 1571), "android.widget.Button", "Estender 8s")
              + _no((888, 1445, 1014, 1571), "android.widget.Button", "Gerar", clicavel=False) + '</hierarchy>')
    lido = flow.painel_do_estender(painel)
    assert lido["caixa"] == (540, 1382) and lido["duracao"] == "Estender 8s" and lido["versoes"] == (1, 1)
    assert lido["gerar"] == (951, 1508) and lido["gerar_ligado"] is True
    assert flow.pronto_para_estender(painel, CONTINUACAO) == ""
    assert flow.pronto_para_estender(painel, "Other text") == "o texto da continuação não entrou"
    assert flow.pronto_para_estender(painel.replace("1 de 1", "1 de 2"), CONTINUACAO) == \
        "o vídeo de cima não é o de uma versão só"
    assert flow.pronto_para_estender(painel.replace('enabled="true" visible-to-user="true" bounds="[888',
                                                    'enabled="false" visible-to-user="true" bounds="[888'),
                                     CONTINUACAO) == "o Gerar está desligado"
    # O pedido do Criar (sem o botão da duração) e o vídeo aberto não são o painel do Estender.
    assert flow.painel_do_estender(painel.replace("Estender 8s", "Omni 1.2 Flash\nx1")) is None


def test_resposta_e_pedido_do_video_de_16_s(monkeypatch):
    resposta = ('{"serve": true, "muda_na_ia": false, "motivo": "", "prompt": "Part one.", "continuacao": "Part two.", '
                '"fala": "Gancho! Vantagens. Garanta já o seu!", "cena": "Uma moça vende o copo."}')
    lida = flow.ler_resposta(resposta, longo=True)
    assert lida["estilo"] == flow.ESTILO_DO_VENDEDOR and lida["continuacao"] == f"Part two. {flow.DICCAO_CLARA}"
    assert lida["fala"] == "Gancho! Vantagens. Garanta já o seu!" and lida["prompt"] == f"Part one. {flow.DICCAO_CLARA}"
    # Sem a continuação, o pedido de 16 s não serve; o de 8 s nem olha para ela.
    assert flow.ler_resposta(resposta.replace('"Part two."', '""'), longo=True) is None
    assert "continuacao" not in flow.ler_resposta(resposta)
    pedidos = []

    async def gerar(texto, imagens=None):
        pedidos.append(texto)
        return resposta

    monkeypatch.setattr(flow.api_gemini, "gerar_texto_gemini", gerar)
    pedido, serve = flow.pedido_para_o_anuncio("https://s.shopee.com.br/abc", "Copo Térmico Inox", _jpeg(), longo=True)
    assert serve is True and pedido["continuacao"] == flow.com_a_diccao("Part two.")
    assert pedido["fala"].startswith("Gancho")
    for trecho in ("16 segundos", "continuacao", "gancho", "Garanta a sua!", "muda_na_ia", "Copo Térmico Inox"):
        assert trecho in pedidos[-1], trecho
    flow.pedido_para_o_anuncio("https://s.shopee.com.br/abc", "Copo Térmico Inox", _jpeg())
    assert "8 segundos" in pedidos[-1] and "continuacao" not in pedidos[-1]


# --- Contra as alucinações do vídeo de 16 s (P248 1) ---

FALA_DA_1A_AMOSTRA = [(1.8, 2.4, "Cansado"), (2.5, 2.6, "de"), (2.7, 2.9, "comida"), (2.9, 3.5, "grudando"),
                      (3.6, 3.7, "na"), (3.7, 4.2, "panela?"), (6.3, 6.5, "Vou"), (6.5, 7.0, "feitecer"),
                      (7.0, 7.2, "já"), (7.2, 7.4, "essa"), (7.4, 7.9, "sela?"), (11.7, 12.2, "Limpeza"),
                      (12.3, 12.7, "super"), (12.8, 13.0, "fácil"), (13.1, 13.2, "e"), (13.5, 13.7, "nada"),
                      (13.8, 14.3, "gruda!"), (14.8, 15.1, "Aproveite"), (15.2, 15.3, "e"), (15.4, 15.6, "garanta"),
                      (15.6, 15.7, "o"), (15.8, 16.0, "seu...")]


def test_pedido_de_16_s_pede_acoes_simples_no_mesmo_lugar_e_fala_curta():
    # Escolha do Rafael (17/11, P248 1): na 1ª amostra, a tampa ficou grudada na alça, a pessoa foi a outro fogão com
    # uma panqueca do nada e voltou, o rosto mudou, e a fala saiu embolada e cortada. O pedido à IA não manda mais
    # abrir, cozinhar ou mostrar "em uso", deixa os 16 s no mesmo lugar e encurta a fala.
    pedido = flow.PEDIDO_DO_VENDEDOR.format(nome="Jogo de Panelas", evitar="", proibidos="")
    for trecho in ("só segura o produto, vira devagar e aponta", "sem abrir, fechar, desmontar", "cozinhar",
                   "no mesmo lugar, com o mesmo fundo e o mesmo enquadramento", "câmera parada", "sem corte",
                   "sem aparecer comida, objeto ou pessoa nova", "o vídeo já começa lá",
                   f"até {flow.PALAVRAS_POR_PARTE} palavras", "terminando antes dos 6 segundos",
                   "palavras curtas, comuns e fáceis de falar em voz alta", "every word pronounced clearly",
                   "Jogo de Panelas"):
        assert trecho in pedido, trecho
    assert flow.PALAVRAS_POR_PARTE == 10
    assert "em uso" not in pedido and "16 palavras" not in pedido and "celular na mão" not in pedido


def test_todo_pedido_com_fala_pede_a_fala_sem_embolar_do_mesmo_tamanho():
    # Escolha do Rafael (21/11/2026, P264 4): "tente evitar o máximo possível embolar, mas não qro reduzir fala nao".
    # Todo pedido com fala pede palavras fáceis de falar e a dicção clara; o tanto de palavras e o tempo da fala
    # ficam os mesmos.
    com_fala = {"vendedor": flow.PEDIDO_DO_VENDEDOR, "falando": flow.PEDIDO_DO_VENDEDOR_FALANDO,
                "curto": flow.PEDIDO_DO_VENDEDOR_CURTO, "mãos e voz": flow.PEDIDO_DAS_MAOS_E_VOZ,
                "mãos e voz curto": flow.PEDIDO_DAS_MAOS_E_VOZ_CURTO, "imagem": flow.PEDIDO_DO_VENDEDOR_PELA_IMAGEM,
                "imagem curto": flow.PEDIDO_DO_VENDEDOR_PELA_IMAGEM_CURTO,
                "comédia": flow.PEDIDO_DA_COMEDIA_PELA_IMAGEM}
    for nome, pedido in com_fala.items():
        assert flow._FALA_SEM_EMBOLAR in pedido, nome
        assert "every word pronounced clearly" in pedido, nome
    assert flow._FALA_SEM_EMBOLAR not in flow.PEDIDO_DO_UNBOXING
    assert flow.PALAVRAS_DA_FALA_INTEIRA == 14 and flow.PALAVRAS_POR_PARTE == 10
    assert "fala do 1º segundo até perto do fim" in flow.PEDIDO_DO_VENDEDOR_CURTO
    assert "fala do 1º segundo até por volta dos 7 segundos" in flow.PEDIDO_DO_VENDEDOR_FALANDO


def test_diccao_clara_no_prompt_com_fala_quando_a_ia_esquece():
    pedido = "She holds the exact tumbler and says the hook."
    assert flow.com_a_diccao(pedido) == f"{pedido} {flow.DICCAO_CLARA}"
    assert flow.com_a_diccao(flow.com_a_diccao(pedido)) == flow.com_a_diccao(pedido)
    ja_pede = "She talks with clear Brazilian Portuguese diction."
    assert flow.com_a_diccao(ja_pede) == ja_pede and flow.com_a_diccao("") == ""
    comprido = flow.com_a_diccao("word " * 300)
    assert len(comprido) <= flow.LETRAS_DO_PROMPT and comprido.endswith(flow.DICCAO_CLARA)
    # Só no vídeo com fala: o unboxing (sem fala) fica como a IA escreveu, e o de 8 s com fala ganha a dicção.
    unboxing = json.dumps({"serve": True, "muda_na_ia": False, "motivo": "", "prompt": "Hands open the box.",
                           "continuacao": "The hands show it.", "fala": "", "cena": "c"})
    lida = flow.ler_resposta(unboxing, longo=True, unboxing=True)
    assert lida["prompt"] == "Hands open the box." and lida["continuacao"] == "The hands show it."
    curto = json.dumps({"serve": True, "muda_na_ia": False, "motivo": "", "prompt": "She talks the whole time.",
                        "fala": "Olha isso! Garanta o seu!", "cena": "c"})
    assert flow.ler_resposta(curto, curto=True)["prompt"] == f"She talks the whole time. {flow.DICCAO_CLARA}"


def test_conferir_a_fala_acha_a_embolada_e_a_cortada_da_1a_amostra(monkeypatch):
    monkeypatch.setattr(flow.videos, "palavras_faladas", lambda caminho: FALA_DA_1A_AMOSTRA)
    monkeypatch.setattr(flow.videos, "duracao", lambda caminho, timeout=30: 16.04)
    pedida = ("Cansado de comida grudando na panela? Olha só essa panela! Limpeza super fácil e nada gruda. "
              "Aproveite e garanta o seu na Shopee!")
    conferida = flow.conferir_a_fala("amostra.mp4", pedida)
    assert conferida["situacao"] == "embolada e cortada" and conferida["ouvidas"] == 22
    # "já" e "e" são curtas demais para contar como estranhas; "essa" está na fala pedida.
    assert conferida["estranhas"] == ["vou", "feitecer", "sela"] and conferida["aos"] == 6
    assert conferida["faltou"] == ["na", "shopee"]
    linha = flow.texto_da_fala(conferida)
    assert linha.startswith("⚠️ Fala no vídeo: embolada aos 6 s")
    assert '"feitecer", "sela"' in linha and 'cortada no fim (faltou "na shopee")' in linha
    # A fala que termina antes do fim do vídeo, sem o fim da pedida, não é cortada: ela só não disse.
    monkeypatch.setattr(flow.videos, "duracao", lambda caminho, timeout=30: 18.0)
    assert flow.conferir_a_fala("amostra.mp4", pedida)["situacao"] == "embolada"


def test_conferir_a_fala_igual_quase_igual_e_sem_ouvir(monkeypatch):
    pedida = "Comida grudando na panela? Acabou! Nada gruda e limpa fácil. Garanta a sua pra hoje!"
    ouvidas = [(0.5 * i, 0.5 * i + 0.4, palavra) for i, palavra in enumerate(
        "Gente, comida grudando na panela? Acabou! Nada gruda e limpa fácil. Garanta a sua para hoje!".split())]
    monkeypatch.setattr(flow.videos, "palavras_faladas", lambda caminho: ouvidas)
    monkeypatch.setattr(flow.videos, "duracao", lambda caminho, timeout=30: 16.0)
    conferida = flow.conferir_a_fala("amostra.mp4", pedida)
    # "para" no lugar de "pra" conta como a mesma; uma palavra a mais ("gente") não faz a fala embolada.
    assert conferida["situacao"] == "igual" and conferida["estranhas"] == ["gente"] and conferida["faltou"] == []
    assert flow.texto_da_fala(conferida) == ('👂 Fala no vídeo: igual à pedida (16 palavras ouvidas; '
                                             'fora dela só "gente")')
    monkeypatch.setattr(flow.videos, "palavras_faladas", lambda caminho: [])
    assert flow.texto_da_fala(flow.conferir_a_fala("amostra.mp4", pedida)) == "⚠️ Fala no vídeo: nenhuma palavra ouvida"
    monkeypatch.setattr(flow.videos, "palavras_faladas", lambda caminho: None)
    assert flow.conferir_a_fala("amostra.mp4", pedida)["situacao"] is None
    assert flow.texto_da_fala({"situacao": None}) == "👂 Fala no vídeo: não deu para ouvir"
    # Sem a fala pedida, nada é ouvido.
    monkeypatch.setattr(flow.videos, "palavras_faladas", lambda caminho: pytest.fail("sem fala pedida"))
    assert flow.conferir_a_fala("amostra.mp4", "")["situacao"] is None


def test_amostra_de_16_s_de_novo_com_o_mesmo_produto_e_a_fala_conferida(celular, monkeypatch, capsys):
    # Escolha do Rafael (17/11, P248 1): outra amostra de 16 s com o mesmo produto da anterior, para comparar as duas,
    # com o pedido novo da IA; o servidor confere a fala do vídeo pronto e põe o resultado na legenda.
    pedidos = _escolha_longa(monkeypatch)
    _duracoes(monkeypatch, celular, estendida=16)
    assert flow.main(["amostra", "--longa"]) == 0
    assert "Fala no vídeo: não deu para ouvir" in celular.mandados[-1][1]
    anterior = flow.amostra_guardada()
    pedidos_da_ia = []
    resposta = ('{"serve": true, "muda_na_ia": false, "motivo": "", "prompt": "She holds the same tumbler, still.", '
                '"continuacao": "Same shot, she points at the lid.", "fala": "Gelo o dia todo? Olha! Tampa firme. '
                'Garanta o seu!", "cena": "A moça no mesmo balcão."}')

    async def gerar(texto, imagens=None):
        pedidos_da_ia.append((texto, imagens))
        return resposta

    monkeypatch.setattr(flow.api_gemini, "gerar_texto_gemini", gerar)
    ouvidas = [(0.6 * i, 0.6 * i + 0.5, palavra) for i, palavra in enumerate(
        "Gelo o dia todo? Olha! Tampa firme. Garanta o seu!".split())]
    monkeypatch.setattr(flow.videos, "palavras_faladas", lambda caminho: ouvidas)
    # O celular de mentira da vez anterior ficou com o pedido na tela: esta vez começa num limpo.
    novo = Flow()
    monkeypatch.setattr(flow.ps, "conectar", lambda celular=False: novo)
    assert flow.main(["amostra", "--longa", "--mesmo"]) == 0
    # A escolha da lista não roda de novo: a IA escreve o pedido novo para o mesmo anúncio, com as regras de agora.
    assert len(pedidos) == 1 and len(pedidos_da_ia) == 1
    assert "Copo Térmico Inox" in pedidos_da_ia[0][0] and "câmera parada" in pedidos_da_ia[0][0]
    atual = flow.amostra_guardada()
    assert atual["item"] == anterior["item"] and atual["link"] == anterior["link"] and atual["numero"] == 2
    assert atual["mesmo_de"] == 1 and atual["continuacao"] == flow.com_a_diccao("Same shot, she points at the lid.")
    assert atual["estado"] == "enviado" and atual["fala_conferida"] == "igual"
    assert novo.texto_estendido == flow.com_a_diccao("Same shot, she points at the lid.")
    assert novo.geracoes == novo.extensoes == 1
    legenda = celular.mandados[-1][1]
    for trecho in ("Amostra nº 2 do vídeo de IA de 16 s", "com o mesmo produto da nº 1 e as mudanças contra as "
                   "alucinações (P248 1)", "Gelo o dia todo? Olha! Tampa firme. Garanta o seu!",
                   "👂 Fala no vídeo: igual à pedida (10 palavras ouvidas)"):
        assert trecho in legenda, trecho
    # O produto não entra duas vezes nas amostras feitas, e a próxima amostra comum continua a conta.
    assert flow.amostras_feitas() == [anterior["item"]]
    saida = capsys.readouterr().out
    assert "Amostra nº 2: o mesmo produto da amostra nº 1" in saida and "fala conferida: igual à pedida" in saida
    for privado in ("Copo", "tumbler", "Gelo", "shopee.com.br", "6,50"):
        assert privado not in saida, privado


def test_amostra_com_o_mesmo_produto_sem_a_anterior_nao_toca_no_celular(celular, monkeypatch, capsys):
    monkeypatch.setattr(flow.api_gemini, "gerar_texto_gemini", lambda *a, **k: pytest.fail("sem a anterior"))
    assert flow.main(["amostra", "--longa", "--mesmo"]) == 1
    assert "sem a amostra anterior ou sem o pedido novo da IA" in capsys.readouterr().out
    assert celular.toques == [] and celular.geracoes == 0 and celular.mandados == []


# --- O vídeo de IA de 16 s vira o padrão da produção (P247 1) ---

FALA_PEDIDA = "Gelo que dura o dia todo? Olha esse copo! Garanta a sua!"


def _escolhido_longo():
    """O pedido de 16 s que a escolha do robô dá desde a P247 1: com a continuação do Estender e a fala."""
    return dict(_escolhido(), estilo=flow.ESTILO_DO_VENDEDOR,
                prompt="A woman holds the exact tumbler and says the hook.", continuacao=CONTINUACAO,
                fala=FALA_PEDIDA, cena="Uma moça vende o copo na cozinha.")


def _ouvir(monkeypatch, texto):
    """O reconhecimento de voz de mentira: as palavras do texto, uma a cada 0,6 s."""
    ouvidas = [(0.6 * i, 0.6 * i + 0.5, palavra) for i, palavra in enumerate(texto.split())]
    monkeypatch.setattr(flow.videos, "palavras_faladas", lambda caminho: ouvidas)
    return ouvidas


def test_producao_de_16_s_gera_estende_baixa_e_ouve_a_fala(celular, monkeypatch, capsys):
    # Escolha do Rafael (17/11, P247 1): o formato da amostra de 16 s, uma pessoa vendendo o produto do começo ao
    # fim, vira o do vídeo de IA do dia e do De IA ✨: os 8 s gerados pela foto e mais 8 s do Estender (24 + 24).
    _duracoes(monkeypatch, celular, estendida=16)
    estilos = flow.estilos_recentes()
    atual = flow.comecar_producao("2026-11-17", _escolhido_longo(), 1)
    assert atual["longa"] is True and atual["continuacao"] == CONTINUACAO and atual["fala"] == FALA_PEDIDA
    assert atual["custo"] == 24 and atual["estilo"] == flow.ESTILO_DO_VENDEDOR
    # O jeito do vídeo de 16 s fica fora da variação dos estilos das amostras de 8 s.
    assert flow.estilos_recentes() == estilos
    assert flow.producao_no_celular(celular, atual) is True
    # Um Gerar para os 8 s e um para o Estender, com a continuação escrita no painel.
    assert celular.geracoes == 1 and celular.extensoes == 1 and celular.texto_estendido == CONTINUACAO
    assert celular.toques_proibidos == [] and celular.baixadas == [1]
    atual = flow.producao()
    assert atual["estado"] == "baixado" and atual["arquivo"].endswith("producao_2026-11-17.mp4")
    assert atual["custo"] == flow.CUSTO_DA_PRODUCAO == 48 and atual["duracao"] == 16
    assert flow.itens_gerados() == ["456"] and flow.gerados_no_dia("2026-11-17") == 1
    # Nenhuma tela do Estender nos casos: todo dia, elas tirariam do servidor os casos das falhas.
    assert not any("Estender" in motivo or "esperando" in motivo for _, motivo in celular.guardados)
    ouvidas = _ouvir(monkeypatch, FALA_PEDIDA)
    assert flow.conferir_a_producao() == "pronto"
    pronto = flow.video_pronto()
    assert pronto["fala_conferida"]["situacao"] == "igual"
    legenda = flow.legenda_da_producao(pronto)
    for trecho in ("Omni 1.2 Flash, 16 s (48 créditos de IA: 24 dos 8 s gerados e 24 do Estender)",
                   "pessoa vendendo o produto", f"🗣️ Fala: {FALA_PEDIDA}", "o produto é o mesmo da foto do anúncio",
                   f"👂 Fala no vídeo: igual à pedida ({len(ouvidas)} palavras ouvidas)"):
        assert trecho in legenda, trecho
    # O vídeo vira rascunho do robô: nada vai ao privado.
    assert celular.mandados == []
    saida = capsys.readouterr().out
    assert "Gerar do Estender tocado (8 s, 24 créditos)" in saida and "vídeo de 16 s baixado" in saida
    for privado in ("Copo", "tumbler", "Gelo"):
        assert privado not in saida, privado


def test_sem_credito_para_os_16_s_nao_gera_e_nao_entra_no_projeto(celular, monkeypatch, capsys):
    # Pedido do Rafael (19/11): "qndo os créditos do flow acabar, nós vamos parar de fazer vídeo por ia". Antes do
    # Gerar, o robô lê o saldo na tela Conta (a foto da conta, no alto do início): sem os 48 das duas partes, nada.
    celular.saldo = 30
    atual = flow.comecar_producao("2026-11-19", _escolhido_longo(), 1)
    with pytest.raises(flow.SemCreditos) as erro:
        flow.producao_no_celular(celular, atual)
    assert (erro.value.saldo, erro.value.preciso) == (30, flow.CUSTO_DA_PRODUCAO)
    assert celular.contas_abertas == 1 and celular.tela == "inicio" and celular.aberto == ""
    assert celular.geracoes == 0 and celular.extensoes == 0 and celular.toques_proibidos == []
    # Nada deu errado no app: sem caso guardado. No log, só os números.
    assert celular.guardados == [] and flow.itens_gerados() == []
    saida = capsys.readouterr().out
    assert "Flow: 30 créditos na conta" in saida and "Maria" not in saida and "exemplo" not in saida
    # O saldo que paga as duas partes segue como sempre.
    celular.saldo = 48
    _duracoes(monkeypatch, celular, estendida=16)
    assert flow.producao_no_celular(celular, flow.producao()) is True and celular.geracoes == 1


def test_amostra_sem_credito_nao_gera_e_o_video_ja_gerado_segue_sem_ler_o_saldo(celular, monkeypatch, capsys):
    celular.saldo = 20
    atual = dict(_escolhido_longo(), modelo="Omni 1.2 Flash", custo=24, estado="escolhido", longa=True, numero=1)
    atual["foto"] = celular.teste["foto"]
    assert flow._amostra_no_celular(atual, sem_gerar=False, so_baixar=False) == 1
    assert "Amostra: sem créditos do Flow: 20 na conta, o vídeo pede 48; nada foi gerado" in capsys.readouterr().out
    assert celular.geracoes == 0 and celular.guardados == []
    # Com sem_gerar, o saldo só é lido e mostrado; o pedido é montado como sempre.
    assert flow._amostra_no_celular(atual, sem_gerar=True, so_baixar=False) == 0
    assert "Flow: 20 créditos na conta" in capsys.readouterr().out and celular.geracoes == 0
    # O vídeo já gerado (o crédito já foi) segue de onde parou, sem abrir a tela Conta.
    contas = celular.contas_abertas
    _duracoes(monkeypatch, celular, estendida=16)
    flow.comecar_producao("2026-11-19", _escolhido_longo(), 1)
    flow.guardar_producao(estado="gerando", gerado_em="2026-11-19 08:00:00")
    celular.gerado, celular.modelo_do_video = True, "Omni 1.2 Flash"
    flow.producao_no_celular(celular, flow.producao())
    assert celular.contas_abertas == contas


def test_leitura_do_saldo_e_da_foto_da_conta():
    def tela(*nos):
        return '<?xml version="1.0" ?><hierarchy rotation="0">' + "".join(nos) + "</hierarchy>"

    # Como na gravação do Rafael (14/11): "1050 créditos do Google Flow"; com o ponto do milhar, também.
    for texto, saldo in (("1050 créditos do Google Flow", 1050), ("1.050 créditos do Google Flow", 1050),
                         ("2 créditos do Google Flow", 2)):
        assert flow.saldo_na_tela(tela(_no((63, 520, 1017, 600), texto=texto, clicavel=False))) == saldo
    # O custo do pedido ("24 créditos de IA") não é o saldo, nem o que vem de outro app.
    assert flow.saldo_na_tela(tela(_no((0, 0, 9, 9), texto="24 créditos de IA"))) is None
    assert flow.saldo_na_tela(tela(_no((0, 0, 9, 9), texto="50 créditos do Google Flow", pacote="outro"))) is None
    # A foto da conta é a do alto do início; uma descrição parecida mais abaixo não conta.
    alto = _no((936, 163, 1034, 265), "android.widget.ImageView", "Perfil, Maria Exemplo")
    assert flow.foto_da_conta(tela(alto)) == (985, 214)
    # A da tela Conta, mais abaixo, não conta.
    assert flow.foto_da_conta(tela(_no((84, 456, 190, 554), desc="Perfil, Maria Exemplo"))) is None
    # O saldo na descrição, como no celular do robô.
    assert flow.saldo_na_tela(tela(_no((126, 760, 1038, 828), desc="1050 créditos do Google Flow"))) == 1050


def test_producao_de_16_s_continua_de_onde_parou_sem_outro_gerar(celular, monkeypatch):
    # A rodada que acabou depois do Gerar dos 8 s: a seguinte só estende; a versão estendida que não ficou pronta a
    # tempo é baixada na outra, sem outro Gerar nem outro Estender.
    _duracoes(monkeypatch, celular, estendida=16)
    flow.comecar_producao("2026-11-17", _escolhido_longo(), 1)
    flow._marcar_a_producao(estado="gerando", gerado_em="2026-11-17 08:00:00", custo=24)
    celular.gerado, celular.modelo_do_video = True, "Omni 1.2 Flash"
    celular.leituras_ao_estender = 10 ** 6
    monkeypatch.setattr(flow, "ESPERA_DA_GERACAO", 0.3)
    assert flow.producao_no_celular(celular, flow.producao()) is False
    atual = flow.producao()
    assert celular.geracoes == 0 and celular.extensoes == 1
    assert atual["estado"] == "estendendo" and atual["custo"] == 48 and atual["estendido_em"]
    assert "estendendo" in flow.ESTADOS_PENDENTES
    celular.estendendo_leituras = 0
    monkeypatch.setattr(flow, "ESPERA_DA_GERACAO", 30)
    assert flow.producao_no_celular(celular, flow.producao()) is True
    assert celular.geracoes == 0 and celular.extensoes == 1 and flow.producao()["estado"] == "baixado"
    # O Estender não é um Gerar a mais no dia (o limite do P243 conta os vídeos).
    assert flow.gerados_no_dia("2026-11-17") == 1


def test_producao_com_a_fala_embolada_vira_rascunho_com_o_aviso(celular, monkeypatch):
    # P248 1 (D): a fala embolada ou cortada não descarta o vídeo; o aviso vai no rascunho, e o Rafael decide na
    # aprovação.
    _duracoes(monkeypatch, celular, estendida=16)
    flow.comecar_producao("2026-11-17", _escolhido_longo(), 1)
    assert flow.producao_no_celular(celular, flow.producao()) is True
    _ouvir(monkeypatch, "Gelo que dura o dia todo? Vou feitecer esse sela! Garanta a sua!")
    assert flow.conferir_a_producao() == "pronto"
    pronto = flow.video_pronto()
    assert pronto["fala_conferida"]["situacao"] == "embolada"
    assert '⚠️ Fala no vídeo: embolada aos 4 s (ouvi "vou", "feitecer", "sela"' in flow.legenda_da_producao(pronto)
    # Sem marca na escolha nem na conferência (P444 1): nada fica mudo, e o rascunho não fala de marca.
    assert "marca_na_fala" not in pronto and flow.linha_da_marca(pronto) == ""


def test_trechos_da_marca_so_a_marca_fora_da_fala_pedida():
    # P444 1: a palavra ouvida que não está na fala pedida e é a marca (igual ou quase) fica muda, com a margem; o tipo
    # do produto, as palavras pedidas e as comuns de um nome de marca ("de") não.
    ouvidas = [(0.2, 0.5, "O"), (0.5, 0.8, "novo"), (0.8, 1.4, "climatizador"), (1.4, 1.9, "Zuntex,"),
               (2.0, 2.3, "seu"), (2.3, 2.6, "dia"), (2.6, 2.9, "de"), (2.9, 3.3, "frescor."), (3.4, 3.8, "Zuntecs")]
    fala = "Seu dia de frescor. Garanta o seu."
    assert flow.trechos_da_marca(ouvidas, fala, ["Zuntex"]) == [(1.35, 1.98), (3.35, 3.88)]
    # A marca com uma palavra comum: o "de" não fica mudo; a margem do fim não passa da duração.
    assert flow.trechos_da_marca(ouvidas, fala, ["Casa de Zuntex"], duracao=3.8) == [(1.35, 1.98), (3.35, 3.8)]
    # A marca que está na fala pedida não é tocada; sem marca ou sem palavras, nada.
    assert flow.trechos_da_marca(ouvidas, "O novo Zuntex e o Zuntecs.", ["Zuntex"]) == []
    assert flow.trechos_da_marca(ouvidas, fala, []) == [] and flow.trechos_da_marca([], fala, ["Zuntex"]) == []
    # Dois trechos que se encostam viram um só.
    juntas = [(1.0, 1.3, "Zun"), (1.32, 1.6, "Tex")]
    assert flow.trechos_da_marca(juntas, fala, ["Zun Tex"]) == [(0.95, 1.68)]


def test_producao_com_a_marca_falada_deixa_so_a_marca_muda(celular, monkeypatch):
    # Escolha do Rafael (21/12, P444 1): o locutor falou a marca escrita no produto (o climatizador de 19/12). Só a
    # marca fica muda, e o vídeo segue para o rascunho, conferido e cortado já sem ela.
    _duracoes(monkeypatch, celular, estendida=16)
    flow.comecar_producao("2026-11-17", dict(_escolhido_longo(), marca="Zuntex"), 1)
    assert flow.producao()["marca"] == "Zuntex"
    assert flow.producao_no_celular(celular, flow.producao()) is True
    original = flow.producao()["arquivo"]
    _ouvir(monkeypatch, "Gelo que dura o dia todo? Olha esse copo Zuntex! Garanta a sua!")
    calados = []

    def sem_som(caminho, trechos, destino, espera=120):
        calados.append((caminho, trechos))
        with open(destino, "wb") as arquivo:
            arquivo.write(b"\0" * 4096)
        return ""

    monkeypatch.setattr(flow.videos, "sem_som_nos_trechos", sem_som)
    assert flow.conferir_a_producao() == "pronto"
    pronto = flow.video_pronto()
    assert calados == [(original, [(5.35, 5.98)])]
    assert pronto["arquivo"].endswith("_sem_marca.mp4") and pronto["arquivo_com_a_marca"] == original
    assert pronto["marca_na_fala"] == {"situacao": "muda", "trechos": 1, "segundos": 0.63}
    # A fala é conferida sem a marca: igual à pedida.
    assert pronto["fala_conferida"]["situacao"] == "igual"
    assert "🔇 A marca que o locutor falou ficou muda (1 trecho(s), 0,6 s)" in flow.legenda_da_producao(pronto)


def test_producao_com_a_marca_que_a_ia_ouviu_sem_o_trecho_segue_com_o_aviso(celular, monkeypatch):
    # P444 1: a conferência da IA ouviu uma marca, e as palavras ouvidas pelo servidor não a trazem: o vídeo segue com o
    # aviso no rascunho, para o Rafael decidir na aprovação. Sem marca nenhuma, nada muda.
    _duracoes(monkeypatch, celular, estendida=16)

    async def conferir(caminho, prompt, imagens=None):
        assert '"marca_falada"' in prompt
        return '{"mesmo_produto": true, "outro_produto": false, "marca_falada": "Zuntex", "defeitos": ""}'

    monkeypatch.setattr(flow.api_gemini, "analisar_video_gemini", conferir)
    flow.comecar_producao("2026-11-17", _escolhido_longo(), 1)
    assert flow.producao_no_celular(celular, flow.producao()) is True
    _ouvir(monkeypatch, FALA_PEDIDA)
    monkeypatch.setattr(flow.videos, "sem_som_nos_trechos", lambda *a, **k: pytest.fail("nada a deixar mudo"))
    assert flow.conferir_a_producao() == "pronto"
    pronto = flow.video_pronto()
    assert pronto["marca_na_fala"] == {"situacao": "sem o trecho"} and "arquivo_com_a_marca" not in pronto
    assert "⚠️ A IA ouviu uma marca na fala" in flow.legenda_da_producao(pronto)


def test_producao_de_8_s_de_antes_da_p247_continua_pelo_caminho_de_8_s(celular):
    # O andamento de 8 s que estava gerando na hora do deploy é baixado como era, sem Estender.
    flow.comecar_producao("2026-11-16", _escolhido(), 1)
    flow.guardar_producao(estado="gerando", gerado_em="2026-11-16 08:00:00")
    assert "longa" not in flow.producao()
    celular.gerado, celular.modelo_do_video = True, "Omni 1.2 Flash"
    assert flow.producao_no_celular(celular, flow.producao()) is True
    assert celular.geracoes == 0 and celular.extensoes == 0 and flow.producao()["estado"] == "baixado"
    # Sem a fala pedida, o servidor não ouve nada: o de 8 s fica como sempre foi.
    assert flow.conferir_a_producao() == "pronto" and "fala_conferida" not in flow.producao()
    assert "Omni 1.2 Flash (24 créditos de IA)" in flow.legenda_da_producao(flow.producao())


# --- A fala do começo ao fim e o corte do parado (P255 1) ---

# As palavras do vídeo de IA do hidratante (19/11), nos segundos do vídeo de 16 s: 5,4 s calada no meio e 3,3 s no fim.
FALA_DO_HIDRATANTE = [(0.37, 0.9, "Sua"), (0.9, 1.45, "pele"), (1.45, 2.27, "descasca"), (2.27, 2.45, "e"),
                      (2.45, 2.87, "pinica"), (2.87, 3.29, "muito?"), (8.67, 9.51, "Hidratação"),
                      (9.51, 10.03, "profunda"), (10.03, 10.27, "sem"), (10.27, 10.59, "grudar"),
                      (10.59, 10.99, "nada."),
                      (11.45, 12.09, "Aproveite"), (12.09, 12.23, "e"), (12.23, 12.45, "compre"), (12.45, 12.69, "já.")]


def test_pedido_de_16_s_com_a_fala_inteira_fala_o_tempo_todo_e_a_amostra_de_antes_continua_igual(monkeypatch):
    # Escolha do Rafael (19/11, P255 1): no vídeo de IA do hidratante, a moça falou 6,5 s dos 16 e ficou calada e
    # parada no resto, porque o pedido mandava terminar a fala antes dos 6 s e depois ficar calada. A amostra pede a
    # fala do começo ao fim de cada parte (desde a P262, o vídeo de IA do dia também); a amostra de 16 s de antes
    # (P246 1) continua com o pedido dela.
    falando = flow.PEDIDO_DO_VENDEDOR_FALANDO.format(nome="Loção Hidratante", evitar="", proibidos="")
    for trecho in (f"2 frases curtas com até {flow.PALAVRAS_DA_FALA_INTEIRA} palavras",
                   "do 1º segundo até por volta dos 7 segundos", "sem ficar calada no meio",
                   "fala sem parar até perto do fim", "só segura o produto, vira devagar e aponta", "câmera parada",
                   "sem número, sigla, palavra estrangeira", "Loção Hidratante"):
        assert trecho in falando, trecho
    assert flow.PALAVRAS_DA_FALA_INTEIRA == 14
    assert "depois, calada" not in falando and "terminando antes dos 6 segundos" not in falando
    do_dia = flow.PEDIDO_DO_VENDEDOR.format(nome="Loção Hidratante", evitar="", proibidos="")
    assert "depois, calada" in do_dia and "terminando antes dos 6 segundos" in do_dia
    pedidos = []

    async def gerar(texto, imagens=None):
        pedidos.append(texto)
        return ('{"serve": true, "muda_na_ia": false, "motivo": "", "prompt": "She talks the whole time.", '
                '"continuacao": "Same shot, she keeps talking.", "fala": "Pele seca? Nunca mais!", "cena": "c"}')

    monkeypatch.setattr(flow.api_gemini, "gerar_texto_gemini", gerar)
    link = "https://s.shopee.com.br/abc"
    assert flow.pedido_para_o_anuncio(link, "Loção Hidratante", _jpeg(), longo=True, fala_inteira=True)[1] is True
    assert flow.pedido_para_o_anuncio(link, "Loção Hidratante", _jpeg(), longo=True)[1] is True
    assert "sem ficar calada no meio" in pedidos[0] and "depois, calada" in pedidos[1]


def test_corte_do_parado_tira_o_silencio_do_hidratante():
    assert flow.tempo_com_fala(FALA_DO_HIDRATANTE, 16.0) == 6.9
    # Fica do começo até 0,3 s depois da 1ª fala e de 0,3 s antes da 2ª até 0,6 s depois dela; o resto sai.
    assert flow.trechos_sem_o_parado(FALA_DO_HIDRATANTE, 16.0) == [(0.0, 3.59), (8.37, 13.29)]
    # Sem silêncio de mais de 1 s, nada é cortado; sem fala, também não.
    continua = [(0.5 * i + 0.2, 0.5 * i + 0.6, "palavra") for i in range(31)]
    assert flow.trechos_sem_o_parado(continua, 16.0) == []
    assert flow.trechos_sem_o_parado([], 16.0) == [] and flow.trechos_sem_o_parado(None, 16.0) == []
    # O silêncio comprido do começo também sai, com a folga antes da 1ª palavra.
    assert flow.trechos_sem_o_parado([(2.5, 3.0, "Olha"), (3.1, 15.8, "isso")], 16.0) == [(2.2, 16.0)]


def test_cortar_o_parado_monta_um_trecho_sim_um_nao_com_o_zoom(monkeypatch, tmp_path):
    montagens = []
    resposta = {"motivo": ""}

    def com_cortes_e_ritmo(video, trechos, destino, letreiros=(), espera=300):
        montagens.append((video, trechos, destino))
        if not resposta["motivo"]:
            with open(destino, "wb") as arquivo:
                arquivo.write(b"\0")
        return resposta["motivo"]

    monkeypatch.setattr(flow.videos, "com_cortes_e_ritmo", com_cortes_e_ritmo)
    monkeypatch.setattr(flow.videos, "duracao", lambda caminho, timeout=30: 16.0)
    original = str(tmp_path / "amostra.mp4")
    cortado = str(tmp_path / "amostra_sem_o_parado.mp4")
    corte = flow.cortar_o_parado(original, FALA_DO_HIDRATANTE)
    assert montagens == [(original, [(0.0, 3.59, 1.0, 1.0), (8.37, 13.29, 1.0, flow.ZOOM_DO_CORTE)], cortado)]
    assert corte == {"arquivo": cortado, "antes": 16.0, "depois": 8.5, "cortes": 2, "motivo": ""}
    assert flow.texto_do_corte(corte, 6.9) == [
        "⏱️ Com fala: 6,9 s dos 16,0 s do vídeo",
        "✂️ Parado cortado: de 16,0 s para 8,5 s (2 pedaço(s) parado(s) tirado(s), com um zoom leve depois de cada "
        "corte); o vídeo sem o corte vem logo abaixo, para comparar"]
    # Sem ouvir a fala, sem o que cortar ou com o ffmpeg falhando, o vídeo fica como veio, com o porquê.
    assert flow.cortar_o_parado(original, None)["motivo"] == "não deu para ouvir a fala"
    assert flow.cortar_o_parado(original, [(0.2, 15.8, "tudo")])["motivo"] == "nada parado para cortar"
    resposta["motivo"] = "o ffmpeg falhou (código 1)"
    falhou = flow.cortar_o_parado(original, FALA_DO_HIDRATANTE)
    assert falhou["arquivo"] is None and falhou["motivo"] == "o ffmpeg falhou (código 1)"
    assert flow.texto_do_corte(falhou, None) == ["✂️ Corte do parado: o ffmpeg falhou (código 1)"]


def _corte_falso(monkeypatch):
    """O corte do parado sem o ffmpeg: grava o cortado e anota os trechos."""
    montagens = []

    def com_cortes_e_ritmo(video, trechos, destino, letreiros=(), espera=300):
        montagens.append(trechos)
        with open(destino, "wb") as arquivo:
            arquivo.write(b"\0" * 2048)
        return ""

    monkeypatch.setattr(flow.videos, "com_cortes_e_ritmo", com_cortes_e_ritmo)
    return montagens


def test_amostra_com_a_fala_inteira_manda_o_cortado_e_depois_o_original(celular, monkeypatch, capsys):
    # Escolha do Rafael (19/11, P255 1): a amostra de 16 s com a fala do começo ao fim vai só ao privado dele, primeiro
    # o vídeo sem o parado e logo depois o original, para comparar; o robô só muda com o OK dele.
    pedidos = _escolha_longa(monkeypatch)
    _duracoes(monkeypatch, celular, estendida=16)
    monkeypatch.setattr(flow.videos, "palavras_faladas", lambda caminho: FALA_DO_HIDRATANTE)
    montagens = _corte_falso(monkeypatch)
    assert flow.main(["amostra", "--longa", "--fala-inteira"]) == 0
    assert pedidos == [([], True, True, "fala inteira")] and len(montagens) == 1
    (cortado, legenda), (original, comparar) = celular.mandados
    assert cortado.endswith("amostra_sem_o_parado.mp4") and original.endswith("amostra.mp4")
    for trecho in ("Amostra nº 1 do vídeo de IA de 16 s com a fala do começo ao fim e o corte do parado (P255 1)",
                   "⏱️ Com fala: 6,9 s dos 16,0 s do vídeo",
                   "✂️ Parado cortado: de 16,0 s para 8,5 s (2 pedaço(s) parado(s) tirado(s)",
                   # Desde a P262, o vídeo de IA do dia de 16 s já fala do começo ao fim e tem o silêncio cortado.
                   "o vídeo de IA de 16 s do dia já fala do começo ao fim e tem o silêncio cortado (P262)"):
        assert trecho in legenda, trecho
    assert "O vídeo de IA do dia sai normalmente" not in legenda
    assert comparar == "🎬 A amostra nº 1 sem o corte do parado (16,0 s), para comparar com a de cima"
    atual = flow.amostra_guardada()
    assert atual["fala_inteira"] and atual["estado"] == "enviado" and atual["com_fala"] == 6.9
    assert atual["corte"] == {"antes": 16.0, "depois": 8.5, "cortes": 2}
    assert len(celular.fotos) == 1
    saida = capsys.readouterr().out
    for trecho in ("com a fala do começo ao fim (P255 1)", "tempo com fala: 6.9 s de 16.0 s",
                   "parado cortado: de 16.0 s para 8.5 s (2 pedaço(s) tirado(s))",
                   "o vídeo sem o corte também foi ao privado"):
        assert trecho in saida, trecho
    for privado in ("Copo", "tumbler", "Gelo", "Hidrata", "shopee.com.br", "6,50"):
        assert privado not in saida, privado


def test_amostra_com_a_fala_inteira_sem_parado_vai_so_o_original(celular, monkeypatch, capsys):
    # A IA de vídeo falou o tempo todo: não há o que cortar, e vai só o vídeo como veio, dizendo isso.
    _escolha_longa(monkeypatch)
    _duracoes(monkeypatch, celular, estendida=16)
    continua = [(0.5 * i + 0.2, 0.5 * i + 0.6, "palavra") for i in range(31)]
    monkeypatch.setattr(flow.videos, "palavras_faladas", lambda caminho: continua)
    montagens = _corte_falso(monkeypatch)
    assert flow.main(["amostra", "--longa", "--fala-inteira"]) == 0
    (caminho, legenda), = celular.mandados
    assert caminho.endswith("amostra.mp4") and montagens == []
    assert "✂️ Corte do parado: nada parado para cortar" in legenda and "⏱️ Com fala: 15,4 s dos 16,0 s" in legenda
    assert "corte do parado: nada parado para cortar" in capsys.readouterr().out


# --- O formato mãos e voz, só na amostra até o OK do Rafael (P261 1) ---

def test_pedido_das_maos_e_voz_tem_so_as_maos_a_voz_e_nenhuma_loja_lotada(monkeypatch):
    # Escolha do Rafael (20/11, P261 1): o formato do vídeo que ele mandou, "foco mais no produto em si": só as mãos,
    # a câmera sempre no produto, o uso mais simples com o resultado à vista e uma voz contando do começo ao fim. A
    # cena da loja lotada do vídeo dele fica de fora (inventada, com placa de preço).
    maos = flow.PEDIDO_DAS_MAOS_E_VOZ.format(nome="Umidificador com Essências", evitar="", proibidos="")
    for trecho in ("só as mãos aparecem, sem rosto", "voice-over narration", "no one speaks on camera",
                   f"2 frases curtas com até {flow.PALAVRAS_DA_FALA_INTEIRA} palavras ao todo",
                   "do 1º segundo até por volta dos 7 segundos", "um uso só, o mais simples do produto",
                   "o resultado aparece logo", "clica no carrinho laranja",
                   "sem dizer que todo mundo está comprando ou que vai acabar", "sem preço",
                   "Umidificador com Essências", '{"serve": true ou false'):
        assert trecho in maos, trecho
    pedidos = []

    async def gerar(texto, imagens=None):
        pedidos.append(texto)
        return ('{"serve": true, "muda_na_ia": false, "motivo": "", "prompt": "Hands show the humidifier.", '
                '"continuacao": "Same table, the hands turn it on.", '
                '"fala": "Gente, olha esse umidificador! Clica no carrinho laranja!", "cena": "c"}')

    monkeypatch.setattr(flow.api_gemini, "gerar_texto_gemini", gerar)
    link = "https://s.shopee.com.br/abc"
    escolhido, serve = flow.pedido_para_o_anuncio(link, "Umidificador", _jpeg(), longo=True, com_unboxing=True,
                                                  maos_e_voz=True)
    # Um pedido só (sem a escolha do formato), o das mãos e voz, e a fala da voz fica para a conferência.
    assert serve is True and len(pedidos) == 1 and "voice-over narration" in pedidos[0]
    assert escolhido["estilo"] == escolhido["formato"] == flow.ESTILO_DAS_MAOS_E_VOZ
    assert escolhido["fala"] == "Gente, olha esse umidificador! Clica no carrinho laranja!"
    assert escolhido["continuacao"] == flow.com_a_diccao("Same table, the hands turn it on.")
    # Sem o pedido do formato, o de 16 s continua o do vendedor.
    flow.pedido_para_o_anuncio(link, "Umidificador", _jpeg(), longo=True)
    assert "voice-over narration" not in pedidos[-1] and "vende o produto" in pedidos[-1]


def test_amostra_maos_e_voz_vai_so_ao_privado_com_o_tempo_com_fala(celular, monkeypatch, capsys):
    # P261 1: a amostra do formato mãos e voz vai só ao privado do Rafael, sem o corte do parado, com o tempo em que a
    # voz fala; o vídeo de IA do dia só ganha o formato com o OK dele.
    pedidos = _escolha_longa(monkeypatch)
    _duracoes(monkeypatch, celular, estendida=16)
    monkeypatch.setattr(flow.videos, "palavras_faladas", lambda caminho: FALA_DO_HIDRATANTE)
    montagens = _corte_falso(monkeypatch)
    assert flow.main(["amostra", "--longa", "--maos-e-voz"]) == 0
    assert pedidos == [([], True, True, "mãos e voz")] and montagens == []
    assert celular.geracoes == 1 and celular.extensoes == 1
    (caminho, legenda), = celular.mandados
    assert caminho.endswith("amostra.mp4")
    for trecho in ("Amostra nº 1 do vídeo de IA de 16 s no formato mãos e voz (P261 1",
                   "⏱️ Com fala: 6,9 s dos 16,0 s do vídeo",
                   # Desde a P262, o formato já está entre os do vídeo de IA do dia.
                   "o formato mãos e voz já sai no vídeo de IA do dia e no De IA ✨"):
        assert trecho in legenda, trecho
    for fora in ("O vídeo de IA do dia sai normalmente", "Corte do parado", "Parado cortado"):
        assert fora not in legenda, fora
    atual = flow.amostra_guardada()
    assert atual["formato"] == flow.ESTILO_DAS_MAOS_E_VOZ and atual["estado"] == "enviado"
    assert atual["com_fala"] == 6.9 and "corte" not in atual and not atual.get("fala_inteira")
    # Não vira rascunho nem muda o vídeo de IA do dia.
    assert flow.producao() == {} and flow.itens_gerados() == []
    saida = capsys.readouterr().out
    for trecho in ("no formato mãos e voz (P261 1)", "tempo com fala: 6.9 s de 16.0 s"):
        assert trecho in saida, trecho
    for privado in ("Copo", "Gelo", "Hidrata", "shopee.com.br", "6,50"):
        assert privado not in saida, privado


def test_amostra_maos_e_voz_so_com_a_de_16_s_e_sem_a_fala_inteira(celular, monkeypatch):
    # O formato tem a voz dele e é de 16 s: sem o --longa ou junto da fala inteira (P255 1), nada é tocado.
    pedidos = _escolha_longa(monkeypatch)
    assert flow.main(["amostra", "--maos-e-voz"]) == 2
    assert flow.main(["amostra", "--longa", "--fala-inteira", "--maos-e-voz"]) == 2
    assert pedidos == [] and celular.geracoes == 0 and celular.mandados == []


# --- A amostra da propaganda de TV de 8 s (P268 1) ---

FALA_DO_LOCUTOR = "Seu quarto merece outra luz. Na medida certa, onde você quiser. Garanta a sua."
# As palavras que o servidor ouve no vídeo de 8 s, em segundos: o locutor do 1º segundo até perto do fim.
FALA_DO_LOCUTOR_OUVIDA = [(0.4, 0.8, "Seu"), (0.8, 1.3, "quarto"), (1.3, 1.8, "merece"), (1.8, 2.2, "outra"),
                          (2.2, 2.7, "luz."), (3.0, 3.3, "Na"), (3.3, 3.8, "medida"), (3.8, 4.3, "certa,"),
                          (4.3, 4.6, "onde"), (4.6, 4.9, "você"), (4.9, 5.4, "quiser."), (5.7, 6.3, "Garanta"),
                          (6.3, 6.4, "a"), (6.4, 6.9, "sua.")]


def test_pedido_da_propaganda_de_tv_tem_os_planos_de_comercial_e_o_locutor_sem_ninguem_falando(monkeypatch):
    # Escolha do Rafael (21/11, P268 1): o vídeo de IA com cara de propaganda de TV, de 8 s, "não com cara de IA, de
    # Shopee": o produto em planos de comercial, com luz de estúdio, e um locutor em off; ninguém fala para a câmera.
    # Desde a P278 1 (22/11), o locutor fala até 10 palavras, com calma, até por volta dos 6 s, como na amostra nº 11.
    tv = flow.PEDIDO_DA_PROPAGANDA.format(nome="Luminária de Mesa", evitar="", proibidos="")
    for trecho in ("cara de propaganda de TV de verdade", "2 ou 3 planos de cinema", "locutor profissional",
                   "fala em off", "ninguém fala na tela", "premium TV commercial", "no one speaks on camera",
                   "no text, no logo", f"2 frases curtas com até {flow.PALAVRAS_DO_LOCUTOR_CURTO} palavras ao todo",
                   "do 1º segundo até por volta dos 6 segundos", "a fala tem de caber inteira nos 8 segundos",
                   "o plano final do produto fica só com a trilha", "the voice-over ends before the final hero shot",
                   "o produto sozinho no centro do quadro",
                   "idêntico ao da foto em todos os planos", "palavras curtas, comuns e fáceis de falar",
                   "sem preço", "Luminária de Mesa", '{"serve": true ou false',
                   "Todo plano mostra o produto da foto, e o plano final é ele mesmo",
                   "nenhum plano só de cenário, de comida, de bebida ou de outro objeto"):
        assert trecho in tv, trecho
    assert f"até {flow.PALAVRAS_DA_FALA_INTEIRA} palavras" not in tv and "até perto do fim" not in tv
    pedidos, respostas = [], []

    async def gerar(texto, imagens=None):
        pedidos.append(texto)
        return respostas.pop(0)

    monkeypatch.setattr(flow.api_gemini, "gerar_texto_gemini", gerar)
    link = "https://s.shopee.com.br/abc"
    respostas[:] = ['{"serve": true, "muda_na_ia": false, "motivo": "", '
                    '"prompt": "Premium TV commercial of the lamp.", '
                    f'"fala": "{FALA_DO_LOCUTOR}", "cena": "A luminária acende num quarto escuro."}}']
    escolhido, serve = flow.pedido_para_o_anuncio(link, "Luminária", _jpeg(), propaganda=True)
    # Um pedido só (sem a escolha do formato), o da propaganda, de 8 s: a fala do locutor e nenhuma continuação.
    assert serve is True and len(pedidos) == 1 and "premium TV commercial" in pedidos[0]
    assert escolhido["estilo"] == escolhido["formato"] == flow.ESTILO_DA_PROPAGANDA
    assert escolhido["fala"] == FALA_DO_LOCUTOR and "continuacao" not in escolhido
    assert escolhido["prompt"] == flow.prompt_da_propaganda("Premium TV commercial of the lamp.")
    assert flow.PLANOS_DO_PRODUTO in escolhido["prompt"] and flow.BOCA_FECHADA not in escolhido["prompt"]
    # Sem a fala do locutor, a resposta não vale.
    respostas[:] = ['{"serve": true, "muda_na_ia": false, "motivo": "", "prompt": "Lamp.", "fala": "", "cena": "c"}']
    assert flow.pedido_para_o_anuncio(link, "Luminária", _jpeg(), propaganda=True) == (None, None)
    # Sem a propaganda, a amostra de 8 s continua com o pedido de antes, num dos estilos que variam.
    respostas[:] = ['{"serve": true, "muda_na_ia": false, "motivo": "", "estilo": "fala", "prompt": "A woman.", '
                    '"cena": "c"}']
    escolhido, _serve = flow.pedido_para_o_anuncio(link, "Luminária", _jpeg())
    assert "premium TV commercial" not in pedidos[-1] and escolhido["estilo"] == "fala"


def _escolha_da_propaganda(monkeypatch):
    """A escolha do robô de mentira para a amostra da propaganda de TV: o pedido de 8 s com a fala do locutor."""
    import robo_shopee_video as robo
    pedidos = []

    def escolher(agora=None, fora=(), amostra=False, longo=False, fala_inteira=False, maos_e_voz=False,
                 propaganda=False):
        pedidos.append((list(fora), amostra, longo, propaganda))
        item = str(455 + len(pedidos))
        return ({"id": "ia:2026-11-21", "link": f"https://s.shopee.com.br/curto{item}", "nome": "Luminária de Mesa",
                 "foto": _jpeg(), "estilo": flow.ESTILO_DA_PROPAGANDA, "formato": flow.ESTILO_DA_PROPAGANDA,
                 "prompt": "Premium TV commercial of the exact lamp.", "fala": FALA_DO_LOCUTOR,
                 "cena": "A luminária acende num quarto escuro.", "item": item, "valor": 6.5, "posicao": 1,
                 "origem": "os produtos em alta da Shopee"}, "os produtos em alta da Shopee", True)

    monkeypatch.setattr(robo, "escolher_para_o_video_de_ia", escolher)
    return pedidos


def test_amostra_da_propaganda_de_tv_vai_so_ao_privado_com_o_locutor_conferido(celular, monkeypatch, capsys):
    # P268 1: a amostra de 8 s com cara de propaganda de TV vai só ao privado do Rafael: um Gerar só, sem o Estender,
    # com a fala do locutor conferida e o tempo com fala; desde a P269 3, a propaganda é o formato do robô.
    pedidos = _escolha_da_propaganda(monkeypatch)
    _duracoes(monkeypatch, celular, estendida=8)
    monkeypatch.setattr(flow.videos, "palavras_faladas", lambda caminho: FALA_DO_LOCUTOR_OUVIDA)
    assert flow.main(["amostra", "--tv"]) == 0
    assert pedidos == [([], True, False, True)]
    assert celular.geracoes == 1 and celular.extensoes == 0 and celular.modelo == "Omni 1.2 Flash"
    assert celular.texto == "Premium TV commercial of the exact lamp."
    (caminho, legenda), = celular.mandados
    assert caminho.endswith("amostra.mp4")
    for trecho in ("Amostra nº 1 do vídeo de IA de 8 s com cara de propaganda de TV (P268 1)",
                   "Omni 1.2 Flash (24 créditos de IA)", f"🎙️ Locutor: {FALA_DO_LOCUTOR}",
                   "Fala no vídeo: igual à pedida", "⏱️ Com fala: 6,5 s dos 8,0 s do vídeo",
                   "Paga R$ 6,50 por venda", "A luminária acende num quarto escuro.",
                   "que é, desde a P269 3, o formato de todo vídeo de IA do robô"):
        assert trecho in legenda, trecho
    for fora in ("16 s", "Estender", "O vídeo de IA do dia sai normalmente"):
        assert fora not in legenda, fora
    assert len(celular.fotos) == 1 and "amostra nº 1" in celular.fotos[0][1]
    atual = flow.amostra_guardada()
    assert atual["formato"] == flow.ESTILO_DA_PROPAGANDA and atual["estado"] == "enviado" and not atual.get("longa")
    assert atual["com_fala"] == 6.5 and atual["fala_conferida"] == "igual"
    # Não vira rascunho, não muda o vídeo de IA do dia nem entra nos estilos que variam nas amostras de 8 s.
    assert flow.producao() == {} and flow.itens_gerados() == [] and flow.estilos_recentes() == []
    assert flow.amostras_feitas() == ["456"]
    saida = capsys.readouterr().out
    for trecho in ("com cara de propaganda de TV (P268 1)", "Gerar tocado (Omni 1.2 Flash, 24 créditos)",
                   "tempo com fala: 6.5 s de 8.0 s", "fala conferida: igual à pedida"):
        assert trecho in saida, trecho
    for privado in ("Luminária", "lamp", "quarto", "shopee.com.br", "6,50"):
        assert privado not in saida, privado


def test_amostra_da_propaganda_de_tv_so_sozinha_ou_sem_gerar(celular, monkeypatch, capsys):
    # A propaganda de TV tem 8 s e o locutor dela: com o --longa, o --mesmo, a fala inteira, o mãos e voz ou no teste
    # dos modelos, nada é tocado; com o --sem-gerar, o pedido fica pronto na tela, sem o Gerar.
    pedidos = _escolha_da_propaganda(monkeypatch)
    for opcoes in (["--tv", "--longa"], ["--tv", "--mesmo"], ["--tv", "--fala-inteira"],
                   ["--tv", "--longa", "--maos-e-voz"]):
        assert flow.main(["amostra"] + opcoes) == 2, opcoes
    assert flow.main(["teste", "--tv"]) == 2
    assert pedidos == [] and celular.geracoes == 0 and celular.mandados == []
    assert flow.main(["amostra", "--tv", "--sem-gerar"]) == 0
    assert pedidos == [([], True, False, True)] and celular.geracoes == 0 and celular.mandados == []
    assert celular.texto == "Premium TV commercial of the exact lamp."
    assert "Flow: sem gerar" in capsys.readouterr().out


PEDIDO_DA_PROPAGANDA_DA_VOVO = json.dumps({"prompt": "Premium TV commercial: the grandma from the first frame uses the "
                                                     "lamp without speaking.", "fala": FALA_DO_LOCUTOR,
                                           "cena": "A vovó acende a luminária na sala, sem falar."})


def test_amostra_da_propaganda_com_personagem_comeca_pela_imagem_dele_e_vai_so_ao_privado(celular, monkeypatch,
                                                                                            tmp_path):
    # Escolha do Rafael (21/11, P270 1: "vamos testar qm sabe fica legal, mas eu tenho q experimentar primeiro"): a
    # propaganda de TV de 8 s começa pela imagem de um dos personagens com o produto, no quadro de um comercial, e ele
    # usa o produto sem falar, com o locutor em off. Só no privado; na amostra, sempre com um personagem.
    _aprovadas(tmp_path, "vovo")
    escolhas = _escolha_da_propaganda(monkeypatch)
    pedidos = _ia_da_imagem(monkeypatch, [ESCOLHA_DA_VOVO, IMAGEM_CONFIRMADA, PEDIDO_DA_PROPAGANDA_DA_VOVO])
    galeria = _galeria(monkeypatch)
    _duracoes(monkeypatch, celular, estendida=8)
    monkeypatch.setattr(flow.videos, "palavras_faladas", lambda caminho: FALA_DO_LOCUTOR_OUVIDA)
    assert flow.main(["amostra", "--tv", "--personagem"]) == 0
    assert escolhas == [([], True, False, True)]
    # A escolha do personagem pede a ação e a cena de um comercial; o pedido do vídeo é o da propaganda pela imagem.
    assert flow.TRECHO_DA_PROPAGANDA_NO_PERSONAGEM in pedidos[0][0]
    assert flow.TRECHO_DO_SO_O_PRODUTO not in pedidos[0][0]
    pela_imagem = pedidos[2][0]
    for trecho in ("A pessoa da imagem é a atriz ou o ator do comercial", "mas não fala", "o personagem Vovó",
                   "the person from the first frame acts without speaking", "no one speaks on camera",
                   "Todo plano mostra o produto da foto, com a pessoa ou sozinho",
                   "A pessoa fica de boca fechada, num sorriso de lábios fechados",
                   "o rosto dela não aparece em close"):
        assert trecho in pela_imagem, trecho
    assert celular.fotos_das_imagens == [True] and celular.geracoes == 1 and celular.extensoes == 0
    assert celular.texto == flow.prompt_da_propaganda("Premium TV commercial: the grandma from the first frame uses "
                                                      "the lamp without speaking.", com_pessoa=True)
    # O vídeo sai da imagem do personagem, e não da foto do anúncio.
    assert galeria[0].endswith("amostra_referencia.jpg") and galeria[-1].endswith("amostra_imagem.jpg")
    (caminho, legenda), = celular.mandados
    for trecho in ("com cara de propaganda de TV com um dos seus personagens (P270 1)", "👤 Personagem: Vovó",
                   f"🎙️ Locutor: {FALA_DO_LOCUTOR}",
                   "No robô, desde a P278 1, a IA decide pelo produto se a propaganda mostra um personagem"):
        assert trecho in legenda, trecho
    atual = flow.amostra_guardada()
    assert (atual["personagem"], atual["imagem"]["estado"], atual["estilo"]) == (
        "vovo", "feita", flow.ESTILO_DA_PROPAGANDA)
    assert atual["estado"] == "enviado" and flow.producao() == {}


def test_amostra_da_propaganda_com_a_pessoa_sorteada_vai_so_ao_privado(celular, monkeypatch, tmp_path):
    # P433 1: a amostra da propaganda com uma pessoa nova, sorteada, como o robô faz desde então, sem as fotos
    # aprovadas dos personagens (nenhuma aqui); só no privado, e a legenda diz quem foi sorteada.
    escolhas = _escolha_da_propaganda(monkeypatch)
    escolha = '{"quem": "qualquer", "veste": false, "acao": "holding the lamp", "cena": "in a cozy living room"}'
    _ia_da_imagem(monkeypatch, [escolha, IMAGEM_CONFIRMADA, PEDIDO_DA_PROPAGANDA_DA_VOVO])
    galeria = _galeria(monkeypatch)
    _duracoes(monkeypatch, celular, estendida=8)
    monkeypatch.setattr(flow.videos, "palavras_faladas", lambda caminho: FALA_DO_LOCUTOR_OUVIDA)
    monkeypatch.setattr(flow, "sortear_a_pessoa", lambda aleatorio=None, sexo="": dict(PESSOA_DO_TESTE))
    assert flow.main(["amostra", "--tv", "--pessoa"]) == 0
    assert escolhas == [([], True, False, True)]
    assert celular.fotos_das_imagens == [True] and celular.geracoes == 1
    assert galeria[0].endswith("amostra_referencia.jpg") and galeria[-1].endswith("amostra_imagem.jpg")
    (_caminho, legenda), = celular.mandados
    for trecho in ("com cara de propaganda de TV com uma pessoa nova, sorteada (P433 1)",
                   f"👤 Pessoa sorteada: {PESSOA_DO_TESTE['descricao']}", "é a amostra da pessoa sorteada"):
        assert trecho in legenda, trecho
    atual = flow.amostra_guardada()
    assert (atual["personagem"], atual["imagem"]["estado"]) == (flow.PESSOA_SORTEADA, "feita")
    # A pessoa e o personagem fixo não vão juntos na mesma amostra.
    assert flow.main(["amostra", "--tv", "--pessoa", "--personagem"]) == 2


CENAS_DO_STORYBOARD = {"luz": "a sunny terrace by the sea, warm light", "cena": "Uma mulher usa o vestido num terraço",
                       "quadros": [f"shot number {n} of the dress" for n in range(1, 7)],
                       "planos": [f"slow push-in number {n}" for n in range(1, 7)], "fala": FALA_DO_LOCUTOR}
STORYBOARD_CERTO = '{"quadros": 6, "mesmo_produto": true, "mesma_pessoa": true, "diferencas": "", "defeitos": ""}'
QUEM_VESTE = '{"quem": "mulher", "veste": true, "acao": "wearing the dress", "cena": "on a terrace"}'


def _do_storyboard(monkeypatch, celular, respostas):
    """A amostra pelo storyboard, com o produto escolhido e as respostas da IA; devolve os pedidos a ela."""
    escolha = {"link": "https://s.shopee.com.br/curto77", "nome": "Vestido Longo", "foto": _jpeg(), "estilo": flow.ESTILO_DA_PROPAGANDA,
               "formato": flow.ESTILO_DA_PROPAGANDA, "prompt": "Premium TV commercial of the exact dress.", "fala": "x", "cena": "y",
               "item": "77", "valor": 8.45, "posicao": 2, "origem": "os das suas Ofertas Exclusivas"}
    monkeypatch.setattr(flow.storyboard_do_flow, "escolher", lambda fora=(): dict(escolha))
    monkeypatch.setattr(flow, "sortear_a_pessoa", lambda aleatorio=None, sexo="": dict(PESSOA_DO_TESTE, sexo=sexo))
    _duracoes(monkeypatch, celular, estendida=8)
    monkeypatch.setattr(flow.videos, "palavras_faladas", lambda caminho: FALA_DO_LOCUTOR_OUVIDA)
    return _ia_da_imagem(monkeypatch, respostas)


def test_amostra_pelo_storyboard_vai_so_ao_privado_com_a_imagem_das_cenas(celular, monkeypatch, capsys):
    # Pedido do Rafael (25/12/2026, 3h36): o ensaio do Reel, uma imagem só com as cenas e, dela, o vídeo, misturado ao nosso
    # roteiro. A imagem é feita no modo Imagem, sem crédito, e refeita quando a IA não a confirma.
    errado = STORYBOARD_CERTO.replace('"mesma_pessoa": true', '"mesma_pessoa": false')
    pedidos = _do_storyboard(monkeypatch, celular, [QUEM_VESTE, json.dumps(CENAS_DO_STORYBOARD), errado, STORYBOARD_CERTO])
    assert flow.main(["amostra", "--tv", "--storyboard"]) == 0
    assert celular.fotos_das_imagens == [True, True] and celular.geracoes == 1 and len(pedidos) == 4
    # O vídeo sai do storyboard, com o pedido dele.
    assert "The reference image is its storyboard, 6 panels" in celular.texto and FALA_DO_LOCUTOR in celular.texto
    (_caminho, legenda), = celular.mandados
    for trecho in ("o ensaio do Reel que você mandou, misturado ao nosso roteiro", "🎞️ Storyboard: 6 cenas numa imagem só",
                   PESSOA_DO_TESTE["descricao"], "Vestido Longo", "Nada foi postado"):
        assert trecho in legenda, trecho
    # Depois da foto do anúncio, o storyboard também vai, para ele ver as cenas.
    assert [caminho.endswith("amostra_storyboard.jpg") for caminho, _legenda in celular.fotos] == [False, True]
    atual = flow.amostra_guardada()
    assert atual["com_storyboard"] and atual["imagem"]["tentativas"] == 2 and atual["foto_do_video"].endswith("amostra_storyboard.jpg")
    saida = capsys.readouterr().out
    assert "Vestido" not in saida and "storyboard mandado" in saida


def test_sem_o_storyboard_confirmado_nenhum_video_e_gerado(celular, monkeypatch, capsys):
    errado = STORYBOARD_CERTO.replace('"mesmo_produto": true', '"mesmo_produto": false')
    _do_storyboard(monkeypatch, celular, [QUEM_VESTE, json.dumps(CENAS_DO_STORYBOARD), errado, errado])
    assert flow.main(["amostra", "--tv", "--storyboard"]) == 1
    assert celular.fotos_das_imagens == [True, True] and celular.geracoes == 0 and celular.mandados == []
    assert "sem o storyboard; nada foi gerado" in capsys.readouterr().out
    # Sem a resposta da IA sobre quem usa o produto ou sobre as cenas, nem a imagem é feita.
    for respostas in ([None], [QUEM_VESTE, None]):
        flow.guardar(amostra=None)
        _do_storyboard(monkeypatch, celular, respostas)
        assert flow.main(["amostra", "--tv", "--storyboard"]) == 1 and celular.fotos_das_imagens == [True, True]
    # Só com a propaganda de TV, e um jeito de cada vez.
    assert flow.main(["amostra", "--storyboard"]) == flow.main(["amostra", "--tv", "--storyboard", "--pessoa"]) == 2


def test_a_mulher_da_foto_do_anuncio_pode_aparecer_no_video(monkeypatch, tmp_path):
    # O Rafael (25/12/2026, 20h14), da amostra nº 17: "a mulher do vídeo saiu igual a mulher do anúncio. Isso não é problema pode deixar
    # igual sim". A conferência não recusa a imagem por isso.
    for nome in ("imagem.jpg", "foto.jpg"):
        (tmp_path / nome).write_bytes(_jpeg())
    pedidos = _ia_da_imagem(monkeypatch, [json.dumps({"mesmo_produto": True, "mesma_pessoa": True})])
    vista = flow.conferir_a_imagem(str(tmp_path / "imagem.jpg"), str(tmp_path / "foto.jpg"), None, PESSOA_DO_TESTE["descricao"], no_corpo=True)
    assert vista["pessoa"] is True and "parecida com a da foto do anúncio também vale" in str(pedidos[0])


def test_a_amostra_pelo_storyboard_repete_o_produto_da_anterior(celular, monkeypatch, tmp_path, capsys):
    # P470 1 (25/12/2026, 19h24): a amostra do jeito do Reel sai com o vestido da amostra que ele viu, para comparar; do jeito que
    # estava, o servidor escolheria outro produto.
    foto = tmp_path / "amostra_anterior.jpg"
    foto.write_bytes(_jpeg())
    anterior = {"link": "https://s.shopee.com.br/curto55", "nome": "Vestido Longo", "item": "55", "valor": 6.1, "prompt": "x y",
                "origem": "os em alta da Shopee", "estilo": flow.ESTILO_DA_PROPAGANDA, "cena": "z", "foto": str(foto),
                "formato": flow.ESTILO_DA_PROPAGANDA, "estado": "enviado", "numero": 16, "pessoa_sorteada": True}
    flow.guardar(amostra=anterior)
    _do_storyboard(monkeypatch, celular, [QUEM_VESTE, json.dumps(CENAS_DO_STORYBOARD), STORYBOARD_CERTO])
    monkeypatch.setattr(flow.storyboard_do_flow, "escolher", lambda fora=(): pytest.fail("escolheu outro produto"))
    assert flow.main(["amostra", "--tv", "--storyboard", "--mesmo"]) == 0 and celular.geracoes == 1
    atual = flow.amostra_guardada()
    assert (atual["item"], atual["link"], atual["valor"]) == ("55", anterior["link"], 6.1) and "pessoa_sorteada" not in atual
    assert (atual["numero"], atual["mesmo_de"], atual["estado"], atual["com_storyboard"]) == (17, 16, "enviado", True)
    assert "Amostra nº 17: o mesmo produto da nº 16, com o ensaio do Reel que você mandou" in celular.mandados[-1][1]
    assert "o mesmo produto da amostra nº 16" in capsys.readouterr().out
    # Sem a foto dela no servidor, nada é tocado nem gasto.
    os.remove(atual["foto"])
    assert flow.main(["amostra", "--tv", "--storyboard", "--mesmo"]) == 1 and celular.geracoes == 1
    assert "nada foi tocado" in capsys.readouterr().out and len(celular.mandados) == 1


def test_a_amostra_espera_a_folga_entre_as_aulas_do_curso(celular, monkeypatch):
    # P448 3: enquanto os cursos rodam, o Motorola é deles; com o --entre-aulas, a amostra usa a folga sem cortar nenhuma.
    folgas = []

    def entre(fazer, espera, passo):
        folgas.append((espera, passo))
        return fazer() if len(folgas) == 1 else None
    monkeypatch.setattr(flow.cursos_robo, "entre_as_aulas", entre)
    monkeypatch.setattr(flow.cursos_robo, "liberar_para_o_robo", lambda *_a, **_k: pytest.fail("a aula seria cortada"))
    _do_storyboard(monkeypatch, celular, [QUEM_VESTE, json.dumps(CENAS_DO_STORYBOARD), STORYBOARD_CERTO])
    assert flow.main(["amostra", "--tv", "--storyboard", "--entre-aulas"]) == 0 and len(celular.mandados) == 1
    assert folgas == [(flow.ps.ESPERA_ENTRE_AULAS, flow.ps.PAUSA_DA_ESPERA)]
    # A aula que não acaba a tempo: nada é gerado.
    _do_storyboard(monkeypatch, celular, [])
    assert flow.main(["amostra", "--tv", "--storyboard", "--entre-aulas"]) == 1 and celular.geracoes == 1


def test_amostra_da_propaganda_com_personagem_pede_a_fala_curta_que_cabe_nos_8_s(celular, monkeypatch, tmp_path):
    # Escolha do Rafael (21/11, P275 1): na amostra nº 9, a fala do locutor (14 palavras) ocupou 7,6 s dos 7,9 s e saiu
    # embolada e cortada no fim. A próxima amostra com personagem pede até 10 palavras, com calma, até por volta dos
    # 6 s, e o plano final fica com a trilha. Desde a P278 1, a propaganda do robô também.
    _aprovadas(tmp_path, "vovo")
    _escolha_da_propaganda(monkeypatch)
    pedidos = _ia_da_imagem(monkeypatch, [ESCOLHA_DA_VOVO, IMAGEM_CONFIRMADA, PEDIDO_DA_PROPAGANDA_DA_VOVO])
    _galeria(monkeypatch)
    _duracoes(monkeypatch, celular, estendida=8)
    monkeypatch.setattr(flow.videos, "palavras_faladas", lambda caminho: FALA_DO_LOCUTOR_OUVIDA)
    assert flow.main(["amostra", "--tv", "--personagem"]) == 0
    pela_imagem = pedidos[2][0]
    assert flow.PALAVRAS_DO_LOCUTOR_CURTO == 10
    for trecho in (f"2 frases curtas com até {flow.PALAVRAS_DO_LOCUTOR_CURTO} palavras ao todo",
                   "até por volta dos 6 segundos", "a fala tem de caber inteira nos 8 segundos",
                   "o plano final do produto fica só com a trilha", "the voice-over ends before the final hero shot"):
        assert trecho in pela_imagem, trecho
    assert f"até {flow.PALAVRAS_DA_FALA_INTEIRA} palavras" not in pela_imagem
    # Desde a P278 1, a propaganda do robô pela foto do anúncio também tem a fala curta.
    assert f"com até {flow.PALAVRAS_DO_LOCUTOR_CURTO} palavras ao todo" in flow.PEDIDO_DA_PROPAGANDA
    assert "the voice-over ends before the final hero shot" in flow.PEDIDO_DA_PROPAGANDA
    assert f"até {flow.PALAVRAS_DA_FALA_INTEIRA} palavras" not in flow.PEDIDO_DA_PROPAGANDA


def test_imagem_refeita_com_o_mesmo_nome_da_de_antes_vale(celular, monkeypatch, tmp_path, capsys):
    # A amostra nº 10 (21/11): a 1ª imagem saiu com outro produto, e a 2ª, do mesmo pedido, ficou no alto do projeto
    # com o mesmo nome da 1ª; o robô, que olhava só o 1º quadro, a tomou pela de antes e parou sem gerar o vídeo. A
    # lista dos quadros do alto muda com a imagem nova, mesmo de nome igual.
    _aprovadas(tmp_path, "vovo")
    _escolha_da_propaganda(monkeypatch)
    _ia_da_imagem(monkeypatch, [ESCOLHA_DA_VOVO, '{"mesmo_produto": false, "mesma_pessoa": true}', IMAGEM_CONFIRMADA,
                                PEDIDO_DA_PROPAGANDA_DA_VOVO])
    _galeria(monkeypatch)
    _duracoes(monkeypatch, celular, estendida=8)
    monkeypatch.setattr(flow.videos, "palavras_faladas", lambda caminho: FALA_DO_LOCUTOR_OUVIDA)
    celular.nome_fixo_das_imagens = True
    assert flow.main(["amostra", "--tv", "--personagem"]) == 0
    assert len(celular.textos_das_imagens) == 2 and celular.geracoes == 1 and len(celular.mandados) == 1
    atual = flow.amostra_guardada()
    assert atual["imagem"]["estado"] == "feita" and atual["imagem"]["tentativas"] == 2
    assert flow.IMAGEM_NAO_FEITA not in capsys.readouterr().out


def test_amostra_da_propaganda_com_personagem_sem_a_imagem_nao_gera(celular, monkeypatch, capsys):
    # Sem a foto aprovada de um personagem, a amostra da P270 1 não serve para o teste: nada é gerado (a próxima
    # escolhe outro produto), e a propaganda pela foto do anúncio continua no --tv sozinho.
    _escolha_da_propaganda(monkeypatch)
    assert flow.main(["amostra", "--tv", "--personagem"]) == 1
    assert celular.geracoes == 0 and celular.mandados == []
    assert flow.amostra_guardada()["imagem"]["motivo"] == flow.SEM_FOTO_APROVADA
    # Sem a imagem, a amostra não faz o vídeo: o log não diz que ele sai pela foto do anúncio.
    assert "o vídeo sai pela foto do anúncio" not in capsys.readouterr().out
    # O --personagem só vale com o --tv.
    assert flow.main(["amostra", "--personagem"]) == 2
    assert flow.main(["amostra", "--longa", "--personagem"]) == 2


# --- O unboxing como mais um formato do vídeo de IA de 16 s (P256 2) ---

PEDIDO_DO_VENDEDOR_JSON = ('{"serve": true, "muda_na_ia": false, "motivo": "", "prompt": "She holds the sandal.", '
                           '"continuacao": "Same shot, she points.", "fala": "Pé cansado? Olha essa!", "cena": "c"}')


def test_unboxing_a_ia_escolhe_o_formato_pelo_produto_e_o_pedido_vem_sem_fala(monkeypatch):
    # Escolha do Rafael (19/11, P256 2): o unboxing dos vídeos que ele mandou (as mãos abrindo a caixa, sem rosto e
    # sem fala) entra como mais um formato do vídeo de IA de 16 s, que a IA escolhe pelo produto.
    pedidos, respostas = [], []

    async def gerar(texto, imagens=None):
        pedidos.append(texto)
        return respostas.pop(0)

    monkeypatch.setattr(flow.api_gemini, "gerar_texto_gemini", gerar)
    link = "https://s.shopee.com.br/abc"
    respostas[:] = ['{"formato": "unboxing", "motivo": "calçado bonito na caixa"}',
                    '{"serve": true, "muda_na_ia": false, "motivo": "", "prompt": "POV hands open a parcel box.", '
                    '"continuacao": "Same shot, the hands lift the sandal.", "fala": "não devia vir", '
                    '"cena": "As mãos abrem a caixa."}']
    pedido, serve = flow.pedido_para_o_anuncio(link, "Sandália Plataforma", _jpeg(), longo=True, com_unboxing=True)
    assert serve is True and pedido["estilo"] == flow.ESTILO_DO_UNBOXING and pedido["fala"] == ""
    assert pedido["continuacao"] == "Same shot, the hands lift the sandal."
    assert '"vendedor" ou "unboxing"' in pedidos[0] and "Sandália Plataforma" in pedidos[0]
    for trecho in ("filmado pelos olhos de quem recebeu a encomenda", "sem rosto e sem ninguém falando",
                   "no face, no dialogue, no subtitles, no text", "sem nada mudar de estado", "Sandália Plataforma"):
        assert trecho in pedidos[1], trecho
    # O vendedor escolhido pela IA (ou a resposta que não diz o formato) vai com o pedido de sempre.
    for formato in ('{"formato": "vendedor", "motivo": "precisa de explicação"}', "não sei"):
        pedidos.clear()
        respostas[:] = [formato, PEDIDO_DO_VENDEDOR_JSON]
        pedido, _ = flow.pedido_para_o_anuncio(link, "Sandália Plataforma", _jpeg(), longo=True, com_unboxing=True)
        assert pedido["estilo"] == flow.ESTILO_DO_VENDEDOR and pedido["fala"] == "Pé cansado? Olha essa!"
        assert "depois, calada" in pedidos[1]
    # Sem com_unboxing (as amostras e o vídeo logo depois de um unboxing), nem pergunta o formato.
    pedidos.clear()
    respostas[:] = [PEDIDO_DO_VENDEDOR_JSON]
    assert flow.pedido_para_o_anuncio(link, "Sandália", _jpeg(), longo=True)[0]["estilo"] == flow.ESTILO_DO_VENDEDOR
    assert len(pedidos) == 1 and "depois, calada" in pedidos[0]


def test_unboxing_nunca_sai_dois_seguidos_e_a_legenda_diz_o_formato(bm):
    # "não quero vídeos apenas de unboxing (...), farão parte dos vídeos produzidos, mas não serão únicos".
    assert flow.ultimo_foi_unboxing() is False
    flow.guardar_producao(estilo=flow.ESTILO_DO_UNBOXING, modelo="Omni 1.2 Flash", custo=48, longa=True,
                          cena="As mãos abrem a caixa.", conferencia={"mesmo": True}, duracao=16)
    assert flow.ultimo_foi_unboxing() is True
    legenda = flow.legenda_da_producao(flow.producao())
    assert "🎭 Estilo: unboxing: as mãos abrindo a caixa com o produto, sem rosto e sem fala (16 s)" in legenda
    assert "🗣️ Fala" not in legenda and "Fala no vídeo" not in legenda
    flow.guardar_producao(estilo=flow.ESTILO_DO_VENDEDOR)
    assert flow.ultimo_foi_unboxing() is False


# --- As fotos dos personagens no modo Imagem do Flow (P253 1, P250 1 e P258 1) ---


def test_fotos_dos_personagens_saem_de_graca_no_tamanho_original_e_vao_ao_privado(celular, monkeypatch, capsys):
    # Pedido do Rafael (P250 1 e P258 1): a foto de cada um dos 10 personagens, feita no modo Imagem do Flow, que não
    # gasta crédito, e mandada ao privado dele para aprovar antes de valer.
    assert flow.main(["personagens"]) == 0
    assert len(celular.textos_das_imagens) == 10 and celular.geracoes == 0
    assert celular.textos_das_imagens[4] == flow.pedido_do_personagem(flow.personagem("vovo"))
    assert "uma senhora de uns 70 anos" in celular.textos_das_imagens[4]
    # Baixada no tamanho original, sem tocar no Editar, no Animar, no 2K, no 4K nem no plano; o celular fica sem o
    # arquivo e sem a marca do Baixar, e o saldo do Flow nem é lido.
    assert celular.toques_proibidos == [] and celular.puxados == [IMAGEM_BAIXADA] * 10
    assert ["rm", "-f", IMAGEM_BAIXADA, flow.MARCA_DO_BAIXAR] in celular.comandos
    assert celular.tela == "projeto" and celular.fora_do_projeto == [] and celular.contas_abertas == 0
    assert len(celular.fotos) == 10
    caminho, legenda = celular.fotos[4]
    assert caminho.endswith(os.path.join("personagens", "vovo.jpg"))
    with Image.open(caminho) as foto:
        assert foto.format == "JPEG"
    assert legenda.startswith("👤 Personagem 5 de 10: Vovó (cozinha, saúde e casa)") and "seu OK" in legenda
    guardadas = flow.fotos_guardadas()
    assert sorted(guardadas) == sorted(p["chave"] for p in flow.PERSONAGENS)
    assert all(foto["mandada_em"] and foto["feita_em"] for foto in guardadas.values())
    # O log público tem só as chaves e os números, nunca o pedido.
    saida = capsys.readouterr().out
    assert "Personagens: a foto de vovo foi feita" in saida and "Personagens: 10 foto(s) no privado" in saida
    assert "senhora" not in saida and "Foto realista" not in saida
    # Com todas no privado, a vez seguinte não toca no celular.
    monkeypatch.setattr(flow.celular_robo, "conectado", lambda: pytest.fail("não precisa do celular"))
    assert flow.main(["personagens"]) == 0 and len(celular.fotos) == 10
    assert "todas as fotos já foram mandadas" in capsys.readouterr().out


def test_personagem_refeito_ganha_outra_foto_que_vai_de_novo_ao_privado(celular, monkeypatch):
    # Tudo no mesmo segundo: a foto refeita vai ao privado mesmo com a hora igual à do envio de antes.
    monkeypatch.setattr(flow, "agora", lambda: "2026-11-19 10:00:00")
    assert flow.main(["personagens"]) == 0 and len(celular.fotos) == 10
    antes = flow.fotos_guardadas()
    assert flow.main(["personagens", "vovo,faz_tudo"]) == 0
    assert len(celular.textos_das_imagens) == 12 and len(celular.fotos) == 12
    assert [os.path.basename(caminho) for caminho, _ in celular.fotos[10:]] == ["vovo.jpg", "faz_tudo.jpg"]
    assert "Personagem 5 de 10: Vovó" in celular.fotos[10][1]
    assert "Personagem 8 de 10: Faz-Tudo" in celular.fotos[11][1]
    depois = flow.fotos_guardadas()
    assert depois["bonitao"] == antes["bonitao"] and depois["vovo"]["mandada_em"]


def test_personagem_com_chave_desconhecida_nao_toca_no_celular(celular, capsys):
    assert flow.main(["personagens", "vovo", "gago"]) == 1
    assert celular.toques == [] and celular.fotos == [] and flow.fotos_guardadas() == {}
    assert "chave desconhecida" in capsys.readouterr().out


def test_foto_feita_que_nao_chegou_ao_privado_vai_sem_gerar_outra(celular, monkeypatch):
    monkeypatch.setattr(flow.avisar_rafael, "mandar_foto", lambda caminho, legenda="": False)
    assert flow.main(["personagens"]) == 1 and len(celular.textos_das_imagens) == 10
    monkeypatch.setattr(flow.avisar_rafael, "mandar_foto",
                        lambda caminho, legenda="": celular.fotos.append((caminho, legenda)) or True)
    monkeypatch.setattr(flow.celular_robo, "conectado", lambda: pytest.fail("não precisa do celular"))
    assert flow.main(["personagens"]) == 0
    assert len(celular.textos_das_imagens) == 10 and len(celular.fotos) == 10


def test_ok_do_rafael_aprova_as_fotos_e_a_refeita_precisa_de_outro_ok(celular, capsys):
    # P259 1: o OK dele às 10 fotos, dado na conversa, fica anotado sem tocar no celular; só as aprovadas valem.
    assert flow.main(["personagens"]) == 0 and flow.fotos_aprovadas() == {}
    toques = len(celular.toques)
    capsys.readouterr()
    assert flow.main(["aprovar-personagens"]) == 0 and len(celular.toques) == toques
    aprovadas = flow.fotos_aprovadas()
    assert sorted(aprovadas) == sorted(p["chave"] for p in flow.PERSONAGENS)
    assert aprovadas["vovo"].endswith(os.path.join("personagens", "vovo.jpg"))
    assert "Personagens: 10 foto(s) aprovada(s); valendo: 10 de 10" in capsys.readouterr().out
    # A foto refeita é outra, que ele ainda não viu: perde a aprovação até um OK novo, só dela.
    assert flow.main(["personagens", "vovo"]) == 0
    assert "vovo" not in flow.fotos_aprovadas() and len(flow.fotos_aprovadas()) == 9
    assert flow.main(["aprovar-personagens", "vovo"]) == 0 and len(flow.fotos_aprovadas()) == 10


def test_aprovar_sem_a_foto_no_privado_ou_com_chave_desconhecida_nao_aprova_nada(celular, monkeypatch, capsys):
    assert flow.main(["aprovar-personagens"]) == 1 and flow.fotos_guardadas() == {}
    assert "nada foi aprovado; sem a foto no privado: bonitao" in capsys.readouterr().out
    assert flow.main(["aprovar-personagens", "vovo,gago"]) == 1 and flow.fotos_guardadas() == {}
    assert "chave desconhecida" in capsys.readouterr().out
    # A foto feita que não chegou ao privado ele não viu: não é aprovada, nem junto com uma que ele viu.
    monkeypatch.setattr(flow.avisar_rafael, "mandar_foto", lambda caminho, legenda="": False)
    assert flow.main(["personagens", "vovo"]) == 1
    assert flow.main(["aprovar-personagens", "vovo"]) == 1 and flow.fotos_aprovadas() == {}
    flow.marcar_foto("faz_tudo", arquivo=flow.fotos_guardadas()["vovo"]["arquivo"], mandada_em="2026-11-19 11:23:00")
    assert flow.main(["aprovar-personagens", "faz_tudo", "vovo"]) == 1 and flow.fotos_aprovadas() == {}
    assert flow.main(["aprovar-personagens", "faz_tudo"]) == 0 and list(flow.fotos_aprovadas()) == ["faz_tudo"]


def test_imagem_com_custo_na_tela_nao_e_gerada(celular, capsys):
    celular.custo_da_imagem = 4
    assert flow.main(["personagens", "vovo"]) == 1
    assert celular.textos_das_imagens == [] and celular.fotos == [] and flow.fotos_guardadas() == {}
    assert ("parou", "antes do Gerar da imagem: a imagem não sai de graça") in celular.guardados
    assert "Personagens: parou: antes do Gerar da imagem" in capsys.readouterr().out


def test_modo_imagem_em_outro_modelo_troca_para_o_da_imagem_e_sem_ele_nao_gera(celular, monkeypatch):
    # O botão que não aparece espera o ESPERA_DA_TELA do teste, e não os 20 s do celular.
    monkeypatch.setattr(flow.tocar, "__defaults__", (flow.ESPERA_DA_TELA,))
    celular.modelo_da_imagem = "Outra Imagem"
    assert flow.main(["personagens", "vovo"]) == 0
    assert celular.modelo_da_imagem == flow.MODELO_DA_IMAGEM and len(celular.textos_das_imagens) == 1
    # Sem o modelo da imagem na lista, para antes do Gerar.
    celular.modelo_da_imagem, celular.lista_da_imagem = "Outra Imagem", ("Outra Imagem",)
    assert flow.main(["personagens", "vovo"]) == 1
    assert len(celular.textos_das_imagens) == 1 and len(celular.fotos) == 1
    assert any(resultado == "parou" and "modelo da imagem" in motivo for resultado, motivo in celular.guardados)


def test_pedido_da_imagem_com_foto_de_antes_para_sem_gerar(celular):
    celular.foto = True
    assert flow.main(["personagens", "vovo"]) == 1
    assert celular.textos_das_imagens == []
    assert ("parou", "pedido da imagem: já tinha foto ou texto de antes") in celular.guardados


def test_imagem_que_o_flow_nao_faz_nao_vira_a_foto_de_antes(celular):
    # O "Gerando…" some sem a imagem nova: no alto fica a do personagem de antes, que não vai como a do seguinte.
    assert flow.main(["personagens", "vovo"]) == 0 and len(celular.fotos) == 1
    celular.imagem_falha = True
    assert flow.main(["personagens", "faz_tudo"]) == 1
    assert len(celular.fotos) == 1 and celular.puxados == [IMAGEM_BAIXADA] and "faz_tudo" not in flow.fotos_guardadas()
    assert ("parou", flow.IMAGEM_NAO_FEITA) in celular.guardados


def test_janela_da_imagem_com_outro_tamanho_marcado_baixa_o_original(celular):
    celular.original_da_imagem = False
    assert flow.main(["personagens", "vovo"]) == 0
    assert celular.original_da_imagem and celular.toques_proibidos == [] and len(celular.fotos) == 1


def test_imagem_que_nao_chega_ao_celular_para_e_guarda_o_caso(celular, monkeypatch):
    monkeypatch.setattr(flow, "ESPERA_DO_BAIXAR", 0.2)
    celular.imagem_nao_baixa = True
    assert flow.main(["personagens", "vovo"]) == 1
    assert celular.fotos == [] and celular.puxados == [] and flow.fotos_guardadas() == {}
    assert ("parou", "baixar a imagem: o arquivo da imagem não apareceu no celular") in celular.guardados


def test_arquivos_novos_das_imagens_procura_cada_extensao():
    class Celular:
        def __init__(self):
            self.nomes = []

        def shell(self, partes):
            nome = partes[partes.index("-name") + 1]
            self.nomes.append(nome)
            return Resposta({"*.png": "1763216100 2048 /sdcard/Download/Retrato.png\n",
                             "*.jpg": "1763216200 1024 /sdcard/Pictures/Outra.jpg\n"
                                      "1763216300 512 /sdcard/Download/.pending-1-Foto.jpg\n"}.get(nome, ""))

    aparelho = Celular()
    assert flow.arquivos_novos(aparelho, flow.EXTENSOES_DA_IMAGEM) == [("/sdcard/Pictures/Outra.jpg", 1024),
                                                                       ("/sdcard/Download/Retrato.png", 2048)]
    assert aparelho.nomes == ["*.png", "*.jpg", "*.jpeg", "*.webp"]


def test_os_10_personagens_e_o_pedido_da_foto():
    assert len(flow.PERSONAGENS) == 10 and len({p["chave"] for p in flow.PERSONAGENS}) == 10
    assert [p["nome"] for p in flow.PERSONAGENS[-2:]] == ["Desconfiada", "Exagerado"]
    for p in flow.PERSONAGENS:
        pedido = flow.pedido_do_personagem(p)
        assert p["quem"] in pedido and "que não se pareça com ninguém famoso" in pedido
        assert "Sem texto, sem logotipo, sem marca-d'água e sem nada nas mãos" in pedido
    assert flow.personagem("gago") is None and flow.personagem("vovo")["nome"] == "Vovó"


# --- A imagem de teste do personagem com o produto (P253 1) ---


def _foto_colorida(largura, altura, cor):
    saida = io.BytesIO()
    Image.new("RGB", (largura, altura), cor).save(saida, "JPEG")
    return saida.getvalue()


def test_foto_de_referencia_tem_o_personagem_a_esquerda_e_o_produto_a_direita():
    referencia = flow.foto_do_personagem_com_o_produto(_foto_colorida(90, 160, (200, 30, 30)),
                                                       _foto_colorida(100, 50, (30, 30, 200)))
    with Image.open(io.BytesIO(referencia)) as imagem:
        altura = flow.ALTURA_DA_REFERENCIA
        assert imagem.format == "JPEG" and imagem.height == altura
        largura_da_pessoa = round(90 * altura / 160)
        assert imagem.width == largura_da_pessoa + flow.FOLGA_DA_REFERENCIA + altura
        vermelho, azul, branco = (imagem.getpixel((10, altura // 2)), imagem.getpixel((imagem.width - altura // 2,
                                                                                      altura // 2)),
                                  imagem.getpixel((imagem.width - altura // 2, 20)))
    assert vermelho[0] > 150 and vermelho[2] < 80 and azul[2] > 150 and azul[0] < 80 and min(branco) > 240
    assert flow.foto_do_personagem_com_o_produto(b"nada", _foto_colorida(10, 10, (0, 0, 0))) is None


def _pronto_para_a_imagem_de_teste(monkeypatch, celular, tmp_path, respostas):
    """As fotos de 3 personagens, a amostra de antes (o produto) e as respostas da IA, na ordem."""
    for chave, cor in (("vovo", (220, 220, 220)), ("faz_tudo", (90, 60, 30)), ("exagerado", (240, 200, 120))):
        caminho = tmp_path / f"{chave}.jpg"
        caminho.write_bytes(_foto_colorida(90, 160, cor))
        flow.marcar_foto(chave, arquivo=str(caminho), feita_em="2026-11-19 11:20:00", mandada_em="2026-11-19 11:23:00")
    flow.guardar(amostra={"link": "https://s.shopee.com.br/abc", "nome": "Copo Térmico Inox", "item": "456",
                          "foto": celular.teste["foto"], "estado": "enviado", "numero": 6})
    pedidos = []

    async def gerar(prompt, imagens=None):
        pedidos.append((prompt, len(imagens or [])))
        return respostas.pop(0) if respostas else None

    monkeypatch.setattr(flow.api_gemini, "gerar_texto_gemini", gerar)
    return pedidos


ESCOLHA_DA_VOVO = ('{"personagem": "vovo", "acao": "holding the stainless steel tumbler at chest height", '
                   '"cena": "in a cozy kitchen"}')


def test_imagem_de_teste_escolhe_o_personagem_e_gera_com_a_foto_de_referencia(celular, monkeypatch, tmp_path, capsys):
    pedidos = _pronto_para_a_imagem_de_teste(monkeypatch, celular, tmp_path, [
        ESCOLHA_DA_VOVO,
        '{"mesmo_produto": true, "mesma_pessoa": true, "diferencas": "", "defeitos": "um dedo a mais"}'])
    assert flow.main(["imagem-teste"]) == 0
    # A escolha da IA viu a foto do anúncio e a lista dos personagens com foto; a conferência, as 3 imagens.
    assert pedidos[0][1] == 1 and "- vovo: Vovó" in pedidos[0][0] and "- bonitao" not in pedidos[0][0]
    assert pedidos[1] == (flow.PEDIDO_DA_CONFERENCIA_DA_IMAGEM, 3)
    # O pedido no Flow levou a foto de referência (as duas juntas) e o texto com o que a IA escolheu, de graça.
    assert celular.fotos_das_imagens == [True] and celular.toques_proibidos == []
    texto, = celular.textos_das_imagens
    assert texto == flow.PEDIDO_DA_IMAGEM_COM_O_PRODUTO.format(
        acao="holding the stainless steel tumbler at chest height", cena="in a cozy kitchen")
    # A foto de referência saiu da galeria no fim.
    assert any(partes[:2] == ["rm", "-f"] and partes[-1].endswith("_referencia.jpg") for partes in celular.comandos
               if partes and partes[0] == "rm")
    (imagem, legenda), (anuncio, legenda_do_anuncio) = celular.fotos
    assert imagem.endswith("imagem_de_teste.jpg") and anuncio == celular.teste["foto"]
    for trecho in ("Imagem de teste nº 1 do vídeo de IA (P253 1)", "👤 Vovó com Copo Térmico Inox",
                   "sem gastar crédito", "mesmo produto",
                   "a pessoa é a mesma do personagem", "Defeitos: um dedo a mais", "Nada foi postado"):
        assert trecho in legenda, trecho
    assert "Anúncio: https://shopee.com.br/product/123/456" in legenda_do_anuncio
    atual = flow.imagem_de_teste_guardada()
    assert atual["estado"] == "enviada" and atual["personagem"] == "vovo" and atual["mesmo_produto"] is True
    saida = capsys.readouterr().out
    assert "Imagem de teste nº 1: personagem vovo" in saida and "mandada no privado do Rafael" in saida
    for privado in ("Copo", "tumbler", "shopee.com.br", "kitchen"):
        assert privado not in saida, privado


def test_imagem_de_teste_com_resposta_ruim_da_ia_nao_toca_no_celular(celular, monkeypatch, tmp_path, capsys):
    resposta = '{"personagem": "bonitao", "acao": "x", "cena": "y"}'
    _pronto_para_a_imagem_de_teste(monkeypatch, celular, tmp_path, [resposta])
    assert flow.main(["imagem-teste"]) == 1
    assert celular.toques == [] and celular.fotos == []
    assert "a IA não escolheu o personagem" in capsys.readouterr().out


def test_imagem_de_teste_sem_a_amostra_ou_sem_as_fotos_nao_toca_no_celular(celular, capsys):
    assert flow.main(["imagem-teste"]) == 1
    assert "sem a amostra de antes" in capsys.readouterr().out
    flow.guardar(amostra={"link": "https://s.shopee.com.br/abc", "nome": "Copo", "foto": celular.teste["foto"]})
    assert flow.main(["imagem-teste"]) == 1 and celular.toques == []
    assert "sem as fotos dos personagens" in capsys.readouterr().out


def test_imagem_de_teste_feita_que_nao_chegou_vai_sem_gerar_outra(celular, monkeypatch, tmp_path):
    _pronto_para_a_imagem_de_teste(monkeypatch, celular, tmp_path, [ESCOLHA_DA_VOVO, "{}", "{}"])
    monkeypatch.setattr(flow.avisar_rafael, "mandar_foto", lambda caminho, legenda="": False)
    assert flow.main(["imagem-teste"]) == 1 and len(celular.textos_das_imagens) == 1
    assert flow.imagem_de_teste_guardada()["estado"] == "feita"
    monkeypatch.setattr(flow.avisar_rafael, "mandar_foto",
                        lambda caminho, legenda="": celular.fotos.append((caminho, legenda)) or True)
    monkeypatch.setattr(flow.celular_robo, "conectado", lambda: pytest.fail("não precisa do celular"))
    assert flow.main(["imagem-teste"]) == 0
    assert len(celular.textos_das_imagens) == 1 and len(celular.fotos) == 2
    assert "sem resposta" in celular.fotos[0][1] and flow.imagem_de_teste_guardada()["estado"] == "enviada"


def test_imagem_sem_a_miniatura_da_foto_para_antes_do_gerar(celular, monkeypatch, tmp_path):
    _pronto_para_a_imagem_de_teste(monkeypatch, celular, tmp_path, [ESCOLHA_DA_VOVO])
    esperar = flow.esperar
    monkeypatch.setattr(flow, "esperar", lambda d, condicao, espera=0.2: esperar(d, condicao, min(espera, 0.2)))
    celular.foto_nao_entra = True
    assert flow.main(["imagem-teste"]) == 1
    assert celular.textos_das_imagens == [] and celular.fotos == []
    assert ("parou", "foto no pedido da imagem: a miniatura não apareceu") in celular.guardados


# --- O vídeo de IA começa pela imagem do personagem com o produto, e a comédia entra (P260 1 e P251 1) ---

CONTINUACAO_PELA_IMAGEM = "Same shot, she points at the lid and smiles."
FALA_PELA_IMAGEM = "Gelo o dia inteiro? Esse segura! Garanta o seu!"
PEDIDO_PELA_IMAGEM = json.dumps({"prompt": "The grandma from the image holds the tumbler and says the hook.",
                                 "continuacao": CONTINUACAO_PELA_IMAGEM, "fala": FALA_PELA_IMAGEM,
                                 "cena": "A vovó vende o copo na cozinha."})
IMAGEM_CONFIRMADA = '{"mesmo_produto": true, "mesma_pessoa": true, "diferencas": "", "defeitos": ""}'


def _aprovadas(tmp_path, *chaves):
    """As fotos dos personagens que o Rafael aprovou (P259 1)."""
    for chave in chaves:
        caminho = tmp_path / f"{chave}.jpg"
        caminho.write_bytes(_foto_colorida(90, 160, (120, 160, 200)))
        flow.marcar_foto(chave, arquivo=str(caminho), feita_em="2026-11-19 11:20:00", mandada_em="2026-11-19 11:23:00",
                         aprovada_em="2026-11-19 13:10:00")


def _ia_da_imagem(monkeypatch, respostas):
    """As respostas da IA, na ordem: a escolha do personagem, as conferências da imagem e o pedido pela imagem."""
    pedidos = []

    async def gerar(prompt, imagens=None):
        pedidos.append((prompt, len(imagens or [])))
        return respostas.pop(0) if respostas else None

    monkeypatch.setattr(flow.api_gemini, "gerar_texto_gemini", gerar)
    return pedidos


def _galeria(monkeypatch):
    """Os arquivos que foram à galeria do celular, na ordem."""
    fotos, original = [], flow.foto_na_galeria

    def por(d, foto, sufixo=""):
        fotos.append(foto)
        return original(d, foto, sufixo)

    monkeypatch.setattr(flow, "foto_na_galeria", por)
    return fotos


def _do_formato(formato=flow.ESTILO_DO_VENDEDOR):
    """O pedido de 16 s da escolha do robô desde a P260 1: com o formato que a IA escolheu."""
    return dict(_escolhido_longo(), formato=formato)


def _referencia_saiu_da_galeria(celular):
    return any(partes[:2] == ["rm", "-f"] and partes[-1].endswith("_referencia.jpg") for partes in celular.comandos
               if partes and partes[0] == "rm")


def test_producao_comeca_pela_imagem_do_personagem_e_o_video_sai_dela(celular, monkeypatch, tmp_path, capsys):
    # Escolha do Rafael (19/11, P260 1): com o OK à imagem de teste, o vídeo de IA do dia e o De IA ✨ começam pela
    # imagem de um personagem com o produto, feita no modo Imagem do Flow, sem crédito; o Flow anima a imagem.
    _aprovadas(tmp_path, "vovo", "largadao", "faz_tudo")
    pedidos = _ia_da_imagem(monkeypatch, [ESCOLHA_DA_VOVO, IMAGEM_CONFIRMADA, PEDIDO_PELA_IMAGEM])
    galeria = _galeria(monkeypatch)
    _duracoes(monkeypatch, celular, estendida=16)
    atual = flow.comecar_producao("2026-11-19", _do_formato(), 1)
    assert atual["formato"] == flow.ESTILO_DO_VENDEDOR and flow.pede_a_imagem(atual)
    assert flow.producao_no_celular(celular, atual) is True
    # A escolha viu só os personagens do vendedor com a foto aprovada: o Largadão é só da comédia (P250 1).
    escolha, conferencia, pelo_video = pedidos
    assert "- vovo: Vovó" in escolha[0] and "- faz_tudo: Faz-Tudo" in escolha[0] and "largadao" not in escolha[0]
    assert "Os de comédia também valem" not in escolha[0] and escolha[1] == 1
    assert conferencia == (flow.PEDIDO_DA_CONFERENCIA_DA_IMAGEM, 3)
    # O pedido do vídeo foi escrito pela imagem feita, com a foto do anúncio junto.
    assert pelo_video[1] == 2 and "o personagem Vovó" in pelo_video[0] and "Copo Térmico Inox" in pelo_video[0]
    # Desde a P262, a pessoa fala do começo ao fim de cada parte, sem o "depois, calada" do silêncio no meio.
    assert "a pessoa só segura o produto" in pelo_video[0] and "sem ficar calada no meio" in pelo_video[0]
    assert "depois, calada" not in pelo_video[0]
    # A imagem saiu de graça, pela foto de referência, depois do saldo lido (os créditos do vídeo).
    assert celular.textos_das_imagens == [flow.PEDIDO_DA_IMAGEM_COM_O_PRODUTO.format(
        acao="holding the stainless steel tumbler at chest height", cena="in a cozy kitchen")]
    assert celular.fotos_das_imagens == [True] and celular.toques_proibidos == [] and celular.contas_abertas == 2
    assert _referencia_saiu_da_galeria(celular)
    # O vídeo saiu da imagem, com o pedido escrito por ela.
    atual = flow.producao()
    assert [os.path.basename(foto) for foto in galeria] == ["producao_2026-11-19_referencia.jpg",
                                                            "producao_2026-11-19_imagem.jpg"]
    assert atual["foto_do_video"] == galeria[1] and atual["personagem"] == "vovo"
    assert atual["imagem"]["estado"] == "feita" and atual["imagem"]["tentativas"] == 1
    assert celular.texto == flow.com_a_diccao(json.loads(PEDIDO_PELA_IMAGEM)["prompt"])
    assert celular.texto_estendido == flow.com_a_diccao(CONTINUACAO_PELA_IMAGEM)
    assert atual["fala"] == FALA_PELA_IMAGEM and atual["estilo"] == flow.ESTILO_DO_VENDEDOR
    assert atual["estado"] == "baixado" and celular.geracoes == 1 and celular.extensoes == 1
    # O formato do vídeo gerado fica lembrado, para o limite da comédia (P251 1).
    assert flow.formatos_recentes() == [flow.ESTILO_DO_VENDEDOR]
    # A conferência do vídeo pronto continua sendo com a foto do anúncio.
    vistas = []
    monkeypatch.setattr(flow, "conferir_o_video", lambda caminho, foto: vistas.append(foto) or {
        "mesmo": True, "diferencas": "", "defeitos": ""})
    _ouvir(monkeypatch, FALA_PELA_IMAGEM)
    assert flow.conferir_a_producao() == "pronto" and vistas == [atual["foto"]]
    assert atual["foto"].endswith("producao_2026-11-19.jpg")
    legenda = flow.legenda_da_producao(flow.producao())
    assert ("👤 Personagem: Vovó (o vídeo saiu da imagem do personagem com o produto, feita no modo Imagem do Flow, "
            "sem crédito)") in legenda and f"🗣️ Fala: {FALA_PELA_IMAGEM}" in legenda
    saida = capsys.readouterr().out
    assert "personagem vovo" in saida and "a imagem vale" in saida
    for privado in ("Copo", "tumbler", "kitchen", "Gelo", "grandma"):
        assert privado not in saida, privado


def test_imagem_que_a_ia_nao_confirma_e_refeita_uma_vez_e_o_video_sai_pela_foto(celular, monkeypatch, tmp_path):
    # P253 1: a IA confere a imagem com a foto do anúncio e a do personagem; sem o mesmo produto e a mesma pessoa, o
    # robô a refaz uma vez, e sem ela o vídeo sai como antes, pela foto do anúncio e com o pedido escrito por ela.
    _aprovadas(tmp_path, "vovo")
    pessoa_mudou = '{"mesmo_produto": true, "mesma_pessoa": false, "diferencas": "o cabelo mudou", "defeitos": ""}'
    outro_produto = '{"mesmo_produto": false, "mesma_pessoa": true, "diferencas": "a tampa é outra", "defeitos": ""}'
    pedidos = _ia_da_imagem(monkeypatch, [ESCOLHA_DA_VOVO, pessoa_mudou, outro_produto])
    galeria = _galeria(monkeypatch)
    _duracoes(monkeypatch, celular, estendida=16)
    escolhido = _do_formato()
    flow.comecar_producao("2026-11-19", escolhido, 1)
    assert flow.producao_no_celular(celular, flow.producao()) is True
    assert len(celular.textos_das_imagens) == 2 and len(pedidos) == 3
    atual = flow.producao()
    motivo = "a IA não confirmou o produto e a pessoa em 2 imagens"
    assert atual["imagem"]["estado"] == "sem" and atual["imagem"]["motivo"] == motivo
    assert "foto_do_video" not in atual and "personagem" not in atual
    assert os.path.basename(galeria[-1]) == "producao_2026-11-19.jpg" and celular.texto == escolhido["prompt"]
    assert celular.texto_estendido == CONTINUACAO and celular.geracoes == 1 and _referencia_saiu_da_galeria(celular)
    assert (f"👤 Sem personagem desta vez ({motivo}): o vídeo saiu pela foto do anúncio, como antes"
            in flow.legenda_da_producao(atual))


def test_imagem_confirmada_na_segunda_vez_vale(celular, monkeypatch, tmp_path):
    _aprovadas(tmp_path, "vovo")
    _ia_da_imagem(monkeypatch, [ESCOLHA_DA_VOVO, '{"mesmo_produto": false, "mesma_pessoa": true}', IMAGEM_CONFIRMADA,
                                PEDIDO_PELA_IMAGEM])
    _duracoes(monkeypatch, celular, estendida=16)
    flow.comecar_producao("2026-11-19", _do_formato(), 1)
    assert flow.producao_no_celular(celular, flow.producao()) is True
    atual = flow.producao()
    assert len(celular.textos_das_imagens) == 2 and atual["imagem"]["tentativas"] == 2
    assert atual["foto_do_video"].endswith("producao_2026-11-19_imagem.jpg") and atual["fala"] == FALA_PELA_IMAGEM


def test_imagem_parada_no_flow_guarda_o_caso_e_o_video_sai_pela_foto(celular, monkeypatch, tmp_path):
    _aprovadas(tmp_path, "vovo")
    _ia_da_imagem(monkeypatch, [ESCOLHA_DA_VOVO])
    _duracoes(monkeypatch, celular, estendida=16)
    celular.imagem_falha = True
    flow.comecar_producao("2026-11-19", _do_formato(), 1)
    assert flow.producao_no_celular(celular, flow.producao()) is True
    parada = flow.IMAGEM_NAO_FEITA
    assert ("parou", f"imagem do personagem: {parada}") in celular.guardados
    atual = flow.producao()
    assert atual["imagem"]["estado"] == "sem" and atual["imagem"]["motivo"] == f"o Flow parou na imagem: {parada}"
    assert atual["estado"] == "baixado" and celular.geracoes == 1 and _referencia_saiu_da_galeria(celular)


def test_sem_credito_nem_a_imagem_e_feita(celular, monkeypatch, tmp_path):
    # Pedido do Rafael (19/11): sem os créditos do vídeo, nada de vídeo de IA; a imagem nem é feita.
    _aprovadas(tmp_path, "vovo")
    _ia_da_imagem(monkeypatch, [ESCOLHA_DA_VOVO])
    celular.saldo = 30
    flow.comecar_producao("2026-11-19", _do_formato(), 1)
    with pytest.raises(flow.SemCreditos):
        flow.producao_no_celular(celular, flow.producao())
    assert celular.textos_das_imagens == [] and celular.geracoes == 0 and celular.guardados == []
    assert "imagem" not in flow.producao() and celular.contas_abertas == 1 and _referencia_saiu_da_galeria(celular)


def test_comedia_pela_imagem_com_os_personagens_da_comedia(celular, monkeypatch, tmp_path):
    # Escolhas do Rafael (P251 1 e P258 1): na comédia, o Largadão, a Desastrada, a Desconfiada e o Exagerado; a graça
    # vem do jeito deles diante do produto, nunca do corpo; a 1ª parte é a situação engraçada e a 2ª, o mesmo
    # personagem vendendo.
    _aprovadas(tmp_path, "vovo", "largadao", "desconfiada")
    escolha = ('{"personagem": "desconfiada", "acao": "holding the tumbler at arm\'s length with a raised eyebrow", '
               '"cena": "in a living room"}')
    pedidos = _ia_da_imagem(monkeypatch, [escolha, IMAGEM_CONFIRMADA, PEDIDO_PELA_IMAGEM])
    _duracoes(monkeypatch, celular, estendida=16)
    flow.comecar_producao("2026-11-19", _do_formato(flow.ESTILO_DA_COMEDIA), 1)
    assert flow.producao_no_celular(celular, flow.producao()) is True
    lista = pedidos[0][0]
    assert "- largadao: Largadão (o preguiçoso bem-humorado" in lista
    assert "- desconfiada: Desconfiada (a desconfiada" in lista
    assert "vovo" not in lista and "gordo" not in lista and "É um vídeo de comédia" in lista
    assert "situação engraçada do dia a dia" in pedidos[2][0] and "agora convencido" in pedidos[2][0]
    assert "o personagem Desconfiada (a desconfiada" in pedidos[2][0]
    atual = flow.producao()
    assert atual["estilo"] == flow.ESTILO_DA_COMEDIA and atual["personagem"] == "desconfiada"
    assert flow.formatos_recentes() == [flow.ESTILO_DA_COMEDIA] and flow.comedia_pode() is False
    legenda = flow.legenda_da_producao(atual)
    assert "🎭 Estilo: comédia: um personagem numa situação engraçada com o produto, e depois vendendo (16 s)" in legenda
    assert "👤 Personagem: Desconfiada" in legenda


def test_comedia_no_maximo_1_a_cada_3_e_so_com_personagem_dela_aprovado(celular, tmp_path):
    assert flow.comedia_pode() is False
    _aprovadas(tmp_path, "vovo")
    assert flow.comedia_pode() is False
    _aprovadas(tmp_path, "exagerado")
    assert flow.comedia_pode() is True
    # Depois de uma comédia, os 2 vídeos seguintes não são de comédia; o 3º pode.
    for formato, pode in ((flow.ESTILO_DA_COMEDIA, False), (flow.ESTILO_DO_VENDEDOR, False),
                          (flow.ESTILO_DO_UNBOXING, True)):
        flow.lembrar_o_formato(formato)
        assert flow.comedia_pode() is pode, formato
    # O formato entra no 1º Gerar do vídeo; o andamento marcado de novo não o conta outra vez.
    flow.comecar_producao("2026-11-19", _do_formato(flow.ESTILO_DA_COMEDIA), 1)
    flow.guardar_producao(estilo=flow.ESTILO_DA_COMEDIA)
    flow._marcar_a_producao(estado="gerando", gerado_em="2026-11-19 08:00:00", custo=24)
    flow._marcar_a_producao(estado="gerando", gerado_em="2026-11-19 08:01:00")
    assert flow.formatos_recentes()[-2:] == [flow.ESTILO_DO_UNBOXING, flow.ESTILO_DA_COMEDIA]
    assert flow.comedia_pode() is False


def test_a_ia_escolhe_a_comedia_so_quando_ela_pode_e_o_pedido_e_o_do_vendedor(monkeypatch):
    pedidos, respostas = [], []

    async def gerar(texto, imagens=None):
        pedidos.append(texto)
        return respostas.pop(0)

    monkeypatch.setattr(flow.api_gemini, "gerar_texto_gemini", gerar)
    link = "https://s.shopee.com.br/abc"
    respostas[:] = ['{"formato": "comédia", "motivo": "rende uma cena engraçada"}', PEDIDO_DO_VENDEDOR_JSON]
    pedido, serve = flow.pedido_para_o_anuncio(link, "Copo Térmico", _jpeg(), longo=True, com_unboxing=True,
                                               com_comedia=True)
    # O pedido de agora é o do vendedor, pela foto do anúncio: vale quando a imagem do personagem não sai.
    assert serve is True and pedido["formato"] == flow.ESTILO_DA_COMEDIA and pedido["estilo"] == flow.ESTILO_DO_VENDEDOR
    assert '"vendedor", "unboxing" ou "comedia"' in pedidos[0] and "nunca de zombar do corpo" in pedidos[0]
    assert "depois, calada" in pedidos[1]
    # Sem poder a comédia, o pedido do formato nem a oferece, e a resposta "comedia" vale o vendedor.
    pedidos.clear()
    respostas[:] = ['{"formato": "comedia"}', PEDIDO_DO_VENDEDOR_JSON]
    pedido, _ = flow.pedido_para_o_anuncio(link, "Copo Térmico", _jpeg(), longo=True, com_unboxing=True)
    assert pedido["formato"] == flow.ESTILO_DO_VENDEDOR and "comedia" not in pedidos[0]
    # Logo depois de um unboxing, com a comédia podendo: o vendedor ou a comédia.
    pedidos.clear()
    respostas[:] = ['{"formato": "unboxing"}', PEDIDO_DO_VENDEDOR_JSON]
    pedido, _ = flow.pedido_para_o_anuncio(link, "Copo Térmico", _jpeg(), longo=True, com_comedia=True)
    assert pedido["formato"] == flow.ESTILO_DO_VENDEDOR and '"vendedor" ou "comedia"' in pedidos[0]
    assert "unboxing" not in pedidos[0]


def test_unboxing_e_o_andamento_de_antes_da_p260_nao_fazem_a_imagem(celular, monkeypatch, tmp_path):
    # O unboxing (P256 2) não tem rosto: sai como antes, pela foto do anúncio; o andamento sem o formato também.
    _aprovadas(tmp_path, "vovo")
    assert not flow.pede_a_imagem(flow.comecar_producao("2026-11-19", _escolhido_longo(), 1))
    assert not flow.pede_a_imagem(dict(flow.comecar_producao("2026-11-19", _do_formato(), 1), estado="gerando"))
    _duracoes(monkeypatch, celular, estendida=16)
    unboxing = dict(_do_formato(flow.ESTILO_DO_UNBOXING), estilo=flow.ESTILO_DO_UNBOXING, fala="")
    atual = flow.comecar_producao("2026-11-19", unboxing, 1)
    assert not flow.pede_a_imagem(atual)
    assert flow.producao_no_celular(celular, atual) is True
    assert celular.textos_das_imagens == [] and celular.contas_abertas == 1 and "imagem" not in flow.producao()
    assert flow.formatos_recentes() == [flow.ESTILO_DO_UNBOXING] and flow.linha_do_personagem(flow.producao()) == ""


def test_sem_foto_aprovada_o_video_sai_pela_foto_sem_tocar_na_imagem(celular, monkeypatch, tmp_path):
    # Só valem as fotos aprovadas (P259 1): a refeita sem o OK novo não entra, e sem nenhuma o vídeo sai como antes.
    _aprovadas(tmp_path, "vovo")
    flow.marcar_foto("vovo", aprovada_em="")
    _duracoes(monkeypatch, celular, estendida=16)
    flow.comecar_producao("2026-11-19", _do_formato(), 1)
    assert flow.producao_no_celular(celular, flow.producao()) is True
    atual = flow.producao()
    assert atual["imagem"]["motivo"] == flow.SEM_FOTO_APROVADA and celular.textos_das_imagens == []
    assert celular.contas_abertas == 1 and celular.geracoes == 1
    # Na comédia que ficou sem a imagem, a legenda diz que ela fica para outro vídeo (saiu o vendedor).
    assert flow.linha_do_personagem(dict(atual, formato=flow.ESTILO_DA_COMEDIA)).endswith(
        "como antes; a comédia fica para outro vídeo")


# --- A duração e o silêncio decididos vídeo a vídeo (P262) ---

RESPOSTA_DE_8_S = json.dumps({"serve": True, "muda_na_ia": False, "motivo": "", "fala": FALA_PEDIDA,
                              "prompt": "She holds the exact tumbler and talks the whole time.",
                              "cena": "Uma moça vende o copo na cozinha."})
RESPOSTA_DE_16_S = json.dumps({"serve": True, "muda_na_ia": False, "motivo": "", "fala": FALA_PEDIDA,
                               "prompt": "She holds the exact tumbler and talks.", "continuacao": CONTINUACAO,
                               "cena": "Uma moça vende o copo na cozinha."})
RESPOSTA_DO_UNBOXING = json.dumps({"serve": True, "muda_na_ia": False, "motivo": "", "prompt": "Hands open the box.",
                                   "continuacao": "The hands lift the shoe.", "cena": "Mãos abrem a caixa."})


def _ia_do_formato(monkeypatch, formato, pedido):
    """As respostas da IA, na ordem: a escolha do formato (e da duração) e o pedido do vídeo. Os pedidos feitos."""
    pedidos, respostas = [], [formato, pedido]

    async def gerar(texto, imagens=None):
        pedidos.append(texto)
        return respostas.pop(0) if respostas else None

    monkeypatch.setattr(flow.api_gemini, "gerar_texto_gemini", gerar)
    return pedidos


def test_a_ia_escolhe_a_duracao_e_o_maos_e_voz_so_no_video_de_ia_do_dia(monkeypatch):
    # Decisão do Claude a pedido do Rafael (20/11, P262: "para cada vídeo o meu robô decidisse se iria manter, cortar
    # ou fazer 8 seg"): no vídeo de IA do dia e no De IA ✨, a IA escolhe pelo produto o formato, agora também o mãos
    # e voz (P261 1), e a duração: 8 s, que prendem mais, ou 16 s; na dúvida, 8 s.
    do_dia = flow.pedido_do_formato("Copo Térmico Inox", com_unboxing=True, com_maos_e_voz=True, com_duracao=True)
    assert flow.TRECHO_DA_DURACAO.strip() in do_dia and '"duracao": 8 ou 16, "motivo"' in do_dia
    assert '"vendedor", "maos_e_voz" ou "unboxing"' in do_dia and "do vídeo de 16 segundos" not in do_dia
    assert "na dúvida, 8 segundos" in do_dia and "O unboxing e a comédia têm sempre 16 segundos" in do_dia
    # Fora dele (as amostras), o pedido do formato continua o de 16 s, sem a duração e sem o mãos e voz.
    antes = flow.pedido_do_formato("Copo Térmico Inox", com_unboxing=True)
    assert "do vídeo de 16 segundos feito por IA" in antes and "duracao" not in antes and "maos_e_voz" not in antes
    assert '"vendedor" ou "unboxing"' in antes and flow.pedido_do_formato("Copo").count('"vendedor"') == 2
    link = "https://s.shopee.com.br/abc"
    # 8 s do vendedor: um pedido só, sem a continuação, com a pessoa falando do começo ao fim.
    pedidos = _ia_do_formato(monkeypatch, '{"formato": "vendedor", "duracao": 8, "motivo": "se entende num olhar"}',
                             RESPOSTA_DE_8_S)
    escolhido, serve = flow.pedido_para_o_anuncio(link, "Copo Térmico Inox", _jpeg(), longo=True, com_unboxing=True,
                                                  da_producao=True)
    assert serve is True and "continuacao" not in escolhido and escolhido["fala"] == FALA_PEDIDA
    assert escolhido["formato"] == escolhido["estilo"] == flow.ESTILO_DO_VENDEDOR
    assert (escolhido["duracao_pedida"], escolhido["motivo_da_duracao"]) == (8, "se entende num olhar")
    assert "um vídeo de 8 segundos" in pedidos[1] and "fala sem parar do começo ao fim, sem pausa" in pedidos[1]
    assert '"continuacao"' not in pedidos[1] and "depois, calada" not in pedidos[1]
    # 8 s do mãos e voz: só as mãos, com a voz do começo ao fim e a chamada do carrinho laranja.
    pedidos = _ia_do_formato(monkeypatch, '{"formato": "maos e voz", "duracao": "8 segundos", "motivo": "uso simples"}',
                             RESPOSTA_DE_8_S)
    escolhido, _ = flow.pedido_para_o_anuncio(link, "Umidificador de Ar", _jpeg(), longo=True, da_producao=True)
    assert escolhido["formato"] == escolhido["estilo"] == flow.ESTILO_DAS_MAOS_E_VOZ
    assert escolhido["duracao_pedida"] == 8
    assert "só as mãos aparecem" in pedidos[1] and "clica no carrinho laranja" in pedidos[1]
    assert "continuacao" not in escolhido and '"continuacao"' not in pedidos[1]
    # 16 s do vendedor: as duas partes, com a fala do começo ao fim de cada uma, sem o silêncio do meio.
    pedidos = _ia_do_formato(monkeypatch, '{"formato": "vendedor", "duracao": 16, "motivo": "mostrar em uso"}',
                             RESPOSTA_DE_16_S)
    escolhido, _ = flow.pedido_para_o_anuncio(link, "Mop Giratório", _jpeg(), longo=True, da_producao=True)
    assert escolhido["continuacao"] == flow.com_a_diccao(CONTINUACAO) and escolhido["duracao_pedida"] == 16
    assert "sem ficar calada no meio" in pedidos[1] and "depois, calada" not in pedidos[1]
    # O unboxing e a comédia têm sempre 16 s, mesmo com a IA dizendo 8.
    pedidos = _ia_do_formato(monkeypatch, '{"formato": "unboxing", "duracao": 8, "motivo": "pela aparência"}',
                             RESPOSTA_DO_UNBOXING)
    escolhido, _ = flow.pedido_para_o_anuncio(link, "Tênis Casual", _jpeg(), longo=True, com_unboxing=True,
                                              da_producao=True)
    assert (escolhido["formato"], escolhido["duracao_pedida"], escolhido["fala"]) == (flow.ESTILO_DO_UNBOXING, 16, "")
    assert "É um unboxing" in pedidos[1]
    _ia_do_formato(monkeypatch, '{"formato": "comedia", "duracao": 8, "motivo": "situação engraçada"}',
                   RESPOSTA_DE_16_S)
    escolhido, _ = flow.pedido_para_o_anuncio(link, "Copo Térmico Inox", _jpeg(), longo=True, com_comedia=True,
                                              da_producao=True)
    assert escolhido["formato"] == flow.ESTILO_DA_COMEDIA and escolhido["duracao_pedida"] == 16
    assert escolhido["continuacao"] == flow.com_a_diccao(CONTINUACAO)
    # Sem a resposta num JSON, o vendedor de 8 s; o pedido de 8 s sem a fala não vale.
    _ia_do_formato(monkeypatch, "não sei", RESPOSTA_DE_8_S)
    escolhido, _ = flow.pedido_para_o_anuncio(link, "Copo Térmico Inox", _jpeg(), longo=True, da_producao=True)
    assert (escolhido["formato"], escolhido["duracao_pedida"], escolhido["motivo_da_duracao"]) == (
        flow.ESTILO_DO_VENDEDOR, 8, "")
    sem_fala = json.dumps(dict(json.loads(RESPOSTA_DE_8_S), fala=""))
    _ia_do_formato(monkeypatch, '{"formato": "vendedor", "duracao": 8}', sem_fala)
    assert flow.pedido_para_o_anuncio(link, "Copo Térmico Inox", _jpeg(), longo=True, da_producao=True) == (None, None)
    # Nas amostras (sem da_producao), nada muda: o de 16 s de sempre, sem a duração escolhida.
    pedidos = _ia_do_formato(monkeypatch, RESPOSTA_DE_16_S, None)
    escolhido, _ = flow.pedido_para_o_anuncio(link, "Copo Térmico Inox", _jpeg(), longo=True)
    assert "duracao_pedida" not in escolhido and len(pedidos) == 1 and "depois, calada" in pedidos[0]


RESPOSTA_DA_PROPAGANDA = json.dumps({"serve": True, "muda_na_ia": False, "motivo": "",
                                     "prompt": "Premium TV commercial of the exact lamp.", "fala": FALA_DO_LOCUTOR,
                                     "cena": "A luminária acende num quarto escuro."})


def test_a_ia_escolhe_a_propaganda_de_tv_no_video_de_ia_do_dia_sempre_de_8_s(monkeypatch):
    # Escolha do Rafael (21/11, P269 1): a propaganda de TV da amostra (P268 1) é mais um formato que a IA escolhe pelo
    # produto no vídeo de IA do dia e no De IA ✨, sempre de 8 s, com o pedido da amostra e a fala do locutor.
    do_dia = flow.pedido_do_formato("Luminária de Mesa", com_unboxing=True, com_maos_e_voz=True, com_duracao=True,
                                    com_propaganda=True)
    assert '"vendedor", "maos_e_voz", "unboxing" ou "propaganda_tv"' in do_dia
    assert "um comercial de TV de 8 segundos" in do_dia and "locutor em off" in do_dia
    assert "O unboxing e a comédia têm sempre 16 segundos. A propaganda de TV tem sempre 8 segundos." in do_dia
    # Sem ela (as amostras), a IA não recebe a propaganda entre os formatos.
    sem = flow.pedido_do_formato("Luminária de Mesa", com_unboxing=True, com_maos_e_voz=True, com_duracao=True)
    assert "propaganda" not in sem
    link = "https://s.shopee.com.br/abc"
    pedidos = _ia_do_formato(monkeypatch, '{"formato": "propaganda_tv", "duracao": 16, "motivo": "bonito de se ver"}',
                             RESPOSTA_DA_PROPAGANDA)
    escolhido, serve = flow.pedido_para_o_anuncio(link, "Luminária de Mesa", _jpeg(), longo=True, com_unboxing=True,
                                                  da_producao=True)
    assert serve is True and '"propaganda_tv"' in pedidos[0] and "premium TV commercial" in pedidos[1]
    assert escolhido["formato"] == escolhido["estilo"] == flow.ESTILO_DA_PROPAGANDA
    assert escolhido["fala"] == FALA_DO_LOCUTOR and "continuacao" not in escolhido
    # Mesmo com a IA dizendo 16, a propaganda tem 8 s: um Gerar só, sem o Estender.
    assert (escolhido["duracao_pedida"], escolhido["motivo_da_duracao"]) == (8, "bonito de se ver")
    # "Propaganda de TV", do jeito que a IA às vezes escreve, também vale.
    _ia_do_formato(monkeypatch, '{"formato": "Propaganda de TV", "motivo": "cara de comercial"}',
                   RESPOSTA_DA_PROPAGANDA)
    escolhido, _ = flow.pedido_para_o_anuncio(link, "Luminária de Mesa", _jpeg(), longo=True, da_producao=True)
    assert (escolhido["formato"], escolhido["duracao_pedida"]) == (flow.ESTILO_DA_PROPAGANDA, 8)
    # Nas amostras (sem da_producao), a propaganda não está entre os formatos, e a resposta dela fica no vendedor.
    pedidos = _ia_do_formato(monkeypatch, '{"formato": "propaganda_tv", "motivo": "x"}', RESPOSTA_DE_16_S)
    escolhido, _ = flow.pedido_para_o_anuncio(link, "Copo Térmico Inox", _jpeg(), longo=True, com_unboxing=True)
    assert "propaganda" not in pedidos[0] and "premium TV commercial" not in pedidos[1]
    assert escolhido["formato"] == flow.ESTILO_DO_VENDEDOR and "duracao_pedida" not in escolhido


def _escolhido_curto(**extra):
    """O pedido de 8 s que a escolha do robô dá desde a P262: sem a continuação, com a fala, o formato e a duração."""
    return dict(_escolhido(), estilo=flow.ESTILO_DO_VENDEDOR, prompt="A woman holds the exact tumbler and talks.",
                fala=FALA_PEDIDA, cena="Uma moça vende o copo na cozinha.", formato=flow.ESTILO_DO_VENDEDOR,
                duracao_pedida=8, motivo_da_duracao="se entende num olhar", **extra)


def test_producao_de_8_s_gera_uma_vez_sem_estender_e_ouve_a_fala(celular, monkeypatch, capsys):
    # P262: o de 8 s que a IA escolheu é um Gerar só, sem o Estender (24 créditos), com a fala do começo ao fim.
    monkeypatch.setattr(flow.videos, "duracao", lambda caminho, timeout=30: 8.0)
    montagens = _corte_falso(monkeypatch)
    estilos = flow.estilos_recentes()
    # Com 30 créditos, os 16 s não sairiam; os 8 s, sim.
    celular.saldo = 30
    atual = flow.comecar_producao("2026-11-20", _escolhido_curto(), 1)
    assert atual["curta"] is True and "longa" not in atual and "continuacao" not in atual
    assert (atual["fala"], atual["formato"], atual["duracao_pedida"]) == (FALA_PEDIDA, flow.ESTILO_DO_VENDEDOR, 8)
    assert atual["custo"] == 24 and flow.estilos_recentes() == estilos
    # O vendedor de 8 s também começa pela imagem do personagem (P260 1); sem foto aprovada, sai pela foto do anúncio.
    assert flow.pede_a_imagem(atual)
    assert flow.producao_no_celular(celular, atual) is True
    assert celular.geracoes == 1 and celular.extensoes == 0 and celular.toques_proibidos == []
    assert celular.texto == "A woman holds the exact tumbler and talks."
    atual = flow.producao()
    assert atual["estado"] == "baixado" and atual["custo"] == 24 and atual["duracao"] == 8
    assert atual["imagem"]["motivo"] == flow.SEM_FOTO_APROVADA and flow.itens_gerados() == ["456"]
    # A fala vai até perto do fim: nada a cortar, e o vídeo fica inteiro.
    ouvidas = _ouvir(monkeypatch, FALA_PEDIDA)
    assert flow.conferir_a_producao() == "pronto"
    pronto = flow.video_pronto()
    assert pronto["fala_conferida"]["situacao"] == "igual" and montagens == []
    assert pronto["silencio"] == {"decisao": "mantido", "motivo": flow.SEM_SILENCIO, "antes": 8.0, "depois": 8.0,
                                  "cortes": 0}
    assert pronto["arquivo"].endswith("producao_2026-11-20.mp4") and "arquivo_inteiro" not in pronto
    legenda = flow.legenda_da_producao(pronto)
    for trecho in ("Omni 1.2 Flash, 8 s (24 créditos de IA)",
                   "⏱️ 8 s, sem o Estender (a IA escolheu pelo produto: se entende num olhar)",
                   f"🗣️ Fala: {FALA_PEDIDA}", f"👂 Fala no vídeo: igual à pedida ({len(ouvidas)} palavras ouvidas)",
                   "✂️ Sem silêncio para cortar: o vídeo fica inteiro"):
        assert trecho in legenda, trecho
    assert "Estender)" not in legenda and celular.mandados == []
    saida = capsys.readouterr().out
    for privado in ("Copo", "tumbler", "Gelo"):
        assert privado not in saida, privado


# O locutor com mais de 1 s calado entre um plano e outro (P269 1): no vendedor, o corte tiraria esse pedaço.
LOCUTOR_COM_PAUSA = FALA_DO_LOCUTOR_OUVIDA[:5] + [(round(inicio + 1.0, 1), round(fim + 1.0, 1), palavra)
                                                  for inicio, fim, palavra in FALA_DO_LOCUTOR_OUVIDA[5:]]


def _escolhido_da_propaganda(**extra):
    """O pedido da propaganda de TV que a escolha do robô dá desde a P269 1: de 8 s, com a fala do locutor."""
    return dict(_escolhido(), estilo=flow.ESTILO_DA_PROPAGANDA, prompt="Premium TV commercial of the exact tumbler.",
                fala=FALA_DO_LOCUTOR, cena="O copo gira devagar num estúdio escuro.", formato=flow.ESTILO_DA_PROPAGANDA,
                duracao_pedida=8, motivo_da_duracao="bonito de se ver", **extra)


SO_O_PRODUTO_NA_PROPAGANDA = '{"personagem": "nenhum", "acao": "", "cena": ""}'
NINGUEM_NA_PROPAGANDA = '{"quem": "nenhum", "veste": false, "acao": "", "cena": ""}'


def test_producao_da_propaganda_so_com_o_produto_gera_uma_vez_pela_foto_e_fica_inteira(celular, monkeypatch, tmp_path,
                                                                                     capsys):
    # Escolha do Rafael (21/11, P269 1): a propaganda de TV é de 8 s, um Gerar só (24 créditos), e fica sempre
    # inteira: a pausa entre os planos e o produto no fim, depois da última frase do locutor, são o comercial (decisão
    # do Claude pela P262). Desde a P278 1 (22/11), a IA escolhe pelo produto se ela mostra um personagem: quando
    # quer só o produto, nenhuma imagem é feita, e o vídeo sai pela foto do anúncio.
    _aprovadas(tmp_path, "vovo")
    pedidos = _ia_da_imagem(monkeypatch, [NINGUEM_NA_PROPAGANDA])
    monkeypatch.setattr(flow.videos, "duracao", lambda caminho, timeout=30: 8.0)
    montagens = _corte_falso(monkeypatch)
    estilos = flow.estilos_recentes()
    atual = flow.comecar_producao("2026-11-22", _escolhido_da_propaganda(), 1)
    assert atual["curta"] is True and "longa" not in atual and "continuacao" not in atual
    assert (atual["formato"], atual["estilo"], atual["duracao_pedida"]) == (
        flow.ESTILO_DA_PROPAGANDA, flow.ESTILO_DA_PROPAGANDA, 8)
    assert atual["custo"] == 24 and flow.estilos_recentes() == estilos
    assert flow.pede_a_imagem(atual)
    assert flow.producao_no_celular(celular, atual) is True
    # Quem usa o produto pode ser ninguém: o comercial fica melhor só com ele.
    assert '"nenhum"' in pedidos[0][0] and celular.fotos_das_imagens == []
    assert celular.geracoes == 1 and celular.extensoes == 0 and celular.toques_proibidos == []
    assert celular.texto == "Premium TV commercial of the exact tumbler."
    atual = flow.producao()
    assert atual["estado"] == "baixado" and "foto_do_video" not in atual and "personagem" not in atual
    assert atual["imagem"]["estado"] == "sem" and atual["imagem"]["motivo"] == flow.SO_O_PRODUTO
    assert flow.formatos_recentes()[-1] == flow.ESTILO_DA_PROPAGANDA
    monkeypatch.setattr(flow.videos, "palavras_faladas", lambda caminho: LOCUTOR_COM_PAUSA)
    assert flow.conferir_a_producao() == "pronto"
    pronto = flow.video_pronto()
    assert pronto["fala_conferida"]["situacao"] == "igual"
    assert pronto["silencio"] == {"decisao": "mantido", "motivo": flow.PROPAGANDA_INTEIRA, "antes": 8.0,
                                  "depois": 8.0, "cortes": 0}
    assert montagens == [] and "arquivo_inteiro" not in pronto
    assert pronto["arquivo"].endswith("producao_2026-11-22.mp4")
    # Sem ser a propaganda, a mesma fala teria o silêncio do meio cortado.
    assert flow.decidir_o_silencio(pronto["arquivo"], LOCUTOR_COM_PAUSA)["decisao"] == "cortado" and montagens
    legenda = flow.legenda_da_producao(pronto)
    for trecho in ("Omni 1.2 Flash, 8 s (24 créditos de IA)", f"🎭 Estilo: {flow.ESTILOS[flow.ESTILO_DA_PROPAGANDA]}",
                   "⏱️ 8 s, sem o Estender (a propaganda de TV tem sempre 8 s)", f"🎙️ Locutor: {FALA_DO_LOCUTOR}",
                   "✂️ Propaganda de TV: o vídeo fica inteiro, sem cortar o silêncio",
                   "👤 Sem personagem: a IA escolheu mostrar só o produto neste comercial (pela foto do anúncio)"):
        assert trecho in legenda, trecho
    assert "🗣️ Fala:" not in legenda and celular.mandados == []
    saida = capsys.readouterr().out
    for privado in ("Copo", "tumbler", "quarto"):
        assert privado not in saida, privado


def test_producao_da_propaganda_com_personagem_sai_da_imagem_dele_com_a_fala_curta(celular, monkeypatch, tmp_path):
    # Escolha do Rafael (22/11, P278 1, depois da amostra nº 11): na propaganda do robô, a IA escolhe pelo produto se
    # o comercial mostra um dos personagens; com ele, o vídeo sai da imagem dele com o produto, no quadro de um
    # comercial, e o pedido escrito pela imagem é o da propaganda, com o personagem sem falar e o locutor curto. Desde
    # a P433 1, a produção sorteia uma pessoa nova (o teste abaixo); o caminho do personagem fixo segue sem ela.
    monkeypatch.setattr(flow, "PESSOA_NOVA_NA_PRODUCAO", False)
    _aprovadas(tmp_path, "vovo")
    pedidos = _ia_da_imagem(monkeypatch, [ESCOLHA_DA_VOVO, IMAGEM_CONFIRMADA, PEDIDO_DA_PROPAGANDA_DA_VOVO])
    galeria = _galeria(monkeypatch)
    monkeypatch.setattr(flow.videos, "duracao", lambda caminho, timeout=30: 8.0)
    # A vez do pedido de hoje (P387 1): o pedido escrito pela imagem vai como está.
    flow.guardar(vez_do_pedido=flow.PEDIDO_DE_HOJE)
    atual = flow.comecar_producao("2026-11-22", _escolhido_da_propaganda(), 1)
    assert flow.pede_a_imagem(atual)
    assert flow.producao_no_celular(celular, atual) is True
    escolha, _conferencia, pela_imagem = pedidos
    assert flow.TRECHO_DO_SO_O_PRODUTO in escolha[0] and flow.TRECHO_DA_PROPAGANDA_NO_PERSONAGEM in escolha[0]
    for trecho in ("A pessoa da imagem é a atriz ou o ator do comercial", "mas não fala",
                   f"2 frases curtas com até {flow.PALAVRAS_DO_LOCUTOR_CURTO} palavras ao todo",
                   "the person from the first frame acts without speaking"):
        assert trecho in pela_imagem[0], trecho
    assert celular.fotos_das_imagens == [True] and celular.geracoes == 1 and celular.extensoes == 0
    assert celular.texto == flow.prompt_da_propaganda("Premium TV commercial: the grandma from the first frame uses "
                                                      "the lamp without speaking.", com_pessoa=True)
    # O vídeo sai da imagem do personagem, e não da foto do anúncio.
    assert galeria[-1].endswith("producao_2026-11-22_imagem.jpg")
    atual = flow.producao()
    assert (atual["personagem"], atual["imagem"]["estado"], atual["estilo"]) == (
        "vovo", "feita", flow.ESTILO_DA_PROPAGANDA)
    assert atual["fala"] == FALA_DO_LOCUTOR and atual["formato"] == flow.ESTILO_DA_PROPAGANDA
    monkeypatch.setattr(flow.videos, "palavras_faladas", lambda caminho: FALA_DO_LOCUTOR_OUVIDA)
    assert flow.conferir_a_producao() == "pronto"
    pronto = flow.video_pronto()
    assert pronto["silencio"]["motivo"] == flow.PROPAGANDA_INTEIRA
    assert "👤 Personagem: Vovó" in flow.legenda_da_producao(pronto)


PESSOA_DO_TESTE = {"sexo": "mulher", "idade": "de uns 45 anos", "corpo": "gorda", "pele": "de pele negra",
                   "cabelo": "de cabelo preto cacheado", "aparencia": "de aparência comum, de gente do dia a dia",
                   "jeito": "alegre",
                   "descricao": "mulher de uns 45 anos, gorda, de pele negra, de cabelo preto cacheado, de aparência "
                                "comum, de gente do dia a dia, de jeito alegre",
                   "ingles": "a 45-year-old Brazilian woman with dark brown skin, curly black hair, a plus-size, "
                             "overweight body, an ordinary everyday look (not a model) and a cheerful smile"}


def test_o_pedido_para_o_anuncio_leva_o_roteiro_sorteado_e_volta_com_a_luz_da_ia(monkeypatch):
    # O Rafael (25/12/2026, 12h45): os vídeos de IA saíam todos no mesmo padrão.
    pedidos = []

    async def gerar(prompt, imagens=None):
        pedidos.append(prompt)
        return json.dumps({"serve": True, "muda_na_ia": False, "letras_no_produto": "", "marca": "", "motivo": "",
                           "prompt": "Macro of the lamp switch, then the whole lamp.", "fala": FALA_DO_LOCUTOR, "cena": "c",
                           "luz": "clara"})
    monkeypatch.setattr(flow.api_gemini, "gerar_texto_gemini", gerar)
    sorteado = {"roteiro": "de_perto", "luzes": ["noite", "clara"], "voz": "homem_grave", "trilha": "piano"}
    escolhido, serve = flow.pedido_para_o_anuncio("https://s/1", "Luminária", _jpeg(), longo=True, da_producao=True, propaganda=True,
                                                  variacao=sorteado)
    assert serve is True and flow.roteiros_do_flow.ROTEIROS["de_perto"]["foto"] in pedidos[0]
    assert escolhido["variacao"] == {"roteiro": "de_perto", "luz": "clara", "voz": "homem_grave", "trilha": "piano"}
    assert escolhido["prompt"].startswith("Macro of the lamp switch, then the whole lamp. Extreme close-ups of the product")
    for trecho in ("bright airy daylight", "deep warm male voice", "gentle warm piano", f'"{FALA_DO_LOCUTOR}"', "No text"):
        assert trecho in escolhido["prompt"], trecho
    # O de sempre: o pedido de antes, letra por letra, e o fim de antes.
    escolhido, _serve = flow.pedido_para_o_anuncio("https://s/1", "Luminária", _jpeg(), longo=True, da_producao=True, propaganda=True,
                                                   variacao={"roteiro": flow.roteiros_do_flow.DE_SEMPRE})
    assert pedidos[1] == flow.PEDIDO_DA_PROPAGANDA.format(nome="Luminária", evitar="", proibidos=flow.trecho_dos_proibidos())
    assert flow.PLANOS_DO_PRODUTO in escolhido["prompt"] and escolhido["variacao"] == {"roteiro": "de_sempre"}
    # As amostras, sem sorteio.
    assert "variacao" not in flow.pedido_para_o_anuncio("https://s/1", "Luminária", _jpeg(), propaganda=True)[0]


def test_amostras_dos_roteiros_vao_so_aos_casos_sem_o_celular_e_sem_credito(monkeypatch, capsys, tmp_path):
    import robo_shopee_video as robo
    monkeypatch.setattr(flow.casos_robo, "PASTA", str(tmp_path / "casos"))
    bons = [{"item": str(n), "link": f"https://s/{n}", "nome": f"Produto {n}", "imagem": f"https://f/{n}.jpg"} for n in range(9)]
    monkeypatch.setattr(robo, "ofertas_para_o_video_de_ia", lambda agora=None: (bons, "os em alta"))
    monkeypatch.setattr(robo, "candidatos_do_video_de_ia", lambda ofertas, postados, fora=(): (list(ofertas), {}))
    monkeypatch.setattr(robo, "foto_do_anuncio", lambda endereco: _jpeg())
    pedidos = []

    def pedir(link, nome, foto, **campos):
        pedidos.append((nome, campos["variacao"]["roteiro"]))
        # O 2º produto não serve: o roteiro dele fica com o seguinte.
        return (None, False) if nome == "Produto 1" else ({"nome": nome, "foto": foto, "prompt": "p", "fala": "f", "cena": "c",
                                                          "variacao": campos["variacao"]}, True)
    monkeypatch.setattr(flow, "pedido_para_o_anuncio", pedir)
    assert flow.main(["roteiros"]) == 0
    saida = capsys.readouterr().out
    assert saida == "Roteiros: 5 de 5 pedidos nos casos, para o Claude\n"
    assert [nome for nome, _roteiro in pedidos] == [f"Produto {n}" for n in range(6)] and pedidos[1][1] == pedidos[2][1]
    (caso,) = (tmp_path / "casos").iterdir()
    feitos = json.loads((caso / "roteiros.json").read_text(encoding="utf-8"))
    assert {feito["variacao"]["roteiro"] for feito in feitos} == set(flow.roteiros_do_flow.ROTEIROS) - {"de_sempre"}
    assert len(list(caso.glob("foto_*.jpg"))) == 5 and flow.fotos_recusadas() == [] and flow.variacoes_recentes() == []


def test_producao_com_um_roteiro_novo_leva_a_luz_a_imagem_e_os_planos_ao_pedido(celular, monkeypatch):
    escolha = '{"quem": "qualquer", "veste": false, "acao": "holding the lamp", "cena": "in a cozy living room"}'
    pedidos = _ia_da_imagem(monkeypatch, [escolha, IMAGEM_CONFIRMADA, PEDIDO_DA_PROPAGANDA_DA_VOVO])
    _galeria(monkeypatch)
    monkeypatch.setattr(flow.videos, "duracao", lambda caminho, timeout=30: 8.0)
    monkeypatch.setattr(flow, "sortear_a_pessoa", lambda aleatorio=None, sexo="": dict(PESSOA_DO_TESTE))
    flow.guardar(vez_do_pedido=flow.PEDIDO_DE_HOJE)
    variacao = {"roteiro": "sem_corte", "luz": "noite", "voz": "mulher_animada", "trilha": "bossa"}
    atual = flow.comecar_producao("2026-12-31", _escolhido_da_propaganda(variacao=variacao), 1)
    assert atual["variacao"] == variacao and flow.variacoes_recentes() == []
    assert flow.producao_no_celular(celular, atual) is True
    # A luz já na imagem, que é o primeiro quadro; os planos no pedido à IA; a voz e a trilha no pedido ao Flow.
    assert "in a cozy living room, cozy evening, warm lamps, cinematic lighting" in celular.textos_das_imagens[0]
    assert flow.roteiros_do_flow.ROTEIROS["sem_corte"]["pessoa"] in pedidos[2][0] and flow.FIM_DO_PRODUTO not in pedidos[2][0]
    for trecho in ("One continuous take, no cuts", "young cheerful female voice", "mellow bossa nova guitar", "keeps lips closed"):
        assert trecho in celular.texto, trecho
    # Gerado, ele não volta nos três seguintes, e o aviso diz qual foi.
    assert flow.variacoes_recentes() == [variacao] and flow.sortear_a_variacao()["roteiro"] != "sem_corte"
    assert "🎬 Roteiro: um plano só, sem corte (noite aconchegante, mulher animada, bossa nova)" in flow.legenda_da_producao(flow.producao())


@pytest.mark.parametrize("certo", [True, False])
def test_producao_pelo_storyboard_do_reel_e_sem_ele_certo_pela_foto_do_anuncio(celular, monkeypatch, certo):
    # O roteiro do Reel no sorteio (roteiros_do_flow.STORYBOARD_NO_SORTEIO): o vídeo sai da imagem com as cenas; quando a IA não a
    # confirma, ele não se perde: sai pela foto do anúncio, com o roteiro de sempre.
    monkeypatch.setattr(flow, "sortear_a_pessoa", lambda aleatorio=None, sexo="": dict(PESSOA_DO_TESTE, sexo=sexo))
    monkeypatch.setattr(flow.videos, "duracao", lambda caminho, timeout=30: 8.0)
    flow.guardar(vez_do_pedido=flow.PEDIDO_DE_HOJE)
    do_reel = {"roteiro": flow.roteiros_do_flow.STORYBOARD}
    errado = STORYBOARD_CERTO.replace('"mesmo_produto": true', '"mesmo_produto": false')
    respostas = [QUEM_VESTE, json.dumps(CENAS_DO_STORYBOARD)] + ([STORYBOARD_CERTO] if certo else [errado, errado])
    quantas, pedidos = len(respostas), _ia_da_imagem(monkeypatch, respostas)
    assert flow.producao_no_celular(celular, flow.comecar_producao("2026-12-31", _escolhido_da_propaganda(variacao=do_reel), 1)) is True
    atual = flow.producao()
    assert len(pedidos) == quantas and celular.geracoes == 1 and flow.variacoes_recentes() == [do_reel]
    if certo:
        assert atual["foto_do_video"].endswith("producao_2026-12-31_storyboard.jpg") and atual["imagem"]["storyboard"] == 6
        # O pedido já conta as cenas: fica fora da medição do JSON, e a vez dele não anda.
        assert "The reference image is its storyboard" in celular.texto and "pedido" not in atual
    else:
        assert atual["imagem"]["estado"] == "sem" and "foto_do_video" not in atual and atual["pedido"] == flow.PEDIDO_DE_HOJE
        assert celular.texto == "Premium TV commercial of the exact tumbler."


def test_producao_da_propaganda_sorteia_uma_pessoa_nova_pela_descricao(celular, monkeypatch, tmp_path):
    # Escolha do Rafael (20/12, P433 1): na propaganda do robô, a pessoa de cada vídeo é nova, sorteada pelo servidor,
    # sem as fotos aprovadas dos personagens (nenhuma aqui): a imagem sai da foto do anúncio (a única referência do
    # modo Imagem) e da descrição dela, a conferência olha o produto e se a pessoa combina com a sorteada, e o pedido
    # do vídeo fala da pessoa da imagem.
    escolha = '{"quem": "qualquer", "veste": false, "acao": "holding the lamp", "cena": "in a cozy living room"}'
    pedidos = _ia_da_imagem(monkeypatch, [escolha, IMAGEM_CONFIRMADA, PEDIDO_DA_PROPAGANDA_DA_VOVO])
    galeria = _galeria(monkeypatch)
    monkeypatch.setattr(flow.videos, "duracao", lambda caminho, timeout=30: 8.0)
    monkeypatch.setattr(flow, "sortear_a_pessoa", lambda aleatorio=None, sexo="": dict(PESSOA_DO_TESTE))
    flow.guardar(vez_do_pedido=flow.PEDIDO_DE_HOJE)
    atual = flow.comecar_producao("2026-11-22", _escolhido_da_propaganda(), 1)
    assert flow.producao_no_celular(celular, atual) is True
    na_escolha, na_conferencia, pela_imagem = pedidos
    # Quem usa o produto vem antes do sorteio (25/12/2026): a IA ainda não sabe quem vai aparecer.
    assert na_escolha[0] == flow.PEDIDO_DE_QUEM_USA.format(nome=atual["nome"]) and na_escolha[1] == 1
    # A conferência vê só a imagem feita e a foto do anúncio, com a pessoa pedida no texto.
    assert f"A pessoa pedida: {PESSOA_DO_TESTE['descricao']}." in na_conferencia[0] and na_conferencia[1] == 2
    assert f"a pessoa da imagem ({PESSOA_DO_TESTE['descricao']})" in pela_imagem[0]
    assert celular.textos_das_imagens == [flow.PEDIDO_DA_IMAGEM_DA_PESSOA_SORTEADA.format(
        pessoa=PESSOA_DO_TESTE["ingles"], acao="holding the lamp", cena="in a cozy living room", no_corpo="")]
    assert flow.FIM_DO_PRODUTO in pela_imagem[0] and flow.PLANOS_DO_PRODUTO in celular.texto
    # A referência na galeria é a própria foto do anúncio, sem a foto de um personagem ao lado.
    referencia = next(foto for foto in galeria if foto.endswith("producao_2026-11-22_referencia.jpg"))
    with open(atual["foto"], "rb") as arquivo:
        assert open(referencia, "rb").read() == flow.jpeg_sem_metadados(arquivo.read())
    assert galeria[-1].endswith("producao_2026-11-22_imagem.jpg")
    atual = flow.producao()
    assert (atual["personagem"], atual["imagem"]["estado"], atual["imagem"]["pessoa"]) == (
        flow.PESSOA_SORTEADA, "feita", PESSOA_DO_TESTE["descricao"])
    monkeypatch.setattr(flow.videos, "palavras_faladas", lambda caminho: FALA_DO_LOCUTOR_OUVIDA)
    assert flow.conferir_a_producao() == "pronto"
    assert f"👤 Pessoa sorteada: {PESSOA_DO_TESTE['descricao']}" in flow.legenda_da_producao(flow.video_pronto())


def test_pessoa_sorteada_de_todo_tipo_com_o_grisalho_so_depois_dos_45():
    # P433 1: de todo tipo de gente, homem e mulher, de todas as idades, corpos e peles; o grisalho só a partir de
    # IDADE_DO_GRISALHO, e a cabeça raspada sem a cor do cabelo.
    import random
    sorte = random.Random(7)
    pessoas = [flow.sortear_a_pessoa(sorte) for _ in range(600)]
    assert {p["sexo"] for p in pessoas} == {"homem", "mulher"}
    assert {p["idade"] for p in pessoas} == {idade for idade, _anos in flow.IDADES}
    assert {p["pele"] for p in pessoas} == {pele for pele, _ingles in flow.PELES}
    assert {p["corpo"] for p in pessoas if p["sexo"] == "mulher"} == {corpo[1] for corpo in flow.CORPOS}
    anos = dict(flow.IDADES)
    assert all(anos[p["idade"]] >= flow.IDADE_DO_GRISALHO for p in pessoas if "grisalho" in p["cabelo"])
    assert any("grisalho" in p["cabelo"] for p in pessoas)
    raspadas = [p for p in pessoas if p["cabelo"] == flow.RASPADA[0]]
    assert raspadas and all(flow.RASPADA[1] in p["ingles"] for p in raspadas)
    assert all(p["descricao"].startswith(p["sexo"]) and p["ingles"].startswith("a ") for p in pessoas)


VESTIDO = "Vestido Longo de Alcinha com Fenda Moda Praia Verão"
VESTINDO = "wearing the long dress, walking slowly by the sea"
NA_PRAIA = "on a sunny beach deck"


def _quem_usa(quem="qualquer", veste=True, acao=VESTINDO, cena=NA_PRAIA):
    return json.dumps({"quem": quem, "veste": veste, "acao": acao, "cena": cena})


DO_ESPELHO = json.dumps(dict(json.loads(_quem_usa("mulher")), espelho=True))


@pytest.mark.parametrize("resposta, espelho", [(DO_ESPELHO, True), (_quem_usa("mulher"), False)])
def test_producao_do_que_se_veste_pode_ser_a_pessoa_se_filmando_no_espelho(celular, monkeypatch, resposta, espelho):
    # Aula 78 do curso 26 (26/12/2026). Os óculos e o boné, que o celular taparia, seguem no roteiro sorteado.
    pedidos = _ia_da_imagem(monkeypatch, [resposta, IMAGEM_CONFIRMADA, PEDIDO_DA_PROPAGANDA_DA_VOVO])
    _galeria(monkeypatch)
    monkeypatch.setattr(flow.videos, "duracao", lambda caminho, timeout=30: 8.0)
    monkeypatch.setattr(flow.roteiros_do_flow, "ESPELHO_NO_SORTEIO", True)
    monkeypatch.setattr(flow.roteiros_do_flow, "UMA_VEZ_EM", 1)
    flow.guardar(vez_do_pedido=flow.PEDIDO_DE_HOJE)
    sorteada = {"roteiro": "sem_corte", "luz": "noite", "voz": "homem_grave", "trilha": "bossa"}
    atual = flow.comecar_producao("2026-12-30", dict(_escolhido_da_propaganda(variacao=sorteada), nome=VESTIDO), 1)
    assert flow.producao_no_celular(celular, atual) is True
    (imagem,), conferencia, variacao = celular.textos_das_imagens, pedidos[1][0], flow.producao()["variacao"]
    assert ("full-length mirror" in imagem) == (flow.CONFERE_NO_ESPELHO in conferencia) == espelho
    assert flow.variacoes_recentes() == [variacao] and (variacao == sorteada) != espelho
    if espelho:
        assert "covers the face" in imagem and "Brazilian woman" in imagem and VESTINDO not in imagem
        assert flow.roteiros_do_flow.CELULAR_NO_ROSTO in celular.texto and "female voice" in celular.texto
        assert "se filmando no espelho" in flow.legenda_da_producao(flow.producao())


def test_amostra_do_espelho_so_com_produto_que_se_mostra_nele(celular, monkeypatch):
    fora, escolhido = [], dict(_escolhido_da_propaganda(), nome=VESTIDO, item="77", valor=9.0, origem="as suas lojas", posicao=2)

    def escolher(ja_feitas, serve=None):
        fora.append(serve(dict(escolhido)))
        return dict(escolhido) if fora[-1] else None
    monkeypatch.setattr(flow.storyboard_do_flow, "escolher", escolher)
    monkeypatch.setattr(flow.videos, "palavras_faladas", lambda caminho: FALA_DO_LOCUTOR_OUVIDA)
    _duracoes(monkeypatch, celular, estendida=8)
    _galeria(monkeypatch)
    _ia_da_imagem(monkeypatch, [_quem_usa("mulher")])
    assert flow.main(["amostra", "--tv", "--espelho"]) == 1 and fora == [False] and celular.geracoes == 0
    _ia_da_imagem(monkeypatch, [DO_ESPELHO, DO_ESPELHO, IMAGEM_CONFIRMADA, PEDIDO_DA_PROPAGANDA_DA_VOVO])
    assert flow.main(["amostra", "--tv", "--espelho"]) == 0 and fora == [False, True]
    atual = flow.amostra_guardada()
    assert atual["variacao"]["roteiro"] == flow.roteiros_do_flow.ESPELHO and atual["variacao"]["voz"].startswith("mulher")
    (_caminho, legenda), = celular.mandados
    assert "se filmando no espelho" in legenda and celular.geracoes == 1
    assert flow.main(["amostra", "--tv", "--espelho", "--storyboard"]) == 2


def _um_campeao(monkeypatch, celular, respostas):
    """A escolha do campeão, o vídeo ouvido e as respostas da IA; devolve os pedidos à escolha."""
    pedidos = []
    escolhido = dict(_escolhido_da_propaganda(), nome=VESTIDO, item="77", valor=9.0, origem="os campeões dos vídeos", posicao=2)

    def escolher(fora=(), serve=None, campeao=0, variacao=None):
        pedidos.append((list(fora), campeao, variacao["roteiro"]))
        return dict(escolhido, **({} if flow.roteiros_do_flow.no_espelho(variacao) else {"variacao": dict(variacao, luz="manha")})) \
            if serve is None or serve(dict(escolhido)) else None
    def guardar(*_dados, **_opcoes):
        pasta = os.path.join(flow.casos_robo.PASTA, f"caso_{len(pedidos)}")
        os.makedirs(pasta, exist_ok=True)
        return pasta
    monkeypatch.setattr(flow.storyboard_do_flow, "escolher", escolher)
    monkeypatch.setattr(flow.casos_robo, "guardar", guardar)
    monkeypatch.setattr(flow.videos, "palavras_faladas", lambda caminho: FALA_DO_LOCUTOR_OUVIDA)
    _duracoes(monkeypatch, celular, estendida=8)
    _galeria(monkeypatch)
    _ia_da_imagem(monkeypatch, respostas)
    return pedidos


def test_video_de_ia_de_um_campeao_vai_num_caso_ao_claude_e_nao_ao_rafael(celular, monkeypatch, capsys):
    # O estoque dos campeões para quando a conta volta (26/12/2026): o Claude edita cada um antes de ele ir ao Rafael.
    pedidos = _um_campeao(monkeypatch, celular, [_quem_usa("mulher"), IMAGEM_CONFIRMADA, PEDIDO_DA_PROPAGANDA_DA_VOVO])
    monkeypatch.setattr(flow, "sortear_a_variacao", lambda: {"roteiro": "sem_corte", "voz": "homem_grave", "trilha": "bossa"})
    assert flow.main(["amostra", "--tv", "--campeao=2"]) == 0
    assert pedidos == [([], 2, "sem_corte")] and celular.geracoes == 1 and celular.mandados == celular.fotos == []
    pasta = os.path.join(flow.casos_robo.PASTA, "caso_1")
    assert set(os.listdir(pasta)) == {"video.mp4", "foto.jpg", "imagem.jpg", "amostra.json"}
    dados = json.load(open(os.path.join(pasta, "amostra.json"), encoding="utf-8"))
    assert (dados["nome"], dados["variacao"]["roteiro"], dados["fala_ouvida"]["situacao"]) == (VESTIDO, "sem_corte", "igual")
    # O roteiro entra nos lembrados, o produto não sai das amostras, e o log não diz qual é.
    assert flow.variacoes_recentes()[-1]["roteiro"] == "sem_corte" and flow.amostras_feitas() == []
    saida = capsys.readouterr().out
    assert "nos casos, para o Claude editar" in saida and "Vestido" not in saida
    # O que a rodada não acabou de entregar continua indo ao Claude.
    flow.marcar_amostra(estado="baixado")
    assert flow.main(["amostra"]) == 0 and celular.geracoes == 1 and celular.mandados == []


def test_campeao_se_filmando_no_espelho(celular, monkeypatch, capsys):
    pedidos = _um_campeao(monkeypatch, celular, [_quem_usa("mulher")])
    assert flow.main(["amostra", "--tv", "--espelho", "--campeao=1"]) == 1 and celular.geracoes == 0
    assert "nenhum produto serviu agora para o campeão pedido" in capsys.readouterr().out
    _um_campeao(monkeypatch, celular, [DO_ESPELHO, DO_ESPELHO, IMAGEM_CONFIRMADA, PEDIDO_DA_PROPAGANDA_DA_VOVO])
    assert flow.main(["amostra", "--tv", "--espelho", "--campeao=1"]) == 0
    assert pedidos == [([], 1, flow.roteiros_do_flow.ESPELHO)] and celular.mandados == []
    assert flow.amostra_guardada()["variacao"]["roteiro"] == flow.roteiros_do_flow.ESPELHO
    for errado in (["--campeao=1"], ["--tv", "--campeao=0"], ["--tv", "--campeao=1", "--pessoa"], ["--tv", "--campeao=1", "--mesmo"],
                   ["--tv", "--campeao=x"]):
        assert flow.main(["amostra", *errado]) == 2, errado


def test_campeao_com_o_roteiro_do_reel_sorteado_sai_da_imagem_das_cenas(celular, monkeypatch):
    _um_campeao(monkeypatch, celular, [QUEM_VESTE, json.dumps(CENAS_DO_STORYBOARD), STORYBOARD_CERTO])
    monkeypatch.setattr(flow, "sortear_a_variacao", lambda: {"roteiro": flow.roteiros_do_flow.STORYBOARD})
    assert flow.main(["amostra", "--tv", "--campeao=1"]) == 0 and celular.mandados == []
    assert flow.amostra_guardada()["com_storyboard"] and "6 panels" in celular.texto


def test_no_vestido_quem_aparece_e_uma_mulher_com_ele_no_corpo_ate_o_fim(celular, monkeypatch):
    # O Rafael (25/12/2026), com a propaganda de um vestido na mão de um homem: "se é um vestido quem deveria estar no
    # vídeo era uma mulher, vc não concorda?". O sexo saía no sorteio, sem olhar o produto; e o vestido ainda mudava de
    # decote entre os planos e acabava no cabide, solto no ar.
    pedidos = _ia_da_imagem(monkeypatch, [_quem_usa(), IMAGEM_CONFIRMADA, PEDIDO_DA_PROPAGANDA_DA_VOVO])
    _galeria(monkeypatch)
    monkeypatch.setattr(flow.videos, "duracao", lambda caminho, timeout=30: 8.0)
    sorteios, sortear = [], flow.sortear_a_pessoa

    def anotar(aleatorio=None, sexo=""):
        sorteios.append(sexo)
        return sortear(aleatorio, sexo)
    monkeypatch.setattr(flow, "sortear_a_pessoa", anotar)
    flow.guardar(vez_do_pedido=flow.PEDIDO_DE_HOJE)
    atual = flow.comecar_producao("2026-12-30", dict(_escolhido_da_propaganda(), nome=VESTIDO), 1)
    assert flow.producao_no_celular(celular, atual) is True
    assert sorteios == [flow.MULHER] and flow.producao()["imagem"]["pessoa"].startswith("mulher")
    (imagem,), pelo_video = celular.textos_das_imagens, pedidos[2][0]
    assert VESTINDO in imagem and flow.IMAGEM_NO_CORPO in imagem and "Brazilian woman" in imagem
    assert flow.CONFERE_NO_CORPO in pedidos[1][0]
    assert flow.FIM_NO_CORPO in pelo_video and flow.CADA_PLANO_NO_CORPO in pelo_video and flow.FIM_DO_PRODUTO not in pelo_video
    assert flow.PLANOS_NO_CORPO in celular.texto and flow.PLANOS_DO_PRODUTO not in celular.texto


@pytest.mark.parametrize("nome, quem", [
    (VESTIDO, "mulher"), ("Kit 3 Calcinhas de Algodão", "mulher"), ("Tênis Casual Feminino", "mulher"), ("Kit 10 Cuecas Boxer", "homem"),
    ("Bermuda Masculina Tactel", "homem"), ("Tênis Masculino e Feminino Unissex", ""), ("Luminária de Mesa", ""),
    ("Vestido Infantil Festa Menina", "nenhum"), ("Mochila Escolar", "nenhum"), ("Body Recém-Nascido", "nenhum"), ("Bolsa Maternidade", ""), ("Air Fryer 5 Litros", ""), ("Mulherão Caneca", "")])
def test_o_nome_do_anuncio_diz_para_quem_ele_e(nome, quem):
    assert flow.sexo_pelo_nome(nome) == quem


def test_quem_usa_o_produto_pela_ia_quando_o_nome_nao_diz(monkeypatch):
    respostas = [_quem_usa("Homem"), _quem_usa("homem", acao="holding the shirt on a hanger"), _quem_usa("qualquer", False, "using the lamp"),
                 _quem_usa("nenhum"), _quem_usa("nenhum"), _quem_usa("alguém"), _quem_usa("mulher", acao=""), "não sei"]
    _ia_da_imagem(monkeypatch, respostas)

    def quem_usa(nome="Camisa Polo", **campos):
        return flow.quem_usa_o_produto(nome, _jpeg(), **campos)
    assert quem_usa() == {"quem": "homem", "veste": True, "acao": VESTINDO, "cena": NA_PRAIA}
    # A roupa na mão ou no cabide vira a roupa no corpo.
    assert "holding" not in quem_usa()["acao"] and quem_usa("Luminária")["quem"] == flow.QUALQUER_UM
    # Só com o produto: na propaganda do robô; na amostra com pessoa, não vale.
    assert quem_usa(so_o_produto=True) == {"quem": flow.NENHUM_PERSONAGEM} and quem_usa() is None
    assert quem_usa() is None and quem_usa() is None and quem_usa() is None


def test_o_de_crianca_vai_so_com_o_produto(monkeypatch):
    # Criança não aparece nos vídeos: nem com a IA pedindo uma mulher.
    _ia_da_imagem(monkeypatch, [_quem_usa("mulher"), _quem_usa("mulher")])
    assert flow.quem_usa_o_produto("Macacão de Bebê", _jpeg(), so_o_produto=True) == {"quem": flow.NENHUM_PERSONAGEM}
    assert flow.quem_usa_o_produto("Macacão de Bebê", _jpeg()) is None


def test_o_sorteio_com_o_sexo_certo_continua_de_todo_tipo_de_gente():
    import random
    sorte = random.Random(3)
    pessoas = [flow.sortear_a_pessoa(sorte, flow.MULHER) for _ in range(300)]
    assert {p["sexo"] for p in pessoas} == {"mulher"} and len({p["idade"] for p in pessoas}) == len(flow.IDADES)
    assert {p["corpo"] for p in pessoas} == {corpo[1] for corpo in flow.CORPOS}


def test_a_fala_vazia_de_comercial_e_pedida_de_novo(monkeypatch, tmp_path):
    # A fala da propaganda do vestido (25/12/2026): quem ouve não sabe o que é, e coleção não havia.
    vazia = "Sinta a leveza de cada momento e sinta o toque do puro conforto. Descubra a nova coleção."
    assert flow.fala_vazia(vazia) and not flow.fala_vazia("Vestido soltinho, de alcinha, para o calor. Garanta o seu.")
    imagem = tmp_path / "imagem.jpg"
    imagem.write_bytes(_jpeg())

    def pedir(*falas):
        pedidos = _ia_da_imagem(monkeypatch, [fala and json.dumps({"prompt": "TV commercial.", "fala": fala, "cena": "c"}) for fala in falas])
        feito = flow.pedido_pela_imagem(VESTIDO, str(imagem), str(imagem), flow.PESSOA_SORTEADA, propaganda=True, quem="a pessoa")
        return feito["fala"], len(pedidos), pedidos[-1][0]
    boa = "Vestido soltinho, de alcinha. Garanta o seu."
    assert pedir(boa)[:2] == (boa, 1)
    fala, quantos, ultimo = pedir(vazia, boa)
    assert (fala, quantos) == (boa, 2) and ultimo.endswith(flow.DE_NOVO_SEM_FRASE_VAZIA)
    # Uma vez só: o vídeo não para por causa da fala, e sem a 2ª resposta vai a 1ª.
    assert pedir(vazia, vazia, boa)[:2] == (vazia, 2) and pedir(vazia, None)[:2] == (vazia, 2)


@pytest.mark.parametrize("campo", ["pessoa_errada", "muda_entre_os_planos", "solto_no_ar"])
def test_o_erro_de_cena_descarta_a_propaganda(monkeypatch, campo):
    conferencia = flow.ler_conferencia(json.dumps({"mesmo_produto": True, "outro_produto": False, campo: True}))
    propaganda = {"formato": flow.ESTILO_DA_PROPAGANDA, "conferencia": conferencia}
    rotulo, frase = flow.erro_da_cena(propaganda)
    assert rotulo.startswith("a IA viu ") and frase.startswith("saiu com ")
    assert flow.erro_da_cena(dict(propaganda, formato=flow.ESTILO_DO_VENDEDOR)) is None
    assert flow.erro_da_cena(propaganda, flow.ler_conferencia('{"mesmo_produto": true}')) is None
    assert f'"{campo}": true ou false' in flow.PEDIDO_DA_CONFERENCIA
    guardado = {}
    monkeypatch.setattr(flow, "producao", lambda: dict(propaganda, arquivo="v.mp4", foto="f.jpg"))
    monkeypatch.setattr(flow, "conferir_o_video", lambda video, foto: conferencia)
    monkeypatch.setattr(flow, "guardar_producao", lambda **campos: guardado.update(campos))
    assert flow.conferir_a_producao() == "descartado" == guardado["estado"]


def test_so_o_produto_na_escolha_do_personagem_vale_so_na_propaganda_do_robo(monkeypatch):
    # P278 1: na propaganda do robô, a IA pode responder que o comercial fica melhor só com o produto; na amostra da
    # propaganda com personagem (P270 1) e no vendedor, a mesma resposta não vale.
    personagens = [p for p in flow.PERSONAGENS if p["chave"] == "vovo"]
    pedidos = _ia_da_imagem(monkeypatch, [SO_O_PRODUTO_NA_PROPAGANDA, SO_O_PRODUTO_NA_PROPAGANDA,
                                          '{"personagem": "Nenhum (só o vaso)", "acao": "", "cena": ""}'])
    assert flow.escolher_o_personagem("Vaso de Vidro", _jpeg(), personagens, flow.ESTILO_DA_PROPAGANDA,
                                      so_o_produto=True) == {"personagem": flow.NENHUM_PERSONAGEM, "acao": "",
                                                             "cena": ""}
    assert flow.escolher_o_personagem("Vaso de Vidro", _jpeg(), personagens, flow.ESTILO_DA_PROPAGANDA) is None
    assert flow.TRECHO_DO_SO_O_PRODUTO in pedidos[0][0] and flow.TRECHO_DO_SO_O_PRODUTO not in pedidos[1][0]
    # O "Nenhum" com maiúscula e com o porquê depois também vale.
    assert flow.escolher_o_personagem("Vaso de Vidro", _jpeg(), personagens, flow.ESTILO_DA_PROPAGANDA,
                                      so_o_produto=True)["personagem"] == flow.NENHUM_PERSONAGEM


def test_producao_de_8_s_pela_imagem_do_personagem_pede_o_video_curto(celular, monkeypatch, tmp_path):
    # O vendedor de 8 s começa pela imagem do personagem com o produto, como o de 16 s (P260 1), e o pedido escrito
    # pela imagem é o de 8 s, sem a continuação.
    _aprovadas(tmp_path, "vovo")
    curto = json.dumps({"prompt": "The grandma holds the tumbler and talks the whole time.", "fala": FALA_PELA_IMAGEM,
                        "cena": "A vovó vende o copo na cozinha."})
    pedidos = _ia_da_imagem(monkeypatch, [ESCOLHA_DA_VOVO, IMAGEM_CONFIRMADA, curto])
    monkeypatch.setattr(flow.videos, "duracao", lambda caminho, timeout=30: 8.0)
    celular.saldo = 30
    atual = flow.comecar_producao("2026-11-20", _escolhido_curto(), 1)
    assert flow.producao_no_celular(celular, atual) is True
    pelo_video = pedidos[-1][0]
    assert "num vídeo de 8 segundos" in pelo_video and "fala sem parar do começo ao fim" in pelo_video
    assert '"continuacao"' not in pelo_video and "o personagem Vovó" in pelo_video
    atual = flow.producao()
    assert atual["personagem"] == "vovo" and atual["fala"] == FALA_PELA_IMAGEM and "continuacao" not in atual
    assert celular.texto == flow.com_a_diccao("The grandma holds the tumbler and talks the whole time.")
    assert celular.geracoes == 1 and celular.extensoes == 0 and celular.fotos_das_imagens == [True]
    assert atual["estado"] == "baixado" and atual["curta"] is True


def test_decidir_o_silencio_corta_so_quando_vale_a_pena(monkeypatch, tmp_path):
    # P262: com o vídeo pronto, o servidor corta o silêncio de mais de 1 s (o do hidratante de 19/11: 5,4 s calada no
    # meio e 3,3 s no fim) ou mantém o vídeo inteiro, com o porquê.
    montagens = _corte_falso(monkeypatch)
    monkeypatch.setattr(flow.videos, "duracao", lambda caminho, timeout=30: 16.0)
    arquivo = str(tmp_path / "producao_2026-11-20.mp4")
    assert flow.decidir_o_silencio(arquivo, FALA_DO_HIDRATANTE) == {
        "decisao": "cortado", "motivo": "", "antes": 16.0, "depois": 8.5, "cortes": 2,
        "arquivo": str(tmp_path / "producao_2026-11-20_sem_o_parado.mp4")}
    assert montagens == [[(0.0, 3.59, 1.0, 1.0), (8.37, 13.29, 1.0, flow.ZOOM_DO_CORTE)]]
    mantido = {"decisao": "mantido", "antes": 16.0, "depois": 16.0, "cortes": 0}
    # Falando do começo ao fim, sem o que cortar; sem ouvir a fala, também inteiro.
    continua = [(0.5 * i + 0.2, 0.5 * i + 0.6, "palavra") for i in range(31)]
    assert flow.decidir_o_silencio(arquivo, continua) == dict(mantido, motivo=flow.SEM_SILENCIO)
    assert flow.decidir_o_silencio(arquivo, None) == dict(mantido, motivo=flow.SEM_OUVIR)
    # Quase sem fala, o corte deixaria menos de 6 s: fica inteiro, para o Rafael decidir na aprovação.
    assert flow.decidir_o_silencio(arquivo, [(0.4, 0.9, "Olha"), (1.0, 2.5, "isso!")]) == dict(
        mantido, motivo=flow.SOBRARIA_POUCO)
    assert len(montagens) == 1
    # O ffmpeg falhando ou a duração que não se lê: inteiro.
    monkeypatch.setattr(flow.videos, "com_cortes_e_ritmo", lambda *partes, **campos: "o ffmpeg falhou (código 1)")
    assert flow.decidir_o_silencio(arquivo, FALA_DO_HIDRATANTE) == dict(mantido, motivo=flow.CORTE_FALHOU)
    monkeypatch.setattr(flow.videos, "duracao", lambda caminho, timeout=30: None)
    assert flow.decidir_o_silencio(arquivo, FALA_DO_HIDRATANTE) == {
        "decisao": "mantido", "antes": 0.0, "depois": 0.0, "cortes": 0, "motivo": flow.SEM_DURACAO}


FALA_DO_HIDRATANTE_PEDIDA = ("Sua pele descasca e pinica muito? Hidratação profunda sem grudar nada. Aproveite e "
                             "compre já.")


def test_producao_de_16_s_com_silencio_vira_rascunho_do_video_cortado(celular, monkeypatch):
    # P262: no de 16 s com o silêncio no meio, o rascunho sai do vídeo cortado; o inteiro fica ao lado até o vídeo de
    # IA seguinte, que tira os dois.
    _duracoes(monkeypatch, celular, estendida=16)
    montagens = _corte_falso(monkeypatch)
    flow.comecar_producao("2026-11-20", _escolhido_longo() | {
        "fala": FALA_DO_HIDRATANTE_PEDIDA, "formato": flow.ESTILO_DO_VENDEDOR, "duracao_pedida": 16,
        "motivo_da_duracao": "mostrar em uso"}, 1)
    assert flow.producao_no_celular(celular, flow.producao()) is True
    monkeypatch.setattr(flow.videos, "palavras_faladas", lambda caminho: FALA_DO_HIDRATANTE)
    assert flow.conferir_a_producao() == "pronto"
    pronto = flow.video_pronto()
    assert pronto["arquivo"].endswith("producao_2026-11-20_sem_o_parado.mp4") and os.path.exists(pronto["arquivo"])
    assert pronto["arquivo_inteiro"].endswith("producao_2026-11-20.mp4") and len(montagens) == 1
    assert pronto["silencio"] == {"decisao": "cortado", "motivo": "", "antes": 16.0, "depois": 8.5, "cortes": 2}
    assert pronto["fala_conferida"]["situacao"] == "igual"
    legenda = flow.legenda_da_producao(pronto)
    for trecho in ("⏱️ 16 s, com o Estender (a IA escolheu pelo produto: mostrar em uso)",
                   "✂️ Silêncio cortado: de 16,0 s para 8,5 s (2 pedaço(s) parado(s) tirado(s), com um zoom leve "
                   "depois de cada corte)"):
        assert trecho in legenda, trecho
    # O vídeo de IA seguinte tira do servidor os dois arquivos.
    flow.comecar_producao("2026-11-21", _escolhido(), 1)
    assert not os.path.exists(pronto["arquivo"]) and not os.path.exists(pronto["arquivo_inteiro"])


def test_unboxing_sem_fala_nao_passa_pelo_corte_e_diz_os_16_s(celular, monkeypatch):
    # O unboxing não tem fala (a música de fundo vai no lugar do som): sem o que ouvir, nada a decidir.
    _duracoes(monkeypatch, celular, estendida=16)
    montagens = _corte_falso(monkeypatch)
    unboxing = dict(_do_formato(flow.ESTILO_DO_UNBOXING), estilo=flow.ESTILO_DO_UNBOXING, fala="", duracao_pedida=16,
                    motivo_da_duracao="pela aparência")
    flow.comecar_producao("2026-11-20", unboxing, 1)
    assert flow.producao_no_celular(celular, flow.producao()) is True

    def nao_ouve(caminho):
        raise AssertionError("o unboxing não é ouvido")

    monkeypatch.setattr(flow.videos, "palavras_faladas", nao_ouve)
    assert flow.conferir_a_producao() == "pronto"
    pronto = flow.video_pronto()
    assert "silencio" not in pronto and "fala_conferida" not in pronto and montagens == []
    assert "⏱️ 16 s, com o Estender (o unboxing e a comédia têm sempre 16 s)" in flow.legenda_da_producao(pronto)


def test_linhas_da_duracao_e_do_silencio():
    # O andamento de antes da P262 e as amostras não têm a duração escolhida nem a decisão do silêncio.
    assert flow.linha_da_duracao({}) == "" and flow.linha_do_silencio({}) == ""
    assert flow.linha_da_duracao({"duracao_pedida": 8}) == "⏱️ 8 s, sem o Estender (a IA escolheu pelo produto)"
    assert flow.linha_da_duracao({"duracao_pedida": 16, "formato": flow.ESTILO_DA_COMEDIA}) == (
        "⏱️ 16 s, com o Estender (o unboxing e a comédia têm sempre 16 s)")
    for motivo, linha in (
            (flow.SEM_SILENCIO, "✂️ Sem silêncio para cortar: o vídeo fica inteiro"),
            (flow.SEM_OUVIR, "✂️ Silêncio não conferido (não deu para ouvir a fala): o vídeo fica inteiro"),
            (flow.SEM_DURACAO, "✂️ Silêncio não conferido (sem a duração do vídeo): o vídeo fica inteiro"),
            (flow.SOBRARIA_POUCO, "✂️ Silêncio não cortado: sobrariam menos de 6,0 s de vídeo; ele fica inteiro, "
                                  "para você decidir na aprovação"),
            (flow.CORTE_FALHOU, "✂️ Silêncio não cortado (o corte não saiu): o vídeo fica inteiro")):
        assert flow.linha_do_silencio({"silencio": {"decisao": "mantido", "motivo": motivo}}) == linha, motivo


# --- O pedido em JSON, com as cenas por segundo (P385 1) ---

JSON_DA_P385 = json.dumps({
    "format": "vertical 9:16, 8 seconds, premium TV commercial look",
    "product": "the exact lamp from the photo",
    "reference_image": "start from the first frame",
    "shots": {"0-2s": "the lamp lights up in a dark room", "2-5s": "the grandma turns the lamp on, without speaking",
              "5-8s": "hero shot of the lamp in the center"},
    "camera": "slow push-in", "light_and_color": "warm studio light",
    "narrator": {"voice": "warm Brazilian male voice, off-screen", "line": "uma fala que a IA trocou"},
    "music": "soft commercial track", "rules": ["no text on screen", "no other product"]})


def test_pedido_em_json_guarda_a_fala_e_as_regras_e_cabe_no_limite(monkeypatch):
    # Escolha do Rafael (12/12, P385 1): o pedido da propaganda reescrito pela IA em JSON, com as cenas por segundo
    # (aula 287 do curso 7), sem mudar o conteúdo: a fala do locutor fica a do pedido, as frases fixas da propaganda
    # entram nas regras, e o JSON cabe na caixa do Flow, cortando a descrição mais comprida quando passa.
    pedidos, respostas = [], [JSON_DA_P385]

    async def gerar(texto, imagens=None):
        pedidos.append(texto)
        return respostas.pop(0) if respostas else None

    monkeypatch.setattr(flow.api_gemini, "gerar_texto_gemini", gerar)
    texto = flow.pedido_em_json("Premium TV commercial of the exact lamp.", FALA_DO_LOCUTOR, com_pessoa=True)
    objeto = json.loads(texto)
    assert len(texto) <= flow.LETRAS_DO_PROMPT and "\n" not in texto
    assert objeto["narrator"]["line"] == FALA_DO_LOCUTOR and list(objeto["shots"]) == ["0-2s", "2-5s", "5-8s"]
    for fixa in (flow.PLANOS_DO_PRODUTO, flow.BOCA_FECHADA, flow.DICCAO_CLARA):
        assert fixa in objeto["rules"], fixa
    for trecho in ("Premium TV commercial of the exact lamp.", FALA_DO_LOCUTOR, f"no máximo {flow.LETRAS_DO_JSON}",
                   "\"shots\"", "palavra por palavra", "sem mudar nada do que ele pede"):
        assert trecho in pedidos[0], trecho
    # Sem ninguém em cena, a regra da boca fechada fica de fora.
    respostas.append(JSON_DA_P385)
    assert flow.BOCA_FECHADA not in json.loads(flow.pedido_em_json("p", FALA_DO_LOCUTOR))["rules"]
    # O JSON comprido perde palavras das descrições, nunca a fala nem as frases fixas.
    longo = json.loads(JSON_DA_P385)
    longo["shots"]["2-5s"] = " ".join(["the grandma smiles warmly"] * 60)
    texto = flow._json_que_cabe(longo)
    assert len(texto) <= flow.LETRAS_DO_PROMPT and json.loads(texto)["narrator"]["line"] == "uma fala que a IA trocou"
    assert flow._json_que_cabe({"narrator": {"line": "x " * 600}}) is None
    # Sem a resposta da IA, sem um JSON ou sem as cenas, nada.
    for resposta in (None, "não sei", '{"format": "vertical"}', '{"shots": {}}'):
        respostas.append(resposta)
        assert flow.pedido_em_json("p", FALA_DO_LOCUTOR) is None, resposta


def test_amostras_da_p385_a_de_hoje_e_a_em_json_com_o_mesmo_produto_e_a_mesma_imagem(celular, monkeypatch, tmp_path,
                                                                                    capsys):
    # Escolha do Rafael (12/12, P385 1): duas amostras do mesmo produto, só no privado dele: a propaganda como o robô
    # faz hoje (a IA escolhe pelo produto se ela mostra um personagem, P278 1) e, depois dela, a mesma imagem com o
    # pedido em JSON. A segunda não escolhe outro produto, não faz outra imagem e não entra de novo nas feitas.
    _aprovadas(tmp_path, "vovo")
    escolhas = _escolha_da_propaganda(monkeypatch)
    pedidos = _ia_da_imagem(monkeypatch, [ESCOLHA_DA_VOVO, IMAGEM_CONFIRMADA, PEDIDO_DA_PROPAGANDA_DA_VOVO,
                                          JSON_DA_P385])
    galeria = _galeria(monkeypatch)
    _duracoes(monkeypatch, celular, estendida=8)
    monkeypatch.setattr(flow.videos, "palavras_faladas", lambda caminho: FALA_DO_LOCUTOR_OUVIDA)
    assert flow.main(["amostra", "--tv", "--como-hoje"]) == 0
    # Como na propaganda do robô, a escolha do personagem pode dizer que fica melhor só com o produto.
    assert flow.TRECHO_DO_SO_O_PRODUTO in pedidos[0][0]
    assert celular.fotos_das_imagens == [True] and celular.geracoes == 1
    (_caminho, legenda), = celular.mandados
    for trecho in ("Amostra nº 1: a propaganda de TV de 8 s como o robô faz hoje, com o pedido em texto corrido (P385 1)",
                   "👤 Personagem: Vovó", "a próxima amostra é o mesmo produto com o pedido em JSON"):
        assert trecho in legenda, trecho
    hoje = flow.amostra_guardada()
    assert hoje["como_hoje"] is True and hoje["estado"] == "enviado" and hoje["imagem"]["estado"] == "feita"
    # O celular de mentira da vez anterior ficou com o pedido na tela: esta vez começa num limpo.
    novo = Flow()
    monkeypatch.setattr(flow.ps, "conectar", lambda celular=False: novo)
    assert flow.main(["amostra", "--tv", "--json"]) == 0
    assert len(escolhas) == 1 and novo.fotos_das_imagens == [] and novo.geracoes == 1
    assert galeria[-1] == hoje["foto_do_video"] and galeria[-1].endswith("amostra_imagem.jpg")
    objeto = json.loads(novo.texto)
    assert objeto["narrator"]["line"] == hoje["fala"] and flow.BOCA_FECHADA in objeto["rules"]
    assert hoje["prompt"] in pedidos[-1][0]
    (_caminho, legenda) = celular.mandados[-1]
    for trecho in ("Amostra nº 2: o mesmo produto da nº 1, com o pedido em JSON, com as cenas por segundo (P385 1)",
                   "👤 Personagem: Vovó", "compare com a nº 1, a de hoje", f"🎙️ Locutor: {hoje['fala']}"):
        assert trecho in legenda, trecho
    em_json = flow.amostra_guardada()
    assert (em_json["numero"], em_json["mesmo_de"], em_json["em_json"], em_json["item"]) == (2, 1, True, hoje["item"])
    assert flow.amostras_feitas() == [hoje["item"]] and flow.producao() == {}
    saida = capsys.readouterr().out
    assert "pedido em JSON com" in saida and "(P385 1)" in saida
    for privado in ("Luminária", "lamp", "grandma", "Vovó"):
        assert privado not in saida, privado
    # A em JSON é uma só: sem outra de hoje antes, a seguinte não toca no celular.
    assert flow.main(["amostra", "--tv", "--json"]) == 1 and novo.geracoes == 1


def test_amostra_de_hoje_so_com_o_produto_sai_pela_foto_e_a_em_json_tambem(celular, monkeypatch, tmp_path):
    # Quando a IA quer a propaganda só com o produto (P278 1), a amostra de hoje sai pela foto do anúncio, sem imagem
    # do personagem, e a em JSON também, sem a regra da boca fechada.
    _aprovadas(tmp_path, "vovo")
    _escolha_da_propaganda(monkeypatch)
    _ia_da_imagem(monkeypatch, [SO_O_PRODUTO_NA_PROPAGANDA, JSON_DA_P385])
    galeria = _galeria(monkeypatch)
    _duracoes(monkeypatch, celular, estendida=8)
    monkeypatch.setattr(flow.videos, "palavras_faladas", lambda caminho: FALA_DO_LOCUTOR_OUVIDA)
    assert flow.main(["amostra", "--tv", "--como-hoje"]) == 0
    assert celular.fotos_das_imagens == [] and galeria[-1].endswith("amostra.jpg")
    assert "👤 Sem personagem: a IA escolheu mostrar só o produto" in celular.mandados[-1][1]
    novo = Flow()
    monkeypatch.setattr(flow.ps, "conectar", lambda celular=False: novo)
    assert flow.main(["amostra", "--tv", "--json"]) == 0
    assert novo.geracoes == 1 and galeria[-1].endswith("amostra.jpg") and len(celular.mandados) == 2
    assert flow.BOCA_FECHADA not in json.loads(novo.texto)["rules"]


def test_amostra_em_json_sem_a_anterior_ou_com_as_opcoes_erradas_nao_toca_no_celular(celular, monkeypatch, capsys):
    # A em JSON precisa da amostra anterior da propaganda já mandada; e as variantes da propaganda são uma de cada vez,
    # só com o --tv.
    _escolha_da_propaganda(monkeypatch)
    assert flow.main(["amostra", "--tv", "--json"]) == 1
    assert "sem a amostra anterior da propaganda mandada" in capsys.readouterr().out
    for opcoes in (["--json"], ["--como-hoje"], ["--tv", "--json", "--como-hoje"], ["--tv", "--json", "--personagem"],
                   ["--tv", "--como-hoje", "--personagem"], ["--tv", "--json", "--longa"]):
        assert flow.main(["amostra"] + opcoes) == 2, opcoes
    assert celular.geracoes == 0 and celular.mandados == []


# --- Metade dos vídeos de IA do robô com o pedido em JSON (P387 1) ---

def test_vez_do_pedido_anda_um_e_outro_comecando_pelo_json(bm):
    # Escolha do Rafael (12/12, P387 1): um vídeo de IA sai com o pedido de hoje e o seguinte em JSON, um e outro,
    # começando pelo JSON; a vez do JSON que a IA não reescreveu volta.
    assert [flow.tirar_a_vez_do_pedido() for _ in range(4)] == [flow.PEDIDO_JSON, flow.PEDIDO_DE_HOJE,
                                                                 flow.PEDIDO_JSON, flow.PEDIDO_DE_HOJE]
    flow.tirar_a_vez_do_pedido()
    flow.devolver_a_vez_do_pedido()
    assert flow.tirar_a_vez_do_pedido() == flow.PEDIDO_JSON
    # A vez estranha no banco recomeça pelo JSON.
    flow.guardar(vez_do_pedido="outra")
    assert flow.tirar_a_vez_do_pedido() == flow.PEDIDO_JSON


def test_producao_na_vez_do_json_manda_o_pedido_em_json_e_a_seguinte_o_de_hoje(celular, monkeypatch, tmp_path,
                                                                               capsys):
    # P387 1: na vez do JSON, o pedido de agora (depois da imagem do personagem, que pode reescrevê-lo) vai ao Flow
    # reescrito em JSON pela IA, com a fala do locutor igual e as frases fixas da propaganda nas regras; o andamento
    # guarda o jeito e o pedido de hoje, e o rascunho, o jeito, para o checkup comparar. O vídeo seguinte vai do
    # jeito de hoje.
    import robo_shopee_video as robo
    _aprovadas(tmp_path, "vovo")
    pedidos = _ia_da_imagem(monkeypatch, [SO_O_PRODUTO_NA_PROPAGANDA, JSON_DA_P385])
    monkeypatch.setattr(flow.videos, "duracao", lambda caminho, timeout=30: 8.0)
    atual = flow.comecar_producao("2026-12-14", _escolhido_da_propaganda(), 1)
    assert "pedido" not in atual
    assert flow.producao_no_celular(celular, atual) is True
    assert celular.geracoes == 1 and celular.toques_proibidos == []
    _escolha, reescrita = pedidos
    assert "Premium TV commercial of the exact tumbler." in reescrita[0] and FALA_DO_LOCUTOR in reescrita[0]
    enviado = json.loads(celular.texto)
    assert enviado["narrator"]["line"] == FALA_DO_LOCUTOR and list(enviado["shots"]) == ["0-2s", "2-5s", "5-8s"]
    # Só com o produto em cena, sem a regra da boca fechada.
    assert flow.PLANOS_DO_PRODUTO in enviado["rules"] and flow.BOCA_FECHADA not in enviado["rules"]
    atual = flow.producao()
    assert atual["pedido"] == flow.PEDIDO_JSON and atual["prompt"] == celular.texto
    assert atual["prompt_de_hoje"] == "Premium TV commercial of the exact tumbler." and "json_falhou" not in atual
    # A rodada seguinte do mesmo vídeo não tira outra vez nem reescreve de novo.
    assert flow.pedido_da_vez(atual) == atual and len(pedidos) == 2
    monkeypatch.setattr(flow.videos, "palavras_faladas", lambda caminho: FALA_DO_LOCUTOR_OUVIDA)
    assert flow.conferir_a_producao() == "pronto"
    pronto = flow.video_pronto()
    assert robo.resumo_do_video_de_ia(pronto)["pedido"] == flow.PEDIDO_JSON
    assert ("🧾 Pedido ao Flow: em JSON, com as cenas por segundo (a medição da P387 1: um vídeo em JSON e o outro "
            "não)") in flow.legenda_da_producao(pronto)
    saida = capsys.readouterr().out
    assert "Vídeo de IA: o pedido vai em JSON, com as cenas por segundo (P387 1)" in saida
    for privado in ("tumbler", "Copo", FALA_DO_LOCUTOR):
        assert privado not in saida, privado
    # O vídeo seguinte vai do jeito de hoje, sem chamar a IA para reescrever.
    flow.recomecar_producao("2026-12-15", estado="escolhido")
    respostas_antes = len(pedidos)
    atual = flow.pedido_da_vez(flow.comecar_producao("2026-12-15", _escolhido_da_propaganda(), 1))
    assert atual["pedido"] == flow.PEDIDO_DE_HOJE and atual["prompt"] == "Premium TV commercial of the exact tumbler."
    assert len(pedidos) == respostas_antes and "json_falhou" not in atual
    assert "🧾 Pedido ao Flow: do jeito de hoje" in flow.legenda_da_producao(atual)


def test_producao_na_vez_do_json_sem_a_ia_vai_do_jeito_de_hoje_e_a_vez_volta(bm, monkeypatch):
    # P387 1: o pedido que a IA não reescreve em JSON vai do jeito de hoje (o vídeo do dia não fica sem sair), e a
    # vez do JSON volta para o vídeo seguinte.
    _ia_da_imagem(monkeypatch, [None])
    atual = flow.pedido_da_vez(flow.comecar_producao("2026-12-14", _escolhido_da_propaganda(), 1))
    assert atual["pedido"] == flow.PEDIDO_DE_HOJE and atual["json_falhou"] is True
    assert atual["prompt"] == "Premium TV commercial of the exact tumbler." and "prompt_de_hoje" not in atual
    assert "era a vez do JSON, mas a IA não o reescreveu, e o próximo tenta de novo" in flow.legenda_da_producao(atual)
    assert flow.tirar_a_vez_do_pedido() == flow.PEDIDO_JSON


def test_vez_do_pedido_so_na_propaganda_de_8_s_antes_do_gerar_e_com_a_chave_ligada(bm, monkeypatch):
    # P387 1: a medição é da propaganda de TV de 8 s do robô (SO_A_PROPAGANDA_NA_PRODUCAO); o vídeo de outro formato,
    # o já gerado e o com a chave desligada ficam como estão, e a vez não anda.
    pedidos = _ia_da_imagem(monkeypatch, [JSON_DA_P385] * 4)
    outros = (dict(_escolhido_da_propaganda(), formato=flow.ESTILO_DO_VENDEDOR, estilo=flow.ESTILO_DO_VENDEDOR),)
    for escolhido in outros:
        atual = flow.comecar_producao("2026-12-14", escolhido, 1)
        assert flow.pedido_da_vez(atual) == atual
    atual = flow.comecar_producao("2026-12-14", _escolhido_da_propaganda(), 1)
    gerado = dict(atual, estado="gerando")
    assert flow.pedido_da_vez(gerado) == gerado
    monkeypatch.setattr(flow, "METADE_EM_JSON_NA_PRODUCAO", False)
    assert flow.pedido_da_vez(atual) == atual
    assert pedidos == [] and flow.tirar_a_vez_do_pedido() == flow.PEDIDO_JSON
    assert flow.linha_do_pedido(atual) == ""


def test_videos_para_o_claude_vao_aos_casos_os_mais_novos_com_a_foto_e_o_produto_da_amostra(bm, monkeypatch, tmp_path):
    import casos_robo
    pasta = tmp_path / "flow"
    pasta.mkdir()
    monkeypatch.setattr(flow, "PASTA", str(pasta))
    monkeypatch.setattr(casos_robo, "PASTA", str(tmp_path / "casos"))
    for numero, nome in enumerate(("teste_1.mp4", "teste_2.mp4", "amostra.mp4", "velho.mp4")):
        (pasta / nome).write_bytes(b"video")
        os.utime(pasta / nome, (1_000_000 + (10 - numero) * 100,) * 2)
    os.utime(pasta / "amostra.mp4", (2_000_000,) * 2)
    (pasta / "amostra.jpg").write_bytes(b"foto")
    (pasta / "notas.txt").write_text("fora")
    db.salvar_config(flow.CHAVE, {"amostra": {"arquivo": str(pasta / "amostra.mp4"), "numero": 14,
                                              "nome": "Mini processador", "fala": "um toque", "item": 9}})
    import edicao_video
    chamadas = []

    def editar(video, foto, destino, produto="", **opcoes):
        # O editor do robô recebe a foto do anúncio em bytes, como no rascunho (com o caminho, dá TypeError).
        chamadas.append((os.path.basename(video), foto, produto, opcoes))
        open(destino, "wb").write(b"editado")
        return "", "com legendas", ""

    monkeypatch.setattr(edicao_video, "editar_para_postar", editar)

    assert flow.videos_para_o_claude(maximo=3) == 3

    casos = os.listdir(tmp_path / "casos")
    assert len(casos) == 1
    guardados = set(os.listdir(tmp_path / "casos" / casos[0]))
    assert {"amostra.mp4", "teste_1.mp4", "teste_2.mp4", "amostra.jpg", "amostra.json", "caso.json",
            "amostra_edicao_de_hoje.mp4"} <= guardados
    assert "velho.mp4" not in guardados and "notas.txt" not in guardados
    info = json.load(open(tmp_path / "casos" / casos[0] / "amostra.json", encoding="utf-8"))
    assert info == {"numero": 14, "nome": "Mini processador", "fala": "um toque", "formato": None, "modelo": None,
                    "edicao_de_hoje": "com legendas"}
    # A edição de hoje é a do vídeo de IA no rascunho: o Editor 2 no vídeo da amostra, com a foto e o Rótulo de IA.
    assert chamadas == [("amostra.mp4", b"foto", "Mini processador", {"rotulo_de_ia": True})]


def test_videos_para_o_claude_com_a_edicao_de_hoje_que_falha_guarda_so_o_erro(bm, monkeypatch, tmp_path):
    import casos_robo
    import edicao_video
    pasta = tmp_path / "flow"
    pasta.mkdir()
    monkeypatch.setattr(flow, "PASTA", str(pasta))
    monkeypatch.setattr(casos_robo, "PASTA", str(tmp_path / "casos"))
    (pasta / "amostra.mp4").write_bytes(b"video")
    (pasta / "amostra.jpg").write_bytes(b"foto")
    db.salvar_config(flow.CHAVE, {"amostra": {"arquivo": str(pasta / "amostra.mp4"), "nome": "Copo"}})

    def editar(*_args, **_opcoes):
        raise RuntimeError("sem a IA")

    monkeypatch.setattr(edicao_video, "editar_para_postar", editar)
    assert flow.videos_para_o_claude() == 1
    caso = tmp_path / "casos" / os.listdir(tmp_path / "casos")[0]
    assert json.load(open(caso / "amostra.json", encoding="utf-8"))["edicao_de_hoje"] == "erro (RuntimeError)"
    assert (caso / "amostra.mp4").exists() and not (caso / "amostra_edicao_de_hoje.mp4").exists()


def test_videos_para_o_claude_sem_video_nao_guarda_caso(bm, monkeypatch, tmp_path, capsys):
    import casos_robo
    monkeypatch.setattr(flow, "PASTA", str(tmp_path / "flow"))
    monkeypatch.setattr(casos_robo, "PASTA", str(tmp_path / "casos"))
    assert flow.videos_para_o_claude() == 0
    (tmp_path / "flow").mkdir()
    (tmp_path / "flow" / "amostra.jpg").write_bytes(b"foto")
    assert flow.main(["para-o-claude"]) == 0
    assert "0 vídeo(s) nos casos" in capsys.readouterr().out
    assert not (tmp_path / "casos").exists()
