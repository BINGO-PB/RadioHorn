# src/minihorn/viewer/viewer.py
"""
Minihorn Scientific Viewer - Visualizador interativo para dados espectrais
BINGO Collaboration - 2026
Última modificação: 2026-03-06

Visualizador científico baseado em Panel + HoloViews para análise de dados
de espectrômetro de radioastronomia em tempo real.

Funcionalidades:
- Waterfall interativo em tempo real
- Clique para light curves e espectros
- Baseline subtraction (ARPLS)
- Detecção de RFI (MAD)
- Smoothing gaussiano
- Mapa galáctico Mollweide
- Telemetria de coordenadas
- Resampling temporal
"""

import argparse
from pathlib import Path
from typing import Optional, Tuple

import h5py
import holoviews as hv
import numpy as np
import panel as pn
import xarray as xr
from scipy import sparse
from scipy.ndimage import gaussian_filter1d
from scipy.sparse.linalg import spsolve

try:
    import astropy.units as u
    from astropy.coordinates import AltAz, EarthLocation, Galactic, SkyCoord
    from astropy.time import Time

    ASTROPY_AVAILABLE = True
except ImportError:
    ASTROPY_AVAILABLE = False
    print("Warning: Astropy not available - galactic coordinates disabled")

pn.extension(
    sizing_mode="stretch_width",
    css_files=[
        "https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css"
    ],
)
hv.extension("bokeh")

# Custom CSS for better appearance
custom_css = """
.minihorn-viewer {
    font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
}

.minihorn-viewer .bk.card {
    border-radius: 8px;
    box-shadow: 0 2px 4px rgba(0,0,0,0.1);
    margin-bottom: 15px;
}

.minihorn-viewer h1 {
    color: #2c3e50;
    border-bottom: 2px solid #3498db;
    padding-bottom: 10px;
}

.minihorn-viewer h3 {
    color: #34495e;
    margin-top: 20px;
}

.minihorn-viewer .bk-panel-models-markdown {
    background-color: #f8f9fa;
    padding: 15px;
    border-radius: 6px;
    border-left: 4px solid #3498db;
}

.minihorn-viewer .widget-box {
    background-color: #ecf0f1;
    padding: 10px;
    border-radius: 6px;
    margin-bottom: 10px;
}

.bk-btn-primary {
    background-color: #3498db !important;
    border-color: #2980b9 !important;
}

.bk-btn-primary:hover {
    background-color: #2980b9 !important;
}
"""

pn.config.raw_css.append(custom_css)

# ------------------------------------------------
# CONFIGURATION
# ------------------------------------------------

# BINGO telescope location (Paraíba, Brazil)
if ASTROPY_AVAILABLE:
    SITE = EarthLocation(lat=-7.23 * u.deg, lon=-35.88 * u.deg, height=550 * u.m)

BUFFER_LINES = 500
DEFAULT_FILE = "spectrometer.h5"

# ------------------------------------------------
# GLOBAL STATE
# ------------------------------------------------

# Data buffers
waterfall_buffer = None
freq_array = None
nchan = 0
last_index = 0
ds = None

# ------------------------------------------------
# BASELINE SUBTRACTION (ARPLS)
# ------------------------------------------------


def arpls(y: np.ndarray, lam: float = 1e5, max_iter: int = 10) -> np.ndarray:
    """
    Asymmetric Least Squares baseline correction.

    Args:
        y: Input spectrum
        lam: Smoothing parameter
        max_iter: Maximum iterations

    Returns:
        Baseline-corrected spectrum
    """
    L = len(y)

    if L < 3:
        return y

    D = sparse.diags([1, -2, 1], [0, 1, 2], shape=(L - 2, L))
    H = lam * D.T @ D

    w = np.ones(L)

    for _ in range(max_iter):
        W = sparse.spdiags(w, 0, L, L)
        Z = W + H
        z = spsolve(Z, w * y)
        w = np.where(y > z, 0.1, 1)

    return y - z


