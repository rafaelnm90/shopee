"""
Em que canal sai cada rotina de texto (mensagens geradas pela IA: bom dia,
convites, divulgação dos outros canais) e quais rotinas o código conhece. Usado
pelo bot_mestre, que agenda e dispara as rotinas, e pelo checkup do dia, que
confere o espaçamento e a ordem dos assuntos em cada canal (pelas mesmas regras: sem_espera).

Na linha de comando, o pedido do Claude para guardar o link da página dos cupons nos
robôs, como o Rafael guardaria pelo botão (avisar.yml, acao=link-cupons):
  rotinas.py cifrar ARQUIVO.json   (no ambiente do Claude: {"link": ..., "lugares": [...]})
  rotinas.py pedir TEXTO_CIFRADO   (no servidor: deixa o pedido para o bot_mestre)
"""
import json
import os
import sys
from datetime import date, datetime

# Cada uma tem o seu texto no bot_mestre.disparar_mensagem (o tests/test_rotinas.py confere).
ROTINAS_PRINCIPAIS = ("bom_dia", "boa_noite", "incentivo", "link_grupo", "divulgar_gem", "promo_viral",
                      "promo_achadinhos", "promo_publico", "isca_cupons")
ROTINAS_VIRAIS = ("promo_principal", "link_grupo_viral", "divulgar_gem_viral", "promo_publico_viral",
                  "promo_achadinhos_viral", "isca_cupons_viral")
ROTINAS_PUBLICO = ("link_grupo_publico", "promo_principal_publico", "promo_viral_publico",
                   "promo_achadinhos_publico", "isca_cupons_publico")
# A isca de cupons de cada canal (P327 2 e P334 1): o link da página dos cupons do dia, que o
# Rafael guarda no painel (a chave CHAVE_DA_ISCA), convertido em link de afiliado com a marca
# da isca e a etiqueta do lugar, para as vendas de cada isca virem separadas no relatório.
# Sem o link guardado, a isca não é agendada nem disparada. Decisão do Rafael: DECISOES.md,
# Canal principal.
LUGAR_DA_ISCA = {"isca_cupons": "canalafiliados", "isca_cupons_viral": "viral",
                 "isca_cupons_publico": "grupopublico"}
NOME_DO_LUGAR_DA_ISCA = {"isca_cupons": "Canal Afiliados", "isca_cupons_viral": "Canal Viral",
                         "isca_cupons_publico": "Grupo Público"}
# A Central de Achadinhos VIP, o grupo de quem compra, não tem a isca do dia, mas recebe os avisos das datas duplas, no tópico das ofertas do
# dia e no lugar de um achadinho cada um. Decisão do Claude pela P449 1 (26/12/2026): DECISOES.md, Grupo Público e Achadinhos.
CENTRAL = "central"
CHAVE_DA_ISCA = "isca_cupons"
TEXTO_DA_ISCA = "Cupons do dia na Shopee 🎟️ Pegue os seus antes de comprar"
# O texto que vai pronto quando quem lê toca em Mandar no WhatsApp 💬 (ou no Telegram ✈️) embaixo do convite do próprio canal
# e da isca de cupons (teclados.botoes_para_um_amigo): os amigos de quem já está no canal são quem mais entra e compra (as
# aulas 307 e 308 do curso 25), e copiar o link à mão dava trabalho. O link da isca leva também a ETIQUETA_DO_AMIGO, para
# as vendas dele aparecerem à parte. Decisão do Claude pela P449 1 (22/12/2026): DECISOES.md, Canal principal.
PARA_UM_AMIGO = {
    "link_grupo": "Um canal de graça com vídeos de produtos da Shopee, para postar com o seu link de afiliado:",
    "link_grupo_viral": "Um canal de graça com vídeos virais da Shopee, cada um com o link do produto:",
    "link_grupo_publico": "Um grupo de graça para afiliados da Shopee, com baixador de vídeos e lugar para postar os seus:"}
