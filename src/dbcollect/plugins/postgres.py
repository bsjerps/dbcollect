"""
postgres.py - PostgreSQL collector plugin (stub)
Copyright (c) 2026 - Bart Sjerps <bart@dirty-cache.com>
License: GPLv3+
"""

from plugins.base import StubPlugin, path_exists, process_running

class PostgresPlugin(StubPlugin):
    """Detect PostgreSQL; collection is not implemented yet"""
    name = 'postgres'

    def detect(self, args):
        """Return True if PostgreSQL appears to be installed or running"""
        if path_exists('/usr/bin/psql', '/usr/bin/postgres', '/usr/bin/postmaster'):
            return True
        return process_running(r'(^|/)(postgres|postmaster)(\s|:|$)')
