"""
tests/test_hdf5_writer.py

Testes para o módulo HDF5Writer do Minihorn Spectrometer.
Copyright (c) 2026 BINGO Collaboration
"""

import sys
import tempfile
from pathlib import Path

import h5py
import numpy as np
import pytest

# Add src to path for imports
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

try:
    from minihorn.spectrometer.hdf5_writer import HDF5Writer
except ImportError:
    pytest.skip("Módulo minihorn não disponível", allow_module_level=True)


class TestHDF5Writer:
    """Testes para a classe HDF5Writer."""

    def test_hdf5_writer_init(self):
        """Testa inicialização do HDF5Writer."""
        with tempfile.TemporaryDirectory() as tmpdir:
            freq_axis = np.linspace(1.42e9 - 5e6, 1.42e9 + 5e6, 1024)

            writer = HDF5Writer(
                telescope="TestScope",
                lat=-7.0,
                lon=-36.0,
                freq_axis=freq_axis,
                output_dir=tmpdir,
            )

            assert writer.telescope == "TestScope"
            assert writer.nchan == 1024
            assert Path(writer.filename).exists()

            writer.close()

    def test_hdf5_write_spectrum(self):
        """Testa escrita de espectro."""
        with tempfile.TemporaryDirectory() as tmpdir:
            freq_axis = np.linspace(1.42e9, 1.42e9 + 10e6, 512)
            spectrum = np.random.exponential(1.0, 512).astype(np.uint16)

            with HDF5Writer(
                telescope="TestScope",
                lat=0.0,
                lon=0.0,
                freq_axis=freq_axis,
                output_dir=tmpdir,
            ) as writer:
                # Escrever alguns espectros
                for i in range(5):
                    writer.write_spectrum(spectrum + i)

                assert writer.get_num_spectra() == 5

    def test_hdf5_file_structure(self):
        """Testa estrutura do arquivo HDF5."""
        with tempfile.TemporaryDirectory() as tmpdir:
            freq_axis = np.linspace(1.42e9, 1.42e9 + 1e6, 256)

            with HDF5Writer(
                telescope="TestScope",
                lat=-7.0,
                lon=-36.0,
                freq_axis=freq_axis,
                output_dir=tmpdir,
            ) as writer:
                spectrum = np.random.exponential(1.0, 256).astype(np.uint16)
                writer.write_spectrum(spectrum)

                filename = writer.filename

            # Verificar estrutura do arquivo após fechamento
            with h5py.File(filename, "r") as f:
                assert "waterfall" in f
                assert "time" in f
                assert "frequency" in f

                # Verificar metadados
                assert f.attrs["telescope"] == "TestScope"
                assert f.attrs["latitude"] == -7.0
                assert f.attrs["longitude"] == -36.0

    def test_hdf5_context_manager(self):
        """Testa uso como context manager."""
        with tempfile.TemporaryDirectory() as tmpdir:
            freq_axis = np.linspace(1.42e9, 1.42e9 + 1e6, 128)

            filename = None
            with HDF5Writer(
                telescope="TestScope",
                lat=0.0,
                lon=0.0,
                freq_axis=freq_axis,
                output_dir=tmpdir,
            ) as writer:
                spectrum = np.ones(128, dtype=np.uint16) * 100
                writer.write_spectrum(spectrum)
                filename = writer.filename

            # Arquivo deve existir e estar fechado corretamente
            assert Path(filename).exists()

            # Deve ser possível abrir e ler
            with h5py.File(filename, "r") as f:
                assert f["waterfall"].shape == (1, 128)
                assert np.all(f["waterfall"][0] == 100)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
