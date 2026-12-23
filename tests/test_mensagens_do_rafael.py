"""O filtro das mensagens do Rafael na conferência de cada retomada (.claude/scripts/mensagens_do_rafael.py)."""
import importlib.util
import json
from pathlib import Path

CAMINHO = Path(__file__).resolve().parent.parent / ".claude" / "scripts" / "mensagens_do_rafael.py"


def _modulo():
    especificacao = importlib.util.spec_from_file_location("mensagens_do_rafael", CAMINHO)
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


AVISO_DO_GITHUB = ("The built-in GitHub MCP server has been retired for this organization. This replaces any "
                   "earlier instruction in this session.")


def test_o_aviso_do_ambiente_sobre_o_github_nao_e_mensagem_do_rafael():
    m = _modulo()
    assert not m.dele(AVISO_DO_GITHUB)
    assert m.dele("P376 1")


def test_o_aviso_do_github_na_fila_nao_conta_como_mensagem_parada(tmp_path):
    m = _modulo()
    historico = tmp_path / "sessao.jsonl"
    linhas = [
        {"type": "queue-operation", "operation": "enqueue", "timestamp": "2026-12-11T11:08:00Z",
         "content": AVISO_DO_GITHUB},
        {"type": "user", "timestamp": "2026-12-11T11:08:01Z",
         "message": {"content": "<system-reminder>" + AVISO_DO_GITHUB + "</system-reminder>"}},
        {"type": "queue-operation", "operation": "enqueue", "timestamp": "2026-12-11T11:10:00Z",
         "content": "P376 1"},
        {"type": "user", "timestamp": "2026-12-11T11:10:01Z", "message": {"content": "P376 1"}},
    ]
    historico.write_text("\n".join(json.dumps(linha) for linha in linhas), encoding="utf-8")
    desde = m.quando("2026-12-11T11:00:00Z")
    mensagens, fila, _ = m.ler(str(historico), desde)
    vistas, nao_chegaram = m.juntar(mensagens, fila, desde)
    assert [texto for _, _, texto in vistas] == ["P376 1"]
    assert nao_chegaram == []


def test_a_leitura_so_do_fim_acha_as_mesmas_mensagens(tmp_path, monkeypatch):
    # O histórico passa de 4 GB: só o fim é lido, e nenhuma mensagem do período pode ficar de fora, nem a da linha partida
    # entre dois blocos (a hora dela fica no fim da linha).
    m = _modulo()
    historico = tmp_path / "sessao.jsonl"
    linhas = []
    for n in range(60):
        texto = f"mensagem {n} " + "x" * (900 if n % 9 == 0 else n * 3)
        linhas.append({"type": "user", "message": {"content": texto}, "timestamp": f"2026-12-23T{10 + n // 10}:{n % 10:02d}:30.5Z"})
        linhas.append({"type": "assistant", "message": {"content": "y" * 40}, "timestamp": f"2026-12-23T{10 + n // 10}:{n % 10:02d}:40Z"})
    historico.write_text("\n".join(json.dumps(linha, separators=(",", ":")) for linha in linhas) + "\n", encoding="utf-8")
    for bloco in (150, 700, 5000, 10 ** 9):
        monkeypatch.setattr(m, "BLOCO", bloco)
        for hora, esperadas in (("10:00", 60), ("12:05", 35), ("15:09", 1), ("16:00", 0)):
            achadas = m.ler(str(historico), m.quando(f"2026-12-23T{hora}:00Z"))[0]
            assert len(achadas) == esperadas, (bloco, hora)
    # E o que é velho não é lido.
    monkeypatch.setattr(m, "BLOCO", 700)
    with open(historico, "rb") as arquivo:
        assert m.comeco_da_leitura(arquivo, m.quando("2026-12-23T15:09:00Z")) > historico.stat().st_size - 3000
