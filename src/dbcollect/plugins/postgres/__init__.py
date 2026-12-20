"""
postgres - PostgreSQL collector plugin
Copyright (c) 2026 - Bart Sjerps <bart@dirty-cache.com>
License: GPLv3+
"""

from plugins.base import Plugin, path_exists, process_running
from plugins.postgres.collect import postgres_info

class PostgresPlugin(Plugin):
    """Collect PostgreSQL configuration files and SQL inventory queries"""
    name = 'postgres'

    def detect(self, args):
        """Return True if PostgreSQL appears to be installed or running"""
        if path_exists(
            '/usr/bin/psql',
            '/usr/bin/postgres',
            '/usr/bin/postmaster',
            '/usr/lib/postgresql',
            '/etc/postgresql',
            '/var/lib/pgsql',
            '/var/lib/postgresql',
        ):
            return True
        return process_running(r'(^|/)(postgres|postmaster)(\s|:|$)')

    def collect(self, archive, args):
        """Collect PostgreSQL version output"""
        postgres_info(archive, args)
