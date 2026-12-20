"""
config.py - Proxmox commands and files for dbcollect
Copyright (c) 2026 - Bart Sjerps <bart@dirty-cache.com>
License: GPLv3+
"""

proxmox_config = {
    'commands': {
        # non-root commands added later
    },
    'rootcommands': {
        'pveversion': 'pveversion -v',
        'pvecm_status': 'pvecm status',
        'qm_list': 'qm list --full',
        'pvesm_status': 'pvesm status',
        'pvereport': 'pvereport',
    },
    'files': [
        '/etc/pve/corosync.conf',
        '/etc/pve/storage.cfg',
        '/etc/pve/datacenter.cfg',
    ],
    'globs': [
        '/etc/pve/nodes/*/qemu-server/*.conf',
    ],
}
