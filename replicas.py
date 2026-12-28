"""
A réplica: o produto que mostra o logo de uma marca famosa num anúncio que não diz a marca.

Quem vende cópia tira o nome da marca do anúncio, para a Shopee não achar, e deixa o logo no produto. A Shopee pune o vídeo do produto
falsificado (Contrafeito), e quem compra pelo vídeo recebe a cópia. Decisão do Claude (26/12/2026, P449 1): DECISOES.md, Shopee Vídeo.

Quem usa:
- as conferências em que a IA já olha o vídeo e a foto do anúncio (postador_shopee_video.ia_confere_produto, nos rascunhos do robô, no
  modo assistente e no grupo dos amigos, e videos_dos_campeoes, na busca de vídeos): ela diz também a marca que vê no produto (NO_PEDIDO),
  e o servidor procura a marca no nome do anúncio (suspeita), sem nenhuma chamada a mais;
- quem escolhe produto (robo_shopee_video.ditos_falsos): os que estão fora de vez (fora);
- o Claude, pelo video_ia.yml: a sonda (quem vende um produto e os anúncios de uma busca, com o tipo de cada loja, e a marca que a IA vê na
  foto deles, num caso cifrado) e o tirar e o devolver de um produto, com o pedido cifrado. O log diz só contagens.

  python3 replicas.py sonda|tirar|devolver TEXTO_CIFRADO
"""
import asyncio
import json
import logging
import os
import re
import sys
import unicodedata
from datetime import datetime

import api_shopee
import db
import registro_processos
from fuso import fuso_horario

logger = logging.getLogger(__name__)

# O tipo da loja na API de afiliado: a oficial da marca (a Shopee Mall). A indicada (2 e 4) não prova que é o original.
LOJA_OFICIAL = 1
# O que a IA diz a mais, na conferência que ela já faz.
NO_PEDIDO = ("Diga também a marca que aparece no produto: a marca famosa (de calçado, roupa, relógio, óculos, bolsa, perfume ou "
             "eletrônico), o time ou o personagem de desenho cujo nome ou logotipo está no próprio produto, no vídeo ou na foto do "
             "anúncio. Conta também a imitação dela: o nome com uma letra trocada, o logotipo quase igual ou a estampa de letras e "
             "símbolos repetidos que copia a dela; nesse caso, diga a marca imitada. Não conta a marca que quase ninguém conhece, a "
             "da loja, a estampa que qualquer um usa (listras, xadrez, bolinhas, flores, oncinha), nem a marca de outra coisa que só "
             "aparece no vídeo. Em \"marca_famosa\", diga se a maioria das pessoas no Brasil conhece essa marca, esse time ou esse "
             "personagem.")
# A 2ª resposta separa o nome da loja, escrito na foto do anúncio, da marca de verdade: a IA dava os dois na primeira (28/12/2026, 5h).
NO_JSON = '"marca": "o nome dela, ou vazio sem nenhuma", "marca_famosa": true ou false'
PROCESSO = "conferência da IA: a marca que o anúncio não diz"
PARECE_REPLICA, EM_LOJA_OFICIAL = "parece réplica", "da loja oficial"
# As palavras comuns que fazem parte do nome de uma marca: sozinhas no nome do anúncio, não dizem a marca.
PALAVRAS_COMUNS = {"air", "all", "star", "new", "sport", "original", "oficial", "the", "of", "clube", "club", "time", "personagem", "marca",
                   "logo", "logotipo", "desenho", "turma", "one", "max", "pro", "plus"}
# Os produtos fora de vez dos vídeos ({itemId: quando}): os que um comprador disse que são falsificados e os que o Claude tira.
CHAVE = "shopee_video_ditos_falsos"


def _palavras(texto):
    """As palavras do texto sem acento, maiúscula nem o s do plural."""
    simples = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode().casefold()
    return [palavra.rstrip("s") or palavra for palavra in re.findall(r"[a-z0-9]+", simples)]


def diz_a_marca(marca, nome):
    """
    O nome do anúncio diz a marca? Basta uma palavra própria dela ("Tommy", de Tommy Hilfiger), escrita junto ou separada; a que só
    tem palavras comuns ("All Star") precisa de todas. A IA às vezes dá mais de uma, ou a linha com a marca: vale qualquer uma.
    """
    do_nome = _palavras(nome)
    for parte in re.split(r"[,;/()|]|\s+(?:e|ou)\s+", str(marca or "")):
        palavras = _palavras(parte)
        proprias = [palavra for palavra in palavras if palavra not in PALAVRAS_COMUNS and len(palavra) > 1]
        if any(palavra in do_nome or (len(palavra) > 3 and any(outra.startswith(palavra) for outra in do_nome)) for palavra in proprias):
            return True
        # "Ray-Ban" e "RayBan", "AirPods" e "Air Pods"; a palavra curta não, que "Puma" está dentro de "de espuma".
        if len("".join(palavras)) > (3 if len(palavras) > 1 else 5) and "".join(palavras) in "".join(do_nome):
            return True
    return False


def loja_oficial(oferta):
    """O anúncio é da loja oficial da marca?"""
    tipos = (oferta or {}).get("shopType")
    return LOJA_OFICIAL in (tipos if isinstance(tipos, list) else [tipos])


def e_famosa(dados):
    """A marca que a IA viu é famosa? Só o "não" dela conta: sem essa resposta, na dúvida, é."""
    return (dados or {}).get("marca_famosa") is not False


