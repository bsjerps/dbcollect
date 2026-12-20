"""
plugins - Bundled component collector plugins
Copyright (c) 2026 - Bart Sjerps <bart@dirty-cache.com>
License: GPLv3+
"""

from plugins.nmon import NmonPlugin
from plugins.linux import LinuxPlugin
from plugins.oracle import OraclePlugin
from plugins.proxmox import ProxmoxPlugin
from plugins.docker import DockerPlugin
from plugins.postgres import PostgresPlugin
from plugins.silo import SiloPlugin
from plugins.trino import TrinoPlugin

# Explicit in-tree registry. Zipapp packaging includes this package as-is.
PLUGINS = [
    NmonPlugin(),
    LinuxPlugin(),
    OraclePlugin(),
    ProxmoxPlugin(),
    DockerPlugin(),
    PostgresPlugin(),
    SiloPlugin(),
    TrinoPlugin(),
]
