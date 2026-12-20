"""
nmon.py - NMON collector plugin
Copyright (c) 2026 - Bart Sjerps <bart@dirty-cache.com>
License: GPLv3+
"""

import os, logging

from lib.errors import Errors
from lib.compat import listdir
from lib.jsonfile import JSONPlusDirectories
from plugins.base import Plugin

def nmon_info(archive, args):
    """Get NMON reports"""
    logging.info('Collecting NMON files')

    nmondirs = args.nmon.split(',')
    nmoninfo = JSONPlusDirectories(*nmondirs)
    archive.writestr('nmon/nmoninfo.json', nmoninfo.dump())

    for nmondir in nmondirs:
        if not os.path.isdir(nmondir):
            logging.error(Errors.E024, nmondir)
            continue
        for file in listdir(nmondir):
            path = os.path.join(nmondir, file)
            if not os.path.isfile(path):
                continue
            with open(path, 'rb') as f:
                header = f.read(12)
            if header != b'AAA,progname':
                logging.error(Errors.E025, path)
                continue
            archive.store(path, 'nmon/' + path.lstrip('/'))

class NmonPlugin(Plugin):
    """Collect NMON performance files when --nmon is set"""
    name = 'nmon'

    def skip(self, args):
        """Skip NMON collection when --no-sys is set"""
        return bool(args.no_sys)

    def detect(self, args):
        """Return True when --nmon directories are given"""
        return bool(args.nmon)

    def collect(self, archive, args):
        """Collect NMON directory metadata and report files"""
        nmon_info(archive, args)
