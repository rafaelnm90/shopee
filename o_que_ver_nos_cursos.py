"""
O que procurar em cada aula e o que cada plataforma de curso tem. Pedido do Rafael (31/12/2026, 16h24): "em um curso você viu que tinha
comentários, então em todos os cursos você deve procurar isso. Em um curso você viu que tinha anexo, então em todos os cursos você tem
que ver isso [...] desvendar todas as plataformas de curso para parametrizar o que foi visto [...] mas sempre tentando ver se tem algo novo
na plataforma" (DECISOES.md, Trabalho com o Claude).

ITENS é tudo o que já apareceu em alguma plataforma, e PLATAFORMAS diz, de cada uma, se ela tem cada item e onde ele fica. Nenhum quadro fica
em branco (o tests/test_o_que_ver_nos_cursos.py barra): o que ninguém abriu ainda é A_VER, até o Claude ver a tela no celular.
- Curso novo numa plataforma conhecida: a coluna dela diz o que ler em cada aula.
- Plataforma nova: a coluna dela entra antes da 1ª aula.
- Item novo: entra em ITENS, e cada plataforma tem de responder por ele.

E o olho para o que muda: em cada página que o robô lê (cursos_plataforma_nova e cursos_guardados), os rótulos dos botões e das abas são
comparados com os que a plataforma já mostrou (algo_novo). O que aparece em AULAS_PARA_SER_NOVO aulas sem estar na lista é do site, e não da
aula: a tela vai aos casos, e o Claude vê o que é. No banco, cada rótulo fica só como marca. Aqui as plataformas são letras: os nomes delas
ficam fora do repositório, que é público.

    python3 o_que_ver_nos_cursos.py       a lista inteira, por plataforma
"""
import hashlib
import re
import sys
import unicodedata

import db

TEM, NAO_TEM, A_VER = "tem", "não tem", "a ver"

ITENS = {
    "cursos": "onde o site mostra todos os cursos que ele comprou, até o último",
    "video": "o vídeo da aula, do 0:00 ao fim",
    "texto": "o texto embaixo do vídeo, com o Ver mais aberto",
    "links": "cada link do texto, aberto só para ver",
    "anexos": "os arquivos da aula para baixar",
    "documento": "o PDF ou o e-book que abre na própria página",
    "comentarios": "os comentários dos alunos",
    "respostas": "as respostas de cada comentário",
    "slides": "as imagens que passam para o lado",
    "aula_de_texto": "a aula só de texto, sem vídeo",
    "aula_presa": "a aula que ainda não abriu, com o dia em que abre",
    "legendas": "a legenda pronta do player",
    "informacoes": "o botão com as informações da aula",
    "sobre": "a página do curso, com o texto de apresentação",
    "menu": "o menu e a barra do site: avisos, eventos, comunidade",
}

