"""
A chave da API de afiliado da Shopee (o AppID e a senha), trocada pelo Rafael sem mexer no servidor (01/01/2027, 19h54: "Mas não seria
mais seguro mudar?"): o link de uma aula abriu a página dela, e a troca deixa a de antes sem valor.

Ele cria a nova no site do afiliado e a manda pelo bot (Opções do Servidor → Acessos do Servidor 🔐 → Chave da Shopee 🔑, no
painel_acessos). Ela é testada criando um link, fica no banco (CHAVE_CONFIG) e vale em todos os robôs na hora, sem reiniciar, antes da do
.env (api_shopee.credenciais). Enquanto a tela está aberta, o link que a Shopee recusar pela chave espera a nova em vez de sair sem a
marcação dele (troca_aberta), e a colada depois de o painel voltar sozinho ao Painel Inicial também vale (chegou_fora_da_tela). Ela nunca
vai a log, a registro nem a uma mensagem. DECISOES.md, Monitor, deploy e servidor.
"""
import asyncio
import re
import time
from datetime import datetime, timedelta

import api_shopee
import db

CHAVE_CONFIG = "shopee_api"
PAGINA = "https://affiliate.shopee.com.br/open_api"
# Por quanto tempo os links esperam a chave nova depois de a tela abrir. O site do afiliado pode pedir o login e um código.
JANELA_DA_TROCA = timedelta(minutes=60)
# Por quanto tempo a chave mandada fora da tela ainda é aceita: o painel volta sozinho ao Painel Inicial com 15 min parado, e a chave colada
# depois disso ficava sem resposta na conversa, com a de antes já sem valer.
ACEITA_FORA_DA_TELA = timedelta(hours=24)
# Um produto qualquer, só para provar que a chave cria links (o mesmo do testar_chaves.py e do cadastro de parceiro).
LINK_DO_TESTE = "https://shopee.com.br/product/366207309/22648772967"
VALE, RECUSADA, SEM_RESPOSTA = "vale", "recusada", "sem resposta"
# A senha nova pode levar uns segundos para valer do lado da Shopee: a recusada é testada de novo, depois destas esperas.
ESPERAS_DO_TESTE = (4, 8)
# A senha da API é um texto só, com letras e números; o AppID, só números.
_SENHA = re.compile(r"(?<![A-Za-z0-9])(?=[A-Za-z0-9]*[A-Za-z])(?=[A-Za-z0-9]*\d)[A-Za-z0-9]{24,64}(?![A-Za-z0-9])")
_APP_ID = re.compile(r"(?<![A-Za-z0-9])\d{8,16}(?![A-Za-z0-9])")


def no_texto(texto):
    """(o AppID, a senha) dentro do texto que o Rafael mandou, cada um "" quando não está nele."""
    senha, app_id = _SENHA.search(texto or ""), _APP_ID.search(texto or "")
    return app_id.group(0) if app_id else "", senha.group(0) if senha else ""


def guardada():
    """(o AppID, a senha) que o Rafael mandou pelo bot, ou None sem eles."""
    dados = db.ler_config(CHAVE_CONFIG, {}) or {}
    return (dados["app_id"], dados["senha"]) if dados.get("app_id") and dados.get("senha") else None


def guardada_em():
    """Quando a chave do bot foi guardada ("AAAA-MM-DD HH:MM"), ou "" sem ela."""
    return (db.ler_config(CHAVE_CONFIG, {}) or {}).get("guardada_em") or ""


def guardar(app_id, senha, agora=None):
    """Guarda a chave nova e fecha a troca: dali em diante, todo robô assina com ela."""
    def alterar(dados):
        dados.update(app_id=app_id, senha=senha, guardada_em=(agora or datetime.now()).strftime("%Y-%m-%d %H:%M"))
        dados.pop("aberta_em", None)
    db.atualizar_config(CHAVE_CONFIG, alterar)


def abrir_a_troca(agora=None):
    """A tela abriu: a chave de agora pode parar de valer a qualquer momento, e os links passam a esperar a nova."""
    momento = (agora or datetime.now()).strftime("%Y-%m-%d %H:%M:%S")
    db.atualizar_config(CHAVE_CONFIG, lambda dados: dados.update(aberta_em=momento))


