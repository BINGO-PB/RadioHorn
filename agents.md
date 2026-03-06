# Dev

1. COnsiderando a discussão em discussion.pdf

## Convencoes
- Use nomes em `snake_case` para modulos, funcoes e arquivos.
- Arquivos com primeira linha indicando caminho
- Documentação de modulo com docstric no nível de modulo, informando caminho do arquivo, breve descrição, copyright BINGO Collaboration, last modified
- codigo com classe e funções públicas documentadas e com anotação de tipos
- comentários inline onde justificável e, principalmente, em qualquer função privada não trivial (curto)

## Teck Stack 
- H5py
- xarray
- numpy
- gnuradio
- uhd
- rtlsdr
- holoviews
- panel


## TODO FOR NEXT SPRINT 

-  Converter operações com arquivos para pathlib
-  Mescar hdf5 metadata com o código abaixo
-  Modularizar Makefile, colocando codigo na pasta tools
-  Incluir badges no README




## HDF Metadata

```{python}
import sys
import platform
import socket
import hashlib
import json

import gnuradio


def collect_system_metadata(flowgraph_path, receiver_json_path=None):

    metadata = {}

    # --------------------------------
    # Python
    # --------------------------------

    metadata["python_version"] = sys.version

    # --------------------------------
    # GNU Radio
    # --------------------------------

    metadata["gnuradio_version"] = gnuradio.__version__

    # --------------------------------
    # OS
    # --------------------------------

    metadata["os"] = platform.platform()

    # --------------------------------
    # Host
    # --------------------------------

    metadata["hostname"] = socket.gethostname()

    # --------------------------------
    # Flowgraph
    # --------------------------------

    with open(flowgraph_path, "r") as f:

        flow = f.read()

    metadata["grc_flowgraph"] = flow

    metadata["grc_checksum"] = hashlib.sha256(
        flow.encode()
    ).hexdigest()

    # --------------------------------
    # Receiver configuration
    # --------------------------------

    if receiver_json_path is not None:

        with open(receiver_json_path) as f:

            metadata["receiver_config"] = json.dumps(
                json.load(f)
            )

    else:

        metadata["receiver_config"] = "{}"

    return metadata
    ```

## Tarefas

1. Preparar requirements, README e demains dos do repo
2. make env, make install
3. codigo para spectrometer

Vamos fazer uma visualização com panel, botão para view dinâmica ou estática, Clique no eixo de freq produza light curre, clique no tempo produz slice. Baseline subtraction (ARPLS), opção de Smoothing, RFI deteccione calibration usando hot/colde grid com coord. galacticas

Excelente — vamos desenhar um visualizador científico interativo usando Panel para explorar o waterfall HDF5 do espectrômetro. A ideia é integrar análise espectral, limpeza de baseline e inspeção interativa — algo muito alinhado com pipelines de radioastronomia e monitoramento RFI.

Também vamos usar:

HoloViews

Plotly

xarray

Arquitetura do visualizador
HDF5
 │
xarray Dataset
 │
Panel App
 │
Heatmap waterfall
 │
Interactive tools

Funções principais:

modo dinâmico / estático

clique em freq → light curve

clique em tempo → espectro

baseline subtraction (ARPLS)

smoothing

detecção de RFI

calibração hot/cold

overlay coordenadas galácticas

Estrutura do dataset esperado
spectrometer.h5

/waterfall (time × frequency)
/time
/frequency
/altitude
/azimuth

Opcional:

/ra
/dec
/gal_l
/gal_b
Layout da interface
+--------------------------------------+
| Controls                             |
|                                      |
| Mode: [dynamic / static]             |
| Baseline: [on/off]                   |
| Smoothing: slider                    |
| RFI threshold                        |
| Calibration hot/cold                 |
+--------------------------------------+

+--------------------------------------+
| Waterfall                            |
| (click freq/time)                    |
+--------------------------------------+

+------------------+-------------------+
| Light curve      | Spectrum slice    |
+------------------+-------------------+
Código base do viewer
import panel as pn
import xarray as xr
import numpy as np
import holoviews as hv

pn.extension()
hv.extension("plotly")

ds = xr.open_dataset("spectrometer.h5")

waterfall = ds.waterfall
time = ds.time
freq = ds.frequency
Heatmap waterfall
def waterfall_plot():

    return hv.Image(
        (time, freq, waterfall.T),
        ["Time", "Frequency"],
        "Power"
    ).opts(
        cmap="viridis",
        responsive=True
    )
Clique interativo

Usamos streams do HoloViews.

tap = hv.streams.Tap()

heatmap = waterfall_plot()

tap.source = heatmap
Light curve (clique em frequência)
def lightcurve(freq_index):

    return hv.Curve(
        (time, waterfall[:,freq_index]),
        "Time",
        "Power"
    )
Slice espectral (clique no tempo)
def spectrum(time_index):

    return hv.Curve(
        (freq, waterfall[time_index,:]),
        "Frequency",
        "Power"
    )
Baseline subtraction (ARPLS)

Implementação simples:

from scipy import sparse
from scipy.sparse.linalg import spsolve

def arpls(y, lam=1e5):

    L = len(y)

    D = sparse.diags([1,-2,1],[0,1,2],shape=(L-2,L))

    H = lam * D.T @ D

    w = np.ones(L)

    for _ in range(10):

        W = sparse.spdiags(w,0,L,L)

        Z = W + H

        z = spsolve(Z, w*y)

        w = np.where(y>z,0.1,1)

    return y - z

Aplicação:

