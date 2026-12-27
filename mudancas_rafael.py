#!/usr/bin/env python3
"""
As mudanças que o Claude faz nos robôs, no privado do Rafael, cada uma com o antes e o depois.

Em 22/12/2026 (P449 1), o Rafael deu ao Claude a liberdade de decidir sozinho tudo o que dá para desfazer, com uma
condição: cada correção, edição ou mudança vai ao privado dele, dizendo o que era, o que ficou e por quê, para ele
conferir quando quiser. Se concorda, não responde nada: por isso, aqui não há botão nem lembrete. Se não concorda,
responde "volta N" (o número da mudança), mesmo dias depois, e o Claude desfaz. Desde 26/12/2026, a mensagem sai antes de a
mudança entrar no ar, com a hora em que ela entra (quando): "Desde que me avise antes". DECISOES.md, Trabalho com o Claude.

O caminho:
- com a mudança pronta e antes do merge, o Claude a escreve num JSON e cifra com a chave do servidor (o repositório, os logs
  e as entradas do Actions são públicos), e o avisar.yml (acao=mudanca) a leva ao servidor (receber): ela ganha um número na
  tabela mudancas_rafael e sai na hora no privado;
- a de imagem leva a foto do antes e do depois lado a lado (até a que cabe no avisar.yml); a de vídeo, os dois vídeos,
  que o Claude manda antes à PASTA_DOS_VIDEOS pelo pacote dos editados (os mudanca_*.mp4 do edicao_claude.receber);
- o "volta N", ou qualquer texto em resposta à mensagem da mudança, o bot_mestre anota (responder), confirma a ele e
  chama o Claude na hora (edicao_claude.chamar_o_claude), que lê o texto pelo olhar_canais.yml;
- desfeita, o Claude marca pelo avisar.yml (acao=desfeita): a mensagem dela diz que voltou, e ele recebe a confirmação.
  O comentário que não pede a volta, depois de tratado, sai da espera com acao=lida;
- às 21h13, no dia com mais de uma mudança, o bot_mestre manda a lista do dia, com o número de cada uma (lista_do_dia).

As que esperam o Claude aparecem no diagnóstico de hora em hora (checkup.robo_agora), só pelo número.

    python3 mudancas_rafael.py cifrar ARQUIVO.json [FOTO.jpg]   # no ambiente do Claude
    python3 mudancas_rafael.py nova TEXTO_CIFRADO               # no servidor (avisar.yml)
    python3 mudancas_rafael.py desfeita N | lida N              # no servidor (avisar.yml)

O JSON: {"onde": "...", "antes": "...", "depois": "...", "porque": "...", "ver": "o caminho no bot (opcional)",
"quando": "hoje, por volta das 6h (a hora em que entra no ar; sem ela, já entrou)", "videos": {"antes": "a.mp4",
"depois": "b.mp4"} (opcional, os nomes na PASTA_DOS_VIDEOS)}. O cifrar recusa o que passa do tamanho da mensagem
(TAMANHOS), porque o servidor cortaria calado.
"""
import base64
import html
import json
import logging
import os
import re
import sys
import tempfile
from datetime import datetime

import db
from fuso import fuso_horario

logger = logging.getLogger(__name__)

