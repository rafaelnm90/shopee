"""
O painel de escolhas da edição no grupo dos amigos (P440 1, pedido do Rafael de 21/12/2026).

Antes do Editar, quem pediu escolhe nos botões como a edição do Claude sai: a legenda da fala, a narração por voz de
IA, a música de fundo, a fala original (manter ou cortar), o atalho do áudio novo (corta a fala original e liga a
música e a narração num toque só) e o estilo (os tons do edicao_claude: Normal, Zoeira, Dinâmico, Pack de memes só
liberado e Aleatório). O painel começa com a legenda, a música e a fala original ligadas, sem a narração e no
Aleatório. As escolhas vão ao Claude no dados.json do vídeo ("escolhas", por para_o_claude) e valem só na edição
dele: a edição normal, que vai na hora no Quero um vídeo 🎬, segue como sempre.

Usado pelo amigos_shopee_video (o Quero um vídeo 🎬) e pelo editor_pelo_bot (o vídeo solto no grupo): cada um guarda
as escolhas do pedido e monta o teclado por aqui, com o callback_data dele. No Quero um vídeo 🎬, o vídeo vem da fonte
e quem pediu não o viu: o painel fica só com a legenda, a narração, a música e o estilo (completo=False); a voz do
vídeo e o áudio novo ficam no vídeo que a pessoa manda (pedido do Rafael de 21/12/2026, 15:35). Cada botão vai numa
linha, com o nome inteiro, e a mensagem explica cada item (explicacao).
"""
import edicao_claude

# A P440 1, de 21/12/2026. Decisão do Rafael: DECISOES.md, Trabalho com o Claude
LEGENDA, NARRACAO, MUSICA, FALA = "legenda", "narracao", "musica", "fala"
TOM = "tom"
AUDIO_NOVO = "novo"
EDITAR = "ok"
# O estilo no botão vem como "tom-<tom>", como nos botões de tom de antes.
PREFIXO_DO_TOM = "tom-"
ALTERNAVEIS = (LEGENDA, NARRACAO, MUSICA, FALA)
PADRAO = {LEGENDA: True, NARRACAO: False, MUSICA: True, FALA: True, TOM: edicao_claude.TOM_ALEATORIO}

# O rótulo de cada escolha ligada e desligada; FALA ligada é manter a voz de quem fala no vídeo. Os rótulos são curtos,
# um botão por linha: dois por linha, o fim do nome ficava cortado no celular (vídeo do Rafael de 21/12/2026, 15:35).
ROTULOS = {LEGENDA: ("💬 Legenda: Sim ✅", "💬 Legenda: Não ❌"),
           NARRACAO: ("🗣️ Narração de IA: Sim ✅", "🗣️ Narração de IA: Não ❌"),
           MUSICA: ("🎵 Música de fundo: Sim ✅", "🎵 Música de fundo: Não ❌"),
           FALA: ("🎙️ Voz do vídeo: Manter ✅", "🔇 Voz do vídeo: Tirar")}
BOTAO_AUDIO_NOVO = "🔄 Áudio novo: música + narração"
# O que cada item faz, uma linha cada, na mensagem do painel (pedido do Rafael de 21/12/2026, 15:35: "entender cada
# item, o que é que faz"). A voz do vídeo e o áudio novo só no painel completo.
EXPLICACOES = {LEGENDA: "💬 <b>Legenda</b>: a fala escrita na tela, a do vídeo ou a da narração.",
               NARRACAO: "🗣️ <b>Narração de IA</b>: uma voz de IA falando do produto, nos vídeos em que ninguém fala.",
               MUSICA: "🎵 <b>Música de fundo</b>: a música por baixo, baixinha quando alguém fala.",
               FALA: "🎙️ <b>Voz do vídeo</b>: manter ou tirar a voz de quem fala no vídeo.",
               AUDIO_NOVO: "🔄 <b>Áudio novo</b>: num toque, tira a voz do vídeo e põe a música e a narração."}
BOTAO_EDITAR = "✂️ Editar assim"
MARCA = "✅ "
COMO_MUDAR = "Toque nos botões para mudar. Quando estiver do seu jeito, toque em <b>Editar assim ✂️</b>."


def normalizar(escolhas):
    """As escolhas guardadas num pedido, com o padrão no que falta e o tom que não existe trocado pelo Aleatório."""
    feitas = dict(PADRAO)
    for chave in ALTERNAVEIS:
        if isinstance((escolhas or {}).get(chave), bool):
            feitas[chave] = escolhas[chave]
    tom = str((escolhas or {}).get(TOM) or "")
    feitas[TOM] = tom if tom in edicao_claude.TONS else edicao_claude.TOM_ALEATORIO
    return feitas


def novas():
    return normalizar({})