# ------------------------------------------------
# RFI DETECTION (MAD)
# ------------------------------------------------


def mad_mask(spec: np.ndarray, threshold: float = 6.0) -> np.ndarray:
    """
    RFI detection using Median Absolute Deviation.

    Args:
        spec: Input spectrum
        threshold: Detection threshold in MAD units

    Returns:
        Boolean mask of RFI channels
    """
    med = np.median(spec)
    mad = np.median(np.abs(spec - med))

    if mad == 0:
        return np.zeros_like(spec, dtype=bool)

    return np.abs(spec - med) > threshold * mad


# ------------------------------------------------
# DATA STREAMING
# ------------------------------------------------


def read_new_data(file_path: str) -> Optional[np.ndarray]:
    """Read new data from HDF5 file."""
    global last_index

    try:
        with h5py.File(file_path, "r") as f:
            if "waterfall" not in f:
                return None

            data = f["waterfall"]
            n = data.shape[0]

            if n > last_index:
                new = data[last_index:n]
                last_index = n
                return new

    except (OSError, KeyError):
        pass

    return None


def update_buffer(new_data: np.ndarray) -> None:
    """Update circular buffer with new data."""
    global waterfall_buffer

    if waterfall_buffer is None:
        return

    k = new_data.shape[0]

    if k >= BUFFER_LINES:
        waterfall_buffer[:] = new_data[-BUFFER_LINES:]
    else:
        waterfall_buffer = np.roll(waterfall_buffer, -k, axis=0)
        waterfall_buffer[-k:] = new_data


# ------------------------------------------------
# COORDINATE CONVERSIONS
# ------------------------------------------------


def compute_galactic_coords() -> Tuple[np.ndarray, np.ndarray]:
    """Convert Alt/Az to Galactic coordinates."""
    if not ASTROPY_AVAILABLE or ds is None:
        return np.array([]), np.array([])

    try:
        alt = ds.alt.values if hasattr(ds, "alt") else np.array([45.0])
        az = ds.az.values if hasattr(ds, "az") else np.array([180.0])
        time_vals = (
            ds.time.values if hasattr(ds, "time") else np.array(["2026-01-01T00:00:00"])
        )

        l_list, b_list = [], []

        for i in range(len(alt)):
            altaz = SkyCoord(
                alt=alt[i] * u.deg,
                az=az[i] * u.deg,
                frame=AltAz(obstime=Time(time_vals[i]), location=SITE),
            )

            gal = altaz.transform_to(Galactic)
            l_list.append(gal.l.deg)
            b_list.append(gal.b.deg)

        l_array = np.array(l_list)
        b_array = np.array(b_list)

        # Convert to Mollweide coordinates
        l_array = (l_array + 180) % 360 - 180

        return l_array, b_array

    except Exception:
        return np.array([0.0]), np.array([0.0])


def current_coordinates() -> Tuple[float, float, float, float]:
    """Get current telescope coordinates."""
    if not ASTROPY_AVAILABLE or ds is None:
        return 45.0, 180.0, 0.0, 0.0

    try:
        alt = (
            ds.alt.values[-1] if hasattr(ds, "alt") and len(ds.alt.values) > 0 else 45.0
        )
        az = ds.az.values[-1] if hasattr(ds, "az") and len(ds.az.values) > 0 else 180.0
        time_val = (
            ds.time.values[-1]
            if hasattr(ds, "time") and len(ds.time.values) > 0
            else "2026-01-01T00:00:00"
        )

        altaz = SkyCoord(
            alt=alt * u.deg,
            az=az * u.deg,
            frame=AltAz(obstime=Time(time_val), location=SITE),
        )

        gal = altaz.transform_to(Galactic)
        l = (gal.l.deg + 180) % 360 - 180
        b = gal.b.deg

        return alt, az, l, b

    except Exception:
        return 45.0, 180.0, 0.0, 0.0


# ------------------------------------------------
# VISUALIZATION FUNCTIONS
# ------------------------------------------------


