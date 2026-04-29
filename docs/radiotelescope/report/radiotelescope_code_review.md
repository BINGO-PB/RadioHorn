# Relatório técnico — pacote `radiotelescope`

**Data:** 14/04/2026  
**Escopo analisado:** `src/radiotelescope` (controller, runners, models, devices, utils, services)

## 1) Resumo executivo

O pacote `radiotelescope` tem uma **arquitetura promissora e bem direcionada para orquestração de observações** (hosts, devices, scheduler, tarefas e modelos tipados), mas hoje está em um estado de **maturidade intermediária**: boa separação conceitual, porém com inconsistências de implementação que impedem operação robusta ponta-a-ponta.

Em termos práticos:

- Há uma boa base de design para evoluir (modelagem com Pydantic/SQLModel, abstração de devices, runners assíncronos, docs Sphinx).
- Existem **incompatibilidades entre módulos e contratos internos** (nomenclatura de enums, assinaturas, atributos, métodos ausentes, typos), indicando refatorações parciais não concluídas.
- O pacote se beneficia bastante de um ciclo curto de estabilização: alinhar contratos + adicionar testes de integração por camada.

## 2) Estrutura atual (visão de arquitetura)

### Camadas principais

- `controller/`
  - `main.py` (`Worker`): orquestra inicialização (hosts, devices, db, runner).
  - `hosts.py` (`HostEngine`): inventário e monitoramento do host local.
  - `runners/`: execução e agendamento (`Runner`, `Scheduler`, subprocess/SSH/TCP).
  - `services/clients`: conectores remotos (SSH, TCP serial).
- `devices/`
  - `device.py`: abstração `DeviceHandler` + implementações (`Callisto`, `Usrp`, `CalibrationUnit`) + `DeviceFactory`.
- `models/`
  - Configuração e contratos de domínio (Hosts, Protocolos, Tasks, Goals, estruturas HDF5, entidades SQLModel).
- `utils/`
  - Descoberta de rede/hosts, helpers de tempo e utilidades de dataframe.
- `docs/`
  - Esqueleto de documentação Sphinx baseado em autodoc.

### Classe “central” no estado atual

Não há uma classe `RadioTelescope` única. O papel de entrypoint está concentrado no `Worker` em `controller/main.py`.

## 3) Características de design (o que está bem encaminhado)

1. **Separação por responsabilidade**
   - Host introspection (`HostEngine`), execução (`Runner`), contratos (`models`), hardware (`devices`) e clientes remotos (`services`) estão separados.

2. **Modelagem tipada de domínio**
   - Uso de Pydantic e Enums para protocolos, dispositivos, tarefas e goals.
   - Uso de SQLModel para persistência de entidades científicas/operacionais.

3. **Direção assíncrona/concurrente adequada**
   - O pacote já aponta para execução híbrida: threads, processos e corrotinas.

4. **Escalabilidade conceitual**
   - Design com `Task` + `Scheduler` + `Runner` favorece evolução para filas mais sofisticadas.

## 4) Pontos fortes (para onboarding)

- **Arquitetura pensada para operação distribuída** (localhost + remotos, protocolos múltiplos).
- **Padrão de fábrica para devices** (`DeviceFactory`) facilita extensão de hardware.
- **Modelos explícitos de configuração** (`MainConfig`, `HostConf`, `Protocol` etc.) reduzem ambiguidade de payload.
- **Presença de documentação automática** via Sphinx (base para documentação viva).
- **Integração com contexto científico** (goals, bandas, repetições, modo de observação).

## 5) Deficiências e riscos técnicos

## 5.1 Inconsistências de contrato entre módulos

- `TasksEnum` em `models/hostsModels.py` usa nomes como `CALLABLES`, `DAEMON_PROCESSES`, `CONCURRENT_PROCESSES`, etc.
- `Runner` (`controller/runners/mainRunner.py`) despacha com chaves diferentes (`CALLABLE`, `DAEMON`, `CONCURRENT_PROCESS`, `COROUTINE` etc.).
- Resultado: alto risco de tasks nunca serem despachadas corretamente.

## 5.2 Scheduler e Runner desalinhados

Em `taskScheduler.py`, `submit()` chama:

- `self.runner.run_task(task.id, task.command, *task.args, **task.kwargs)`

Mas `Runner.run_task()` espera **um objeto `Task`**.

Além disso, uso de atributos não definidos (`task.task_type`, `self.tasks`, `task.time_`, `schedule_time`), o que quebra o fluxo.

## 5.3 `Worker` incompleto/instável como entrypoint

No `controller/main.py`:

