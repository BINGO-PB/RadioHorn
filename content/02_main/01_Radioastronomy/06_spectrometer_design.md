---
subject: Radioastronomia
topic: Design de Espectrômetros Digitais
duration: 35 min
level: ⭐⭐
prerequisite: Processamento de sinais, teoria de Fourier
---

# Espectrômetros Digitais: Do Sinal Contínuo a Espectros Discretos

## Contexto

Um **espectrômetro** transforma um sinal de **banda larga contínua** em múltiplos **canais espectrais discretos**. 

Quase todos os radiotelescópios modernos usam **processamento digital via FFT**.

→ **Fundamentos:** [02_signal_noise_basics.md](./02_signal_noise_basics.md)  
→ **Notebook:** [01_Radioastronomy.ipynb](../../../notebooks/01_Radioastronomy.ipynb#FFT-and-Spectrometer-Design)  
→ **Prático:** [02_Spectrometers.ipynb](../../../notebooks/02_Spectrometers.ipynb)

---

## Teorema de Nyquist-Shannon

O **teorema fundamental** do processamento digital:

Para amostrar um sinal sem **aliasing** (sobreposição espectral), a frequência de amostragem deve ser:

$$f_s \geq 2 \times f_{\text{max}}$$

A **frequência de Nyquist** é:

$$f_{\text{Nyquist}} = \frac{f_s}{2}$$

### Exemplo: HI 21 cm

- Frequência central: 1.42 GHz
- Largura de banda desejada: 50 MHz
- Frequência de amostragem mínima: $f_s = 2 \times 50 = 100$ MHz

✓ Viável com ADC moderno

---

## Conversor Analógico-Digital (ADC)

O ADC converte sinal **contínuo** em **amostras discretas**:

$$e(t) \rightarrow \{e[n] : n = 0, 1, 2, \ldots, N-1\}$$

### Especificações Críticas

| Parâmetro | Significado | Típico (BINGO-PB) |
|-----------|------------|---|
| **Frequência amostragem** | Taxa de amostras/s | 100 MHz |
| **Resolução (bits)** | Quantização | 8-12 bits |
| **SNR (SINAD)** | Ruído + distorção | 60-80 dB |
| **Dinâmica** | Range de voltagem | ±1 V |

### Ruído de Quantização

Cada bit de resolução **reduz ruído por fator de 2**:

$$\text{SNR}_q = 6.02 \times N_b + 1.76 \text{ dB}$$

**Exemplo:** 12 bits → SNR ~ 74 dB

---

## Transformada de Fourier Rápida (FFT)

A **FFT** decompõe $N$ amostras em $N$ frequências:

$$X[k] = \sum_{n=0}^{N-1} x[n] e^{-2\pi i k n / N}$$

### Resolução Espectral

A resolução de frequência é:

$$\Delta \nu = \frac{f_s}{N}$$

### Exemplo Numérico

Para 100 MHz amostragem com 4096 canais:

$$\Delta \nu = \frac{100 \times 10^6}{4096} = 24.4 \text{ kHz}$$

À velocidade de luz (21 cm):

$$\Delta v = \frac{c \times \Delta \nu}{\nu_0} = \frac{3 \times 10^8 \times 24.4 \times 10^3}{1.42 \times 10^9} = 5.2 \text{ km/s}$$

✓ Perfeito para HI (largura típica ~50 km/s)

---

## Windowing (Janelamento)

A **FFT assume periodicidade** — se o sinal não é periódico, ocorrem **artifacts nas bordas**:

$$X[k] = \sum_{n=0}^{N-1} w[n] \cdot x[n] \cdot e^{-2\pi i k n / N}$$

onde $w[n]$ é a **janela**.

### Janelas Comuns

| Tipo | Formato | Lóbulo Principal | Lóbulos Laterais | Uso |
|------|---------|---|---|---|
| **Retangular** | 1 | Estreito | Altos (-13 dB) | Rápido, SNR ótimo |
| **Hann** | $\cos^2$ | 2× | Médios (-32 dB) | Padrão |
| **Hamming** | $0.54 + 0.46\cos$ | 2× | Médios (-43 dB) | Reduz lóbulos |
| **Blackman** | 3-termo | 3× | Baixos (-58 dB) | Espectros limpos |

### Trade-off

- Janela **estreita** (retangular) → Melhor resolução, piores artefatos
- Janela **larga** (Blackman) → Piores artefatos, resolução reduzida

---

## Algoritmo FFT Radix-2

A FFT padrão realiza $\log_2(N)$ estágios:

$$\text{Operações} = N \log_2(N)$$

**Comparação:**
- FFT (radix-2): $4096 \times \log_2(4096) = 49,152$ operações
- DFT ingênua: $4096^2 = 16,777,216$ operações
- **Speedup:** ~340 vezes! 🚀

---

## Overlap-Add (Para Processamento Contínuo)

Em observações longas, processamos **blocos contínuos** de dados:

```
Bloco 0: amostras 0-4095
Bloco 1: amostras 4096-8191
...
```

Sem overlap, perderíamos dados nas bordas. **Overlap-add** com 50% overlap:

```
Bloco 0: amostras 0-4095     (janelado)
Bloco 1: amostras 2048-6143  (janelado, sobreposto)
Bloco 2: amostras 4096-8191  (janelado, sobreposto)
```

Resultado: Cobertura cont nua sem lacunas.

---

## Filterbanks (Alternativa Moderna ao FFT)

Em vez de janelamento, **polyphase filterbanks** usam filtros dedicados:

$$\text{Saída[k]} = \sum_{n=0}^{\infty} h_k[n] \cdot x[N \cdot m - n]$$

**Vantagens:**
- ✅ Atenuação de lóbulos laterais superior
- ✅ Processamento mais paralelo
- ✅ Usado em LOFAR, SKA prototype

**Desvantagem:**
- ❌ Mais complexo de implementar

---

## Aplicação: BINGO-PB Backend

BINGO-PB usa uma **arquitetura híbrida**:

```
Antena (1.42 GHz)
    ↓ [LNA + Down-converter] → 100 MHz
    ↓ [ADC, 12-bit] → Amostras digitais
    ↓ [Polyphase Filterbank, 4096 canais] → Espectros
    ↓ [Integrador, 300s] → Dados finais
    ↓ [Arquivo HDF5]
```

**Especificações:**
- Largura de banda: 50 MHz
- Canais: 4096
- Resolução: ~12 kHz (2.5 km/s)
- Taxa de integração: ~300 s (observação típica)

---

## Efeitos Indesejáveis

### Spectral Leakage

Se há uma linha forte em frequência não-inteira, **vaza** para canais vizinhos.

**Solução:** Janelamento (Hann, Blackman)

### Aliasing

Se $f > f_{\text{Nyquist}}$, aparece como falsa frequência baixa.

**Solução:** Filtro anti-aliasing antes do ADC

### Jitter (Instabilidade de Clock)

Oscilador impreciso causa **alargamento espectral**.

**Solução:** Oscilador de ultra-estabilidade (< 1 ppm)

---

## Para Aprofundar

→ **Notebook:**  [02_Spectrometers.ipynb](../../../notebooks/02_Spectrometers.ipynb)  
→ **Próximo:** [07_digital_processing.md](./07_digital_processing.md) — Algoritmos pós-FFT  
→ **Referência:** Oppenheim & Schafer (2009), Ch. 9

---

## Resumo

- **Nyquist:** Amostragem mínima é 2× frequência máxima
- **FFT:** Transforma tempo → frequência em $O(N \log N)$
- **Resolução:** $\Delta \nu = f_s / N$
- **Janelamento:** Trade-off entre resolução e artefatos
- **Polyphase filters:** Alternativa moderna mais elegante

**Próximo:** Vá para [07_digital_processing.md](./07_digital_processing.md) — Pós-processamento dos espectros
