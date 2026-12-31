"""rotinas.py e as rotinas de texto do bot_mestre: só as que o código conhece são agendadas e disparadas."""
import inspect
import re
from datetime import date, datetime
from types import SimpleNamespace

import pytest

import rotinas
from conftest import consultar, rodar

ANTIGA = "rotina_antiga_publico"


def test_toda_rotina_conhecida_tem_texto_no_codigo(bm):
    codigo = inspect.getsource(bm._disparar_mensagem)
    for tipo in rotinas.ROTINAS_PRINCIPAIS + rotinas.ROTINAS_VIRAIS + rotinas.ROTINAS_PUBLICO:
        assert f'"{tipo}"' in codigo, tipo
    assert rotinas.conhecida("campanha_pub_0_11.11") and not rotinas.conhecida(ANTIGA)


async def _sem_espera(*_a, **_k):
    """No lugar das pausas do código."""


def _config(bm, hoje):
    r = bm.ler_config_rotina()
    r.update({"pausado": False, "ultimo_bom_dia": hoje, "hora_ultimo_bom_dia": "06:00",
              "historico_diario": {"data": hoje, "contagem": {}},
              "incentivo": {"inicio": 8, "fim": 20, "frequencia": 2},
              ANTIGA: {"inicio": 8, "fim": 20, "frequencia": 5}})
    bm.salvar_config_rotina(r)


def test_chave_antiga_do_banco_nao_quebra_nem_entra_no_historico(bm, relogio, monkeypatch):
    relogio("15:00")
    hoje = datetime.now(bm.fuso_horario).strftime("%Y-%m-%d")
    _config(bm, hoje)

    async def gerar(prompt):
        pytest.fail("não devia pedir texto à IA")
    monkeypatch.setattr(bm, "gerar_mensagem_gemini", gerar)
    rodar(bm.disparar_mensagem(ANTIGA))
    assert ANTIGA not in bm.ler_config_rotina()["historico_diario"]["contagem"]
    linhas = bm.registro_processos.contagem("2000-01-01 00:00:00")
    assert any(l[2] == "ignorada (rotina sem texto no código)" and l[4] == 0 for l in linhas)


@pytest.mark.parametrize("na_fila", [0, 3])
def test_o_bom_dia_so_fala_de_videos_prontos_com_video_marcado_para_hoje(bm, relogio, monkeypatch, na_fila):
    # O Bom Dia do canal principal dizia "os vídeos de hoje estão prontos" também no dia sem nenhum vídeo na fila.
    relogio("07:10")
    monkeypatch.setattr(rotinas, "festa_do_dia", lambda *_a: None)   # num dia de festa, o pedido é outro (abaixo)
    _config(bm, "2000-01-01")
    pedidos, enviadas = [], []

    async def gerar(prompt):
        pedidos.append(prompt)
        return "Bom dia! ☀️"

    async def enviar(chat, texto, **_k):
        enviadas.append((chat, texto))
        return SimpleNamespace(message_id=1)
    monkeypatch.setattr(bm, "gerar_mensagem_gemini", gerar)
    monkeypatch.setattr(bm, "contar_videos_pendentes", lambda chat: na_fila if str(chat) == str(bm.GRUPO_ID) else 9)
    monkeypatch.setattr(bm, "bot", SimpleNamespace(send_message=enviar))
    monkeypatch.setattr(bm, "registrar_lixeira", lambda *_a: None)
    monkeypatch.setattr(bm.asyncio, "sleep", _sem_espera)
    rodar(bm.disparar_mensagem("bom_dia"))
    assert enviadas == [(bm.GRUPO_ID, "Bom dia! ☀️")]
    assert ("os vídeos de hoje estão prontos" in pedidos[0]) is (na_fila > 0)
    assert ("Não diga que há vídeos prontos" in pedidos[0]) is (na_fila == 0)


def _datas(ano):
    import epocas
    return [data for um in (ano, ano + 1) for data in epocas.datas_do_comercio(um)]


@pytest.mark.parametrize("tipo, dia, comeco", [
    ("bom_dia", date(2026, 12, 25), "Hoje é Natal. Crie uma mensagem de bom dia que comece por \"Feliz Natal\""),
    ("boa_noite", date(2026, 12, 24), "Hoje é a véspera de Natal. Crie uma mensagem de boa noite que comece por \"Feliz Natal\""),
    ("boa_noite", date(2026, 12, 25), "Hoje é Natal."), ("boa_noite", date(2026, 12, 31), "Hoje é o último dia do ano."),
    ("bom_dia", date(2027, 1, 1), "Hoje é Ano Novo."), ("bom_dia", date(2027, 3, 28), "Hoje é Páscoa."),
    ("bom_dia", date(2027, 5, 9), "Hoje é Dia das Mães."), ("boa_noite", date(2027, 8, 8), "Hoje é Dia dos Pais."),
    # A manhã da véspera, o dia comum, a data que não se deseja (o Dia do Consumidor, o Halloween) e as outras rotinas.
    ("bom_dia", date(2026, 12, 24), None), ("bom_dia", date(2026, 12, 26), None), ("boa_noite", date(2027, 5, 8), None),
    ("bom_dia", date(2027, 10, 31), None), ("incentivo", date(2026, 12, 25), None)])
def test_no_dia_de_festa_o_bom_dia_e_a_boa_noite_desejam_a_festa(tipo, dia, comeco):
    festa = rotinas.festa_do_dia(tipo, dia, _datas(dia.year))
    if comeco is None:
        assert festa is None
        return
    assert festa[0].startswith(comeco) and "Não fale de trabalho" in festa[0]
    assert festa[1].startswith("🧡 Feliz ") and festa[1].endswith("Bom dia!" if tipo == "bom_dia" else "Boa noite!")


@pytest.mark.parametrize("tipo, quando, respostas, enviada", [
    ("bom_dia", "2026-12-25 07:10", ["Feliz Natal! 🎄 Um dia lindo para você e a sua família."],
     "Feliz Natal! 🎄 Um dia lindo para você e a sua família."),
    # Sem a IA, vai o texto pronto da festa, e não o de todo dia, que fala dos posts.
    ("bom_dia", "2026-12-25 07:10", [None, None], "🧡 Feliz Natal para você e a sua família! Bom dia!"),
    ("boa_noite", "2026-12-31 21:40", [None, None], "🧡 Feliz Ano Novo para você e a sua família! Boa noite!")])
def test_a_mensagem_da_festa_sai_no_lugar_da_de_sempre(bm, monkeypatch, tipo, quando, respostas, enviada):
    import time_machine
    pedidos, enviadas = [], []

    async def gerar(prompt):
        pedidos.append(prompt)
        return respostas[min(len(pedidos), len(respostas)) - 1]

    async def enviar(chat, texto, **_k):
        enviadas.append((chat, texto))
        return SimpleNamespace(message_id=1)
    monkeypatch.setattr(bm, "gerar_mensagem_gemini", gerar)
    monkeypatch.setattr(bm, "contar_videos_pendentes", lambda chat: 3)
    monkeypatch.setattr(bm, "bot", SimpleNamespace(send_message=enviar))
    monkeypatch.setattr(bm, "registrar_lixeira", lambda *_a: None)
    monkeypatch.setattr(bm.asyncio, "sleep", _sem_espera)
    with time_machine.travel(datetime.strptime(quando, "%Y-%m-%d %H:%M").replace(tzinfo=bm.fuso_horario), tick=True):
        _config(bm, "2000-01-01")
        rodar(bm.disparar_mensagem(tipo))
    assert enviadas == [(bm.GRUPO_ID, enviada)]
    assert "vídeos" not in pedidos[0] and "links para amanhã" not in pedidos[0] and "Feliz " in pedidos[0]