# (o que a plataforma tem, onde fica ou como se sabe). As aulas de cada uma estão no mapa (cursos_robo.mapa_das_aulas).
PLATAFORMAS = {
    "A": {
        "cursos": (1, 2, 3, 4, 5, 6, 7, 8, 9),
        "itens": {
            "cursos": (TEM, "o carrossel do pé da página inicial, que gira sozinho: ver até o 1º cartão voltar; Turmas não mostra todos"),
            "video": (TEM, "o player tem os botões com nome"),
            "texto": (TEM, "uma caixa que rola por dentro, com o Ver mais"),
            "links": (TEM, "no texto da aula"),
            "anexos": (TEM, "o Baixar do leitor de PDF"),
            "documento": (TEM, "o leitor de PDF do site, na aula sem vídeo"),
            "comentarios": (TEM, "a aba Comentários"),
            "respostas": (TEM, "o Visualizar respostas de cada comentário"),
            "slides": (TEM, "na aula sem vídeo, com o Próximo do próprio carrossel"),
            "aula_de_texto": (TEM, "a aula sem vídeo"),
            "aula_presa": (NAO_TEM, "o cadeado da página inicial é de curso que ele não comprou"),
            "legendas": (NAO_TEM, "as Configurações do player só têm a qualidade e a velocidade"),
            "informacoes": (NAO_TEM, "nenhum botão assim em 917 aulas"),
            "sobre": (NAO_TEM, "a página inicial só tem os cartões dos cursos, também os dos bônus, no carrossel do pé"),
            "menu": (TEM, "a barra de baixo: os avisos, com os comentários mais novos de todas as aulas, e a agenda, vazia"),
        },
        "rotulos": ("modulos", "comentarios", "anotacoes", "picture-in-picture", "tocar video", "pausar video", "retroceder Ns",
                    "avancar Ns", "reiniciar", "mutar", "desmutar", "configuracoes", "colocar em tela cheia", "sair da tela cheia",
                    "ver mais", "ver menos", "baixar", "marcar como concluida", "aula concluida", "visualizar respostas",
                    "ocultar respostas", "responder", "cursos", "continuar assistindo", "meu perfil", "notificacoes", "sair"),
    },
    "B": {
        "cursos": tuple(range(21, 32)),
        "itens": {
            "cursos": (TEM, "a lista de compras"),
            "video": (TEM, "o player sem nome nos botões, achados pelo lugar"),
            "texto": (TEM, "embaixo dos botões da aula"),
            "links": (TEM, "no texto, também os que só têm nome"),
            "anexos": (TEM, "os cartões da parte Anexos, com o Baixar"),
            "documento": (TEM, "o leitor de páginas do site ou uma imagem larga no lugar dele"),
            "comentarios": (TEM, "depois do Próximo conteúdo"),
            "respostas": (TEM, "o botão 1 resposta de cada comentário"),
            "slides": (NAO_TEM, "nenhum nas aulas vistas"),
            "aula_de_texto": (TEM, "a publicação"),
            "aula_presa": (TEM, "Disponível em N dias, na lista das aulas"),
            "legendas": (TEM, "o botão Legendas do player"),
            "informacoes": (NAO_TEM, "o Publicado em fica sempre à vista"),
            "sobre": (NAO_TEM, "a página do produto só tem a capa e os módulos"),
            "menu": (TEM, "o Abrir menu: o Início e o Chat, que é o robô de ajuda do site; os Eventos, vazios"),
        },
        "rotulos": ("abrir menu", "abrir conversa", "concluir", "concluido", "toggle menu", "legendas", "proximo conteudo",
                    "conteudo anterior", "anterior", "gere os principais insights", "crie um resumo", "crie um mapa mental",
                    "android logo baixar agora!", "baixar agora!", "fechar banner de divulgacao", "assista", "entrar", "ajuda",
                    "mais recentes", "mais antigos", "mais relevantes", "baixar", "responder", "comentar", "N resposta",
                    "N respostas", "ver mais", "ver menos", "close", "fechar", "play", "pause", "mute", "unmute", "settings",
                    "adicione um comentario...", "curtir", "N curtida", "N curtidas"),
    },
    "C": {
        "cursos": (32, 33, 34, 35, 36, 37, 40),
        "itens": {
            "cursos": (TEM, "Meus Cursos: rolar até o fim"),
            "video": (TEM, "o player com os botões com nome"),
            "texto": (TEM, "a aba Conteúdo"),
            "links": (TEM, "na aba Conteúdo"),
            "anexos": (TEM, "a parte Anexos da aba Conteúdo"),
            "documento": (TEM, "a aula que é um PDF, pelos anexos"),
            "comentarios": (TEM, "a aba Comentários, só em alguns produtos (33 e 34)"),
            "respostas": (TEM, "o \"1 comentário\" embaixo de cada comentário, quase da cor do fundo"),
            "slides": (NAO_TEM, "nenhum nas aulas vistas"),
            "aula_de_texto": (TEM, "a aula sem o player"),
            "aula_presa": (NAO_TEM, "nenhuma nas listas dos produtos"),
            "legendas": (TEM, "o Ativar legendas do player"),
            "informacoes": (NAO_TEM, "nenhum botão assim"),
            "sobre": (TEM, "a janela do curso, com os módulos e as aulas"),
            "menu": (A_VER, "a barra de baixo: Home, Instagram e Mais"),
        },
        "rotulos": ("current page: conteudo", "current page: aulas", "current page: comentarios N", "comentarios", "comentarios N",
                    "comentar", "responder", "N comentario", "N comentarios", "inicio", "meus cursos",
                    "aulas", "conteudo", "instagram", "home", "settings", "pip",
                    "mute", "unmute", "modo tela cheia", "entrar em tela cheia", "sair da tela cheia", "ativar legendas", "desativar legendas", "mais",
                    "voltar", "fechar", "buscar", "play", "pause", "acessar", "retomar", "baixar", "download", "proxima aula",
                    "aula anterior", "anterior", "proximo"),
    },
    "D": {
        "cursos": (38, 39),
        "itens": {
            "cursos": (TEM, "Minhas compras: rolar até o fim"),
            "video": (TEM, "um quadro fechado, sem botões na leitura da tela"),
            "texto": (TEM, "a aba Descrição"),
            "links": (TEM, "no texto, também o endereço só escrito"),
            "anexos": (TEM, "a aba Materiais, com o Download"),
            "documento": (NAO_TEM, "os PDFs vêm pela aba Materiais"),
            "comentarios": (TEM, "depois do texto"),
            "respostas": (TEM, "logo embaixo do comentário, já abertas"),
            "slides": (NAO_TEM, "nenhum nas aulas vistas"),
            "aula_de_texto": (TEM, "a publicação"),
            "aula_presa": (TEM, "a aula que diz Disponível em Breve"),
            "legendas": (TEM, "no menu do player, que só a foto da tela mostra; as aulas mais novas ainda não a têm"),
            "informacoes": (TEM, "o botão Informações da aula: o módulo, o tipo e o dia em que ela abriu"),
            "sobre": (TEM, "a aba Sobre da página do produto"),
            "menu": (TEM, "o Open menu: a comunidade (Dúvidas, General e Networking), os pontos e as dúvidas; e o sino, com as novidades"),
        },
        "rotulos": ("logo", "open menu", "close menu", "proximo", "lista", "informacoes da aula", "anterior", "voltar", "concluir",
                    "concluida", "materiais N", "descricao", "download", "mostrar em lista", "mostrar em galeria", "buscar conteudo",
                    "sobre", "conteudos", "mostrar mais", "mostrar menos", "continuar assistindo", "assistir", "+ N", "gostei",
                    "responder", "enviar", "comentar", "minhas compras", "carregar mais", "ver mais", "N curtida", "N curtidas"),
    },
}

