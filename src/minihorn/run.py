#!/usr/bin/env python3
# src/minihorn/run.py
"""
Interface principal de execução do espectrômetro Minihorn.

Este módulo fornece a interface de linha de comando para execução
do espectrômetro, com suporte a configurações flexíveis, monitoramento
em tempo real, e gravação de dados.

Copyright (c) 2026 BINGO Collaboration
Last modified: 2026-03-06
"""

import argparse
import logging
import signal
import sys
import time
from pathlib import Path
from typing import Any, Dict, Optional

import numpy as np
import yaml

from .spectrometer.hdf5_writer import HDF5Writer
from .spectrometer.monitor import SpectrometerMonitor

# Imports do Minihorn
from .spectrometer.spectrometer_core import Spectrometer
from .spectrometer.spectrometer_metadata import ObservationMetadata
from .spectrometer.writer_thread import WriterThread

# Configurar logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("minihorn_spectrometer.log"),
    ],
)

log = logging.getLogger("minihorn.run")

# Variáveis globais para controle
running = True
spectrometer = None
writer_thread = None
hdf5_writer = None
monitor = None


def signal_handler(signum, frame):
    """Handler para sinais do sistema (Ctrl+C, etc)."""
    global running
    log.info(f"🛑 Recebido sinal {signum}. Iniciando parada...")
    running = False


def load_config(config_path: str) -> Dict[str, Any]:
    """
    Carrega configuração de arquivo YAML.

    Args:
        config_path: Caminho para arquivo de configuração

    Returns:
        Dicionário com configurações
    """
    try:
        config_path = Path(config_path)
        with config_path.open("r") as f:
            config = yaml.safe_load(f)
        log.info(f"⚙️ Configuração carregada de {config_path}")
        return config
    except Exception as e:
        log.error(f"❌ Erro ao carregar configuração: {e}")
        raise


def get_default_config() -> Dict[str, Any]:
    """
    Retorna configuração padrão do espectrômetro.

    Returns:
        Dict com configuração padrão completa
    """
    return {
        # Parâmetros do espectrômetro
        "spectrometer": {
            "sample_rate": 20e6,  # 20 MHz
            "center_freq": 1.42e9,  # Linha H I
            "gain": 30,  # dB
            "fft_size": 4096,  # Resolução espectral
            "integration": 200,  # Número de integrações
            "device_args": "",  # Args USRP
            "use_dummy_source": False,  # Usar fonte simulada
            "dummy_source_seed": None,  # Semente para reprodutibilidade
        },
        # Metadados da observação
        "observation": {
            "telescope_name": "Minihorn",
            "observer_name": "BINGO Collaboration",
            "project_name": "H I Survey",
            "latitude": -7.23,  # Exemplo: coordenadas
            "longitude": -35.88,
            "elevation": 100,  # metros
            "target_name": "Galactic H I",
            "target_description": "Survey of galactic hydrogen line",
        },
        # Configurações de arquivo
        "output": {
            "data_dir": "./data",  # Diretório de dados
            "max_file_size_mb": 1000,  # Máx tamanho por arquivo
            "enable_compression": True,  # Habilitar compressão
        },
        # Monitor e logging
        "monitoring": {
            "report_interval": 10.0,  # Intervalo de relatórios
            "max_queue_size": 150,  # Alerta se queue > 150
            "enable_alerts": True,  # Habilitar alertas
        },
        # Configurações de execução
        "runtime": {
            "max_duration_s": None,  # Duração máxima (None = infinito)
            "auto_stop_on_error": True,  # Parar automaticamente em erros críticos
        },
    }


def create_frequency_axis(
    sample_rate: float, center_freq: float, fft_size: int
) -> np.ndarray:
    """
    Cria eixo de frequências para o espectrômetro.

    Args:
        sample_rate: Taxa de amostragem em Hz
        center_freq: Frequência central em Hz
        fft_size: Tamanho da FFT

    Returns:
        Array com frequências em Hz
    """
    freq_resolution = sample_rate / fft_size
    freq_offset = np.arange(-sample_rate / 2, sample_rate / 2, freq_resolution)
    return center_freq + freq_offset


