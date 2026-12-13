"""Acessos do Servidor (Opções do Servidor): Tailscale, Oracle e onde está a senha do backup."""
import json
import logging

from cryptography.fernet import Fernet

from conftest import rodar


def _textos(teclado):
    return [b.text for linha in teclado.keyboard for b in linha]


def _ac(bm):
    return bm.painel_acessos


def _cadastrar_oracle(ac, Msg, Est, conta="minha-nuvem", email="rafa@exemplo.com", senha="senha-de-teste"):
    est = Est()
    rodar(ac.pedir_oracle_conta(Msg("Editar Oracle ✏️"), est))
    rodar(ac.receber_oracle_conta(Msg(conta), est))
    rodar(ac.receber_oracle_email(Msg(email), est))
    msg = Msg(senha)
    rodar(ac.salvar_oracle(msg, est))
    return msg, est


def test_botao_fica_nas_opcoes_do_servidor_e_o_voltar_volta_para_elas(bm, Msg, Est):
    ac = _ac(bm)
    assert "Acessos do Servidor 🔐" in _textos(bm.obter_teclado_opcoes_servidor())
    assert ac.VOLTAR in _textos(ac.teclado_painel())
    # O Voltar é tratado pelo handler das Opções do Servidor, no bot_mestre.
    handler = next(h for h in bm.dp.message.handlers if h.callback is bm.menu_opcoes_servidor_handler)
    assert rodar(handler.check(Msg(ac.VOLTAR), raw_state="AcessosFluxo:menu"))[0]
    msg, est = Msg(ac.VOLTAR), Est(estado=ac.AcessosFluxo.menu)
    rodar(bm.menu_opcoes_servidor_handler(msg, est))
    assert "Opções do Servidor" in msg.saidas[0] and rodar(est.get_state()) is None


def test_painel_vazio_mostra_os_sites_e_o_que_falta_cadastrar(bm, Msg, Est):
    ac = _ac(bm)
    msg, est = Msg("Acessos do Servidor 🔐"), Est()
    rodar(ac.painel_handler(msg, est))
    texto = msg.saidas[-1]
    assert "https://login.tailscale.com/" in texto and "Sign in with Google" in texto
    assert "a da sua conta Google" in texto
    assert "https://cloud.oracle.com/" in texto and "Nome da conta na nuvem" in texto
    assert "Onde está a senha" in texto and texto.count("não cadastrad") == 11
    assert "Curso que o robô grava" in texto and texto.count("mande ao Claude na conversa") == 3
    assert "Próximo curso" in texto and texto.count(f"toque em {ac.EDITAR_PROXIMO}") == 3
    assert rodar(est.get_state()) == ac.AcessosFluxo.menu.state
    teclado = _textos(ac.teclado_painel())
    assert "Editar Tailscale ✏️" in teclado and "Editar Oracle ✏️" in teclado and ac.EDITAR_BACKUP in teclado
    assert ac.EDITAR_PROXIMO in teclado


def test_tailscale_guarda_so_a_conta_google(bm, Msg, Est):
    ac, est = _ac(bm), Est()
    msg = Msg("Editar Tailscale ✏️")
    rodar(ac.pedir_tailscale(msg, est))
    assert "não fica guardada" in msg.saidas[0]
    assert rodar(est.get_state()) == ac.AcessosFluxo.aguardando_tailscale_email.state
    msg = Msg("sem arroba")
    rodar(ac.salvar_tailscale(msg, est))
    assert "⚠️" in msg.saidas[0] and ac.ler_acessos()["tailscale"] == {}
    msg = Msg("rafa@exemplo.com")
    rodar(ac.salvar_tailscale(msg, est))
    assert ac.ler_acessos()["tailscale"] == {"email": "rafa@exemplo.com"}
    assert "<code>rafa@exemplo.com</code>" in msg.saidas[-1]
    assert rodar(est.get_state()) == ac.AcessosFluxo.menu.state


