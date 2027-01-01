"""
A skill em todas as edições (P434 1): o vídeo que o modo assistente manda no horário espera a edição do Claude com a
skill de edição do curso, como o vídeo de IA do robô (edicao_claude), e vai com a edição normal do robô quando o Claude
não pode editar.

O assistente prepara o vídeo como sempre (a escolha, a edição do servidor, num estilo sorteado, que aqui é a "normal",
os textos, os links e o comentário) e, no lugar de mandar, deixa o envio aqui (esperar): a edição normal fica de reserva
na pasta do envio, o vídeo como veio vai ao caminho do Claude (edicao_claude.guardar, o tipo VIDEO_DA_FONTE, com a vez da
narração e a frase do começo que a edição normal tirou, para as medições da P355 1 e da P390 1 seguirem iguais) e o envio
fica no banco (a chave CHAVE), com o que vai na mensagem. A tarefa de cada minuto (tarefa) olha a vez de cada envio
(edicao_claude.vez): com o editado do Claude, põe por cima dele a capa, a seta, a miniatura e a chamada do fim que a
edição normal fez (edicao_video.refazer_para_postar, sem perguntar de novo à IA) e manda; sem o Claude (30 min sem abrir
o pacote, 2 h depois de aberto sem o editado, ou o porquê de não dar), manda a edição normal. Mandado, o envio sai do
banco e do disco, e o vídeo sai do caminho do Claude.

O vídeo que o Rafael pede na hora não espera: o Enviar 1 Agora 📤 (P447 1) vai com a edição do servidor, num estilo sorteado,
e o envio fica aqui como a 2ª versão (SEGUNDA_VERSAO), sem a reserva: com o editado do Claude, ele vai ao privado dele, que
posta o que preferir; sem o Claude a tempo, nada mais vai, porque o vídeo já foi. O Quero um vídeo 🎬 do grupo dos amigos, o
dele também, vai só com a edição do servidor (27/12/2026).

O vídeo automático do Rafael (o do horário) é preparado ADIANTO antes da hora dele, para chegar na hora já com a edição do
Claude (mensagem dele de 24/12/2026: "pode ser editado via Claude qndo tiver crédito"): pronto antes, espera a hora
(entregar_em); na hora, sem o Claude ter aberto o pacote, vai a edição normal; com ele no meio da edição, ela ainda
espera ESPERA_DO_RAFAEL (10 min, P445 1), e, passou disso, a normal vai como a 1ª versão, com o aviso de que a do Claude
chega depois, e o envio fica esperando só a 2ª versão, como o pedido na hora (_entregar_a_primeira_versao). O pedido do
amigo vai só com a edição do servidor, sem a 2ª versão.

Só espera quem pode ser chamado na hora (a chave da chamada da P426 1): sem ela, o Claude não acorda, e o vídeo vai
com a edição normal, como antes. A bebida alcoólica, com a capa dos avisos (P43), também vai com a edição normal.

Quem usa: o assistente_shopee_video (esperar, pode_esperar) e o bot_mestre (configurar_dependencias, a tarefa de cada
minuto). Os nomes, os links e os textos ficam só no banco e no disco do servidor; o registro anota só rótulos.

Escolhas do Rafael (P434 1, P438 1, P445 1 e P447 1): DECISOES.md, Trabalho com o Claude.
"""
import asyncio
import logging
import os
import shutil
from datetime import datetime, timedelta

import db
import edicao_claude
import registro_processos
from fuso import fuso_horario

logger = logging.getLogger(__name__)

# Os envios que esperam o Claude, no banco: {ident: {"tipo", "video_id", "criado_em", ...}}.
CHAVE = "espera_do_claude"
# A edição normal de reserva de cada envio, fora do repositório.
PASTA = os.path.expanduser("~/shopee_video/esperando_o_claude")
RESERVA = "normal.mp4"
EDITADO = "com_o_claude.mp4"
# O envio que fica mais que isto (a tarefa parada, o caminho do Claude perdido) vai com a edição normal.
ESPERA_MAXIMA = timedelta(hours=6)
# O vídeo do horário é preparado este tanto antes dele, para o Claude editar com calma e ele chegar na hora (24/12/2026).
# DECISOES.md, Trabalho com o Claude.
ADIANTO = timedelta(minutes=60)
# Depois da hora, a edição do Claude que está no meio espera no máximo isto (P445 1, 21/12/2026: "Eu gostaria de vídeo
# rápido"): passou, vai a edição normal, e a do Claude chega depois, como a 2ª versão. DECISOES.md, Trabalho com o Claude.
ESPERA_DO_RAFAEL = timedelta(minutes=10)