CUPONS_PARA_UM_AMIGO = "Os cupons do dia na Shopee 🎟️ É só tocar e pegar os seus:"
# O botão que abre o link do post, em cima do Mandar no WhatsApp (teclados.com_o_botao_de_abrir): na isca de cupons e nos
# avisos das datas duplas, e em cada Achadinho. Pedido do Rafael (25/12/2026): DECISOES.md, Canal principal.
BOTAO_DOS_CUPONS = "Resgatar os cupons 🏷️"
BOTAO_DA_OFERTA = "Ver na Shopee 🛒"
BOTAO_DO_GEM = "Abrir o assistente ✨"     # no post do assistente do Gemini (as rotinas divulgar_gem)
# O convite sem o texto da IA (a cota do dia acabou ou os dois textos dela foram recusados) diz o que há no link de baixo: até
# 28/12/2026, ele era o mesmo em todos ("Dá uma olhada aqui"), e o do assistente saiu assim. Pelo começo do nome da rotina.
SEM_A_IA = {
    "link_grupo_publico": "🤝 Conhece alguém que também divulga na Shopee? Chame para cá: cada um posta os seus vídeos e usa os dos outros.",
    "link_grupo": "🤝 Conhece alguém que também divulga na Shopee? Chame para este canal.",
    "divulgar_gem": "✍️ Sem ideia para o título do vídeo? O nosso assistente no Gemini escreve para você.",
    "promo_viral": "🎬 Todo dia saem vídeos de produtos da Shopee no nosso canal Vídeos Virais, cada um com o link do produto.",
    "promo_principal": "🎬 No nosso canal Vídeos Prontos há vídeos de produtos da Shopee para baixar e postar, cada um com o link.",
    "promo_achadinhos": "🛍️ Na nossa Central de Achadinhos saem produtos garimpados todo dia, com o preço e o link.",
    "promo_publico": "🤝 O nosso Grupo Público é aberto: poste os seus vídeos e use os dos outros afiliados.",
}
# Quem recebe de um amigo uma oferta dos Achadinhos ou os cupons é alguém que compra: embaixo do link vai também o convite
# da Central de Achadinhos VIP, o grupo das ofertas, para ela não depender do amigo da próxima vez (aula 314 do curso 25).
# Decisão do Claude pela P449 1 (23/12/2026): DECISOES.md, Grupo Público e Achadinhos.
CONVITE_DA_CENTRAL = "Todo dia tem mais ofertas garimpadas aqui:"
ETIQUETA_DO_AMIGO = "amigo"
# A segunda chance (P357 2 e P358 1): o post da isca de cupons do canal ganha a linha do produto do pedido de
# ontem que ficou sem pagar e veio desse canal (vendas.produto_de_segunda_chance), com o link dele; sem pedido
# assim, a isca sai como sempre. O nome do produto vai encurtado numa palavra inteira.
TEXTO_DA_SEGUNDA_CHANCE = "Ontem quase levaram: {nome} 🛒"
MAXIMO_DO_NOME_NA_SEGUNDA_CHANCE = 60
# Os avisos das datas duplas (P377 1): na véspera de cada data dupla (dia igual ao mês, 1.1 a 12.12), às 19h, a
# isca de cada lugar sai com o aviso da noite dos cupons (a Shopee solta cupons à noite para usar a partir da 0h);
# à 0h da data, um post sem notificação, com o mesmo link. O aviso que o bot desligado perdeu, ou que falhou, ainda
# sai até JANELA_DO_AVISO_ATRASADO_H horas depois. Os dois vão à faxina das 3h, como os outros textos das rotinas
# (no dia, a isca do dia sai no horário de sempre). O link leva também a etiqueta da data dupla, para as vendas
# desses avisos poderem ser vistas à parte (no relatório, elas seguem na isca do lugar).
# Decisão do Rafael: DECISOES.md, Canal principal.
HORA_DO_AVISO_DA_VESPERA = 19
JANELA_DO_AVISO_ATRASADO_H = 2
TEXTO_DA_VESPERA = "Amanhã é {data} na Shopee 🎟️{anunciado} Os cupons saem hoje à noite: pegue os seus aqui"
TEXTO_DO_DIA_DUPLO = "Começou o {data} na Shopee 🎟️{anunciado} Pegue os seus cupons aqui"
# Três dias antes, ao meio-dia, o lembrete do carrinho: a pessoa monta a compra com calma, e o clique dela vale por 7 dias,
# até a data (aula 326 do curso 25). Só o que é certo, sem número que a Shopee não disse. Decisão do Claude pela P449 1
# (24/12/2026): DECISOES.md, Canal principal.
DIAS_DO_LEMBRETE, HORA_DO_LEMBRETE = 3, 12
TEXTO_DO_LEMBRETE = ("Faltam 3 dias para o {data} na Shopee 🛒{anunciado} Já vá pondo no carrinho o que você quer: os cupons da "
                     "data saem na noite de {vespera}. Os de hoje estão aqui")
