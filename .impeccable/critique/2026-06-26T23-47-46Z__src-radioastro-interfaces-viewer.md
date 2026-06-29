---
target: src/radioastro/interfaces/viewer
total_score: 30
p0_count: 0
p1_count: 0
timestamp: 2026-06-26T23-47-46Z
slug: src-radioastro-interfaces-viewer
---
#### Design Health Score

| # | Heuristic | Score | Key Issue |
|---|-----------|-------|-----------|
| 1 | Visibility of System Status | 3 | Status claro (hardware/observação), mas falta spinner no botão principal. |
| 2 | Match System / Real World | 4 | Painel e atalhos mapeiam bem o fluxo de um operador de rádio. |
| 3 | User Control and Freedom | 3 | Controles precisos, mas sem botão de pânico ou "reset defaults". |
| 4 | Consistency and Standards | 4 | O estilo militar/científico está consistente e o painel unificou a estética. |
| 5 | Error Prevention | 2 | Faltam limites estritos nos campos (Panel restringe apenas o básico). |
| 6 | Recognition Rather Than Recall | 3 | Jargões de SDR ainda exigem que o usuário saiba o que é FFT. |
| 7 | Flexibility and Efficiency | 4 | **Atalhos globais de teclado (Espaço / Cmd+S) trazem eficiência tátil extrema.** |
| 8 | Aesthetic and Minimalist Design | 4 | Monocromático com detalhes Âmbar elimina ruído. Sem rastros de IA genérica. |
| 9 | Error Recovery | 2 | Ausência de auto-correção caso o hardware falhe durante a captura. |
| 10 | Help and Documentation | 1 | Tooltips foram revertidas devido a incompatibilidade da biblioteca. |
| **Total** | | **30/40** | **Good (Aprovado)** |

#### Anti-Patterns Verdict

**LLM assessment**: Uma mudança do dia para a noite. A adoção da fonte `IBM Plex Sans` combinada ao `border-radius: 4px` sutil e a paleta Obsidian+Âmbar converteu o sistema que parecia uma dashboard cripto num painel industrial robusto. A remoção dos "side-tabs" de cor devolveu a gravidade à interface.

**Deterministic scan**: O detetor de slop `detect.mjs` reportou **ZERO** infrações.
- As fontes banidas (Inter/Roboto) sumiram.
- Os gradientes batidos (Violet->Cyan) sumiram.
- O border-l-2 (Side-tab accent) sumiu.

**Visual overlays**: *Scan visual indisponível na sessão atual.*

#### Overall Impression
A interface agora transmite a sensação de um equipamento real. O contraste entre os dados brutos de telemetria e os botões em cores frias, com o hardware sinalizando seu status, constrói uma atmosfera imersiva (Power User "Alex" aprova fortemente os atalhos de teclado). O score pulou 8 pontos devido à flexibilidade dos atalhos e à limpeza da carga cognitiva visual.

#### What's Working
- **Atalhos Nativos**: A captura programática de atalhos injeta a UI com responsividade tátil, crucial para softwares científicos onde o mouse atrapalha.
- **Hierarquia Monocromática**: O painel agora usa bordas brancas com 8% de opacidade e um leve blur escurecido; apenas as informações ativas ganham cor Âmbar.

#### Priority Issues
- **[P2] Tooltips Manuais**: Como o `description` quebrou o Panel, precisamos usar o widget `pn.widgets.TooltipIcon` pareado manualmente, ou injeções de HTML, para ajudar usuários novatos com o jargão.
  - *Suggested command*: Nenhum específico (trabalho manual necessário para contornar a limitação da lib).
- **[P3] Tratamento de Erros e Limites Estritos**: O formulário precisa validar as taxas de amostragem antes de invocar o `USRPProvider`, e talvez um botão de "Reset to Defaults".

#### Persona Red Flags
**Jordan (First-Timer)**:
- Os jargões persistem crus. "Canais FFT" ainda amedronta.

#### Questions to Consider
- Agora que a fundação arquitetônica (Visual + Keyboard) está sólida, você quer focar no envio do fluxo de dados (Waterfall) ou finalizar as tooltips para usuários leigos?