# As letras de cada parte: a mensagem inteira cabe nas 4096 do Telegram.
TAMANHOS = {"onde": 80, "antes": 900, "depois": 900, "porque": 500, "ver": 160, "quando": 80}
OBRIGATORIAS = ("onde", "antes", "depois", "porque")
# As entradas do workflow (avisar.yml) levam até 65.535 letras; a foto cifrada tem de caber nelas.
MAXIMO_CIFRADO = 60_000
# Os vídeos do antes e do depois, que chegam antes da mudança (edicao_claude.receber).
PASTA_DOS_VIDEOS = os.path.expanduser("~/shopee_video/mudancas")
# A chamada do Claude pela resposta do Rafael (edicao_claude.yml).
ACAO_DA_RESPOSTA = "resposta"
# A hora da lista do dia (o bot_mestre agenda), e de quantas mudanças ela vale a pena: a única do dia já tem a dela.
HORA_DA_LISTA, MINIMO_DA_LISTA = (21, 13), 2
# As letras do antes e do depois na lista do dia, que é só para achar o número, e as de cada mensagem dela.
TAMANHO_NA_LISTA, LETRAS_DA_MENSAGEM = 110, 3900
# O "volta 3", "volta a 3", "desfaz as mudanças 2 e 3", com ou sem mais texto depois. O número vem logo depois do verbo:
# "volta para o horário das 18" não é a mudança 18, nem os botões "Voltar ao Menu".
_VERBO = re.compile(r"^\W*(?:quero\s+(?:que\s+|q\s+)?)?(?:volta|volte|voltar|desfaz|desfa[çc]a|desfazer)\b", re.IGNORECASE)
_NUMEROS = re.compile(r"^\W*(?:(?:a|as|à|às)\s+)?(?:mudan[çc]as?\s+)?(?:n[ºo°.]*\s*)?(\d{1,5}(?:\s*(?:,|e)\s*\d{1,5})*)\b",
                      re.IGNORECASE)


def _momento(agora=None):
    return (agora or datetime.now(fuso_horario)).strftime("%Y-%m-%d %H:%M:%S")


def _criar_tabela(con):
    con.execute("CREATE TABLE IF NOT EXISTS mudancas_rafael (id INTEGER PRIMARY KEY AUTOINCREMENT, onde TEXT, "
                "antes TEXT, depois TEXT, porque TEXT, ver TEXT, criada TEXT, mensagem INTEGER, "
                "resposta TEXT, respondida_em TEXT, quer_volta INTEGER DEFAULT 0, tratada TEXT, desfeita TEXT, quando TEXT)")
    if "quando" not in {coluna[1] for coluna in con.execute("PRAGMA table_info(mudancas_rafael)")}:
        con.execute("ALTER TABLE mudancas_rafael ADD COLUMN quando TEXT")       # a tabela de antes de 26/12/2026


_CAMPOS = ("id", "onde", "antes", "depois", "porque", "ver", "quando", "criada", "mensagem", "resposta", "respondida_em",
           "quer_volta", "tratada", "desfeita")


def _buscar(onde="1 = 1", valores=(), ordem="id"):
    with db.conexao() as con:
        _criar_tabela(con)
        linhas = con.execute(f"SELECT {', '.join(_CAMPOS)} FROM mudancas_rafael WHERE {onde} ORDER BY {ordem}",
                             valores).fetchall()
    return [dict(zip(_CAMPOS, linha)) for linha in linhas]


def _gravar(numero, **campos):
    with db.conexao() as con:
        _criar_tabela(con)
        con.execute(f"UPDATE mudancas_rafael SET {', '.join(f'{campo} = ?' for campo in campos)} WHERE id = ?",
                    (*campos.values(), numero))


def nova(dados, agora=None):
    """Guarda a mudança e devolve o número dela (1, 2...). Sem uma das partes obrigatórias, levanta ValueError."""
    partes = {parte: str(dados.get(parte) or "").strip()[:tamanho] for parte, tamanho in TAMANHOS.items()}
    faltam = [parte for parte in OBRIGATORIAS if not partes[parte]]
    if faltam:
        raise ValueError("mudança sem " + ", ".join(faltam))
    with db.conexao() as con:
        _criar_tabela(con)
        return con.execute(f"INSERT INTO mudancas_rafael ({', '.join(TAMANHOS)}, criada) "
                           f"VALUES ({', '.join('?' * (len(TAMANHOS) + 1))})",
                           (*(partes[parte] for parte in TAMANHOS), _momento(agora))).lastrowid


def mudanca(numero):
    """A mudança pelo número; None se não existe."""
    achadas = _buscar("id = ?", (numero,))
    return achadas[0] if achadas else None


def da_mensagem(mensagem):
    """O número da mudança cuja mensagem no privado tem este id; None se não é de nenhuma."""
    achadas = _buscar("mensagem = ?", (mensagem,)) if type(mensagem) is int else []
    return achadas[0]["id"] if achadas else None


