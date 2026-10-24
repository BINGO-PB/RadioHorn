"""Configuração e painel de controle (sem abrir hardware)."""

from __future__ import annotations

from radioastro.interfaces.viewer.config import load_settings, save_settings
from radioastro.interfaces.viewer.controlpanel import ControlPanel


def test_settings_roundtrip(tmp_path):
    path = tmp_path / "settings.toml"
    save_settings(
        {
            "operator": {"name": "TestOp", "antenna": "TestAnt"},
            "instrument": {
                "frequency_mhz": 1420.4,
                "sample_rate_mhz": 2.4,
                "gain_db": 35,
            },
            "rfstream": {"target": "fake://"},
        },
        path,
    )
    loaded = load_settings(path)
    assert loaded["operator"]["name"] == "TestOp"
    assert loaded["instrument"]["frequency_mhz"] == 1420.4
    assert loaded["rfstream"]["target"] == "fake://"
    # defaults preenchem as seções ausentes
    assert loaded["processing"]["fft_bins"] == 4096


def test_control_panel_widgets_and_save(settings_file):
    panel = ControlPanel(settings_path=settings_file)
    try:
        panel.operator_input.value = "Arthur"
        panel.antenna_input.value = "RTLSDR-Mock"
        panel.target_input.value = "fake://"
        panel.freq_input.value = 1422.5
        panel.srate_select.value = 3.2
        panel.gain_slider.value = 45
        panel.fft_select.value = 2048
        panel.integ_input.value = 2.5
        panel.calib_select.value = "HOT"
        panel.output_input.value = "run_01"

        panel._on_salvar()

        loaded = load_settings(settings_file)
        assert loaded["operator"]["name"] == "Arthur"
        assert loaded["operator"]["antenna"] == "RTLSDR-Mock"
        assert loaded["instrument"]["frequency_mhz"] == 1422.5
        assert loaded["instrument"]["sample_rate_mhz"] == 3.2
        assert loaded["instrument"]["gain_db"] == 45
        assert loaded["processing"]["fft_bins"] == 2048
        assert loaded["processing"]["integration_time_sec"] == 2.5
        assert loaded["processing"]["calibration_mode"] == "HOT"
        assert loaded["output"]["filename_prefix"] == "run_01"
        assert loaded["rfstream"]["target"] == "fake://"
    finally:
        panel.close()


def test_control_panel_starts_disconnected(settings_file):
    panel = ControlPanel(settings_path=settings_file)
    try:
        assert panel.controller is None
        assert panel.btn_iniciar.disabled is True
        assert panel.btn_parar.disabled is True
    finally:
        panel.close()
