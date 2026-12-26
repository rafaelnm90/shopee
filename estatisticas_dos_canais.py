"""
As estatísticas que o Telegram dá ao dono de cada canal (a tela Estatísticas do app), em texto, para o Claude: quantos deixaram a
notificação ligada, quem entrou e quem saiu por dia, de onde vieram os membros novos (a busca, um link, os canais parecidos) e as
visualizações, e a que horas as pessoas olham o canal.

As visualizações de cada post o olhar_canais já conta; aqui está o que só o Telegram sabe, e o que faltava para medir o teste dos nomes
dos canais (P454 1): a parte de quem entrou pela busca. O Telegram só dá isto nos canais com membros bastantes (uns 500), e guarda os
números num servidor próprio. Só lê.

Usado por: olhar_canais (as vistas, toda segunda), com a conta principal, no divulgacao_canal. Decisão do Claude pela P449 1
(26/12/2026): DECISOES.md, Trabalho com o Claude.
"""
import json
import logging
from datetime import datetime

from fuso import fuso_horario

logger = logging.getLogger("Estatisticas_dos_Canais")

DIAS_NA_TABELA = 14                         # os últimos, um por linha; antes disso, só a soma
SEM_ESTATISTICAS = "O Telegram não dá as estatísticas deste canal: ele pede uns 500 membros."
# Os gráficos que contam, na ordem do texto: o campo do Telegram, o título e se o eixo é a hora do dia.
GRAFICOS = (("followers_graph", "Entraram e saíram, por dia", False),
            ("new_followers_by_source_graph", "De onde vieram os membros novos", False),
            ("mute_graph", "Calaram e voltaram a ligar a notificação", False),
            ("views_by_source_graph", "De onde vieram as visualizações", False),
            ("interactions_graph", "Visualizações e compartilhamentos, por dia", False),
            ("top_hours_graph", "A que horas as pessoas olham o canal (hora de Londres)", True))


class _NoServidorDasEstatisticas:
    """Quem pede as estatísticas: a própria conta ou, quando o canal as guarda noutro servidor do Telegram, a ligação com ele."""

    def __init__(self, client, servidor):
        self.client, self.servidor, self.ligacao = client, servidor, None

    async def __aenter__(self):
        if self.servidor:
            self.ligacao = await self.client._borrow_exported_sender(self.servidor)
            return self.ligacao.send
        return self.client

    async def __aexit__(self, *_erro):
        if self.ligacao:
            await self.client._return_exported_sender(self.ligacao)


def _colunas(grafico):
    """({nome: valores}, os valores do eixo) de um gráfico do Telegram; ({}, []) no que não veio."""
    try:
        dados = json.loads(grafico.json.data)
    except (AttributeError, TypeError, ValueError):
        return {}, []
    colunas = {coluna[0]: coluna[1:] for coluna in dados.get("columns") or [] if coluna}
    eixo = colunas.pop("x", [])
    nomes = dados.get("names") or {}
    return {str(nomes.get(chave, chave)): valores for chave, valores in colunas.items()}, eixo


def _dia(marca):
    """O dia de um ponto do eixo, que o Telegram conta em milésimos de segundo."""
    return datetime.fromtimestamp(marca / 1000, fuso_horario).strftime("%d/%m")


def _tabela(titulo, colunas, eixo, das_horas):
    """O gráfico em tabela: a soma de cada coluna e os últimos dias, ou, no das horas, cada hora."""
    if not colunas or not eixo or not any(any(valores) for valores in colunas.values()):
        return []
    nomes = sorted(colunas, key=lambda nome: -sum(abs(valor or 0) for valor in colunas[nome]))
    linhas = [f"### {titulo}", "", "| | " + " | ".join(nomes) + " |", "|---" * (len(nomes) + 1) + "|"]
    linha = lambda rotulo, valores: f"| {rotulo} | " + " | ".join(f"{valor or 0:g}" for valor in valores) + " |"
    if das_horas:
        return linhas + [linha(f"{int(hora):02d}h", [colunas[nome][lugar] for nome in nomes]) for lugar, hora in enumerate(eixo)] + [""]
    linhas.append(linha(f"soma de {len(eixo)} dias", [sum(valor or 0 for valor in colunas[nome]) for nome in nomes]))
    ultimos = range(max(0, len(eixo) - DIAS_NA_TABELA), len(eixo))
    return linhas + [linha(_dia(eixo[lugar]), [colunas[nome][lugar] for nome in nomes]) for lugar in ultimos] + [""]


def _antes_e_agora(nome, valor):
    return f"- {nome}: {valor.current:g} (no período de antes, {valor.previous:g})" if valor else ""


def montar(dados, graficos):
    """O texto das estatísticas: os números do alto da tela e os gráficos ({campo: gráfico}) em tabela."""
    ligada, linhas = dados.enabled_notifications, []
    if ligada and ligada.total:
        linhas.append(f"- notificação ligada: {ligada.part:g} de {ligada.total:g} ({100 * ligada.part / ligada.total:.0f}%)")
    linhas += [_antes_e_agora("membros", dados.followers), _antes_e_agora("visualizações por post", dados.views_per_post),
               _antes_e_agora("compartilhamentos por post", dados.shares_per_post),
               _antes_e_agora("reações por post", getattr(dados, "reactions_per_post", None))]
    linhas = [linha for linha in linhas if linha] + [""]
    for campo, titulo, das_horas in GRAFICOS:
        colunas, eixo = _colunas(graficos.get(campo))
        linhas += _tabela(titulo, colunas, eixo, das_horas)
    return "\n".join(linhas)


async def de_um_canal(client, entidade):
    """As estatísticas do canal em texto; SEM_ESTATISTICAS quando o Telegram não as dá, e "" quando a conversa não é um canal."""
    from telethon import utils
    from telethon.tl.functions.channels import GetFullChannelRequest
    from telethon.tl.functions.stats import GetBroadcastStatsRequest, LoadAsyncGraphRequest
    from telethon.tl.types import StatsGraphAsync
    if not getattr(entidade, "broadcast", False):
        return ""
    inteiro = (await client(GetFullChannelRequest(entidade))).full_chat
    if not getattr(inteiro, "can_view_stats", False):
        return SEM_ESTATISTICAS
    servidor = getattr(inteiro, "stats_dc", None)
    async with _NoServidorDasEstatisticas(client, servidor if servidor != client.session.dc_id else None) as pedir:
        dados = await pedir(GetBroadcastStatsRequest(utils.get_input_channel(await client.get_input_entity(entidade))))
        graficos = {}
        for campo, _titulo, _das_horas in GRAFICOS:
            grafico = getattr(dados, campo, None)
            # O gráfico grande vem só com a senha para pedi-lo.
            graficos[campo] = await pedir(LoadAsyncGraphRequest(grafico.token)) if isinstance(grafico, StatsGraphAsync) else grafico
    return montar(dados, graficos)
