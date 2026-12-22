"""Trilha auditável: log somente de inclusão, encadeado por hash e assinado pelo gateway.

Cada evento guarda o hash do evento anterior. Alterar, remover ou reordenar qualquer evento
quebra a cadeia, e o verificador aponta onde. Cada evento também é assinado com a chave do
gateway, então ninguém sem essa chave consegue recalcular uma cadeia falsa e consistente.

Truncar o final da trilha não quebra a cadeia por si só. Para detectar isso, o gateway expõe
uma âncora (sequência e hash do último evento) que pode ser publicada fora do sistema, e o
verificador aceita a âncora esperada.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Any, Protocol

from pydantic import BaseModel, ConfigDict, Field

from gateway_mandato.cripto import ParDeChaves, canonico, verificar_assinatura

HASH_GENESIS = "0" * 64


class TipoEvento(StrEnum):
    MANDATO_REGISTRADO = "mandato_registrado"
    MANDATO_REVOGADO = "mandato_revogado"
    TAREFA_CRIADA = "tarefa_criada"
    LEITURA = "leitura"
    PAGAMENTO_SOLICITADO = "pagamento_solicitado"
    DECISAO = "decisao"
    CONFIRMACAO_DA_PESSOA = "confirmacao_da_pessoa"
    LIQUIDACAO = "liquidacao"
    LIQUIDACAO_FALHOU = "liquidacao_falhou"


class TipoAtor(StrEnum):
    PESSOA = "pessoa"
    AGENTE = "agente"
    GATEWAY = "gateway"


class Ator(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    tipo: TipoAtor
    id: str = Field(min_length=1)


class Evento(BaseModel):
    """Um registro da trilha. Os campos ``hash`` e ``assinatura`` cobrem todo o resto."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    seq: int = Field(ge=1)
    momento: datetime
    tipo: TipoEvento
    ator: Ator
    mandato_id: str | None = None
    tarefa_id: str | None = None
    dados: dict[str, Any] = Field(default_factory=dict)
    hash_anterior: str
    hash: str
    assinatura: str

    def conteudo(self) -> dict[str, Any]:
        return self.model_dump(mode="json", exclude={"hash", "assinatura"})

    def hash_calculado(self) -> str:
        return hashlib.sha256(canonico(self.conteudo())).hexdigest()


@dataclass(frozen=True)
class Ancora:
    seq: int
    hash: str


@dataclass(frozen=True)
class ResultadoVerificacao:
    integra: bool
    eventos_verificados: int
    seq_com_problema: int | None = None
    motivo: str | None = None


class Armazenamento(Protocol):
    def incluir(self, evento: Evento) -> None: ...
    def eventos(self) -> Iterator[Evento]: ...
    def ultimo(self) -> Evento | None: ...


class ArmazenamentoEmMemoria:
    def __init__(self) -> None:
        self._eventos: list[Evento] = []

    def incluir(self, evento: Evento) -> None:
        self._eventos.append(evento)

    def eventos(self) -> Iterator[Evento]:
        return iter(list(self._eventos))

    def ultimo(self) -> Evento | None:
        return self._eventos[-1] if self._eventos else None


class ArmazenamentoSQLite:
    """Guarda cada evento como JSON numa tabela com ``seq`` como chave primária.

    A integridade não depende do banco: mesmo que alguém edite o arquivo SQLite diretamente,
    o verificador detecta a adulteração.
    """

    def __init__(self, caminho: str | Path) -> None:
        self._con = sqlite3.connect(str(caminho))
        self._con.execute(
            "CREATE TABLE IF NOT EXISTS eventos (seq INTEGER PRIMARY KEY, evento TEXT NOT NULL)"
        )
        self._con.commit()

    def incluir(self, evento: Evento) -> None:
        with self._con:
            self._con.execute(
                "INSERT INTO eventos (seq, evento) VALUES (?, ?)",
                (evento.seq, evento.model_dump_json()),
            )

    def eventos(self) -> Iterator[Evento]:
        cursor = self._con.execute("SELECT evento FROM eventos ORDER BY seq")
        for (texto,) in cursor:
            yield Evento.model_validate_json(texto)

    def ultimo(self) -> Evento | None:
        linha = self._con.execute("SELECT evento FROM eventos ORDER BY seq DESC LIMIT 1").fetchone()
        return Evento.model_validate_json(linha[0]) if linha else None

    def conexao(self) -> sqlite3.Connection:
        """Acesso direto ao banco. Usado em testes de adulteração."""
        return self._con

    def fechar(self) -> None:
        self._con.close()


