---
subject: Radioastronomia
topic: Introdução e Planejamento
duration: 25 min
level: ⭐
---

# Introdução à Radioastronomia

## Por que Radioastronomia?

A radioastronomia estuda o **universo em comprimentos de onda de rádio** — da ionosfera (MHz) até submilímetros (THz).

### Vantagens do Regime de Rádio

| Vantagem | Implicação |
|----------|-----------|
| **Transparência atmosférica** | Observa através de nuvens e poeira cósmica |
| **Céu escuro 24/7** | Observe durante o dia, noite, nublado |
| **Fontes variáveis** | Erupções solares, pulsares, AGN |
| **Grande comprimento de onda** | Requer antenas grandes para boa resolução |
| **Fácil de amplificar** | Receptores sensíveis com tecnologia CMOS |

### Comparação com Óptica

```
Óptica:        λ ~ 500 nm, D ~ 10 m  →  θ ~ 0.01"  (Hubble)
Rádio:         λ ~ 21 cm, D ~ 13.6 m →  θ ~ 1.0'   (BINGO-PB)
Interferometria: λ ~ 21 cm, D ~ 3 km →  θ ~ 1"    (VLBA)
```

## Um Pouco de História

- **1933:** Karl Jansky detecta primeira emissão de rádio da Galáxia usando antena em T
- **1940s:** Descoberta de linha HI 21 cm (van de Hulst)
- **1960s:** Quasares e pulsares revelam universo dinâmico
- **1974:** Arecibo (305m), maior antena do mundo por 50 anos
- **2020:** FAST (500m) chinês; SKA em construção
- **2024:** BINGO-PB iniciando em Paraíba, Brasil

## Projeto BINGO-PB

**BINGO** = *Baryon Oscillation Spectroscopic Survey*

**Localização:** Paraíba, Brasil  
**Antena:** Parabólica refletora, Ø = 13.6 m  
**Frequência:** 1.42 GHz (HI 21 cm)  
**Receptor:** Dupla polarização  
**Objetivo:** Mapear HI cósmico para entender expansão do universo

### Por que Brasil?

✅ Céu do hemisfério sul pouco explorado  
✅ RFI (Interferência Radioelétrica) reduzida longe de centros urbanos  
✅ Custo operacional reduzido vs. hemisfério norte  

---

## Estrutura deste Material

### 📚 Cinco Módulos Progressivos

| # | Notebook | Nível | Foco | Duração |
|---|----------|-------|------|---------|
| 1 | [01_Radioastronomy.ipynb](../../../notebooks/01_Radioastronomy.ipynb) | ⭐ | Fundamentos (Planck, antenas, sensibilidade) | 90 min |
| 2 | [02_Spectrometers.ipynb](../../../notebooks/02_Spectrometers.ipynb) | ⭐ | Espectrômetros digitais (ADC, FFT, canais) | 60 min |
| 3 | [03_Science_Targets_Constraints.ipynb](../../../notebooks/03_Science_Targets_Constraints.ipynb) | ⭐⭐ | Alvos científicos (HI, RFI, atmosfera) | 75 min |
| 4 | [04_Observations_Simulations.ipynb](../../../notebooks/04_Observations_Simulations.ipynb) | ⭐⭐⭐ | Observações práticas (varreduras, maps) | 90 min |
| 5 | [00_Planning.ipynb](../../../notebooks/00_Planning.ipynb) | ⭐⭐ | Planejamento de observações | 60 min |

### 🎓 Três Caminhos de Aprendizado

**1. Sequencial (Recomendado para iniciantes)**
```
Intro → Foundations → Science → Observations → Applications
```

**2. Por Tópico (Para especialistas)**
- Interesses em **Antenas** → vá para notebook 1+2
- Interesses em **HI Galáctico** → vá para notebook 3
- Interesses em **Map-making** → vá para notebook 4

**3. Baseado em Pesquisa**
- Comece em notebook 3 (alvos)
- Aprofunde em notebook 4 (técnicas)
- Volte a notebooks 1-2 conforme necessário

---

## Pré-Requisitos

### Conhecimento Mínimo

- **Física:** Magnetismo, ondas eletromagnéticas (nível de graduação)
- **Matemática:** Cálculo, álgebra linear básica
- **Programação:** Python confortável (loops, numpy, matplotlib)

### Ambiente Recomendado

