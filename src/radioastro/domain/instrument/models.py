from pydantic import BaseModel, field_validator
import astropy.units as u
from radioastro.domain.shared.value_objects.frequency_range import FrequencyRange


class Antenna(BaseModel):
    """Modelo do instrumento de observação."""

    name:        str
    freq_range:  FrequencyRange    # faixa de frequência suportada
    sample_rate: float             # Hz
    n_canais:    int = 4096        # canais FFT
    n_linhas:    int = 1000        # linhas do waterfall
    gain:        float = 30.0      # dB

    @field_validator("sample_rate", "gain")
    @classmethod
    def deve_ser_positivo(cls, v):
        if v <= 0:
            raise ValueError("Deve ser positivo")
        return v

    class Config:
        arbitrary_types_allowed = True


# Configuração padrão do Minihorn
MINIHORN = Antenna(
    name        = "Minihorn-01",
    freq_range  = FrequencyRange.from_floats(1415.0, 1425.0, unit=u.MHz),
    sample_rate = 10e6,
    n_canais    = 4096,
    n_linhas    = 1000,
    gain        = 30.0
)