ETIQUETA_DA_DATA_DUPLA = "datadupla"
# Na véspera, o Rafael também recebe no privado um texto pronto para colar no status do WhatsApp dele e nos grupos em que
# já está (bot_mestre.texto_da_vespera_para_o_whatsapp): só o cupom, como uma indicação, com a etiqueta própria, que
# mostra no relatório das vendas se vale a pena. Cabe no botão de copiar do Telegram (256 letras).
# Decisão do Claude pela P449 1 (22/12/2026): DECISOES.md, Canal principal.
TEXTO_DO_WHATSAPP = ("Amanhã é {data} na Shopee, e os cupons saem hoje à noite 🎟️{anunciado} Quem quiser economizar, é só pegar "
                     "aqui: {link}")
ETIQUETA_DO_WHATSAPP = "whatsapp"
# O que a própria Shopee anuncia para a data (o quadro grande da página inicial dela, uns 5 dias antes): vai nos três avisos e
# no texto do WhatsApp, só naquela data. Data sem a linha dela aqui sai como sempre, sem número nenhum. Da aula 146 do curso 26;
# decisão do Claude pela P449 1 (27/12/2026): DECISOES.md, Canal principal.
ANUNCIADO_PELA_SHOPEE = {
    date(2027, 1, 1): "R$ 17 milhões em cupons, mais um frete grátis acima de R$ 10 e ofertas de até 50%"}


# O dia de festa no Bom Dia e na Boa Noite do Canal Afiliados: no Natal, no Ano Novo, na Páscoa, no Dia das Mães e no Dia dos
# Pais, a mensagem do horário de sempre deseja a festa, no lugar de falar de trabalho; a Boa Noite da véspera de Natal e a do
# último dia do ano também. Nenhum post a mais: só o texto muda. Decisão do Claude pela P449 1 (24/12/2026): DECISOES.md,
# Canal principal.
DESEJO_DA_FESTA = {"Natal": "Feliz Natal", "Ano Novo": "Feliz Ano Novo", "Páscoa": "Feliz Páscoa",
                   "Dia das Mães": "Feliz Dia das Mães", "Dia dos Pais": "Feliz Dia dos Pais"}
VESPERA_DA_FESTA = {"Natal": "a véspera de Natal", "Ano Novo": "o último dia do ano"}
PEDIDO_DA_FESTA = ("Hoje é {quando}. Crie uma mensagem de {saudacao} que comece por \"{desejo}\" e deseje um dia feliz a quem lê e "
                   "à família, com carinho, como quem escreve a um amigo. Não fale de trabalho, de vendas, de metas nem de links, e "
                   "não prometa nada. Use emojis.")


def festa_do_dia(tipo, hoje, datas):
    """
    (o pedido à IA, o texto pronto sem ela) da rotina ("bom_dia" ou "boa_noite") num dia de festa, ou None nos outros dias.
    datas: [(data, nome)] do comércio (epocas.datas_do_comercio) deste ano e do próximo.
    """
    saudacao = {"bom_dia": "bom dia", "boa_noite": "boa noite"}.get(tipo)
    for data, nome in datas:
        faltam = (data - hoje).days
        da_vespera = faltam == 1 and tipo == "boa_noite" and nome in VESPERA_DA_FESTA
        if not saudacao or nome not in DESEJO_DA_FESTA or not (faltam == 0 or da_vespera):
            continue
        desejo = DESEJO_DA_FESTA[nome]
        return (PEDIDO_DA_FESTA.format(quando=VESPERA_DA_FESTA[nome] if da_vespera else nome, saudacao=saudacao, desejo=desejo),
                f"🧡 {desejo} para você e a sua família! {saudacao.capitalize()}!")
    return None


def epoca_do_ano(hoje):
    """
    "24/12, no verão, com as escolas de férias": o dia e a época do ano no Brasil, para um texto da IA não falar de uma coisa
    de outra época (em 23/12/2026, a chamada de um tênis infantil dizia "prontos pra aula").
    """
    dia = (hoje.month, hoje.day)
    estacao = ("no verão" if dia >= (12, 21) or dia < (3, 20) else "no outono" if dia < (6, 21)
               else "no inverno" if dia < (9, 22) else "na primavera")
    escolas = (", com as escolas de férias" if dia >= (12, 15) or hoje.month == 7 else
               ", com as escolas de férias até a volta às aulas, em fevereiro" if hoje.month == 1 else "")
    return f"{hoje:%d/%m}, {estacao}{escolas}"


def data_dupla(dia):
    """O nome da data dupla ("12.12") quando o dia (um date) é uma delas, dia igual ao mês; senão None."""
    return f"{dia.day}.{dia.month}" if dia.day == dia.month else None


