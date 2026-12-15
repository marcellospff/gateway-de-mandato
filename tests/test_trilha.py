from __future__ import annotations

import itertools
import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from gateway_mandato.cripto import ParDeChaves
from gateway_mandato.trilha import (
    Ancora,
    ArmazenamentoEmMemoria,
    ArmazenamentoSQLite,
    Ator,
    Evento,
    TipoAtor,
    TipoEvento,
    Trilha,
    verificar_eventos,
)

T0 = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)
PESSOA = Ator(tipo=TipoAtor.PESSOA, id="pessoa_marina")
AGENTE = Ator(tipo=TipoAtor.AGENTE, id="agente_compras")
GATEWAY = Ator(tipo=TipoAtor.GATEWAY, id="gateway")
CHAVES_GATEWAY = ParDeChaves.de_semente(b"\x07" * 32)


def popular(trilha: Trilha) -> None:
    trilha.registrar(TipoEvento.MANDATO_REGISTRADO, PESSOA, T0, mandato_id="mdt_001")
    trilha.registrar(
        TipoEvento.TAREFA_CRIADA,
        PESSOA,
        T0 + timedelta(minutes=1),
        mandato_id="mdt_001",
        tarefa_id="trf_001",
        dados={"texto": "compre ração até R$ 150", "teto": Decimal("150.00")},
    )
    trilha.registrar(
        TipoEvento.PAGAMENTO_SOLICITADO,
        AGENTE,
        T0 + timedelta(minutes=5),
        mandato_id="mdt_001",
        tarefa_id="trf_001",
        dados={"chave_pix": "golpe@exemplo.com", "valor": "900.00"},
    )
    trilha.registrar(
        TipoEvento.DECISAO,
        GATEWAY,
        T0 + timedelta(minutes=5),
        mandato_id="mdt_001",
        tarefa_id="trf_001",
        dados={"resultado": "bloquear", "motivos": ["favorecido_nao_permitido"]},
    )


@pytest.fixture
def trilha_memoria() -> Trilha:
    trilha = Trilha(CHAVES_GATEWAY, ArmazenamentoEmMemoria())
    popular(trilha)
    return trilha


@pytest.fixture
def sqlite(tmp_path: Path) -> ArmazenamentoSQLite:
    return ArmazenamentoSQLite(tmp_path / "trilha.sqlite")


@pytest.fixture
def trilha_sqlite(sqlite: ArmazenamentoSQLite) -> Trilha:
    trilha = Trilha(CHAVES_GATEWAY, sqlite)
    popular(trilha)
    return trilha


def test_trilha_integra_passa_na_verificacao(trilha_memoria: Trilha) -> None:
    resultado = trilha_memoria.verificar(trilha_memoria.ancora())
    assert resultado.integra
    assert resultado.eventos_verificados == 4


def test_trilha_vazia_e_integra() -> None:
    trilha = Trilha(CHAVES_GATEWAY, ArmazenamentoEmMemoria())
    assert trilha.verificar(trilha.ancora()).integra


def test_eventos_sao_encadeados(trilha_memoria: Trilha) -> None:
    eventos = list(trilha_memoria.eventos())
    for anterior, atual in itertools.pairwise(eventos):
        assert atual.hash_anterior == anterior.hash
        assert atual.seq == anterior.seq + 1


def test_valores_decimais_viram_texto(trilha_memoria: Trilha) -> None:
    tarefa = list(trilha_memoria.eventos())[1]
    assert tarefa.dados["teto"] == "150.00"


def test_momento_sem_fuso_e_rejeitado() -> None:
    trilha = Trilha(CHAVES_GATEWAY, ArmazenamentoEmMemoria())
    with pytest.raises(ValueError, match="fuso"):
        trilha.registrar(TipoEvento.DECISAO, GATEWAY, datetime(2026, 12, 10))


def test_sqlite_persiste_e_reabre(tmp_path: Path) -> None:
    caminho = tmp_path / "t.sqlite"
    primeira = ArmazenamentoSQLite(caminho)
    popular(Trilha(CHAVES_GATEWAY, primeira))
    primeira.fechar()
    reaberta = Trilha(CHAVES_GATEWAY, ArmazenamentoSQLite(caminho))
    assert reaberta.verificar().eventos_verificados == 4
    novo = reaberta.registrar(TipoEvento.LIQUIDACAO, GATEWAY, T0 + timedelta(hours=1))
    assert novo.seq == 5
    assert reaberta.verificar(reaberta.ancora()).integra