# Quem pediu: o Rafael (o privado, com o Postei ✅, e o grupo, no pedido dele lá) ou um amigo do grupo.
DO_RAFAEL = "rafael"
DO_AMIGO = "amigo"
# O envio que já saiu com a edição do servidor e espera só a 2ª versão, a do Claude (P438 1, P445 1 e P447 1).
SEGUNDA_VERSAO = "segunda_versao"

# O registro, só com rótulos fixos (o checkup conta).
REGISTRO = "shopee_video"
PROCESSO = "edição do Claude: envio"
ESPERANDO = "esperando o Claude"
COM_O_CLAUDE = "com a edição do Claude"
COM_A_NORMAL = "com a edição normal"
NAO_SAIU = "não saiu"
SEM_ESPERAR = "não esperou"
COM_A_SEGUNDA_VERSAO = "2ª versão com a edição do Claude"
SEM_A_SEGUNDA_VERSAO = "sem a 2ª versão"
COM_A_NORMAL_ANTES = "com a edição normal, a do Claude depois"

bot_instance = None
ADMIN_ID = None


def configurar_dependencias(bot, scheduler, admin_id):
    """O bot e o Rafael para as mensagens, e a tarefa de cada minuto (a entrega de cada envio)."""
    global bot_instance, ADMIN_ID
    bot_instance, ADMIN_ID = bot, admin_id
    scheduler.add_job(tarefa, "interval", minutes=1, id="espera_do_claude", replace_existing=True, max_instances=1,
                      coalesce=True)


def _agora(agora=None):
    return agora or datetime.now(fuso_horario)


def pode_esperar():
    """O vídeo pode esperar o Claude? Só com a skill em todas as edições ligada e a chamada na hora pronta (P426 1)."""
    return bool(edicao_claude.LIGADA and edicao_claude.TODAS_AS_EDICOES and edicao_claude._chave_da_chamada())


def _momento(texto):
    """O momento guardado em texto (ISO, no horário de Brasília); None sem ele."""
    try:
        quando = datetime.fromisoformat(texto or "")
    except (TypeError, ValueError):
        return None
    return quando if quando.tzinfo else quando.replace(tzinfo=fuso_horario)


def ler():
    """Os envios que esperam o Claude ({ident: envio})."""
    valor = db.ler_config(CHAVE, {}) or {}
    return valor if isinstance(valor, dict) else {}


def _pasta(ident):
    nome = edicao_claude.nome_da_pasta(ident)
    return os.path.join(PASTA, nome) if nome else ""


def ident_do(video_id):
    """O nome do envio no caminho do Claude, pelo id do vídeo da fonte (o mesmo vídeo nunca vai duas vezes, P307)."""
    return edicao_claude.nome_da_pasta(f"fonte_{video_id}")


def esperar(envio, bruto, normal, foto=None, dados=None, agora=None):
    """
    Deixa o envio esperando o Claude: a edição normal (normal) de reserva na pasta do envio, o vídeo como veio (bruto)
    e a foto do anúncio no caminho do Claude, com os dados da edição (dados: a vez da narração, a frase do começo, o
    nome do produto; e, em por_cima, o que a edição normal põe em cima do corpo dele, para ele ver o vídeo como sai antes
    de devolver), e o envio no banco (envio: "tipo", "video_id" e o que a mensagem leva). True quando ficou
    esperando; False quando não deu (o vídeo vai com a edição normal, como antes). O envio da 2ª versão (SEGUNDA_VERSAO,
    P438 1) não guarda a reserva: a edição normal já foi.
    """
    ident = ident_do(envio.get("video_id"))
    pasta = _pasta(ident)
    segunda = bool(envio.get(SEGUNDA_VERSAO))
    if not ident or not pasta or (not segunda and (not normal or not os.path.isfile(normal))):
        return False
    try:
        os.makedirs(pasta, exist_ok=True)
        if not segunda:
            shutil.copyfile(normal, os.path.join(pasta, RESERVA))
    except OSError as e:
        logger.warning(f"⚠️ [Edição do Claude] A edição normal não ficou de reserva: {type(e).__name__}")
        shutil.rmtree(pasta, ignore_errors=True)
        return False
    if not edicao_claude.guardar(ident, edicao_claude.VIDEO_DA_FONTE, bruto, foto,
                                 dict(dados or {}, quem=envio.get("tipo"), por_cima=envio.get("refazer") or {}),
                                 agora=agora):
        shutil.rmtree(pasta, ignore_errors=True)
        registro_processos.registrar(REGISTRO, PROCESSO, SEM_ESPERAR, "o vídeo não foi guardado", ok=False,
                                     agora=agora)
        return False
    registro = dict(envio, ident=ident, criado_em=_agora(agora).isoformat())
    db.atualizar_config(CHAVE, lambda valor: valor.update({ident: registro}))
    registro_processos.registrar(REGISTRO, PROCESSO, ESPERANDO, envio.get("tipo", ""), ok=True, agora=agora)
    return True


