"""
oracle - Oracle collector plugin
Copyright (c) 2026 - Bart Sjerps <bart@dirty-cache.com>
License: GPLv3+
"""

import re, logging

from plugins.base import Plugin, process_running
from plugins.oracle.collect import oracle_info

class OraclePlugin(Plugin):
    """Collect Oracle instance metadata, dbinfo and AWR/Statspack reports"""
    name  = 'oracle'
    fatal = True

    def skip(self, args):
        """Skip Oracle collection when --no-ora is set"""
        return bool(args.no_ora)

    def detect(self, args):
        """Return True if a logons file is given or a local Oracle PMON is running"""
        if args.logons:
            return True

        if process_running(r'ora_pmon_[A-Za-z][\w$#]*'):
            return True

        logging.info('No Oracle instances detected')
        return False

    def collect(self, archive, args):
        """Collect Oracle config and workload data"""
        oracle_info(archive, args)