def test_oracle_guarda_os_tres_campos_e_apaga_a_mensagem_da_senha(bm, Msg, Est):
    ac = _ac(bm)
    msg, est = _cadastrar_oracle(ac, Msg, Est, senha="a<b&c")
    assert ac.ler_acessos()["oracle"] == {"conta": "minha-nuvem", "email": "rafa@exemplo.com", "senha": "a<b&c"}
    assert msg.apagada and "Apaguei a sua mensagem" in msg.saidas[0]
    painel = msg.saidas[-1]
    assert "<tg-spoiler>a&lt;b&amp;c</tg-spoiler>" in painel             # escondida e escapada
    assert "<code>minha-nuvem</code>" in painel and "<code>rafa@exemplo.com</code>" in painel
    assert rodar(est.get_data()) == {}                                     # a senha não fica no fluxo


def test_senha_nao_vai_para_o_log(bm, Msg, Est, caplog):
    caplog.set_level(logging.DEBUG)
    _cadastrar_oracle(_ac(bm), Msg, Est, senha="senha-de-teste")
    assert "senha-de-teste" not in caplog.text and "rafa@exemplo.com" not in caplog.text


def test_email_invalido_na_oracle_pede_de_novo(bm, Msg, Est):
    ac, est = _ac(bm), Est()
    rodar(ac.pedir_oracle_conta(Msg("Editar Oracle ✏️"), est))
    rodar(ac.receber_oracle_conta(Msg("minha-nuvem"), est))
    msg = Msg("nome sem arroba")
    rodar(ac.receber_oracle_email(msg, est))
    assert "⚠️" in msg.saidas[0]
    assert rodar(est.get_state()) == ac.AcessosFluxo.aguardando_oracle_email.state


def test_cancelar_no_meio_nao_grava_nada(bm, Msg, Est):
    ac, est = _ac(bm), Est()
    rodar(ac.pedir_oracle_conta(Msg("Editar Oracle ✏️"), est))
    rodar(ac.receber_oracle_conta(Msg("minha-nuvem"), est))
    rodar(ac.receber_oracle_email(Msg("rafa@exemplo.com"), est))
    msg = Msg("Cancelar ❌")
    rodar(bm.cancelar_fluxo_global(msg, est))
    assert "Nada foi alterado" in msg.saidas[0] and "Acessos do Servidor" in msg.saidas[-1]
    assert ac.ler_acessos()["oracle"] == {}
    assert rodar(est.get_state()) == ac.AcessosFluxo.menu.state and rodar(est.get_data()) == {}


def test_manter_troca_so_a_senha(bm, Msg, Est):
    ac = _ac(bm)
    _cadastrar_oracle(ac, Msg, Est)
    est = Est()
    msg = Msg("Editar Oracle ✏️")
    rodar(ac.pedir_oracle_conta(msg, est))
    assert ac.MANTER in _textos(ac.teclado_pergunta(True)) and ac.MANTER not in _textos(ac.teclado_pergunta(False))
    rodar(ac.receber_oracle_conta(Msg(ac.MANTER), est))
    rodar(ac.receber_oracle_email(Msg(ac.MANTER), est))
    rodar(ac.salvar_oracle(Msg("outra-senha"), est))
    assert ac.ler_acessos()["oracle"] == {"conta": "minha-nuvem", "email": "rafa@exemplo.com", "senha": "outra-senha"}
    # Manter também na senha: nada muda e nada é apagado.
    est = Est()
    rodar(ac.pedir_oracle_conta(Msg("Editar Oracle ✏️"), est))
    rodar(ac.receber_oracle_conta(Msg(ac.MANTER), est))
    rodar(ac.receber_oracle_email(Msg(ac.MANTER), est))
    msg = Msg(ac.MANTER)
    rodar(ac.salvar_oracle(msg, est))
    assert ac.ler_acessos()["oracle"]["senha"] == "outra-senha" and not msg.apagada


def test_editar_um_servico_nao_mexe_no_outro(bm, Msg, Est):
    ac = _ac(bm)
    _cadastrar_oracle(ac, Msg, Est)
    est = Est()
    rodar(ac.pedir_tailscale(Msg("Editar Tailscale ✏️"), est))
    rodar(ac.salvar_tailscale(Msg("outra@exemplo.com"), est))
    acessos = ac.ler_acessos()
    assert acessos["oracle"]["senha"] == "senha-de-teste" and acessos["tailscale"]["email"] == "outra@exemplo.com"