def desistir(video_id):
    """O envio do vídeo sai da espera sem ir (o vídeo da 1ª versão do amigo não saiu, P438 1)."""
    ident = ident_do(video_id)
    if ident:
        _tirar(ident)


def _tirar(ident):
    """O envio sai do banco e do disco, e o vídeo sai do caminho do Claude."""
    db.atualizar_config(CHAVE, lambda valor: valor.pop(ident, None))
    pasta = _pasta(ident)
    if pasta:
        shutil.rmtree(pasta, ignore_errors=True)
    edicao_claude.largar(ident)


def _com_o_claude(ident, envio):
    """
    O vídeo com a edição do Claude por baixo e, por cima, a capa, a seta, a miniatura e a chamada do fim da edição
    normal, sem perguntar de novo à IA (o que ela guardou, "refazer"); a chamada fica de fora quando o Claude pediu, no
    vídeo em que a voz já a faz (edicao_claude.sem_a_chamada), e a miniatura entra no segundo que ele pediu, depois da
    frase do começo dele (edicao_claude.miniatura_em); o som dele pode já vir com o da capa (edicao_claude.som_da_capa). "" quando
    não saiu: vai a edição normal.
    """
    import edicao_video
    corpo, foto = edicao_claude.editado(ident), edicao_claude.foto(ident)
    guardado = envio.get("refazer")
    if not corpo or not foto or not guardado:
        return ""
    destino = os.path.join(_pasta(ident), EDITADO)
    # O corpo do Claude já tem o som dele (a fala, a música ou a narração): a música da edição normal não vai.
    guardado = dict(guardado, da_skill=True, musica="")
    # Os textos do corpo do Claude estão nos lugares dele, sem a caixinha da edição normal (caixinha_do_titulo).
    guardado["escolhas"] = {chave: valor for chave, valor in (guardado.get("escolhas") or {}).items() if chave != edicao_video.NA_CAIXINHA}
    if edicao_claude.sem_a_chamada(ident):
        guardado["textos"] = dict(guardado.get("textos") or {}, chamada="")
    if edicao_claude.miniatura_em(ident):
        guardado["escolhas"] = dict(guardado.get("escolhas") or {},
                                    **{edicao_video.MINIATURA_EM: edicao_claude.miniatura_em(ident)})
    if edicao_claude.som_da_capa(ident):
        guardado["som_da_capa"] = True
    with open(foto, "rb") as arquivo:
        imagem = arquivo.read()
    try:
        motivo, _como = edicao_video.refazer_para_postar(corpo, imagem, destino, guardado)
    except Exception as e:
        motivo = f"erro ({type(e).__name__})"
    if motivo or not os.path.isfile(destino):
        logger.warning("⚠️ [Edição do Claude] O editado não saiu com a capa e a seta: vai a edição normal.")
        edicao_claude.anotar_o_corpo_sem_a_edicao()
        return ""
    try:
        # O pronto é medido antes de ir; com defeito, ele vai (o Claude já o assistiu), e o checkup mostra o que achou.
        import olhar_critico
        olhar_critico.anotar(olhar_critico.defeitos(destino))
    except Exception as e:
        logger.warning(f"⚠️ [Edição do Claude] A conferência do vídeo pronto deu erro: {type(e).__name__}")
    return destino


