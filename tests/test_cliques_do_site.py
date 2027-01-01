"""Os cliques do site do afiliado (cliques_do_site): a vez da semana, o Exportar no Chrome do Motorola, as contagens e o relatório."""
import calendar
import os
from datetime import datetime, timedelta

import pytest

import casos_robo
import cliques_do_site as cliques
import cursos_robo
import db
import postador_shopee_video as ps
import robo_shopee_video as robo
import vendas
from conftest import inserir

AGORA = datetime(2026, 12, 28, 10, 50, tzinfo=cliques.fuso_horario)      # uma segunda
CABECALHO = "ID dos Cliques,Período dos Cliques,Região dos Cliques,Sub_id,Referenciador\n"
ARQUIVO = CABECALHO + "".join(f"{n:032x},{hora},Brazil,{etiqueta},{origem}\n" for n, (hora, etiqueta, origem) in enumerate((
    ("2026-12-27 21:52:36", "", "Shopeevideo-Shopee"), ("2026-12-27 21:10:01", "", "Shopeevideo-Shopee"),
    ("2026-12-27 12:05:00", "viral----", "Websites"), ("2026-12-26 09:00:00", "isca-viral---", "Telegram"),
    ("2026-12-21 21:30:00", "", "Shopeevideo-Shopee"))))


def _linhas(consulta):
    with db.conexao() as conexao:
        return conexao.execute(consulta).fetchall()


def _no(texto, caixa, ident="", descricao="", pacote="com.android.chrome", marcado="false", classe="view.View"):
    x1, y1, x2, y2 = caixa
    return (f'<node text="{texto}" content-desc="{descricao}" resource-id="{ident}" class="android.{classe}" clickable="true" '
            f'checked="{marcado}" package="{pacote}" bounds="[{x1},{y1}][{x2},{y2}]" />')


