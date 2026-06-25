import socket
import subprocess
import warnings
from datetime import timedelta
from io import StringIO
from ipaddress import ip_address, ip_network

import numpy as np
import pandas as pd
import psutil

from _archive._arquive.radiotelescope.models import FileObserver as Library
from _archive._arquive.radiotelescope.models import HostConf


def _get_local_ips():
    local_ips = []
    for interface, addrs in psutil.net_if_addrs().items():
        for addr in addrs:
            if addr.family == socket.AF_INET:
                local_ips.append(addr.address)
    return local_ips


def _is_local_machine(ip_list: list[str]) -> bool:
    local_ips = _get_local_ips()
    return any(ip in local_ips for ip in ip_list)


def time_formatter(td: timedelta) -> str:
    total_seconds = int(td.total_seconds())

    if total_seconds < 60:
        return f"{total_seconds} segundos"
    elif total_seconds < 3600:
        minutes = total_seconds // 60
        return f"{minutes} minutos"
    elif total_seconds < 86400:
        hours = total_seconds // 3600
        return f"{hours} horas"
    else:
        days = total_seconds // 86400
        return f"{days} dias"


def _online_hosts(remotes: list[HostConf]) -> list[HostConf]:
    remotes_updated = []
    for remote in remotes:
        remotes_updated.append(_is_online(remote))
    return remotes


def _is_online(remote: HostConf) -> HostConf:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(5)
    protocols = [
        protocol
        for protocol in remote.Protocols
        if protocol.interface_type in ["LAN", "WAN", "NET"]
    ]
    _proto = []
    for protocol in protocols:
        try:
            s.connect((protocol.addr[0], int(protocol.addr[1])))
            _proto.append(protocol.model_copy(update={"status": True}))
        except OSError:
            _proto.append(protocol.model_copy(update={"status": False}))
        finally:
            s.close()
            remote.Protocols = _proto
    return remote


def _reachable_hosts(
    remotes: list[HostConf], networks: list[list[str]]
) -> list[HostConf]:
    remotes_updated = []
    for remote in remotes:
        remote_IPS = [
            proto.addr[0]
            for proto in remote.Protocols
            if proto.interface_type in ["LAN", "WAN", "NET"]
        ]
        _reachable = any(_is_lan(IP, networks) for IP in remote_IPS)
        remotes_updated.append(remote.model_copy(update={"is_reachable": _reachable}))
    return remotes_updated


def _is_lan(IP: str, networks: list[list[str]]) -> bool:
    for network in networks:
        _reachable = ip_network((network[0], network[1]), strict=False).overlaps(
            ip_network(ip_address(IP))
        )
    return _reachable


def _get_libraries_versions(libraries: list[str]) -> list[Library]:
    warnings.resetwarnings()
    warnings.simplefilter("ignore", SyntaxWarning)
    result_c = subprocess.run(["conda", "list"], capture_output=True, text=True)  # noqa: S603, S607
    result_p = subprocess.run(
        ["poetry", "show"],
        capture_output=True,
        text=True,  # noqa: S603, S607
    )
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        conda = pd.read_table(
            StringIO(result_c.stdout), sep=r"\s+", comment="#", header=None
        )
        conda["Fonte"] = "conda"
        conda.columns = ["Name", "Version", "Build", "Channel", "Fonte"]
        poetry = pd.read_table(
            StringIO(result_p.stdout),
            sep=r"\s+",
            comment="#",
            header=None,
            usecols=[0, 1, 2],
        )
    poetry["Fonte"] = "poetry"
    poetry.columns = ["Name", "Version", "Descr", "Fonte"]
    df = pd.concat(
        [
            conda[["Name", "Version", "Fonte"]],
            poetry[["Name", "Version", "Fonte"]],
        ]
    )

    software_list = libraries
    objs = (
        df.drop_duplicates(subset=["Name", "Version"])
        .query("Name in @software_list")
        .reset_index(drop=True)
        .drop_duplicates(subset=["Name"])
        .sort_values(by="Name")
        .drop(columns=["Fonte"])
        .to_dict(orient="records")
    )
    libraries = [Library.model_validate(obj) for obj in objs]
    return libraries


# #!/usr/bin/env python
# ###############################################################################
# # utils.py
# # AUTHOR: LUCIANO BAROSI
# # LAST MODIFIED: 20.11.2024
# # DESCRIPTION: This module contains utility functions for the radiotelescope
# # LICENSE: MIT
# ###############################################################################

