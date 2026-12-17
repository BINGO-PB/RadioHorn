"""Comandos de linha de comando do console (fora do servidor).

O único trabalho daqui é descobrir e derrubar o serviço que ``radioastro-viewer``
sobe: o servidor é um processo Panel, então ``radioastro-stop`` lê o PID gravado
em ``data/run/viewer.pid`` e envia ``SIGTERM`` (escalando para ``SIGKILL``).

Exemplos::

    radioastro-stop                 # encerra o serviço em execução
    radioastro-stop --timeout 3     # espera só 3 s pelo encerramento limpo
    radioastro-stop --force         # SIGKILL imediato
    radioastro-stop --status        # só informa se há serviço no ar
"""

from __future__ import annotations

import click

from radioastro.interfaces.viewer.service import (
    DEFAULT_STOP_TIMEOUT_S,
    pid_file,
    service_status,
    stop_service,
)


@click.command(context_settings={"help_option_names": ["-h", "--help"]})
@click.option(
    "--timeout",
    type=float,
    default=DEFAULT_STOP_TIMEOUT_S,
    show_default=True,
    help="Segundos de espera pelo encerramento limpo antes de escalar para SIGKILL.",
)
@click.option("--force", is_flag=True, help="Não espera: envia SIGKILL imediatamente.")
@click.option("--status", "somente_status", is_flag=True, help="Apenas informa o estado.")
def main(timeout: float, force: bool, somente_status: bool) -> None:
    """Para o serviço ``radioastro-viewer`` em execução.

    Sai com código 0 quando o serviço foi encerrado (ou já estava parado no modo
    ``--status``) e 1 quando não havia nada para parar.
    """
    if somente_status:
        rodando, pid = service_status()
        if rodando:
            click.secho(f"Em execução (PID {pid}).", fg="green")
        else:
            click.secho(f"Parado ({pid_file()}).", fg="yellow")
        raise SystemExit(0 if rodando else 1)

    encerrou, mensagem = stop_service(timeout=timeout, force=force)
    click.secho(mensagem, fg="green" if encerrou else "yellow")
    raise SystemExit(0 if encerrou else 1)


if __name__ == "__main__":  # pragma: no cover - conveniência de execução
    main()