class Celular:
    """O Chrome do Motorola no site do afiliado, como em 24/12/2026: fora do modo computador, o relatório abre o app da Shopee."""

    def __init__(self, computador=True, login=False, arquivo=ARQUIVO, demora=0):
        self.computador, self.login, self.arquivo, self.demora = computador, login, arquivo, demora
        self.pagina, self.menu, self.toques, self.baixados = "", False, [], {}
        # O calendário do período: o dia marcado nele (None com ele fechado) e o começo já escolhido.
        self.datas, self.marcado, self.comeco = ["21/12/2026", "27/12/2026"], None, None
        self.pesquisado, self.mudo_ao_teclado, self.so_ouve_as_setas = None, False, False
        # O "Download concluído" do Chrome, por cima do campo do período depois de cada arquivo, e os períodos já exportados.
        self.aviso, self.exportados, self.sem_o_filtro = False, [], False

    def shell(self, comando):
        saida = ""
        if comando[:2] == ["am", "start"]:
            self.pagina, self.menu = comando[5].replace(ps.SITE_DO_AFILIADO, ""), False
        elif comando[:2] == ["input", "keyevent"] and not self.mudo_ao_teclado:
            for tecla in comando[2:]:
                if self.marcado:
                    self._no_calendario(tecla)
        elif comando[0] == "find":
            saida = "".join(f"1798465800 {len(conteudo)} {nome}\n" for nome, conteudo in self.baixados.items())
        elif comando[:2] == ["rm", "-f"]:
            for nome in comando[2:]:
                self.baixados.pop(nome, None)
        return type("Saida", (), {"output": saida, "exit_code": 0})()

    def _no_calendario(self, tecla):
        """Como no site em 25/12/2026: o texto digitado não entra, as teclas andam pelo dia marcado, e um dia que não chegou não vale."""
        dia = self.marcado
        if self.so_ouve_as_setas and tecla in ("KEYCODE_PAGE_UP", "KEYCODE_PAGE_DOWN", "KEYCODE_MOVE_HOME"):
            return
        if tecla in ("KEYCODE_PAGE_UP", "KEYCODE_PAGE_DOWN"):
            meses = dia.year * 12 + dia.month - 1 + (1 if tecla.endswith("DOWN") else -1)
            ano, mes = meses // 12, meses % 12 + 1
            self.marcado = dia.replace(year=ano, month=mes, day=min(dia.day, calendar.monthrange(ano, mes)[1]))
        elif tecla == "KEYCODE_MOVE_HOME":
            self.marcado = dia.replace(day=1)
        elif tecla in ("KEYCODE_DPAD_RIGHT", "KEYCODE_DPAD_LEFT"):
            self.marcado = dia + timedelta(days=1 if tecla.endswith("RIGHT") else -1)
        elif tecla == "KEYCODE_ENTER" and dia < AGORA.replace(tzinfo=None, hour=0):
            if self.comeco:
                self.datas = [escolhido.strftime("%d/%m/%Y") for escolhido in sorted((self.comeco, dia))]
                self.comeco = self.marcado = None
            else:
                self.comeco = dia

    def dump_hierarchy(self):
        nos = [_no("", (954, 120, 1080, 267), "com.android.chrome:id/menu_button")]
        if self.aviso:
            nos.append(_no("", (41, 246, 1038, 435), "com.android.chrome:id/message_banner"))
        if self.menu:
            nos += [_no("", (350, 2120, 1062, 2252), "com.android.chrome:id/request_desktop_site_id"),
                    _no("Para computador", (480, 2160, 900, 2212), "com.android.chrome:id/menu_item_text"),
                    _no("", (964, 2160, 1016, 2212), "com.android.chrome:id/checkbox", marcado=str(self.computador).lower())]
        elif self.login:
            nos += [_no("Faça Login", (100, 500, 400, 560))]
        elif self.pagina == cliques.RELATORIO and self.computador:
            nos += [_no("Relatório de cliques", (79, 372, 1080, 402)), _no("Exportar", (988, 567, 1080, 604)),
                    _no(self.datas[1], (296, 441, 386, 467), classe="widget.EditText"),
                    _no(self.datas[0], (197, 441, 286, 467), classe="widget.EditText"),
                    _no("Pesquisar", (977, 488, 1080, 526)), _no("23/12/2026", (244, 700, 378, 720))]
        elif self.pagina == cliques.RELATORIO:
            nos = [_no("Início", (0, 2200, 200, 2300), pacote="com.shopee.br")]
        elif self.pagina == cliques.EXPORTADOS:
            self.demora -= 1
            nos += [_no("WebsiteClickReport202612281050.csv", (162, 530, 423, 549)),
                    _no("Gerando" if self.demora >= 0 else "Gerado", (738, 558, 787, 576)),
                    _no("", (1007, 538, 1028, 568), descricao="icon: download"),
                    _no("MonthlyReport_202612081029.csv", (162, 676, 398, 696)), _no("Gerado", (738, 703, 787, 723)),
                    _no("", (1007, 683, 1028, 714), descricao="icon: download")]
        return "<hierarchy>" + "".join(nos) + "</hierarchy>"

    def click(self, x, y):
        self.toques.append((x, y))
        if self.menu and y > 2100:
            self.computador, self.menu = not self.computador, False
        elif (x, y) == (1017, 193):
            self.menu = True
        elif self.pagina == cliques.RELATORIO and y == 454:
            if not self.aviso:
                self.marcado, self.comeco = datetime.strptime(self.datas[0], "%d/%m/%Y"), None
        elif self.pagina == cliques.RELATORIO and (x, y) == (1028, 507):
            self.pesquisado = tuple(self.datas)
        elif self.pagina == cliques.RELATORIO and (x, y) == (1034, 585):
            de, ate = (datetime.strptime(data, "%d/%m/%Y") for data in self.datas)
            if (ate - de).days < 7:              # mais que isso, o site só avisa do limite, e nenhum arquivo aparece
                self.pagina = cliques.EXPORTADOS
                self.exportados.append(tuple(self.datas))
        elif self.pagina == cliques.EXPORTADOS:
            assert (x, y) == (1017, 553)           # só o arquivo de agora, nunca o de um dia anterior
            de, ate = (datetime.strptime(data, "%d/%m/%Y").strftime("%Y-%m-%d") for data in self.datas)
            self.baixados[cursos_robo.PASTA_DOS_BAIXADOS + "/WebsiteClickReport202612281050.csv"] = "".join(
                linha for n, linha in enumerate(self.arquivo.splitlines(True))
                if not n or self.sem_o_filtro or de <= linha.split(",")[1][:10] <= ate)
            self.aviso = True

    def swipe(self, x1, y1, x2, y2, _duracao):
        if self.aviso and 246 <= y1 <= 435 and y2 < 100:
            self.aviso = False

    def press(self, tecla):
        assert tecla == "back" and self.menu
        self.menu = False

    def pull(self, remoto, local):
        with open(local, "w", encoding="utf-8-sig") as f:
            f.write(self.baixados[remoto])


