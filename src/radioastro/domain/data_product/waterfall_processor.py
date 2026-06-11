from astropy.time import Time
from radioastro.domain.data_product.models import WaterfallMetadata

"""
Utilizamos o WaterFallMetadata para identificar os metadados da observação
Sem precisar carregar ela sempre, pois muitas vezes elas podem vir em Gb's...
"""
metadata = WaterfallMetadata(
    freq_center  = 1.42e9,
    freq_min     = 1.41e9,
    freq_max     = 1.43e9,
    sample_rate  = 10e6,
    time_start   = Time.now().mjd,
    time_end     = Time.now().mjd + 0.01,
    n_linhas     = 1000,
    n_canais     = 4096,
    filepath     = "observacoes/obs_001.h5",
    observer     = "Minihorn"
)