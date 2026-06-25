import os
import shutil
import pytest
from radioastro.interfaces.viewer.controlpanel import ControlPanel, load_toml_config, save_toml_config

def test_toml_serialize():
    test_file = "test_settings.toml"
    if os.path.exists(test_file):
        os.remove(test_file)
        
    data = {
        "operator": {
            "name": "TestOp",
            "antenna": "TestAnt"
        },
        "instrument": {
            "frequency_mhz": 1420.4,
            "sample_rate_mhz": 2.4,
            "gain_db": 35
        }
    }
    
    save_toml_config(data, test_file)
    assert os.path.exists(test_file)
    
    loaded = load_toml_config(test_file)
    assert loaded["operator"]["name"] == "TestOp"
    assert loaded["operator"]["antenna"] == "TestAnt"
    assert loaded["instrument"]["frequency_mhz"] == 1420.4
    assert loaded["instrument"]["sample_rate_mhz"] == 2.4
    assert loaded["instrument"]["gain_db"] == 35
    
    os.remove(test_file)


def test_controlpanel_initialization_and_save():
    # Salva settings.toml original se existir
    original_exists = os.path.exists("settings.toml")
    if original_exists:
        shutil.copyfile("settings.toml", "settings.toml.bak")
        os.remove("settings.toml")
        
    try:
        # Inicializa sem settings.toml (deve usar os fallbacks padrão)
        cp = ControlPanel()
        
        # Altera valores dos widgets
        cp.operator_input.value = "Arthur"
        cp.antenna_input.value = "RTLSDR-Mock"
        cp.freq_input.value = 1422.5
        cp.srate_select.value = 3.2
        cp.gain_slider.value = 45
        cp.fft_select.value = 2048
        cp.integ_input.value = 2.5
        cp.calib_select.value = "HOT"
        cp.output_input.value = "run_01"
        
        # Salva
        cp._salvar_config_callback(None)
        
        # Verifica se settings.toml foi gerado corretamente
        assert os.path.exists("settings.toml")
        loaded = load_toml_config("settings.toml")
        
        assert loaded["operator"]["name"] == "Arthur"
        assert loaded["operator"]["antenna"] == "RTLSDR-Mock"
        assert loaded["instrument"]["frequency_mhz"] == 1422.5
        assert loaded["instrument"]["sample_rate_mhz"] == 3.2
        assert loaded["instrument"]["gain_db"] == 45
        assert loaded["processing"]["fft_bins"] == 2048
        assert loaded["processing"]["integration_time_sec"] == 2.5
        assert loaded["processing"]["calibration_mode"] == "HOT"
        assert loaded["output"]["filename_prefix"] == "run_01"
        
    finally:
        # Restaura backup
        if os.path.exists("settings.toml"):
            os.remove("settings.toml")
        if original_exists:
            shutil.move("settings.toml.bak", "settings.toml")