@pytest.fixture(autouse=True)
def no_celular(monkeypatch):
    """O Chrome na frente e o Menu de acessibilidade têm os testes deles; no servidor, a tabela das configurações já existe."""
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    monkeypatch.setattr(cliques, "_JA_TRAZIDOS", set())
    monkeypatch.setattr(cliques, "_chrome_pronto", lambda d, pausa: None)
    monkeypatch.setattr(cliques.time, "sleep", lambda s: None)


def _ler(celular, logo_depois=False, **opcoes):
    if not logo_depois:
        cliques._JA_TRAZIDOS.clear()
    return cliques.ler(celular, AGORA, pausa=lambda s: None, **opcoes)


def test_le_o_relatorio_da_semana_e_apaga_o_arquivo(monkeypatch, tmp_path):
    passagem = tmp_path / "passagem"
    passagem.mkdir()
    monkeypatch.setattr(cliques.tempfile, "tempdir", str(passagem))
    celular = Celular(demora=2)
    assert _ler(celular) == 5
    assert celular.baixados == {} and not os.listdir(passagem)           # o arquivo sai do celular e do servidor
    assert _linhas("SELECT dia, hora, etiqueta, origem, cliques FROM cliques_do_site ORDER BY dia, hora") == [
        ("2026-12-21", 21, "", "Shopeevideo-Shopee", 1), ("2026-12-26", 9, "isca-viral", "Telegram", 1),
        ("2026-12-27", 12, "viral", "Websites", 1), ("2026-12-27", 21, "", "Shopeevideo-Shopee", 2)]
    assert _linhas("SELECT resultado, detalhe FROM registro_processos") == [("lida", "5 clique(s) em 3 dia(s)")]
    # Lida de novo, cada dia fica com a contagem nova, sem somar.
    assert _ler(Celular()) == 5
    assert _linhas("SELECT SUM(cliques) FROM cliques_do_site") == [(5,)]


def test_fora_do_modo_computador_o_robo_o_liga_uma_vez_e_segue():
    celular = Celular(computador=False)
    assert _ler(celular) == 5 and celular.computador
    # Já ligado, o menu é aberto só para conferir, e nada muda nele.
    celular = Celular()
    cliques.ligar_o_modo_computador(celular, lambda s: None)
    assert celular.computador and not celular.menu


@pytest.mark.parametrize("celular, motivo", [
    (Celular(login=True), cliques.SEM_O_LOGIN),
    (Celular(demora=10_000), cliques.SEM_O_ARQUIVO),
    (Celular(arquivo="a,b,c\n1,2026-12-27 10:00:00,3\n"), cliques.SEM_AS_COLUNAS),
])
def test_a_parada_diz_o_motivo_e_o_dia_nao_tenta_de_novo(celular, motivo):
    with pytest.raises(cliques.SemOsCliques, match=motivo):
        _ler(celular)
    assert celular.baixados == {}
    assert _linhas("SELECT resultado, detalhe FROM registro_processos") == [("parou", motivo)]
    assert not cliques.pendente(AGORA + timedelta(hours=3)) and cliques.pendente(AGORA + timedelta(days=1))


