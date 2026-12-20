"""
docker.py - Docker collector plugin (stub)
Copyright (c) 2026 - Bart Sjerps <bart@dirty-cache.com>
License: GPLv3+
"""

from plugins.base import StubPlugin, path_exists, process_running

class DockerPlugin(StubPlugin):
    """Detect Docker; collection is not implemented yet"""
    name = 'docker'

    def detect(self, args):
        """Return True if Docker appears to be installed or running"""
        if path_exists('/usr/bin/docker', '/var/run/docker.sock', '/run/docker.sock'):
            return True
        return process_running(r'(^|/)(dockerd|docker)(\s|$)')