def texto_da_data(modelo, dia, **resto):
    """O texto de um aviso da data dupla, com o que a Shopee anunciou para ela (ANUNCIADO_PELA_SHOPEE) ou sem número nenhum."""
    anunciado = ANUNCIADO_PELA_SHOPEE.get(dia)
    return modelo.format(data=data_dupla(dia), anunciado=f" Ela anunciou {anunciado}." if anunciado else "", **resto)


# Cada robô tem o seu link, guardado no Editar Rotinas ✏️ dele (pedido do Rafael, 30/11/2026: o
# botão no painel de um robô parecia valer só para ele): em CHAVE_DA_ISCA, "por_lugar" guarda o
# de cada isca. O "link" de antes, um só para os 3, vale onde o robô ainda não tem o dele.
POR_LUGAR = "por_lugar"
# O pedido do Claude para guardar o link nos robôs, como o Rafael guardaria pelo botão (pedido
# dele, 30/11/2026: "como se eu tivesse feito de forma manual"): o avisar.yml (acao=link-cupons)
# deixa o pedido nesta chave, e o bot_mestre o guarda pelo mesmo caminho do botão (a conversão
# conferida, a grade de hoje e o aviso no privado).
CHAVE_DO_PEDIDO_DA_ISCA = "isca_cupons_pedido"
CANAIS = ("canal principal", "Viral", "Grupo Público")
# O resultado que o bot anota quando a rotina sai logo depois de outra do mesmo assunto porque
# não havia outro assunto marcado no dia no canal (a regra deixa); o checkup não a cobra.
# Escolha do Rafael (23/10): DECISOES.md, Trabalho com o Claude.
EM_SEGUIDA_SEM_OUTRO = "em seguida (sem outro assunto marcado)"
# E quando a de outro assunto só está marcada depois do fim da janela desta no painel: a espera
# não passa do fim (P93 e P94), e ela sai na hora, anotada assim; o checkup não a cobra.
EM_SEGUIDA_FIM_DA_JANELA = "em seguida (o outro assunto só depois do fim da janela)"
EM_SEGUIDA_QUE_A_REGRA_DEIXA = (EM_SEGUIDA_SEM_OUTRO, EM_SEGUIDA_FIM_DA_JANELA)


def nome_na_segunda_chance(nome):
    """O nome do produto na linha da segunda chance: até MAXIMO_DO_NOME_NA_SEGUNDA_CHANCE letras, numa palavra inteira."""
    nome = " ".join(str(nome or "").split())
    if len(nome) <= MAXIMO_DO_NOME_NA_SEGUNDA_CHANCE:
        return nome
    corte = nome[:MAXIMO_DO_NOME_NA_SEGUNDA_CHANCE + 1].rsplit(" ", 1)[0].rstrip(" ,.-|/")
    return corte or nome[:MAXIMO_DO_NOME_NA_SEGUNDA_CHANCE]


def convite_sem_a_ia(tipo):
    """O texto do convite desta rotina quando o da IA não vem (SEM_A_IA); "" na que não é convite."""
    return next((texto for comeco, texto in SEM_A_IA.items() if str(tipo).startswith(comeco)), "")


def canal_da_rotina(tipo):
    """"Viral", "Grupo Público" ou "canal principal". As campanhas do Público começam por campanha_pub_."""
    if tipo in ROTINAS_VIRAIS:
        return "Viral"
    if tipo in ROTINAS_PUBLICO or str(tipo).startswith("campanha_pub_"):
        return "Grupo Público"
    return "canal principal"


def conhecida(tipo):
    """
    A rotina tem texto no código? As campanhas das datas duplas (campanha_...) vêm do
    calendário. Uma chave antiga no banco, sem texto, não é agendada nem disparada.
    """
    tipo = str(tipo)
    return tipo in ROTINAS_PRINCIPAIS + ROTINAS_VIRAIS + ROTINAS_PUBLICO or tipo.startswith("campanha_")


def eh_isca(tipo):
    """A rotina é a isca de cupons de um dos canais?"""
    return tipo in LUGAR_DA_ISCA


def lugar_da_isca(tipo):
    """A etiqueta do lugar da isca do tipo no link; a da CENTRAL é o próprio nome."""
    return LUGAR_DA_ISCA.get(tipo, tipo)