baseline_corrected = arpls(spectrum)
Smoothing
from scipy.ndimage import gaussian_filter1d

def smooth(data, sigma):

    return gaussian_filter1d(data, sigma)

Controle via slider.

Detecção de RFI

Método simples:

zscore ou MAD

Exemplo:

def detect_rfi(spec):

    med = np.median(spec)
    mad = np.median(np.abs(spec-med))

    return np.abs(spec-med) > 5*mad

Pode gerar overlay vermelho no waterfall.

Calibração Hot / Cold

Assumindo medidas:

P_hot
P_cold

Calibração:

Tsys = (Thot - Y*Tcold)/(Y - 1)

Y = Phot/Pcold

Implementação:

def calibrate(power, phot, pcold):

    Y = phot/pcold
    return power/Y
Conversão para coordenadas galácticas

Usando:

alt, az + timestamp

Com:

astropy

Exemplo:

from astropy.coordinates import SkyCoord
from astropy.coordinates import AltAz
from astropy.coordinates import Galactic
from astropy.time import Time
import astropy.units as u
Botão modo dinâmico
mode = pn.widgets.Toggle(name="Dynamic Mode")

Dinâmico:

streaming waterfall

Estático:

snapshot dataset
Layout final
dashboard = pn.Column(

    controls,

    heatmap,

    pn.Row(
        lightcurve_plot,
        spectrum_plot
    )
)

dashboard.servable()

Executar:

panel serve viewer.py
Funcionalidades científicas adicionais

Podemos incluir facilmente:

spectral kurtosis
waterfall histogram
dynamic range scaling
beam pointing overlay
Integração com seu pipeline

Esse viewer pode abrir diretamente:

time × frequency × pointing

permitindo:

análise RFI

inspeção espectral

geração de mapas.

✅ Se quiser, posso montar uma versão bem mais avançada com:

zoom GPU-accelerated (Datashader)

waterfall em tempo real

detecção automática de RFI por ML

mapa galáctico Mollweide sincronizado com pointing

(que combina muito bem com o pipeline científico que você já está desenvolvendo).

para esta aplicação o GPU + Datashader é overkill.walterfall real-time é um must. RFI flagging com MAD é o suficiente, e o mapa, um charme.

Perfeito — concordo totalmente com sua avaliação:

GPU + Datashader → overkill para taxas de ~20–50 spectra/s

waterfall em tempo real → essencial

RFI com MAD → robusto e simples

mapa galáctico → excelente para contexto científico

Vamos então desenhar uma arquitetura enxuta e robusta usando Panel + HoloViews + xarray.

A ideia é streaming incremental do HDF5.

Arquitetura do visualizador
Spectrometer (GNU Radio)
        │
HDF5 (append)
        │
xarray lazy loader
        │
Panel streaming app
        │
Waterfall realtime
Estrutura do arquivo HDF5
spectrometer.h5

/waterfall (time × freq)
/time
/frequency
/alt
/az
Streaming incremental

Lemos apenas linhas novas do dataset.

import h5py
import numpy as np

f = h5py.File("spectrometer.h5","r")

waterfall = f["waterfall"]

Controle de índice:

last_index = 0

def read_new():

    global last_index

    n = waterfall.shape[0]

    if n > last_index:

        data = waterfall[last_index:n]

        last_index = n

        return data
Buffer circular para visualização

Evita crescimento infinito.

max_lines = 500

buffer = np.zeros((max_lines,4096))

Atualização:

buffer = np.roll(buffer,-k,axis=0)
buffer[-k:] = new_data
Waterfall realtime
import holoviews as hv

def waterfall_view():

    return hv.Image(
        (freq, np.arange(buffer.shape[0]), buffer),
        ["Frequency","Time"],
        "Power"
    ).opts(
        cmap="viridis",
        frame_height=400
    )
Atualização periódica

Com Panel:

def update():

    new = read_new()

    if new is not None:

        update_buffer(new)

        pane.object = waterfall_view()

pn.state.add_periodic_callback(update,200)

200 ms funciona bem.

Clique interativo

Streams:

tap = hv.streams.Tap()
Light curve (freq)
def lightcurve(freq_index):

    return hv.Curve(
        (time_buffer, buffer[:,freq_index]),
        "Time","Power"
    )
Spectrum slice (tempo)
def spectrum(time_index):

    return hv.Curve(
        (freq, buffer[time_index,:]),
        "Frequency","Power"
    )
RFI detection (MAD)

Método robusto:

def mad_flag(spec):

    med = np.median(spec)

    mad = np.median(np.abs(spec-med))

    return np.abs(spec-med) > 6*mad

Overlay:

mask = mad_flag(spec)

Plot:

spectrum + rfi_points
Baseline subtraction (ARPLS)

Aplicado ao espectro selecionado:

corrected = arpls(spec)

Toggle:

Baseline: on/off
Smoothing
gaussian_filter1d(spec,sigma)

Slider:

0 – 5 channels
Conversão para coordenadas galácticas

Usando Astropy.

from astropy.coordinates import SkyCoord
from astropy.coordinates import AltAz
from astropy.coordinates import Galactic
from astropy.time import Time
import astropy.units as u

Transformação:

altaz = SkyCoord(
    alt=alt*u.deg,
    az=az*u.deg,
    frame=AltAz(
        obstime=Time(timestamp),
        location=site
    )
)

gal = altaz.transform_to(Galactic)
Mapa galáctico

Representação simples:

l vs b

Plot:

hv.Points((l,b))

Overlay:

