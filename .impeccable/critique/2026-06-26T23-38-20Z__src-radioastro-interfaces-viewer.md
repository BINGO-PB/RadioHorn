---
target: src/radioastro/interfaces/viewer
total_score: 22
p0_count: 0
p1_count: 2
timestamp: 2026-06-26T23-38-20Z
slug: src-radioastro-interfaces-viewer
---
#### Design Health Score

| # | Heuristic | Score | Key Issue |
|---|-----------|-------|-----------|
| 1 | Visibility of System Status | 3 | Status de hardware bem posicionado, mas faltam loaders nos botões. |
| 2 | Match System / Real World | 3 | Terminologia adequada (SDR, FFT), mas muito técnica sem ajuda. |
| 3 | User Control and Freedom | 2 | Não há botão de "Resetar Padrões" para os parâmetros. |
| 4 | Consistency and Standards | 3 | Estética Sci-Fi agora está consistente no painel. |
| 5 | Error Prevention | 2 | Faltam validações explícitas (ex: frequência fora do range). |
| 6 | Recognition Rather Than Recall | 3 | Opções visíveis, mas jargões exigem recall de rádio-operação. |
| 7 | Flexibility and Efficiency | 1 | Nenhuma hotkey ou atalho de teclado configurado. |
| 8 | Aesthetic and Minimalist Design | 2 | Layout limpo, mas os 'Side-tabs' e gradientes poluem a pureza. |
| 9 | Error Recovery | 2 | Mensagens de erro de hardware não são acionáveis no momento. |
| 10 | Help and Documentation | 1 | Não há tooltips ou guias na tela. |
| **Total** | | **22/40** | **Acceptable (Precisa de melhorias)** |

#### Anti-Patterns Verdict

**LLM assessment**: A estrutura do painel melhorou com a remoção dos `pn.Card`, mas o uso da fonte `Inter` para o texto base, somado ao forte uso de tons Cyberpunk (Cyan e Violeta), ainda remetem àquela estética genérica "Sci-Fi gerado por IA".

**Deterministic scan**: O detetor `detect.mjs` confirmou exatamente isso. Foram detectadas 4 violações:
- **Side-tab accent border** (`border-l-2`) usado tanto na Sidebar principal quanto nas classes `.science-panel`. (O detetor odeia isso).
- **Overused font**: A fonte `Inter` foi acusada de ser batida demais.
- **AI color palette**: O gradiente `from-violet-600` e o uso exaustivo de Cyan no fundo escuro foi sinalizado como o maior clichê de IA.

**Visual overlays**: *Scan visual indisponível na sessão atual (Automação de browser não executada).*

#### Overall Impression
O painel tem uma boa fundação espacial (graças ao respiro adicionado anteriormente), mas a camada de estilo (cores, tipografia de suporte e bordas) ainda grita "UI genérica". O maior potencial agora é amadurecer a paleta e os detalhes arquitetônicos.

#### What's Working
- **Respiro no Layout**: A ausência dos cartões do Panel e os respiros introduzidos funcionam muito bem para organizar os grupos (Identificação, RF, Digital).
- **Fontes Display e Data**: O uso da `Orbitron` nos cabeçalhos e da `Fira Code` nos dados quebrou bem o marasmo tipográfico anterior.

#### Priority Issues
- **[P1] A Síndrome do "Cyan Neon e Borda Lateral"**: As bordas laterais coloridas (`border-l-2`) e os gradientes roxos dão um ar de site barato de startup de cripto, não de um console militar/científico real.
  - *Why it matters*: Destrói a imersão premium.
  - *Fix*: Remover o `border-l-2` dos botões e painéis, e adotar uma cor de destaque única, sóbria e não tão saturada.
  - *Suggested command*: `$impeccable colorize` ou `$impeccable shape`

- **[P1] Fonte Base Genérica**: A fonte `Inter` foi pega pelo detetor.
  - *Why it matters*: Inter é a fonte padrão do mundo; não tem a personalidade técnica que este projeto exige.
  - *Fix*: Substituir a `Inter` por uma sans-serif mais industrial (ex: `Geist Mono`, `IBM Plex Sans` ou `Chivo`).
  - *Suggested command*: `$impeccable typeset`

- **[P2] Carga Cognitiva via Jargão (SDR)**: Todos os parâmetros de RF (Srate, FFT, Integ) estão expostos sem "Progressive Disclosure" ou tooltips.
  - *Why it matters*: Assusta usuários iniciantes (Persona Jordan).
  - *Fix*: Agrupar os mais avançados num modal ou adicionar ícones de tooltip `(?)`.
  - *Suggested command*: `$impeccable clarify`

- **[P2] Fluxo de Uso Rígido (Sem Atalhos)**: O power user (Alex) odeia usar o mouse para clicar em "Iniciar".
  - *Why it matters*: Um console científico exige agilidade e eficiência tátil.
  - *Fix*: Implementar `Spacebar` para iniciar/parar e `Cmd+S` para salvar config.
  - *Suggested command*: `$impeccable adapt`

#### Persona Red Flags
**Alex (Power User)**:
- Não há atalhos de teclado (ex: apertar barra de espaço para iniciar a observação SDR). Vai achar o fluxo engessado.
- Os botões de ação estão na base (registro), obrigando rolagem ou deslocamento constante do mouse.

**Jordan (First-Timer)**:
- "Backend Digital"? "Calibração"? O usuário vai travar nas siglas. Faltam tooltips explicando o que significa "Tamanho da FFT".

#### Minor Observations
- O relógio no topo direito e o status "Simulação" em esmeralda funcionam bem, mas talvez devessem usar a fonte de dados (Fira Code) em vez da fonte de texto.

#### Questions to Consider
- E se o painel usasse apenas uma cor neutra e uma única cor vibrante (ex: Âmbar) para alertas e estado ativo, no lugar de usar Azul, Verde e Roxo misturados?
- Como o sistema poderia guiar o operador na configuração do SDR sem que ele tenha que saber o significado de todos os botões de antemão?