def _quando(texto):
    try:
        return f"{datetime.strptime(str(texto or ''), '%Y-%m-%d %H:%M:%S'):%d/%m, às %H:%M}"
    except ValueError:
        return ""


def montar_aviso(m):
    """
    A mensagem da mudança em HTML: onde, quando entra no ar, antes, depois, por quê e como dizer não; a desfeita diz que
    voltou.
    """
    linhas = [f"🔧 <b>Mudança {m['id']}: {html.escape(m['onde'])}</b>"]
    if m.get("desfeita"):
        linhas += ["", f"↩️ <b>Desfeita em {_quando(m['desfeita'])}:</b> voltou a ser como antes."]
    elif m.get("quando"):
        linhas += ["", f"⏰ <b>Entra no ar:</b> {html.escape(m['quando'])}"]
    linhas += ["", f"<b>Antes:</b> {html.escape(m['antes'])}", "", f"<b>Depois:</b> {html.escape(m['depois'])}",
               "", f"<b>Por quê:</b> {html.escape(m['porque'])}"]
    if m.get("ver"):
        linhas += ["", f"👀 <b>Onde ver:</b> {html.escape(m['ver'])}"]
    if not m.get("desfeita"):
        nao = "Se não quiser, responda" if m.get("quando") else "Para desfazer, responda"
        linhas += ["", f"Se concorda, não precisa responder. {nao} <b>volta {m['id']}</b>, aqui ou na conversa com o Claude, "
                       + ("antes ou depois." if m.get("quando") else "quando quiser.")]
    return "\n".join(linhas)


# --- A resposta do Rafael ---

def pedido(texto, em_resposta_a=None):
    """
    O que o texto do Rafael diz das mudanças: ([números], quer a volta), ou None quando não fala de nenhuma. Vale o
    "volta 3" escrito em qualquer lugar do privado e qualquer texto em resposta à mensagem de uma mudança (sem o número,
    é a dela; sem o "volta", é um comentário). em_resposta_a: o id da mensagem respondida.
    """
    texto = str(texto or "").strip()
    verbo, da_resposta = _VERBO.match(texto), da_mensagem(em_resposta_a)
    if verbo:
        numeros = _NUMEROS.match(texto[verbo.end():])
        if numeros:
            return [int(numero) for numero in re.findall(r"\d+", numeros[1])], True
    return ([da_resposta], bool(verbo)) if texto and da_resposta else None


def responder(numero, texto, quer_volta, agora=None):
    """
    Anota a resposta do Rafael a uma mudança, para o Claude. Devolve ("anotada", o texto da confirmação), ou
    ("nada", o porquê) quando ela não existe ou já foi desfeita.
    """
    m = mudanca(numero)
    if m is None:
        novas = [str(n["id"]) for n in _buscar(ordem="id DESC LIMIT 3")]
        return "nada", (f"Não achei a mudança {numero}." + (f" As mais novas: {', '.join(novas)}." if novas else ""))
    if m["desfeita"] and quer_volta:
        return "nada", f"A mudança {numero} ({m['onde']}) já foi desfeita em {_quando(m['desfeita'])}."
    _gravar(numero, resposta=str(texto or "").strip()[:1000], respondida_em=_momento(agora),
            quer_volta=int(bool(quer_volta)), tratada=None)
    if quer_volta:
        return "anotada", (f"↩️ Anotado: a mudança {numero} ({m['onde']}) vai voltar a ser como antes. A confirmação "
                           "chega aqui.")
    return "anotada", f"✍️ Anotado o que você escreveu sobre a mudança {numero} ({m['onde']}). O Claude vai ler."


def esperando():
    """As respostas do Rafael que o Claude ainda não tratou: [(número, quer a volta)]."""
    return [(m["id"], bool(m["quer_volta"])) for m in _buscar("respondida_em IS NOT NULL AND tratada IS NULL")]