async def _entregar_a_segunda_versao(ident, envio, vez, agora=None):
    """
    A 2ª versão do pedido do amigo (P438 1): com o editado do Claude, ela vai ao grupo, em resposta ao mesmo pedido;
    sem ele a tempo (ou sem sair com a capa e a seta), nada mais vai, porque o amigo já tem o vídeo com a edição
    normal. Devolve o rótulo do que foi.
    """
    import assistente_shopee_video as assistente
    arquivo = await asyncio.to_thread(_com_o_claude, ident, envio) if vez == edicao_claude.EDITADO else ""
    nota = edicao_claude.nao_deu(ident) or edicao_claude.aviso_do_claude(ident)
    if not arquivo:
        if nota:
            # A pessoa já tem o vídeo com a edição do robô: o que o Claude viu nele ainda chega antes de ela postar.
            try:
                await assistente.mandar_a_nota(bot_instance, envio, nota, admin_id=ADMIN_ID)
            except Exception as e:
                logger.warning(f"⚠️ [Edição do Claude] A nota não saiu: {type(e).__name__}")
        _tirar(ident)
        registro_processos.registrar(REGISTRO, PROCESSO, SEM_A_SEGUNDA_VERSAO, envio.get("tipo", ""), ok=None,
                                     agora=agora)
        return SEM_A_SEGUNDA_VERSAO
    try:
        await assistente.entregar_a_segunda_versao(bot_instance, envio, arquivo, admin_id=ADMIN_ID, nota=nota)
    except Exception as e:
        logger.warning(f"⚠️ [Edição do Claude] A 2ª versão não saiu: {type(e).__name__}")
        registro_processos.registrar(REGISTRO, PROCESSO, NAO_SAIU, type(e).__name__, ok=False, agora=agora)
        envio["falhas"] = int(envio.get("falhas") or 0) + 1
        if envio["falhas"] >= 3:
            _tirar(ident)
        else:
            db.atualizar_config(CHAVE, lambda valor: valor.update({ident: envio}) if ident in valor else None)
        return NAO_SAIU
    _tirar(ident)
    registro_processos.registrar(REGISTRO, PROCESSO, COM_A_SEGUNDA_VERSAO, envio.get("tipo", ""), ok=True,
                                 agora=agora)
    return COM_A_SEGUNDA_VERSAO


def _falhou(ident, envio, erro, agora=None):
    """O envio que não saiu tenta de novo na volta seguinte e desiste na terceira. Devolve o rótulo."""
    registro_processos.registrar(REGISTRO, PROCESSO, NAO_SAIU, type(erro).__name__, ok=False, agora=agora)
    envio["falhas"] = int(envio.get("falhas") or 0) + 1
    if envio["falhas"] >= 3:
        _tirar(ident)
    else:
        db.atualizar_config(CHAVE, lambda valor: valor.update({ident: envio}) if ident in valor else None)
    return NAO_SAIU


async def _entregar_a_primeira_versao(ident, envio, agora=None):
    """
    O vídeo do Rafael cuja edição do Claude passou de ESPERA_DO_RAFAEL (P445 1): a edição normal vai na hora, como a
    1ª versão, com o aviso de que a do Claude chega depois, e o envio fica esperando só a 2ª versão (SEGUNDA_VERSAO),
    sem a reserva. Devolve o rótulo do que foi.
    """
    import assistente_shopee_video as assistente
    reserva = os.path.join(_pasta(ident), RESERVA)
    if not os.path.isfile(reserva):
        _tirar(ident)
        registro_processos.registrar(REGISTRO, PROCESSO, NAO_SAIU, "sem a edição normal de reserva", ok=False,
                                     agora=agora)
        return NAO_SAIU
    try:
        await assistente.entregar_o_envio(bot_instance, ADMIN_ID, envio, reserva, agora=agora,
                                          aviso=assistente.AVISO_DA_SEGUNDA_VERSAO_DO_RAFAEL)
    except Exception as e:
        logger.warning(f"⚠️ [Edição do Claude] A 1ª versão não saiu: {type(e).__name__}")
        return _falhou(ident, envio, e, agora)
    envio = dict(envio, falhas=0, **{SEGUNDA_VERSAO: True})
    db.atualizar_config(CHAVE, lambda valor: valor.update({ident: envio}) if ident in valor else None)
    try:
        os.remove(reserva)
    except OSError:
        pass
    registro_processos.registrar(REGISTRO, PROCESSO, COM_A_NORMAL_ANTES, envio.get("tipo", ""), ok=True, agora=agora)
    return COM_A_NORMAL_ANTES