def test_o_prompt_do_gemini_saiu_dos_canais_e_dos_paineis(bm, relogio, Est):
    # O Gemini acabou com os Gems, e o Rafael pediu para tirar o convite e os botões do prompt (28/12/2026). A chave que ficou no banco
    # não ganha horário nem sai.
    relogio("08:00")
    _config(bm, datetime.now(bm.fuso_horario).strftime("%Y-%m-%d"))
    guardado = bm.ler_config_rotina()
    guardado.update({tipo: {"inicio": 8, "fim": 22, "frequencia": 1} for tipo in ("divulgar_gem", "divulgar_gem_viral")})
    bm.salvar_config_rotina(guardado)
    assert not rotinas.conhecida("divulgar_gem") and not rotinas.conhecida("divulgar_gem_viral")
    telas = []

    async def responder(texto, reply_markup=None, **_mais):
        telas.append(texto + " | " + " | ".join(botao.text for linha in reply_markup.keyboard for botao in linha))
    mensagem = SimpleNamespace(from_user=SimpleNamespace(id=bm.ADMIN_ID), text="", answer=responder)
    for painel in (bm.gerenciar_rotina, bm.gerenciar_rotina_espiao):
        est = Est()
        for tela in (painel, bm.submenu_editar_rotinas, bm.submenu_disparos_manuais):
            rodar(tela(mensagem, est))
    assert len(telas) == 6 and "Editar Isca de Cupons" in telas[1] and "Disparar Isca de Cupons 🎫" in telas[5]
    assert not any(re.search(r"\bgem\b|prompt|gemini", tela, re.IGNORECASE) for tela in telas), telas
    assert not any(tipo.startswith("divulgar_gem") for tipo in bm.TIPOS_DOS_BOTOES_DE_EDITAR.values())
    with open(bm.__file__, encoding="utf-8") as codigo:
        assert "gemini.google.com" not in codigo.read()


@pytest.mark.parametrize("dia, epoca", [
    (date(2026, 12, 23), "23/12, no verão, com as escolas de férias"), (date(2026, 12, 14), "14/12, na primavera"),
    (date(2027, 1, 12), "12/01, no verão, com as escolas de férias até a volta às aulas, em fevereiro"),
    (date(2027, 2, 5), "05/02, no verão"), (date(2027, 3, 20), "20/03, no outono"), (date(2027, 7, 9),
                                                                                     "09/07, no inverno, com as escolas de férias"),
    (date(2027, 9, 22), "22/09, na primavera")])
def test_a_epoca_do_ano_no_brasil(dia, epoca):
    assert rotinas.epoca_do_ano(dia) == epoca


def test_chave_antiga_do_banco_nao_ganha_horario(bm, relogio):
    relogio("10:00")
    hoje = datetime.now(bm.fuso_horario).strftime("%Y-%m-%d")
    _config(bm, hoje)

    async def cenario():
        bm.scheduler.start()
        try:
            bm.agendar_tarefas_diarias("principal")
            return [job.id for job in bm.scheduler.get_jobs()]
        finally:
            bm.scheduler.shutdown(wait=False)
    ids = rodar(cenario())
    assert any(i.startswith("job_rotina_incentivo_") for i in ids)
    assert not any(ANTIGA in i for i in ids)


class Parou(Exception):
    pass


def _viral_ate_a_ia(bm, monkeypatch):
    """Sem vídeo na fila (sem intercalação); a IA levanta Parou, sinal de que a rotina ia sair."""
    monkeypatch.setattr(bm, "contar_videos_pendentes", lambda chat: 0)

    async def gerar(prompt):
        raise Parou()
    monkeypatch.setattr(bm, "gerar_mensagem_gemini", gerar)


def _historico(bm, hoje, contagem):
    r = bm.ler_config_rotina()
    r.update({"pausado_viral": False, "historico_diario": {"data": hoje, "contagem": contagem}})
    bm.salvar_config_rotina(r)


def test_mesmo_assunto_em_seguida_sai_depois_da_proxima_de_outro_assunto(bm, relogio, monkeypatch):
    # Escolha do Rafael (23/10): a rotina segura e sai depois da próxima de outro assunto.
    relogio("11:00")
    agora = datetime.now(bm.fuso_horario)
    hoje = agora.strftime("%Y-%m-%d")
    _viral_ate_a_ia(bm, monkeypatch)
    _historico(bm, hoje, {"promo_publico_viral": ["09:00"], "link_grupo_viral": ["10:00"],
                          "incentivo": ["10:30"]})      # outro canal não conta

    async def cenario():
        bm.scheduler.start()
        try:
            outra = agora.replace(hour=14, minute=0, second=0, microsecond=0)
            bm.scheduler.add_job(bm.disparar_mensagem, 'date', run_date=outra, args=["promo_principal"],
                                 id="job_rotina_promo_principal_0")
            await bm.disparar_mensagem("link_grupo_viral")
            return [(j.id, j.next_run_time.astimezone(bm.fuso_horario)) for j in bm.scheduler.get_jobs()]
        finally:
            bm.scheduler.shutdown(wait=False)
    jobs = dict(rodar(cenario()))
    adiado = next(quando for ident, quando in jobs.items() if ident.startswith("job_rotina_link_grupo_viral_seguido_"))
    assert "14:10" <= adiado.strftime("%H:%M") <= "14:25"
    assert bm.descobrir_escopo_job(next(i for i in jobs if "_seguido_" in i)) == "viral"
    assert bm.ler_config_rotina()["historico_diario"]["contagem"]["link_grupo_viral"] == ["10:00"]
    linhas = bm.registro_processos.contagem("2000-01-01 00:00:00")
    assert any(l[1] == "rotina Viral" and l[2] == "adiada (mesmo assunto em seguida)" for l in linhas)


@pytest.mark.parametrize("contagem, forcar, com_outra, anotada", [
    ({"link_grupo_viral": ["10:00"]}, False, False, True),                                  # nenhuma outra marcada
    ({"link_grupo_viral": ["09:00"], "promo_publico_viral": ["10:00"]}, False, True, False),  # a anterior é de outro assunto
    ({"link_grupo_viral": ["10:00"]}, True, True, False),                                   # disparo manual
])
def test_sem_assunto_seguido_ou_sem_outra_marcada_sai_na_hora(bm, relogio, monkeypatch, contagem, forcar, com_outra,
                                                             anotada):
    relogio("11:00")
    agora = datetime.now(bm.fuso_horario)
    _viral_ate_a_ia(bm, monkeypatch)
    _historico(bm, agora.strftime("%Y-%m-%d"), contagem)

    async def cenario():
        bm.scheduler.start()
        try:
            if com_outra:
                bm.scheduler.add_job(bm.disparar_mensagem, 'date', args=["promo_principal"],
                                     run_date=agora.replace(hour=14, minute=0, second=0, microsecond=0),
                                     id="job_rotina_promo_principal_0")
            await bm.disparar_mensagem("link_grupo_viral", forcar=forcar)
        finally:
            bm.scheduler.shutdown(wait=False)
    with pytest.raises(Parou):
        rodar(cenario())
    # A que sai em seguida porque não havia outra marcada fica anotada: o checkup não a cobra.
    linhas = bm.registro_processos.contagem("2000-01-01 00:00:00")
    assert any(l[1] == "rotina Viral" and l[2] == bm.rotinas.EM_SEGUIDA_SEM_OUTRO for l in linhas) == anotada