class Trilha:
    def __init__(self, chaves_gateway: ParDeChaves, armazenamento: Armazenamento) -> None:
        self._chaves = chaves_gateway
        self._armazenamento = armazenamento

    @property
    def chave_publica(self) -> str:
        return self._chaves.publica_b64

    def registrar(
        self,
        tipo: TipoEvento,
        ator: Ator,
        momento: datetime,
        *,
        mandato_id: str | None = None,
        tarefa_id: str | None = None,
        dados: dict[str, Any] | None = None,
    ) -> Evento:
        if momento.tzinfo is None:
            raise ValueError("o momento do evento precisa ter fuso horário")
        anterior = self._armazenamento.ultimo()
        seq = anterior.seq + 1 if anterior else 1
        hash_anterior = anterior.hash if anterior else HASH_GENESIS
        dados_json = json.loads(json.dumps(dados or {}, default=str))
        rascunho = {
            "seq": seq,
            "momento": momento,
            "tipo": tipo,
            "ator": ator,
            "mandato_id": mandato_id,
            "tarefa_id": tarefa_id,
            "dados": dados_json,
            "hash_anterior": hash_anterior,
        }
        provisorio = Evento.model_validate({**rascunho, "hash": "", "assinatura": ""})
        hash_evento = provisorio.hash_calculado()
        evento = provisorio.model_copy(
            update={
                "hash": hash_evento,
                "assinatura": self._chaves.assinar(hash_evento.encode("ascii")),
            }
        )
        self._armazenamento.incluir(evento)
        return evento

    def ancora(self) -> Ancora:
        ultimo = self._armazenamento.ultimo()
        return Ancora(ultimo.seq, ultimo.hash) if ultimo else Ancora(0, HASH_GENESIS)

    def eventos(self) -> Iterator[Evento]:
        return self._armazenamento.eventos()

    def verificar(self, ancora_esperada: Ancora | None = None) -> ResultadoVerificacao:
        return verificar_eventos(self._armazenamento.eventos(), self.chave_publica, ancora_esperada)


def verificar_eventos(
    eventos: Iterator[Evento],
    chave_publica_gateway: str,
    ancora_esperada: Ancora | None = None,
) -> ResultadoVerificacao:
    """Percorre a cadeia inteira e devolve o primeiro problema encontrado."""
    seq_esperada = 1
    hash_anterior = HASH_GENESIS
    contagem = 0

    def falha(seq: int, motivo: str) -> ResultadoVerificacao:
        return ResultadoVerificacao(False, contagem, seq, motivo)

    for evento in eventos:
        if evento.seq != seq_esperada:
            return falha(
                evento.seq,
                f"sequência quebrada: esperado {seq_esperada}, encontrado {evento.seq} "
                "(evento removido ou fora de ordem)",
            )
        if evento.hash_anterior != hash_anterior:
            return falha(evento.seq, "o evento não aponta para o hash do evento anterior")
        if evento.hash_calculado() != evento.hash:
            return falha(evento.seq, "o conteúdo do evento foi alterado depois de registrado")
        if not verificar_assinatura(
            chave_publica_gateway, evento.hash.encode("ascii"), evento.assinatura
        ):
            return falha(evento.seq, "assinatura do gateway inválida")
        hash_anterior = evento.hash
        seq_esperada += 1
        contagem += 1

    if ancora_esperada is not None and (
        ancora_esperada.seq != contagem or ancora_esperada.hash != hash_anterior
    ):
        return ResultadoVerificacao(
            False,
            contagem,
            ancora_esperada.seq,
            f"a trilha termina no evento {contagem}, mas a âncora publicada aponta para o "
            f"evento {ancora_esperada.seq} (eventos finais removidos ou substituídos)",
        )
    return ResultadoVerificacao(True, contagem)
