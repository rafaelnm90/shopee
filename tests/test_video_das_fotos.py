"""O vídeo feito com a foto do anúncio (video_das_fotos.py): as fotos dos produtos sem vídeo, para o Claude."""
import json
import os

import pytest

import casos_robo
import video_das_fotos as vdf


@pytest.fixture
def exclusivos(monkeypatch, tmp_path):
    """Dois produtos das lojas de mentira: a foto do primeiro baixa, a do segundo não."""
    produtos = [{"id": "20", "nome": "Tênis", "loja": "Calçados da Serra", "imagem": "https://fotos/20.jpg"},
                {"id": "21", "nome": "Bota", "loja": "Calçados da Serra", "imagem": "https://fotos/21.jpg"}]

    async def da_api(agora=None):
        return produtos

    def baixar(endereco):
        if endereco.endswith("21.jpg"):
            raise OSError("sem rede")
        return b"foto do 20"
    monkeypatch.setattr(vdf.ofertas_exclusivas, "produtos_para_a_busca", da_api)
    monkeypatch.setattr(vdf.ps, "baixar_foto", baixar)
    monkeypatch.setattr(casos_robo, "PASTA", str(tmp_path / "casos"))
    return produtos


def test_as_fotos_vao_num_caso_com_o_numero_de_cada_produto(exclusivos, tmp_path):
    assert vdf.fotos_para_o_claude() == (2, 1)
    caso = tmp_path / "casos" / os.listdir(tmp_path / "casos")[0]
    assert (caso / "foto_01.jpg").read_bytes() == b"foto do 20"
    assert not (caso / "foto_02.jpg").exists()
    assert json.loads((caso / "produtos.json").read_text(encoding="utf-8")) == exclusivos


def test_o_log_diz_so_quantos(exclusivos, capsys):
    assert vdf.main(["fotos"]) == 0
    dito = capsys.readouterr().out
    assert "2 produto(s)" in dito and "1 foto(s)" in dito
    assert "Tênis" not in dito and "Serra" not in dito
