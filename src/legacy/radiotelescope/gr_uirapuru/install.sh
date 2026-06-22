#!/bin/bash
echo "Installing Uirapuru OOT modules"
rm -fr build/
mkdir build
cmake ./ -DCMAKE_INSTALL_PREFIX="$CONDA_PREFIX"
make
make install
echo "Done!"