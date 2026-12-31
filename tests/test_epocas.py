"""As datas do comércio (epocas): os dias, os prazos da preferência e da busca, e o que se procura em cada uma."""
from datetime import date, datetime, timedelta

import pytest

import epocas


def _dia(texto):
    return datetime.strptime(texto, "%Y-%m-%d %H:%M").replace(tzinfo=epocas.fuso_horario)


def test_datas_do_comercio_e_a_proxima_epoca():
    # Escolha do Rafael (26/11/2026, P310 1): as datas do comércio com produtos próprios, com as que mudam de dia (a
    # Páscoa, o Carnaval, o Dia das Mães e o dos Pais), e a próxima, de 3 a 30 dias.
    datas = {nome: data for data, nome in epocas.datas_do_comercio(2026)}
    assert datas["Páscoa"] == date(2026, 4, 5) and datas["Carnaval"] == date(2026, 2, 17)
    assert datas["Dia das Mães"] == date(2026, 5, 10) and datas["Dia dos Pais"] == date(2026, 8, 9)
    assert datas["Volta às Aulas"] == date(2026, 2, 2) and datas["Natal"] == date(2026, 12, 25)
    assert epocas._pascoa(2027) == date(2027, 3, 28) and epocas._pascoa(2028) == date(2028, 4, 16)
    assert epocas.proxima_epoca(_dia("2026-11-26 12:00")) == (date(2026, 12, 25), "Natal")
    assert epocas.proxima_epoca(_dia("2026-11-20 12:00")) is None              # o Natal a 35 dias
    assert epocas.proxima_epoca(_dia("2026-12-25 12:00")) == (date(2027, 1, 1), "Ano Novo")
    # Escolha do Rafael (23/12/2026, P460 2): a preferência para 3 dias antes da data (o último dia do Natal é 22/12),
    # porque mais perto quem compra já recebe depois, e a data seguinte entra no lugar.
    assert epocas.proxima_epoca(_dia("2026-12-22 23:59")) == (date(2026, 12, 25), "Natal")
    assert epocas.proxima_epoca(_dia("2026-12-23 00:00")) == (date(2027, 1, 1), "Ano Novo")
    assert epocas.proxima_epoca(_dia("2026-12-29 12:00")) == (date(2027, 1, 1), "Ano Novo")
    assert epocas.proxima_epoca(_dia("2026-12-30 12:00")) is None               # a Volta às Aulas a 33 dias
    assert epocas.proxima_epoca(_dia("2027-01-02 12:00")) == (date(2027, 2, 1), "Volta às Aulas")


def test_a_busca_comeca_antes_da_preferencia():
    nomes = lambda dia: [nome for _data, nome in epocas.epocas_da_busca(_dia(dia))]     # noqa: E731
    assert nomes("2026-12-25 12:00") == ["Ano Novo", "Volta às Aulas"] and nomes("2026-12-30 12:00") == ["Volta às Aulas"]
    assert nomes("2026-12-21 12:00") == ["Natal", "Ano Novo"]                            # a Volta às Aulas a 42 dias
    assert nomes("2027-01-20 12:00") == ["Volta às Aulas", "Carnaval"] and nomes("2027-04-10 12:00") == ["Dia das Mães"]
    assert nomes("2027-01-30 12:00") == ["Carnaval", "Dia da Mulher"]


@pytest.mark.parametrize("dia, fim, nome", [
    ("2026-12-20 23:59", date(2026, 12, 20), "Primavera"), ("2026-12-21 00:00", date(2027, 3, 19), "Verão"),
    ("2026-12-31 12:00", date(2027, 3, 19), "Verão"), ("2027-01-01 00:00", date(2027, 3, 19), "Verão"),
    ("2027-03-20 12:00", date(2027, 6, 20), "Outono"), ("2027-06-21 12:00", date(2027, 9, 21), "Inverno"),
    ("2027-09-22 12:00", date(2027, 12, 20), "Primavera")])
def test_a_estacao_de_agora_no_brasil(dia, fim, nome):
    assert epocas.estacao(_dia(dia)) == epocas.estacao(_dia(dia).date()) == (fim, nome)
    assert epocas.ate_quando(fim, nome) == fim and epocas.ate_quando(date(2027, 2, 1), "Volta às Aulas") == date(2027, 1, 29)


