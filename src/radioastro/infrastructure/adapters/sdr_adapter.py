import numpy as np
<<<<<<< HEAD
import uhd
=======
try:
    import uhd
except ImportError:
    uhd = None
>>>>>>> feat/frontend-planning
from enum import Enum


class USRPStatus(Enum):
    DESCONECTADO = "desconectado"
    CONECTADO    = "conectado"
    TRANSMITINDO = "transmitindo"
    ERRO         = "erro"


class USRPProvider:
    """
    única interface com o hardware USRP.
    Só captura amostras IQ brutas — não processa, não salva.
    """

    def __init__(
        self,
        freq_center: float,  # Hz
        sample_rate: float,  # Hz
        gain:        float = 30.0,
        canal:       int   = 0
    ):
        self._freq_center = freq_center
        self._sample_rate = sample_rate
        self._gain        = gain
        self._canal       = canal
        self._status      = USRPStatus.DESCONECTADO
        self.usrp         = None
        self._streamer    = None


    """
    Controle de conexão
    """
    def ligar(self) -> bool:
        """Inicializa e conecta ao hardware USRP"""
<<<<<<< HEAD
=======
        if uhd is None:
            self._status = USRPStatus.ERRO
            return False
>>>>>>> feat/frontend-planning
        try:
            self.usrp = uhd.usrp.MultiUSRP()
            self.usrp.set_rx_freq(self._freq_center, self._canal)
            self.usrp.set_rx_rate(self._sample_rate, self._canal)
            self.usrp.set_rx_gain(self._gain,        self._canal)

            self._streamer = self.usrp.get_rx_stream(
                uhd.usrp.StreamArgs("fc32", "sc16")
            )
            self._status = USRPStatus.CONECTADO
            return True
        except Exception:
            self._status = USRPStatus.ERRO
            return False

    def desligar(self):
        """Encerra a conexão com o hardware USRP"""
        try:
            if self._streamer is not None:
                self._streamer.issue_stream_cmd(
                    uhd.types.StreamCMD(uhd.types.StreamMode.stop_cont)
                )
            self._streamer = None
            self.usrp      = None
            self._status   = USRPStatus.DESCONECTADO
        except Exception:
            self._status = USRPStatus.ERRO

    def status(self) -> USRPStatus:
        """Retorna o status atual da conexão"""
        return self._status

    def esta_conectado(self) -> bool:
        """Verifica se o USRP está conectado e operacional"""
<<<<<<< HEAD
        if self.usrp is None:
=======
        if uhd is None or self.usrp is None:
>>>>>>> feat/frontend-planning
            return False
        try:
            # Tenta ler a frequência — se falhar, hardware desconectou
            self.usrp.get_rx_freq(self._canal)
            return True
        except Exception:
            self._status = USRPStatus.ERRO
            return False

    """
    Captura
    """

    def capturar_amostras(self, n_amostras: int) -> np.ndarray:
        """Captura n_amostras IQ do USRP e retorna como array complexo"""
        if not self.esta_conectado():
            raise RuntimeError("USRP não está conectado. Chame ligar() primeiro")

<<<<<<< HEAD
        buffer   = np.zeros(n_amostras, dtype=np.complex64) #Esses valores representam a onda de rádio já convertida para banda-base pelo USRP.
=======
        buffer   = np.zeros(n_amostras, dtype=np.complex64)
>>>>>>> feat/frontend-planning
        metadata = uhd.types.RXMetadata()

        self._status = USRPStatus.TRANSMITINDO
        self._streamer.issue_stream_cmd(
            uhd.types.StreamCMD(uhd.types.StreamMode.start_cont)
        )
        self._streamer.recv(buffer, metadata)
        self._streamer.issue_stream_cmd(
            uhd.types.StreamCMD(uhd.types.StreamMode.stop_cont)
        )
        self._status = USRPStatus.CONECTADO
        return buffer

    """
    Getters
    """

    def get_freq_center(self) -> float:
        return self.usrp.get_rx_freq(self._canal)

<<<<<<< HEAD
    #Com o get_sample_rate conseguimos saber em quanto tempo conseguimos capturar a quantidade de amostras declaradas no controlPanel
=======
>>>>>>> feat/frontend-planning
    def get_sample_rate(self) -> float:
        return self.usrp.get_rx_rate(self._canal)