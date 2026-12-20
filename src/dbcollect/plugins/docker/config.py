"""
config.py - Docker commands and files for dbcollect
Copyright (c) 2026 - Bart Sjerps <bart@dirty-cache.com>
License: GPLv3+
"""

docker_config = {
    'commands': {
        # non-root commands added later
    },
    'rootcommands': {
        'version': '{docker} version',
        'info': '{docker} info',
        'ps': '{docker} ps -a --no-trunc',
        'images': '{docker} image ls -a --digests --no-trunc',
        'networks': '{docker} network ls --no-trunc',
        'volumes': '{docker} volume ls',
        'compose_ls': '{docker} compose ls -a',
    },
    'files': [
        '/etc/docker/daemon.json',
        '/etc/default/docker',
        '/etc/sysconfig/docker',
        '/etc/systemd/system/docker.service',
    ],
    'globs': [
        '/etc/systemd/system/docker.service.d/*',
    ],
}
