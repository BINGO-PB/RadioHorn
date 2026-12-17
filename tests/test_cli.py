"""CLI de serviço: ``radioastro-stop`` derruba o console em execução."""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

import pytest
from click.testing import CliRunner

from radioastro.interfaces.viewer import service
from radioastro.interfaces.viewer.cli import main as cli


@pytest.fixture
def pid_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Isola o arquivo de PID numa pasta temporária."""
    caminho = tmp_path / "run" / "viewer.pid"
    monkeypatch.setenv(service.PID_ENV, str(caminho))
    return caminho


def _processo_longo() -> subprocess.Popen:
    """Processo filho que só termina quando recebe um sinal."""
    return subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])


def test_pid_roundtrip(pid_path: Path):
    """Gravar, ler e limpar o PID é o contrato mínimo do serviço."""
    service.write_pid(4321)

    assert pid_path.exists()
    assert service.read_pid() == 4321

    service.clear_pid()

    assert service.read_pid() is None
    assert not pid_path.exists()


def test_pid_invalido_nao_quebra(pid_path: Path):
    pid_path.parent.mkdir(parents=True, exist_ok=True)
    pid_path.write_text("nao-e-numero\n", encoding="utf-8")

    assert service.read_pid() is None
    assert service.service_status() == (False, None)


def test_stop_sem_servico(pid_path: Path):
    """Sem arquivo de PID, --stop informa e sai com código 1."""
    encerrou, mensagem = service.stop_service()

    assert encerrou is False
    assert "Nenhum serviço" in mensagem

    resultado = CliRunner().invoke(cli, ["--status"])

    assert resultado.exit_code == 1
    assert "Parado" in resultado.output


def test_stop_remove_pid_orfao(pid_path: Path):
    """PID que não corresponde a nenhum processo é descartado."""
    service.write_pid(999_999)

    encerrou, mensagem = service.stop_service(timeout=0.5)

    assert encerrou is False
    assert "Nenhum serviço" in mensagem
    assert service.read_pid() is None


def test_stop_encerra_o_processo_do_servico(pid_path: Path):
    """O comando mata o processo registrado e limpa o arquivo de PID."""
    processo = _processo_longo()
    try:
        service.write_pid(processo.pid)

        resultado = CliRunner().invoke(cli, [])

        assert resultado.exit_code == 0, resultado.output
        assert str(processo.pid) in resultado.output
        processo.wait(timeout=10)
        assert processo.returncode is not None
        assert service.read_pid() is None
    finally:
        if processo.poll() is None:  # pragma: no cover - limpeza de emergência
            processo.kill()
            processo.wait(timeout=5)


def test_stop_forca_o_encerramento(pid_path: Path):
    """--force vai direto ao SIGKILL e continua limpando o PID."""
    processo = _processo_longo()
    try:
        service.write_pid(processo.pid)

        encerrou, mensagem = service.stop_service(timeout=0.1, force=True)

        assert encerrou is True, mensagem
        processo.wait(timeout=10)
        assert service.read_pid() is None
    finally:
        if processo.poll() is None:  # pragma: no cover - limpeza de emergência
            processo.kill()
            processo.wait(timeout=5)


def test_status_encontra_o_servico(pid_path: Path):
    processo = _processo_longo()
    try:
        service.write_pid(processo.pid)

        rodando, pid = service.service_status()

        assert rodando is True
        assert pid == processo.pid
        assert CliRunner().invoke(cli, ["--status"]).exit_code == 0
    finally:
        processo.kill()
        processo.wait(timeout=5)
        service.clear_pid()


def test_stop_service_espera_o_encerramento(pid_path: Path):
    """O ``timeout`` é respeitado: o processo sai antes e o retorno é imediato."""
    processo = _processo_longo()
    try:
        service.write_pid(processo.pid)
        inicio = time.monotonic()

        encerrou, _mensagem = service.stop_service(timeout=10)

        assert encerrou is True
        assert time.monotonic() - inicio < 10
        processo.wait(timeout=10)
    finally:
        if processo.poll() is None:  # pragma: no cover - limpeza de emergência
            processo.kill()
            processo.wait(timeout=5)