def test_a_vez_e_uma_por_semana_na_segunda():
    assert cliques.pendente(AGORA)
    db.salvar_config(cliques.CHAVE, {"lido_em": "2026-12-28 10:52:00"})
    assert not any(cliques.pendente(AGORA + timedelta(days=dias)) for dias in range(1, 7))
    assert cliques.pendente(AGORA + timedelta(days=7))
    # Lida numa quarta (a segunda parou), a segunda seguinte já lê; antes dela, não.
    db.salvar_config(cliques.CHAVE, {"lido_em": "2026-12-30 10:52:00"})
    assert not cliques.pendente(datetime(2027, 1, 3, 11, tzinfo=cliques.fuso_horario))
    assert cliques.pendente(datetime(2027, 1, 4, 11, tzinfo=cliques.fuso_horario))


def test_o_dia_que_vem_no_formato_do_site_conta_igual(tmp_path):
    arquivo = tmp_path / "a.csv"
    arquivo.write_text(CABECALHO + "1,23/12/2026 23:52:36,Brazil,viral----,Websites\n", encoding="utf-8")
    assert cliques.contar(str(arquivo)) == {("2026-12-23", 23, "viral", "Websites"): 1}
    arquivo.write_text(CABECALHO, encoding="utf-8")                       # a semana sem nenhum clique
    assert cliques.contar(str(arquivo)) == {}


def test_o_relatorio_poe_os_cliques_ao_lado_dos_pedidos():
    assert "Nenhuma leitura ainda" in cliques.texto({}, AGORA)
    _ler(Celular())
    video = {"data": "2026-12-27", "status": "PENDING", "etiqueta": "", "itens": [{"tipo": vendas.ORIGEM_DO_VIDEO}]}
    pedidos = {"1": dict(video, comissao_total=0.6), "2": dict(video, status="CANCELLED", comissao_total=9),
               "3": dict(video, data="2026-12-01"),
               "4": {"data": "2026-12-26", "status": "COMPLETED", "etiqueta": "viral", "itens": [{"tipo": "Social Medias"}]},
               "5": {"data": "2026-12-26", "status": "COMPLETED", "etiqueta": "busca", "itens": []}}
    texto = cliques.texto(pedidos, AGORA)
    # Quanto rende cada clique (a aula 79 do curso 26): 60 centavos em 3 cliques. O cancelado não conta.
    assert "| Shopee Vídeo | 3 | 0 | 1 | 33,3 | R$ 0,200 |" in texto
    assert "| Viral (Espião) | 1 | 0 | 1 | 100,0 | R$ 0,000 |" in texto
    assert "| Isca de cupons do Viral | 1 | 0 | 0 | 0,0 | R$ 0,000 |" in texto
    assert "De 21/12 a 27/12" in texto and "de um lugar sem clique: 1" in texto
    assert "| 21h | 3 | 100% | 0 | 0% |" in texto and "| 27/12 | 2 | 1 |" in texto
    assert "Shopee Vídeo | 3" in vendas._parte_dos_cliques(pedidos, AGORA)


def test_o_relatorio_diz_que_lugar_parou_de_ser_clicado_e_desde_quando():
    # Em 25/12/2026, os cliques dos canais tinham caído de 185 por dia para 47 em seis semanas, e o total não dizia em qual deles.
    cliques.guardar({("2026-12-14", 10, "", "Shopeevideo-Shopee"): 40, ("2026-12-15", 10, "", "Shopeevideo-Shopee"): 20,
                     ("2026-12-14", 9, "viral", "Telegram"): 30, ("2026-12-15", 9, "viral", "Telegram"): 5,
                     ("2026-12-15", 9, "busca", "Telegram"): 1, ("2026-12-21", 8, "viral", "Telegram"): 4,
                     ("2026-12-21", 8, "", "Shopeevideo-Shopee"): 12}, AGORA)
    semanas, linhas = cliques._lugares_por_semana(cliques._guardados())
    assert semanas == ["14/12", "21/12"]
    assert linhas == [("Shopee Vídeo", "30", "12"), ("Viral (Espião)", "18", "4,0")]     # o do Buscador, menos de um por dia, fica fora
    assert "| lugar | 14/12 | 21/12 |" in cliques.texto({}, AGORA) and "| 14/12 | 40 | 30 |" in cliques.texto({}, AGORA)