- mistura logger local + logger remoto de forma redundante;
- chamada de métodos não existentes (`_initialize_tables`, `_initialize_hosts`);
- erro de f-string em `self.localhost.HostInfo.OS["Node"]` dentro de string delimitada por aspas duplas;
- `run()` chama métodos não implementados (`update_db`, `run_queue`).

## 5.4 Classe `Observation` com falhas estruturais

Em `controller/runners/obsRunner.py`:

- typo de método (`connet_devices` vs `connect_devices`);
- uso de símbolos não definidos (`hosts`, `deviceConfig`, `get_timestampUTC`, `DeviceFactory` sem import local claro);
- montagem de tasks com referências inconsistentes (`self.self`, `hosts` vs `host`, etc.).

## 5.5 Clientes remotos com problemas de robustez/sintaxe

- `sshClient.py`: typo em exceção (`asyncssh.PermissionDeniedas`), nomes de config incompatíveis com `MainConfig` (`ssh_key_path` vs `SSH_key`).
- `TCPSerialClient.py`: f-string com aspas internas conflitantes em log de decode.

## 5.6 `utils.py` com duplicação e trechos órfãos

- Há funções duplicadas e blocos antigos comentados coexistindo.
- Parte ativa referencia símbolos que não estão importados na versão ativa (ex.: `pytz`, `datetime`, `reduce`, `gcd` em funções inferiores).
- Isso aumenta risco de erro em runtime e confusão para novos contribuidores.

## 5.7 Validação estática atual

Problemas detectados na análise estática do pacote:

- `Import "psutil" could not be resolved from source` em `controller/hosts.py`.
- `Variable not allowed in type expression` em anotação `self.HostConf: HostConf|None = HostConf`.

> Obs.: o primeiro pode ser efeito de ambiente local; o segundo é problema real de anotação/tipagem.

## 6) Impacto para quem está entrando no desenvolvimento

Hoje, o pacote apresenta **alta carga cognitiva inicial**: o design comunica uma arquitetura madura, mas vários fluxos críticos ainda não fecham em execução real sem ajustes. Para onboarding, isso gera:

- dificuldade de saber qual contrato é “a fonte da verdade”;
- tempo perdido com erros de integração entre camadas;
- menor confiança para contribuir sem regressão.

## 7) Recomendações (ordem de prioridade)

### Fase 1 — Estabilização de contratos (prioridade máxima)

1. Padronizar `TasksEnum` e o dispatcher do `Runner` com nomenclatura única.
2. Corrigir assinatura de `Scheduler.submit()` para passar objeto `Task`.
3. Definir/ajustar atributos obrigatórios de `Task` (incluindo `id`, `delay`, `sched`) e semântica de agendamento.

### Fase 2 — Tornar `Worker` operacional

1. Corrigir métodos ausentes e fluxos não implementados (`_initialize_*`, `update_db`, `run_queue`).
2. Unificar estratégia de logging (um bootstrap previsível).
3. Adicionar “startup sanity checks” (config válida, hosts, db, devices).

### Fase 3 — Fechar `Observation` e devices

1. Corrigir typos e referências indefinidas em `Observation`.
2. Garantir contrato único de `device_config` e protocolos.
3. Criar smoke test de sequência: goals -> tasks -> scheduler -> runner.

### Fase 4 — Higiene técnica e onboarding

1. Limpar `utils.py` (remover duplicações e dead code).
2. Definir guia de contribuição específico do pacote (`docs/radiotelescope/`), incluindo fluxos válidos.
3. Publicar diagrama simples de arquitetura + tabela de contratos centrais.

## 8) Plano mínimo de testes recomendado

- **Unitários**
  - `ProtocolFactory`, `MainConfig.from_json`, conversões de goals.
- **Integração leve**
  - `Scheduler + Runner` com tasks fake (`CALLABLE`, `COROUTINE`, `SUBPROCESS`).
- **Smoke E2E**
  - `Worker` em modo “dummy” com configuração local mínima e mock de remotos.

## 9) Conclusão

O pacote `radiotelescope` tem **fundamentos arquiteturais bons e aderentes ao domínio**, mas ainda precisa de uma rodada de estabilização para transformar a boa intenção de design em previsibilidade operacional.

Para novos desenvolvedores, o melhor caminho é:

1. alinhar contratos internos (Task/Runner/Scheduler),
2. estabilizar o `Worker` como entrypoint,
3. cobrir o fluxo mínimo com testes de integração.

Com isso, a base fica sólida para evoluir rapidamente em funcionalidades científicas e operação em campo.
