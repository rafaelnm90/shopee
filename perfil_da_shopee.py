"""
A foto, o nome e a bio do Perfil do Rafael na Shopee Vídeo, trocados pelo celular do robô (a resposta dele à P467, em 25/12/2026, e a
mensagem de 26/12, às 22h52: "vc não flw q ia mexer em tudo? Então vc não já alterou o meu perfil da Shopee?").

Os três chegam cifrados do Claude (avisar.yml, acao=perfil) e ficam só no banco (chave perfil_da_shopee), porque o repositório e o log são
públicos. O passo perfil-novo do explorar abre Perfil em Shopee Vídeo → Editar Perfil e troca um de cada vez, conferindo na própria tela o
que ficou. Na mesma página ficam o gênero, a identidade, o celular e o e-mail da conta: nada disso é tocado, só as três linhas daqui, e um
pedido de código ou de verificação para tudo. O nome e a bio de antes ficam guardados, para voltar se o Rafael pedir. As telas vão num
caso, para o Claude conferir e mostrar a ele o antes e o depois.
Decisão do Rafael: DECISOES.md, Shopee Vídeo.
"""
import base64
import binascii
import io
import json
import logging
import sys
from datetime import datetime

import casos_robo
import db
import interacoes_shopee_video as interacoes
import postador_shopee_video as ps
import registro_processos
from fuso import fuso_horario

logger = logging.getLogger(__name__)

CHAVE = "perfil_da_shopee"
REGISTRO = "shopee_video"
PROCESSO = "perfil: foto, nome e bio"
TROCADO, JA_ESTAVA, NAO_TROCOU = "trocado", "já estava", "não trocou"
ITENS = ("foto", "nome", "bio")
LETRAS_DO_NOME, LETRAS_DA_BIO, LADO_DA_FOTO = (3, 40), (3, 150), (320, 2048)


class PedidoRecusado(Exception):
    """O pedido não serve; a mensagem é um texto fixo, sem o dado."""


def abrir_o_pedido(texto_cifrado, valor_chave):
    """{"nome", "bio", "foto" (base64)} do pedido cifrado, só com o que veio e serve; PedidoRecusado com o porquê, sem o dado."""
    from cryptography.fernet import Fernet, InvalidToken
    try:
        dados = json.loads(Fernet(valor_chave).decrypt(texto_cifrado.strip().encode()).decode())
    except (InvalidToken, ValueError):
        raise PedidoRecusado("o texto não abre com a chave do servidor") from None
    if not isinstance(dados, dict):
        raise PedidoRecusado("o pedido não é um JSON com nome, bio e foto")
    pedido = {}
    for campo, (minimo, maximo) in (("nome", LETRAS_DO_NOME), ("bio", LETRAS_DA_BIO)):
        texto = str(dados.get(campo) or "").strip()
        if texto and not minimo <= len(texto) <= maximo:
            raise PedidoRecusado(f"{campo} fora do tamanho")
        if texto:
            pedido[campo] = texto
    if dados.get("foto"):
        from PIL import Image
        try:
            foto = base64.b64decode(str(dados["foto"]), validate=True)
            with Image.open(io.BytesIO(foto)) as imagem:
                lados = imagem.size
        except (binascii.Error, OSError, ValueError):
            raise PedidoRecusado("a foto não abre") from None
        if lados[0] != lados[1] or not LADO_DA_FOTO[0] <= lados[0] <= LADO_DA_FOTO[1]:
            raise PedidoRecusado("a foto não é quadrada ou tem o tamanho errado")
        pedido["foto"] = base64.b64encode(foto).decode()
    if not pedido:
        raise PedidoRecusado("sem nome, bio nem foto")
    return pedido


def guardar(texto_cifrado, valor_chave):
    """Guarda o pedido no banco, no lugar do que esperava, sem perder o que já foi trocado. Devolve os itens que vieram."""
    pedido = abrir_o_pedido(texto_cifrado, valor_chave)

    def por(dados):
        dados["pedido"] = dict(pedido, em=datetime.now(fuso_horario).strftime("%Y-%m-%d %H:%M"))
    db.atualizar_config(CHAVE, por)
    if ((db.ler_config(CHAVE, {}) or {}).get("pedido") or {}).get("em") is None:
        raise PedidoRecusado("o pedido não foi gravado no banco")
    return [item for item in ITENS if item in pedido]


# --- A página Editar Perfil ---
# Cada linha tem o rótulo à esquerda e o valor à direita, na mesma altura; na árvore, o valor vem inteiro, com as linhas da bio numa só
# (mapeada no Motorola em 26/12/2026, app 3.71). A foto fica no alto, redonda, com o "Editar" embaixo dela.
PAGINA, ROTULOS = "Editar Perfil", {"nome": "Nome Completo", "bio": "Bio"}
EDITAR_A_FOTO = "Editar"
MESMA_ALTURA = 30               # px entre o meio do rótulo e o do valor
MIOLO_DA_FOTO = 0.6             # o pedaço do meio da foto, que cabe dentro do redondo do app
FOTO_IGUAL = 28                 # a diferença média das cores (0 a 255) até a qual a foto do app é a pedida


