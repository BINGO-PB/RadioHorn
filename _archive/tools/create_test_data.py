#!/usr/bin/env python3
"""
Script para testar o viewer científico sem dados reais.
Cria dados simulados para demonstrar funcionalidades.
"""

from datetime import datetime, timedelta

import h5py
import numpy as np
import xarray as xr


def create_test_data():
    """Gerar dados de teste para o viewer."""

    # Configuração
    n_channels = 4096
    n_time_samples = 100

    # Frequências (banda L para HI)
    center_freq = 1420.4e6  # MHz (linha HI)
    bandwidth = 20e6  # MHz
    frequencies = np.linspace(
        center_freq - bandwidth / 2, center_freq + bandwidth / 2, n_channels
    )

    # Tempos
    start_time = datetime(2026, 3, 6, 10, 0, 0)
    times = [start_time + timedelta(seconds=i) for i in range(n_time_samples)]
    time_strings = [t.isoformat() for t in times]

    # Coordenadas do telescópio (simulado)
    # Movimento de drift scan
    alt_values = 45.0 + 5 * np.sin(np.linspace(0, 2 * np.pi, n_time_samples))
    az_values = 180.0 + 10 * np.cos(np.linspace(0, 4 * np.pi, n_time_samples))

    # Dados espectrais simulados
    # Ruído de base + linha HI simulada + RFI
    waterfall = np.zeros((n_time_samples, n_channels))

    for t in range(n_time_samples):
        # Ruído térmico
        noise = np.random.normal(0, 1, n_channels)

        # Linha HI simulada (gaussiana)
        hi_channel = len(frequencies) // 2  # Centro
        hi_width = 20  # canais
        hi_amplitude = 5 + 2 * np.sin(t * 0.1)  # Variação temporal

        hi_line = hi_amplitude * np.exp(
            -(((np.arange(n_channels) - hi_channel) / hi_width) ** 2)
        )

        # RFI simulado (esporádico)
        rfi = np.zeros(n_channels)
        if np.random.random() > 0.8:  # 20% chance de RFI
            rfi_channels = np.random.choice(n_channels, size=5)
            rfi[rfi_channels] = 10 + 5 * np.random.random()

        # Combinar tudo
        spectrum = 10 + noise + hi_line + rfi  # Offset de 10
        waterfall[t, :] = spectrum

    return {
        "waterfall": waterfall,
        "frequency": frequencies,
        "time": time_strings,
        "alt": alt_values,
        "az": az_values,
    }


def save_hdf5(data, filename="test_spectrometer.h5"):
    """Salvar dados em formato HDF5."""
    with h5py.File(filename, "w") as f:
        # Datasets principais
        f.create_dataset("waterfall", data=data["waterfall"])
        f.create_dataset("frequency", data=data["frequency"])

        # Coordenadas
        f.create_dataset("alt", data=data["alt"])
        f.create_dataset("az", data=data["az"])

        # Timestamps (como strings)
        dt = h5py.special_dtype(vlen=str)
        f.create_dataset("time", data=data["time"], dtype=dt)

        # Metadados
        f.attrs["center_frequency"] = 1420.4e6
        f.attrs["sample_rate"] = 20e6
        f.attrs["telescope"] = "BINGO Prototype"
        f.attrs["location"] = "Paraíba, Brazil"
        f.attrs["created"] = datetime.now().isoformat()

    print(f"✅ Dados de teste salvos em: {filename}")


def save_xarray(data, filename="test_spectrometer_xr.h5"):
    """Salvar usando xarray (alternativa mais científica)."""

    # Converter timestamps para numpy datetime
    times = [datetime.fromisoformat(t) for t in data["time"]]

    # Criar xarray Dataset
    ds = xr.Dataset(
        {
            "waterfall": (["time", "frequency"], data["waterfall"]),
            "alt": (["time"], data["alt"]),
            "az": (["time"], data["az"]),
        },
        coords={"time": times, "frequency": data["frequency"]},
    )

    # Adicionar metadados
    ds.attrs.update(
        {
            "title": "BINGO Minihorn Test Data",
            "telescope": "BINGO Prototype",
            "location": "Paraíba, Brazil",
            "center_frequency": 1420.4e6,
            "sample_rate": 20e6,
            "created": datetime.now().isoformat(),
        }
    )

    # Salvar
    ds.to_netcdf(filename, engine="h5netcdf")
    print(f"✅ Dataset xarray salvo em: {filename}")


if __name__ == "__main__":
    print("🛰️ Gerando dados de teste para Minihorn Scientific Viewer...")

    # Gerar dados
    data = create_test_data()

    # Salvar em formato HDF5 padrão
    save_hdf5(data, "spectrometer.h5")

    try:
        # Tentar salvar também em xarray se h5netcdf estiver disponível
        save_xarray(data, "spectrometer_xr.h5")
    except ImportError:
        print("⚠️  h5netcdf não disponível - apenas HDF5 básico criado")

    print("\n🎯 Agora você pode testar o viewer:")
    print("   minihorn-viewer")
    print("   minihorn-viewer --file spectrometer.h5")
    print("   minihorn-viewer --port 5007 --show")
