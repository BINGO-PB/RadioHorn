#!/usr/bin/env python3
"""
Script para setup de ambiente de desenvolvimento.
Parte da modularização do Makefile do Minihorn.

Usage:
    python tools/setup_dev_environment.py [OPTIONS]

Copyright (c) 2026 BINGO Collaboration
"""

import argparse
import subprocess
import sys


def run_command(cmd, description="", check=True):
    """Execute command with logging."""
    print(f"🔄 {description}")
    try:
        result = subprocess.run(
            cmd, shell=True, check=check, capture_output=True, text=True
        )
        if result.stdout:
            print(result.stdout)
        print(f"✅ {description} - concluído")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Erro em: {description}")
        print(f"Comando: {cmd}")
        print(f"Erro: {e.stderr}")
        return False


def create_conda_env(env_name="minihorn"):
    """Create conda environment."""
    return run_command(
        f"conda create -n {env_name} python=3.10 -y",
        f"Criando ambiente conda {env_name}",
    )


def install_conda_dependencies(env_name="minihorn"):
    """Install conda dependencies."""
    conda_packages = [
        "gnuradio",
        "uhd",
        "numpy",
        "scipy",
        "matplotlib",
        "h5py",
        "pyyaml",
        "astropy",
        "pytz",
        "skyfield",
        "pandas",
    ]

    cmd = f"conda install -n {env_name} -c conda-forge {' '.join(conda_packages)} -y"
    return run_command(cmd, "Instalando dependências conda")


def install_pip_dependencies(env_name="minihorn"):
    """Install pip dependencies."""
    commands = [
        f"conda run -n {env_name} pip install --upgrade pip",
        f"conda run -n {env_name} pip install -r requirements.txt",
    ]

    for cmd in commands:
        if not run_command(cmd, "Instalando dependências pip"):
            return False
    return True


def install_dev_dependencies(env_name="minihorn"):
    """Install development dependencies."""
    dev_packages = ["pytest", "black", "flake8", "mypy"]

    cmd = f"conda install -n {env_name} -c conda-forge {' '.join(dev_packages)} -y"
    success = run_command(cmd, "Instalando dependências de desenvolvimento")

    if success:
        run_command(
            f"conda run -n {env_name} pip install pytest-cov", "Instalando pytest-cov"
        )

    return success


def install_package_dev_mode(env_name="minihorn"):
    """Install package in development mode."""
    return run_command(
        f"conda run -n {env_name} pip install -e .[dev]",
        "Instalando pacote em modo desenvolvimento",
    )


def main():
    parser = argparse.ArgumentParser(description="Setup desenvolvimento Minihorn")
    parser.add_argument("--env-name", default="minihorn", help="Nome do ambiente conda")
    parser.add_argument(
        "--skip-conda", action="store_true", help="Pular criação do ambiente conda"
    )
    parser.add_argument(
        "--dev-only", action="store_true", help="Instalar apenas dependências dev"
    )

    args = parser.parse_args()

    print("🚀 Setup do ambiente de desenvolvimento Minihorn")
    print("=" * 50)

    if not args.skip_conda:
        if not create_conda_env(args.env_name):
            sys.exit(1)

    if not args.dev_only:
        if not install_conda_dependencies(args.env_name):
            sys.exit(1)

        if not install_pip_dependencies(args.env_name):
            sys.exit(1)

    if not install_dev_dependencies(args.env_name):
        sys.exit(1)

    if not install_package_dev_mode(args.env_name):
        sys.exit(1)

    print("\n🎉 Setup completo!")
    print(f"💡 Para ativar: conda activate {args.env_name}")
    print("💡 Comandos disponíveis:")
    print("   • minihorn-run --help")
    print("   • minihorn-viewer --help")


if __name__ == "__main__":
    main()
