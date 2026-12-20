"""
silo.py - MinIO (Silo) collector plugin (stub)
Copyright (c) 2026 - Bart Sjerps <bart@dirty-cache.com>
License: GPLv3+
"""

from plugins.base import StubPlugin, path_exists, process_running

class SiloPlugin(StubPlugin):
    """Detect MinIO; collection is not implemented yet"""
    name = 'silo'

    def detect(self, args):
        """Return True if MinIO appears to be installed or running"""
        if path_exists(
            '/usr/bin/minio',
            '/usr/local/bin/minio',
            '/etc/default/minio',
            '/etc/minio',
            '/etc/minio/config.json',
        ):
            return True
        return process_running(r'(^|/)minio(\s|$)')