# __version__ = "1.0.0"

# import logging
# import socket
# import subprocess
# import warnings
# from datetime import datetime, timedelta
# from functools import reduce
# from io import StringIO
# from ipaddress import ip_address, ip_network
# from math import gcd

# import numpy as np
# import pandas as pd
# import pytz

# from radiotelescope.models import HostConf, Software

# logger = logging.getLogger(__name__)


def _get_timestampUTC(self, timezone="America/Recife"):
    timezone = pytz.timezone(self.params["timezone"])
    return timezone.localize(datetime.now()).astimezone(pytz.utc).replace(tzinfo=None)


def to_UTC(self, timestamp):
    timezone = pytz.timezone(self.params["timezone"])
    return timezone.localize(timestamp).astimezone(pytz.utc).replace(tzinfo=None)


def list2Model(Model, params, idxs, factory=None, fields=None):
    model_fields = list(Model.model_fields.keys())
    if fields is not None:
        idxs = [model_fields.index(field) for field in fields]
    fields = model_fields[idxs[0] : idxs[-1]]
    model_dict = [dict(zip(fields, conn, strict=False)) for conn in params]
    if factory is None:
        try:
            return [Model(**model_dict)]
        except Exception:
            print("Ups, não deu certo")
            return None
    else:
        try:
            return factory()(model_dict)
        except Exception:
            print("Ups, não deu certo")
            return None


def gcd_multiple(numbers):
    return reduce(gcd, numbers)


def normalize_periods(periods):
    # Converta os períodos para segundos
    periods_in_seconds = periods.dt.total_seconds().astype(int)

    # Verifique se todos os períodos são iguais
    if len(set(periods_in_seconds)) == 1:
        return periods

    # Encontre o GCD dos períodos em segundos
    gcd_value = gcd_multiple(periods_in_seconds)

    # Normalize os períodos dividindo pelo GCD
    normalized_periods = periods_in_seconds // gcd_value

    # Converta de volta para timedelta
    normalized_periods = pd.to_timedelta(normalized_periods, unit="s")

    # Verifique a unidade razoável para conversão
    if gcd_value >= 86400:  # 86400 segundos em um dia
        unit = "D"
    elif gcd_value >= 3600:  # 3600 segundos em uma hora
        unit = "h"
    else:
        unit = "s"

    # Converta para a unidade razoável
    normalized_periods = normalized_periods / np.timedelta64(1, unit)

    return normalized_periods


def expand_df(df):
    df = df.assign(
        **{
            f"{col}_{i}": df[col].apply(
                lambda x: x[i] if isinstance(x, list) else {col: lambda x: x}
            )
            for col in df.select_dtypes(include="object")
            for i in range(
                max(df[col].apply(lambda x: len(x) if isinstance(x, list) else 0))
            )
        }
    )
    return df


def get_params(**kwargs):
    return {
        "sample_rate": kwargs.get("sample_rate", "None"),
        "freq": kwargs.get("freq", "None"),
        "modes": kwargs.get("modes", "None"),
        "band": _get_band(
            kwargs.get("sample_rate", "None"), kwargs.get("freq", "None")
        ),
    }


def set_bands(sample_rate, freq_range, fraction=0.8):
    width = sample_rate * fraction
    bands = []
    for rng in freq_range:
        if isinstance(rng, list):
            _band = _set_bands(sample_rate, rng, fraction)
            bands = bands + _band
        else:
            break
    freqs = [np.mean(np.array(band), dtype=int) for band in bands]
    bands = [[idx, freqs[idx], band] for idx, band in enumerate(bands)]
    return bands


def _set_bands(sample_rate, freq_range, fraction=0.8):
    width = sample_rate * fraction
    n_int = np.ceil((freq_range[1] - freq_range[0]) / width).astype(int)
    if n_int < 2:
        n_int = 2
    limits = np.linspace(freq_range[0], freq_range[1], n_int, endpoint=True, dtype=int)
    bands = [[a, b] for a, b in zip(limits[:-1], limits[1:], strict=False)]

    # bands = [[idx, freqs[idx], band] for idx, band in enumerate(bands)]
    return bands


