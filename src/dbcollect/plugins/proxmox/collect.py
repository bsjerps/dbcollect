"""
collect.py - Proxmox VE collection helpers
Copyright (c) 2026 - Bart Sjerps <bart@dirty-cache.com>
License: GPLv3+
"""

import logging

from lib.compat import Progress
from lib.config import ROOTQUEUE_TIMEOUT
from lib.jsonfile import JSONPlusCommand, JSONPlusFile
from plugins.proxmox.config import proxmox_config

def proxmox_info(archive, args):
    """Run the non-root Proxmox commands from the config"""
    logging.info('Collecting Proxmox info')

    progress = Progress(args)
    for tag, cmd in proxmox_config['commands'].items():
        df = JSONPlusCommand(args, cmd=cmd, progress=progress)
        archive.writestr(f'proxmox/cmd/{tag}.jsonp', df.jsonp())

    progress.clear()

def queue_proxmox_root(args, rootqueue):
    """Queue Proxmox root commands and cluster files for the archive"""
    logging.info('Collecting Proxmox root info')

    progress = Progress(args)
    for tag, cmd in proxmox_config['rootcommands'].items():
        jp = JSONPlusCommand(args, cmd=cmd, progress=progress)
        jp.name = f'proxmox/cmd_root/{tag}.jsonp'
        rootqueue.put(jp, timeout=ROOTQUEUE_TIMEOUT)

    for path in proxmox_config['files']:
        jp = JSONPlusFile(path=path, progress=progress)
        jp.name = f'proxmox{path}.jsonp'
        rootqueue.put(jp, timeout=ROOTQUEUE_TIMEOUT)

    progress.clear()
