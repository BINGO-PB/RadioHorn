#!/usr/bin/env python3
"""
Gerador de dados de teste para o Minihorn Viewer.

Cria um arquivo HDF5 com dados espectrais simulados realistas
para testar o visualizador sem necessidade do espectrômetro.
"""

from datetime import datetime, timedelta

import h5py
import numpy as np
import xarray as xr


def create_test_hdf5(filename="test_data.h5", n_time=1000, n_freq=4096):
    """
    Cria arquivo HDF5 com dados espectrais simulados.

    Args:
        filename: Nome do arquivo de saída
        n_time: Número de pontos no tempo
        n_freq: Número de canais de frequência
    """

    print(f"🎯 Criando dados de teste: {filename}")
    print(f"   • Tempo: {n_time} amostras")
    print(f"   • Frequência: {n_freq} canais")

    # Frequências (1.4 - 1.5 GHz, típico para H I)
    freq_array = np.linspace(1400e6, 1500e6, n_freq)

    # Base de ruído
    waterfall = np.random.randn(n_time, n_freq) * 50 + 1000

    # 1. Linha H I forte no centro (1420.405751 MHz)
    hi_freq = 1420.405751e6
    hi_idx = np.argmin(np.abs(freq_array - hi_freq))
    waterfall[:, hi_idx - 5 : hi_idx + 5] += 5000  # Linha larga

    # 2. Linhas secundárias
    waterfall[:, 1024:1030] += 3000  # Linha em ~1/4
    waterfall[:, 3072:3078] += 2000  # Linha em ~3/4

    # 3. RFI (interferência) - pulsos periódicos
    for t in range(0, n_time, 50):
        waterfall[t : t + 5, 2500:2510] += 8000  # RFI forte

    # 4. Variação temporal (simulando rastreamento)
    time_mod = np.sin(np.linspace(0, 8 * np.pi, n_time))[:, None]
    waterfall += time_mod * 300

    # 5. Tendência de baseline
    baseline = np.linspace(0, 200, n_freq)[None, :]
    waterfall += baseline

    # 6. Adicionar algum ruído correlacionado
    for i in range(10):
        start = np.random.randint(0, n_freq - 100)
        strength = np.random.uniform(100, 500)
        waterfall[:, start : start + 100] += strength * np.random.randn(n_time, 100)

    # Criar timestamps
    start_time = datetime(2026, 3, 6, 12, 0, 0)
    timestamps = [start_time + timedelta(seconds=i) for i in range(n_time)]
    time_array = np.array([t.isoformat() for t in timestamps], dtype="S")

    # Coordenadas de telescópio (simulando rastreamento)
    alt_array = 45 + 20 * np.sin(np.linspace(0, 2 * np.pi, n_time))
    az_array = 180 + 30 * np.cos(np.linspace(0, 2 * np.pi, n_time))

    print("💾 Salvando dados...")

    # Salvar como HDF5
    with h5py.File(filename, "w") as f:
        f.create_dataset(
            "waterfall", data=waterfall.astype("float32"), compression="gzip"
        )
        f.create_dataset("frequency", data=freq_array.astype("float64"))
        f.create_dataset("time", data=time_array)
        f.create_dataset("alt", data=alt_array.astype("float32"))
        f.create_dataset("az", data=az_array.astype("float32"))

        # Adicionar atributos
        f.attrs["telescope"] = "Minihorn Test"
        f.attrs["observer"] = "BINGO Collaboration"
        f.attrs["creation_date"] = datetime.now().isoformat()
        f.attrs["sample_rate"] = 20e6
        f.attrs["center_freq"] = 1.45e9

    print(f"✅ Dados salvos em {filename}")
    print(f"   • Tamanho: {waterfall.nbytes / 1e6:.1f} MB")
    print(f"   • Formato: {waterfall.shape} (tempo × frequência)")

    # Também criar versão xarray/netCDF para compatibilidade
    create_xarray_version(
        filename, waterfall, freq_array, time_array, alt_array, az_array
    )

    return filename


def create_xarray_version(
    h5_filename, waterfall, freq_array, time_array, alt_array, az_array
):
    """Cria versão xarray/netCDF dos dados."""
    nc_filename = h5_filename.replace(".h5", ".nc")

    print(f"📊 Criando versão xarray: {nc_filename}")

    # Converter timestamps
    import pandas as pd

    times = pd.to_datetime(
        [t.decode() if isinstance(t, bytes) else t for t in time_array]
    )

    # Criar dataset xarray
    ds = xr.Dataset(
        {
            "waterfall": (["time", "frequency"], waterfall),
            "alt": (["time"], alt_array),
            "az": (["time"], az_array),
        },
        coords={
            "time": times,
            "frequency": freq_array,
        },
    )

    # Adicionar atributos
    ds.attrs["telescope"] = "Minihorn Test"
    ds.attrs["description"] = "Dados espectrais simulados para testes"
    ds.attrs["units"] = "counts"

    # Salvar
    ds.to_netcdf(nc_filename, engine="h5netcdf")
    print(f"✅ Versão xarray salva: {nc_filename}")

    return nc_filename


def verify_data(filename):
    """Verifica se os dados foram criados corretamente."""
    print(f"🔍 Verificando {filename}...")

    try:
        with h5py.File(filename, "r") as f:
            print("   ✅ Arquivo aberto com sucesso")
            print("   📊 Conjuntos de dados:")

            for key in f.keys():
                data = f[key]
                print(f"     • {key}: {data.shape} {data.dtype}")

            # Verificar atributos
            if f.attrs:
                print("   📝 Atributos:")
                for key, value in f.attrs.items():
                    print(f"     • {key}: {value}")

            # Estatísticas básicas
            if "waterfall" in f:
                wf = f["waterfall"][:]
                print("   📈 Estatísticas do waterfall:")
                print(f"     • Min: {wf.min():.1f}")
                print(f"     • Max: {wf.max():.1f}")
                print(f"     • Média: {wf.mean():.1f}")
                print(f"     • Std: {wf.std():.1f}")

                # Verificar linhas espectrais
                if "frequency" in f:
                    freq = f["frequency"][:]
                    hi_freq = 1420.405751e6
                    hi_idx = np.argmin(np.abs(freq - hi_freq))
                    print(
                        f"   🌟 Linha H I em {hi_freq / 1e6:.3f} MHz (canal {hi_idx})"
                    )
                    print(f"     • Intensidade média: {wf[:, hi_idx].mean():.1f}")

    except Exception as e:
        print(f"❌ Erro ao verificar arquivo: {e}")


if __name__ == "__main__":
    print("🔬 Gerador de Dados de Teste - Minihorn")
    print("=" * 50)

    # Criar dados
    data_file = create_test_hdf5("test_spectrometer.h5", n_time=500, n_freq=4096)

    # Verificar
    verify_data(data_file)

    print("\n🎉 Dados de teste criados com sucesso!")
    print("\n💡 Para usar com o viewer:")
    print(f"   1. O arquivo {data_file} já está no formato correto")
    print("   2. Execute: make run-viewer")
    print("   3. Ou: minihorn-viewer --file spectrometer.h5")
    print("\n📊 O arquivo contém:")
    print("   • Waterfall: 500 × 4096 (tempo × frequência)")
    print("   • Linha H I em 1420.405751 MHz")
    print("   • Linhas secundárias e RFI simulada")
    print("   • Coordenadas de telescópio variáveis")
