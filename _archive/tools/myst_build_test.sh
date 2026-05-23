#!/bin/bash
# myst_build_test.sh
# Test script for MyST build validation

set -e  # Exit on error

PROJECT_ROOT="/home/lbaros/BAROSI/PYTHONIA/BINGO-PB/Minihorn"

echo "================================================"
echo "MyST Build Validation Script"
echo "================================================"
echo ""

# Check if myst is installed
echo "1. Checking MyST installation..."
if command -v myst &> /dev/null; then
    echo "   ✅ MyST found"
    myst --version
else
    echo "   ❌ MyST not found - installing via pip..."
    pip install mystmd
fi

echo ""
echo "2. Validating myst.yml structure..."
if [ -f "${PROJECT_ROOT}/myst.yml" ]; then
    echo "   ✅ myst.yml found"
else
    echo "   ❌ myst.yml not found"
    exit 1
fi

echo ""
echo "3. Checking for required notebooks..."
NOTEBOOKS=(
    "notebooks/00_Planning.ipynb"
    "notebooks/01_Radioastronomy.ipynb"
    "notebooks/02_Spectrometers.ipynb"
    "notebooks/03_Science_Targets_Constraints.ipynb"
    "notebooks/04_Observations_Simulations.ipynb"
)

for nb in "${NOTEBOOKS[@]}"; do
    full_path="${PROJECT_ROOT}/${nb}"
    if [ -f "$full_path" ]; then
        echo "   ✅ $nb found"
    else
        echo "   ⚠️  $nb not found - this file is required!"
    fi
done

echo ""
echo "4. Checking for markdown files..."
MARKDOWN=(
    "content/02_main/01_Radioastronomy/index.md"
    "content/02_main/01_Radioastronomy/01_intro_planning.md"
    "content/02_main/01_Radioastronomy/02_signal_noise_basics.md"
    "content/02_main/01_Radioastronomy/04_antenna_theory.md"
)

for md in "${MARKDOWN[@]}"; do
    full_path="${PROJECT_ROOT}/${md}"
    if [ -f "$full_path" ]; then
        echo "   ✅ $md found"
    else
        echo "   ⚠️  $md not found - required file missing"
    fi
done

echo ""
echo "5. Building MyST project..."
cd "${PROJECT_ROOT}"
myst build --html 2>&1 | head -50

echo ""
echo "================================================"
echo "Validation Complete"
echo "================================================"
echo ""
echo "Next steps:"
echo "1. Check build output in: ${PROJECT_ROOT}/_build/html/"
echo "2. Open index.html in browser to verify navigation"
echo "3. Test Jupyter notebook execution in web interface"
echo "4. Check all cross-references are functional"
echo ""