def test_ligar_o_bot_mantem_os_horarios_das_rotinas_de_hoje(bm, relogio):
    # 24/10: com muitos deploys no dia, cada reinício sorteava de novo e empurrava a rotina
    # para o meio da lacuna que sobrava, até depois do Boa Noite (promo_publico 0 de 1).
    from datetime import timedelta
    relogio("10:00")
    hoje = datetime.now(bm.fuso_horario).strftime("%Y-%m-%d")
    _config(bm, hoje)

    def horarios():
        return {job.id: job.next_run_time for job in bm.scheduler.get_jobs() if job.id.startswith("job_rotina_incentivo_")}

    async def cenario():
        bm.scheduler.start()
        try:
            bm.agendar_tarefas_diarias("principal")
            antes = horarios()
            # O deploy: o bot liga de novo e refaz a grade.
            bm.agendar_tarefas_diarias("principal", manter_horarios=True)
            depois = horarios()
            # Um horário que passou com o bot fora do ar sai daqui a poucos minutos.
            grade = bm.db.ler_config(bm.CHAVE_HORARIOS_ROTINAS)
            primeiro = sorted(grade["horarios"])[0]
            grade["horarios"][primeiro] = f"{hoje} 09:00:00"
            bm.db.salvar_config(bm.CHAVE_HORARIOS_ROTINAS, grade)
            bm.agendar_tarefas_diarias("principal", manter_horarios=True)
            atrasado = bm.scheduler.get_job(primeiro).next_run_time
            return antes, depois, atrasado
        finally:
            bm.scheduler.shutdown(wait=False)

    antes, depois, atrasado = rodar(cenario())
    assert len(antes) == 2 and antes == depois
    agora = datetime.now(bm.fuso_horario)
    assert agora + timedelta(minutes=2, seconds=-2) <= atrasado <= agora + timedelta(minutes=5, seconds=1)


def test_rotinas_atrasadas_pelo_reinicio_saem_espacadas_no_mesmo_canal(bm, relogio):
    # 25/10: depois de um deploy, as rotinas que passaram saíam "daqui a 2 a 5 min"; duas no
    # mesmo segundo saíram coladas no Viral (0 min). Agora ficam a 10 min ou mais no canal.
    from datetime import timedelta
    relogio("10:00")
    agora = datetime.now(bm.fuso_horario)
    hoje = agora.strftime("%Y-%m-%d")
    passou = f"{hoje} 09:00:00"
    bm.db.salvar_config(bm.CHAVE_HORARIOS_ROTINAS, {"data": hoje, "horarios": {
        "job_rotina_link_grupo_viral_0": passou, "job_rotina_promo_principal_0": passou,
        "job_rotina_promo_publico_viral_0": passou, "job_rotina_incentivo_0": passou}})
    viral = sorted(bm.horario_da_rotina(j, agora, True) for j in (
        "job_rotina_link_grupo_viral_0", "job_rotina_promo_principal_0", "job_rotina_promo_publico_viral_0"))
    assert all((b - a) >= timedelta(minutes=bm.ESPACO_DAS_ATRASADAS) for a, b in zip(viral, viral[1:]))
    assert agora + timedelta(minutes=2, seconds=-2) <= viral[0] <= agora + timedelta(minutes=5, seconds=1)
    # Outro canal não espera pelo Viral.
    principal = bm.horario_da_rotina("job_rotina_incentivo_0", agora, True)
    assert principal <= agora + timedelta(minutes=5, seconds=1)


def test_duas_rotinas_do_mesmo_canal_juntas_saem_uma_de_cada_vez(bm, monkeypatch):
    # A segunda espera a primeira terminar: assim já vê o último post como texto na
    # intercalação, em vez de as duas passarem juntas.
    import asyncio
    passos = []

    async def disparo(tipo, forcar=False):
        passos.append(("começa", tipo))
        await asyncio.sleep(0.05)
        passos.append(("acaba", tipo))
    monkeypatch.setattr(bm, "_disparar_mensagem", disparo)

    async def juntas(*tipos):
        await asyncio.gather(*(bm.disparar_mensagem(t) for t in tipos))
    rodar(juntas("link_grupo_viral", "promo_principal"))          # as duas do Viral
    assert [p[0] for p in passos] == ["começa", "acaba", "começa", "acaba"]
    passos.clear()
    rodar(juntas("link_grupo_viral", "incentivo"))                # canais diferentes não esperam
    assert [p[0] for p in passos] == ["começa", "começa", "acaba", "acaba"]


def test_rotina_do_principal_depois_do_boa_noite_fica_no_registro(bm, relogio, monkeypatch):
    relogio("22:30")
    hoje = datetime.now(bm.fuso_horario).strftime("%Y-%m-%d")
    _config(bm, hoje)
    r = bm.ler_config_rotina()
    r["ultimo_boa_noite"] = hoje
    bm.salvar_config_rotina(r)
    monkeypatch.setattr(bm, "contar_videos_pendentes", lambda chat: 0)
    rodar(bm.disparar_mensagem("incentivo"))
    linhas = bm.registro_processos.contagem("2000-01-01 00:00:00")
    assert any(l[2] == "fora do expediente (depois do Boa Noite)" and l[3] == "incentivo" for l in linhas)


def _texto_por_ultimo_e_video_na_fila(bm, monkeypatch):
    """O último post do canal foi texto e há vídeo do dia na fila: a intercalação segura a rotina."""
    monkeypatch.setattr(bm, "contar_videos_pendentes", lambda chat: 2)
    monkeypatch.setattr(bm, "obter_ultimo_post", lambda chat: "texto")

    async def gerar(prompt):
        raise Parou()
    monkeypatch.setattr(bm, "gerar_mensagem_gemini", gerar)


def _disparos(bm, tipo, horas, boa_noite=None):
    """
    Dispara a rotina em cada hora de horas (o relógio anda entre um e outro, como o bot que
    tenta de novo) e devolve, de cada uma, o horário do novo disparo ou "saiu".
    """
    import time_machine
    from conftest import _instante

    async def cenario():
        bm.scheduler.start()
        try:
            if boa_noite:
                bm.scheduler.add_job(bm.disparar_mensagem, 'cron', hour=boa_noite[0], minute=boa_noite[1],
                                     timezone=bm.FUSO_STR, args=["boa_noite"], id="job_rotina_boa_noite_0")
            resultados = []
            for hora in horas:
                with time_machine.travel(_instante(hora), tick=True):
                    try:
                        await bm.disparar_mensagem(tipo)
                    except Parou:
                        resultados.append("saiu")
                        continue
                    adiados = [j for j in bm.scheduler.get_jobs() if "_intercalado_" in j.id]
                    resultados.append(adiados[0].next_run_time.astimezone(bm.fuso_horario).strftime("%H:%M:%S"))
                    for job in adiados:
                        job.remove()
            return resultados
        finally:
            bm.scheduler.shutdown(wait=False)
    return rodar(cenario())


def test_rotina_espera_o_video_no_maximo_1_hora_e_depois_sai(bm, relogio, monkeypatch):
    # 29/10, Canal Afiliados: com 1 ou 2 vídeos por dia, a rotina esperava um vídeo o dia todo
    # e se perdia depois do Boa Noite (2 de 9 até as 16:31). Escolha do Rafael (P84): espera no
    # máximo 1 h. Cada disparo aqui é uma chamada nova, como depois de um reinício do bot: a
    # espera fica no banco e não começa de novo.
    relogio("14:00")
    hoje = datetime.now(bm.fuso_horario).strftime("%Y-%m-%d")
    _config(bm, hoje)
    _texto_por_ultimo_e_video_na_fila(bm, monkeypatch)
    primeiro, segundo, terceiro = _disparos(bm, "incentivo", ["14:00", "14:50", "15:01"])
    assert "14:20:00" <= primeiro <= "14:45:59"
    assert segundo == "15:00:00"                     # o novo disparo não passa de 1 h de espera
    assert terceiro == "saiu"
    assert bm.ler_config_rotina()["historico_diario"]["contagem"]["incentivo"] == ["15:01"]
    linhas = bm.registro_processos.contagem("2000-01-01 00:00:00")
    assert any(l[2] == "sem esperar mais o vídeo (1 h)" and l[3] == "incentivo" for l in linhas)
    # Saiu: a próxima do mesmo assunto espera do zero.
    assert "incentivo" not in bm.db.ler_config(bm.CHAVE_ESPERA_PELO_VIDEO)["desde"]


