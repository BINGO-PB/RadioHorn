---
subject: Radioastronomia
topic: Sistemas de Coordenadas Celestes
duration: 30 min
level: ⭐
prerequisite: Astronomia básica, trigonometria esférica
---

# Navegando o Céu: Sistemas de Coordenadas Celestes

## Contexto

Para **apontar uma antena** ou **interpretar dados**, precisamos especificar **posição no céu** de forma **não-ambígua**.

Existem múltiplos sistemas, cada um útil para diferentes fins.

→ **Prática:** [04_Observations_Simulations.ipynb](../../../notebooks/04_Observations_Simulations.ipynb#Coordinate-Transformations)  
→ **Tool:** Astropy SkyCoord

---

## Sistema 1: Equatorial (RA/Dec)

**Frame:** Fixo em **estrelas distantes**

$$\text{Posição} = (\alpha, \delta)$$

onde:
- **Ascensão Reta (RA)** = ângulo ao longo **equador celeste** (0h-24h)
- **Declinação (Dec)** = ângulo acima/abaixo equador (-90° a +90°)

### Unidades (Atenção!)

```
RA:  Horas! 1h = 15°
     24h = 360°
     1h = 60m = 3600s

Dec: Graus, arcminutos, arcsegundos
```

### Exemplo: Vega (Estrela)

```
RA:  18h 36m 56s  = 18.615556 h  = 279.234° 
Dec: +38° 47' 21" = +38.789° 
```

### Vantagem
✓ Fixo em estrelas (não muda com hora/lugar)  
✓ Catálogos internacionais usam RA/Dec  
✓ Padrão para astrometria

### Desvantagem
✗ Não é o que **você vê no seu céu** (varia com local e hora)

---

## Sistema 2: Galáctico (l, b)

**Frame:** Centrado na **Galáxia**

$$\text{Posição} = (l, b)$$

onde:
- **Longitude galáctico (l)** = ângulo ao longo **plano galáctico** (0° - 360°)
- **Latitude galáctico (b)** = ângulo acima/abaixo plano (-90° a +90°)

### Referência

```
l = 0°:  Direção do centro galáctico
l = 180°: Direção anti-galáctico
b = 0°: Plano galáctico
b = 90°: Pólo galáctico norte
```

### Exemplo

```
Vega (RA 18h36m):
  RA/Dec → l, b: l = 67°, b = +19°
```

### Vantagem
✓ Natural para estudar **HI e estrutura galáctico**  
✓ Simetrias da Galáxia são óbvias  
✓ Mapas galácticos naturalmente l×b  

### Desvantagem
✗ Menos comum em catálogos históricos  
✗ Menos usado para extragaláctica  

---

## Sistema 3: Horizontal (Alt/Az)

**Frame:** Fixo em **seu telescópio**

$$\text{Posição} = (\alpha, \delta)$$

onde:
- **Azimute (Az)** = direção bússola (0°=N, 90°=E, 180°=S, 270°=W) *ou* (0°=S, 90°=W)
- **Altitude (Alt)** = altura acima horizonte (-90° a +90°, onde 0° = horizonte)

### Vantagem
✓ **Isso é o que você vê**! Direto do seu telescópio  
✓ Óbvio para apontamento mecânico  
✓ Ângulos zenitais diretos para airmass  

### Desvantagem
✗ **Rotaciona continuamente** com hora (SIDEREAL TIME)  
✗ Diferente de cada observatório  
✗ Impossível fazer catálogo único  

---

## Transformações entre Sistemas

### RA/Dec ↔ Galáctico

Matriz de rotação (já calculada, padrão):

$$\begin{pmatrix} l \\ b \end{pmatrix} = R_{\text{J2000}, \text{gal}} \begin{pmatrix} \alpha \\ \delta \end{pmatrix}$$

Constantes numéricas estabelecidas (1950→2000 precession).

### Horizontal ↔ RA/Dec

Depende de **local observatório** e **hora sideral local (LST)**:

$$\text{Hour Angle} = \text{LST} - \text{RA}$$

Depois de HA, converter Alt/Az → RA/Dec via **esférico spherical spherical**:

$$\cos(z) = \sin(\delta) \sin(\phi) + \cos(\delta) \cos(\phi) \cos(H)$$

onde $\phi$ é latitude do observatório.

### Hora Sideral

```
LST = UTC + longitude_equivalente + correction
```

**Local BINGO (Paraíba):**
- Longitude: -35.88° (= -2.39h)
- Se UTC = 12:00, LST = 12:00 - 2:39 = 9:21

---

## Precession e Proper Motion

**Precession:** Eixo terrestre **gira** a cada ~26,000 anos

Coordenadas **mudam** ao longo de décadas:

```
Vega 2000: RA 18h 36m 56s
Vega 1950: RA 18h 35m 12s
          Δ RA = +1m 44s
```

**Catálogos especificam "época":**
- J2000.0 = Jan 1, 2000 (moderno padrão)
- B1950.0 = Jan 1, 1950 (histórico)

**Proper Motion:** Estrelas **se movem**!

```
Barnard's Star: +10.3 arcsec/ano (rápida!)
Vega:           +0.2 arcsec/ano (lenta)
```

Para observações precisas, converter para época atual ou **J2000 fixa**.

---

## Ferramentas Práticas: Astropy

```python
from astropy.coordinates import SkyCoord
import astropy.units as u
from astropy.coordinates import EarthLocation
from astropy.time import Time

# Definir local (BINGO-PB)
site = EarthLocation(
    lat=-7.23*u.deg,
    lon=-35.88*u.deg,
    height=550*u.m
)

# Coordenada RA/Dec
c_eq = SkyCoord(
    ra=18.615556*u.hour,
    dec=+38.789*u.degree,
    frame='icrs'
)

# Converter para Galáctico
c_gal = c_eq.galactic
print(f"l = {c_gal.l:.2f}, b = {c_gal.b:.2f}")

# Converter para Horizontal (específico do tempo/lugar)
t = Time('2024-03-06 00:00:00', scale='utc', location=site)
c_alt_az = c_eq.transform_to(
    AltAz(obstime=t, location=site)
)
print(f"Alt = {c_alt_az.alt:.2f}, Az = {c_alt_az.az:.2f}")
```

---

## Para Aprofundar

→ **Notebook:** [04_Observations_Simulations.ipynb](../../../notebooks/04_Observations_Simulations.ipynb#Coordinate-Transformations)  
→ **Astropy docs:** https://docs.astropy.org/en/stable/coordinates/  
→ **Referência:** USNO Circular 163 (precession standard)

---

## Resumo

- **RA/Dec (Equatorial):** Fixo em estrelas, padrão internacional
- **Galáctico (l, b):** Natural para HI galáctico
- **Alt/Az (Horizontal):** O que **você vê**, muda com tempo
- **Transformações:** Requerem época e local
- **Astropy:** Faz tudo para você!

**Próximo:** Vá para [13_data_analysis.md](./13_data_analysis.md) — O que fazer com os dados