def test_mensagem_que_nao_pode_ser_apagada_pede_para_apagar_na_mao(bm, Msg, Est):
    ac = _ac(bm)

    class SemApagar(Msg):
        async def delete(self):
            raise RuntimeError("sem permissão")

    est = Est()
    rodar(ac.pedir_oracle_conta(Msg("Editar Oracle ✏️"), est))
    rodar(ac.receber_oracle_conta(Msg("minha-nuvem"), est))
    rodar(ac.receber_oracle_email(Msg("rafa@exemplo.com"), est))
    msg = SemApagar("senha-de-teste")
    rodar(ac.salvar_oracle(msg, est))
    assert "apague-a você" in msg.saidas[0] and ac.ler_acessos()["oracle"]["senha"] == "senha-de-teste"


def test_so_o_admin_ve_e_edita(bm, Msg, Est):
    ac = _ac(bm)
    for handler, texto in ((ac.painel_handler, "Acessos do Servidor 🔐"), (ac.pedir_tailscale, "Editar Tailscale ✏️"),
                           (ac.pedir_oracle_conta, "Editar Oracle ✏️"), (ac.pedir_backup, ac.EDITAR_BACKUP),
                           (ac.pedir_proximo_link, ac.EDITAR_PROXIMO)):
        msg = Msg(texto, user_id=123)
        rodar(handler(msg, Est()))
        assert msg.saidas == [], texto
    est = Est(dados={"conta": "x", "email": "rafa@exemplo.com"}, estado=ac.AcessosFluxo.aguardando_oracle_senha)
    rodar(ac.salvar_oracle(Msg("senha-de-teste", user_id=123), est))
    rodar(ac.salvar_backup(Msg("https://exemplo.com/outro", user_id=123), Est(estado=ac.AcessosFluxo.aguardando_backup_onde)))
    est = Est(dados={"link": "https://curso.exemplo.com", "login": "aluno"}, estado=ac.AcessosFluxo.aguardando_proximo_senha)
    rodar(ac.salvar_proximo(Msg("senha-de-teste", user_id=123), est))
    assert ac.ler_acessos()["oracle"] == {} and ac.ler_acessos()["backup"] == {}
    assert ac.ler_acessos()["proximo_curso"] == {}


def test_botoes_vem_antes_das_respostas_de_texto(bm):
    # No aiogram ganha o primeiro handler que casar: um botão tocado no meio de uma edição
    # tem de abrir o botão, e não ser gravado como e-mail ou senha.
    ac = _ac(bm)
    ordem = [h.callback.__name__ for h in ac.router.message.handlers]
    botoes = ("painel_handler", "pedir_tailscale", "pedir_oracle_conta", "pedir_backup", "pedir_proximo_link")
    respostas = ("salvar_tailscale", "receber_oracle_conta", "receber_oracle_email", "salvar_oracle", "salvar_backup",
                 "receber_proximo_link", "receber_proximo_login", "salvar_proximo")
    assert max(ordem.index(b) for b in botoes) < min(ordem.index(r) for r in respostas)


# --- Onde está a senha da cópia do backup ---

LINK = "https://exemplo.com/arquivo/1?ver=2&x=3"


def _guardar_backup(ac, Msg, Est, texto):
    est = Est()
    rodar(ac.pedir_backup(Msg(ac.EDITAR_BACKUP), est))
    msg = Msg(texto)
    rodar(ac.salvar_backup(msg, est))
    return msg, est


def test_backup_guarda_onde_esta_a_senha_com_o_link_clicavel(bm, Msg, Est):
    ac, est = _ac(bm), Est()
    msg = Msg(ac.EDITAR_BACKUP)
    rodar(ac.pedir_backup(msg, est))
    assert "nunca a senha" in msg.saidas[0]
    assert rodar(est.get_state()) == ac.AcessosFluxo.aguardando_backup_onde.state
    msg, est = _guardar_backup(ac, Msg, Est, f"  {LINK} ")
    assert ac.ler_acessos()["backup"] == {"onde": LINK} and ac.onde_esta_a_senha() == LINK
    link = LINK.replace("&", "&amp;")
    assert f'<a href="{link}">{link}</a>' in msg.saidas[-1] and not msg.apagada
    assert rodar(est.get_state()) == ac.AcessosFluxo.menu.state
    # Um lugar escrito aparece como veio, escapado.
    msg, _est = _guardar_backup(ac, Msg, Est, "no caderno <azul> & na gaveta")
    assert "no caderno &lt;azul&gt; &amp; na gaveta" in msg.saidas[-1] and "<a href" not in msg.saidas[-1]