@pytest.mark.parametrize("tipo, horas, boa_noite, adiado, motivo", [
    ("incentivo", ["19:50", "20:00:30"], None, "20:00:00", "fim da janela"),            # janela 8h às 20h
    ("link_grupo", ["20:30", "20:41"], (21, 10), "20:40:00", "antes do Boa Noite"),     # janela 9h às 21h
    ("link_grupo_viral", ["20:45", "21:00:30"], (21, 10), "21:00:00", "fim da janela"),  # o Viral não tem Boa Noite
])
def test_a_espera_pelo_video_nao_passa_do_fim_da_janela_nem_do_boa_noite(bm, relogio, monkeypatch, tipo, horas,
                                                                       boa_noite, adiado, motivo):
    relogio(horas[0])
    hoje = datetime.now(bm.fuso_horario).strftime("%Y-%m-%d")
    _config(bm, hoje)
    _texto_por_ultimo_e_video_na_fila(bm, monkeypatch)
    assert _disparos(bm, tipo, horas, boa_noite) == [adiado, "saiu"]
    linhas = bm.registro_processos.contagem("2000-01-01 00:00:00")
    assert any(l[2] == f"sem esperar mais o vídeo ({motivo})" and l[3] == tipo for l in linhas)


# As janelas que o Rafael usa no Canal Afiliados (vídeo de 29/10, 16:44).
JANELAS_DO_CANAL = {"bom_dia": (7, 8, 1), "incentivo": (10, 20, 2), "link_grupo": (9, 21, 1),
                    "promo_viral": (10, 20, 1), "promo_publico": (10, 20, 1), "promo_achadinhos": (10, 20, 1),
                    "boa_noite": (21, 23, 1)}


def _janelas_do_canal(bm, **extras):
    r = bm.ler_config_rotina()
    r.update({tipo: {"inicio": i, "fim": f, "frequencia": q} for tipo, (i, f, q) in JANELAS_DO_CANAL.items()})
    r.update({"pausado": False, "historico_diario": {"data": "", "contagem": {}}}, **extras)
    bm.salvar_config_rotina(r)


def _horarios_do_principal(bm):
    async def cenario():
        bm.scheduler.start()
        try:
            bm.agendar_tarefas_diarias("principal")
            return {j.id: j.next_run_time.astimezone(bm.fuso_horario) for j in bm.scheduler.get_jobs()
                    if j.id.startswith("job_rotina_")}
        finally:
            bm.scheduler.shutdown(wait=False)
    return rodar(cenario())


def test_rotinas_do_canal_afiliados_saem_na_janela_do_painel(bm, relogio):
    # 29/10: no Canal Afiliados a janela do painel não entrava no sorteio, e uma rotina de 10h
    # às 20h podia sair às 9:45. Escolha do Rafael (P85): cada uma sai na janela dela.
    import random
    from datetime import timedelta
    relogio("00:30")
    _janelas_do_canal(bm)
    for semente in range(30):
        random.seed(semente)
        horarios = _horarios_do_principal(bm)
        rotinas_do_dia = {ident: quando for ident, quando in horarios.items()
                          if not ident.startswith(("job_rotina_bom_dia", "job_rotina_boa_noite"))}
        assert len(rotinas_do_dia) == 6, semente
        for ident, quando in rotinas_do_dia.items():
            inicio, fim, _q = JANELAS_DO_CANAL[ident[len("job_rotina_"):].rsplit("_", 1)[0]]
            assert inicio * 60 <= quando.hour * 60 + quando.minute <= fim * 60, (semente, ident, quando)
        todas = sorted(horarios.values())
        assert all(b - a >= timedelta(minutes=10) for a, b in zip(todas, todas[1:])), semente


def test_rotina_com_a_janela_de_hoje_ja_passada_sai_logo_antes_do_boa_noite(bm, relogio):
    # O bot fora do ar ou o painel editado depois do fim da janela: a rotina sai logo, antes do
    # Boa Noite, para não se perder.
    relogio("20:30")
    hoje = datetime.now(bm.fuso_horario).strftime("%Y-%m-%d")
    _janelas_do_canal(bm, ultimo_bom_dia=hoje, hora_ultimo_bom_dia="07:30")
    horarios = _horarios_do_principal(bm)
    boa_noite = horarios["job_rotina_boa_noite_0"]
    incentivos = [quando for ident, quando in horarios.items() if ident.startswith("job_rotina_incentivo_")]
    assert len(incentivos) == 2
    agora = datetime.now(bm.fuso_horario)
    assert all(agora < quando < boa_noite for quando in incentivos)


def _jobs_depois_de(bm, tipo, **kwargs):
    async def cenario():
        bm.scheduler.start()
        try:
            await bm.disparar_mensagem(tipo, **kwargs)
            return {j.id: j.next_run_time.astimezone(bm.fuso_horario) for j in bm.scheduler.get_jobs()}
        finally:
            bm.scheduler.shutdown(wait=False)
    return rodar(cenario())


def test_rotina_a_menos_de_10_min_da_ultima_do_canal_espera_completar(bm, relogio, monkeypatch):
    # 26/10, Viral: uma rotina às 21:39 e a promo_publico_viral às 21:48. Sem vídeo do dia na
    # fila, a intercalação não segurava. As rotinas saem espaçadas (DECISOES.md).
    relogio("21:48")
    agora = datetime.now(bm.fuso_horario)
    _viral_ate_a_ia(bm, monkeypatch)
    _historico(bm, agora.strftime("%Y-%m-%d"), {"link_grupo_viral": ["21:39"], "incentivo": ["21:47"]})
    jobs = _jobs_depois_de(bm, "promo_publico_viral")
    adiado = next(quando for ident, quando in jobs.items()
                  if ident.startswith("job_rotina_promo_publico_viral_reagendado_"))
    assert "21:50" <= adiado.strftime("%H:%M") <= "21:59"
    assert bm.descobrir_escopo_job(next(i for i in jobs if "_reagendado_" in i)) == "viral"
    assert "promo_publico_viral" not in bm.ler_config_rotina()["historico_diario"]["contagem"]
    linhas = bm.registro_processos.contagem("2000-01-01 00:00:00")
    assert any(l[1] == "rotina Viral" and l[2] == "adiada (espaçamento)" for l in linhas)


@pytest.mark.parametrize("hora, contagem, forcar", [
    ("21:50", {"link_grupo_viral": ["21:39"]}, False),       # 11 min depois: sai
    ("21:48", {"incentivo": ["21:45"]}, False),               # a de 3 min atrás é de outro canal
    ("21:48", {"link_grupo_viral": ["21:39"]}, True),        # disparo manual
])
def test_rotina_espacada_ou_de_outro_canal_sai_na_hora(bm, relogio, monkeypatch, hora, contagem, forcar):
    relogio(hora)
    _viral_ate_a_ia(bm, monkeypatch)
    _historico(bm, datetime.now(bm.fuso_horario).strftime("%Y-%m-%d"), contagem)
    with pytest.raises(Parou):
        _jobs_depois_de(bm, "promo_publico_viral", forcar=forcar)