def test_o_relatorio_separa_o_clique_de_fora_do_brasil(tmp_path):
    # 01/01/2027: o canal tinha mais de um clique por post com nove pessoas vendo cada um, e a conta não dizia quantos são de programas
    # que só abrem o link para montar a prévia.
    _ler(Celular(arquivo=ARQUIVO + "a,2026-12-27 12:05:01,United States,viral----,Websites\n"
                                   "b,2026-12-27 12:05:02,United Kingdom,viral----,Websites\n"
                                   "c,2026-12-27 12:05:03,United States,viral----,Websites\n"
                                   "d,2026-12-27 12:05:04,,viral----,Websites\n"))
    texto = cliques.texto({}, AGORA)
    assert "| Viral (Espião) | 5 | 0 | 0 | 0,0 | R$ 0,000 |" in texto                       # a conta de sempre, com todos
    assert "| Viral (Espião) | 4 | 1 | 75% | United States 2, United Kingdom 1 |" in texto  # o sem país fica fora desta
    assert "| Shopee Vídeo | 3 | 3 | 0% | - |" in texto and "nos 3 dias lidos com o país" in texto
    # Lidos de novo, os dias trocam os números em vez de somar.
    cliques._JA_TRAZIDOS.clear()
    _ler(Celular())
    assert "| Viral (Espião) | 1 | 1 | 0% | - |" in cliques.texto({}, AGORA)


def test_as_leituras_de_antes_sem_o_pais_ficam_sem_a_tabela_dele(tmp_path):
    arquivo = tmp_path / "a.csv"
    arquivo.write_text("ID dos Cliques,Período dos Cliques,Sub_id,Referenciador\n1,2026-12-23 23:52:36,viral----,Websites\n", encoding="utf-8")
    assert cliques.contar(str(arquivo)) == {("2026-12-23", 23, "viral", "Websites"): 1} and not cliques.contar_os_paises(str(arquivo))
    cliques.guardar(cliques.contar(str(arquivo)), AGORA, cliques.contar_os_paises(str(arquivo)))
    assert "De que país vem o clique" not in cliques.texto({}, AGORA)


def test_o_explorar_guarda_o_arquivo_num_caso_so_quando_pedido(monkeypatch, tmp_path):
    feitos, caso = [], tmp_path / "caso"
    caso.mkdir()
    monkeypatch.setattr(casos_robo, "guardar", lambda d, *a, **k: str(caso))
    monkeypatch.setattr(cursos_robo, "anotar_o_sinal", lambda: feitos.append("sinal"))
    monkeypatch.setattr(ps.time, "sleep", lambda s: None)
    monkeypatch.setattr(cliques, "_agora", lambda agora=None: agora or AGORA)
    assert ps.separar_passos("cliques") == [("cliques", "")]
    assert ps.fazer_passo(Celular(), "cliques", "") == (True, "5 clique(s) lido(s)") and not os.listdir(caso)
    cliques._JA_TRAZIDOS.clear()
    assert ps.fazer_passo(Celular(), "cliques", "arquivo")[0] and os.listdir(caso) == ["cliques.csv"] and feitos
    cliques._JA_TRAZIDOS.clear()
    assert ps.fazer_passo(Celular(login=True), "cliques", "") == (False, cliques.SEM_O_LOGIN)
    cliques._JA_TRAZIDOS.clear()
    assert not ps.fazer_passo(Celular(), "cliques", "todos")[0]


def test_no_robo_a_leitura_e_a_ultima_da_saude_e_o_erro_nao_derruba(monkeypatch):
    lidas, casos = [], []
    monkeypatch.setattr(robo.casos_robo, "guardar", lambda d, *a, **k: casos.append(a))
    monkeypatch.setattr(cliques, "ler", lambda d, agora, pausa=None: lidas.append(agora))
    robo._ler_os_cliques_junto(None, AGORA)
    db.salvar_config(cliques.CHAVE, {"lido_em": AGORA.strftime(cliques.FORMATO)})
    robo._ler_os_cliques_junto(None, AGORA + timedelta(days=1))
    assert len(lidas) == 1

    def parar(*a, **k):
        raise cliques.SemOsCliques(cliques.SEM_A_PAGINA)
    monkeypatch.setattr(cliques, "ler", parar)
    robo._ler_os_cliques_junto(None, AGORA + timedelta(days=7))
    assert casos == [("saude", "parou", cliques.SEM_A_PAGINA)]



