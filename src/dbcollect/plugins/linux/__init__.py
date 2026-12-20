"""
linux - Linux collector plugin
Copyright (c) 2026 - Bart Sjerps <bart@dirty-cache.com>
License: GPLv3+
"""

from plugins.base import Plugin
from plugins.linux.collect import linux_info

class LinuxPlugin(Plugin):
    """Collect Linux host configuration, commands, files, systemd units, and SAR data"""
    name  = 'linux'
    fatal = True

    def skip(self, args):
        """Skip Linux collection when --no-sys is set"""
        return bool(args.no_sys)

    def detect(self, args):
        """Return True because dbcollect always runs on Linux"""
        return True

    def collect(self, archive, args):
        """Collect Linux config and command output"""
        linux_info(archive, args)
