---
subject: Radioastronomia
topic: Processamento Digital de Sinais
duration: 30 min
level: ⭐⭐
prerequisite: Espectroscopia básica, SciPy
---

# Processamento Digital: Baseline, RFI e Smoothing

## Contexto

Após FFT, os espectros brutos contêm:
- **Baseline** (variação lenta de ganho)
- **RFI** (picos de interferência)
- **Ruído branco** (aleatório)

Algoritmos de **pós-processamento** limpam os dados.

→ **Fundamentos:** [02_signal_noise_basics.md](./02_signal_noise_basics.md)  
→ **Notebook:** [01_Radioastronomy.ipynb](../../../notebooks/01_Radioastronomy.ipynb#Signal-Processing)

---

## Problema 1: Baseline (Inclinação Espectral)

O **baseline** é uma variação **lenta de ganho** ao longo da frequência:

$$S_{\text{obs}}(\nu) = S_{\text{TRUE}}(\nu) + B(\nu)$$

onde $B(\nu)$ é polinômio (grau 1-3) ou função suave.

### Causas

- ✗ Resposta em frequência da antena
- ✗ Variação de impedância do receptor
- ✗ Emissão atmosférica

### Solução: ARPLS (Asymmetric Least Squares)

O **ARPLS** (Whittaker, 2005) resolve:

$$\min_z \|y - z\|_2^2 + \lambda \|D^2 z\|_2^2$$

sujeito a pesos assimétricos $w$:
- **Abaixo da baseline:** peso alto (deve estar abaixo!)
- **Acima da baseline:** peso baixo (pode estar acima = sinal)

#### Algoritmo

```python
def arpls(y, lam=1e5, iterations=10):
    L = len(y)
    D = sparse_diff_matrix(2, L)  # Segunda derivada
    H = lam * D.T @ D
    
    w = np.ones(L)
    for _ in range(iterations):
        W = sparse_diags(w)
        Z = W + H
        z = spsolve(Z, w * y)
        w = np.where(y > z, 0.1, 1.0)  # Pesos assimétricos
    
    return y - z  # Retorna baseline subtraído
```

#### Resultado

```
Antes: Espectro com baseline inclinado
Depois: Espectro plano = só sinal + ruído
```

---

## Problema 2: RFI (Interferência Radioelétrica)

**RFI** são picos **altos e localizados** de transmissores humanos.

```
Celular 4G:    0.8-2.6  GHz (interfere com HI!)
WiFi:          2.4 GHz  (interfere com HI)
Radar:         1.2-1.4  GHz (sobrepõe HI)
Satélite:      1.6-2.3  GHz
```

### Detecção: Método MAD (Median Absolute Deviation)

O **MAD** é robusto contra outliers:

$$\text{MAD} = \text{mediana}(|y - \text{mediana}(y)|)$$

**Limiar típico:**
$$\text{flag} = |y - \text{mediana}(y)| > N_\sigma \times \text{MAD}$$

com $N_\sigma = 5-6$ (confiança 99%+).

#### Vantagem sobre desvio padrão

```
σ é afetado por outliers:
  Dados: [1, 2, 3, 4, 5, 1000]
  σ = 400 (inflacionado!)
  
MAD NÃO é afetado:
  MAD([1,2,3,4,5,1000]) = 2 (robusto!)
```

#### Implementação

```python
def mad_flags(spectrum, threshold=6.0):
    med = np.median(spectrum)
    mad = np.median(np.abs(spectrum - med))
    return np.abs(spectrum - med) > threshold * mad
```

### Remoção de Canais Comprometidos

Depois de flagging, há opções:

1. **Interpolação linear:** Conecta vizinhos
2. **Valor médio:** Substitui pelo valor local médio
3. **Exclusão:** Remove completamente
4. **Inpainting:** Algoritmo iterativo sofisticado

---

## Problema 3: Ruído Branco

Flutuações aleatórias aparecem como **estrutura de alta frequência**.

### Smoothing (Suavização)

**Gaussiana 1D:**
$$y_{\text{smooth}}[n] = \sum_i g(i) \times y[n-i]$$

onde $g$ é kernel Gaussiano com $\sigma = 1-3$ canais.

#### Implementação

```python
from scipy.ndimage import gaussian_filter1d

y_smooth = gaussian_filter1d(y, sigma=2.0)
```

#### Trade-off

| Smoothing | Vantagem | Desvantagem |
|-----------|----------|-------------|
| Nenhum ($\sigma=0$) | Preserva detalhes | Ruidoso |
| Médio ($\sigma=1-2$) | Bom balanço | Padrão |
| Forte ($\sigma>5$) | Muito limpo | Perde linhas finas |

---

## Pipeline Completo

Uma sequência típica:

```
1. Espectro bruto
   ↓ [Baseline subtraction - ARPLS]
2. Espectro nivelado
   ↓ [RFI flagging - MAD detection]
3. Canais bons + máscara RFI
   ↓ [Interpolação nas lacunas]
4. Espectro sem RFI
   ↓ [Smoothing - Gaussian filter]
5. Espectro final científico
```

---

## Aplicação BINGO-PB: Filtro Passa-Banda

Além dos algoritmos acima, BINGO-PB aplica **filtros anti-deslocamento (highpass)**:

### Problema: 1/f Noise

Ruído que varia como $1/f$ (baixas freq = ruidoso):

```
Potência espectral:
  f baixa (< 1 Hz):  MUITO ruído
  f média (1-100 Hz): Ruído moderado
  f alta (> 100 Hz):  Ruído branco
```

### Solução: Filtro Butterworth Highpass

```python
from scipy.signal import butter, filtfilt

b, a = butter(4, 0.01, btype='high')  # 4ª ordem, corner 0.01
y_filtered = filtfilt(b, a, y)        # Zero-phase (não distorce)
```

---

## Impacto na Sensibilidade

**Com processamento bem-feito:**

- ✓ Sensibilidade melhor em 10-20%
- ✓ RFI reduzido em 50-80%
- ✓ Baseline estável permite integração longa

**Com processamento ruim:**

- ✗ Artefatos ("ringing" do baseline)
- ✗ RFI não-detectado contamina dados
- ✗ Suavização excessiva perdem linhas reais

---

## Exemplos Visuais (do Notebook)

Ver [01_Radioastronomy.ipynb](../../../notebooks/01_Radioastronomy.ipynb#Signal-Processing):

1. Espectro bruto com baseline inclinado
2. Após ARPLS → baseline removido
3. MAD detecta picos RFI
4. Interpolação restaura canais perdidos
5. Smoothing final

---

## Para Aprofundar

→ **Notebook:** [01_Radioastronomy.ipynb](../../../notebooks/01_Radioastronomy.ipynb#Signal-Processing)  
→ **Referência ARPLS:** Whittaker (2005), https://doi.org/10.1021/ac034800e  
→ **Próximo:** [08_hi_21cm_science.md](./08_hi_21cm_science.md) — O alvo científico

---

## Resumo

- **Baseline:** Removido por ARPLS (assimétrico, robusto)
- **RFI:** Detectado por MAD (mediana, robusto)
- **Ruído:** Reduzido por filtros Gaussianos ou Butterworth
- **Pipeline:** Aplicar na ordem: baseline → RFI → smooth

**Próximo:** Vá para [08_hi_21cm_science.md](./08_hi_21cm_science.md) — Agora o alvo: HI