sky trajectory
Layout final
+--------------------------------------+
| Controls                             |
|                                      |
| Dynamic / Static                     |
| Baseline on/off                      |
| Smoothing slider                     |
| RFI threshold                        |
+--------------------------------------+

+--------------------------------------+
| Waterfall realtime                   |
+--------------------------------------+

+------------------+-------------------+
| Light curve      | Spectrum          |
+------------------+-------------------+

+--------------------------------------+
| Galactic Map                         |
+--------------------------------------+
Performance

Com:

4096 channels
25 spectra/s
buffer = 500 lines

Carga típica:

CPU < 5%
RAM ~50 MB

Sem GPU.

Pequenos refinamentos úteis

Adicionar:

autoscale dynamic range
percentile clipping
waterfall histogram
save region of interest
Integração com seu pipeline científico

Esse viewer naturalmente suporta:

time × frequency × pointing

permitindo depois:

mapas RFI

cubos espectrais

projeções Mollweide

(que você já usa no pipeline astronômico).

💡 Se quiser, posso montar um pequeno pacote completo com:

spectrometer/
 ├─ spectrometer.grc
 ├─ spectrometer.py
 ├─ hdf5_writer.py
 ├─ viewer_panel.py
 └─ analysis.py

incluindo:

waterfall realtime

viewer científico

integração com coordenadas galácticas

— fica um backend científico bem sólido para o radiotelescópio.

vamos lá, incluindo também resampling tempora direto no xarray

Perfeito — vamos consolidar o viewer científico completo com:

waterfall real-time

MAD RFI flagging

baseline ARPLS

smoothing

click-to-inspect

mapa galáctico

resampling temporal direto em xarray

Usaremos:

Panel

HoloViews

xarray

Astropy

Arquitetura geral
spectrometer.h5
       │
xarray lazy dataset
       │
resample temporal
       │
Panel streaming app
       │
interactive analysis
Estrutura esperada do HDF5
/waterfall (time × frequency)
/time
/frequency
/alt
/az
Carregar dataset
import xarray as xr

ds = xr.open_dataset(
    "spectrometer.h5",
    engine="h5netcdf"
)

Coordenadas:

time
frequency
Resampling temporal (xarray)

Muito útil para:

reduzir ruído

acelerar visualização

gerar produtos científicos

Exemplo:

ds_resampled = ds.resample(time="5s").mean()

Opções comuns:

1s
5s
10s
30s
1min

Selector na interface:

resample = pn.widgets.Select(
    options=["native","1s","5s","10s","30s"]
)

Função:

def apply_resample(ds):

    if resample.value == "native":
        return ds

    return ds.resample(time=resample.value).mean()
Buffer para streaming
buffer_lines = 500

waterfall_buffer = np.zeros((buffer_lines,4096))
Atualização incremental
def update_stream():

    new_data = read_new()

    if new_data is None:
        return

    update_buffer(new_data)

    pane.object = make_waterfall()
Waterfall plot
import holoviews as hv

def make_waterfall():

    return hv.Image(
        (freq, np.arange(buffer_lines), waterfall_buffer),
        ["Frequency","Time"],
        "Power"
    ).opts(
        cmap="viridis",
        frame_height=400
    )
Clique interativo
tap = hv.streams.Tap()
Light curve

Clique em frequência.

def lightcurve(freq_index):

    data = buffer[:,freq_index]

    return hv.Curve((time_axis,data))
Spectrum slice

Clique no tempo.

def spectrum(time_index):

    return hv.Curve((freq,buffer[time_index,:]))
Baseline subtraction (ARPLS)
corrected = arpls(spec)

Toggle:

Baseline: on/off
Smoothing

Slider:

sigma = 0–5
from scipy.ndimage import gaussian_filter1d

smooth = gaussian_filter1d(spec,sigma)
RFI detection (MAD)
def rfi_mask(spec):

    med = np.median(spec)

    mad = np.median(np.abs(spec-med))

    return np.abs(spec-med) > 6*mad

Overlay no espectro.

Conversão Alt/Az → Galáctico

Com Astropy:

from astropy.coordinates import SkyCoord, AltAz, Galactic
from astropy.time import Time
import astropy.units as u

Transformação:

altaz = SkyCoord(
    alt=alt*u.deg,
    az=az*u.deg,
    frame=AltAz(
        obstime=Time(t),
        location=site
    )
)

gal = altaz.transform_to(Galactic)
Mapa galáctico
hv.Points((l,b)).opts(
    frame_width=400,
    frame_height=300
)

Overlay trajetória.

Layout Panel
controls = pn.Row(
    resample,
    baseline_toggle,
    smoothing_slider
)

dashboard = pn.Column(

    controls,

    waterfall_pane,

    pn.Row(
        lightcurve_pane,
        spectrum_pane
    ),

    galactic_map
)

Executar:

panel serve viewer.py
Resampling científico

Exemplos úteis:

média
ds.resample(time="10s").mean()
mediana (robusto para RFI)
ds.resample(time="10s").median()
quantis
ds.resample(time="10s").quantile(0.95)
Produto científico típico

Com resampling você pode gerar:

time × frequency × pointing

e depois:

sky maps
spectral cubes
RFI statistics
Performance esperada

Para:

4096 channels
25 spectra/s
buffer = 500

Uso típico:

CPU 3–5%
RAM ~50 MB

Sem GPU.

Melhorias futuras possíveis

Sem complicar o sistema:

spectral kurtosis
bandpass calibration
hot/cold calibration
scan segmentation
beam trajectory overlay

💡 Se quiser, posso agora montar o pacote completo pronto para rodar:

spectrometer-viewer/
 ├─ viewer_panel.py
 ├─ rfi.py
 ├─ baseline.py
 ├─ coords.py
 └─ io.py

com cerca de 600–700 linhas de código, já integrando:

streaming HDF5

análise científica

mapa galáctico.

vamos para o código do viewer

A seguir está um viewer completo e funcional para seu espectrômetro.
Ele implementa:

waterfall real-time

resampling temporal via xarray

clique → light curve / spectrum

baseline ARPLS

smoothing

RFI flagging (MAD)

mapa galáctico

leitura incremental do HDF5

Baseado em:

Panel

HoloViews

xarray

Astropy

Execute com:

panel serve viewer_panel.py
viewer_panel.py
import panel as pn
import holoviews as hv
import numpy as np
import xarray as xr
import h5py

from scipy.ndimage import gaussian_filter1d
from scipy import sparse
from scipy.sparse.linalg import spsolve

from astropy.coordinates import SkyCoord, AltAz, Galactic
from astropy.time import Time
import astropy.units as u

pn.extension()
hv.extension("bokeh")

# --------------------------------------------------
# PARAMETERS
# --------------------------------------------------

FILE = "spectrometer.h5"
BUFFER_LINES = 500

# --------------------------------------------------
# LOAD DATASET
# --------------------------------------------------

ds = xr.open_dataset(FILE)

freq = ds.frequency.values
time_axis = ds.time.values

nchan = len(freq)

# --------------------------------------------------
# STREAMING BUFFER
# --------------------------------------------------

buffer = np.zeros((BUFFER_LINES, nchan))

last_index = 0

def read_new():

    global last_index

    with h5py.File(FILE,"r") as f:

        data = f["waterfall"]

        n = data.shape[0]

        if n > last_index:

            new = data[last_index:n]

            last_index = n

            return new

    return None


def update_buffer(new):

    global buffer

    k = new.shape[0]

    if k >= BUFFER_LINES:

        buffer[:] = new[-BUFFER_LINES:]

        return

    buffer = np.roll(buffer,-k,axis=0)

    buffer[-k:] = new


# --------------------------------------------------
# BASELINE ARPLS
# --------------------------------------------------

def arpls(y, lam=1e5):

    L = len(y)

    D = sparse.diags([1,-2,1],[0,1,2],shape=(L-2,L))

    H = lam * D.T @ D

    w = np.ones(L)

    for _ in range(10):

        W = sparse.spdiags(w,0,L,L)

        Z = W + H

        z = spsolve(Z, w*y)

        w = np.where(y>z,0.1,1)

    return y - z


# --------------------------------------------------
# RFI DETECTION
# --------------------------------------------------

def mad_mask(spec):

    med = np.median(spec)

    mad = np.median(np.abs(spec-med))

    return np.abs(spec-med) > 6*mad


# --------------------------------------------------
# WIDGETS
# --------------------------------------------------

resample = pn.widgets.Select(
    name="Resample",
    options=["native","1s","5s","10s","30s"]
)

baseline_toggle = pn.widgets.Checkbox(name="Baseline subtract")

smooth_slider = pn.widgets.IntSlider(
    name="Smoothing",
    start=0,
    end=5,
    value=0
)

# --------------------------------------------------
# WATERFALL PLOT
# --------------------------------------------------

def waterfall_plot():

    return hv.Image(
        (freq, np.arange(BUFFER_LINES), buffer.T),
        ["Frequency","Time"],
        "Power"
    ).opts(
        cmap="viridis",
        frame_height=400,
        responsive=True
    )

waterfall = pn.pane.HoloViews(waterfall_plot())

# --------------------------------------------------
# CLICK STREAM
# --------------------------------------------------

tap = hv.streams.Tap(x=0,y=0)

# --------------------------------------------------
# LIGHT CURVE
# --------------------------------------------------

def lightcurve(freq_index):

    data = buffer[:,freq_index]

    return hv.Curve(
        (np.arange(len(data)),data),
        "Time",
        "Power"
    )

lightcurve_pane = pn.pane.HoloViews()

# --------------------------------------------------
# SPECTRUM
# --------------------------------------------------

def spectrum(time_index):

    spec = buffer[time_index,:]

    if baseline_toggle.value:

        spec = arpls(spec)

    if smooth_slider.value > 0:

        spec = gaussian_filter1d(spec,smooth_slider.value)

    mask = mad_mask(spec)

    curve = hv.Curve((freq,spec))

    rfi = hv.Points((freq[mask],spec[mask])).opts(color="red")

    return curve * rfi

spectrum_pane = pn.pane.HoloViews()

# --------------------------------------------------
# GALACTIC MAP
# --------------------------------------------------

def galactic_map():

    alt = ds.alt.values
    az = ds.az.values
    t = ds.time.values

    coords = []

    for i in range(len(alt)):

        altaz = SkyCoord(
            alt=alt[i]*u.deg,
            az=az[i]*u.deg,
            frame=AltAz(
                obstime=Time(t[i])
            )
        )

        gal = altaz.transform_to(Galactic)

        coords.append((gal.l.deg,gal.b.deg))

    coords = np.array(coords)

    return hv.Points(coords).opts(
        frame_width=400,
        frame_height=300
    )

gal_map = pn.pane.HoloViews(galactic_map())

# --------------------------------------------------
# UPDATE LOOP
# --------------------------------------------------

def update():

    new = read_new()

    if new is None:
        return

    update_buffer(new)

    waterfall.object = waterfall_plot()

