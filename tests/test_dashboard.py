import os
import shutil
import numpy as np
import pytest
from radioastro.interfaces.viewer.dashboard import Dashboard, load_toml_config


def test_dashboard_load_toml_settings():
    test_toml = "test_settings_dashboard.toml"
    if os.path.exists(test_toml):
        os.remove(test_toml)
        
    with open(test_toml, "w", encoding="utf-8") as f:
        f.write("[instrument]\n")
        f.write("frequency_mhz = 1420.4\n")
        f.write("sample_rate_mhz = 2.4\n")
        f.write("[processing]\n")
        f.write("fft_bins = 256\n")
        
    settings = load_toml_config(test_toml)
    assert settings["instrument"]["frequency_mhz"] == 1420.4
    assert settings["instrument"]["sample_rate_mhz"] == 2.4
    assert settings["processing"]["fft_bins"] == 256
    
    os.remove(test_toml)


def test_dashboard_initialization_and_buffering():
    # Salva settings.toml original se existir
    original_exists = os.path.exists("settings.toml")
    if original_exists:
        shutil.copyfile("settings.toml", "settings.toml.bak")
        os.remove("settings.toml")
        
    try:
        # Inicializa sem settings.toml (deve carregar fallbacks de frequência)
        db = Dashboard()
        
        # Canais e tamanho do waterfall
        assert db.n_channels == 1024
        assert db.n_steps == 150
        assert len(db.freqs) == 1024
        assert len(db.time_stamps) == 150
        
        # Testa a geração de dados mock única
        db._update_data()
        
        # O buffer de integração deve conter 1 amostra
        assert len(db.integration_buffer) == 1
        assert db.integration_buffer[0].shape == (1024,)
        
        # Simula preencher o buffer
        for _ in range(10):
            db._update_data()
            
        assert len(db.integration_buffer) == 11
        
        # Testa alteração da janela de integração
        # Novo valor de 5s com passos de 200ms = maxlen 25
        db.window_slider.value = 5
        assert db.integration_buffer.maxlen == 25
        
        # Testa limpeza de dados
        db._on_limpar(None)
        assert len(db.integration_buffer) == 0
        assert np.all(db.waterfall_matrix == -60.0)
        
    finally:
        # Restaura settings.toml original se existia
        if os.path.exists("settings.toml"):
            os.remove("settings.toml")
        if original_exists:
            shutil.move("settings.toml.bak", "settings.toml")