def test_rotina_espera_o_tempo_que_o_telegram_pede_e_tenta_de_novo(bm, monkeypatch):
    # 26/10, Viral: link_grupo_viral falhou com TelegramRetryAfter e se perdeu.
    from aiogram.exceptions import TelegramRetryAfter
    from aiogram.methods import SendMessage
    esperas, tentativas = [], []

    async def dormir(segundos):
        esperas.append(segundos)
    monkeypatch.setattr(bm.asyncio, "sleep", dormir)

    def envio(pede):
        async def enviar():
            tentativas.append(1)
            if len(tentativas) == 1:
                raise TelegramRetryAfter(method=SendMessage(chat_id=1, text="x"), message="Flood", retry_after=pede)
            return "enviada"
        return enviar

    assert rodar(bm.com_espera_do_telegram(envio(7))) == "enviada"
    assert esperas == [8] and len(tentativas) == 2
    # Espera longa demais: não segura a rotina, a falha fica no registro como antes.
    tentativas.clear()
    with pytest.raises(TelegramRetryAfter):
        rodar(bm.com_espera_do_telegram(envio(bm.ESPERA_MAXIMA_DO_TELEGRAM + 1)))
    assert len(tentativas) == 1


# As janelas do Viral e do Grupo Público, com uma rotina de 3 por dia: a última de cada rodada do
# sorteio pode ser do mesmo assunto da anterior, e o espaçamento entre elas (1 a 2 h) a empurrava.
JANELAS_DO_VIRAL = {"promo_principal": (10, 20, 2), "link_grupo_viral": (9, 21, 2),
                    "promo_publico_viral": (10, 20, 1), "promo_achadinhos_viral": (10, 20, 3)}
JANELAS_DO_PUBLICO = {"link_grupo_publico": (9, 21, 2), "promo_principal_publico": (10, 20, 1),
                      "promo_viral_publico": (10, 20, 1), "promo_achadinhos_publico": (10, 20, 3)}


def _horarios_do_escopo(bm, escopo):
    async def cenario():
        bm.scheduler.start()
        try:
            bm.agendar_tarefas_diarias(escopo)
            return {j.id: j.next_run_time.astimezone(bm.fuso_horario) for j in bm.scheduler.get_jobs()
                    if j.id.startswith("job_rotina_")}
        finally:
            bm.scheduler.shutdown(wait=False)
    return rodar(cenario())


@pytest.mark.parametrize("escopo, janelas", [("viral", JANELAS_DO_VIRAL), ("publico", JANELAS_DO_PUBLICO)])
def test_rotinas_do_viral_e_do_grupo_publico_saem_na_janela_do_painel(bm, relogio, escopo, janelas):
    # 09/11, Viral: promo_achadinhos_viral saiu às 21:10 com a janela das 10h às 20h. O sorteio
    # empurrava a rotina do mesmo assunto da anterior de 1 a 2 h, sem olhar o fim da janela.
    # Escolha do Rafael (P85, refeita como P94): cada rotina sai na janela dela no painel.
    import random
    relogio("00:30")
    r = bm.ler_config_rotina()
    r.update({tipo: {"inicio": i, "fim": f, "frequencia": q} for tipo, (i, f, q) in janelas.items()})
    r.update({"historico_diario": {"data": "", "contagem": {}}})
    bm.salvar_config_rotina(r)
    for semente in range(40):
        random.seed(semente)
        horarios = _horarios_do_escopo(bm, escopo)
        do_escopo = {ident: quando for ident, quando in horarios.items()
                     if ident[len("job_rotina_"):].rsplit("_", 1)[0] in janelas}
        assert len(do_escopo) == sum(q for _i, _f, q in janelas.values()), semente
        for ident, quando in do_escopo.items():
            inicio, fim, _q = janelas[ident[len("job_rotina_"):].rsplit("_", 1)[0]]
            assert inicio * 60 <= quando.hour * 60 + quando.minute <= fim * 60, (semente, ident, quando)


def test_mesmo_assunto_nao_espera_outro_assunto_marcado_depois_do_fim_da_janela(bm, relogio, monkeypatch):
    # 09/11, Viral: promo_achadinhos_viral (janela 10h às 20h) foi adiada às 18:02 para depois da
    # próxima de outro assunto, e saiu depois das 20h. A espera, como a do vídeo (P93), não passa
    # do fim da janela dela (P94): com o outro assunto só depois do fim, ela sai na hora.
    relogio("19:30")
    agora = datetime.now(bm.fuso_horario)
    _viral_ate_a_ia(bm, monkeypatch)
    _historico(bm, agora.strftime("%Y-%m-%d"), {"promo_achadinhos_viral": ["19:00"]})

    async def cenario(outra):
        bm.scheduler.start()
        try:
            bm.scheduler.add_job(bm.disparar_mensagem, 'date', args=["link_grupo_viral"], id="job_rotina_link_grupo_viral_0",
                                 run_date=agora.replace(hour=outra[0], minute=outra[1], second=0, microsecond=0))
            await bm.disparar_mensagem("promo_achadinhos_viral")
            return {j.id: j.next_run_time.astimezone(bm.fuso_horario) for j in bm.scheduler.get_jobs()}
        finally:
            bm.scheduler.shutdown(wait=False)
    with pytest.raises(Parou):
        rodar(cenario((21, 0)))
    linhas = bm.registro_processos.contagem("2000-01-01 00:00:00")
    assert any(l[1] == "rotina Viral" and l[2] == bm.rotinas.EM_SEGUIDA_FIM_DA_JANELA for l in linhas)
    # O outro assunto antes do fim: espera por ele, mas sai até o fim da janela.
    jobs = rodar(cenario((19, 50)))
    adiado = next(quando for ident, quando in jobs.items()
                  if ident.startswith("job_rotina_promo_achadinhos_viral_seguido_"))
    assert adiado.strftime("%H:%M:%S") == "20:00:00"


def test_rotina_adiada_apagada_pela_grade_nova_fica_no_registro_e_os_jobs_tem_folga(bm, monkeypatch, relogio):
    # 05/12/2026: a promo_principal do Viral foi adiada às 19:28 e às 19:48 e não saiu mais, sem nada no registro. O
    # adiamento ganha a folga dos jobs de hora (o loop ocupado na hora não o descarta), e a grade nova do dia que o
    # apaga antes de sair fica no registro (ADIADA_APAGADA), para o checkup mostrar.
    relogio("19:48")
    agora = datetime.now(bm.fuso_horario)
    hoje = agora.strftime("%Y-%m-%d")
    _viral_ate_a_ia(bm, monkeypatch)
    _historico(bm, hoje, {"promo_principal": ["10:00", "12:00", "15:00", "18:00"]})
    monkeypatch.setattr(bm, "contar_videos_pendentes", lambda chat: 2)
    monkeypatch.setattr(bm, "obter_ultimo_post", lambda chat: "texto")

    async def cenario():
        bm.scheduler.start()
        try:
            await bm.disparar_mensagem("promo_principal")
            adiado = next(j for j in bm.scheduler.get_jobs() if j.id.startswith("job_rotina_promo_principal_intercalado_"))
            folga = (adiado.misfire_grace_time, adiado.coalesce)
            bm.agendar_tarefas_diarias("viral")
            return folga, bm.scheduler.get_job(adiado.id)
        finally:
            bm.scheduler.shutdown(wait=False)
    folga, depois = rodar(cenario())
    assert folga == (bm.FOLGA_DOS_JOBS_DE_HORA, True) and depois is None
    assert consultar("SELECT COUNT(*) FROM registro_processos WHERE resultado = ? AND detalhe = ?",
                     bm.ADIADA_APAGADA, "promo_principal")[0] == 1



# --- O texto dos convites (o link vai na mensagem de baixo) ---