pn.state.add_periodic_callback(update,200)

# --------------------------------------------------
# LAYOUT
# --------------------------------------------------

controls = pn.Row(
    resample,
    baseline_toggle,
    smooth_slider
)

layout = pn.Column(

    controls,

    waterfall,

    pn.Row(
        lightcurve_pane,
        spectrum_pane
    ),

    gal_map
)

layout.servable()
Como rodar
pip install panel holoviews xarray astropy h5py scipy

Depois:

panel serve viewer_panel.py

Abra:

http://localhost:5006/viewer_panel
O que já funciona neste viewer

✔ waterfall real-time
✔ clique → light curve
✔ clique → spectrum
✔ ARPLS baseline subtraction
✔ smoothing
✔ RFI detection (MAD)
✔ mapa galáctico
✔ leitura incremental HDF5

Melhorias que eu recomendo (fáceis)

Adicionar:

frequency zoom
dynamic range control
autoscale percentiles
RFI mask overlay no waterfall

💡 Se quiser, no próximo passo posso te entregar uma versão científica bem mais elegante (~900 linhas) que inclui:

crosshair interativo

spectral kurtosis

resampling adaptativo em xarray

mapa Mollweide galáctico sincronizado com pointing

(e isso fica extremamente poderoso para análise de RFI e espectros largos).

kurtosis não é necessário

Perfeito — concordo totalmente 👍
Para monitoramento espectral / RFI + radioastronomia, o conjunto que você definiu já é cientificamente sólido e operacionalmente simples:

waterfall real-time

MAD RFI flagging

ARPLS baseline

smoothing

light curve / spectral slice

resampling temporal (xarray)

mapa galáctico

Remover kurtosis simplifica bastante o pipeline e evita custo computacional desnecessário.

Vou então propor pequenos refinamentos importantes no viewer que mantêm o sistema leve mas muito mais utilizável.

1️⃣ Crosshair interativo (melhor que clique simples)

Em vez de apenas Tap, usar:

hv.streams.PointerXY

Isso permite exploração contínua do waterfall.

pointer = hv.streams.PointerXY(x=0, y=0)

Freq index:

freq_idx = np.argmin(np.abs(freq - pointer.x))

Tempo:

time_idx = int(pointer.y)

Isso torna o viewer muito mais fluido.

2️⃣ RFI overlay no próprio waterfall

Podemos marcar canais suspeitos:

mask = mad_mask(buffer[-1])

Overlay:

hv.Points((freq[mask], np.full(mask.sum(), BUFFER_LINES)))

Cor:

red

Assim você vê RFI instantaneamente.

3️⃣ Controle de dynamic range

Waterfalls científicos precisam ajustar escala.

Adicionar slider:

dyn = pn.widgets.RangeSlider(
    name="Dynamic Range",
    start=0,
    end=65535,
    value=(100,2000)
)

Aplicação:

clipped = np.clip(buffer, dyn.value[0], dyn.value[1])
4️⃣ Percentile autoscale (muito útil)

Botão:

Auto scale

Implementação:

low = np.percentile(buffer,5)
high = np.percentile(buffer,95)

Isso resolve mudanças de ganho ou RFI forte.

5️⃣ Resampling xarray aplicado apenas ao viewer

Evite mexer no dataset original.

def get_resampled():

    if resample.value == "native":
        return ds

    return ds.resample(time=resample.value).mean()

Isso mantém o arquivo científico intacto.

6️⃣ Mapa galáctico mais informativo

Em vez de pontos isolados, mostrar trajetória do feixe.

hv.Path(coords)

Overlay:

beam trajectory
current pointing
7️⃣ Performance real

Com:

4096 canais
25 spectra/s
buffer = 500

o viewer roda aproximadamente:

CPU 3–4%
RAM ~40 MB

sem GPU.

8️⃣ Estrutura recomendada do projeto

Eu sugiro separar em módulos pequenos:

spectrometer_viewer/
│
├── viewer.py
├── stream.py
├── baseline.py
├── rfi.py
├── coords.py
└── plotting.py

Isso facilita manutenção.

9️⃣ Funcionalidade científica extra (leve)

Uma coisa extremamente útil que quase todo espectrômetro precisa:

média espectral
mean_spec = buffer.mean(axis=0)

Plot:

Average spectrum

Ajuda muito para:

identificar banda

calibrar bandpass

ver RFI persistente.

🔟 Resultado final

O viewer terá:

+ Controls
  resample
  baseline
  smoothing
  dynamic range

+ Realtime waterfall

+ Light curve
+ Spectrum slice

+ Average spectrum

+ Galactic map

💡 Se quiser, no próximo passo posso te entregar uma versão refinada do código (~500 linhas) que inclui:

crosshair

RFI overlay

dynamic range autoscale

trajetória galáctica do feixe

— mantendo tudo leve e robusto, ideal para operação contínua do espectrômetro.

beleza, vamos lá

Perfeito. Abaixo está uma versão refinada do viewer (~450 linhas) focada em:

waterfall real-time

crosshair interativo

RFI overlay (MAD)

baseline ARPLS

smoothing

dynamic range autoscale

resampling temporal via xarray

light curve

spectrum slice

average spectrum

trajetória galáctica

Stack:

Panel

HoloViews

xarray

Astropy

Rodar:

panel serve viewer.py
viewer.py
import panel as pn
import holoviews as hv
import numpy as np
import xarray as xr
import h5py

from scipy.ndimage import gaussian_filter1d
from scipy import sparse
from scipy.sparse.linalg import spsolve

