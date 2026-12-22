"""
collect.py - Proxmox VE collection helpers
Copyright (c) 2026 - Bart Sjerps <bart@dirty-cache.com>
License: GPLv3+
"""

import os, glob, logging

from lib.compat import Progress
from lib.config import ROOTQUEUE_TIMEOUT
from lib.jsonplus import JSONPlusCommand, JSONPlusFile
from plugins.proxmox.config import proxmox_config

def queue_proxmox_file(path, progress, rootqueue):
    """Queue one Proxmox file for the archive"""
    jp = JSONPlusFile(path=path, progress=progress)
    jp.name = f'proxmox{path}.jsonp'
    rootqueue.put(jp, timeout=ROOTQUEUE_TIMEOUT)

def proxmox_info(archive, args):
    """Run the non-root Proxmox commands from the config"""
    logging.info('Collecting Proxmox info')

    progress = Progress(args)
    for tag, cmd in proxmox_config['commands'].items():
        df = JSONPlusCommand(args, cmd=cmd, progress=progress)
        archive.store_command('proxmox', f'proxmox/cmd/{tag}.jsonp', df)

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
        queue_proxmox_file(path, progress, rootqueue)

    for pattern in proxmox_config['globs']:
        for path in sorted(glob.glob(pattern)):
            if os.path.isfile(path):
                queue_proxmox_file(path, progress, rootqueue)

    progress.clear()