def test_backup_recusa_a_propria_senha_e_apaga_a_mensagem(bm, Msg, Est):
    ac = _ac(bm)
    senha = Fernet.generate_key().decode()
    for texto in (senha, f"a senha é {senha} ok"):
        msg, est = _guardar_backup(ac, Msg, Est, texto)
        assert msg.apagada and "parece a própria senha" in msg.saidas[0]
        assert ac.ler_acessos()["backup"] == {}
        assert rodar(est.get_state()) == ac.AcessosFluxo.aguardando_backup_onde.state
    # Um link comum, mesmo comprido, não parece a senha.
    _guardar_backup(ac, Msg, Est, "https://exemplo.com/file/d/" + "a1B2-c3_D4" * 5 + "/view")
    assert ac.onde_esta_a_senha().endswith("/view")


def test_backup_manter_cancelar_e_texto_comprido_nao_mudam_nada(bm, Msg, Est):
    ac = _ac(bm)
    _guardar_backup(ac, Msg, Est, LINK)
    msg, _est = _guardar_backup(ac, Msg, Est, ac.MANTER)
    assert ac.onde_esta_a_senha() == LINK and ac.MANTER not in msg.saidas[0]
    msg, est = _guardar_backup(ac, Msg, Est, "x" * (ac.LIMITE_DO_ONDE + 1))
    assert "⚠️" in msg.saidas[0] and ac.onde_esta_a_senha() == LINK
    msg = Msg("Cancelar ❌")
    rodar(bm.cancelar_fluxo_global(msg, est))
    assert "Nada foi alterado" in msg.saidas[0] and ac.onde_esta_a_senha() == LINK


def test_guardar_cifrado_grava_so_os_campos_dos_botoes(bm):
    ac = _ac(bm)
    chave = Fernet.generate_key()
    assert ac.guardar_cifrado(ac.cifrar({"backup": {"onde": f" {LINK} "}}, chave), chave) == ["backup"]
    assert ac.ler_acessos()["backup"] == {"onde": LINK}
    # Serviço ou campo que os botões não têm, vazio ou a própria senha: recusa tudo, sem gravar nada.
    for dados in ({"github": {"token": "x"}}, {"oracle": {"conta": "nova", "cartao": "1"}}, {"backup": {"onde": " "}},
                  {"tailscale": {"email": "nova@exemplo.com"}, "backup": {"onde": chave.decode()}}, {}, ["backup"]):
        try:
            ac.guardar_cifrado(ac.cifrar(dados, chave), chave)
        except ac.Recusado:
            pass
        else:
            raise AssertionError(dados)
    assert ac.ler_acessos() == {"tailscale": {}, "oracle": {}, "backup": {"onde": LINK}, "curso": {}, "proximo_curso": {}}


def test_guardar_cifrado_guarda_o_acesso_do_curso_e_o_painel_esconde_a_senha(bm):
    # P288 3: o Rafael manda o acesso do curso ao Claude (pedido dele, 22/11); o robô usa para entrar no Chrome.
    ac = _ac(bm)
    chave = Fernet.generate_key()
    curso = {"link": " https://curso.exemplo.com/m/courses ", "email": "aluno@exemplo.com", "senha": "senha do curso"}
    assert ac.guardar_cifrado(ac.cifrar({"curso": curso}, chave), chave) == ["curso"]
    assert ac.ler_acessos()["curso"] == {"link": "https://curso.exemplo.com/m/courses",
                                          "email": "aluno@exemplo.com", "senha": "senha do curso"}
    texto = ac.texto_painel(ac.ler_acessos())
    assert '<a href="https://curso.exemplo.com/m/courses">' in texto
    assert "<code>aluno@exemplo.com</code>" in texto and "<tg-spoiler>senha do curso</tg-spoiler>" in texto
    assert "mande ao Claude na conversa" not in texto
    assert ac.texto_da_confirmacao(["curso"]).startswith("🔐 Guardei o acesso do curso que o robô grava")
    # O link que não é https e o login que não é e-mail: recusa, sem gravar.
    for dados in ({"curso": {"link": "curso.exemplo.com"}}, {"curso": {"email": "aluno"}},
                  {"curso": {"cartao": "1"}}):
        try:
            ac.guardar_cifrado(ac.cifrar(dados, chave), chave)
        except ac.Recusado:
            pass
        else:
            raise AssertionError(dados)
    assert ac.ler_acessos()["curso"]["link"] == "https://curso.exemplo.com/m/courses"