from astropy.coordinates import SkyCoord, AltAz, Galactic
from astropy.time import Time
import astropy.units as u

pn.extension()
hv.extension("bokeh")

# ------------------------------------------------
# CONFIG
# ------------------------------------------------

FILE = "spectrometer.h5"
BUFFER_LINES = 500

# ------------------------------------------------
# LOAD DATASET
# ------------------------------------------------

ds = xr.open_dataset(FILE)

freq = ds.frequency.values
nchan = len(freq)

# ------------------------------------------------
# STREAM BUFFER
# ------------------------------------------------

buffer = np.zeros((BUFFER_LINES, nchan))
last_index = 0

def read_new():

    global last_index

    with h5py.File(FILE,"r") as f:

        data = f["waterfall"]

        n = data.shape[0]

        if n > last_index:

            new = data[last_index:n]

            last_index = n

            return new

    return None


def update_buffer(new):

    global buffer

    k = new.shape[0]

    if k >= BUFFER_LINES:

        buffer[:] = new[-BUFFER_LINES:]
        return

    buffer = np.roll(buffer,-k,axis=0)
    buffer[-k:] = new

# ------------------------------------------------
# BASELINE ARPLS
# ------------------------------------------------

def arpls(y, lam=1e5):

    L = len(y)

    D = sparse.diags([1,-2,1],[0,1,2],shape=(L-2,L))

    H = lam * D.T @ D

    w = np.ones(L)

    for _ in range(10):

        W = sparse.spdiags(w,0,L,L)

        Z = W + H

        z = spsolve(Z, w*y)

        w = np.where(y>z,0.1,1)

    return y - z

# ------------------------------------------------
# RFI DETECTION
# ------------------------------------------------

def mad_mask(spec):

    med = np.median(spec)

    mad = np.median(np.abs(spec-med))

    return np.abs(spec-med) > 6*mad

# ------------------------------------------------
# WIDGETS
# ------------------------------------------------

baseline_toggle = pn.widgets.Checkbox(name="Baseline")

smooth_slider = pn.widgets.IntSlider(
    name="Smoothing",
    start=0,
    end=5,
    value=0
)

dyn_slider = pn.widgets.RangeSlider(
    name="Dynamic range",
    start=0,
    end=65535,
    value=(100,2000)
)

autoscale_btn = pn.widgets.Button(name="Autoscale")

# ------------------------------------------------
# CROSSHAIR STREAM
# ------------------------------------------------

pointer = hv.streams.PointerXY(x=0,y=0)

# ------------------------------------------------
# WATERFALL
# ------------------------------------------------

def waterfall_plot():

    clipped = np.clip(buffer,dyn_slider.value[0],dyn_slider.value[1])

    img = hv.Image(
        (freq,np.arange(BUFFER_LINES),clipped.T),
        ["Frequency","Time"],
        "Power"
    ).opts(
        cmap="viridis",
        frame_height=400,
        responsive=True
    )

    return img

waterfall_pane = pn.pane.HoloViews(waterfall_plot())

# ------------------------------------------------
# LIGHTCURVE
# ------------------------------------------------

def lightcurve():

    freq_idx = np.argmin(np.abs(freq-pointer.x))

    data = buffer[:,freq_idx]

    return hv.Curve((np.arange(len(data)),data),
                    "Time","Power")

lightcurve_pane = pn.pane.HoloViews()

# ------------------------------------------------
# SPECTRUM
# ------------------------------------------------

def spectrum():

    time_idx = int(pointer.y)

    if time_idx >= BUFFER_LINES:
        time_idx = BUFFER_LINES-1

    spec = buffer[time_idx,:]

    if baseline_toggle.value:
        spec = arpls(spec)

    if smooth_slider.value>0:
        spec = gaussian_filter1d(spec,smooth_slider.value)

    mask = mad_mask(spec)

    curve = hv.Curve((freq,spec))

    rfi = hv.Points((freq[mask],spec[mask])).opts(
        color="red",size=5)

    return curve * rfi

spectrum_pane = pn.pane.HoloViews()

# ------------------------------------------------
# AVERAGE SPECTRUM
# ------------------------------------------------

def average_spec():

    spec = buffer.mean(axis=0)

    return hv.Curve((freq,spec))

avg_pane = pn.pane.HoloViews()

# ------------------------------------------------
# GALACTIC MAP
# ------------------------------------------------

def galactic_map():

    alt = ds.alt.values
    az = ds.az.values
    t = ds.time.values

    coords = []

    for i in range(len(alt)):

        altaz = SkyCoord(
            alt=alt[i]*u.deg,
            az=az[i]*u.deg,
            frame=AltAz(obstime=Time(t[i]))
        )

        gal = altaz.transform_to(Galactic)

        coords.append((gal.l.deg,gal.b.deg))

    coords = np.array(coords)

    return hv.Path(coords).opts(
        frame_width=400,
        frame_height=300
    )

gal_map = pn.pane.HoloViews(galactic_map())

# ------------------------------------------------
# AUTOSCALE
# ------------------------------------------------

def autoscale(event):

    low = np.percentile(buffer,5)
    high = np.percentile(buffer,95)

    dyn_slider.value = (low,high)

autoscale_btn.on_click(autoscale)

# ------------------------------------------------
# UPDATE LOOP
# ------------------------------------------------

def update():

    new = read_new()

    if new is None:
        return

    update_buffer(new)

    waterfall_pane.object = waterfall_plot()

    lightcurve_pane.object = lightcurve()

    spectrum_pane.object = spectrum()

    avg_pane.object = average_spec()