def _limpo(texto):
    return " ".join((texto or "").replace("\ufeff", " ").split())


def _e_o_texto(lido, pedido):
    """O que a tela mostra é o texto pedido? A leitura da tela devolve cada emoji de fora do plano básico como ".."."""
    return _limpo(lido) in {_limpo(pedido), _limpo(ps.como_o_android_le(pedido))}


def linha(xml, rotulo):
    """{"valor", "ponto"} da linha do Editar Perfil com esse rótulo; None sem ela ou com ela mais de uma vez."""
    textos = [(_limpo(el["texto"]), el["caixa"]) for el in ps.elementos(xml) if el["classe"] == "TextView" and _limpo(el["texto"])]
    rotulos = [caixa for texto, caixa in textos if texto == rotulo]
    if len(rotulos) != 1:
        return None
    _x1, y1, x2, y2 = rotulos[0]
    meio = (y1 + y2) // 2
    valores = [texto for texto, caixa in textos if caixa[0] >= x2 and abs((caixa[1] + caixa[3]) // 2 - meio) <= MESMA_ALTURA]
    return {"valor": valores[0] if valores else "", "ponto": ((_x1 + x2) // 2, meio)}


def caixa_da_foto(xml):
    """A caixa da foto redonda, logo em cima do "Editar" do alto da página; None sem ela."""
    elementos = ps.elementos(xml)
    editar = next((el["caixa"] for el in elementos if el["classe"] == "TextView" and _limpo(el["texto"]) == EDITAR_A_FOTO), None)
    if not editar:
        return None
    fotos = [no for no in _imagens(xml) if no[0] <= editar[0] and no[2] >= editar[2] and no[1] < editar[1] and no[3] - no[1] >= 100]
    return min(fotos, key=lambda caixa: caixa[3] - caixa[1]) if fotos else None


def _imagens(xml):
    """As caixas dos ImageView da tela (a foto não tem texto, id nem toque, e o ps.elementos a deixa de fora)."""
    import re
    import xml.etree.ElementTree as ET
    try:
        nos = ET.fromstring(xml).iter("node")
    except ET.ParseError:
        return []
    return [tuple(map(int, re.findall(r"-?\d+", no.get("bounds", "")))) for no in nos if no.get("class", "").endswith("ImageView")
            and len(re.findall(r"-?\d+", no.get("bounds", ""))) == 4]


def _miolo(imagem):
    largura, altura = imagem.size
    lado = min(largura, altura) * MIOLO_DA_FOTO
    caixa = [round((largura - lado) / 2), round((altura - lado) / 2), round((largura + lado) / 2), round((altura + lado) / 2)]
    return imagem.convert("RGB").crop(caixa).resize((12, 12))


def e_a_foto(print_da_tela, caixa, foto):
    """A foto do app, no print da página, é a pedida (bytes)? Pelas cores do miolo das duas."""
    from PIL import Image
    with Image.open(io.BytesIO(foto)) as pedida:
        dela, do_app = _miolo(pedida).tobytes(), _miolo(print_da_tela.crop(caixa)).tobytes()
    return sum(abs(a - b) for a, b in zip(dela, do_app)) / len(dela) <= FOTO_IGUAL


# --- A troca ---
# O toque na linha abre uma janela embaixo da página ("Editar nome", com o campo e o Salvar), e o teclado sobe com ela (mapeada no
# Motorola em 27/12/2026). O nome e a bio entram pelo campo em foco, de uma vez, no lugar do que havia, e só com o campo conferido o
# Salvar é tocado.
CAMPO, SALVAR = "EditText", "Salvar"


def _campo(xml):
    """O texto do campo da janela aberta; None sem ela ou com mais de um campo."""
    campos = [el["texto"] for el in ps.elementos(xml) if el["classe"] == CAMPO and el["pacote"] == ps.PACOTE]
    return campos[0] if len(campos) == 1 else None


def _guardar_o_de_antes(item, valor):
    """O nome ou a bio de antes da 1ª troca, para voltar se o Rafael pedir."""
    db.atualizar_config(CHAVE, lambda dados: dados.setdefault("antes", {}).setdefault(item, valor))


def _trocar_o_texto(d, item, pedido):
    """Troca o nome ou a bio pela janela da linha e confere o que a página ficou mostrando. TROCADO ou JA_ESTAVA; senão, Parada."""
    import robo_shopee_video as robo
    da_linha = linha(robo.tela(d), ROTULOS[item])
    if not da_linha:
        raise robo.Parada(f"a linha do {item} não está na página")
    if _e_o_texto(da_linha["valor"], pedido):
        return JA_ESTAVA
    d.click(*da_linha["ponto"])
    robo.pausa(4)
    if _campo(robo.tela(d)) is None:
        raise robo.Parada(f"a janela do {item} não abriu")
    _guardar_o_de_antes(item, da_linha["valor"])
    ps.escrever(d, pedido)
    robo.pausa(2)
    if not _e_o_texto(_campo(robo.tela(d)), pedido):
        raise robo.Parada(f"o campo do {item} não ficou com o texto pedido")
    robo.tocar(d, SALVAR, 6)
    da_linha = linha(robo.esperar_na_tela(d, ROTULOS[item], 12) or "<a/>", ROTULOS[item])
    if not da_linha or not _e_o_texto(da_linha["valor"], pedido):
        raise robo.Parada(f"depois do Salvar, a página não mostrou o {item} novo")
    return TROCADO


# --- A foto ---
# O "Editar" embaixo da foto abre "Selecione um arquivo de", com Câmera e Galeria. O Galeria mostra o aviso do próprio app, que pede as
# fotos (o Android já deu a permissão ao app, para a busca pela foto), e o Permitir abre a galeria dele: uma grade, com a mais nova em 1º.
# O toque na foto a mostra inteira, no fundo preto, com o ✓ no canto de cima à direita, sem nome nenhum, e ele abre a tela do corte, que se
# chama "Cortar" e tem outro ✓ sem nome no mesmo canto; depois dela vem o editor do app, com os filtros (o Original, já escolhido) e mais um
# ✓ sem nome (mapeadas no Motorola em 27/12/2026). Só um botão de confirmar conhecido é tocado, nunca o título da tela, que pode ter a mesma
# palavra, e a troca só vale com a página mostrando a foto pedida. O corte e o envio leem o arquivo da galeria: ele só sai de lá depois que
# a página fica com a foto.
GALERIA, PERMITIR = "Galeria", "Permitir"
GRADE, FOTO_DA_GRADE, TITULO, ACAO = "recycler_view", "image", "title_text", "action"
PRONTO = ("done_button", "save_button")     # o ✓ da foto inteira e o do editor com os filtros
CONFIRMAM_A_FOTO = ("concluído", "concluir", "confirmar", "salvar", "feito", "pronto", "ok", "cortar", "escolher", "usar foto", "usar")
VEZES_DE_CONFIRMAR = 8
ESPERA_DO_ENVIO = 12            # segundos para o app mandar a foto à Shopee, com o arquivo ainda na galeria


def _meio(caixa):
    return (caixa[0] + caixa[2]) // 2, (caixa[1] + caixa[3]) // 2


def fotos_da_grade(xml):
    """As caixas das fotos da galeria do app, na ordem da grade; [] fora dela."""
    elementos = ps.elementos(xml)
    if not any(el["id"] == GRADE for el in elementos):
        return []
    return [el["caixa"] for el in elementos if el["id"] == FOTO_DA_GRADE]


def botao_de_confirmar(xml):
    """
    O meio do botão que confirma a foto escolhida: o ✓ da foto inteira ou do editor, o de texto conhecido, nunca o título da tela, ou, sem
    eles, o ✓ da barra de cima fora da galeria, como o do corte; None sem nenhum.
    """
    elementos = [el for el in ps.elementos(xml) if el["pacote"] == ps.PACOTE]
    for el in elementos:
        if el["id"] in PRONTO or (el["id"] != TITULO and _limpo(el["texto"] or el["descricao"]).casefold() in CONFIRMAM_A_FOTO):
            return _meio(el["caixa"])
    titulo = next((_limpo(el["texto"]) for el in elementos if el["id"] == TITULO), "")
    if titulo and titulo != GALERIA:
        return next((_meio(el["caixa"]) for el in elementos if el["id"] == ACAO), None)
    return None


def _confirmar_a_foto(d, foto):
    """Do toque na foto até a página mostrar a pedida; Parada na tela sem um botão conhecido ou com a foto que não aparece."""
    import robo_shopee_video as robo
    for _vez in range(VEZES_DE_CONFIRMAR):
        xml = robo.tela(d)
        caixa = caixa_da_foto(xml)
        if caixa and e_a_foto(d.screenshot(), caixa, foto):
            return
        if not caixa:
            ponto = botao_de_confirmar(xml)
            if not ponto:
                raise robo.Parada("a tela depois da foto escolhida não tem um botão de confirmar conhecido")
            d.click(*ponto)
        robo.pausa(5)
    raise robo.Parada("a página não mostrou a foto nova")


def _trocar_a_foto(d, em_texto):
    """Troca a foto pela galeria do app e confere o que a página ficou mostrando. TROCADO ou JA_ESTAVA; senão, Parada."""
    import robo_shopee_video as robo
    foto = base64.b64decode(em_texto)
    xml = robo.tela(d)
    caixa = caixa_da_foto(xml)
    if not caixa:
        raise robo.Parada("a foto não está na página")
    if e_a_foto(d.screenshot(), caixa, foto):
        return JA_ESTAVA
    arquivo = ps.por_foto_na_galeria(d, foto)
    if not arquivo:
        raise robo.Parada("a foto não chegou à galeria do celular")
    try:
        d.click(*next(_meio(el["caixa"]) for el in ps.elementos(xml) if _limpo(el["texto"]) == EDITAR_A_FOTO))
        robo.pausa(4)
        robo.tocar(d, GALERIA, 5)
        if any(_limpo(el["texto"]) == PERMITIR for el in ps.elementos(robo.tela(d))):
            robo.tocar(d, PERMITIR, 5)
        fotos = fotos_da_grade(robo.tela(d))
        if not fotos or not e_a_foto(d.screenshot(), fotos[0], foto):
            raise robo.Parada("a 1ª foto da galeria não é a pedida")
        d.click(*_meio(fotos[0]))
        robo.pausa(5)
        _confirmar_a_foto(d, foto)
        robo.pausa(ESPERA_DO_ENVIO)
        caixa = caixa_da_foto(robo.tela(d))
        if not caixa or not e_a_foto(d.screenshot(), caixa, foto):
            raise robo.Parada("a foto nova não ficou na página")
    finally:
        ps.tirar_foto_da_galeria(d, arquivo)
    return TROCADO


def _anotar_a_marca(antigo, novo):
    """
    O nome do perfil aparece em cada vídeo dele, e é por ele que o robô pula os vídeos do Rafael no feed e reconhece as respostas dele: o
    novo passa a valer na hora, e o de antes continua valendo, para o vídeo que o app ainda mostra com ele. Só a marca, nunca o nome.
    """
    import robo_shopee_video as robo
    robo.gravar_estado(conta_marca=interacoes.marca(novo), contas_marcas=[interacoes.marca(antigo), interacoes.marca(novo)])


def trocar(d, quais=ITENS):
    """
    Troca os itens pedidos, um de cada vez, na página Editar Perfil: {item: TROCADO ou JA_ESTAVA}. A tela de antes e a de depois vão num
    caso cada uma. No que não sair como o esperado, para na hora com o caso da tela (robo_shopee_video.Parada, com o porquê fixo), e o que
    já foi trocado fica; a Verificação da Shopee também para tudo.
    """
    import robo_shopee_video as robo
    pedido = (db.ler_config(CHAVE, {}) or {}).get("pedido") or {}
    faltam = [item for item in ITENS if item in quais and pedido.get(item)]
    if not faltam:
        raise robo.Parada("nenhum pedido do perfil guardado")
    robo.ir_ao_perfil(d)
    robo.seguir(d, [(PAGINA, 7, ROTULOS["nome"])])
    casos_robo.guardar(d, "perfil", "antes", "a página antes da troca", passo=PROCESSO)
    feitos = {}
    for item in faltam:
        try:
            de_antes = (linha(robo.tela(d), ROTULOS["nome"]) or {}).get("valor") or ""
            feitos[item] = _trocar_a_foto(d, pedido[item]) if item == "foto" else _trocar_o_texto(d, item, pedido[item])
        except (robo.Parada, robo.Verificacao) as e:
            casos_robo.guardar(d, "perfil", "parou", str(e) or "verificação", passo=PROCESSO)
            registro_processos.registrar(REGISTRO, PROCESSO, NAO_TROCOU, f"{item}: {e or 'a Verificação da Shopee na tela'}", ok=False)
            raise
        registro_processos.registrar(REGISTRO, PROCESSO, feitos[item], item, ok=True)
        if item == "nome" and feitos[item] == TROCADO:
            _anotar_a_marca(de_antes, pedido[item])
    casos_robo.guardar(d, "perfil", "depois", "a página depois da troca", passo=PROCESSO)
    return feitos


def main(argumentos):
    if len(argumentos) != 2 or argumentos[0] != "guardar":
        print("uso: perfil_da_shopee.py guardar TEXTO_CIFRADO")
        return 2
    import registro_privado
    try:
        itens = guardar(argumentos[1], registro_privado.chave())
    except PedidoRecusado as e:
        print(f"❌ Recusado: {e}")
        return 1
    except Exception as e:
        print(f"❌ Falhou: {type(e).__name__}")   # a mensagem de erro pode trazer o dado
        return 1
    print(f"✅ Pedido do perfil guardado: {', '.join(itens)}. Entra pelo passo perfil-novo do explorar.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
