"""Dashboard de tempo real alimentado pelo hub."""

from __future__ import annotations

import numpy as np

from radioastro.application.live_data import LiveDataHub, SpectrumSnapshot
from radioastro.interfaces.viewer.config import save_settings
from radioastro.interfaces.viewer.dashboard import Dashboard


def test_dashboard_settings(tmp_path):
    path = tmp_path / "settings.toml"
    save_settings(
        {
            "instrument": {"frequency_mhz": 1420.4, "sample_rate_mhz": 2.4},
            "processing": {"fft_bins": 256},
        },
        path,
    )
    dashboard = Dashboard(settings_path=str(path))
    try:
        assert dashboard.n_channels == 256
        assert len(dashboard.freqs) == 256
        assert dashboard.n_steps == 150
    finally:
        dashboard.close()


def test_dashboard_buffers_published_spectra(settings_file):
    hub = LiveDataHub()
    dashboard = Dashboard(hub=hub, settings_path=str(settings_file))
    try:
        n_channels = dashboard.n_channels
        freqs = np.linspace(1419.0, 1421.0, n_channels)
        for level in range(3):
            hub.publish(
                SpectrumSnapshot(
                    frequencies_mhz=freqs,
                    power_db=np.full(n_channels, -60.0 + level, dtype=np.float32),
                )
            )

        assert len(dashboard.integration_buffer) == 3
        assert dashboard.waterfall_matrix[-1, 0] == -58.0
        assert np.isfinite(dashboard.waterfall_matrix[-1]).all()

        dashboard.window_slider.value = 5
        assert dashboard.integration_buffer.maxlen == 25

        dashboard._on_limpar()
        assert len(dashboard.integration_buffer) == 0
        assert np.isnan(dashboard.waterfall_matrix).all()
    finally:
        dashboard.close()


def test_dashboard_ignores_data_while_paused(settings_file):
    hub = LiveDataHub()
    dashboard = Dashboard(hub=hub, settings_path=str(settings_file))
    try:
        dashboard._on_toggle_stream()
        hub.publish(
            SpectrumSnapshot(
                frequencies_mhz=np.linspace(1419, 1421, dashboard.n_channels),
                power_db=np.full(dashboard.n_channels, -50.0),
            )
        )
        assert len(dashboard.integration_buffer) == 0
    finally:
        dashboard.close()