VISTO_EM_22_12 = ("Gente, achei um grupo VIP gratuito maravilhoso! 😱 Só sai oferta garimpada todo dia, com o link certinho "
                  "pra comprar. Vale muito a pena entrar, economizei demais! 🛍️✨ Pede o link nos comentários!")


def test_o_convite_que_manda_pedir_o_link_e_escrito_de_novo(bm, monkeypatch):
    from conftest import rodar
    pedidos, respostas = [], [VISTO_EM_22_12, "🛍️ Ofertas garimpadas todo dia, com o link pronto. Vale a visita!"]

    async def ia(pedido):
        pedidos.append(pedido)
        return respostas[len(pedidos) - 1]
    monkeypatch.setattr(bm, "gerar_texto_gemini", ia)
    assert rodar(bm.texto_do_convite("Recomende o canal.")) == respostas[1]
    assert len(pedidos) == 2 and all(p.endswith(bm.REGRA_DO_CONVITE) for p in pedidos)


def test_sem_um_texto_certo_a_frase_errada_sai_do_convite(bm, monkeypatch):
    from conftest import rodar

    async def ia(_pedido):
        return VISTO_EM_22_12
    monkeypatch.setattr(bm, "gerar_texto_gemini", ia)
    texto = rodar(bm.texto_do_convite("Recomende o canal."))
    assert texto == "😱 Só sai oferta garimpada todo dia, com o link certinho pra comprar."

    async def so_o_erro(_pedido):
        return "Comenta EU QUERO! Te mando no direct."
    monkeypatch.setattr(bm, "gerar_texto_gemini", so_o_erro)
    assert rodar(bm.texto_do_convite("Recomende o canal.")) == bm.CONVITE_SEM_A_IA


def test_o_canal_nao_se_elogia_como_se_fosse_alguem_de_fora(bm):
    """O convite da Central escrito pela IA como se uma pessoa tivesse descoberto o canal (visto até 26/12/2026)."""
    from textos_dos_canais import erra
    for texto in ("Gente, descobri o canal Central de Achadinhos VIP! 🛍️✨ Vale muito a pena conferir!",
                  "Gente, viciei no canal Central de Achadinhos VIP! 😱", "Achei o canal perfeito: Central de Achadinhos VIP!",
                  "Acabei de entrar num grupo ótimo!", "Tô viciada nesse canal!"):
        assert erra(texto), texto
    for texto in ("Gente, fica a dica da nossa Central de Achadinhos VIP 👀 Todo dia saem ofertas garimpadas por lá.",
                  "Na Central de Achadinhos, cada oferta já vem com o link pronto. Garanta a sua!", "Quem achou o produto certo volta sempre.",
                  "Venha conhecer os achados de hoje na nossa Central!"):
        assert not erra(texto), texto
    assert "como uma pessoa que achou" in bm.REGRA_DO_CONVITE


PROMESSAS_DE_22_12 = (
    "🔥 O ritmo está surreal no Canal Acervo Viral! Foram exatamente 167 vídeos publicados nos últimos 7 dias. O conteúdo "
    "não para de crescer e o engajamento está absurdo! 🚀📈",
    "O tráfego orgânico exige paciência: cada post é uma semente que, com constância, vai gerar vendas automáticas todos "
    "os dias! 🚀🌱📈")


def test_nenhum_texto_promete_venda_nem_conta_engajamento_que_ninguem_mediu(bm, monkeypatch):
    from conftest import rodar
    respostas, pedidos = [], []

    async def ia(pedido):
        pedidos.append(pedido)
        return respostas[min(len(pedidos), len(respostas)) - 1]
    monkeypatch.setattr(bm, "gerar_texto_gemini", ia)
    # O convite com o dado de verdade: a frase inventada sai e o dado fica.
    respostas[:] = [PROMESSAS_DE_22_12[0]]
    assert rodar(bm.texto_do_convite("x")) == (
        "🔥 O ritmo está surreal no Canal Acervo Viral! Foram exatamente 167 vídeos publicados nos últimos 7 dias. 🚀📈")
    assert len(pedidos) == 2 and all("não fale de engajamento" in p for p in pedidos)
    # A promessa numa frase só: sem sobrar nada, vai o texto pronto da rotina.
    pedidos.clear()
    respostas[:] = [PROMESSAS_DE_22_12[1]]
    reserva = bm.TEXTOS_SEM_PROMESSA["incentivo"]
    assert rodar(bm._texto_conferido("x", bm.PROMESSA.search, reserva)) == reserva
    assert not any(bm.PROMESSA.search(texto) for texto in bm.TEXTOS_SEM_PROMESSA.values())
    # O texto certo passa na 1ª vez, também o que fala de vender.
    for texto in ("💪 Vender todo dia começa postando todo dia. Bora?", "Bom dia! ☀️ Hoje é dia de postar com capricho."):
        pedidos.clear()
        respostas[:] = [texto]
        assert rodar(bm._texto_conferido("x", bm.PROMESSA.search, reserva)) == texto and len(pedidos) == 1


@pytest.mark.parametrize("tipo, no_pedido, no_texto", [
    ("incentivo", "não do resultado", "Constância"), ("bom_dia", "Não prometa vendas", "Bom dia"),
    ("boa_noite", "Não prometa vendas", "Boa noite"), ("link_grupo", "Não é um grupo de ofertas", "Chame para este canal")])
def test_cada_rotina_diz_a_ia_o_que_nao_prometer(bm, monkeypatch, tipo, no_pedido, no_texto):
    from conftest import rodar
    pedidos, enviados = [], []

    async def ia(pedido):
        pedidos.append(pedido)
        return "Vendas automáticas garantidas! 🚀"

    async def enviar(chat, texto, **_k):
        enviados.append(texto)
        return type("M", (), {"message_id": len(enviados)})()

    async def foto(*_a, **_k):
        return type("M", (), {"message_id": 99})()
    monkeypatch.setattr(bm, "gerar_texto_gemini", ia)
    monkeypatch.setattr(bm.bot, "send_message", enviar, raising=False)
    monkeypatch.setattr(bm.bot, "send_photo", foto, raising=False)
    monkeypatch.setattr(bm.random, "random", lambda: 0.99)

    async def sem_esperar(_segundos):
        return None
    monkeypatch.setattr(bm.asyncio, "sleep", sem_esperar)
    rodar(bm._disparar_mensagem(tipo, forcar=True))
    assert no_pedido in pedidos[0] and len(pedidos) == 2
    assert enviados and no_texto in enviados[0] and "automáticas" not in enviados[0]


@pytest.mark.parametrize("voltou, tipo, da_a_noticia", [
    (True, "promo_publico", True), (True, "promo_publico_viral", True), (True, "promo_viral", False),
    (False, "promo_publico", False)])
def test_na_semana_da_volta_do_baixador_o_convite_do_grupo_da_a_noticia(bm, monkeypatch, voltou, tipo, da_a_noticia):
    # P452 3: quem saiu quando a Shopee bloqueou o Baixador só volta se souber que ele voltou.
    from conftest import rodar
    pedidos, enviados = [], []

    async def ia(pedido):
        pedidos.append(pedido)
        return "📥 O robô do grupo voltou a baixar os vídeos da Shopee Vídeo!"

    async def enviar(chat, texto, **_k):
        enviados.append(texto)
        return type("M", (), {"message_id": len(enviados)})()

    async def sem_esperar(_segundos):
        return None
    monkeypatch.setattr(bm, "gerar_texto_gemini", ia)
    monkeypatch.setattr(bm.bot, "send_message", enviar, raising=False)
    monkeypatch.setattr(bm.bot, "send_photo", lambda *_a, **_k: enviar(None, "foto"), raising=False)
    monkeypatch.setattr(bm.asyncio, "sleep", sem_esperar)
    monkeypatch.setattr(bm.random, "random", lambda: 0.99)          # fora do sorteio do modo prova
    monkeypatch.setattr(bm.servico_apify, "voltou_ha_pouco", lambda: voltou)
    rodar(bm._disparar_mensagem(tipo, forcar=True))
    assert (bm.NOTICIA_DO_BAIXADOR in pedidos[0]) is da_a_noticia
    assert any("voltou a baixar" in texto for texto in enviados)


