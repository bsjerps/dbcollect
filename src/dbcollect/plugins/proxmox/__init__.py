"""
proxmox - Proxmox VE collector plugin
Copyright (c) 2026 - Bart Sjerps <bart@dirty-cache.com>
License: GPLv3+
"""

from plugins.base import Plugin, path_exists
from plugins.proxmox.collect import proxmox_info

class ProxmoxPlugin(Plugin):
    """Collect Proxmox VE cluster status and configuration"""
    name = 'proxmox'

    def detect(self, args):
        """Return True if this host looks like a Proxmox VE node"""
        return path_exists('/etc/pve', '/usr/bin/pveversion')

    def collect(self, archive, args):
        """Collect Proxmox config and command output"""
        proxmox_info(archive, args)
