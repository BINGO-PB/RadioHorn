import h5py
import dask.array as da
import xarray as xr
from pathlib import Path

class HDF5Provider:
    """
    Provedor responsável pela leitura otimizada de dados astronômicos em HDF5.
    Estruturado de acordo com o HDF5Model (Beam_0/Band_0/Astronomy/Data/).
    """
    
    def carregar_lazy(self, filepath: str | Path) -> xr.DataArray:
        """
        Lê um arquivo HDF5 e retorna um Xarray DataArray usando Dask (Lazy Load)
        mapeando os datasets oficiais do modelo científico do radiotelescópio.
        """
        caminho = Path(filepath).expanduser().resolve()
        
        if not caminho.exists():
            raise FileNotFoundError(f"Arquivo não encontrado: {caminho}")

        # Abre o arquivo em modo de leitura
        f = h5py.File(caminho, "r")
        
        # Mapeia os caminhos estritos da árvore estrutural do Luciano Barosi
        path_base = "Beam_0/Band_0/Astronomy/Data"
        sky_path = f"{path_base}/SKY"
        freq_path = f"{path_base}/Parameters/Frequency"
        time_path = f"{path_base}/Parameters/Timestamp"

        # Cria um array Dask virtual apontando para o dataset SKY no disco
        data = da.from_array(f[sky_path], chunks=(100, f[sky_path].shape[1]))
        
        # Carrega os metadados dos eixos (frequência e tempo)
        freq = f[freq_path][:]
        time = f[time_path][:]

        # Resgata o dicionário de atributos globais do HDF5 para alimentar o painel de histórico
        atributos = dict(f.attrs)

        # Constrói e retorna o Xarray envelopado com Dask e metadados
        return xr.DataArray(
            data=data,
            dims=["time", "frequency"],
            coords={"time": time, "frequency": freq},
            name="amplitude",
            attrs=atributos
        )