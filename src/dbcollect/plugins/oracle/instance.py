"""
instance.py - Manage Oracle database instances for DBCollect
Copyright (c) 2025 - Bart Sjerps <bart@dirty-cache.com>
License: GPLv3+
"""

# pylint: disable=too-many-instance-attributes,too-many-positional-arguments,too-many-arguments

import json, re, logging
from subprocess import TimeoutExpired

from lib.compat import get_pkg_resource
from lib.errors import Errors, SQLPlusError, SQLTimeout
from plugins.oracle.sqlplus import sqlplus

class Job():
    """AWR/Statspack job definition"""
    def __init__(self, reptype, sid, dbid, instnum, beginsnap, endsnap, begintime, endtime):
        self.reptype   = reptype
        self.sid       = sid
        self.dbid      = dbid
        self.instnum   = instnum
        self.beginsnap = beginsnap
        self.endsnap   = endsnap
        self.begintime = begintime
        self.endtime   = endtime

    @property
    def filename(self):
        """Return the filename to be stored in the archive"""
        ext = 'html' if self.reptype == 'awr' else 'txt'
        return f'{self.sid}_{self.dbid}_{self.instnum}_{self.reptype}_{self.beginsnap}_{self.endsnap}_{self.begintime}.{ext}'

    @property
    def query(self):
        """Return the SQLPlus query to generate the AWR or Statspack report"""
        if self.reptype == 'sp':
            return f'set term off escape off\ndefine begin_snap={self.beginsnap}\ndefine end_snap={self.endsnap}\ndefine report_name={self.filename}\n@?/rdbms/admin/spreport'

        return f'SELECT output FROM table (dbms_workload_repository.awr_report_html({self.dbid},{self.instnum},{self.beginsnap},{self.endsnap}));\n'

class Instance():
    """Oracle Instance with SQL*Plus, scripts and other methods"""
    def __init__(self, tempdir, sid, orahome, connectstring, timeout=10):
        self.tempdir   = tempdir
        self.sid       = sid
        self.orahome   = orahome
        self.connect   = connectstring
        self.timeout   = timeout
        self.jobs      = []
        self.scripts   = {}
        self.meta_txt  = self.script('meta')
        try:
            # extract the json part (prevent glogin.sql problems)
            r    = re.match(r'.*?(^{.*?^})', self.meta_txt, re.M | re.S)
            meta = r.group(1)
            self.meta = json.loads(meta)

        except Exception as e:
            logging.debug(e)
            logging.debug('meta.sql output:\n%s', self.meta_txt)
            raise SQLPlusError(Errors.E026, self.sid)

        self.meta['oracle_home'] = orahome
        self.meta['oracle_sid']  = self.sid

        self.status    = self.meta['status']
        self.version   = self.meta['version_major']
        self.awrusage  = self.meta.pop('awrusage', 0)
        self.spusage   = self.meta.pop('statspack', 0)
        try:
            self.cpus = max(1, int(self.meta['cpus']))
        except (TypeError, ValueError, KeyError):
            self.cpus = 1

    def sqlplus(self, quiet=False):
        """Create SQL*Plus session and initialize with header"""
        proc = sqlplus(self.orahome, self.sid, self.connect, self.tempdir, quiet=quiet)
        proc.stdin.write("SET tab off feedback off verify off heading off lines 32767 pages 0 trims on\n")
        proc.stdin.write("alter session set nls_date_language=american;\n")

        # Handle Bug 19033356 - SQLPLUS WHENEVER OSERROR FAILS REGARDLESS OF OS COMMAND RESULT.
        proc.stdin.write("whenever oserror continue;\n")

        return proc

    def script(self, name, header=None):
        """Run SQL*Plus query and return the output. Log errors if they appear"""
        sql = get_pkg_resource('plugins.oracle.sql', name + '.sql')
        proc = self.sqlplus()
        if header:
            proc.stdin.write(header)
        else:
            proc.stdin.write("SET tab off feedback off verify off heading off lines 1000 pages 0 trims on\n")

        timeout = self.timeout * 60
        try:
            out, _ = proc.communicate(sql, timeout=timeout)
        except TimeoutExpired:
            proc.kill()
            proc.communicate()
            raise SQLTimeout(Errors.E010, self.sid, proc.pid, timeout, name)

        if proc.returncode:
            logging.debug('SQL*Plus output for query %s.sql:\n%s', name, out)
            raise SQLPlusError(Errors.E041, self.sid, proc.returncode)
        return out.strip()

    def get_jobs(self, args):
        """Get the AWR or Statspack parameters and create jobs, return number of jobs"""
        if args.no_awr:
            return
        if not self.status == 'OPEN':
            logging.info('Instance %s not open, continue...', self.sid)
            return

        if args.statspack and self.spusage > 0:
            reptype = 'sp'
            logging.info('%s: Statspack requested', self.sid)

        elif self.awrusage > 0:
            reptype = 'awr'
            logging.info('%s: AWR usage detected, generating reports ', self.sid)

        elif args.license_ok:
            reptype = 'awr'
            logging.warning(Errors.W002, self.sid)

        elif self.spusage > 0:
            reptype = 'sp'
            logging.info('%s: No awr, Statspack detected', self.sid)

        else:
            logging.error(Errors.E021, self.sid)
            return

        inc_rac  = '0' if args.no_rac  else '1'
        inc_stby = '0' if args.no_stby else '1'
        inc_pack = '1' if args.license_ok else '0'
        header = f'define days = {args.days}\ndefine end_days = {args.end_days}\ndefine inc_rac = {inc_rac}\ndefine inc_stby = {inc_stby}\ndefine inc_pack = {inc_pack}\n'
        if reptype == 'awr':
            data   = self.script('getawrs', header=header)
        elif reptype == 'sp':
            data   = self.script('getsps', header=header)
        else:
            raise ValueError('Bad reporttype', reptype)
        for line in data.splitlines():
            words = line.split(',')
            if not len(words) == 6:
                continue
            job = Job(reptype, self.sid, *words)
            self.jobs.append(job)

    @property
    def num_jobs(self):
        """Return the number of AWR or Statspack jobs"""
        return len(self.jobs)

    def tasks(self, _tasks=None):
        """Return the number of worker processes to start"""
        if _tasks == 0:
            # Unlimited, set equal to NUM_CPUS
            return self.cpus
        elif _tasks is None:
            # Set to 50% of NUM_CPUS, max 8
            return max(1, min(8, self.cpus//2))

        # default
        return min(max(1, _tasks), self.cpus)
