"""
postgres - PostgreSQL collector plugin
Copyright (c) 2026 - Bart Sjerps <bart@dirty-cache.com>
License: GPLv3+
"""

from plugins.base import Plugin
from plugins.postgres.collect import postgres_info, postgres_running

class PostgresPlugin(Plugin):
    """Collect PostgreSQL configuration files and SQL inventory queries"""
    name = 'postgres'

    def detect(self, args):
        """Return True if a native PostgreSQL server process is running"""
        return postgres_running()

    def collect(self, archive, args):
        """Collect PostgreSQL version output"""
        postgres_info(archive, args)
