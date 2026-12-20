"""
trino.py - Trino collector plugin (stub)
Copyright (c) 2026 - Bart Sjerps <bart@dirty-cache.com>
License: GPLv3+
"""

from plugins.base import StubPlugin, path_exists, process_running

class TrinoPlugin(StubPlugin):
    """Detect Trino; collection is not implemented yet"""
    name = 'trino'

    def detect(self, args):
        """Return True if Trino appears to be installed or running"""
        if path_exists(
            '/usr/bin/trino',
            '/usr/lib/trino',
            '/etc/trino',
            '/usr/lib/trino/bin/launcher',
        ):
            return True
        return process_running(r'(^|/)trino(\s|$)|io\.trino')