def test_os_convites_de_hoje_passam_sem_pedido_a_mais(bm, monkeypatch):
    # Textos que saíram nos canais em 22/12: o "copia e cola" e o "canal privado" não são o link noutro lugar.
    from conftest import rodar
    for texto in ("🚀 O grupo está crescendo, mas precisamos de mais virais! Convide seus amigos afiliados.",
                  "🛍️ Na Central de Achadinhos VIP saem ofertas garimpadas todos os dias. Vale a pena!",
                  "Vídeos prontos pra copiar e colar no nosso canal privado de virais 🔥",
                  "Equipe, otimizem o tempo! 🚀 Use nosso prompt automatizado de legendas no Gemini PRO."):
        vezes = []

        async def ia(_pedido, texto=texto, vezes=vezes):
            vezes.append(1)
            return texto
        monkeypatch.setattr(bm, "gerar_texto_gemini", ia)
        assert rodar(bm.texto_do_convite("x")) == texto and len(vezes) == 1


@pytest.mark.parametrize("texto", [
    "Recomendo o VIP Afiliados: liberam conteúdos premium e editados a dedo para impulsionar suas divulgações.",
    "Conheça o Acervo Afiliados, nosso parceiro VIP!", "Entre no nosso Canal VIP Oficial, com vídeos mastigados."])
def test_o_elogio_que_nao_e_verdade_nao_sai_no_convite(bm, monkeypatch, texto):
    # O 1º saiu no Viral em 23/12/2026, com o nome antigo do canal.
    from conftest import rodar

    async def ia(_pedido):
        return texto
    monkeypatch.setattr(bm, "gerar_texto_gemini", ia)
    assert rodar(bm.texto_do_convite("x")) == bm.CONVITE_SEM_A_IA


@pytest.mark.parametrize("texto, erra", [
    ("Cansado de pensar no título e no comentário?", False),
    ("O título, as hashtags e o comentário prontos", False),
    ("Comenta EU QUERO que eu mando", True), ("Comente aqui embaixo", True), ("O link está nos comentários", True),
    ("Olha nos meus comentários", True), ("O link fica no primeiro comentário", True), ("Deixe seu comentário e receba", True),
    ("O link vai no comentário", True), ("Faça um comentário e ganhe", True)])
def test_o_comentario_so_e_outro_lugar_quando_mandam_a_pessoa_a_ele(texto, erra):
    import textos_dos_canais
    assert bool(textos_dos_canais.erra(texto)) is erra, texto


def test_cada_convite_tem_a_reserva_dele_e_nenhuma_fala_de_material_novo(bm, monkeypatch):
    # Sem a IA (a cota do dia acabou), o convite dizia "Novos materiais disponíveis! Bora postar e converter!" ou "Dá uma olhada aqui".
    import time_machine
    import textos_dos_canais
    from conftest import rodar
    enviadas = []

    async def sem_ia(_pedido):
        return None

    async def enviar(chat, texto, **_mais):
        enviadas.append(texto)
        return SimpleNamespace(message_id=len(enviadas))
    monkeypatch.setattr(bm, "gerar_texto_gemini", sem_ia)
    monkeypatch.setattr(bm, "bot", SimpleNamespace(send_message=enviar))
    monkeypatch.setattr(bm, "registrar_lixeira", lambda *_a: None)
    monkeypatch.setattr(bm.asyncio, "sleep", _sem_espera)
    monkeypatch.setattr(bm.random, "random", lambda: 0.99)          # fora do sorteio do modo prova
    bm.db.salvar_config("submissao_config", {"ativo": True, "grupo_id": "-1001"})
    convites = [tipo for tipo in rotinas.ROTINAS_PRINCIPAIS + rotinas.ROTINAS_VIRAIS + rotinas.ROTINAS_PUBLICO
                if tipo.startswith(bm.ROTINAS_COM_O_LINK_EMBAIXO)]
    for tipo in convites:
        enviadas.clear()
        rodar(bm._disparar_mensagem(tipo, forcar=True))
        assert enviadas[0] == rotinas.convite_sem_a_ia(tipo) and enviadas[0] not in ("", bm.CONVITE_SEM_A_IA), tipo
        assert not textos_dos_canais.erra(enviadas[0]), enviadas[0]
    assert "neste" not in rotinas.convite_sem_a_ia("link_grupo_publico") and "vídeos" in rotinas.convite_sem_a_ia("promo_principal")
    assert rotinas.convite_sem_a_ia("bom_dia") == ""
    # O Boa Noite e a data dupla também dizem o que é deles (num dia comum: no de festa, o Boa Noite deseja a festa).
    with time_machine.travel(datetime(2027, 1, 12, 21, 30, tzinfo=bm.fuso_horario), tick=True):
        for tipo, comeco in (("boa_noite", "🌙 Boa noite!"), ("campanha_1_01.01", "🚨 É AMANHÃ o evento de data dupla 01.01!")):
            enviadas.clear()
            rodar(bm._disparar_mensagem(tipo, forcar=True))
            assert enviadas[0].startswith(comeco), enviadas[0]


@pytest.mark.parametrize("tipo, nome", [
    ("promo_principal", "Vídeos Prontos para Afiliados"), ("promo_principal_publico", "Vídeos Prontos para Afiliados"),
    ("promo_viral", "Vídeos Virais para Afiliados"), ("promo_viral_publico", "Vídeos Virais para Afiliados")])
def test_o_convite_diz_o_nome_do_canal_e_o_que_a_pessoa_acha_nele(bm, monkeypatch, tipo, nome):
    import textos_dos_canais
    from conftest import rodar
    pedidos = []

    async def ia(pedido):
        pedidos.append(pedido)
        return "Vem ver 👇"

    async def enviar(*_a, **_k):
        return type("M", (), {"message_id": 1})()

    async def sem_esperar(_segundos):
        return None
    monkeypatch.setattr(bm, "gerar_texto_gemini", ia)
    monkeypatch.setattr(bm.bot, "send_message", enviar, raising=False)
    monkeypatch.setattr(bm.bot, "send_photo", enviar, raising=False)
    monkeypatch.setattr(bm.asyncio, "sleep", sem_esperar)
    monkeypatch.setattr(bm.random, "random", lambda: 0.99)          # fora do sorteio do modo prova
    bm.db.salvar_config("submissao_config", {"ativo": True, "grupo_id": "-1001"})
    rodar(bm._disparar_mensagem(tipo, forcar=True))
    assert nome in pedidos[0] and "cada um com o link do produto" in pedidos[0]
    assert not textos_dos_canais.ELOGIO_FALSO.search(pedidos[0])
    assert set(bm.NOMES_CANAIS_PROVA.values()) == {
        "Grupo Público de Afiliados", "canal Vídeos Prontos para Afiliados", "canal Vídeos Virais para Afiliados"}


def test_toda_rotina_com_o_link_na_mensagem_de_baixo_passa_pela_regra(bm):
    todas = rotinas.ROTINAS_PRINCIPAIS + rotinas.ROTINAS_VIRAIS + rotinas.ROTINAS_PUBLICO
    sem_a_regra = {tipo for tipo in todas if not tipo.startswith(bm.ROTINAS_COM_O_LINK_EMBAIXO)}
    assert sem_a_regra == {"bom_dia", "incentivo", "boa_noite", "isca_cupons", "isca_cupons_viral", "isca_cupons_publico"}


