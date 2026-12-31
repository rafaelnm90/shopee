"""etiquetas_dos_links: a 1ª etiqueta de cada link é o grupo, e a 2ª, o tipo do post, também nos links de antes de 31/12/2026."""
import ast
import glob
import os

import pytest

import api_shopee
import etiquetas_dos_links as el
import rotinas

PASTA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.mark.parametrize("etiqueta, grupo, tipo", [
    ("viral-video---", "viral", "video"), ("achadinhos-foto-casa", "achadinhos", "foto"),
    ("achadinhos-foto-casa-amigo", "achadinhos", "foto"), ("achadinhos-video-casa", "achadinhos", "video"),
    ("achadinhos-busca", "achadinhos", "busca"), ("achadinhos-aviso", "achadinhos", "aviso"),
    ("viral-cupons-datadupla", "viral", "cupons"), ("viral-chance", "viral", "chance"), ("instagram-carrossel", "instagram", "carrossel"),
    # A forma de antes: a compra conta até 7 dias depois do clique, e os pedidos do banco continuam com ela.
    ("viral", "viral", "video"), ("canalafiliados", "canalafiliados", "video"), ("espelhador----", "espelhador", "video"),
    ("achadinhos", "achadinhos", "foto"), ("achadinhos-casa", "achadinhos", "foto"), ("achadinhos-casa-video", "achadinhos", "video"),
    ("achadinhos-casa-amigo", "achadinhos", "foto"), ("busca", "achadinhos", "busca"), ("aviso", "achadinhos", "aviso"),
    ("isca-viral", "viral", "cupons"), ("isca-canalafiliados-amigo", "canalafiliados", "cupons"),
    ("isca-central-datadupla", "achadinhos", "cupons"), ("isca-whatsapp-datadupla", "whatsapp", "cupons"),
    ("chance-grupopublico", "grupopublico", "chance"), ("carrossel-tiktok", "tiktok", "carrossel"),
    # O que não é de grupo nenhum: sem etiqueta, os links de antes delas e o que o robô abre no celular.
    ("", "", ""), (None, "", ""), ("----", "", ""), ("geral", "geral", ""), ("shopeevideo", "shopeevideo", "")])
def test_o_grupo_e_o_tipo_nas_duas_formas(etiqueta, grupo, tipo):
    assert el.grupo_e_tipo(etiqueta) == (grupo, tipo)


def test_todo_grupo_dos_links_tem_nome_para_o_rafael():
    # As ETIQUETA_* que os robôs põem na frente, menos a do link que só o robô abre no celular.
    dos_robos = {valor for nome, valor in vars(api_shopee).items() if nome.startswith("ETIQUETA_")} - {api_shopee.ETIQUETA_SHOPEE_VIDEO}
    das_iscas = {rotinas.lugar_da_isca(tipo) for tipo in (*rotinas.LUGAR_DA_ISCA, rotinas.CENTRAL)} | {rotinas.ETIQUETA_DO_WHATSAPP}
    assert dos_robos | das_iscas <= set(el.GRUPOS)
    assert rotinas.lugar_da_isca(rotinas.CENTRAL) == api_shopee.ETIQUETA_ACHADINHOS == el.ACHADINHOS
    # Só letras e números: a Shopee recusa o resto.
    assert all(api_shopee.limpar_sub_id(parte) == parte for parte in (*el.GRUPOS, *el.TIPOS))


# Quem converte sem o grupo na frente: o link do parceiro, na conta dele; o que só o robô abre no celular; e as ferramentas de conferência.
SEM_GRUPO = {"ETIQUETA_SHOPEE_VIDEO", "parceiro", "diagnostico", "teste"}


def test_nenhum_robo_marca_o_link_so_com_o_grupo():
    # Pedido do Rafael (30/12/2026): dá para saber de que grupo veio a venda e se foi um vídeo, uma foto ou os cupons.
    fora = []
    for caminho in sorted(glob.glob(os.path.join(PASTA, "*.py"))):
        for no in ast.walk(ast.parse(open(caminho, encoding="utf-8").read())):
            nome = getattr(getattr(no, "func", None), "id", getattr(getattr(no, "func", None), "attr", None))
            if not isinstance(no, ast.Call) or nome != "converter_link_shopee" or len(no.args) < 2:
                continue
            etiqueta = no.args[1]
            sozinha = getattr(etiqueta, "attr", getattr(etiqueta, "value", None))
            if isinstance(etiqueta, ast.List) and len(etiqueta.elts) >= 2 or sozinha in SEM_GRUPO:
                continue
            if isinstance(etiqueta, (ast.Name, ast.Call)):        # vem pronta de uma constante ou de quem chamou
                continue
            fora.append(f"{os.path.basename(caminho)}:{no.lineno}")
    assert fora == [], "o link leva o grupo e o tipo do post (etiquetas_dos_links): " + ", ".join(fora)
