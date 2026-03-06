# examples/dummy_source_example.py
"""
Exemplo de uso do Minihorn com DummySource para testes.

Este exemplo demonstra como usar o espectrômetro com fonte simulada,
ideal para desenvolvimento e testes sem necessidade de hardware USRP.

Copyright (c) 2026 BINGO Collaboration
"""

import signal
import sys
import time
from pathlib import Path

# Adicionar src ao path para imports
sys.path.append(str(Path(__file__).parent.parent / "src"))

try:
    import numpy as np

    from minihorn import DummySource, Spectrometer
    from minihorn.hdf5_writer import HDF5Writer

    def signal_handler(signum, frame):
        """Handler para Ctrl+C graceful."""
        print("\n🛑 Recebido sinal de interrupção. Parando...")
        global running
        running = False

    def run_dummy_spectrometer_demo():
        """Executa demo completo com DummySource."""

        print("🧪 Minihorn - Demo com DummySource")
        print("=" * 50)

        # Configuração do espectrômetro
        config = {
            "sample_rate": 20e6,  # 20 MHz
            "center_freq": 1.42e9,  # Linha do hidrogênio
            "gain": 30,  # Não usado com dummy source
            "fft_size": 2048,  # Resolução menor para teste rápido
            "integration": 100,  # Integração menor para resposta rápida
            "use_dummy_source": True,  # 🧪 Usar fonte simulada
            "dummy_source_seed": 42,  # Semente para reprodutibilidade
        }

        print("⚙️ Configuração:")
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

            # Informações espectrais
            freq_axis = spec.get_freq_axis()
            source_info = spec.get_source_info()

            print("\\n📊 Informações espectrais:")
            print(
                f"  • Frequências: {freq_axis[0] / 1e9:.3f} - {freq_axis[-1] / 1e9:.3f} GHz"
            )
            print(f"  • Resolução: {(freq_axis[1] - freq_axis[0]) / 1e3:.1f} kHz")
            print(f"  • Canais: {len(freq_axis)}")

            print("\\n🔍 Fonte de dados:")
            print(f"  • Tipo: {source_info['type']}")
            print(f"  • Simulada: {'✅' if source_info['simulated'] else '❌'}")

            if source_info["simulated"]:
                params = source_info["parameters"]
                print(f"  • Linha H I: {params['h1_line_freq'] / 1e9:.3f} GHz")

            # Configurar captura de sinais
            global running
            running = True
            signal.signal(signal.SIGINT, signal_handler)

            print("\\n🚀 Iniciando espectrômetro...")
            print("⚠️  Pressione Ctrl+C para parar")

            # Iniciar flowgraph
            spec.start()

            # Processar dados por alguns segundos
            start_time = time.time()
            spectra_count = 0

            print("\\n📈 Coletando espectros...")

            while running and (time.time() - start_time) < 30:  # 30 segundos max
                try:
                    # Tentar obter dados da queue (timeout de 1 segundo)
                    import queue

                    timestamp, spectrum = spec.queue.get(timeout=1.0)
                    spectra_count += 1

                    if spectra_count == 1:
                        print("✅ Primeiro espectro recebido!")
                        print(f"  • Timestamp: {timestamp:.3f} s")
                        print(f"  • Forma do espectro: {spectrum.shape}")
                        print(f"  • Valor min/max: {spectrum.min()}/{spectrum.max()}")

                    # A cada 10 espectros, mostrar progresso
                    if spectra_count % 10 == 0:
                        elapsed = time.time() - start_time
                        rate = spectra_count / elapsed
                        print(
                            f"📊 {spectra_count} espectros coletados ({rate:.1f} esp/s)"
                        )

                        # Mostrar algumas estatísticas do último espectro
                        mean_power = np.mean(spectrum)
                        peak_idx = np.argmax(spectrum)
                        peak_freq = freq_axis[peak_idx]

                        print(f"  • Potência média: {mean_power:.1f}")
                        print(f"  • Pico em: {peak_freq / 1e9:.3f} GHz")

                except queue.Empty:
                    print("⏱️  Aguardando dados...")
                    continue

            print("\\n✅ Demo concluída!")
            print("📊 Estatísticas finais:")
            print(f"  • Espectros coletados: {spectra_count}")
            print(f"  • Tempo total: {time.time() - start_time:.1f} s")
            print(
                f"  • Taxa média: {spectra_count / (time.time() - start_time):.1f} esp/s"
            )

        except Exception as e:
            print(f"❌ Erro durante execução: {e}")
            import traceback

            traceback.print_exc()

        finally:
            # Parar espectrômetro
            try:
                spec.stop()
                spec.wait()
                print("🏁 Espectrômetro parado com segurança")
            except:
                pass

        return spectra_count > 0

    def main():
        """Função principal."""

        print("🎯 Minihorn DummySource Demo")
        print("BINGO Collaboration - 2026")
        print("=" * 50)

        success = run_dummy_spectrometer_demo()

        if success:
            print("\\n🎉 Demo executado com sucesso!")
            print("\\n💡 Próximos passos:")
            print("  1. Experimente diferentes configurações")
            print("  2. Analise os dados gerados")
            print("  3. Com hardware: use use_dummy_source=False")
        else:
            print("\\n❌ Demo com problemas")
            print("💡 Verificar: make env && make install")

        return success

    if __name__ == "__main__":
        success = main()
        sys.exit(0 if success else 1)

except ImportError as e:
    print(f"❌ Erro de importação: {e}")
    print("💡 Execute: make env && make install")
    sys.exit(1)