def setup_observation_metadata(
    config: Dict[str, Any], spec: Spectrometer
) -> ObservationMetadata:
    """
    Configura metadados da observação.

    Args:
        config: Dicionário de configuração
        spec: Instância do espectrômetro

    Returns:
        ObservationMetadata configurado
    """
    obs_config = config["observation"]
    spec_config = config["spectrometer"]

    # Criar metadados
    metadata = ObservationMetadata(
        telescope_name=obs_config["telescope_name"],
        observer_name=obs_config["observer_name"],
        latitude=obs_config["latitude"],
        longitude=obs_config["longitude"],
        elevation=obs_config.get("elevation"),
        project_name=obs_config["project_name"],
    )

    # Configurar instrumento
    integration_time = (
        spec_config["integration"]
        * spec_config["fft_size"]
        / spec_config["sample_rate"]
    )

    metadata.set_instrument_config(
        sample_rate=spec_config["sample_rate"],
        center_freq=spec_config["center_freq"],
        fft_size=spec_config["fft_size"],
        integration_time=integration_time,
        gain=spec_config.get("gain"),
        bandwidth=spec_config["sample_rate"],
        use_dummy_source=spec_config.get("use_dummy_source", False),
    )

    # Configurar alvo se fornecido
    if "target_name" in obs_config:
        metadata.set_observation_target(
            target_name=obs_config["target_name"],
            target_description=obs_config.get("target_description"),
        )

    return metadata


def run_spectrometer(config: Dict[str, Any]) -> bool:
    """
    Executa o espectrômetro com a configuração fornecida.

    Args:
        config: Dicionário com configuração completa

    Returns:
        True se executou com sucesso, False caso contrário
    """
    global spectrometer, writer_thread, hdf5_writer, monitor, running

    try:
        log.info("🚀 Iniciando espectrômetro Minihorn")

        # 1. Criar espectrômetro
        spec_config = config["spectrometer"]
        spectrometer = Spectrometer(**spec_config)

        # 2. Configurar metadados
        metadata = setup_observation_metadata(config, spectrometer)

        # 3. Criar eixo de frequências
        freq_axis = create_frequency_axis(
            spec_config["sample_rate"],
            spec_config["center_freq"],
            spec_config["fft_size"],
        )

        log.info("📈 Espectrômetro configurado:")
        log.info(f"  • Amostragem: {spec_config['sample_rate'] / 1e6:.1f} MHz")
        log.info(f"  • Freq. central: {spec_config['center_freq'] / 1e9:.3f} GHz")
        log.info(f"  • Resolução: {(freq_axis[1] - freq_axis[0]) / 1e3:.1f} kHz")
        log.info(f"  • Canais: {len(freq_axis)}")

        # 4. Configurar arquivo HDF5
        output_config = config["output"]
        output_dir = output_config.get("data_dir", "./data")

        hdf5_writer = HDF5Writer(
            telescope=metadata.telescope_name,
            lat=metadata.latitude,
            lon=metadata.longitude,
            freq_axis=freq_axis,
            output_dir=output_dir,
        )

        # Adicionar metadados ao arquivo HDF5
        for key, value in metadata.to_hdf5_attrs().items():
            hdf5_writer.file.attrs[key] = value

        log.info(f"💾 Arquivo HDF5 criado: {hdf5_writer.filename}")

        # 5. Configurar writer thread
        writer_thread = WriterThread(
            spectrometer.queue,
            hdf5_writer,
            max_queue_size=config["monitoring"]["max_queue_size"],
        )

        # 6. Configurar monitor
        monitor = SpectrometerMonitor(
            spectrometer.queue, report_interval=config["monitoring"]["report_interval"]
        )

        # 7. Configurar handlers de sinal
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)

        # 8. Iniciar componentes
        log.info("📅 Iniciando observação...")
        metadata.start_observation()

        writer_thread.start()
        spectrometer.start()

        log.info("✅ Espectrômetro iniciado com sucesso!")
        log.info("🛑 Pressione Ctrl+C para parar")

        # 9. Loop principal de monitoramento
        start_time = time.time()
        max_duration = config["runtime"].get("max_duration_s")

        while running:
            try:
                # Verificar timeout se configurado
                if max_duration and (time.time() - start_time) > max_duration:
                    log.info(f"⏰ Tempo máximo atingido ({max_duration}s). Parando...")
                    break

                # Verificar se há dados para monitorar
                if not spectrometer.queue.empty():
                    monitor.record_spectrum()

                # Aguardar um pouco antes da próxima verificação
                time.sleep(0.1)

            except KeyboardInterrupt:
                log.info("🛑 Interrupção do usuário")
                break
            except Exception as e:
                log.error(f"❌ Erro no loop principal: {e}")
                if config["runtime"].get("auto_stop_on_error", True):
                    break

        return True

    except Exception as e:
        log.error(f"❌ Erro fatal na execução: {e}")
        import traceback

        log.error(traceback.format_exc())
        return False

    finally:
        # Cleanup sempre executa
        cleanup_resources(metadata)


