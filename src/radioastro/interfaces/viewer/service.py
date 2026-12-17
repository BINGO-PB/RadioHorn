"""Ciclo de vida do serviço do console: PID gravado e encerramento por CLI.

``radioastro-viewer`` grava o PID do servidor em ``data/run/viewer.pid`` ao subir
e apaga o arquivo ao encerrar. ``radioastro-stop`` lê esse arquivo e derruba o
serviço de qualquer terminal, sem precisar procurar o processo na mão.

O caminho pode ser trocado por ``MINIHORN_PID_FILE`` (útil em testes e quando
mais de um console roda na mesma máquina).
"""

from __future__ import annotations

import contextlib
import os
import signal
import time
from pathlib import Path

from radioastro.domain.shared.paths import get_data_dir

PID_ENV = "MINIHORN_PID_FILE"
"""Variável de ambiente que sobrescreve o caminho do arquivo de PID."""

DEFAULT_STOP_TIMEOUT_S = 10.0
"""Espera padrão pelo encerramento antes de escalar para ``SIGKILL``."""

_POLL_INTERVAL_S = 0.1


def pid_file() -> Path:
    """Caminho do arquivo de PID do serviço (``<data>/run/viewer.pid``)."""
    env = os.environ.get(PID_ENV)
    path = Path(env).expanduser() if env else get_data_dir() / "run" / "viewer.pid"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def write_pid(pid: int | None = None) -> Path:
    """Grava o PID do processo atual (ou de ``pid``) e devolve o caminho."""
    path = pid_file()
    path.write_text(f"{int(pid if pid is not None else os.getpid())}\n", encoding="utf-8")
    return path


def read_pid() -> int | None:
    """Lê o PID gravado; ``None`` quando o arquivo não existe ou é inválido."""
    path = pid_file()
    try:
        conteudo = path.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    try:
        return int(conteudo)
    except ValueError:
        return None


def clear_pid() -> None:
    """Remove o arquivo de PID (silencioso quando ele já não existe)."""
    with contextlib.suppress(OSError):
        pid_file().unlink()


def is_running(pid: int | None = None) -> bool:
    """Diz se o processo existe (sinal 0 não entrega nada, só testa o PID).

    Um processo que já terminou mas ainda não foi coletado pelo pai fica como
    *zumbi* e continuaria respondendo ao sinal 0; ele conta como parado, senão
    o ``stop`` esperaria para sempre por um serviço que já saiu.
    """
    alvo = read_pid() if pid is None else int(pid)
    if alvo is None or alvo <= 0:
        return False
    try:
        os.kill(alvo, 0)
    except ProcessLookupError:
        return False
    except PermissionError:  # existe, mas é de outro usuário
        return True
    return not _is_zombie(alvo)


def _is_zombie(pid: int) -> bool:
    """True quando ``/proc`` mostra o processo no estado ``Z`` (Linux).

    Fora do Linux o arquivo não existe e a resposta é sempre ``False``: o
    ``os.kill`` já respondeu que o PID está ocupado.
    """
    try:
        with open(f"/proc/{pid}/stat", encoding="utf-8") as handle:
            texto = handle.read()
    except OSError:
        return False
    # O campo 2 (nome) vem entre parênteses e pode conter espaços: o estado é
    # o primeiro campo depois do último fechamento de parênteses.
    posicao = texto.rfind(")")
    if posicao < 0:
        return False
    campos = texto[posicao + 1 :].split()
    return bool(campos) and campos[0] == "Z"


def service_status() -> tuple[bool, int | None]:
    """``(em execução, pid)`` do serviço, limpando um PID órfão."""
    pid = read_pid()
    if pid is None:
        return False, None
    if not is_running(pid):
        clear_pid()
        return False, None
    return True, pid


def stop_service(
    *,
    timeout: float = DEFAULT_STOP_TIMEOUT_S,
    force: bool = False,
) -> tuple[bool, str]:
    """Encerra o serviço em execução.

    Args:
        timeout: Segundos de espera pelo encerramento antes de escalar para
            ``SIGKILL``.
        force: Vai direto ao ``SIGKILL`` (sem pedir um encerramento limpo).

    Returns:
        ``(encerrou, mensagem)`` — mensagem pronta para o usuário, em português.
    """
    rodando, pid = service_status()
    if not rodando or pid is None:
        return False, f"Nenhum serviço em execução (nenhum PID válido em {pid_file()})."

    try:
        os.kill(pid, signal.SIGKILL if force else signal.SIGTERM)
    except ProcessLookupError:
        clear_pid()
        return False, f"O processo {pid} já havia terminado."
    except PermissionError:
        return False, f"Sem permissão para encerrar o processo {pid}."

    if _wait_for_exit(pid, timeout):
        clear_pid()
        return True, f"Serviço encerrado (PID {pid})."

    # Não morreu no prazo: insiste. Um servidor preso não pode ficar órfão.
    try:
        os.kill(pid, signal.SIGKILL)
    except ProcessLookupError:
        clear_pid()
        return True, f"Serviço encerrado (PID {pid})."
    if _wait_for_exit(pid, 2.0):
        clear_pid()
        return True, f"Serviço encerrado à força (PID {pid}, SIGKILL)."
    return False, f"O processo {pid} continuou ativo após SIGKILL."


def _wait_for_exit(pid: int, timeout: float) -> bool:
    """Aguarda o processo sumir (``timeout <= 0`` testa uma vez)."""
    limite = time.monotonic() + max(0.0, float(timeout))
    while True:
        if not is_running(pid):
            return True
        if time.monotonic() >= limite:
            return False
        time.sleep(_POLL_INTERVAL_S)