async def suspeita(dados, nome, item, quem):
    """
    O produto parece réplica? dados é a resposta da IA à conferência, com a "marca" que ela viu no produto (NO_PEDIDO), nome o do anúncio,
    item o número dele e quem, no registro, a conferência que perguntou. A marca que o nome não diz só passa na loja oficial dela; sem a
    resposta da API, não passa. A marca que quase ninguém conhece, como a da loja, não é de réplica.
    """
    marca = " ".join(str((dados or {}).get("marca") or "").split())
    if not marca or not nome or not e_famosa(dados) or diz_a_marca(marca, nome):
        return False
    oficial = loja_oficial(await api_shopee.quem_vende(item))
    registro_processos.registrar("shopee_video", PROCESSO, EM_LOJA_OFICIAL if oficial else PARECE_REPLICA, quem, ok=None)
    return not oficial


def fora():
    """{itemId: quando} dos produtos fora de vez dos vídeos."""
    return {str(item): quando for item, quando in (db.ler_config(CHAVE, {}) or {}).items()}


def tirar(itens, agora=None):
    """Põe os produtos (itemId) fora de vez dos vídeos. Devolve quantos."""
    itens = list(dict.fromkeys(str(item) for item in itens if item))
    quando = (agora or datetime.now(fuso_horario)).strftime("%Y-%m-%d %H:%M:%S")
    if itens:
        db.atualizar_config(CHAVE, lambda dados: dados.update(dict.fromkeys(itens, quando)))
    return len(itens)


def devolver(itens):
    """Os produtos (itemId) voltam a poder ir nos vídeos. Devolve quantos estavam fora."""
    itens = {str(item) for item in itens}
    return db.atualizar_config(CHAVE, lambda dados: sum(dados.pop(item, None) is not None for item in itens)) or 0


# --- O que o Claude pede pelo video_ia.yml ---

async def _sondar(pedido):
    """Os anúncios pedidos ("itens") e os de cada busca ("buscas"), com o que a API diz de cada um, também o tipo da loja."""
    return {"itens": [await api_shopee.quem_vende(item) for item in pedido.get("itens") or []],
            "buscas": {busca: await api_shopee.quem_vende_na_busca(busca) for busca in pedido.get("buscas") or []}}


def _a_marca_na_foto(oferta):
    """O que a IA responde ao NO_PEDIDO vendo só a foto do anúncio, e se a suspeita o tiraria dos vídeos; None sem a foto ou a resposta."""
    import edicao_video
    import postador_shopee_video as ps
    nome, foto = (oferta or {}).get("productName") or "", ps.baixar_foto((oferta or {}).get("imageUrl"))
    if not nome or not foto:
        return None
    pergunta = (f'A imagem é a foto do anúncio de "{nome}" na Shopee.\n' + NO_PEDIDO.replace("no vídeo ou na foto do anúncio", "na foto")
                + f"\nResponda só com um JSON: {{{NO_JSON}}}")
    dados = edicao_video._json_do_texto(edicao_video._resposta_das_fotos(pergunta, [(foto, "image/jpeg")]))
    if dados is None:
        return None
    marca = " ".join(str(dados.get("marca") or "").split())
    return {"nome": nome, "marca": marca, "famosa": e_famosa(dados),
            "sairia": bool(marca) and e_famosa(dados) and not diz_a_marca(marca, nome) and not loja_oficial(oferta)}


def sonda(pedido):
    """O pedido do Claude: "itens" e "buscas" (_sondar) e, com "olhar" verdadeiro, a marca que a IA vê na foto de cada item."""
    import casos_robo
    achado = asyncio.run(_sondar(pedido))
    if pedido.get("olhar"):
        achado["marcas"] = [_a_marca_na_foto(oferta) for oferta in achado["itens"]]
        respostas = [marca for marca in achado["marcas"] if marca]
        print(f"Fotos olhadas: {len(respostas)}; com marca: {sum(bool(m['marca']) for m in respostas)}; sairiam: "
              f"{sum(m['sairia'] for m in respostas)}")
    buscas = [oferta for ofertas in achado["buscas"].values() for oferta in ofertas]
    print(f"Anúncios: {sum(map(bool, achado['itens']))} de {len(achado['itens'])}; nas buscas: {len(buscas)}, de loja oficial: "
          f"{sum(map(loja_oficial, buscas))}")
    pasta = casos_robo.guardar(None, "replicas", "sonda", "quem vende o produto, para o Claude ver")
    if pasta:
        with open(os.path.join(pasta, "achado.json"), "w", encoding="utf-8") as arquivo:
            json.dump(achado, arquivo, ensure_ascii=False, indent=1)
    return 0


def main(argumentos):
    if len(argumentos) != 2 or argumentos[0] not in ("sonda", "tirar", "devolver"):
        print(__doc__)
        return 2
    import registro_privado
    pedido = json.loads(registro_privado.abrir(argumentos[1], registro_privado.chave().decode("ascii")))
    if argumentos[0] == "sonda":
        return sonda(pedido)
    quantos = (tirar if argumentos[0] == "tirar" else devolver)(pedido.get("itens") or [])
    print(f"Produtos {'fora dos vídeos' if argumentos[0] == 'tirar' else 'de volta'}: {quantos}; fora ao todo: {len(fora())}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