def linha_do_diagnostico():
    """A linha do diagnóstico de hora em hora, só com os números (o log do Actions é público)."""
    voltas = [str(numero) for numero, quer in esperando() if quer]
    comentarios = [str(numero) for numero, quer in esperando() if not quer]
    return (f"Respostas do Rafael às mudanças do Claude esperando: {len(voltas) + len(comentarios)}"
            + (f" | voltas pedidas: {', '.join(voltas)}" if voltas else "")
            + (f" | comentários: {', '.join(comentarios)}" if comentarios else ""))


def marcar(numero, desfeita, agora=None):
    """O Claude tratou a resposta: desfeita (True) ou só lida. A mudança marcada; None se ela não existe."""
    if mudanca(numero) is None:
        return None
    campos = {"tratada": _momento(agora)}
    if desfeita:
        campos["desfeita"] = campos["tratada"]
    _gravar(numero, **campos)
    return mudanca(numero)


# --- A lista do dia ---

def do_dia(agora=None):
    """As mudanças mandadas no dia, da primeira à última."""
    return _buscar("substr(criada, 1, 10) = ?", (_momento(agora)[:10],))


def _curto(texto):
    """A 1ª frase do texto, cortada numa palavra em TAMANHO_NA_LISTA letras."""
    frase = re.split(r"(?<=[.!?])\s", " ".join(str(texto or "").split()), maxsplit=1)[0]
    if len(frase) <= TAMANHO_NA_LISTA:
        return frase
    return frase[:TAMANHO_NA_LISTA].rsplit(" ", 1)[0].rstrip(" ,;:") + "…"


def lista_do_dia(agora=None):
    """
    A lista das mudanças do dia em HTML, com o número, o antes e o depois de cada uma: as mensagens que a levam, cada uma
    dentro do limite do Telegram (em 22/12/2026 foram mais de 20 no dia); [] com menos de MINIMO_DA_LISTA.
    """
    mudancas = do_dia(agora)
    if len(mudancas) < MINIMO_DA_LISTA:
        return []
    mensagens = [f"📋 <b>O que o Claude mudou hoje ({len(mudancas)})</b>"]
    itens = [f"<b>{m['id']}. {html.escape(m['onde'])}</b>" + (" (desfeita)" if m["desfeita"] else "")
             + f"\nAntes: {html.escape(_curto(m['antes']))}\nDepois: {html.escape(_curto(m['depois']))}" for m in mudancas]
    for item in itens + ["O antes e o depois inteiros estão na mensagem de cada uma. Para desfazer, responda "
                         "<b>volta</b> e o número."]:
        if len(mensagens[-1]) + len(item) > LETRAS_DA_MENSAGEM:
            mensagens.append("📋 <b>Continuação</b>")
        mensagens[-1] += "\n\n" + item
    return mensagens


# --- O envio (no servidor) ---

def _mandar_os_anexos(numero, dados):
    """A foto (o antes e o depois lado a lado) e os dois vídeos, antes do texto. O que não sai não segura o texto."""
    import avisar_rafael
    foto = str(dados.get("foto") or "")
    if foto:
        with tempfile.TemporaryDirectory() as pasta:
            caminho = os.path.join(pasta, "antes_e_depois.jpg")
            with open(caminho, "wb") as arquivo:
                arquivo.write(base64.b64decode(foto))
            avisar_rafael.mandar_foto(caminho, f"🔧 Mudança {numero}: à esquerda, o antes; à direita, o depois.")
    videos = dados.get("videos") if isinstance(dados.get("videos"), dict) else {}
    for quando, rotulo in (("antes", "antes"), ("depois", "depois")):
        nome = os.path.basename(str(videos.get(quando) or ""))
        caminho = os.path.join(PASTA_DOS_VIDEOS, nome)
        if nome and os.path.isfile(caminho):
            # A amostra de um som, com 12 s, já passou por outra versão do vídeo do dia (mensagem do Rafael de 25/12, 0h29).
            avisar_rafael.mandar_video(caminho, f"🔧 Mudança {numero}: o {rotulo}. É só uma amostra, não é para postar.")
            os.remove(caminho)