async def _entregar(ident, envio, vez, agora=None):
    """Manda o envio, com a edição do Claude ou a normal, e o tira da espera. Devolve o rótulo do que foi."""
    import assistente_shopee_video as assistente
    if envio.get(SEGUNDA_VERSAO):
        return await _entregar_a_segunda_versao(ident, envio, vez, agora)
    arquivo = await asyncio.to_thread(_com_o_claude, ident, envio) if vez == edicao_claude.EDITADO else ""
    como = COM_O_CLAUDE if arquivo else COM_A_NORMAL
    arquivo = arquivo or os.path.join(_pasta(ident), RESERVA)
    if not os.path.isfile(arquivo):
        _tirar(ident)
        registro_processos.registrar(REGISTRO, PROCESSO, NAO_SAIU, "sem a edição normal de reserva", ok=False,
                                     agora=agora)
        return NAO_SAIU
    # O estilo na legenda é o da edição do servidor: a do Claude tem o dela.
    levar = dict(envio, estilo="", do_claude=True, com_memes=edicao_claude.com_memes(ident), abertura=edicao_claude.abertura(ident)) \
        if como == COM_O_CLAUDE else envio
    # O que o Claude viu no vídeo e a pessoa precisa saber antes de postar (P430 1), também quando ele não o editou.
    nota = edicao_claude.nao_deu(ident) or edicao_claude.aviso_do_claude(ident)
    try:
        await assistente.entregar_o_envio(bot_instance, ADMIN_ID, levar, arquivo, agora=agora,
                                          aviso=assistente.nota_do_claude(nota))
    except Exception as e:
        logger.warning(f"⚠️ [Edição do Claude] O envio não saiu: {type(e).__name__}")
        registro_processos.registrar(REGISTRO, PROCESSO, NAO_SAIU, type(e).__name__, ok=False, agora=agora)
        envio["falhas"] = int(envio.get("falhas") or 0) + 1
        if envio["falhas"] >= 3:
            _tirar(ident)
        else:
            db.atualizar_config(CHAVE, lambda valor: valor.update({ident: envio}) if ident in valor else None)
        return NAO_SAIU
    _tirar(ident)
    registro_processos.registrar(REGISTRO, PROCESSO, como, envio.get("tipo", ""), ok=True, agora=agora)
    return como


async def tarefa(agora=None):
    """
    A volta de cada minuto: cada envio com o editado do Claude, ou sem o Claude a tempo, é mandado; o que ainda está no
    prazo espera. Devolve {o que foi: quantos}.
    """
    feitos = {}
    for ident, envio in list(ler().items()):
        idade = None
        try:
            vez = edicao_claude.vez(ident, agora)
            criado = _momento(envio.get("criado_em"))
            if criado is None:
                raise ValueError("envio sem a hora")
            # O vídeo com hora marcada conta a espera da hora dele; antes dela, nem o editado sai.
            horario = None if envio.get(SEGUNDA_VERSAO) else _momento(envio.get("entregar_em"))
            if horario and _agora(agora) < horario:
                continue
            idade = _agora(agora) - (horario or criado)
            velho = idade >= ESPERA_MAXIMA
        except (TypeError, ValueError):
            vez, velho = edicao_claude.PASSOU_DO_PRAZO, True
        if vez == edicao_claude.ESPERANDO and not velho:
            if (envio.get("tipo") == DO_RAFAEL and not envio.get(SEGUNDA_VERSAO) and idade is not None
                    and idade >= ESPERA_DO_RAFAEL):
                # P445 1: a edição do Claude passou de 10 min da hora; vai a normal, e a do Claude chega depois.
                resultado = await _entregar_a_primeira_versao(ident, envio, agora)
                feitos[resultado] = feitos.get(resultado, 0) + 1
            continue
        resultado = await _entregar(ident, envio, vez, agora)
        feitos[resultado] = feitos.get(resultado, 0) + 1
    return feitos