# --- O olho para o que muda na plataforma ---
CHAVE = "cursos_rotulos"
CLASSES_DE_BOTAO = ("Button", "ToggleButton", "ImageButton", "Tab", "Spinner", "MenuItem", "RadioButton")
AULAS_PARA_SER_NOVO = 3
LETRAS_DO_ROTULO = 40
# Os rótulos ainda em dúvida que o banco guarda de cada plataforma: os mais velhos saem, porque quase todos são de uma aula só.
EM_DUVIDA = 400
JA_VISTO = "visto"
# O que nunca é um botão do site: um endereço, o nome de um arquivo, uma letra ou só números.
_NAO_E_ROTULO = re.compile(r"\S*(?:://|www\.|t\.me/)\S*|.*\.(?:pdf|zip|rar|docx?|xlsx?|pptx?|jpe?g|png|mp4|mov|csv|txt)\b.*|.?|[\dN\s:.,%/+-]*", re.I)


def _limpo(texto):
    """O texto para comparar: sem acento, sem maiúscula, com um espaço só e com cada número trocado por N."""
    sem_acento = unicodedata.normalize("NFKD", " ".join((texto or "").split())).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\d+", "N", sem_acento)


def plataforma_do_curso(numero):
    """A letra da plataforma do curso; "" no número que nenhuma tem."""
    return next((letra for letra, dela in PLATAFORMAS.items() if int(numero) in dela["cursos"]), "")


def rotulos(nos, nomes=()):
    """
    Os rótulos dos botões e das abas entre os nós da página ([{classe, texto, descricao, clicavel}]), limpos (_limpo): sem os que levam o
    nome de um módulo ou de uma aula do curso (nomes), os endereços, os arquivos e as frases compridas.
    """
    do_curso = [nome for nome in (_limpo(nome) for nome in nomes) if len(nome) >= 4]
    achados = set()
    for no in nos:
        if not no.get("clicavel") and no.get("classe") not in CLASSES_DE_BOTAO:
            continue
        for texto in (no.get("texto"), no.get("descricao")):
            rotulo = _limpo(texto)
            if (not rotulo or len(rotulo) > LETRAS_DO_ROTULO or _NAO_E_ROTULO.fullmatch(rotulo)
                    or any(nome in rotulo or (len(rotulo) >= 12 and rotulo in nome) for nome in do_curso)):
                continue
            achados.add(rotulo)
    return achados


def _marca(rotulo):
    return hashlib.sha1(rotulo.encode()).hexdigest()[:10]


def algo_novo(plataforma, aula, vistos):
    """
    Os rótulos (rotulos) que a plataforma passou a mostrar: fora da lista dela e, com esta aula ("curso:número"), em AULAS_PARA_SER_NOVO
    aulas diferentes. Cada um sai uma vez só. O nome de quem comentou e o que é de uma aula só não chegam a tantas.
    """
    conhecidos = set((PLATAFORMAS.get(plataforma) or {}).get("rotulos", ()))
    em_duvida = sorted(rotulo for rotulo in vistos if rotulo not in conhecidos)
    if not em_duvida:
        return []
    novos = []

    def anotar(dados):
        novos.clear()
        dela = dados.setdefault(plataforma, {})
        for rotulo in em_duvida:
            marca = _marca(rotulo)
            aulas = dela.pop(marca, [])
            if aulas != JA_VISTO and aula not in aulas:
                aulas = [*aulas, aula]
                if len(aulas) >= AULAS_PARA_SER_NOVO:
                    novos.append(rotulo)
                    aulas = JA_VISTO
            dela[marca] = aulas
        for marca in [marca for marca, aulas in dela.items() if aulas != JA_VISTO][:-EM_DUVIDA]:
            del dela[marca]
    db.atualizar_config(CHAVE, anotar)
    return novos


def tabela():
    """A lista do que ver por plataforma, em linhas: o item e, de cada plataforma, se tem e onde."""
    linhas = []
    for item, o_que in ITENS.items():
        linhas.append(f"{item}: {o_que}")
        for letra, dela in PLATAFORMAS.items():
            estado, onde = dela["itens"][item]
            linhas.append(f"   {letra}  {estado:8s} {onde}")
    return linhas


def por_ver():
    """[(plataforma, item)] do que ninguém abriu ainda."""
    return [(letra, item) for letra, dela in PLATAFORMAS.items() for item in ITENS if dela["itens"][item][0] == A_VER]


if __name__ == "__main__":
    print("\n".join(tabela()))
    print(f"\nPor ver: {len(por_ver())}")
    sys.exit(0)
