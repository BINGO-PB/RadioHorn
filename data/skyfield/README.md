# Efemérides do Skyfield

`de421.bsp` é a efeméride planetária usada pelo planejamento de observação
(`SkyfieldProvider`). O Minihorn resolve o arquivo nesta ordem:

1. `MINIHORN_SKYFIELD_EPHEMERIS` (caminho completo do `.bsp`);
2. `MINIHORN_SKYFIELD_DIR` (diretório; padrão `data/skyfield`);
3. `data/skyfield/de421.bsp` do repositório;
4. download automático do JPL para `data/skyfield`, caso o arquivo não exista.

O arquivo tem ~17 MB e é versionado para que a suíte rode offline.
