"""
base.py - Plugin interface for dbcollect component collectors
Copyright (c) 2026 - Bart Sjerps <bart@dirty-cache.com>
License: GPLv3+
"""

import os, re, logging

from lib.compat import execute, dump_json

class Plugin():
    """Base class for a component collector plugin"""
    name  = None
    fatal = False

    def skip(self, args):
        """Return True if this plugin should be skipped based on CLI flags"""
        return False

    def detect(self, args):
        """Return True if this component appears to be present on the host"""
        raise NotImplementedError

    def collect(self, archive, args):
        """Collect component data into the archive"""
        raise NotImplementedError

class StubPlugin(Plugin):
    """Placeholder plugin that records detection until real collection is added"""
    def collect(self, archive, args):
        """Write a detection marker; real collection is not implemented yet"""
        logging.info('%s detected; collection is not implemented yet', self.name)
        data = dump_json({
            'plugin': self.name,
            'status': 'detected',
            'implemented': False,
        })
        archive.writestr(f'{self.name}/detected.json', data + '\n')

def path_exists(*paths):
    """Return True if any of the given filesystem paths exist"""
    return any(os.path.exists(path) for path in paths)

def process_running(pattern):
    """Return True if a process command line matches the given regex"""
    try:
        ps_out = execute('ps -eo args')
    except OSError:
        return False

    return re.search(pattern, ps_out.stdout) is not None