def test_texto_da_ia_sem_a_marcacao_a_vista():
    import textos_dos_canais
    limpo = textos_dos_canais.sem_marcacao
    assert limpo("🚨 **POSTS PAUSADOS!** Voltamos *logo* 🚀 com __tudo__ e `novidade`") == "🚨 POSTS PAUSADOS! Voltamos logo 🚀 com tudo e novidade"
    assert limpo("# Bom dia\n#shopee #achados") == "Bom dia\n#shopee #achados"
    # O asterisco que é do texto fica: a conta, a nota de rodapé.
    assert limpo("2 * 3 = 6 e 5* de nota") == "2 * 3 = 6 e 5* de nota" and limpo(None) == ""


@pytest.mark.parametrize("tipo, sem_barulho", [("promo_principal", True), ("link_grupo_viral", True), ("promo_viral", False),
                                               ("promo_viral_publico", False)])
def test_o_convite_no_viral_chega_sem_barulho(bm, monkeypatch, tipo, sem_barulho):
    # No Viral saem uns 20 convites por dia, quase todos em duas mensagens: só os vídeos escolhidos tocam no celular.
    enviadas = []

    async def ia(_pedido):
        return "Vem ver o que saiu hoje 👇"

    async def enviar(_chat, _texto, **mais):
        enviadas.append(mais.get("disable_notification"))
        return SimpleNamespace(message_id=len(enviadas))
    monkeypatch.setattr(bm, "gerar_texto_gemini", ia)
    monkeypatch.setattr(bm, "bot", SimpleNamespace(send_message=enviar))
    monkeypatch.setattr(bm, "registrar_lixeira", lambda *_a: None)
    monkeypatch.setattr(bm.asyncio, "sleep", _sem_espera)
    monkeypatch.setattr(bm.random, "random", lambda: 0.99)
    bm.db.salvar_config("submissao_config", {"ativo": True, "grupo_id": "-1001"})
    rodar(bm._disparar_mensagem(tipo, forcar=True))
    assert enviadas == [True, True] if sem_barulho else enviadas == [None, None]


AQUI_NO_OUTRO = "🚨 Aqui no Vídeos Virais para Afiliados, foram 178 vídeos publicados nos últimos 7 dias! 🔥 Já imaginou o que está rolando por aqui? 🚀"


def test_a_noticia_de_outro_canal_nao_diz_aqui(bm, monkeypatch):
    # Saiu no Grupo Público em 31/12/2026: quem lia estava no grupo, não no Viral.
    pedidos, enviadas = [], []
    certo = "🚨 O canal Vídeos Virais para Afiliados publicou 178 vídeos nos últimos 7 dias! 🔥"

    async def ia(pedido):
        pedidos.append(pedido)
        return AQUI_NO_OUTRO if len(pedidos) == 1 else certo

    async def enviar(_chat, texto, **_mais):
        enviadas.append(texto)
        return SimpleNamespace(message_id=len(enviadas))
    monkeypatch.setattr(bm, "gerar_texto_gemini", ia)
    monkeypatch.setattr(bm, "bot", SimpleNamespace(send_message=enviar))
    monkeypatch.setattr(bm, "registrar_lixeira", lambda *_a: None)
    monkeypatch.setattr(bm.asyncio, "sleep", _sem_espera)
    monkeypatch.setattr(bm.random, "random", lambda: 0.0)           # no sorteio do modo prova
    monkeypatch.setattr(bm, "gerar_fato_prova", lambda canal: "178 vídeos publicados nos últimos 7 dias")
    bm.db.salvar_config("submissao_config", {"ativo": True, "grupo_id": "-1001"})
    rodar(bm._disparar_mensagem("promo_viral_publico", forcar=True))
    assert enviadas[0] == certo and len(pedidos) == 2 and "Quem lê este aviso está noutro grupo" in pedidos[0]
    # Se a IA insistir, sai a notícia escrita pelo próprio bot, com o nome do canal.
    pedidos.clear(), enviadas.clear()

    async def sempre_errada(pedido):
        return AQUI_NO_OUTRO
    monkeypatch.setattr(bm, "gerar_texto_gemini", sempre_errada)
    rodar(bm._disparar_mensagem("promo_viral_publico", forcar=True))
    assert enviadas[0] == "📊 canal Vídeos Virais para Afiliados: 178 vídeos publicados nos últimos 7 dias."


@pytest.mark.parametrize("texto", [
    "ÚLTIMAS HORAS! O 01.01 é AMANHÃ! Prepare seus links agora e exploda suas comissões!",
    "ATENÇÃO! É AMANHÃ o dia duplo 01.01! Prepare seus links agora e maximize suas comissões! Não fique de fora!"])
def test_o_aviso_da_data_dupla_nao_promete_comissao(bm, monkeypatch, texto):
    # Os dois saíram no Grupo Público em 31/12/2026.
    pedidos, enviadas = [], []

    async def ia(pedido):
        pedidos.append(pedido)
        return texto

    async def enviar(_chat, texto, **_mais):
        enviadas.append(texto)
        return SimpleNamespace(message_id=len(enviadas))
    monkeypatch.setattr(bm, "gerar_texto_gemini", ia)
    monkeypatch.setattr(bm, "bot", SimpleNamespace(send_message=enviar))
    monkeypatch.setattr(bm, "registrar_lixeira", lambda *_a: None)
    monkeypatch.setattr(bm.asyncio, "sleep", _sem_espera)
    bm.db.salvar_config("submissao_config", {"ativo": True, "grupo_id": "-1001"})
    rodar(bm._disparar_mensagem("campanha_pub_1_01.01", forcar=True))
    assert "comiss" not in enviadas[0] and "AMANHÃ" in enviadas[0] and "Não prometa vendas" in pedidos[0]


def test_os_convites_do_viral_baixam_uma_vez_e_depois_vale_o_painel(bm):
    # P482 1 (31/12/2026): 30 vídeos e uns 20 convites por dia, e só 4 de cada 100 membros viam cada vídeo.
    dados = bm.ler_config_rotina()
    dados["promo_principal"] = {"inicio": 9, "fim": 21, "frequencia": 5}
    dados["promo_publico_viral"]["frequencia"], dados["link_grupo_viral"]["frequencia"] = 5, 4
    dados["promo_achadinhos_viral"]["frequencia"], dados["isca_cupons_viral"]["frequencia"] = 0, 3
    dados["promo_viral"]["frequencia"] = 4                       # o do Canal Afiliados não entra na conta
    bm.salvar_config_rotina(dados)
    assert bm.por_os_convites_do_viral() is True
    dados = bm.ler_config_rotina()
    assert {tipo: dados[tipo]["frequencia"] for tipo in bm.CONVITES_DO_VIRAL} == {
        "promo_principal": 1, "link_grupo_viral": 2, "promo_publico_viral": 1, "promo_achadinhos_viral": 0, "isca_cupons_viral": 1}
    assert dados["promo_principal"] == {"inicio": 9, "fim": 21, "frequencia": 1} and dados["promo_viral"]["frequencia"] == 4
    assert sum(bm.CONVITES_DO_VIRAL.values()) == 6 and set(bm.CONVITES_DO_VIRAL) == set(rotinas.ROTINAS_VIRAIS)
    # No próximo início do bot, vale o que ele tiver posto no painel.
    dados["promo_principal"]["frequencia"] = 3
    bm.salvar_config_rotina(dados)
    assert bm.por_os_convites_do_viral() is False and bm.ler_config_rotina()["promo_principal"]["frequencia"] == 3