def create_waterfall_plot(dyn_range: Tuple[float, float]) -> hv.Image:
    """Create waterfall plot."""
    if waterfall_buffer is None or freq_array is None or waterfall_buffer.size == 0:
        # Return empty image with correct dimensions
        return hv.Image(
            ([], [], []), ["Frequency (MHz)", "Time (samples)"], "Power"
        ).opts(cmap="viridis", frame_height=400, responsive=True, tools=["hover"])

    clipped = np.clip(waterfall_buffer, dyn_range[0], dyn_range[1])

    # Usar número real de linhas de dados, não BUFFER_LINES
    n_time = waterfall_buffer.shape[0]
    time_array = np.arange(n_time)

    return hv.Image(
        (freq_array / 1e6, time_array, clipped),
        ["Frequency (MHz)", "Time (samples)"],
        "Power",
    ).opts(
        cmap="viridis",
        frame_height=400,
        responsive=True,
        tools=["hover"],
        colorbar=True,
        xlabel="Frequency (MHz)",
        ylabel="Time (samples)",
        title="Waterfall Plot",
    )


def create_lightcurve(freq_x: float) -> hv.Curve:
    """Create light curve for selected frequency."""
    if waterfall_buffer is None or freq_array is None:
        return hv.Curve(([0], [0]))

    freq_idx = np.argmin(np.abs(freq_array / 1e6 - freq_x))
    data = waterfall_buffer[:, freq_idx]

    # Formatar título com frequência
    freq_mhz = freq_array[freq_idx] / 1e6

    return hv.Curve((np.arange(len(data)), data), "Time (samples)", "Power").opts(
        frame_height=250,
        responsive=True,
        title=f"Light Curve at {freq_mhz:.2f} MHz",
        xlabel="Time (samples)",
        ylabel="Power",
        line_width=2,
        color="blue",
    )


def create_spectrum(time_y: float, baseline_on: bool, smooth_sigma: int) -> hv.Overlay:
    """Create spectrum for selected time."""
    if waterfall_buffer is None or freq_array is None:
        return hv.Curve(([0], [0])) * hv.Points(([0], [0]))

    time_idx = int(time_y)
    n_time = waterfall_buffer.shape[0]
    if time_idx >= n_time:
        time_idx = n_time - 1

    spec = waterfall_buffer[time_idx, :].copy()

    # Apply baseline correction if requested
    if baseline_on:
        spec = arpls(spec)

    # Apply smoothing if requested
    if smooth_sigma > 0:
        spec = gaussian_filter1d(spec, smooth_sigma)

    # Detect RFI
    rfi_mask = mad_mask(spec)

    # Título com informações
    title_parts = [f"Spectrum at time sample {time_idx}"]
    if baseline_on:
        title_parts.append("(baseline corrected)")
    if smooth_sigma > 0:
        title_parts.append(f"(smoothed σ={smooth_sigma})")

    title = " ".join(title_parts)

    # Create plots
    spectrum_curve = hv.Curve(
        (freq_array / 1e6, spec), "Frequency (MHz)", "Power"
    ).opts(
        frame_height=250,
        responsive=True,
        title=title,
        xlabel="Frequency (MHz)",
        ylabel="Power",
        line_width=2,
        color="green",
    )

    if np.any(rfi_mask):
        rfi_points = hv.Points((freq_array[rfi_mask] / 1e6, spec[rfi_mask])).opts(
            color="red", size=6, alpha=0.7, marker="circle"
        )
        return spectrum_curve * rfi_points

    return spectrum_curve


