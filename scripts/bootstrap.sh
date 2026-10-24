#!/usr/bin/env bash
#
# Prepara o workspace de desenvolvimento do Minihorn:
#   RADIOHORN_PROJECT/
#   ├── Minihorn/     (este repositório)
#   ├── rfstream/     (BINGO-PB/rfstream)
#   └── bingo_sdhdf/  (BINGO-PB/bingo_sdhdf)
#
# Uso:
#   ./scripts/bootstrap.sh          # clona (se preciso) e sincroniza
#   ./scripts/bootstrap.sh --update # atualiza os irmãos e re-sincroniza
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PARENT="$(dirname "$ROOT")"
RFSTREAM_COMMIT="9cb41708d36ef69007713eb8b0f1fc0123378103"
BINGO_SDHDF_COMMIT="bf333545153ba15f756d3c1c414d6ea84d4e97f4"
UPDATE="${1:-}"

clone_or_update() {
  local name="$1" url="$2" commit="$3"
  local target="$PARENT/$name"
  if [[ -d "$target/.git" ]]; then
    if [[ "$UPDATE" == "--update" ]]; then
      echo "→ Atualizando $name"
      git -C "$target" fetch --quiet origin
    fi
  else
    echo "→ Clonando $name"
    git clone --quiet "$url" "$target"
  fi
  git -C "$target" checkout --quiet "$commit"
}

clone_or_update rfstream https://github.com/BINGO-PB/rfstream "$RFSTREAM_COMMIT"
clone_or_update bingo_sdhdf https://github.com/BINGO-PB/bingo_sdhdf "$BINGO_SDHDF_COMMIT"

cd "$ROOT"
echo "→ uv sync"
uv sync

echo
echo "Pronto. Rode a interface com:  uv run radioastro-viewer"
echo "Efemérides do Skyfield em:     $ROOT/data/skyfield"