def _get_band(sample_rate, freq, fraction=0.8):
    width = sample_rate * fraction
    limits = np.arange(1150, 1301, width)
    bands = [[a, b] for a, b in zip(limits[:-1], limits[1:], strict=False)] + [
        [1410, 1430]
    ]
    for i, band in enumerate(bands):
        if freq >= band[0] and freq <= band[1]:
            _band = i
            break
    return i, band, len(bands)


def time_formatter(td: timedelta) -> str:
    total_seconds = int(td.total_seconds())

    if total_seconds < 60:
        return f"{total_seconds} segundos"
    elif total_seconds < 3600:
        minutes = total_seconds // 60
        return f"{minutes} minutos"
    elif total_seconds < 86400:
        hours = total_seconds // 3600
        return f"{hours} horas"
    else:
        days = total_seconds // 86400
        return f"{days} dias"


def _is_port_open(ip: str, port: int) -> bool:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(5)
    try:
        s.connect((ip, port))
        return True
    except OSError:
        return False
    finally:
        s.close()


def _online_hosts(remotes: list[HostConf]) -> list[HostConf]:
    updated_remotes = []
    for remote in remotes:
        for addr in remote.IP:
            name = next(iter(addr))
            IP = addr[name]
            proto = [proto for proto in remote.Protocols if proto["Name"] == "TCP"]
            ports = [proto for proto in remote.Protocols]
            for port in ports:
                try:
                    logger.info(
                        f"Trying to connect to {remote.Name} on addr {IP}:{port}"
                    )
                    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    s.settimeout(5)
                    s.connect((IP, port))
                    protocols = [proto, *[_proto for _proto in remote.Protocols]]
                    remote = remote.model_copy(
                        update={
                            "is_online": remote.is_online.append("Open"),
                            "IP": addr,
                            "Protocols": protocols,
                        }
                    )
                except OSError:
                    remote = remote.model_copy(
                        update={"is_online": remote.is_online.append("Closed")}
                    )
                finally:
                    s.close()
                    is_online = _is_port_open(IP, port)
                    remote = remote.model_copy(
                        update={"is_online": is_online, "IP": addr}
                    )
                    if is_online:
                        break
        updated_remotes.append(remote)
    return updated_remotes


def _reachable_hosts(
    remotes: list[HostConf], networks: list[list[str]]
) -> list[HostConf]:
    remotes_updated = []
    for remote in remotes:
        for addr in remote.IP:
            name = next(iter(addr))
            is_reachable = _is_lan(addr[name], networks)
            remote.model_copy(update={"is_reachable": is_reachable, "IP": addr})
            if is_reachable:
                break
    return remotes_updated


def _is_lan(IP: str, networks: list[list[str]]) -> bool:
    for network in networks:
        _reachable = ip_network((network[0], network[1]), strict=False).overlaps(
            ip_network(ip_address(IP))
        )
    return _reachable


# def _get_libraries_versions(libraries: list[str]) -> list[Software]:
#     warnings.resetwarnings()
#     warnings.simplefilter("ignore", SyntaxWarning)
#     result_c = subprocess.run(["conda", "list"], capture_output=True, text=True)
#     result_p = subprocess.run(
#         ["poetry", "show"],
#         capture_output=True,
#         text=True,
#     )
#     with warnings.catch_warnings():
#         warnings.simplefilter("ignore")
#         conda = pd.read_table(
#             StringIO(result_c.stdout), sep=r"\s+", comment="#", header=None
#         )
#         conda["Fonte"] = "conda"
#         conda.columns = ["Name", "Version", "Build", "Channel", "Fonte"]
#         poetry = pd.read_table(
#             StringIO(result_p.stdout),
#             sep=r"\s+",
#             comment="#",
#             header=None,
#             usecols=[0, 1, 2],
#         )
#     poetry["Fonte"] = "poetry"
#     poetry.columns = ["Name", "Version", "Descr", "Fonte"]
#     df = pd.concat([
#         conda[["Name", "Version", "Fonte"]],
#         poetry[["Name", "Version", "Fonte"]],
#     ])

#     software_list = Software
#     objs = (
#         df.drop_duplicates(subset=["Name", "Version"])
#         .query("Name in @software_list")
#         .reset_index(drop=True)
#         .drop_duplicates(subset=["Name"])
#         .sort_values(by="Name")
#         .drop(columns=["Fonte"])
#         .to_dict(orient="records")
#     )
#     libraries = [Software.model_validate(obj) for obj in objs]
#     return libraries
