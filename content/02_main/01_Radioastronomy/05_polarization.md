---
subject: Radioastronomia
topic: Polarização e Parâmetros de Stokes
duration: 30 min
level: ⭐⭐
prerequisite: Teoria eletromagnética, álgebra vetorial
---

# Polarização em Radioastronomia

## Contexto

Ondas eletromagnéticas oscilam em **duas dimensões perpendiculares ao eixo de propagação**. Radioastrônomos medem ambas para recuperar informação completa.

→ **Antena:** [04_antenna_theory.md](./04_antenna_theory.md)  
→ **Notebook:** [01_Radioastronomy.ipynb](../../../notebooks/01_Radioastronomy.ipynb#Polarization)

---

## Campo Eletromagnético

Uma onda se propaga na direção $z$ com componentes:**
$$\vec{E}(t) = E_x(t) \hat{x} + E_y(t) \hat{y}$$

A **polarização** descreve como $E_x$ e $E_y$ variam no tempo.

---

## Tipos de Polarização

### 1. Linear
As duas componentes oscilam **em fase**:
$$E_x = E_{x0} \cos(\omega t)$$
$$E_y = E_{y0} \cos(\omega t)$$

Resultado: Oscilação em linha reta em ângulo $\phi = \arctan(E_{y0}/E_{x0})$

### 2. Circular
Magnitudes iguais, **90° de fase**:
$$E_x = E_0 \cos(\omega t)$$
$$E_y = \pm E_0 \sin(\omega t)$$

Resultado: Helicidade (rotação horária ou anti-horária)

### 3. Elíptica
Caso geral (magnitudes e fases arbitrárias) — mais comum em astrofísica.

---

## Receptores Dua Polarização

A maioria dos radiotelescópios modernos mede **duas componentes lineares ortogonais**:

$$\vec{E} = \begin{pmatrix} e_X \\ e_Y \end{pmatrix} \quad \text{(complexas)}$$

Exemplo: BINGO-PB tem receptores dupla-polarização (X e Y).

---

## Parâmetros de Stokes

Os **parâmetros de Stokes** são uma forma padrão de descrever o estado de polarização. Dados $e_X$ e $e_Y$ (complexos):

$$I = |e_X|^2 + |e_Y|^2 \quad \text{(intensidade total)}$$

$$Q = |e_X|^2 - |e_Y|^2 \quad \text{(polarização X vs Y)}$$

$$U = 2 \text{Re}(e_X e_Y^*) \quad \text{(polarização diagonal)}$$

$$V = 2 \text{Im}(e_X e_Y^*) \quad \text{(polarização circular)}$$

### Interpretação

| Parâmetro | Significado | Intervalo |
|-----------|------------|-----------|
| **I** | Fluxo total não-polarizado | $I \geq 0$ |
| **Q** | Excesso X sobre Y | $-I \leq Q \leq I$ |
| **U** | Excesso diagonal | $-I \leq U \leq I$ |
| **V** | Excesso circular | $-I \leq V \leq I$ |

### Grau de Polarização

$$p = \frac{\sqrt{Q^2 + U^2 + V^2}}{I}$$

**Valores:**
- $p = 0$: Completamente não-polarizado
- $0 < p < 1$: Parcialmente polarizado
- $p = 1$: Completamente polarizado

---

## Rotação de Faraday

Um efeito crucial: **campos magnéticos** no meio entre fonte e observador **rotacionam a polarização linear**:

$$\phi = \text{RM} \lambda^2$$

onde:
- $\phi$ = ângulo de rotação [rad]
- $\text{RM}$ = medida de rotação [rad⋅m²]
- $\lambda$ = comprimento de onda [m]

### Observação Prática

Para HI 21 cm ($\lambda = 0.21$ m):
$$\phi = \text{RM} \times (0.21)^2 = 0.044 \times \text{RM}$$

**Implicação:** Campos magnéticos galácticos **rotacionam** a polarização de fontes distantes — ferramenta de magneto-astrofísica!

---

## Aplicação BINGO-PB

BINGO-PB mede:
- **Stokes I** principalmente (buscando HI)
- **Stokes Q, U, V** para:
  - Detectar fontes polarizadas
  - Estudar campos magnéticos (via RM)
  - Remover efeitos de RFI polarizado

### Dados Típicos

```
Observação: Ponto no céu
Saída: (I, Q, U, V) em função de (frequência, tempo)

Exemplo: Uma fonte extragaláctica
I = 100 mJy
Q = 5 mJy (5% linear)
U = 2 mJy
V = < 0.1 mJy (circular negligenciável)
RM = 50 rad⋅m² → Gradual rotação de Q,U com frequência
```

---

## Matriz Jones

Para operações de hardware (receptores, filtros), a **matriz Jones** descreve como a polarização é transformada:

$$\begin{pmatrix} e'_X \\ e'_Y \end{pmatrix} = \begin{pmatrix} J_{XX} & J_{XY} \\ J_{YX} & J_{YY} \end{pmatrix} \begin{pmatrix} e_X \\ e_Y \end{pmatrix}$$

**Exemplo:** Rotação de 45°:
$$J = \frac{1}{\sqrt{2}} \begin{pmatrix} 1 & -1 \\ 1 & 1 \end{pmatrix}$$

---

## Matrix Mueller

Para dados **incoerentes** (múltiplas amostras), usamos **matriz Mueller** (4×4):

$$\begin{pmatrix} I' \\ Q' \\ U' \\ V' \end{pmatrix} = \begin{pmatrix} M_{11} & M_{12} & \cdots & M_{14} \\ \vdots & \ddots & \vdots \\ M_{41} & \cdots & \ddots & M_{44} \end{pmatrix} \begin{pmatrix} I \\ Q \\ U \\ V \end{pmatrix}$$

**Aplicação:** Modelar degradação de polarização através da cadeia de recepção.

---

## Para Aprofundar

→ **Notebook:** [01_Radioastronomy.ipynb](../../../notebooks/01_Radioastronomy.ipynb#Stokes-Parameters)  
→ **Próximo:** [06_spectrometer_design.md](./06_spectrometer_design.md) — Como medir esses sinais  
→ **Referência:** Thompson, Moran & Swenson (2017), Ch. 6

---

## Resumo

- **Polarização** descreve orientação do campo E perpendicular à propagação
- **Parâmetros de Stokes** (I, Q, U, V) são forma padrão de quantificar
- **Rotação de Faraday** permite estudar campos magnéticos
- **Dupla-polarização** (X, Y) é padrão em radiotelescópios modernos

**Próximo:** Vá para [06_spectrometer_design.md](./06_spectrometer_design.md) — Instrumentação
