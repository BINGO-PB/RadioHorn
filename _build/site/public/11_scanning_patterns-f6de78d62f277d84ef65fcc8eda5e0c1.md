---
subject: Radioastronomia
topic: Padrões de Varredura e Map-Making
duration: 30 min
level: ⭐⭐
prerequisite: Geometria, álgebra linear básica
---

# Padrões de Varredura: Como Mapear o Céu Eficientemente

## Contexto

Com uma antena em **posição fixa**, como mapear uma **grande área do céu**?

A escolha do **padrão de varredura** determina:
- Uniformidade do mapa
- Tempo de integração por pixel
- Sensibilidade final
- Artefatos presentes

→ **Simulação:** [04_Observations_Simulations.ipynb](../../../notebooks/04_Observations_Simulations.ipynb#Scanning-Patterns)

---

## Padrão 1: Drift Scan (Varredura à Deriva)

**Princípio:** Aponte para **elevação fixa** e apenas deixe a **Terra girar**.

```
Configuração: Alt = 50°, vary Az com tempo
Resultado: Trilha paralela atravessando o céu
```

### Vantagens
✓ Simples (uma coordenada)  
✓ Uniforme na elevação  
✓ Menos movimento mecânico  

### Desvantagens
✗ Cobertura limitada (faixa estreita)  
✗ Varredura lenta (velocidade sidereal)  
✗ Traços paralelos = estrutura pouco flexível

### Taxa de Cobertura

$$A_{\text{scanned}}/t = \frac{\cos(\delta) \times \Delta \alpha}{t}$$

Para **latitude $\phi = -7°$ (Paraíba)** observando no **equador ($\delta = 0°$)**:

$$A = 360° \times \Delta \alpha \quad \text{por dia}$$

Se HPBW = 1' e overlapp = 50%:

$$A \sim 180 \text{ deg}^2/\text{dia}$$

---

## Padrão 2: Raster Scan (Varredura em Grade)

**Princípio:** Varrer em **paralelos** (Az) salvando (Alt) depois de cada linha.

```
Varredura:
  Linha 1: Alt = 30°, Az varia 0° → 90°
  Linha 2: Alt = 31°, Az varia 0° → 90°
  ...
```

### Vantagens
✓ Cobertura retangular regular  
✓ Uniforme em ambas as direções  
✓ Fácil de dataprocess  

### Desvantagens
✗ Lento (movimento duplicado de Az + Alt)  
✗ Sobreposição desnecessária nas bordas  
✗ Menos sensível do que Lissajous

---

## Padrão 3: Lissajous (Ideal Científico)

**Princípio:** Combinar **dois movimento periódicos com razão irracional**:

$$\text{Alt}(t) = A_{alt} \sin(2\pi f_{alt} t)$$
$$\text{Az}(t) = A_{az} \sin(2\pi f_{az} t + \phi)$$

com $f_{alt} / f_{az}$ irracional (e.g., √2).

### Resultado Visual

```
Traço tipo "borboleta" que cobre área quadrada uniformemente
```

### Vantagens
✓ **Cobertura perfeitamente uniforme** (densidade ~cte)  
✓ Sensibilidade máxima por unidade tempo  
✓ Menos reexposição de pixels  
✓ Elegante matematicamente  

### Desvantagens
✗ Movimento contínuo (antena aguenta?)  
✗ Mais complexo de controlar  
✗ Software mais sofisticado  

### Cobertura de Lissajous

Para padrão com $A_{az} = A_{alt} = A$, duração $T$:

$$\text{Área} \approx (2A)^2 = 4A^2$$

Se $A = 5°$:

$$\text{Área} = 100 \text{ deg}^2$$

### Exemplo BINGO-PB

BINGO usa **híbrido Lissajous + drift**:
- Scan grande: Lissajous 5° × 5°
- Repetir cobertura: Múltiplas observações com offsets

---

## Padrão 4: Espiral

**Princípio:** Raio + ângulo aumentam **simultaneamente**:

$$r(t) = r_0 + v_r t$$
$$\theta(t) = \theta_0 + \omega t$$

Resultado: Espiral logarítmica ou Arquimediana

### Vantagens
✓ Varredura contínua  
✓ Sem "falta" de cobertura  

### Desvantagens
✗ Densidade não-uniforme (mais perto do centro)  
✗ Raramente usado em prática

---

## Construção de Mapa (Map-Making)

Uma vez com dados em múltiplos pontos $(l_i, b_i)$:

### Mapa Direto ("Binning")

Atribuir cada observação $(l, b, T)$ ao **pixel mais próximo**:

$$\text{Mapa}[\text{pixel}] = \sum_i w_i T_i$$

onde $w_i$ são pesos (inversão de variância).

### Método Iterativo (Imagem Inpainting)

Para dados **ruidosos com furos**, usar **máxima verossimilhança**:

$$\min_{\text{Mapa}} \left\| W \odot (\text{Dados} - A \times \text{Mapa}) \right\|^2 + \lambda R(\text{Mapa})$$

onde:
- $A$ = "matriz de resposta" (beam convolution)
- $R$ = regularização (suavizar)
- $W$ = pesos

---

## Efeitos de Aliasing

Se a **densidade de observação** for insuficiente:

$$\text{Nyquist} = \frac{\text{HPBW}}{2}$$

Estrutura menor do que HPBW/2 aparece como **fantasia em frequência espaçais altas**.

**Solução:** Garantir **no mínimo 2 amostras por HPBW**.

---

## Uniformidade de Sensibilidade

Na prática:

$$T_{\text{pixel}} = \frac{\sum_i n_i T_i}{\sum_i n_i}$$

onde $n_i$ é número de observações no pixel $i$.

Pixels frequentados **mais** têm menor ruído:

$$\sigma_i = \frac{1}{\sqrt{n_i}}$$

Precisa **renormalizá-los** ou aceitar variação de $\sim \sqrt{2}$ em sensibilidade.

---

## Para Aprofundar

→ **Notebook:** [04_Observations_Simulations.ipynb](../../../notebooks/04_Observations_Simulations.ipynb#Scanning-Patterns)  
→ **Mapeamento:** Stompor, Hall & Kislyakov (1998), *Imaging of the Radio Universe*  
→ **BINGO:** Merelstein et al. (strategy paper em prep)

---

## Resumo

- **Drift:** Simples, lento, faixa estreita
- **Raster:** Regular, completo, muito lento
- **Lissajous:** Ótimo (uniforme, rápido) — **Recomendado**
- **Espiral:** Novelty, raramente usado
- **Map-making:** Binning simples ou máx. verossimilhança sofisticada

**Próximo:** Vá para [12_sky_coordinates.md](./12_sky_coordinates.md) — Aonde estamos no céu?
