"""
Módulo: src/minihorn/domain/common/science_validator.py

Descrição:
    Validador de correção física na simulação de radioastronomia.
    Implementa checagens de unidades, normalização e limites físicos.
    
Padrão DDD:
    Esta classe reside no domínio (Value Object) e implementa regras de negócio
    relacionadas a validação física. Não contém imports de infraestrutura,
    mantendo o domínio desacoplado de tecnologias específicas.
"""

from __future__ import annotations

import numpy as np
import xarray as xr
from scipy.constants import c, k


class ScienceValidator:
    """
    Valida correção da física na simulação de radioastronomia.
    
    Implementa validações de:
    - Unidades de Density Spectral Power (PSD)
    - Normalização de padrão de radiação (beam)
    - Conversão PSD ↔ Temperatura brilho
    
    Métodos são estáticos (Value Object pattern).
    """

    @staticmethod
    def validate_psd_units(psd: xr.DataArray, expected_units: str = "W/Hz") -> None:
        """
        Valida que Power Spectral Density (PSD) está nas unidades corretas.
        
        Args:
            psd: DataArray do xarray com atributo 'units'.
            expected_units: Unidade esperada (default: "W/Hz").
        
        Raises:
            ValueError: Se unidades não correspondem às esperadas.
        
        Example:
            >>> data = xr.DataArray([1, 2, 3], attrs={"units": "W/Hz"})
            >>> ScienceValidator.validate_psd_units(data)  # OK
            
            >>> bad_data = xr.DataArray([1, 2, 3], attrs={"units": "V/Hz"})
            >>> ScienceValidator.validate_psd_units(bad_data)  # Raises ValueError
        """
        actual_units = psd.attrs.get("units", "unknown")
        if actual_units != expected_units:
            msg = (
                f"PSD units: expected {expected_units}, got {actual_units}"
            )
            raise ValueError(msg)

    @staticmethod
    def validate_beam_normalized(
        beam_amplitude: np.ndarray,
        angles: np.ndarray,
    ) -> float:
        """
        Valida que o padrão de radiação (beam) está normalizado.
        
        Critério: ∫B(θ) dΩ ≈ 1 (integral sobre ângulo sólido)
        
        Args:
            beam_amplitude: Array 1D com amplitude do feixe em função do ângulo.
            angles: Array 1D com ângulos em graus correspondentes ao beam.
        
        Returns:
            float: Valor da integral (deve estar em [0.95, 1.05]).
        
        Raises:
            ValueError: Se integral está fora do intervalo [0.95, 1.05].
        
        Notes:
            - Aproximação: assumindo simetria azimuthal
            - d(Ω) = dθ sin(θ) dφ ≈ dθ * 2π (simetria azimuthal)
            - Integral: ∑ B²(θ) * dθ * 2π
        
        Example:
            >>> angles = np.linspace(0, 90, 100)
            >>> # Gaussian beam normalizado
            >>> beam = np.exp(-(angles / 30)**2)
            >>> integral = ScienceValidator.validate_beam_normalized(beam, angles)
            >>> print(f"Integral: {integral:.3f}")  # ~1.0
        """
        # Converte ângulos de graus para radianos
        d_angle = np.gradient(np.deg2rad(angles))
        
        # Calcula potência (amplitude ao quadrado)
        power = beam_amplitude ** 2
        
        # Integral sobre ângulo sólido com simetria azimuthal
        # dΩ = dθ * 2π (integração em φ)
        integral = np.sum(power * d_angle) * 2 * np.pi

        # Valida que está normalizado (tolerância de 5%)
        if not (0.95 <= integral <= 1.05):
            msg = (
                f"Beam integral: {integral:.3f} (expected 1.0 ± 5%)"
            )
            raise ValueError(msg)
        
        return integral

    @staticmethod
    def validate_temperature_conversion(
        psd: float,
        frequency: float,
        range_m: float,
        expected_temp_range: tuple[float, float] = (1e-3, 1e6),
    ) -> float:
        """
        Valida conversão PSD → Temperatura de brilho.
        
        Fórmula de Rayleigh-Jeans:
            T = PSD * c² / (4π * R² * f² * k)
        
        Args:
            psd: Power Spectral Density (W/Hz).
            frequency: Frequência (Hz).
            range_m: Distância (metros).
            expected_temp_range: Faixa de temperatura esperada (K).
                                Default: (1e-3, 1e6) K.
        
        Returns:
            float: Temperatura de brilho equivalente (K).
        
        Raises:
            ValueError: Se temperatura está fora da faixa esperada.
        
        Notes:
            - c: velocidade da luz (m/s)
            - k: constante de Boltzmann (J/K)
            - Rayleigh-Jeans é válida para: hf << kT
        
        Example:
            >>> psd = 1e-20  # W/Hz
            >>> freq = 1.4e9  # Hz (L-band)
            >>> range_m = 1e6  # 1000 km
            >>> T = ScienceValidator.validate_temperature_conversion(
            ...     psd, freq, range_m
            ... )
            >>> print(f"T = {T:.2e} K")
        """
        # Calcula temperatura via Rayleigh-Jeans
        T = psd * c**2 / (4 * np.pi * range_m**2 * frequency**2 * k)

        # Valida que está em faixa razoável
        if not (expected_temp_range[0] <= T <= expected_temp_range[1]):
            msg = (
                f"Unrealistic temperature: {T:.2e} K "
                f"(expected {expected_temp_range})"
            )
            raise ValueError(msg)
        
        return T