```bash
# Python 3.9+
conda create -n radioastronomy python=3.10
conda activate radioastronomy
pip install -r requirements.txt
```

**Principais dependências:**
```
numpy >= 1.20
scipy >= 1.7
matplotlib >= 3.4
astropy >= 5.0
jupyter >= 1.0
```

### Como Usar Este Material

1. **Leia index.md** ([Master Index](./index.md)) para orientação geral
2. **Escolha um notebook** baseado em seu interesse
3. **Execute as células** Jupyter para explorar conceitos
4. **Consulte markdown relacionado** para teoria detalhada
5. **Escreva seu próprio código** — é assim que aprendem astronômos!

---

## Referências Essenciais

### Textbooks
- **Thompson, Moran & Swenson (2017):** *Interferometry and Synthesis in Radio Astronomy* — Biblia da radioastronomia
- **Condon & Ransom (2016):** *Essential Radio Astronomy* — Excelente introdução online
- **Burke & Graham-Smith (2009):** *An Introduction to Radio Astronomy*

### Artigos Chave
- **Jansky (1933):** "Electrical disturbances apparently of extraterrestrial origin" — Paper fundador
- **van de Hulst (1945):** Prediction of HI 21cm line
- **Kerr et al. (1974):** 21cm HI survey of the Milky Way
- **BINGO Collaboration papers:** Physics targets (2022-2024)

### Recursos Online
- [Essential Radio Astronomy](https://science.nrao.edu/opportunities/courses/era/) (NRAO)
- [Astropy Documentation](https://docs.astropy.org/)
- [Python for Astronomers](https://docs.astropy.org/en/latest/io/)

---

## Unidades e Constantes

Neste material, usamos **unidades SI** principalmente. Radioastrônomos também usam:

| Grandeza | Unidade | Símbolo | Valor (SI) |
|----------|---------|---------|-----------|
| Fluxo | Jansky | Jy | $10^{-26}$ W⋅m²/Hz |
| Temperatura brilho | Kelvin | K | T_b (nativo) |
| Tamanho angular | Arcminuto | ' | $1/60$ grau |
| Comprimento de onda | Centímetro | cm | 0.01 m |

**Exemplo:** BINGO-PB sensibilidade = 0.31 mJy (300s) = $3.1 \times 10^{-29}$ W⋅m²/Hz

---

## Próximos Passos

### Se você é iniciante:
→ Comece com [01_Radioastronomy.ipynb](../../../notebooks/01_Radioastronomy.ipynb)  
→ Depois leia [Signal & Noise Basics](./02_signal_noise_basics.md)

### Se você conhece o tema:
→ Pule para [Science Targets](../../../notebooks/03_Science_Targets_Constraints.ipynb)  
→ Ou [Antenna Theory](./04_antenna_theory.md) para detalhes

### Se você quer observar:
→ Direto para [Observations & Simulations](../../../notebooks/04_Observations_Simulations.ipynb)  
→ Consulte [Scanning Patterns](./11_scanning_patterns.md) (quando criado)

---

## Convenções Utilizadas

### Notação Matemática
- $T_b$ = temperatura de brilho [K]
- $\nu$ = frequência [Hz]
- $\lambda = c/\nu$ = comprimento de onda [m]
- $S_\nu$ = densidade de fluxo [W⋅m²/Hz]
- $\Delta S$ = sensibilidade [Jy ou mJy]

### Nomes de Variáveis (Código Python)
```python
T_sys      # Temperatura de sistema [K]
freq       # Frequência [Hz]
wavelength # Comprimento de onda [m]
S_nu       # Fluxo [W⋅m²⋅Hz⁻¹]
alt, az    # Altitude, azimute [graus]
```

---

## Resumo

- **Radioastronomia** estuda o universo em comprimentos de onda longos
- **BINGO-PB** é um novo instrumento no Brasil para mapeamento HI
- **Este material** fornece fundamentos + prática em 5 notebooks + 13 markdown
- **Você aprenderá:** Física, instrumentação, observação, análise de dados

**Duração total → ~375 minutos (~6 horas) para estudar tudo**

---

## 🚀 Comece Agora!

[→ Ir para Master Index (index.md)](./index.md)  
[→ Ir para Notebook 1: Fundamentos](../../../notebooks/01_Radioastronomy.ipynb)

---

**Última atualização:** 2024  
**Mantido por:** L. Barosi (UFCG/BINGO-PB)