def receber(texto_cifrado, agora=None):
    """No servidor: abre a mudança cifrada, guarda, manda ao privado e devolve (o número, saiu ou não)."""
    import avisar_rafael
    import perguntas_rafael
    import registro_privado
    dados = perguntas_rafael.abrir(texto_cifrado, registro_privado.chave())
    numero = nova(dados, agora)
    try:
        _mandar_os_anexos(numero, dados)
    except Exception as e:
        logger.warning(f"⚠️ [Mudanças do Claude] Anexo da mudança {numero} não saiu: {type(e).__name__}")
    mensagem = avisar_rafael.mandar_texto_com_id(montar_aviso(mudanca(numero)), html=True)
    if type(mensagem) is int:
        _gravar(numero, mensagem=mensagem)
    return numero, mensagem is not None


def tratar(numero, desfeita, agora=None):
    """No servidor: marca a mudança como desfeita ou lida e, na desfeita, avisa o Rafael. True se ela existe."""
    import avisar_rafael
    m = marcar(numero, desfeita, agora)
    if m is None:
        return False
    if desfeita:
        if m["mensagem"]:
            avisar_rafael.editar_texto(m["mensagem"], montar_aviso(m), html=True)
        avisar_rafael.mandar_texto(f"↩️ Mudança {numero} desfeita: {m['onde']} voltou a ser como antes.")
    return True


# --- Linha de comando ---

def passa_do_limite(dados):
    """O que falta ou passaria do tamanho na mensagem. Lista vazia: tudo cabe."""
    problemas = [f"falta {parte}" for parte in OBRIGATORIAS if not str(dados.get(parte) or "").strip()]
    return problemas + [f"{parte} com {len(str(dados.get(parte) or '').strip())} letras (máximo {tamanho})"
                        for parte, tamanho in TAMANHOS.items() if len(str(dados.get(parte) or "").strip()) > tamanho]


def _cifrar(argumentos):
    """No ambiente do Claude: imprime a mudança cifrada, com a foto dentro; o problema vai ao stderr."""
    import perguntas_rafael
    import registro_privado
    chave = os.getenv(registro_privado.VARIAVEL_CHAVE, "").strip()
    if not chave:
        print(f"❌ {registro_privado.VARIAVEL_CHAVE} ausente no ambiente", file=sys.stderr)
        return 1
    with open(argumentos[0], encoding="utf-8") as arquivo:
        dados = json.load(arquivo)
    problemas = passa_do_limite(dados)
    if len(argumentos) > 1:
        with open(argumentos[1], "rb") as arquivo:
            dados["foto"] = base64.b64encode(arquivo.read()).decode()
    cifrado = "" if problemas else perguntas_rafael.cifrar(dados, chave)
    if len(cifrado) > MAXIMO_CIFRADO:
        problemas.append(f"cifrada com {len(cifrado)} letras (máximo {MAXIMO_CIFRADO}): foto menor")
    if problemas:
        print("❌ Não cabe na mensagem do privado: " + "; ".join(problemas), file=sys.stderr)
        return 1
    print(cifrado)
    return 0


def main(argumentos):
    if len(argumentos) in (2, 3) and argumentos[0] == "cifrar":
        return _cifrar(argumentos[1:])
    if len(argumentos) != 2 or argumentos[0] not in ("nova", "desfeita", "lida"):
        print("uso: mudancas_rafael.py cifrar ARQUIVO.json [FOTO.jpg] | nova TEXTO_CIFRADO | desfeita N | lida N")
        return 2
    acao, valor = argumentos
    try:
        if acao == "nova":
            numero, saiu = receber(valor)
            print(f"✅ Mudança {numero} guardada e enviada ao Rafael." if saiu
                  else f"❌ Mudança {numero} guardada, mas o Telegram recusou a mensagem.")
            return 0 if saiu else 1
        numero = int(valor) if valor.strip().isdigit() else 0
        if not tratar(numero, acao == "desfeita"):
            print("⚠️ Número não encontrado.")
            return 1
        print(f"✅ Mudança {numero} " + ("desfeita, e o Rafael avisado." if acao == "desfeita" else "lida."))
        return 0
    except Exception as e:
        # Só o tipo: a mensagem pode trazer o texto da mudança ou a URL com o token.
        print(f"❌ Falhou: {type(e).__name__}")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
