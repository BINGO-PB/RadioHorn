# /home/lbaros/BAROSI/PYTHONIA/BINGO-PB/Minihorn/src/minihorn/viewer/viewer.py
"""
Minihorn Spectrometer Viewer - Interface para visualização de dados espectrais
BINGO Collaboration - 2026
Última modificação: 2026-03-06

Visualizador interativo para dados de espectrômetro de radioastronomia.
Suporta visualização em tempo real e análise de dados armazenados.
"""

import os
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import List, Optional

import h5py
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk


class SpectralViewer:
    """
    Visualizador interativo para dados espectrais do Minihorn.

    Funcionalidades:
    - Visualização em tempo real de arquivos HDF5
    - Análise estatística básica
    - Exportação de gráficos
    - Interface gráfica amigável
    """

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Minihorn Spectrometer Viewer - BINGO Collaboration")
        self.root.geometry("1200x800")

        # Variáveis de controle
        self.current_file: Optional[str] = None
        self.hdf5_file: Optional[h5py.File] = None
        self.is_monitoring = False
        self.monitoring_thread: Optional[threading.Thread] = None

        # Dados espectrais
        self.frequencies: Optional[np.ndarray] = None
        self.spectrum_data: Optional[np.ndarray] = None
        self.timestamps: List[str] = []
        self.spectrum_history: List[np.ndarray] = []
        self.max_history = 100  # Máximo de espectros no histórico

        # Configurar interface
        self._setup_ui()
        self._setup_plots()

        # Protocolo de fechamento
        self.root.protocol("WM_DELETE_WINDOW", self._on_closing)

    def _setup_ui(self):
        """Configurar interface gráfica."""
        # Frame principal
        main_frame = ttk.Frame(self.root)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Barra de controle superior
        control_frame = ttk.Frame(main_frame)
        control_frame.pack(fill=tk.X, pady=(0, 10))

        # Botões de controle
        ttk.Button(
            control_frame, text="Abrir Arquivo HDF5", command=self._open_file
        ).pack(side=tk.LEFT, padx=(0, 5))

        ttk.Button(
            control_frame, text="Iniciar Monitoramento", command=self._start_monitoring
        ).pack(side=tk.LEFT, padx=(0, 5))

        ttk.Button(
            control_frame, text="Parar Monitoramento", command=self._stop_monitoring
        ).pack(side=tk.LEFT, padx=(0, 5))

        ttk.Button(control_frame, text="Salvar Gráfico", command=self._save_plot).pack(
            side=tk.LEFT, padx=(0, 5)
        )

        # Label de status
        self.status_var = tk.StringVar(value="Pronto")
        ttk.Label(control_frame, textvariable=self.status_var).pack(side=tk.RIGHT)

        # Frame para plots
        plot_frame = ttk.Frame(main_frame)
        plot_frame.pack(fill=tk.BOTH, expand=True)

        # Notebook para abas
        self.notebook = ttk.Notebook(plot_frame)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        # Aba do espectro atual
        self.spectrum_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.spectrum_frame, text="Espectro Atual")

        # Aba da cascata (waterfall)
        self.waterfall_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.waterfall_frame, text="Cascata Temporal")

        # Aba de estatísticas
        self.stats_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.stats_frame, text="Estatísticas")

        # Frame de informações
        info_frame = ttk.LabelFrame(main_frame, text="Informações do Arquivo")
        info_frame.pack(fill=tk.X, pady=(10, 0))

        # Texto de informações
        self.info_text = tk.Text(info_frame, height=6, wrap=tk.WORD)
        self.info_text.pack(fill=tk.X, padx=5, pady=5)

        scrollbar = ttk.Scrollbar(
            info_frame, orient=tk.VERTICAL, command=self.info_text.yview
        )
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.info_text.config(yscrollcommand=scrollbar.set)

    def _setup_plots(self):
        """Configurar gráficos matplotlib."""
        # Gráfico do espectro atual
        self.fig_spectrum, self.ax_spectrum = plt.subplots(figsize=(10, 6))
        self.ax_spectrum.set_xlabel("Frequência (MHz)")
        self.ax_spectrum.set_ylabel("Potência (dB)")
        self.ax_spectrum.set_title("Espectro de Potência - Linha H I")
        self.ax_spectrum.grid(True, alpha=0.3)

        # Incorporar no tkinter
        self.canvas_spectrum = FigureCanvasTkAgg(self.fig_spectrum, self.spectrum_frame)
        self.canvas_spectrum.draw()
        self.canvas_spectrum.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        # Toolbar de navegação
        toolbar_spectrum = NavigationToolbar2Tk(
            self.canvas_spectrum, self.spectrum_frame
        )
        toolbar_spectrum.update()

        # Gráfico cascata (waterfall)
        self.fig_waterfall, self.ax_waterfall = plt.subplots(figsize=(10, 6))
        self.ax_waterfall.set_xlabel("Frequência (MHz)")
        self.ax_waterfall.set_ylabel("Tempo")
        self.ax_waterfall.set_title("Cascata Temporal dos Espectros")

        self.canvas_waterfall = FigureCanvasTkAgg(
            self.fig_waterfall, self.waterfall_frame
        )
        self.canvas_waterfall.draw()
        self.canvas_waterfall.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        toolbar_waterfall = NavigationToolbar2Tk(
            self.canvas_waterfall, self.waterfall_frame
        )
        toolbar_waterfall.update()

        # Configurar frame de estatísticas
        self._setup_stats_tab()

    def _setup_stats_tab(self):
        """Configurar aba de estatísticas."""
        stats_container = ttk.Frame(self.stats_frame)
        stats_container.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Estatísticas básicas
        basic_frame = ttk.LabelFrame(stats_container, text="Estatísticas Básicas")
        basic_frame.pack(fill=tk.X, pady=(0, 10))

        self.stats_labels = {}
        stats_items = [
            ("Frequência Central:", "center_freq"),
            ("Largura de Banda:", "bandwidth"),
            ("Resolução Espectral:", "resolution"),
            ("Potência Média:", "mean_power"),
            ("Potência RMS:", "rms_power"),
            ("Pico Máximo:", "max_power"),
            ("SNR Estimado:", "snr"),
        ]

        for i, (label, key) in enumerate(stats_items):
            ttk.Label(basic_frame, text=label).grid(
                row=i, column=0, sticky=tk.W, padx=5, pady=2
            )
            self.stats_labels[key] = ttk.Label(basic_frame, text="N/A")
            self.stats_labels[key].grid(row=i, column=1, sticky=tk.W, padx=5, pady=2)

        # Gráfico de estatísticas temporais
        self.fig_stats, self.ax_stats = plt.subplots(figsize=(8, 4))
        self.ax_stats.set_xlabel("Tempo")
        self.ax_stats.set_ylabel("Potência Média (dB)")
        self.ax_stats.set_title("Evolução da Potência Média")
        self.ax_stats.grid(True, alpha=0.3)

        self.canvas_stats = FigureCanvasTkAgg(self.fig_stats, stats_container)
        self.canvas_stats.draw()
        self.canvas_stats.get_tk_widget().pack(fill=tk.BOTH, expand=True)

    def _open_file(self):
        """Abrir arquivo HDF5."""
        filename = filedialog.askopenfilename(
            title="Selecionar arquivo HDF5",
            filetypes=[("HDF5 files", "*.h5 *.hdf5"), ("All files", "*.*")],
        )

        if filename:
            try:
                # Fechar arquivo anterior se existir
                if self.hdf5_file:
                    self.hdf5_file.close()

                self.hdf5_file = h5py.File(filename, "r")
                self.current_file = filename
                self._load_file_info()
                self._load_spectrum_data()
                self.status_var.set(f"Arquivo carregado: {os.path.basename(filename)}")

            except Exception as e:
                messagebox.showerror("Erro", f"Erro ao abrir arquivo:\n{str(e)}")
                self.status_var.set("Erro ao carregar arquivo")

    def _load_file_info(self):
        """Carregar informações do arquivo HDF5."""
        if not self.hdf5_file:
            return

        info_text = f"Arquivo: {os.path.basename(self.current_file)}\n"
        info_text += (
            f"Tamanho: {os.path.getsize(self.current_file) / 1024 / 1024:.1f} MB\n\n"
        )

        # Metadados
        if "metadata" in self.hdf5_file.attrs:
            for key, value in self.hdf5_file.attrs.items():
                if isinstance(value, bytes):
                    value = value.decode("utf-8")
                info_text += f"{key}: {value}\n"

        # Informações dos datasets
        info_text += "\nDatasets disponíveis:\n"

        def visit_func(name, obj):
            if isinstance(obj, h5py.Dataset):
                info_text = f"- {name}: {obj.shape} ({obj.dtype})\n"
                return info_text

        dataset_info = ""
        for key in self.hdf5_file.keys():
            if isinstance(self.hdf5_file[key], h5py.Dataset):
                dataset = self.hdf5_file[key]
                dataset_info += f"- {key}: {dataset.shape} ({dataset.dtype})\n"

        info_text += dataset_info

        self.info_text.delete(1.0, tk.END)
        self.info_text.insert(tk.END, info_text)

    def _load_spectrum_data(self):
        """Carregar dados espectrais do arquivo."""
        if not self.hdf5_file:
            return

        try:
            # Tentar diferentes nomes de datasets
            spectrum_names = ["spectrum", "power_spectrum", "data"]
            freq_names = ["frequencies", "frequency", "freq"]

            spectrum_data = None
            frequencies = None

            # Buscar dados do espectro
            for name in spectrum_names:
                if name in self.hdf5_file:
                    spectrum_data = self.hdf5_file[name][:]
                    break

            # Buscar frequências
            for name in freq_names:
                if name in self.hdf5_file:
                    frequencies = self.hdf5_file[name][:]
                    break

            # Se não encontrou frequências, gerar baseado nos metadados
            if frequencies is None and spectrum_data is not None:
                center_freq = self.hdf5_file.attrs.get("center_frequency", 1.42e9)
                sample_rate = self.hdf5_file.attrs.get("sample_rate", 20e6)

                n_points = (
                    spectrum_data.shape[-1]
                    if spectrum_data.ndim > 1
                    else len(spectrum_data)
                )
                frequencies = (
                    np.linspace(
                        center_freq - sample_rate / 2,
                        center_freq + sample_rate / 2,
                        n_points,
                    )
                    / 1e6
                )  # Converter para MHz

            if spectrum_data is not None and frequencies is not None:
                self.spectrum_data = spectrum_data
                self.frequencies = frequencies

                # Se há múltiplos espectros, usar o mais recente
                if spectrum_data.ndim > 1:
                    current_spectrum = spectrum_data[-1]
                else:
                    current_spectrum = spectrum_data

                self._update_spectrum_plot(current_spectrum)
                self._update_stats(current_spectrum)

                # Adicionar ao histórico se é série temporal
                if spectrum_data.ndim > 1:
                    for i, spec in enumerate(spectrum_data):
                        self.spectrum_history.append(spec)
                        self.timestamps.append(f"T+{i}")

                        # Limitar histórico
                        if len(self.spectrum_history) > self.max_history:
                            self.spectrum_history.pop(0)
                            self.timestamps.pop(0)

                    self._update_waterfall_plot()

            else:
                messagebox.showwarning(
                    "Aviso",
                    "Não foi possível encontrar dados espectrais válidos no arquivo",
                )

        except Exception as e:
            messagebox.showerror(
                "Erro", f"Erro ao carregar dados espectrais:\n{str(e)}"
            )

    def _update_spectrum_plot(self, spectrum: np.ndarray):
        """Atualizar gráfico do espectro atual."""
        if self.frequencies is None:
            return

        self.ax_spectrum.clear()

        # Converter para dB se necessário
        if np.any(spectrum > 0):
            spectrum_db = 10 * np.log10(np.maximum(spectrum, 1e-10))
        else:
            spectrum_db = spectrum

        self.ax_spectrum.plot(self.frequencies, spectrum_db, "b-", linewidth=1)
        self.ax_spectrum.set_xlabel("Frequência (MHz)")
        self.ax_spectrum.set_ylabel("Potência (dB)")
        self.ax_spectrum.set_title("Espectro de Potência - Linha H I")
        self.ax_spectrum.grid(True, alpha=0.3)

        # Marcar frequência da linha H I (1420.4 MHz)
        hi_freq = 1420.4
        if self.frequencies[0] <= hi_freq <= self.frequencies[-1]:
            self.ax_spectrum.axvline(
                hi_freq, color="red", linestyle="--", alpha=0.7, label="Linha H I"
            )
            self.ax_spectrum.legend()

        self.canvas_spectrum.draw()

    def _update_waterfall_plot(self):
        """Atualizar gráfico cascata temporal."""
        if not self.spectrum_history or self.frequencies is None:
            return

        self.ax_waterfall.clear()

        # Criar matriz para o plot 2D
        waterfall_data = np.array(self.spectrum_history)

        # Converter para dB
        waterfall_db = 10 * np.log10(np.maximum(waterfall_data, 1e-10))

        # Plot da cascata
        extent = [
            self.frequencies[0],
            self.frequencies[-1],
            0,
            len(self.spectrum_history),
        ]
        im = self.ax_waterfall.imshow(
            waterfall_db, aspect="auto", origin="lower", extent=extent, cmap="viridis"
        )

        self.ax_waterfall.set_xlabel("Frequência (MHz)")
        self.ax_waterfall.set_ylabel("Tempo (amostras)")
        self.ax_waterfall.set_title("Cascata Temporal dos Espectros")

        # Colorbar
        if hasattr(self, "waterfall_colorbar"):
            self.waterfall_colorbar.remove()
        self.waterfall_colorbar = self.fig_waterfall.colorbar(
            im, ax=self.ax_waterfall, label="Potência (dB)"
        )

        self.canvas_waterfall.draw()

    def _update_stats(self, spectrum: np.ndarray):
        """Atualizar estatísticas."""
        if self.frequencies is None:
            return

        try:
            # Estatísticas básicas
            center_freq = np.mean(self.frequencies)
            bandwidth = self.frequencies[-1] - self.frequencies[0]
            resolution = bandwidth / len(self.frequencies)

            # Estatísticas da potência
            spectrum_linear = np.maximum(spectrum, 1e-10)
            mean_power = np.mean(10 * np.log10(spectrum_linear))
            rms_power = 10 * np.log10(np.sqrt(np.mean(spectrum_linear**2)))
            max_power = np.max(10 * np.log10(spectrum_linear))

            # SNR estimado (sinal vs ruído nas bordas)
            noise_regions = np.concatenate(
                [spectrum[: len(spectrum) // 10], spectrum[-len(spectrum) // 10 :]]
            )
            noise_floor = np.mean(10 * np.log10(np.maximum(noise_regions, 1e-10)))
            snr = max_power - noise_floor

            # Atualizar labels
            self.stats_labels["center_freq"].config(text=f"{center_freq:.1f} MHz")
            self.stats_labels["bandwidth"].config(text=f"{bandwidth:.1f} MHz")
            self.stats_labels["resolution"].config(text=f"{resolution:.3f} MHz")
            self.stats_labels["mean_power"].config(text=f"{mean_power:.1f} dB")
            self.stats_labels["rms_power"].config(text=f"{rms_power:.1f} dB")
            self.stats_labels["max_power"].config(text=f"{max_power:.1f} dB")
            self.stats_labels["snr"].config(text=f"{snr:.1f} dB")

            # Atualizar gráfico de evolução temporal
            if len(self.spectrum_history) > 1:
                mean_powers = []
                for spec in self.spectrum_history:
                    spec_linear = np.maximum(spec, 1e-10)
                    mean_powers.append(np.mean(10 * np.log10(spec_linear)))

                self.ax_stats.clear()
                self.ax_stats.plot(
                    range(len(mean_powers)), mean_powers, "g-", linewidth=1
                )
                self.ax_stats.set_xlabel("Amostra Temporal")
                self.ax_stats.set_ylabel("Potência Média (dB)")
                self.ax_stats.set_title("Evolução da Potência Média")
                self.ax_stats.grid(True, alpha=0.3)
                self.canvas_stats.draw()

        except Exception as e:
            self.status_var.set(f"Erro nas estatísticas: {str(e)}")

    def _start_monitoring(self):
        """Iniciar monitoramento em tempo real."""
        if not self.current_file:
            messagebox.showwarning("Aviso", "Abra um arquivo HDF5 primeiro")
            return

        if self.is_monitoring:
            return

        self.is_monitoring = True
        self.monitoring_thread = threading.Thread(target=self._monitor_file)
        self.monitoring_thread.daemon = True
        self.monitoring_thread.start()
        self.status_var.set("Monitoramento ativo")

    def _stop_monitoring(self):
        """Parar monitoramento."""
        self.is_monitoring = False
        self.status_var.set("Monitoramento parado")

    def _monitor_file(self):
        """Thread de monitoramento do arquivo."""
        last_size = 0

        while self.is_monitoring:
            try:
                if self.current_file and os.path.exists(self.current_file):
                    current_size = os.path.getsize(self.current_file)

                    # Se arquivo cresceu, recarregar dados
                    if current_size > last_size:
                        # Reabrir arquivo para pegar novos dados
                        if self.hdf5_file:
                            self.hdf5_file.close()

                        self.hdf5_file = h5py.File(self.current_file, "r")
                        self._load_spectrum_data()
                        last_size = current_size

                time.sleep(1)  # Verificar a cada segundo

            except Exception as e:
                self.status_var.set(f"Erro no monitoramento: {str(e)}")
                break

    def _save_plot(self):
        """Salvar gráfico atual."""
        if not self.spectrum_data is not None:
            messagebox.showwarning("Aviso", "Nenhum dados para salvar")
            return

        filename = filedialog.asksaveasfilename(
            title="Salvar gráfico",
            defaultextension=".png",
            filetypes=[
                ("PNG files", "*.png"),
                ("PDF files", "*.pdf"),
                ("All files", "*.*"),
            ],
        )

        if filename:
            try:
                # Salvar a aba ativa
                current_tab = self.notebook.select()
                tab_text = self.notebook.tab(current_tab, "text")

                if "Espectro" in tab_text:
                    self.fig_spectrum.savefig(filename, dpi=300, bbox_inches="tight")
                elif "Cascata" in tab_text:
                    self.fig_waterfall.savefig(filename, dpi=300, bbox_inches="tight")
                elif "Estatísticas" in tab_text:
                    self.fig_stats.savefig(filename, dpi=300, bbox_inches="tight")

                messagebox.showinfo("Sucesso", f"Gráfico salvo em: {filename}")

            except Exception as e:
                messagebox.showerror("Erro", f"Erro ao salvar gráfico:\n{str(e)}")

    def _on_closing(self):
        """Procedimento de fechamento da aplicação."""
        self.is_monitoring = False

        if self.hdf5_file:
            self.hdf5_file.close()

        self.root.destroy()


def main():
    """Função principal do visualizador."""
    root = tk.Tk()
    app = SpectralViewer(root)
    root.mainloop()


if __name__ == "__main__":
    main()
