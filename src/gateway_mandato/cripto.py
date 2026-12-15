"""Primitivas criptográficas: chaves Ed25519 e serialização canônica.

A serialização canônica garante que o mesmo conteúdo produza sempre os mesmos bytes,
independentemente da ordem dos campos. Segue o espírito do RFC 8785 (JCS) para os tipos
usados aqui: objetos com chaves ordenadas, sem espaços, UTF-8, números monetários como texto.
"""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
from cryptography.hazmat.primitives.serialization import (
    Encoding,
    NoEncryption,
    PrivateFormat,
    PublicFormat,
)


def b64(dados: bytes) -> str:
    return base64.urlsafe_b64encode(dados).decode("ascii").rstrip("=")


def de_b64(texto: str) -> bytes:
    preenchimento = "=" * (-len(texto) % 4)
    return base64.urlsafe_b64decode(texto + preenchimento)


def canonico(valor: Any) -> bytes:
    """Serializa um valor já em forma JSON (dict, list, str, int, bool, None) de forma canônica."""
    return json.dumps(
        valor, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")


@dataclass(frozen=True)
class ParDeChaves:
    privada: Ed25519PrivateKey

    @classmethod
    def gerar(cls) -> ParDeChaves:
        return cls(Ed25519PrivateKey.generate())

    @classmethod
    def de_semente(cls, semente: bytes) -> ParDeChaves:
        """Gera um par determinístico a partir de 32 bytes. Útil para demos e testes."""
        return cls(Ed25519PrivateKey.from_private_bytes(semente))

    @property
    def publica_b64(self) -> str:
        return b64(self.privada.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw))

    def semente(self) -> bytes:
        return self.privada.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())

    def assinar(self, mensagem: bytes) -> str:
        return b64(self.privada.sign(mensagem))


def verificar_assinatura(chave_publica_b64: str, mensagem: bytes, assinatura_b64: str) -> bool:
    try:
        chave = Ed25519PublicKey.from_public_bytes(de_b64(chave_publica_b64))
        chave.verify(de_b64(assinatura_b64), mensagem)
    except (InvalidSignature, ValueError):
        return False
    return True
