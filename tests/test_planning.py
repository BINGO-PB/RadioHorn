from datetime import datetime
import pytz
import astropy.units as u
from astropy.time import Time
from radioastro.domain.shared.value_objects.observatory import Observatory
from radioastro.domain.shared.value_objects.time_range import TimeRange
from radioastro.infrastructure.adapters.skyfield_adapter import SkyfieldProvider

def test_skyfield_provider():
    provider = SkyfieldProvider()
    
    # Campina Grande
    obs = Observatory(lat=-7.23, lon=-35.88, height=550.0)
    
    # Data fixa no futuro para teste estável
    tz_recife = pytz.timezone("America/Recife")
    start_time = datetime(2026, 3, 8, 12, 0, 0, tzinfo=tz_recife)
    end_time = datetime(2026, 3, 8, 13, 0, 0, tzinfo=tz_recife)
    
    time_range = TimeRange.from_astropy(
        Time(start_time), Time(end_time), resolution=30 * 60, unit=u.s
    )
    
    track = provider.calculate_track(
        target="Sun",
        observatory=obs,
        time_range=time_range
    )
    
    # Deve ter 3 pontos (12:00, 12:30, 13:00)
    assert len(track) == 3
    
    # Verificar chaves e tipos
    for point in track:
        assert isinstance(point["timestamp"], str)
        assert isinstance(point["altitude_deg"], float)
        assert isinstance(point["azimuth_deg"], float)
        assert point["sun_separation_deg"] is None
        assert isinstance(point["is_observable"], bool)
        
    # O Sol deve estar alto ao meio dia
    assert track[0]["altitude_deg"] > 40.0