def test_o_erro_da_leitura_fica_no_registro_e_a_rodada_segue(monkeypatch):
    def quebrar(*a, **k):
        raise TimeoutError
    monkeypatch.setattr(cliques, "baixar", quebrar)
    robo._ler_os_cliques_junto(None, AGORA)
    assert _linhas("SELECT processo, resultado FROM registro_processos") == [(cliques.PROCESSO, "erro (TimeoutError)")]
    assert not cliques.pendente(AGORA)


@pytest.fixture
def varios_arquivos(monkeypatch):
    """O mesmo arquivo de mentira vale em cada pedaço do período: no site, cada um tem a hora dele no nome."""
    class NenhumTrazido(set):
        def add(self, _em):
            pass
    monkeypatch.setattr(cliques, "_JA_TRAZIDOS", NenhumTrazido())


def test_o_periodo_longo_vem_em_um_arquivo_por_semana(varios_arquivos):
    # Em 25/12/2026, o de 54 dias e o de 24 não viraram arquivo: "Limite por exportação de dados é de no máximo 7 dias".
    celular = Celular()
    assert _ler(celular, periodo=("10/12/2026", "27/12/2026")) == 5
    assert celular.exportados == [("21/12/2026", "27/12/2026"), ("14/12/2026", "20/12/2026"), ("10/12/2026", "13/12/2026")]
    assert not celular.aviso or celular.baixados == {}                  # o aviso de cada download saiu antes do período seguinte
    assert _linhas("SELECT resultado, detalhe FROM registro_processos") == [("lida", "5 clique(s) em 3 dia(s)")]
    assert _linhas("SELECT SUM(cliques) FROM cliques_do_site") == [(5,)]


def test_a_semana_que_para_no_meio_nao_perde_as_de_antes(monkeypatch, varios_arquivos):
    escolher, celular = cliques.escolher_o_periodo, Celular()

    def so_a_primeira(d, pausa, periodo, so_as_setas=False):
        if periodo[0] != "21/12/2026":
            raise cliques.SemOsCliques(cliques.SEM_O_PERIODO)
        escolher(d, pausa, periodo, so_as_setas)
    monkeypatch.setattr(cliques, "escolher_o_periodo", so_a_primeira)
    with pytest.raises(cliques.SemOsCliques, match=cliques.SEM_O_PERIODO):
        _ler(celular, periodo=("10/12/2026", "27/12/2026"))
    assert _linhas("SELECT SUM(cliques) FROM cliques_do_site") == [(5,)]


@pytest.mark.parametrize("periodo, partes", [
    (("21/12/2026", "27/12/2026"), 1), (("20/12/2026", "27/12/2026"), 2), (("01/11/2026", "24/12/2026"), 8),
    (("27/12/2026", "27/12/2026"), 1)])
def test_as_partes_cobrem_o_periodo_inteiro_sem_repetir_dia(periodo, partes):
    feitas = cliques.partes_do_periodo(periodo)
    dias = [dia for parte in feitas for dia in cliques._dias_do_periodo(parte)]
    assert len(feitas) == partes and len(dias) == len(set(dias)) and set(dias) == cliques._dias_do_periodo(periodo)
    assert all(len(cliques._dias_do_periodo(parte)) <= cliques.DIAS_DO_RELATORIO for parte in feitas)


