"""
Em que canal sai cada rotina de texto (mensagens geradas pela IA: bom dia,
convites, divulgação dos outros canais) e quais rotinas o código conhece. Usado
pelo bot_mestre, que agenda e dispara as rotinas, e pelo checkup do dia, que
confere o espaçamento e a ordem dos assuntos em cada canal (pelas mesmas regras: sem_espera).
"""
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
CHAVE_DA_ISCA = "isca_cupons"
TEXTO_DA_ISCA = "Cupons do dia na Shopee 🎟️ Pegue os seus antes de comprar"
CANAIS = ("canal principal", "Viral", "Grupo Público")
# O resultado que o bot anota quando a rotina sai logo depois de outra do mesmo assunto porque
# não havia outro assunto marcado no dia no canal (a regra deixa); o checkup não a cobra.
# Escolha do Rafael (23/10): DECISOES.md, Trabalho com o Claude.
EM_SEGUIDA_SEM_OUTRO = "em seguida (sem outro assunto marcado)"
# E quando a de outro assunto só está marcada depois do fim da janela desta no painel: a espera
# não passa do fim (P93 e P94), e ela sai na hora, anotada assim; o checkup não a cobra.
EM_SEGUIDA_FIM_DA_JANELA = "em seguida (o outro assunto só depois do fim da janela)"
EM_SEGUIDA_QUE_A_REGRA_DEIXA = (EM_SEGUIDA_SEM_OUTRO, EM_SEGUIDA_FIM_DA_JANELA)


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


def sem_espera(tipo):
    """
    A rotina sai na hora dela, sem esperar o vídeo da fila (a intercalação), a de outro assunto
    nem os 10 min da anterior no canal: o Bom Dia, a Boa Noite e as campanhas das datas duplas.
    Escolhas do Rafael (23/10 e 27/10): DECISOES.md, Trabalho com o Claude.
    """
    return tipo in ("bom_dia", "boa_noite") or str(tipo).startswith("campanha_")
