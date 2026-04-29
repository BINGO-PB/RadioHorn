find_package(PkgConfig)

PKG_CHECK_MODULES(PC_GR_UIRAPURU gnuradio-uirapuru)

FIND_PATH(
    GR_UIRAPURU_INCLUDE_DIRS
    NAMES gnuradio/uirapuru/api.h
    HINTS $ENV{UIRAPURU_DIR}/include
        ${PC_UIRAPURU_INCLUDEDIR}
    PATHS ${CMAKE_INSTALL_PREFIX}/include
          /usr/local/include
          /usr/include
)

FIND_LIBRARY(
    GR_UIRAPURU_LIBRARIES
    NAMES gnuradio-uirapuru
    HINTS $ENV{UIRAPURU_DIR}/lib
        ${PC_UIRAPURU_LIBDIR}
    PATHS ${CMAKE_INSTALL_PREFIX}/lib
          ${CMAKE_INSTALL_PREFIX}/lib64
          /usr/local/lib
          /usr/local/lib64
          /usr/lib
          /usr/lib64
          )

include("${CMAKE_CURRENT_LIST_DIR}/gnuradio-uirapuruTarget.cmake")

INCLUDE(FindPackageHandleStandardArgs)
FIND_PACKAGE_HANDLE_STANDARD_ARGS(GR_UIRAPURU DEFAULT_MSG GR_UIRAPURU_LIBRARIES GR_UIRAPURU_INCLUDE_DIRS)
MARK_AS_ADVANCED(GR_UIRAPURU_LIBRARIES GR_UIRAPURU_INCLUDE_DIRS)
