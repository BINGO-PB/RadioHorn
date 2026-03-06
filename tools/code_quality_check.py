#!/usr/bin/env python3
"""
Script para checagem de qualidade de código.
Parte da modularização do Makefile do Minihorn.

Usage:
    python tools/code_quality_check.py [OPTIONS]

Copyright (c) 2026 BINGO Collaboration
"""

import argparse
import subprocess
import sys


def run_command(cmd, description="", check=True, env_name="minihorn"):
    """Execute command with logging."""
    print(f"🔄 {description}")
    try:
        # Usar conda run se especificado ambiente
        if env_name:
            cmd = f"conda run -n {env_name} {cmd}"

        result = subprocess.run(
            cmd, shell=True, check=check, capture_output=True, text=True
        )
        if result.stdout:
            print(result.stdout)
        print(f"✅ {description} - OK")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Falha em: {description}")
        if e.stdout:
            print("STDOUT:", e.stdout)
        if e.stderr:
            print("STDERR:", e.stderr)
        return False


def check_formatting(env_name="minihorn"):
    """Check code formatting with black and isort."""
    print("🎨 Verificando formatação...")

    black_ok = run_command(
        "black --check src/minihorn tests/",
        "Black formatting check",
        check=False,
        env_name=env_name,
    )

    isort_ok = run_command(
        "isort --check-only src/minihorn tests/",
        "Import sorting check",
        check=False,
        env_name=env_name,
    )

    return black_ok and isort_ok


def run_linting(env_name="minihorn"):
    """Run linting with flake8 and mypy."""
    print("🔍 Executando linting...")

    flake8_ok = run_command(
        "flake8 src/minihorn tests/", "Flake8 linting", check=False, env_name=env_name
    )

    mypy_ok = run_command(
        "mypy src/minihorn --ignore-missing-imports",
        "MyPy type checking",
        check=False,
        env_name=env_name,
    )

    return flake8_ok and mypy_ok


def run_tests(env_name="minihorn"):
    """Run tests with pytest."""
    print("🧪 Executando testes...")

    return run_command(
        "python -m pytest tests/ -v --cov=src/minihorn",
        "Pytest execution",
        check=False,
        env_name=env_name,
    )


def fix_formatting(env_name="minihorn"):
    """Fix code formatting with black and isort."""
    print("🎨 Corrigindo formatação...")

    black_ok = run_command(
        "black src/minihorn tests/", "Black formatting", env_name=env_name
    )

    isort_ok = run_command(
        "isort src/minihorn tests/", "Import sorting", env_name=env_name
    )

    return black_ok and isort_ok


def check_imports():
    """Check if main modules can be imported."""
    print("📦 Verificando importações...")

    imports = [
        "import minihorn",
        "from minihorn.spectrometer import Spectrometer",
        "from minihorn.viewer import MinihornScientificViewer",
    ]

    all_ok = True
    for imp in imports:
        try:
            exec(imp)
            print(f"✅ {imp}")
        except ImportError as e:
            print(f"❌ {imp} - {e}")
            all_ok = False

    return all_ok


def main():
    parser = argparse.ArgumentParser(description="Checagem de qualidade de código")
    parser.add_argument("--env-name", default="minihorn", help="Nome do ambiente conda")
    parser.add_argument(
        "--fix", action="store_true", help="Corrigir problemas de formatação"
    )
    parser.add_argument(
        "--no-tests", action="store_true", help="Pular execução de testes"
    )
    parser.add_argument(
        "--format-only", action="store_true", help="Verificar apenas formatação"
    )
    parser.add_argument(
        "--lint-only", action="store_true", help="Executar apenas linting"
    )

    args = parser.parse_args()

    print("🏆 Verificação de qualidade de código")
    print("=" * 40)

    success_count = 0
    total_checks = 0

    if args.fix:
        print("🔧 Modo correção ativado")
        success_count += fix_formatting(args.env_name)
        total_checks += 1
    elif args.format_only:
        success_count += check_formatting(args.env_name)
        total_checks += 1
    elif args.lint_only:
        success_count += run_linting(args.env_name)
        total_checks += 1
    else:
        # Verificação completa
        success_count += check_formatting(args.env_name)
        success_count += run_linting(args.env_name)
        success_count += check_imports()
        total_checks += 3

        if not args.no_tests:
            success_count += run_tests(args.env_name)
            total_checks += 1

    print("\n" + "=" * 40)
    print(f"📊 Resultado: {success_count}/{total_checks} verificações OK")

    if success_count == total_checks:
        print("🎉 Qualidade de código: APROVADA")
        sys.exit(0)
    else:
        print("⚠️ Alguns problemas encontrados")
        sys.exit(1)


if __name__ == "__main__":
    main()