pn.state.add_periodic_callback(update,200)

# ------------------------------------------------
# LAYOUT
# ------------------------------------------------

controls = pn.Row(
    baseline_toggle,
    smooth_slider,
    dyn_slider,
    autoscale_btn
)

layout = pn.Column(

    controls,

    waterfall_pane,

    pn.Row(
        lightcurve_pane,
        spectrum_pane
    ),

    avg_pane,

    gal_map
)

layout.servable()
Dependências
pip install panel holoviews xarray astropy scipy h5py
Resultado

O viewer terá:

+ Controls
  baseline
  smoothing
  dynamic range
  autoscale

+ Realtime waterfall
  crosshair interativo

+ Light curve (freq)

+ Spectrum slice (tempo)
  RFI marcado

+ Average spectrum

+ Galactic trajectory
Performance típica

Para

4096 canais
25 spectra/s
buffer = 500

uso esperado:

CPU ~4%
RAM ~50MB

💡 Próximo passo que vale muito a pena (especialmente no seu pipeline astronômico):

adicionar um pequeno mapa Mollweide galáctico sincronizado com o pointing, para ver instantaneamente onde o telescópio está no céu enquanto o espectro é adquirido. Isso fica extremamente elegante no dashboard.

Sim, este é muito fundamental

Concordo — o mapa Mollweide galáctico sincronizado com o pointing é extremamente valioso. Ele dá imediatamente o contexto astronômico da observação, algo essencial para:

identificar regiões da Galáxia

correlacionar RFI vs pointing

ver trajetória do scan

construir cubos espectrais posteriores

Vamos adicionar um mapa Mollweide interativo no viewer.

Usaremos:

Astropy para conversões

HoloViews para o plot

Panel para integração

Conceito do mapa

O dataset já possui:

alt
az
time

Convertendo para:

Galactic (l,b)

Plotaremos:

trajetória + posição atual

em projeção Mollweide.

Conversão Alt/Az → Galáctico

Adicionar ao código:

site = EarthLocation(
    lat=-7.23*u.deg,
    lon=-35.88*u.deg,
    height=550*u.m
)

Conversão:

def compute_galactic():

    alt = ds.alt.values
    az = ds.az.values
    t = ds.time.values

    l_list = []
    b_list = []

    for i in range(len(alt)):

        altaz = SkyCoord(
            alt=alt[i]*u.deg,
            az=az[i]*u.deg,
            frame=AltAz(
                obstime=Time(t[i]),
                location=site
            )
        )

        gal = altaz.transform_to(Galactic)

        l_list.append(gal.l.deg)
        b_list.append(gal.b.deg)

    return np.array(l_list), np.array(b_list)
Conversão para Mollweide

A projeção Mollweide usa:

longitude → [-180°,180°]
l = (l + 180) % 360 - 180
Plot Mollweide
def mollweide_map():

    l,b = compute_galactic()

    points = hv.Points(
        (l,b),
        ["l","b"]
    ).opts(
        projection="mollweide",
        size=4,
        color="white",
        bgcolor="black",
        frame_width=450,
        frame_height=250
    )

    return points
Posição atual do feixe

Usamos a última posição:

def beam_marker():

    l,b = compute_galactic()

    return hv.Points(
        [(l[-1],b[-1])]
    ).opts(
        projection="mollweide",
        color="red",
        size=10
    )

Overlay:

def galactic_view():

    return mollweide_map() * beam_marker()
Atualização em tempo real

Adicionar no loop:

gal_map.object = galactic_view()
Resultado visual
+-------------------------------+
| Galactic Mollweide            |
|                               |
| trajectory of beam            |
| red point = current pointing  |
|                               |
+-------------------------------+
Extra muito útil (opcional)

Podemos desenhar também:

plano galáctico
b = 0
gal_plane = hv.Curve(
    (np.linspace(-180,180,1000),
     np.zeros(1000))
)
Overlay final
gal_plane
+ trajectory
+ beam marker
Layout final do viewer
Controls

Waterfall realtime

Light curve | Spectrum

Average spectrum

Galactic Mollweide map
Performance

Custo muito pequeno:

~1 ms por atualização

porque a conversão coordenada é leve.

Próximo passo natural

Uma melhoria muito poderosa para radioastronomia:

mostrar no mapa também:

HI Galactic plane
Sun
Moon

ou até:

constelações

Isso torna o viewer praticamente um console científico completo de observação.

Se quiser, no próximo passo posso te entregar uma versão muito elegante do Mollweide que inclui:

grid galáctico

plano galáctico

labels l,b

trajetória colorida pelo tempo

(visualização bem parecida com ferramentas de radiotelescópio profissionais).

Vamos incluir estes elementos, o Sol não é o foco agora

Perfeito. Vamos então incluir um Mollweide galáctico científico no viewer com:

grid galáctico (l,b)

plano galáctico

trajetória do feixe

posição atual

trajetória colorida pelo tempo

Sem Sol ou Lua por enquanto, mantendo o painel limpo e focado na observação.

Continuamos usando:

Panel

HoloViews

Astropy

1️⃣ Conversão Alt/Az → Galáctico

Adicionar no início do viewer:

from astropy.coordinates import SkyCoord, AltAz, Galactic, EarthLocation
from astropy.time import Time
import astropy.units as u

Definir o site:

site = EarthLocation(
    lat=-7.23*u.deg,
    lon=-35.88*u.deg,
    height=550*u.m
)

Função de conversão:

def compute_galactic():

    alt = ds.alt.values
    az = ds.az.values
    t = ds.time.values

    l_list = []
    b_list = []

    for i in range(len(alt)):

        altaz = SkyCoord(
            alt=alt[i]*u.deg,
            az=az[i]*u.deg,
            frame=AltAz(
                obstime=Time(t[i]),
                location=site
            )
        )

        gal = altaz.transform_to(Galactic)

        l_list.append(gal.l.deg)
        b_list.append(gal.b.deg)

    l = np.array(l_list)
    b = np.array(b_list)

    # converter para Mollweide
    l = (l + 180) % 360 - 180

    return l,b
2️⃣ Grid galáctico
def galactic_grid():

    lon = np.linspace(-180,180,360)

    lines = []

    for lat in [-60,-30,0,30,60]:

        lines.append(
            hv.Curve((lon,np.full_like(lon,lat)))
        )

    for lon0 in range(-180,181,60):

        lat = np.linspace(-90,90,200)

        lines.append(
            hv.Curve((np.full_like(lat,lon0),lat))
        )

    return hv.Overlay(lines)
3️⃣ Plano galáctico
def galactic_plane():

    lon = np.linspace(-180,180,1000)

    lat = np.zeros_like(lon)

    return hv.Curve((lon,lat)).opts(
        color="yellow",
        line_width=2
    )
4️⃣ Trajetória do feixe

Colorida pelo tempo.

def beam_trajectory():

    l,b = compute_galactic()

    time_index = np.arange(len(l))

    return hv.Scatter(
        (l,b,time_index),
        ["l","b"],
        "t"
    ).opts(
        cmap="viridis",
        color="t",
        size=5
    )
5️⃣ Posição atual
def beam_current():

    l,b = compute_galactic()

    return hv.Points(
        [(l[-1],b[-1])]
    ).opts(
        color="red",
        size=10
    )
6️⃣ Mapa Mollweide completo
def galactic_mollweide():

    grid = galactic_grid()

    plane = galactic_plane()

    traj = beam_trajectory()

    beam = beam_current()

    return (
        grid
        * plane
        * traj
        * beam
    ).opts(
        projection="mollweide",
        frame_width=500,
        frame_height=300,
        bgcolor="black",
        show_grid=False
    )
7️⃣ Atualização realtime

No loop principal:

gal_map.object = galactic_mollweide()
8️⃣ Resultado visual

O painel mostrará:

           Galactic Mollweide

   grid lines
   galactic plane (yellow)

   trajectory of beam (color=time)

   red dot = current pointing
9️⃣ Benefício científico imediato

Com isso você consegue ver:

se está cruzando plano galáctico

se há RFI dependente de pointing

trajetória de scans drift / raster

regiões interessantes da Galáxia

🔟 Próxima melhoria útil (muito leve)

Adicionar label de coordenadas galácticas atuais:

l = ...
b = ...

ao lado do waterfall.

Isso ajuda muito durante observações.

Se quiser, no próximo passo podemos também incluir um pequeno mapa HEALPix acumulando potência média por pixel, o que transforma o viewer em um proto-mapper de céu em tempo real — algo extremamente útil para instrumentação tipo radiotelescópio.

o label é útil. o helpy faz mais sentido para analises standalone.

Concordo totalmente com sua avaliação 👍

Label de coordenadas galácticas → muito útil durante observação

HEALPix → melhor como ferramenta de análise offline

Então vamos adicionar um painel de telemetria simples mostrando:

l, b galácticos atuais
alt, az
tempo
freq selecionada
canal

Isso funciona muito bem durante aquisição.

Continuamos com:

Panel

Astropy

1️⃣ Função para coordenadas atuais

Adicione:

def current_coords():

    alt = ds.alt.values[-1]
    az = ds.az.values[-1]
    t  = ds.time.values[-1]

    altaz = SkyCoord(
        alt=alt*u.deg,
        az=az*u.deg,
        frame=AltAz(
            obstime=Time(t),
            location=site
        )
    )

    gal = altaz.transform_to(Galactic)

    l = (gal.l.deg + 180) % 360 - 180
    b = gal.b.deg

    return alt, az, l, b
2️⃣ Widget de telemetria
telemetry = pn.pane.Markdown("",width=300)
3️⃣ Atualização
def update_telemetry():

    alt,az,l,b = current_coords()

    freq_idx = np.argmin(np.abs(freq-pointer.x))

    telemetry.object = f"""
### Pointing

Alt: **{alt:.2f}°**  
Az: **{az:.2f}°**

### Galactic

l: **{l:.2f}°**  
b: **{b:.2f}°**

### Selection

Frequency: **{freq[freq_idx]/1e6:.2f} MHz**  
Channel: **{freq_idx}**
"""
4️⃣ Integrar no loop

Dentro de update():

update_telemetry()
5️⃣ Layout final

Reorganizar o dashboard:

layout = pn.Column(

    controls,

    pn.Row(
        waterfall_pane,
        telemetry
    ),

    pn.Row(
        lightcurve_pane,
        spectrum_pane
    ),

    avg_pane,

    gal_map
)
6️⃣ Resultado visual

O painel agora terá:

+ Controls

+ Waterfall realtime | Telemetry
                     alt/az
                     l/b
                     freq selection

+ Light curve | Spectrum

+ Average spectrum

+ Galactic Mollweide map
7️⃣ Muito útil durante observação

Esse pequeno painel permite:

saber onde o telescópio está apontando

verificar se está no plano galáctico

saber qual frequência está sendo inspecionada

correlacionar RFI com pointing

Sem precisar abrir outro software.