def test_cada_estacao_tem_o_que_procurar_e_ja_vende_a_que_vem():
    # Pedido do Rafael (30/12/2026): no outono, o agasalho, "antes do frio", e na primavera, a sunga, "antes do calor".
    nomes = {nome for _dia, nome in epocas.COMECO_DAS_ESTACOES}
    assert set(epocas.PALAVRAS_DO_CLIMA) == set(epocas.NO_CLIMA) == nomes and not nomes & set(epocas.PALAVRAS)
    for nome in nomes:
        na_shopee, nas_legendas = epocas.na_shopee(nome), epocas.nas_legendas(nome)
        assert len(na_shopee) >= 12 and len(set(na_shopee)) == len(na_shopee) and len(nas_legendas) >= 12
        assert all(busca == busca.strip().lower() and 1 <= len(busca.split()) <= 5 for busca in na_shopee + nas_legendas)
    do_calor, do_frio = {"sunga", "ventilador", "biquíni"}, {"cobertor", "aquecedor", "moletom"}
    for nome, tem, nao_tem in (("Verão", do_calor, do_frio), ("Primavera", do_calor, do_frio), ("Outono", do_frio, do_calor),
                               ("Inverno", do_frio, do_calor)):
        assert tem <= set(epocas.na_shopee(nome)) and not nao_tem & set(epocas.na_shopee(nome)), nome


def test_as_festas_que_passaram():
    festas = epocas.festas_que_passaram
    assert festas(_dia("2026-12-24 12:00")) == [] and festas(_dia("2027-01-17 12:00")) == []
    assert festas(_dia("2026-12-25 00:01")) == [(date(2026, 12, 25), "Natal")]
    assert festas(_dia("2027-01-03 12:00")) == [(date(2026, 12, 25), "Natal"), (date(2027, 1, 1), "Ano Novo")]
    assert festas(_dia("2027-02-03 12:00")) == []


@pytest.mark.parametrize("nome", [nome for _data, nome in epocas.datas_do_comercio(2027)])
def test_toda_data_do_comercio_tem_o_que_procurar(nome):
    na_shopee, nas_legendas = epocas.na_shopee(nome), epocas.nas_legendas(nome)
    assert len(na_shopee) >= 4 and len(set(na_shopee)) == len(na_shopee) and len(set(nas_legendas)) == len(nas_legendas) >= 3
    assert all(busca == busca.strip().lower() and 1 <= len(busca.split()) <= 5 for busca in na_shopee + nas_legendas)


@pytest.mark.parametrize("dia, titulo, festa", [
    ("2026-12-28 07:38", "Kit Potes Herméticos Feliz Natal 🎄 #potes", "Natal"), ("2026-12-25 09:00", "Toalha Natalina 🎅 #mesa", "Natal"),
    ("2026-12-10 09:00", "Toalha Natalina 🎅 #mesa", ""), ("2026-12-28 07:38", "Vestido Branco Réveillon 🤍 #vestido", ""),
    ("2027-01-02 13:30", "Vestido Branco Réveillon 🤍 #vestido", "Ano Novo"), ("2027-01-02 13:30", "Taça de Vidro 🥂 #anonovo #natal", ""),
    ("2026-12-28 07:38", "Forma de Ovo de Páscoa 🐰 #forma", "Páscoa"), ("2027-03-01 08:00", "Forma de Ovo de Páscoa 🐰 #forma", ""),
    ("2027-01-02 13:30", "Mochila Escolar Volta às Aulas 🎒 #mochila", ""), ("2027-01-02 13:30", "Cano Novo para Pia 🔧 #cano", ""),
    ("2027-01-02 13:30", "", ""), ("2027-01-02 13:30", None, "")])
def test_o_titulo_de_uma_festa_que_passou_ou_esta_longe(dia, titulo, festa):
    assert epocas.festa_fora_da_hora(titulo, _dia(dia)) == festa and set(epocas.NOS_TEXTOS) == epocas.FESTAS_DE_UM_DIA


def test_a_hashtag_de_uma_data_longe_esta_fora_da_hora():
    fora = lambda hashtag, dia: epocas.fora_da_hora(hashtag, _dia(dia))                  # noqa: E731
    assert set(epocas.NAS_HASHTAGS) == set(epocas.PALAVRAS)
    for hashtag in ("diadasmaes", "presentediadasmaes", "diadospais", "diadosnamorados", "pascoa", "diadascriancas", "halloween",
                    "festajunina"):
        assert fora(hashtag, "2026-12-26 12:00"), hashtag
    assert not fora("diadasmaes", "2027-04-20 12:00") and not fora("diadasmaes", "2027-05-09 12:00")
    assert fora("diadasmaes", "2027-05-10 12:00")
    for hashtag in ("anonovo", "voltaasaulas", "natalia", "pais", "maes", "paisagem", "diadepraia"):
        assert not fora(hashtag, "2026-12-26 12:00"), hashtag
    assert fora("natal", "2026-12-26 12:00") and not fora("natal", "2026-12-25 12:00") and not fora("decoracaonatalina", "2026-11-20 12:00")


def test_nenhum_dia_do_ano_fica_com_a_busca_sem_palavras():
    for numero in range(366):
        for _data, nome in epocas.epocas_da_busca(_dia("2027-01-01 12:00") + timedelta(days=numero)):
            assert epocas.na_shopee(nome) and epocas.nas_legendas(nome), nome
    assert epocas.na_shopee("Black Friday") == [] and set(epocas.PALAVRAS) == {n for _d, n in epocas.datas_do_comercio(2027)}