def test_guardar_pelo_workflow_avisa_o_rafael_e_o_log_nao_mostra_o_dado(bm, monkeypatch, capsys, caplog):
    import avisar_rafael
    import registro_privado
    ac, chave = _ac(bm), Fernet.generate_key()
    monkeypatch.setattr(registro_privado, "chave", lambda caminho=None: chave)
    avisos = []
    monkeypatch.setattr(avisar_rafael, "mandar_texto", lambda texto, html=False: avisos.append(texto) or True)
    caplog.set_level(logging.DEBUG)

    assert ac.main(["guardar", ac.cifrar({"backup": {"onde": LINK}}, chave)]) == 0
    assert ac.onde_esta_a_senha() == LINK
    saida = capsys.readouterr().out
    assert "backup" in saida and LINK not in saida and LINK not in caplog.text
    assert len(avisos) == 1 and "Acessos do Servidor 🔐" in avisos[0] and LINK not in avisos[0]
    # Cifrado com outra chave ou recusado: só o tipo ou o motivo fixo, e nada muda.
    assert ac.main(["guardar", ac.cifrar({"backup": {"onde": "https://exemplo.com/b"}}, Fernet.generate_key())]) == 1
    assert ac.main(["guardar", ac.cifrar({"github": {"token": "x"}}, chave)]) == 1
    saida = capsys.readouterr().out
    assert "InvalidToken" in saida and "Recusado" in saida and "exemplo.com" not in saida
    assert ac.onde_esta_a_senha() == LINK and len(avisos) == 1


def test_cifrar_usa_a_chave_do_ambiente_do_claude(bm, monkeypatch, capsys, tmp_path):
    import registro_privado
    ac, chave = _ac(bm), Fernet.generate_key()
    arquivo = tmp_path / "acesso.json"
    arquivo.write_text(json.dumps({"backup": {"onde": LINK}}), encoding="utf-8")
    monkeypatch.delenv(registro_privado.VARIAVEL_CHAVE, raising=False)
    assert ac.main(["cifrar", str(arquivo)]) == 1
    monkeypatch.setenv(registro_privado.VARIAVEL_CHAVE, chave.decode())
    capsys.readouterr()
    assert ac.main(["cifrar", str(arquivo)]) == 0
    cifrado = capsys.readouterr().out.strip()
    assert LINK not in cifrado and json.loads(Fernet(chave).decrypt(cifrado.encode())) == {"backup": {"onde": LINK}}
    assert ac.main(["outra", "x"]) == 2


# --- O próximo curso (o de Instagram e divulgação, recados do Rafael de 13/12) ---

def _cadastrar_proximo(ac, Msg, Est, link="plataforma.exemplo.com/entrar", login="aluno.rafa", senha="senha-de-teste"):
    est = Est()
    rodar(ac.pedir_proximo_link(Msg(ac.EDITAR_PROXIMO), est))
    rodar(ac.receber_proximo_link(Msg(link), est))
    rodar(ac.receber_proximo_login(Msg(login), est))
    msg = Msg(senha)
    rodar(ac.salvar_proximo(msg, est))
    return msg, est


