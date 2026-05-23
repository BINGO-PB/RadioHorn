# /home/lbaros/BAROSI/PYTHONIA/BINGO-PB/Minihorn/examples/test_viewer.py
"""
Teste do Visualizador Espectral Minihorn
BINGO Collaboration - 2026

Gera dados simulados e testa o visualizador espectral.
"""

import sys
import tempfile
from datetime import datetime
from pathlib import Path

import h5py
import numpy as np

sys.path.insert(0, str(Path(__file__).parent / ".." / "src"))

import tkinter as tk

from minihorn.viewer.viewer import SpectralViewer


def generate_test_hdf5_file():
    """Gerar arquivo HDF5 de teste com dados espectrais simulados."""

    # Parâmetros da simulação
    center_freq = 1.42e9  # Hz (linha H I)
    sample_rate = 20e6  # 20 MHz
    n_channels = 4096
    n_spectra = 50

    # Gerar eixo de frequências
    frequencies = np.linspace(
        center_freq - sample_rate / 2, center_freq + sample_rate / 2, n_channels
    )

    # Criar arquivo temporário
    temp_file = tempfile.NamedTemporaryFile(suffix=".h5", delete=False)
    temp_file.close()

    with h5py.File(temp_file.name, "w") as f:
        # Gerar dados espectrais simulados
        spectra = []

        for i in range(n_spectra):
            # Ruído base
            noise = np.random.exponential(1.0, n_channels)

            # Sinal da linha H I (gaussiana)
            hi_line = 5 * np.exp(-(((frequencies - center_freq) / (100e3)) ** 2))

            # Variação temporal do sinal
            time_factor = 1 + 0.3 * np.sin(2 * np.pi * i / 20)

            # Espectro completo
            spectrum = noise + hi_line * time_factor
            spectra.append(spectrum)

        spectra = np.array(spectra)

        # Salvar no HDF5
        f.create_dataset("spectrum", data=spectra)
        f.create_dataset("frequencies", data=frequencies)

        # Metadados
        f.attrs["telescope_name"] = "Minihorn Test"
        f.attrs["observer_name"] = "Test Observer"
        f.attrs["project_name"] = "Viewer Test"
        f.attrs["center_frequency"] = center_freq
        f.attrs["sample_rate"] = sample_rate
        f.attrs["fft_size"] = n_channels
        f.attrs["integration_time"] = 1.0
        f.attrs["creation_time"] = datetime.now().isoformat()

        # Dados de calibração simulados
        calibration_group = f.create_group("calibration")
        calibration_group.create_dataset("gain", data=np.ones(n_channels))
        calibration_group.create_dataset(
            "noise_temperature", data=50 * np.ones(n_channels)
        )

        # Informações de localização
        location_group = f.create_group("location")
        location_group.attrs["latitude"] = -7.2345
        location_group.attrs["longitude"] = -39.1234
        location_group.attrs["altitude"] = 450.0
        location_group.attrs["site_name"] = "Test Site"

    return temp_file.name


def test_viewer():
    """Testar o visualizador com dados simulados."""
    print("🔬 Gerando dados de teste...")

    # Gerar arquivo de teste
    test_file = generate_test_hdf5_file()

    print(f"📁 Arquivo de teste criado: {test_file}")
    print("📊 Iniciando visualizador...")

    try:
        # Criar aplicação Tkinter
        root = tk.Tk()

        # Criar visualizador
        viewer = SpectralViewer(root)

        # Carregar arquivo de teste automaticamente
        viewer.current_file = test_file
        viewer.hdf5_file = h5py.File(test_file, "r")
        viewer._load_file_info()
        viewer._load_spectrum_data()
        viewer.status_var.set(
            f"Arquivo de teste carregado: {os.path.basename(test_file)}"
        )

        print("✅ Visualizador iniciado com dados de teste")
        print("📈 Interface gráfica carregada")
        print("\n🎯 Funcionalidades para testar:")
        print("   - Aba 'Espectro Atual': Visualização do espectro")
        print("   - Aba 'Cascata Temporal': Evolução temporal")
        print("   - Aba 'Estatísticas': Análise estatística")
        print("   - Botão 'Salvar Gráfico': Exportar imagens")
        print("\n💡 Feche a janela para finalizar o teste")

        # Executar interface gráfica
        root.mainloop()

    except Exception as e:
        print(f"❌ Erro no teste: {e}")
        return False

    finally:
        # Limpar arquivo temporário
        try:
            os.unlink(test_file)
            print("🧹 Arquivo temporário removido")
        except:
            pass

    print("✅ Teste do visualizador concluído")
    return True


if __name__ == "__main__":
    success = test_viewer()
    exit(0 if success else 1)