def audio_novo(escolhas):
    """O atalho está ligado: sem a fala original, com a música e a narração."""
    feitas = normalizar(escolhas)
    return feitas[NARRACAO] and feitas[MUSICA] and not feitas[FALA]


def aplicar(escolhas, acao, tons=None):
    """
    As escolhas depois do toque em acao: uma escolha liga ou desliga; o atalho do áudio novo corta a fala original e
    liga a música e a narração, e, ligado, desfaz (a fala original volta e a narração sai; a música fica); o estilo
    só vale entre os tons que aparecem (tons; sem eles, os de edicao_claude.tons_que_aparecem). A ação que não existe
    não muda nada.
    """
    feitas = normalizar(escolhas)
    if acao in ALTERNAVEIS:
        feitas[acao] = not feitas[acao]
    elif acao == AUDIO_NOVO:
        if audio_novo(feitas):
            feitas[FALA], feitas[NARRACAO] = True, False
        else:
            feitas[FALA], feitas[NARRACAO], feitas[MUSICA] = False, True, True
    elif str(acao).startswith(PREFIXO_DO_TOM):
        tom = acao[len(PREFIXO_DO_TOM):]
        if tom in (edicao_claude.tons_que_aparecem() if tons is None else tons):
            feitas[TOM] = tom
    return feitas


def acoes_validas():
    """As ações que um botão do painel pode mandar (o estilo, de qualquer tom: o que não aparece agora não muda nada)."""
    return set(ALTERNAVEIS) | {AUDIO_NOVO, EDITAR} | {PREFIXO_DO_TOM + tom for tom in edicao_claude.TONS}


def itens(completo=True):
    """As escolhas que o painel mostra: no Quero um vídeo 🎬 (completo=False), sem a voz do vídeo."""
    return ALTERNAVEIS if completo else (LEGENDA, NARRACAO, MUSICA)


def explicacao(completo=True):
    """As linhas que explicam cada item do painel (EXPLICACOES), só dos que ele mostra."""
    chaves = list(itens(completo)) + ([AUDIO_NOVO] if completo else [])
    linhas = [EXPLICACOES[chave] for chave in chaves]
    if completo:
        # Com a voz do vídeo tirada, a narração fica no lugar dela.
        linhas[chaves.index(NARRACAO)] = EXPLICACOES[NARRACAO][:-1] + ", ou no lugar da voz do vídeo, quando ela sai."
    return "\n".join(linhas)


def teclado(callback, escolhas, tons=None, nao=None, completo=True):
    """
    Os botões do painel: as escolhas, uma por linha (as quatro, ou, no Quero um vídeo 🎬, completo=False, sem a voz
    do vídeo e sem o atalho do áudio novo), o atalho do áudio novo, os estilos, três por linha, com o escolhido
    marcado, e o Editar assim ✂️ (e o Não embaixo, quando nao traz o callback_data dele). callback(acao) devolve o
    callback_data de cada botão.
    """
    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
    feitas = normalizar(escolhas)
    tons = edicao_claude.tons_que_aparecem() if tons is None else tons

    def botao(texto, acao):
        return InlineKeyboardButton(text=texto, callback_data=callback(acao))

    def escolha(chave):
        return botao(ROTULOS[chave][0 if feitas[chave] else 1], chave)

    linhas = [[escolha(chave)] for chave in itens(completo)]
    if completo:
        linhas.append([botao((MARCA if audio_novo(feitas) else "") + BOTAO_AUDIO_NOVO, AUDIO_NOVO)])
    estilos = [botao((MARCA if tom == feitas[TOM] else "") + nome, PREFIXO_DO_TOM + tom) for tom, nome in tons.items()]
    linhas += [estilos[i:i + 3] for i in range(0, len(estilos), 3)]
    linhas.append([botao(BOTAO_EDITAR, EDITAR)])
    if nao:
        linhas.append([InlineKeyboardButton(text="Não", callback_data=nao)])
    return InlineKeyboardMarkup(inline_keyboard=linhas)


def resumo(escolhas, completo=True):
    """As escolhas numa linha, para a mensagem de espera e a legenda do editado (no Quero um vídeo, sem a voz do vídeo)."""
    feitas = normalizar(escolhas)
    linha = (f"Legenda: {'sim' if feitas[LEGENDA] else 'não'} · Narração: {'sim' if feitas[NARRACAO] else 'não'} · "
             f"Música: {'sim' if feitas[MUSICA] else 'não'}")
    return linha + (f" · Voz do vídeo: {'manter' if feitas[FALA] else 'tirar'}" if completo else "")


def para_o_claude(escolhas):
    """O que vai no dados.json (o tom vai à parte, como antes): só o que serve à edição."""
    feitas = normalizar(escolhas)
    return {"legenda": feitas[LEGENDA], "narracao": feitas[NARRACAO], "musica": feitas[MUSICA],
            "fala_original": "manter" if feitas[FALA] else "cortar"}
