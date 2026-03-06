# examples/basic_usage.py
"""
Exemplo básico de uso do Minihorn Spectrometer.

Este exemplo demonstra como usar o espectrômetro de forma simples,
configurando os parâmetros principais e iniciando a aquisição.

Copyright (c) 2026 BINGO Collaboration
"""

import sys
from pathlib import Path

# Adicionar src ao path para imports
sys.path.append(str(Path(__file__).parent.parent / "src"))

try:
    import numpy as np

    from minihorn import DummySource, Spectrometer
    from minihorn.hdf5_writer import HDF5Writer

    def main(use_dummy=False):
        """Exemplo básico de uso do espectrômetro."""

        print("🛰️ Minihorn Spectrometer - Exemplo Básico")
        print("=" * 50)

        # Configuração do espectrômetro
        config = {
            "sample_rate": 20e6,  # 20 MHz
            "center_freq": 1.42e9,  # Linha do hidrogênio neutro
            "gain": 30,  # Ganho RF em dB
            "fft_size": 4096,  # Resolução espectral
            "integration": 200,  # Número de integrações
            "use_dummy_source": use_dummy,  # 🧪 Usar fonte simulada
        }

        if use_dummy:
            config["dummy_source_seed"] = 42  # Para reprodutibilidade

        print("📡 Configuração:")
        print(f"  • Sample Rate: {config['sample_rate'] / 1e6:.1f} MHz")
        print(f"  • Center Freq: {config['center_freq'] / 1e9:.2f} GHz")
        print(f"  • Gain: {config['gain']} dB")
        print(f"  • FFT Size: {config['fft_size']}")
        print(f"  • Integration: {config['integration']}")

        # Criar espectrômetro (sem executar ainda)
        spec = Spectrometer(**config)

        # Calcular eixo de frequências
        freq_axis = spec.get_freq_axis()

        print("\\n📊 Informações Espectrais:")
        print(
            f"  • Frequências: {freq_axis[0] / 1e9:.3f} - {freq_axis[-1] / 1e9:.3f} GHz"
        )
        print(f"  • Resolução: {(freq_axis[1] - freq_axis[0]) / 1e3:.2f} kHz")
        print(f"  • Canais: {len(freq_axis)}")

        print("\\n✅ Espectrômetro configurado com sucesso!")
        print("\\n💡 Para executar:")
        print("  1. Conectar dispositivo USRP")
        print("  2. Executar: make run")
        print("  3. Ou usar: python examples/basic_usage.py --run")

        return spec

    if __name__ == "__main__":
        import argparse

        parser = argparse.ArgumentParser(description="Exemplo Minihorn")
        parser.add_argument(
            "--run", action="store_true", help="Executar espectrômetro (requer USRP)"
        )

        args = parser.parse_args()

        spec = main()

        if args.run:
            print("\\n🚀 Iniciando espectrômetro...")
            print("⚠️  Certifique-se de que um dispositivo USRP está conectado!")

            try:
                spec.start()
                print("✅ Espectrômetro iniciado. Pressione Ctrl+C para parar.")
                spec.wait()
            except KeyboardInterrupt:
                print("\\n🛑 Parando espectrômetro...")
                spec.stop()
                spec.wait()
                print("✅ Espectrômetro parado.")
            except Exception as e:
                print(f"❌ Erro: {e}")
                print(
                    "💡 Verifique se o USRP está conectado e se os drivers estão instalados."
                )

except ImportError as e:
    print(f"❌ Erro de importação: {e}")
    print("💡 Execute primeiro: make env && make install")
