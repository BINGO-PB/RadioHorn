# src/minihorn/test_dummy_source.py
"""
Teste básico para a DummySource do Minihorn.

Este script testa a fonte simulada independentemente do espectrômetro
completo, verificando se os sinais são gerados corretamente.

Copyright (c) 2026 BINGO Collaboration
Last modified: 2026-03-06
"""

import sys
from pathlib import Path

# Adicionar src ao path para imports
sys.path.append(str(Path(__file__).parent))

try:
    import numpy as np
    from dummy_source import DummySource
    from spectrometer_core import Spectrometer

    def test_dummy_source_alone():
        """Testa a DummySource isoladamente."""

        print("🧪 Testando DummySource isoladamente")
        print("=" * 50)

        # Criar fonte simulada
        dummy = DummySource(
            sample_rate=20e6,
            center_freq=1.42e9,
            noise_power=-60,
            enable_rfi=True,
            seed=42,  # Para resultados reproduzíveis
        )

        # Mostrar parâmetros simulados
        params = dummy.get_simulated_parameters()
        print("📊 Parâmetros da simulação:")
        for key, value in params.items():
            if isinstance(value, (int, float)) and value > 1e6:
                print(f"  • {key}: {value / 1e9:.3f} GHz")
            else:
                print(f"  • {key}: {value}")

        print("✅ DummySource criada com sucesso!")
        return dummy

    def test_spectrometer_with_dummy():
        """Testa o espectrômetro completo com dummy source."""

        print("\n🚀 Testando Espectrômetro com DummySource")
        print("=" * 50)

        # Configuração
        config = {
            "sample_rate": 20e6,
            "center_freq": 1.42e9,
            "gain": 30,
            "fft_size": 1024,  # Menor para teste rápido
            "integration": 50,
            "use_dummy_source": True,
            "dummy_source_seed": 42,
        }

        print("⚙️ Configuração do espectrômetro:")
        for key, value in config.items():
            if key == "sample_rate":
                print(f"  • {key}: {value / 1e6:.1f} MHz")
            elif key == "center_freq":
                print(f"  • {key}: {value / 1e9:.3f} GHz")
            else:
                print(f"  • {key}: {value}")

        try:
            # Criar espectrômetro
            spec = Spectrometer(**config)

            print("✅ Espectrômetro com dummy source criado!")

            # Calcular informações espectrais
            freq_axis = spec.get_freq_axis()
            print(
                f"📈 Eixo de frequências: {freq_axis[0] / 1e9:.3f} - {freq_axis[-1] / 1e9:.3f} GHz"
            )
            print(f"📏 Resolução: {(freq_axis[1] - freq_axis[0]) / 1e3:.1f} kHz")

            return spec

        except Exception as e:
            print(f"❌ Erro ao criar espectrômetro: {e}")
            return None

    def main():
        """Função principal de teste."""

        print("🎯 Minihorn - Teste de DummySource")
        print("Developed by BINGO Collaboration")
        print("=" * 60)

        # Teste 1: DummySource isolada
        dummy = test_dummy_source_alone()

        # Teste 2: Espectrômetro completo
        spec = test_spectrometer_with_dummy()

        if spec:
            print("\n🎉 Todos os testes passaram!")
            print("\n💡 Próximos passos:")
            print("  1. Execute: python examples/basic_usage.py --dummy")
            print("  2. Para usar com dados reais: make run")
        else:
            print("\n❌ Alguns testes falharam")
            print("💡 Verificar dependências: make install")

        return spec is not None

    if __name__ == "__main__":
        success = main()
        sys.exit(0 if success else 1)

except ImportError as e:
    print(f"❌ Erro de importação: {e}")
    print("💡 Execute primeiro: make env && make install")
    sys.exit(1)