def _aberta_ha_menos_de(prazo, agora=None):
    quando = (db.ler_config(CHAVE_CONFIG, {}) or {}).get("aberta_em")
    return bool(quando) and (agora or datetime.now()) - datetime.strptime(quando, "%Y-%m-%d %H:%M:%S") < prazo


def troca_aberta(agora=None):
    """O Rafael abriu a tela há menos de JANELA_DA_TROCA e a chave nova ainda não chegou?"""
    return _aberta_ha_menos_de(JANELA_DA_TROCA, agora)


def chegou_fora_da_tela(texto, agora=None):
    """O texto mandado fora da tela é a chave nova? Só com a tela aberta há pouco e sem a chave ter chegado, e nunca um link."""
    texto = texto or ""
    return len(texto) <= 300 and "://" not in texto and bool(no_texto(texto)[1]) and _aberta_ha_menos_de(ACEITA_FORA_DA_TELA, agora)


async def conferir(app_id, senha):
    """A chave cria um link de afiliado? VALE, RECUSADA ou SEM_RESPOSTA, quando não deu para saber."""
    for espera in (0, *ESPERAS_DO_TESTE):
        if espera:
            await asyncio.sleep(espera)
        ok, motivo = await api_shopee.testar_chaves_afiliado(LINK_DO_TESTE, app_id, senha)
        if ok:
            return VALE
        if motivo.startswith(api_shopee.SEM_FALAR) or motivo.startswith(api_shopee.RESPOSTA_ESTRANHA) and "HTTP 40" not in motivo:
            return SEM_RESPOSTA
    return RECUSADA


async def da_mesma_conta(app_id, senha, agora=None):
    """
    O AppID novo é da mesma conta de afiliado? Os pedidos do último mês dela têm de estar entre os que o bot já conhece: a chave de outra
    conta criaria os links no nome de outra pessoa, e a comissão iria para ela.
    """
    fim = int(agora or time.time())
    dados = await api_shopee.consultar_com(app_id, senha, f"query {{ conversionReport(purchaseTimeStart: {fim - 30 * 86400}, "
                                                          f"purchaseTimeEnd: {fim}, limit: 100) {{ nodes {{ orders {{ orderId }} }} }} }}")
    pedidos = {str(pedido.get("orderId") or "") for no in ((dados or {}).get("conversionReport") or {}).get("nodes") or []
               for pedido in no.get("orders") or []} - {""}
    return bool(pedidos & set(db.ler_config("banco_pedidos", {}) or {}))


async def onde_vale():
    """
    [(o lugar, "sim" ou "não")] de cada lugar que usa a chave, testado de verdade (Rafael, 01/01/2027, 21h25: "Verifique se o servidor precisa
    dessa senha ou então outro lugar"): os links, a busca e o relatório de vendas com a dos robôs; a de antes, a do .env, que não pode mais
    valer; e a dos parceiros, que têm a deles.
    """
    def sim(vale):
        return "sim" if vale else "não"

    app_id, senha = api_shopee.credenciais()
    de_antes = (api_shopee.SHOPEE_APP_ID, api_shopee.SHOPEE_APP_SECRET)
    lugares = [("a chave dos robôs veio pelo bot", sim(guardada())),
               ("os links saem com ela", sim(await conferir(app_id, senha) == VALE)),
               ("a busca de ofertas responde com ela", sim(await api_shopee.buscar_ofertas_shopee("garrafa", 5))),
               ("o relatório de vendas vem com ela, da mesma conta", sim(await da_mesma_conta(app_id, senha)))]
    if all(de_antes) and de_antes != (app_id, senha):
        lugares.append(("a de antes, no .env, ainda vale", sim(await conferir(de_antes[0], de_antes[1]) != RECUSADA)))
    with db.conexao() as conexao:
        parceiros = [linha for linha in conexao.execute("SELECT app_id, app_secret FROM parceiros").fetchall() if all(linha)]
    valem = [await conferir(do_parceiro, a_senha) == VALE for do_parceiro, a_senha in parceiros]
    lugares.append(("parceiros com a chave deles", f"{len(parceiros)}, e valem {sum(valem)}"))
    lugares.append(("parceiros com a sua chave de antes", str(sum(tuple(linha) == de_antes for linha in parceiros))))
    return lugares


def main():
    """No servidor (video_ia.yml, chave-conferir): onde_vale, só com sim, não e contagens no log."""
    for lugar, resposta in asyncio.run(onde_vale()):
        print(f"{lugar}: {resposta}")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
