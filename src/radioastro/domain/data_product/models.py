from pydantic import BaseModel, field_validator, confloat
from astropy.time import Time
from typing import Optional

from radioastro.domain.shared.value_objects.frequency_range import FrequencyRange
from radioastro.domain.shared.value_objects.time_range import TimeRange

class WaterfallMetadata(BaseModel):
    freq_range:  FrequencyRange
    time_range:  TimeRange
    sample_rate: float
    n_linhas:    int
    n_canais:    int
    filepath:    str
    observer:    Optional[str] = None

    class Config:
        arbitrary_types_allowed = True