# Ataques à trilha: alguém com acesso ao banco tenta esconder ou mudar o que aconteceu.


def _editar(sqlite: ArmazenamentoSQLite, seq: int, mudar: dict[str, object]) -> None:
    con = sqlite.conexao()
    (texto,) = con.execute("SELECT evento FROM eventos WHERE seq = ?", (seq,)).fetchone()
    dados = json.loads(texto)
    dados.update(mudar)
    con.execute("UPDATE eventos SET evento = ? WHERE seq = ?", (json.dumps(dados), seq))
    con.commit()


def test_detecta_edicao_de_conteudo(sqlite: ArmazenamentoSQLite, trilha_sqlite: Trilha) -> None:
    _editar(sqlite, 4, {"dados": {"resultado": "aprovar", "motivos": []}})
    resultado = trilha_sqlite.verificar()
    assert not resultado.integra
    assert resultado.seq_com_problema == 4
    assert resultado.motivo is not None and "alterado" in resultado.motivo


def test_detecta_troca_de_autor(sqlite: ArmazenamentoSQLite, trilha_sqlite: Trilha) -> None:
    _editar(sqlite, 3, {"ator": {"tipo": "pessoa", "id": "pessoa_marina"}})
    assert trilha_sqlite.verificar().seq_com_problema == 3


def test_detecta_remocao_no_meio(sqlite: ArmazenamentoSQLite, trilha_sqlite: Trilha) -> None:
    sqlite.conexao().execute("DELETE FROM eventos WHERE seq = 2")
    resultado = trilha_sqlite.verificar()
    assert not resultado.integra
    assert resultado.seq_com_problema == 3
    assert resultado.motivo is not None and "sequência" in resultado.motivo


def test_detecta_remocao_com_renumeracao(
    sqlite: ArmazenamentoSQLite, trilha_sqlite: Trilha
) -> None:
    con = sqlite.conexao()
    con.execute("DELETE FROM eventos WHERE seq = 2")
    for seq in (3, 4):
        _editar(sqlite, seq, {"seq": seq - 1})
        con.execute("UPDATE eventos SET seq = ? WHERE seq = ?", (seq - 1, seq))
    con.commit()
    resultado = trilha_sqlite.verificar()
    assert not resultado.integra
    assert resultado.seq_com_problema == 2


def test_detecta_rehash_sem_a_chave_do_gateway(trilha_memoria: Trilha) -> None:
    """O atacante altera o evento e recalcula o hash, mas não tem a chave do gateway."""
    eventos = list(trilha_memoria.eventos())
    alvo = eventos[3].model_copy(update={"dados": {"resultado": "aprovar"}})
    alvo = alvo.model_copy(update={"hash": alvo.hash_calculado()})
    resultado = verificar_eventos(iter([*eventos[:3], alvo]), trilha_memoria.chave_publica)
    assert not resultado.integra
    assert resultado.motivo == "assinatura do gateway inválida"


def test_detecta_reordenacao(trilha_memoria: Trilha) -> None:
    eventos = list(trilha_memoria.eventos())
    trocados = [eventos[0], eventos[2], eventos[1], eventos[3]]
    resultado = verificar_eventos(iter(trocados), trilha_memoria.chave_publica)
    assert not resultado.integra
    assert resultado.seq_com_problema == 3


def test_truncamento_so_e_detectado_com_ancora(trilha_memoria: Trilha) -> None:
    ancora = trilha_memoria.ancora()
    truncada = list(trilha_memoria.eventos())[:3]
    sem_ancora = verificar_eventos(iter(truncada), trilha_memoria.chave_publica)
    com_ancora = verificar_eventos(iter(truncada), trilha_memoria.chave_publica, ancora)
    assert sem_ancora.integra
    assert not com_ancora.integra
    assert com_ancora.motivo is not None and "âncora" in com_ancora.motivo


def test_ancora_de_trilha_vazia() -> None:
    assert Trilha(CHAVES_GATEWAY, ArmazenamentoEmMemoria()).ancora() == Ancora(0, "0" * 64)


def test_evento_e_imutavel(trilha_memoria: Trilha) -> None:
    evento = next(trilha_memoria.eventos())
    with pytest.raises(ValueError):
        evento.seq = 99  # type: ignore[misc]
    assert isinstance(evento, Evento)
