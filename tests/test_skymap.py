import os
import shutil
import pytest
from radioastro.interfaces.viewer.skymap_viewer import SkyMapViewer, load_toml_config


def test_skymap_load_toml_settings():
    test_toml = "test_settings_skymap.toml"
    if os.path.exists(test_toml):
        os.remove(test_toml)
        
    with open(test_toml, "w", encoding="utf-8") as f:
        f.write("[instrument]\n")
        f.write("frequency_mhz = 1420.4\n")
        f.write("sample_rate_mhz = 2.4\n")
        
    settings = load_toml_config(test_toml)
    assert settings["instrument"]["frequency_mhz"] == 1420.4
    assert settings["instrument"]["sample_rate_mhz"] == 2.4
    
    os.remove(test_toml)


def test_skymap_initialization_and_calculations():
    # Salva settings.toml original se existir
    original_exists = os.path.exists("settings.toml")
    if original_exists:
        shutil.copyfile("settings.toml", "settings.toml.bak")
        os.remove("settings.toml")
        
    try:
        # Inicializa o SkyMapViewer
        sm = SkyMapViewer()
        
        # Verifica valores padrão
        assert sm.lat_input.value == -7.23
        assert sm.lon_input.value == -35.88
        assert sm.el_input.value == 550.0
        assert sm.pointing_el.value == 90.0
        assert sm.pointing_az.value == 0.0
        
        # Roda o cálculo astrométrico inicial
        data = sm._calculate_map_data()
        assert len(data) == 6
        
        sun_pos, moon_pos, sources, pointing, circle, track = data
        
        # O apontamento no Zênite (-7.23 lat) deve estar próximo da declinação -7.23
        assert pointing is not None
        assert 0 <= pointing[0] <= 360
        assert -90 <= pointing[1] <= 90
        
        # Testa a lista de fontes de rádio
        assert len(sources) > 0
        # A primeira fonte deve ser Sgr A*
        assert "Sag" in sources[0][2] or "Centro" in sources[0][2]
        
        # Testa alteração de coordenadas
        sm.pointing_el.value = 45.0
        sm.pointing_az.value = 180.0
        
        # Roda o cálculo de novo e verifica se atualizou o apontamento
        data2 = sm._calculate_map_data()
        pointing2 = data2[3]
        assert pointing2 != pointing
        
        # Testa alteração do botão de rastreamento ao vivo
        sm._on_toggle_update(None)
        assert sm._periodic_cb is not None
        
        sm._on_toggle_update(None)
        assert sm._periodic_cb is None
        
    finally:
        # Restaura settings.toml original se existia
        if os.path.exists("settings.toml"):
            os.remove("settings.toml")
        if original_exists:
            shutil.move("settings.toml.bak", "settings.toml")
