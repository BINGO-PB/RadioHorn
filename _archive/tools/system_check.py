#!/usr/bin/env python3
"""
Script para verificação do sistema e dependências.
Parte da modularização do Makefile do Minihorn.

Usage:
    python tools/system_check.py [OPTIONS]

Copyright (c) 2026 BINGO Collaboration
"""

import argparse
import shutil
import subprocess
import sys


def check_command_exists(cmd):
    """Check if a command exists in PATH."""
    return shutil.which(cmd) is not None


def run_command_safe(cmd, description=""):
    """Run command and capture output safely."""
    try:
        result = subprocess.run(
            cmd, shell=True, capture_output=True, text=True, timeout=10
        )
        return result.returncode == 0, result.stdout, result.stderr
    except subprocess.TimeoutExpired:
        return False, "", "Command timed out"
    except Exception as e:
        return False, "", str(e)


def check_python():
    """Check Python installation."""
    print("🐍 Verificando Python...")

    success, stdout, stderr = run_command_safe("python3 --version")
    if success:
        print(f"✅ Python: {stdout.strip()}")
        return True
    else:
        print(f"❌ Python não encontrado: {stderr}")
        return False


def check_conda():
    """Check conda installation."""
    print("📦 Verificando Conda...")

    if not check_command_exists("conda"):
        print("❌ Conda não encontrado no PATH")
        return False

    success, stdout, stderr = run_command_safe("conda --version")
    if success:
        print(f"✅ Conda: {stdout.strip()}")
        return True
    else:
        print(f"❌ Erro ao verificar conda: {stderr}")
        return False


def check_gnuradio():
    """Check GNU Radio installation."""
    print("📡 Verificando GNU Radio...")

    # Tentar comando de config
    success, stdout, stderr = run_command_safe("gnuradio-config-info --version")
    if success:
        print(f"✅ GNU Radio: {stdout.strip()}")
        return True

    # Tentar importar
    try:
        import gnuradio

        print(f"✅ GNU Radio Python: {gnuradio.__version__}")
        return True
    except ImportError:
        print("❌ GNU Radio não encontrado")
        return False


def check_uhd():
    """Check UHD installation."""
    print("📻 Verificando UHD...")

    if not check_command_exists("uhd_find_devices"):
        print("❌ UHD não encontrado no PATH")
        return False

    success, stdout, stderr = run_command_safe("uhd_find_devices --help")
    if success:
        print("✅ UHD disponível")

        # Tentar encontrar dispositivos
        success, devices, _ = run_command_safe("uhd_find_devices")
        if "No UHD Devices Found" in devices or not devices.strip():
            print("⚠️ Nenhum dispositivo USRP encontrado")
        else:
            print(f"📡 Dispositivos USRP encontrados:\n{devices}")

        return True
    else:
        print(f"❌ Erro ao verificar UHD: {stderr}")
        return False


def check_conda_env(env_name="minihorn"):
    """Check if conda environment exists."""
    print(f"🏠 Verificando ambiente conda '{env_name}'...")

    success, stdout, stderr = run_command_safe("conda env list")
    if success and env_name in stdout:
        print(f"✅ Ambiente '{env_name}' encontrado")
        return True
    else:
        print(f"❌ Ambiente '{env_name}' não encontrado")
        print("💡 Execute: make env ou python tools/setup_dev_environment.py")
        return False


def check_minihorn_import(env_name="minihorn"):
    """Check if Minihorn can be imported."""
    print("📦 Verificando importação do Minihorn...")

    cmd = f"conda run -n {env_name} python -c 'import minihorn; print(\"Minihorn importado com sucesso\")'"
    success, stdout, stderr = run_command_safe(cmd)

    if success:
        print("✅ Minihorn importa corretamente")
        return True
    else:
        print(f"❌ Erro ao importar Minihorn: {stderr}")
        print("💡 Execute: make install-package")
        return False


def check_cli_commands(env_name="minihorn"):
    """Check if CLI commands are available."""
    print("🔧 Verificando comandos CLI...")

    commands = [
        ("minihorn-run --help", "minihorn-run"),
        ("minihorn-viewer --help", "minihorn-viewer"),
    ]

    results = []
    for cmd, name in commands:
        full_cmd = f"conda run -n {env_name} {cmd}"
        success, stdout, stderr = run_command_safe(full_cmd)

        if success:
            print(f"✅ {name} disponível")
            results.append(True)
        else:
            print(f"❌ {name} não encontrado")
            results.append(False)

    return all(results)


def main():
    parser = argparse.ArgumentParser(description="Verificação completa do sistema")
    parser.add_argument("--env-name", default="minihorn", help="Nome do ambiente conda")
    parser.add_argument(
        "--basic", action="store_true", help="Verificação básica do sistema"
    )
    parser.add_argument(
        "--hardware", action="store_true", help="Incluir verificação de hardware"
    )

    args = parser.parse_args()

    print("🔍 Verificação do Sistema Minihorn")
    print("=" * 35)

    checks = []

    # Verificações básicas do sistema
    checks.append(("Python", check_python()))
    checks.append(("Conda", check_conda()))

    if not args.basic:
        # Verificações de software específico
        checks.append(("GNU Radio", check_gnuradio()))

        if args.hardware:
            checks.append(("UHD", check_uhd()))

        # Verificações do ambiente e pacote
        env_ok = check_conda_env(args.env_name)
        checks.append((f"Ambiente {args.env_name}", env_ok))

        if env_ok:
            checks.append(("Importação Minihorn", check_minihorn_import(args.env_name)))
            checks.append(("Comandos CLI", check_cli_commands(args.env_name)))

    # Resumo
    print("\n" + "=" * 35)
    print("📊 Resumo da Verificação:")

    passed = 0
    for name, result in checks:
        status = "✅ OK" if result else "❌ FALHA"
        print(f"  {name:20} {status}")
        if result:
            passed += 1

    print(f"\n📈 Resultado: {passed}/{len(checks)} verificações passaram")

    if passed == len(checks):
        print("🎉 Sistema pronto para uso!")
        sys.exit(0)
    else:
        print("⚠️ Alguns problemas encontrados")
        sys.exit(1)


if __name__ == "__main__":
    main()