def test_o_periodo_escolhido_no_calendario_traz_os_dias_de_antes():
    celular, periodo = Celular(), ("21/12/2026", "27/12/2026")
    assert _ler(celular, periodo=periodo) == 5 and celular.pesquisado == periodo
    # Logo depois, outro período: o arquivo da leitura de antes não vale como o de agora.
    with pytest.raises(cliques.SemOsCliques, match=cliques.SEM_O_ARQUIVO):
        _ler(celular, logo_depois=True, periodo=periodo)
    # Os dias que não são do período: o relatório saiu sem ele, e nada é guardado.
    celular = Celular()
    celular.sem_o_filtro = True
    with pytest.raises(cliques.SemOsCliques, match=cliques.SEM_O_PERIODO):
        _ler(celular, periodo=("22/12/2026", "27/12/2026"))
    assert _linhas("SELECT SUM(cliques) FROM cliques_do_site") == [(5,)]
    # O calendário que não recebe as teclas para antes do Pesquisar e do Exportar.
    celular = Celular()
    celular.mudo_ao_teclado = True
    with pytest.raises(cliques.SemOsCliques, match=cliques.SEM_O_PERIODO):
        _ler(celular, periodo=("20/12/2026", "26/12/2026"))
    assert celular.pesquisado is None and celular.pagina == cliques.RELATORIO
    # O dia que ainda não chegou não se escolhe.
    celular = Celular()
    with pytest.raises(cliques.SemOsCliques, match=cliques.SEM_O_PERIODO):
        _ler(celular, periodo=("26/12/2026", "31/12/2026"))
    assert celular.datas == ["21/12/2026", "27/12/2026"] and celular.pesquisado is None


def test_sem_as_teclas_do_mes_o_periodo_vai_so_pelas_setas():
    celular, periodo = Celular(), ("21/12/2026", "26/12/2026")
    celular.so_ouve_as_setas = True
    assert _ler(celular, periodo=periodo) == 2 and celular.pesquisado == periodo


@pytest.mark.parametrize("periodo", [("01/11/2026", "24/12/2026"), ("15/10/2026", "31/10/2026"), ("26/12/2026", "27/12/2026"),
                                     ("20/12/2025", "05/01/2026"), ("27/12/2026", "27/12/2026")])
def test_qualquer_periodo_se_escolhe_pelo_teclado(periodo):
    celular = Celular()
    celular.pagina = cliques.RELATORIO
    cliques.escolher_o_periodo(celular, lambda s: None, periodo)
    assert celular.pesquisado == periodo


def test_o_explorar_le_um_periodo_e_guarda_a_tela_em_que_parou(monkeypatch):
    casos = []
    monkeypatch.setattr(casos_robo, "guardar", lambda d, *a, **k: casos.append(a[:3]) or "")
    monkeypatch.setattr(cursos_robo, "anotar_o_sinal", lambda: None)
    monkeypatch.setattr(ps.time, "sleep", lambda s: None)
    monkeypatch.setattr(cliques, "_agora", lambda agora=None: agora or AGORA)
    [(passo, argumento)] = ps.separar_passos("cliques:21/12/2026-27/12/2026")
    assert ps.fazer_passo(Celular(), passo, argumento) == (True, "5 clique(s) lido(s)") and not casos
    assert not ps.fazer_passo(Celular(), "cliques", "01/12-27/12")[0] and not casos
    assert ps.fazer_passo(Celular(login=True), passo, argumento) == (False, cliques.SEM_O_LOGIN)
    assert casos == [("explorar", "parou", cliques.SEM_O_LOGIN)]


def test_o_relatorio_diz_semana_a_semana_os_cliques_e_os_pedidos():
    _ler(Celular())
    video = {"data": "2026-12-27", "status": "PENDING", "etiqueta": "", "itens": [{"tipo": vendas.ORIGEM_DO_VIDEO}]}
    canal = {"data": "2026-12-26", "status": "COMPLETED", "etiqueta": "viral", "itens": []}
    # A de 25/12 fica de fora (nenhum clique lido nesse dia), como a cancelada e a que não é de vídeo nem de link com etiqueta.
    pedidos = {"1": video, "2": dict(video, data="2026-12-25"), "3": dict(video, status="CANCELLED"), "4": dict(canal, comissao_total=0.13),
               "5": dict(canal, etiqueta="")}
    # Lidos os dias 21, 26 e 27, da semana de 21/12: 3 cliques na Shopee Vídeo e 2 nos canais.
    assert "| 21/12 | 3 | 3 | 1 | 33,3 | R$ 0,000 | 2 | 1 | 50,0 | R$ 0,065 |" in cliques.texto(pedidos, AGORA)
    assert cliques._por_clique(3, 0) == "-"