def cleanup_resources(metadata: Optional[ObservationMetadata] = None) -> None:
    """Limpa recursos e finaliza componentes com segurança."""
    global spectrometer, writer_thread, hdf5_writer, monitor

    log.info("🧤 Iniciando limpeza de recursos...")

    try:
        # Finalizar observação nos metadados
        if metadata:
            metadata.end_observation()
            duration = metadata.get_observation_duration()
            if duration:
                log.info(f"📅 Observação finalizada. Duração: {duration:.1f}s")

        # Parar espectrômetro
        if spectrometer:
            log.info("🛑 Parando espectrômetro...")
            spectrometer.stop()
            spectrometer.wait()
            log.info("✅ Espectrômetro parado")

        # Parar writer thread
        if writer_thread:
            log.info("🛑 Parando writer thread...")
            success = writer_thread.stop(timeout=15.0)
            if success:
                log.info("✅ Writer thread parada")
            else:
                log.warning("⚠️ Writer thread não parou graciosamente")

        # Estatísticas finais do monitor
        if monitor:
            stats = monitor.get_statistics()
            log.info("📈 Estatísticas finais:")
            log.info(f"  • Espectros processados: {stats['spectra_count']}")
            log.info(f"  • Taxa média: {stats['average_rate_spectra_per_s']:.1f} esp/s")
            log.info(
                f"  • Dados processados: {stats['total_bytes'] / 1024 / 1024:.1f} MB"
            )

    except Exception as e:
        log.error(f"❌ Erro durante cleanup: {e}")

    log.info("🏁 Limpeza concluída")


def main() -> int:
    """
    Função principal da interface de linha de comando.

    Returns:
        Código de saída (0 = sucesso, 1 = erro)
    """
    parser = argparse.ArgumentParser(
        description="Minihorn - Espectrômetro de Radioastronomia",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemplos de uso:
  %(prog)s                           # Execução com configuração padrão
  %(prog)s --config config.yaml      # Usar arquivo de configuração
  %(prog)s --dummy                   # Usar fonte simulada para testes
  %(prog)s --duration 3600           # Executar por 1 hora
  
Desenvolvido pela BINGO Collaboration - 2026
""",
    )

    parser.add_argument("--config", "-c", type=str, help="Arquivo de configuração YAML")

    parser.add_argument(
        "--dummy", action="store_true", help="Usar fonte simulada (ideal para testes)"
    )

    parser.add_argument("--duration", type=float, help="Duração máxima em segundos")

    parser.add_argument(
        "--output-dir",
        type=str,
        default="./data",
        help="Diretório para arquivos de dados",
    )

    parser.add_argument(
        "--verbose", "-v", action="store_true", help="Logging mais detalhado"
    )

    args = parser.parse_args()

    # Configurar nível de logging
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
        log.debug("🔍 Modo verbose ativado")

    try:
        # Carregar configuração
        if args.config:
            config = load_config(args.config)
        else:
            config = get_default_config()
            log.info("⚙️ Usando configuração padrão")

        # Sobrescrever configurações via argumentos
        if args.dummy:
            config["spectrometer"]["use_dummy_source"] = True
            config["spectrometer"]["dummy_source_seed"] = 42
            log.info("🧪 Modo dummy source ativado")

        if args.duration:
            config["runtime"]["max_duration_s"] = args.duration
            log.info(f"⏰ Duração limitada a {args.duration}s")

        if args.output_dir:
            config["output"]["data_dir"] = args.output_dir

        # Executar espectrômetro
        success = run_spectrometer(config)

        return 0 if success else 1

    except KeyboardInterrupt:
        log.info("🛑 Interrompido pelo usuário")
        return 1
    except Exception as e:
        log.error(f"❌ Erro fatal: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