def create_average_spectrum() -> hv.Curve:
    """Create average spectrum."""
    if waterfall_buffer is None or freq_array is None:
        return hv.Curve(([0], [0]))

    avg_spec = np.mean(waterfall_buffer, axis=0)

    # Calcular SNR da linha H I
    hi_freq = 1420.405751e6
    hi_idx = np.argmin(np.abs(freq_array - hi_freq))
    hi_strength = avg_spec[hi_idx]
    noise_region = np.concatenate([avg_spec[: hi_idx - 20], avg_spec[hi_idx + 20 :]])
    noise_std = noise_region.std() if len(noise_region) > 0 else 1
    snr = (hi_strength - avg_spec.mean()) / noise_std

    return hv.Curve((freq_array / 1e6, avg_spec), "Frequency (MHz)", "Power").opts(
        frame_height=200,
        responsive=True,
        title=f"Average Spectrum (H I SNR: {snr:.1f}σ)",
        xlabel="Frequency (MHz)",
        ylabel="Power",
        line_width=2,
        color="purple",
    )


def create_galactic_map() -> hv.Overlay:
    """Create galactic coordinate map."""
    if not ASTROPY_AVAILABLE:
        return hv.Curve([])

    # Create grid
    lon_grid = np.linspace(-180, 180, 360)
    lat_grid_lines = []
    lon_grid_lines = []

    # Latitude lines
    for lat in [-60, -30, 0, 30, 60]:
        lat_grid_lines.append(hv.Curve((lon_grid, np.full_like(lon_grid, lat))))

    # Longitude lines
    for lon0 in range(-180, 181, 60):
        lat_vals = np.linspace(-90, 90, 200)
        lon_grid_lines.append(hv.Curve((np.full_like(lat_vals, lon0), lat_vals)))

    grid = hv.Overlay(lat_grid_lines + lon_grid_lines).opts(
        hv.opts.Curve(color="gray", alpha=0.3)
    )

    # Galactic plane
    galactic_plane = hv.Curve((lon_grid, np.zeros_like(lon_grid))).opts(
        color="yellow", line_width=2
    )

    # Beam trajectory
    l_coords, b_coords = compute_galactic_coords()

    if len(l_coords) > 0:
        trajectory = hv.Scatter((l_coords, b_coords, np.arange(len(l_coords)))).opts(
            cmap="viridis", color="Time", size=4
        )

        # Current position
        current_pos = hv.Points([(l_coords[-1], b_coords[-1])]).opts(
            color="red", size=10, alpha=0.8
        )

        return grid * galactic_plane * trajectory * current_pos

    return grid * galactic_plane


# ------------------------------------------------
# MAIN APPLICATION CLASS
# ------------------------------------------------


