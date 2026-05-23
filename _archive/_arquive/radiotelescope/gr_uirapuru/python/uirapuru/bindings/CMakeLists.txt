# Copyright 2020 Free Software Foundation, Inc.
#
# This file is part of GNU Radio
#
# SPDX-License-Identifier: GPL-3.0-or-later
#

########################################################################
# Check if there is C++ code at all
########################################################################
if(NOT uirapuru_sources)
    message(STATUS "No C++ sources... skipping python bindings")
    return()
endif(NOT uirapuru_sources)

########################################################################
# Check for pygccxml
########################################################################
gr_python_check_module_raw("pygccxml" "import pygccxml" PYGCCXML_FOUND)

include(GrPybind)

########################################################################
# Python Bindings
########################################################################

list(APPEND uirapuru_python_files python_bindings.cc)

gr_pybind_make_oot(uirapuru ../../.. gr::uirapuru "${uirapuru_python_files}")

# copy bindings extension for use in QA test module
add_custom_command(
    TARGET uirapuru_python
    POST_BUILD
    COMMAND ${CMAKE_COMMAND} -E copy $<TARGET_FILE:uirapuru_python>
            ${PROJECT_BINARY_DIR}/test_modules/gnuradio/uirapuru/)

install(
    TARGETS uirapuru_python
    DESTINATION ${GR_PYTHON_DIR}/gnuradio/uirapuru
    COMPONENT pythonapi)
