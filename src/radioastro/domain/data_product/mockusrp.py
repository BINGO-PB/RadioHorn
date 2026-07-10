import numpy as np
import time

class MockUSRP:
    def __init__(self):
        # Replica os mesmos atributos do hardware real
        self._freq_center = 100e6
        self._sample_rate = 2e6
        self._gain = 30.0
        self._passo_tempo = 0.0

    def esta_conectado(self) -> bool:
        """Simula que o hardware fake está sempre pronto e conectado."""
        return True

    def ligar(self) -> None:
        print("[MOCK USRP] Iniciando hardware simulado...")

    def desligar(self) -> None:
        print("[MOCK USRP] Desligando hardware simulado...")

    def capturar_amostras(self, fft_size: int) -> np.ndarray:
        """Simula a captura de dados gerando ruído de fundo e sinais de rádio fictícios."""
        import time
        time.sleep(0.05) # ~20 frames por segundo
        
        # Cria um piso de ruído gaussiano realista (ex: entre -75dB)
        ruido_base = np.random.normal(-75, 2, fft_size)
        
        # Faz o sinal fake oscilar para dar efeito de movimento no Waterfall
        centro_sinal = int(fft_size / 2) + int((fft_size / 4) * np.sin(self._passo_tempo))
        self._passo_tempo += 0.05
        
        if 0 <= centro_sinal < fft_size:
            ruido_base[centro_sinal] += 35
            for i in range(1, 8):
                if centro_sinal - i >= 0:
                    ruido_base[centro_sinal - i] += 35 / (i + 1)
                if centro_sinal + i < fft_size:
                    ruido_base[centro_sinal + i] += 35 / (i + 1)
                    
        return ruido_base