class MinihornScientificViewer:
    """Main scientific viewer application."""

    def __init__(self, file_path: str = DEFAULT_FILE):
        self.file_path = file_path
        self.setup_data()
        self.create_widgets()
        self.setup_streams()
        self.create_layout()

    def setup_data(self) -> None:
        """Initialize data structures."""
        global waterfall_buffer, freq_array, nchan, ds

        print(f"🔍 Inicializando viewer com arquivo: {self.file_path}")

        # Try to load dataset
        if Path(self.file_path).exists():
            print(f"✅ Arquivo encontrado: {self.file_path}")
            try:
                ds = xr.open_dataset(self.file_path, engine="h5netcdf")
                freq_array = ds.frequency.values
                nchan = len(freq_array)
                print(f"✅ Carregado dataset xarray com {nchan} canais")

                # Carregar dados reais em vez de zeros
                if "waterfall" in ds:
                    waterfall_data = ds.waterfall.values
                    n_time = min(waterfall_data.shape[0], BUFFER_LINES)
                    waterfall_buffer = waterfall_data[:n_time, :]
                    print(f"✅ Carregados {n_time} linhas de dados reais")
                else:
                    waterfall_buffer = np.zeros((BUFFER_LINES, nchan))
                    print("⚠️ Nenhum dado waterfall encontrado, usando zeros")

            except Exception as e:
                print(f"⚠️ Erro ao carregar xarray: {e}")
                # Fallback to h5py
                try:
                    with h5py.File(self.file_path, "r") as f:
                        freq_array = f["frequency"][:]
                        nchan = len(freq_array)
                        print(f"✅ Carregado HDF5 com {nchan} canais")

                        # Carregar dados reais
                        if "waterfall" in f:
                            waterfall_data = f["waterfall"][:]
                            n_time = min(waterfall_data.shape[0], BUFFER_LINES)
                            waterfall_buffer = waterfall_data[:n_time, :]
                            print(
                                f"✅ Carregados {n_time} linhas de dados reais do HDF5"
                            )
                        else:
                            waterfall_buffer = np.zeros((BUFFER_LINES, nchan))
                            print("⚠️ Nenhum dado waterfall encontrado no HDF5")

                except Exception as e2:
                    print(f"⚠️ Erro ao carregar HDF5: {e2}")
                    # Create default frequency array
                    nchan = 4096
                    freq_array = np.linspace(1400e6, 1500e6, nchan)
                    waterfall_buffer = np.zeros((BUFFER_LINES, nchan))
                    print(f"⚠️ Criando array de frequência padrão com {nchan} canais")
        else:
            # Create default frequency array
            nchan = 4096
            freq_array = np.linspace(1400e6, 1500e6, nchan)
            waterfall_buffer = np.zeros((BUFFER_LINES, nchan))
            print(
                f"⚠️ Arquivo não encontrado. Criando array de frequência padrão com {nchan} canais"
            )

        print(f"✅ Dados carregados com shape {waterfall_buffer.shape}")

    def create_widgets(self) -> None:
        """Create control widgets."""
        # File selection
        self.file_input = pn.widgets.FileInput(
            name="Load Data File", accept=".h5,.nc", multiple=False
        )
        self.file_input.param.watch(self.load_new_file, "value")

        # File info
        self.file_info = pn.pane.Markdown("**Current file:** None", width=300)

        # Processing controls
        self.baseline_toggle = pn.widgets.Checkbox(
            name="Baseline Subtract", value=False
        )

        self.smooth_slider = pn.widgets.IntSlider(
            name="Smoothing", start=0, end=5, value=0
        )

        self.dyn_slider = pn.widgets.RangeSlider(
            name="Dynamic Range", start=0, end=65535, value=(100, 2000), step=10
        )

        self.autoscale_btn = pn.widgets.Button(
            name="Auto Scale", button_type="primary", button_style="solid"
        )
        self.autoscale_btn.on_click(self.autoscale)

        # Refresh button
        self.refresh_btn = pn.widgets.Button(name="Refresh Data", button_type="default")
        self.refresh_btn.on_click(self.refresh_data)

        self.telemetry_pane = pn.pane.Markdown("### Telemetry\nNo data", width=300)

        # Painel de sumário dos dados
        self.summary_pane = pn.pane.Markdown(
            "### Data Summary\nNo data loaded", width=300
        )

    def setup_streams(self) -> None:
        """Setup HoloViews streams."""
        self.pointer = hv.streams.PointerXY(x=0, y=0)

    def autoscale(self, event=None) -> None:
        """Auto-scale dynamic range."""
        if waterfall_buffer is not None:
            low = np.percentile(waterfall_buffer, 5)
            high = np.percentile(waterfall_buffer, 95)
            self.dyn_slider.value = (int(low), int(high))

    def load_new_file(self, event=None) -> None:
        """Load a new data file."""
        if self.file_input.value is None:
            return

        # Salvar arquivo temporariamente
        import os
        import tempfile

        with tempfile.NamedTemporaryFile(suffix=".h5", delete=False) as tmp:
            tmp.write(self.file_input.value)
            tmp_path = tmp.name

        try:
            # Atualizar caminho do arquivo
            self.file_path = tmp_path

            # Recarregar dados
            self.setup_data()

            # Atualizar info do arquivo
            file_size = len(self.file_input.value) / 1024 / 1024  # MB
            self.file_info.object = f"**Current file:** {self.file_input.filename}\n**Size:** {file_size:.1f} MB"

            # Atualizar plots
            self.update_plots()

            print(f"✅ Arquivo carregado: {self.file_input.filename}")

        except Exception as e:
            print(f"❌ Erro ao carregar arquivo: {e}")
        finally:
            # Limpar arquivo temporário depois de um tempo
            import threading
            import time

            def cleanup_temp_file(path):
                time.sleep(5)  # Esperar 5 segundos
                try:
                    os.unlink(path)
                except:
                    pass

            threading.Thread(target=cleanup_temp_file, args=(tmp_path,)).start()

    def refresh_data(self, event=None) -> None:
        """Refresh data from current file."""
        print("🔄 Atualizando dados...")
        self.setup_data()
        self.update_plots()
        print("✅ Dados atualizados")

    def update_telemetry(self) -> None:
        """Update telemetry display."""
        if not ASTROPY_AVAILABLE:
            self.telemetry_pane.object = """
### Telemetry
**Astropy not available**

Frequency: **{:.2f} MHz**  
Channel: **{}**
""".format(
                self.pointer.x,
                np.argmin(np.abs(freq_array / 1e6 - self.pointer.x))
                if freq_array is not None
                else 0,
            )
            return

        alt, az, l, b = current_coordinates()

        freq_idx = (
            np.argmin(np.abs(freq_array / 1e6 - self.pointer.x))
            if freq_array is not None
            else 0
        )

        self.telemetry_pane.object = f"""
### Pointing

**Alt:** {alt:.2f}°  
**Az:** {az:.2f}°

### Galactic

**l:** {l:.2f}°  
**b:** {b:.2f}°

### Selection

**Frequency:** {self.pointer.x:.2f} MHz  
**Channel:** {freq_idx}
"""

    def update_summary(self) -> None:
        """Update data summary display."""
        if waterfall_buffer is None or freq_array is None:
            self.summary_pane.object = "### Data Summary\nNo data loaded"
            return

        # Estatísticas básicas
        n_time, n_freq = waterfall_buffer.shape
        data_min = waterfall_buffer.min()
        data_max = waterfall_buffer.max()
        data_mean = waterfall_buffer.mean()
        data_std = waterfall_buffer.std()

        # Informações de frequência
        freq_min = freq_array[0] / 1e6
        freq_max = freq_array[-1] / 1e6
        freq_res = (freq_array[1] - freq_array[0]) / 1e3  # kHz

        # Linha H I
        hi_freq = 1420.405751e6
        hi_idx = np.argmin(np.abs(freq_array - hi_freq))
        hi_strength = waterfall_buffer[:, hi_idx].mean() if n_time > 0 else 0

        self.summary_pane.object = f"""
### Data Summary

**File:** {Path(self.file_path).name}

**Dimensions:**
• Time: {n_time} samples
• Frequency: {n_freq} channels

**Frequency Range:**
• {freq_min:.1f} to {freq_max:.1f} MHz
• Resolution: {freq_res:.1f} kHz

**Statistics:**
• Min: {data_min:.1f}
• Max: {data_max:.1f}
• Mean: {data_mean:.1f} ± {data_std:.1f}

**H I Line (1420.4 MHz):**
• Channel: {hi_idx}
• Mean intensity: {hi_strength:.1f}
• SNR: {(hi_strength - data_mean) / data_std if data_std > 0 else 0:.1f}σ
"""

    def update_plots(self) -> None:
        """Update all plots."""
        # Read new data
        new_data = read_new_data(self.file_path)
        if new_data is not None:
            update_buffer(new_data)

        # Update plots
        self.waterfall_pane.object = create_waterfall_plot(self.dyn_slider.value)
        self.lightcurve_pane.object = create_lightcurve(self.pointer.x)
        self.spectrum_pane.object = create_spectrum(
            self.pointer.y, self.baseline_toggle.value, self.smooth_slider.value
        )
        self.average_pane.object = create_average_spectrum()
        self.galactic_pane.object = create_galactic_map()

        # Update telemetry and summary
        self.update_telemetry()
        self.update_summary()

    def create_layout(self) -> None:
        """Create the main layout."""
        # Create plot panes
        self.waterfall_pane = pn.pane.HoloViews(
            create_waterfall_plot(self.dyn_slider.value), linked_axes=False
        )

        self.lightcurve_pane = pn.pane.HoloViews(
            create_lightcurve(0), linked_axes=False
        )

        self.spectrum_pane = pn.pane.HoloViews(
            create_spectrum(0, False, 0), linked_axes=False
        )

        self.average_pane = pn.pane.HoloViews(
            create_average_spectrum(), linked_axes=False
        )

        self.galactic_pane = pn.pane.HoloViews(create_galactic_map(), linked_axes=False)

        # Link pointer stream to waterfall
        self.pointer.source = self.waterfall_pane.object

        # Controls panel
        controls = pn.Row(
            self.baseline_toggle,
            self.smooth_slider,
            self.dyn_slider,
            self.autoscale_btn,
        )

        # Controls panel
        controls_panel = pn.Column(
            "### 📁 Data Loading",
            self.file_input,
            self.file_info,
            pn.Row(self.refresh_btn, self.autoscale_btn),
            "### ⚙️ Processing",
            self.baseline_toggle,
            self.smooth_slider,
            self.dyn_slider,
            width=350,
        )

        # Main layout with improved organization
        self.layout = pn.Column(
            "# 🛰️ Minihorn Scientific Viewer",
            "**BINGO Collaboration - 2026**",
            pn.Row(
                controls_panel,
                pn.Column(
                    "### 🌊 Waterfall Plot",
                    self.waterfall_pane,
                    "### 📡 Spectrum & Light Curve",
                    pn.Row(
                        pn.Column("#### Light Curve", self.lightcurve_pane),
                        pn.Column("#### Spectrum", self.spectrum_pane),
                    ),
                    "### 📶 Average Spectrum",
                    self.average_pane,
                    "### 🗺️ Galactic Map",
                    self.galactic_pane,
                ),
                pn.Column(
                    "### 📈 Data Summary",
                    self.summary_pane,
                    "### 🎯 Telemetry",
                    self.telemetry_pane,
                    width=300,
                ),
            ),
            css_classes=["minihorn-viewer"],
        )

        # Setup periodic callback - usando pn.depends para atualização
        # O callback periódico será configurado quando o app for servido


