#!/usr/bin/env python
"""Gera um exemplo sintético de observação (HOT, COLD e SKY) em SDHDF.

Serve para exercitar calibração e baseline sem hardware: o script grava três
arquivos no diretório de observações (ou no caminho indicado) e imprime a
temperatura de antena recuperada, que deve bater com o T_sys do gabarito.

Uso:
    python scripts/exemplo_sintetico.py [--diretorio DIR] [--canais 256]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

from radioastro.application import calibration as cal
from radioastro.application import synthetic as syn
from radioastro.domain.shared.paths import get_observations_dir


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--diretorio",
        type=Path,
        default=get_observations_dir(),
        help="onde gravar os arquivos (padrão: diretório de observações)",
    )
    parser.add_argument("--canais", type=int, default=256, help="canais espectrais")
    parser.add_argument("--seed", type=int, default=7, help="semente do gerador")
    args = parser.parse_args(argv)

    arquivos = syn.gerar_exemplo(args.diretorio, channels=args.canais, seed=args.seed)
    for modo, caminho in arquivos.items():
        print(f"{modo.upper():5s} -> {caminho}")

    freqs = syn.eixo_de_frequencia(channels=args.canais)
    ceu, verdade = syn.espectro_sintetico(freqs, seed=args.seed, rfi_db=0.0)
    calibracao = cal.calibracao_de_arquivos(arquivos["hot"], arquivos["cold"])
    temperatura = calibracao.calibrar(ceu)

    longe_da_linha = np.abs(freqs - verdade.linha_mhz) > 0.3
    nivel = float(np.nanmedian(temperatura[longe_da_linha]))
    no_centro = float(np.interp(verdade.linha_mhz, freqs, temperatura))
    print()
    print(f"T_sys recuperado   : {nivel:.2f} K (gabarito {verdade.t_sys_k:.2f} K)")
    print(
        f"T_A no pico da linha: {no_centro:.2f} K "
        f"(gabarito {verdade.t_sys_k + verdade.t_linha_k:.2f} K)"
    )

    baseline, inicio = cal.baseline_da_janela_mais_quieta(
        [(float(i), ceu) for i in range(60)], janela_sec=30.0, passo_sec=10.0
    )
    if baseline is not None:
        print(
            f"baseline arPLS      : {float(np.nanmedian(baseline)):.2f} dB "
            f"(janela a partir de {inicio:.0f} s)"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
