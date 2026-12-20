"""
docker - Docker collector plugin
Copyright (c) 2026 - Bart Sjerps <bart@dirty-cache.com>
License: GPLv3+
"""

from plugins.base import Plugin, path_exists, process_running
from plugins.docker.collect import docker_info

class DockerPlugin(Plugin):
    """Collect Docker engine version, daemon config, and object inspect data"""
    name = 'docker'

    def detect(self, args):
        """Return True if Docker appears to be installed or running"""
        if path_exists(
            '/usr/bin/docker',
            '/usr/local/bin/docker',
            '/usr/bin/dockerd',
            '/etc/docker',
            '/var/run/docker.sock',
            '/run/docker.sock',
        ):
            return True
        return process_running(r'(^|/)(dockerd|docker)(\s|$)')

    def collect(self, archive, args):
        """Collect Docker config and command output"""
        docker_info(archive, args)