def create_app(file_path: str = DEFAULT_FILE) -> pn.Column:
    """Create the Panel application."""
    viewer = MinihornScientificViewer(file_path)

    # Configurar callback periódico quando o app for servido
    def setup_periodic_callback():
        if hasattr(pn.state, "add_periodic_callback"):
            pn.state.add_periodic_callback(viewer.update_plots, 200)

    # Adicionar callback de inicialização
    viewer.layout.param.watch(lambda event: setup_periodic_callback(), "objects")

    return viewer.layout


def main() -> None:
    """Main entry point for the viewer."""
    parser = argparse.ArgumentParser(
        description="Minihorn Scientific Viewer",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  minihorn-viewer                           # Default spectrometer.h5
  minihorn-viewer --file data.h5           # Custom file
  minihorn-viewer --port 5007              # Custom port
  
Desenvolvido pela BINGO Collaboration - 2026
        """,
    )

    parser.add_argument(
        "--file", "-f", default=DEFAULT_FILE, help="HDF5 file to visualize"
    )

    parser.add_argument(
        "--port", "-p", type=int, default=5006, help="Port for Panel server"
    )

    parser.add_argument("--show", action="store_true", help="Auto-open browser")

    args = parser.parse_args()

    print(f"""
🛰️ Minihorn Scientific Viewer
BINGO Collaboration - 2026

File: {args.file}
Port: {args.port}
URL: http://localhost:{args.port}/
    """)

    # Create and serve the app
    app = create_app(args.file)
    app.servable()

    pn.serve(app, port=args.port, show=args.show, title="Minihorn Scientific Viewer")


if __name__ == "__main__":
    main()