def test_proximo_curso_guarda_os_tres_campos_a_parte_e_apaga_a_mensagem_da_senha(bm, Msg, Est, caplog):
    caplog.set_level(logging.DEBUG)
    ac, chave = _ac(bm), Fernet.generate_key()
    curso = {"link": "https://curso.exemplo.com/m/courses", "email": "aluno@exemplo.com", "senha": "senha do curso"}
    ac.guardar_cifrado(ac.cifrar({"curso": curso}, chave), chave)
    msg, est = _cadastrar_proximo(ac, Msg, Est, senha="a<b&c")
    # O link sem o https:// ganha o https://, e o login pode ser um usuário, não só e-mail.
    assert ac.ler_acessos()["proximo_curso"] == {"link": "https://plataforma.exemplo.com/entrar",
                                                 "login": "aluno.rafa", "senha": "a<b&c"}
    assert ac.ler_acessos()["curso"] == curso                         # o curso de agora fica como estava
    assert msg.apagada and "Apaguei a sua mensagem" in msg.saidas[0]
    painel = msg.saidas[-1]
    assert '<a href="https://plataforma.exemplo.com/entrar">' in painel
    assert "<code>aluno.rafa</code>" in painel and "<tg-spoiler>a&lt;b&amp;c</tg-spoiler>" in painel
    assert rodar(est.get_data()) == {} and rodar(est.get_state()) == ac.AcessosFluxo.menu.state
    assert "a<b&c" not in caplog.text and "aluno.rafa" not in caplog.text and "plataforma.exemplo" not in caplog.text


def test_proximo_curso_link_que_nao_e_site_pede_de_novo_e_cancelar_nao_grava(bm, Msg, Est):
    ac, est = _ac(bm), Est()
    msg = Msg(ac.EDITAR_PROXIMO)
    rodar(ac.pedir_proximo_link(msg, est))
    assert "1 de 3" in msg.saidas[0] and "curso de agora" in msg.saidas[0]
    for texto in ("curso de instagram", "https://semponto"):
        msg = Msg(texto)
        rodar(ac.receber_proximo_link(msg, est))
        assert "⚠️" in msg.saidas[0] and rodar(est.get_state()) == ac.AcessosFluxo.aguardando_proximo_link.state
    rodar(ac.receber_proximo_link(Msg("https://plataforma.exemplo.com"), est))
    msg = Msg("login\ncom duas linhas")
    rodar(ac.receber_proximo_login(msg, est))
    assert "⚠️" in msg.saidas[0] and rodar(est.get_state()) == ac.AcessosFluxo.aguardando_proximo_login.state
    rodar(ac.receber_proximo_login(Msg("aluno@exemplo.com"), est))
    msg = Msg("Cancelar ❌")
    rodar(bm.cancelar_fluxo_global(msg, est))
    assert "Nada foi alterado" in msg.saidas[0] and ac.ler_acessos()["proximo_curso"] == {}


def test_proximo_curso_manter_troca_so_a_senha(bm, Msg, Est):
    ac = _ac(bm)
    _cadastrar_proximo(ac, Msg, Est)
    est = Est()
    rodar(ac.pedir_proximo_link(Msg(ac.EDITAR_PROXIMO), est))
    rodar(ac.receber_proximo_link(Msg(ac.MANTER), est))
    rodar(ac.receber_proximo_login(Msg(ac.MANTER), est))
    rodar(ac.salvar_proximo(Msg("outra-senha"), est))
    assert ac.ler_acessos()["proximo_curso"] == {"link": "https://plataforma.exemplo.com/entrar",
                                                 "login": "aluno.rafa", "senha": "outra-senha"}


def test_guardar_cifrado_guarda_o_proximo_curso_pelo_claude(bm):
    ac, chave = _ac(bm), Fernet.generate_key()
    dados = {"proximo_curso": {"link": " plataforma.exemplo.com ", "login": "aluno", "senha": "senha"}}
    assert ac.guardar_cifrado(ac.cifrar(dados, chave), chave) == ["proximo_curso"]
    assert ac.ler_acessos()["proximo_curso"] == {"link": "https://plataforma.exemplo.com", "login": "aluno",
                                                 "senha": "senha"}
    assert ac.texto_da_confirmacao(["proximo_curso"]).startswith("🔐 Guardei o acesso do próximo curso")
    for ruim in ({"proximo_curso": {"link": "não é site"}}, {"proximo_curso": {"login": "a\nb"}},
                 {"proximo_curso": {"email": "aluno@exemplo.com"}}):
        try:
            ac.guardar_cifrado(ac.cifrar(ruim, chave), chave)
        except ac.Recusado:
            pass
        else:
            raise AssertionError(ruim)
    assert ac.ler_acessos()["proximo_curso"]["link"] == "https://plataforma.exemplo.com"

