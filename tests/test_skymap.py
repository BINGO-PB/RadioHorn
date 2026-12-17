"""Sky map: astrometria, apontamento e ciclo de atualização."""

from __future__ import annotations

from radioastro.interfaces.viewer.config import load_settings, save_settings
from radioastro.interfaces.viewer.skymap_viewer import SkyMapViewer


def test_settings_are_loaded(tmp_path):
    path = tmp_path / "settings.toml"
    save_settings({"instrument": {"frequency_mhz": 1420.4, "sample_rate_mhz": 2.4}}, path)
    settings = load_settings(path)
    assert settings["instrument"]["frequency_mhz"] == 1420.4
    assert settings["instrument"]["sample_rate_mhz"] == 2.4


def test_skymap_calculations(settings_file):
    viewer = SkyMapViewer(settings_path=str(settings_file))
    assert viewer.lat_input.value == -7.23
    assert viewer.lon_input.value == -35.88
    assert viewer.el_input.value == 550.0
    assert viewer.pointing_el.value == 90.0
    assert viewer.pointing_az.value == 0.0

    data = viewer._calculate_map_data()
    assert len(data) == 6
    _sun, _moon, sources, pointing, circle, track = data

    assert pointing is not None
    assert 0 <= pointing[0] <= 360
    assert -90 <= pointing[1] <= 90
    assert len(sources) > 0
    assert "Sag" in sources[0][2] or "Centro" in sources[0][2]
    assert len(circle[0]) == len(circle[1])
    assert len(track[0]) == len(track[1])

    viewer.pointing_el.value = 45.0
    viewer.pointing_az.value = 180.0
    pointing2 = viewer._calculate_map_data()[3]
    assert pointing2 != pointing


def test_live_update_toggle(settings_file):
    viewer = SkyMapViewer(settings_path=str(settings_file))
    viewer._on_toggle_update(None)
    assert viewer._periodic_cb is not None
    viewer._on_toggle_update(None)
    assert viewer._periodic_cb is None


class _CuboFalso:
    """Catálogo de teste: devolve um espectro gaussiano na velocidade pedida."""

    def __init__(self) -> None:
        self.chamadas: list[tuple[float, float]] = []

    @property
    def resolucao_deg(self) -> float:
        return 0.1

    def espectro(self, *, l_deg, b_deg, feixe):
        import numpy as np

        self.chamadas.append((l_deg, b_deg))
        velocidades = np.linspace(-100.0, 100.0, 41)
        return velocidades, 20.0 * np.exp(-0.5 * (velocidades / 15.0) ** 2)


def test_slider_de_tempo_move_o_apontamento_e_recalcula(settings_file):
    """17 passos de 15 min (4 h); o espectro é calculado uma vez por passo."""
    from datetime import timedelta

    viewer = SkyMapViewer(settings_path=str(settings_file))
    cubo = _CuboFalso()
    viewer._cubo_hi = cubo

    assert len(viewer.time_slider.options) == 17  # 4 h / 15 min + 1
    inicio = viewer._horario_do_passo(0)
    assert viewer._horario_do_passo(1) - inicio == timedelta(minutes=15)

    viewer.time_slider.value = 4
    assert viewer._passo_atual == 4
    assert cubo.chamadas, "o slider precisa disparar a simulação"
    primeiro = viewer._espectros[4]

    # voltar ao mesmo passo reaproveita o cache (nada novo é calculado)
    chamadas = len(cubo.chamadas)
    viewer.time_slider.value = 0
    viewer.time_slider.value = 4
    assert len(cubo.chamadas) == chamadas + 1  # só o passo 0 foi calculado
    assert viewer._espectros[4] is primeiro
    assert len(viewer._espectros) == 2


def test_espectro_do_passo_usa_o_feixe_da_antena(settings_file):
    """O FWHM do widget de abertura entra na simulação."""
    from radioastro.domain.simulation import FeixeGaussiano

    viewer = SkyMapViewer(settings_path=str(settings_file))
    viewer._cubo_hi = _CuboFalso()
    viewer.beam_width_input.value = 6.0
    viewer.time_slider.value = 2

    espectro = viewer._espectros[2]
    assert espectro.feixe.fwhm_deg == 6.0
    assert espectro.feixe.sigma_deg == FeixeGaussiano(fwhm_deg=6.0).sigma_deg
    assert espectro.pico_k > 0
