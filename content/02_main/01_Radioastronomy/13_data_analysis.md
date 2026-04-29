---
subject: Radioastronomia
topic: Análise de Dados e Interpretação Científica
duration: 40 min
level: ⭐⭐⭐
prerequisite: Estatística básica, programação Python
---

# Análise de Dados Espectrais: Do Espectro à Ciência

## Contexto

Você obteve **mapa HI em temperatura de brilho** —agora, como **extrair ciência**?

Das observações brutas, transformamos em medidas científicas significativas.

→ **Prático:** [04_Observations_Simulations.ipynb](../../../notebooks/04_Observations_Simulations.ipynb#Statistical-Analysis)  
→ **Científico:** [03_Science_Targets_Constraints.ipynb](../../../notebooks/03_Science_Targets_Constraints.ipynb)

---

## Passo 1: Calibração Absoluta

### Problema

Observamos **temperatura de antena** $T_A$, mas nossa métrica científica é **dens de coluna HI** ou **temperatura de brilho intrínseca**.

$$T_A \neq T_b \quad \text{(diferem por fator =beam efficiency, polarização, etc)}$$

### Solução: Calibração Hot-Cold

Ao apontar para **fonte conhecida de temperatura**:

1. **Céu frio (CMB):** $T_{\text{cold}} = 2.73$ K → Mede $T_A^{\text{cold}}$
2. **Corpo quente (absorvedora térmica):** $T_{\text{hot}} = 300$ K → Mede $T_A^{\text{hot}}$

Então:
$$T_A^{\text{unknown}} = T_{\text{cold}} + \frac{(T_A^{\text{unknown}} - T_A^{\text{cold}})}{(T_A^{\text{hot}} - T_A^{\text{cold}})} \times (T_{\text{hot}} - T_{\text{cold}})$$

Simplificando (para $T_A^{\text{cold}} \ll T_A^{\text{hot}}$):

$$T_b = \frac{T_A}{g}$$

onde $g$ é **ganho absoluto** (adimensional).

---

## Passo 2: Medida de Coluna HI

Para observação **integrada em velocidade** (toda a linha HI):

$$N_{\text{HI}} = \int T_b(v) dv \quad \times \text{[constant]}$$

A constante depende da **opacidade** (se $\tau \ll 1$):

$$N_{\text{HI}} [cm^{-2}] = 1.823 \times 10^{18} \int T_b(\nu) d\nu \quad [\text{K⋅km/s}]$$

### Exemplo Numérico

Observação de galáxia distante:

```
Perfil HI:     T_b varia de -50 a +50 km/s
Integral:      ∫ T_b dv = 250 K⋅km/s
Coluna:        N_HI = 1.823×10^18 × 250 = 4.6×10^20 cm^-2
Massa:         M_HI = N_HI × distância² × área = ?
```

---

## Passo 3: Mapeamento de Dinâmica

A **velocidade** (deslocamento Doppler de 21cm) revela **movimento**:

$$v_{\text{LSR}} = \frac{c(\nu_0 - \nu_{\text{obs}})}{\nu_0}$$

Para **galáxia em rotação**, o perfil HI mostra:

```
Lado próximo: velocidade REDSHIFT
Lado distante: velocidade BLUESHIFT
Amplitude: v_rot ~ 200 km/s (galaxies típicas)
```

### Mapa de Velocidade

Plotar **velocidade do pico de emissão** como mapa 2D:

```
Mapa vel:     contornos de v variam suavemente
Gradiente:    dv/dx ~ tan(inclinação) = dinámica
```

Isto permite **medir massa via curvas de rotação**.

---

## Passo 4: Análise Estatística

### Propriedades do Mapa de Ruído

Para pixel com **integração τ segundos**, largura banda $\Delta\nu$:

$$\sigma_T = \frac{2k_B T_{\text{sys}}}{A_e \sqrt{\Delta\nu \cdot \tau}}$$

(A mesma equação radiométrica!)

Verificar:
```
Cálculo teórico σ_T_theory
Observado: σ_T_obs (desvio padrão pixel vazio)
Ratio: σ_obs / σ_theory ~indicador de qualidade
```

Se diferem muito:
- ✗ RFI não-removido
- ✗ Problemas de ganho/calibração
- ✗ Baseline não-subtraído bem

---

## Passo 5: Detecção Versus Limite Superior

### Detecção

Se **fonte é claramente observável**:
$$\text{SNR} = \frac{\sum_i T_i}{\sigma_T} > 5 \quad \Rightarrow \quad \text{Detecção}$$

Reportar: **Fluxo integrado** + **erro estatístico**.

### Limite Superior

Se **não há detecção significática**:
$$\text{SNR} < 3 \quad \Rightarrow \quad \text{Limite Superior}$$

Reportar: $N_{\text{HI}} < 3\sigma \times K$ (nível $3\sigma$)

**Prática:** Em surveys, ~20% são "não-detecções" com bons limites.

---

## Passo 6: Imagem Deconvolução

Se deseja **melhorar resolução espacial**, remover **efeito de beam**:

$$\text{Mapa observado} = \text{Mapa verdadeiro} * \text{Beam}$$

Resolver:
$$\text{Mapa verdadeiro} = \text{Deconvolução}(\text{Mapa obs}, \text{Beam})$$

### Métodos

1. **Inverse Fourier** — Simples mas amplifica ruído
2. **Wiener Filter** — Ótimo se SNR conhecido
3. **CLEAN** — Subtração iterativa (Högbom 1974)
4. **Maximum Entropy** — Complexo mas elegante

### Aviso

Deconvolução **amplifica ruído**:

$$\sigma_{\text{deconv}} > \sigma_{\text{original}}$$

Sempre reportar **beam resolution**, não resolução pós-deconv.

---

## Passo 7: Publicável Figures

### Padrão Científico

```
3-panel figure:

Painel 1: Mapa 2D de densidade (contornos)
Painel 2: Mapa de velocidade (pseudo-cor)
Painel 3: Histograma de SNR (diagnostics)
```

Caption padrão:

```
"Fig. 1: HI observations of Galaxy XYZ (z=0.2).
Left: Integrated HI map (contours: 1, 3, 5 σ).
Center: Velocity field (color: LSR velocity km/s).
Right: SNR histogram (median=7.2 σ, σ_T=8 mK)."
```

### Projeção Mollweide (para grandes surveys)

Mostrar **cobertura total do céu** em projeção igual-area:

```python
import matplotlib.pyplot as plt
import numpy as np

fig = plt.figure(figsize=(12, 6))
ax = fig.add_subplot(111, projection='mollweide')

# Plotar dados em l, b
ax.scatter(l_rad, b_rad, c=flux, cmap='viridis', s=10)
ax.set_title('BINGO HI Survey Coverage')
plt.show()
```

---

## Passo 8: Comparação com Modelos

Não basta descrever observações — **testar modelos**:

### Exemplo: Teste de Rotação de Galáxia

Hipótese: "Galáxia segue lei de Kepler gravitacional"

Predição modelo:
$$v_{\text{rot}}(r) = \sqrt{\frac{GM(r)}{r}}$$

Observado: Curva de rotação real de 21cm

Teste: χ² teste compatibilidade

---

## Para Aprofundar

→ **Notebook:** [04_Observations_Simulations.ipynb](../../../notebooks/04_Observations_Simulations.ipynb#Statistical-Analysis)  
→ **Referência Calibração:** Thompson, Moran & Swenson (2017), Ch. 10  
→ **CLEAN:** Högbom (1974), https://doi.org/10.1051/0004-6361/74/1/85  
→ **Mollweide:** Matplotlib docs – Projection

---

## Resumo

- **Calibração absoluta:** Hot-cold, temperatura de brilho
- **Coluna HI:** Integrar perfil de linha
- **Dinâmica:** Testar rotação de galáxia via mapa de velocidade
- **Estatística:** Verificar noise, SNR, limites superiores
- **Deconvolução:** Melhorar resolução (com cuidado!)
- **Publicação:** Figuras padrão 2-3 painéis, Mollweide para survey

---

## Fluxo de Trabalho Prático

```
1. Raw data (HDF5 com T_A, tempo, freq)
   ↓
2. Calibração (hot-cold standards)
   ↓
3. RFI flagging + baseline subtraction
   ↓
4. Conversão RA/Dec, integração em canais
   ↓
5. Map-making (Lissajous → pixel uniformes)
   ↓
6. Análise: coluna N_HI, velocidade, deconv
   ↓
7. Comparison com modelos
   ↓
8. Publication figure
```

---

## Conclusão

A análise de dados é **tão importante quanto observação**. Cuidado com:

✓ Sempre reportar o **beam**  
✓ Sempre incluir **barras de erro**  
✓ Sempre testar **contra padrões conhecidos**  
✓ Sempre documentar **métodos de calibração**  

Isto transforma observações em **ciência reprodutível**!

---

🎓 **Parabéns!** Você completou a jornada de radioastronomia — do **fundamento teórico** até a **análise científica final**.

---

**Referências Finais:**

1. Condon & Ransom (2016) — Essential Radio Astronomy
2. Thompson, Moran & Swenson (2017) — Interferometry
3. Radi & Reid (2015) — Handbook of radio astronomy
4. NarAI courses (@nrao.edu)

**Próximas Leituras Sugeridas:**
- Interferometria VLBI (próximo nível!)
- Polarimetria (campos magnéticos)
- Fast Transients (time-domain astro)

**Bom observing! 🔭**
