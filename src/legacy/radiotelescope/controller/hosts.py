import grp
import ipaddress
import os
import platform
from datetime import datetime

import numpy as np
import psutil

from _archive._arquive.radiotelescope.models import HostInfo
from _archive._arquive.radiotelescope.utils.utils import time_formatter


class HostEngine:
    def __init__(self, HostConf=None, local: bool = True):
        self.props = self.get_host_properties()
        self.creation_time = datetime.now()
        self.HostInfo: HostInfo = None
        self.HostConf: HostConf | None = HostConf
        self.local = local
        if self.local:
            self.HostInfo = HostInfo(**self.props)

    @staticmethod
    def _is_container():
        # Check for the .dockerenv file
        if os.path.exists("/.dockerenv"):
            return True
        # Check for Docker-specific cgroup entries
        try:
            with open("/proc/self/cgroup") as f:
                return any("docker" in line for line in f)
        except FileNotFoundError:
            pass
        return False

    @staticmethod
    def _get_OS_info():
        uname = platform.uname()
        return {
            "System": uname.system,
            "Container": HostEngine._is_container(),
            "Node": uname.node,
            "release": uname.release,
            "version": uname.version,
            "python_version": platform.python_version(),
        }

    @staticmethod
    def _get_CPU_info():
        uname = platform.uname()
        return {
            "Machine": uname.machine,
            "Processor": uname.processor,
            "Total cores": psutil.cpu_count(),
            "Clock": psutil.cpu_freq().current,
        }

    @staticmethod
    def _get_MEM_info():
        mem = psutil.virtual_memory()
        swap = psutil.swap_memory()
        return {
            "RAM": {
                "Total": mem.total,
                "Available": mem.available,
                "Used": mem.used,
                "Percentage": mem.percent,
            },
            "Swap": {
                "Total": swap.total,
                "Used": swap.used,
                "Free": swap.free,
                "Percentage": swap.percent,
            },
        }

    @staticmethod
    def _get_DISK_info():
        partitions = [
            partition.mountpoint
            for partition in psutil.disk_partitions()
            if ("loop" not in partition.device) and ("snap" not in partition.device)
        ]
        disk_info = {}
        for partition in partitions:
            disk = psutil.disk_usage(partition)
            disk_prop = {
                "Total": disk.total,
                "Used": disk.used,
                "Free": disk.free,
                "Percentage": disk.percent,
            }
            disk_info[partition] = disk_prop
        return disk_info

    @staticmethod
    def _is_localIP(addr):
        return ipaddress.ip_address(addr.address).is_private

    @staticmethod
    def _get_NET_info():
        nets = [
            {iface: {**addr._asdict(), "Local": HostEngine._is_localIP(addr)}}
            for iface, addrs in psutil.net_if_addrs().items()
            for addr in addrs
            if addr.family == 2
        ]
        return nets

    @staticmethod
    def _get_USER_info():
        user = os.environ["USER"]
        gids = os.getgroups()
        groups = [group.gr_name for group in grp.getgrall() if group.gr_gid in gids]
        return {"User": user, "Groups": groups}

    def get_host_properties(self):
        host_info = {
            "OS": HostEngine._get_OS_info(),
            "CPU": HostEngine._get_CPU_info(),
            "MEM": HostEngine._get_MEM_info(),
            "DISK": HostEngine._get_DISK_info(),
            "NET": HostEngine._get_NET_info(),
            "USER": HostEngine._get_USER_info(),
        }
        return host_info

    def _get_total_disk(self):
        free = sum([disk["Free"] for _, disk in self.props["DISK"]().items()]) / (
            1024**3
        )
        total = sum([disk["Total"] for _, disk in self.props["DISK"]().items()]) / (
            1024**3
        )
        return {
            "Total": total,
            "Free": free,
            "Percentage": np.round(free / total * 100, 2),
        }

    def _get_running_conns(self):
        conns = [
            {key: psutil.Process(conn.pid).as_dict()[key]}
            for conn in psutil.net_connections()
            for key in psutil.Process(conn.pid).as_dict()
            if (
                conn.pid is not None
                and psutil.Process(conn.pid).status() == psutil.STATUS_RUNNING
                and key
                not in [
                    "io_counters",
                    "environ",
                    "pthreads",
                    "threads",
                    "memory_full_info",
                    "memory_maps",
                    "cpu_percent",
                    "cpu_times",
                    "connections",
                    "open_files",
                ]
            )
        ]
        return conns

    def monitor(self, target):
        disk_mon = self._get_total_disk()
        cpu_load = {
            {dt: avg}
            for dt, avg in zip(
                ["1 min", "5 min", "15 min"], psutil.getloadavg(), strict=False
            )
        }
        conns = [
            psutil.Process(conn.pid)
            for conn in psutil.net_connections()
            if conn.pid is not None
            and psutil.Process(conn.pid).status() == psutil.STATUS_RUNNING
        ]
        elapsed = time_formatter(datetime.now() - self.creation_time)
        params = {
            "Disk": disk_mon,
            "CPU": cpu_load,
            "Connections": conns,
            "Elapsed": elapsed,
        }
        return params