def link_da_isca(dados, tipo):
    """
    O link da página dos cupons guardado para a isca do tipo, pelos dados da chave CHAVE_DA_ISCA; "" sem ele. O do
    robô (POR_LUGAR) e, sem ele, o de antes, um só para os 3.
    """
    dados = dados if isinstance(dados, dict) else {}
    do_lugar = (dados.get(POR_LUGAR) or {}).get(tipo)
    if isinstance(do_lugar, dict) and do_lugar.get("link"):
        return str(do_lugar["link"])
    return str(dados.get("link") or "")


def com_o_link_da_isca(dados, tipo, link, guardado_em, por):
    """
    Os dados da chave CHAVE_DA_ISCA com o link guardado só para a isca do tipo (por: "painel" ou "claude"). Os outros
    robôs ficam como estavam: o link de antes, um só para os 3, passa para cada um que ainda não tinha o dele.
    """
    dados = dados if isinstance(dados, dict) else {}
    por_lugar = dict(dados.get(POR_LUGAR) or {})
    if dados.get("link"):
        for outro in LUGAR_DA_ISCA:
            por_lugar.setdefault(outro, {"link": dados["link"], "guardado_em": dados.get("guardado_em", "")})
    por_lugar[tipo] = {"link": link, "guardado_em": guardado_em, "por": por}
    return {POR_LUGAR: por_lugar}


class PedidoRecusado(Exception):
    """O que veio cifrado não é um pedido de link que o painel guarda (a mensagem é fixa, sem o dado)."""


def abrir_o_pedido(texto_cifrado, valor_chave):
    """
    O pedido do Claude aberto e conferido: {"link": o link da Shopee, "lugares": [as iscas]}. Sem "lugares", vale para
    as 3. PedidoRecusado sem um link da Shopee ou com um lugar que não é isca.
    """
    from cryptography.fernet import Fernet
    import links_shopee
    dados = json.loads(Fernet(valor_chave).decrypt(texto_cifrado.strip().encode()).decode())
    if not isinstance(dados, dict):
        raise PedidoRecusado("nada para guardar")
    link = links_shopee.primeiro_link(str(dados.get("link") or ""), links_shopee.PADRAO_LINK_QUALQUER)
    if not link:
        raise PedidoRecusado("sem um link da Shopee")
    lugares = dados.get("lugares") or list(LUGAR_DA_ISCA)
    if not isinstance(lugares, list) or not all(eh_isca(tipo) for tipo in lugares):
        raise PedidoRecusado("lugar desconhecido")
    return {"link": link, "lugares": list(dict.fromkeys(lugares))}


def main(argumentos):
    if len(argumentos) != 2 or argumentos[0] not in ("cifrar", "pedir"):
        print("uso: rotinas.py cifrar ARQUIVO.json | pedir TEXTO_CIFRADO")
        return 2
    acao, valor = argumentos
    import registro_privado
    try:
        if acao == "cifrar":
            from cryptography.fernet import Fernet
            chave = os.getenv(registro_privado.VARIAVEL_CHAVE, "").strip()
            if not chave:
                print(f"❌ {registro_privado.VARIAVEL_CHAVE} ausente no ambiente")
                return 1
            with open(valor, encoding="utf-8") as arquivo:
                dados = json.load(arquivo)
            print(Fernet(chave).encrypt(json.dumps(dados, ensure_ascii=False).encode()).decode())
            return 0
        import db
        from fuso import fuso_horario
        pedido = abrir_o_pedido(valor, registro_privado.chave())
        pedido["pedido_em"] = datetime.now(fuso_horario).strftime("%Y-%m-%d %H:%M")
        if not db.salvar_config(CHAVE_DO_PEDIDO_DA_ISCA, pedido):
            print("❌ Falhou: o pedido não foi gravado no banco")
            return 1
        print(f"✅ Pedido do link dos cupons guardado para {len(pedido['lugares'])} lugar(es); o bot_mestre o guarda "
              "em até 1 min, como pelo botão.")
        return 0
    except PedidoRecusado as e:
        print(f"❌ Recusado: {e}")
        return 1
    except Exception as e:
        # Só o tipo: a mensagem de erro pode trazer o dado.
        print(f"❌ Falhou: {type(e).__name__}")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))


def sem_espera(tipo):
    """
    A rotina sai na hora dela, sem esperar o vídeo da fila (a intercalação), a de outro assunto
    nem os 10 min da anterior no canal: o Bom Dia, a Boa Noite e as campanhas das datas duplas.
    Escolhas do Rafael (23/10 e 27/10): DECISOES.md, Trabalho com o Claude.
    """
    return tipo in ("bom_dia", "boa_noite") or str(tipo).startswith("campanha_")
