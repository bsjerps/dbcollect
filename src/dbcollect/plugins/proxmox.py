"""
proxmox.py - Proxmox VE collector plugin (stub)
Copyright (c) 2026 - Bart Sjerps <bart@dirty-cache.com>
License: GPLv3+
"""

from plugins.base import StubPlugin, path_exists

class ProxmoxPlugin(StubPlugin):
    """Detect Proxmox VE; collection is not implemented yet"""
    name = 'proxmox'

    def detect(self, args):
        """Return True if this host looks like a Proxmox VE node"""
        return path_exists('/etc/pve', '/usr/bin/pveversion')
