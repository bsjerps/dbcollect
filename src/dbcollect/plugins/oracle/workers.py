"""
workers.py - Multiprocessing classes for DBCollect
Copyright (c) 2025 - Bart Sjerps <bart@dirty-cache.com>
License: GPLv3+
"""

import os, sys, re, time, logging
from queue import Empty, Full

from lib.errors import Errors, SQLError, SQLTimeout
from lib.compat import Progress, load_file, get_pkg_resource
from lib.jsonplus import JSONPlus
from lib.log import exception_handler
from plugins.oracle.config import dbinfo_config

class JSONPlusDBInfo(JSONPlus):
    """Create a dbinfo report"""
    def __init__(self, instance, path, **kwargs):
        super().__init__()
        self.info['mediatype'] = 'dbinfo'
        self.info['format']    = 'sqlplus'
        self.info['oracle']    = instance.meta
        self.info['sqlplus']   = kwargs

        try:
            self.data = load_file(path)
            self.info['status'] = 'OK'
            os.unlink(path)

        except Exception: # pylint: disable=broad-exception-caught
            self.info['status'] = 'ERROR'
            self.errors = 'Data not available'

class Session():
    """SQL*Plus worker session"""
    def __init__(self, shared):
        self.tempdir  = shared.tempdir
        self.instance = shared.instance
        self.args     = shared.args
        self.proc     = self.instance.sqlplus(quiet=True)
        self.sid      = self.instance.sid
        self.start    = time.time()
        self.proc.stdin.write('WHENEVER SQLERROR EXIT SQL.SQLCODE\n')

    def __del__(self):
        """Send exit to SQLPlus if it is still running"""
        if self.proc.returncode is None:
            self.proc.communicate('exit;\n')

    @property
    def logfile(self):
        """Return the SQL*Plus session logfile path"""
        return os.path.join(self.tempdir, 'log', f'{self.sid}_sqlplus_{self.proc.pid}.log')

    def send(self, s):
        """Send command to SQLPlus and log to logfile"""
        with open(self.logfile, 'a') as f: # pylint: disable=unspecified-encoding
            f.write(s)
        self.proc.stdin.write(s)

    def run(self, name, query, filename=None, header=None):
        """Run a query using SQLPlus"""

        # Restart SQLPlus if needed
        self.proc.poll()
        if self.proc.returncode is not None:
            logging.debug('rc=%s, Starting new SQLPlus process', self.proc.returncode)
            self.proc = self.instance.sqlplus(quiet=True)
            self.proc.stdin.write('WHENEVER SQLERROR EXIT SQL.SQLCODE\n')

        # Setup paths and record start time
        spoolfile = os.path.join(self.tempdir, filename or 'out.txt')
        statfile  = os.path.join(self.tempdir, f'{self.proc.pid}_status')
        starttime = time.time()

        # Send commands to SQLPlus
        if header is not None:
            self.send(header)
        self.send(f'SPOOL {filename or "out.txt"}\n')
        self.send(query)
        self.send('\nSPOOL OFF\n')
        self.send(f'HOST touch {statfile}\n')

        # Wait for the status file to appear and check for errors or timeouts
        while not os.path.exists(statfile):
            time.sleep(0.01)
            self.proc.poll()

            if self.proc.returncode is not None:
                try:
                    data = load_file(spoolfile)

                except (OSError, IOError):
                    data = ''

                for err, msg in re.findall(r'^(ORA-\d+):(.*)', data, re.M):
                    if err == 'ORA-00904':
                        raise SQLError(Errors.E040, name, self.sid, err, msg)
                    logging.debug('\n%s', data)

                raise SQLError(Errors.E009, self.sid, self.proc.pid, self.proc.returncode, name)

            elapsed = round(time.time() - starttime,2)
            if elapsed > self.args.timeout * 60:
                self.proc.kill()
                raise SQLTimeout(Errors.E010, self.sid, self.proc.pid, round(elapsed), name)

        elapsed = round(time.time() - starttime,2)
        self.proc.poll()

        # Remove status file if exists
        try:
            os.unlink(statfile)
            status = 'OK'
        except OSError:
            status = 'ERROR'

        return elapsed, self.proc.returncode, status, spoolfile

    def genscripts(self):
        """ Generate the DBInfo scripts that need to be processed"""
        if self.instance.status == 'STARTED':
            yield 'instance.sql'
            return
        sections = ['basic']
        if self.instance.status not in ('STARTED','MOUNTED'):
            if self.instance.version == 11:
                sections += ['common', 'oracle11']
            elif self.instance.version > 11:
                sections += ['common', 'oracle12']

        for section in sections:
            for scriptname in dbinfo_config[section]:
                yield scriptname

    def dbinfo(self):
        """ Run DBInfo scripts"""
        logging.info('%s: Running dbinfo scripts', self.sid)

        progress = Progress(self.args)
        header   = get_pkg_resource('plugins.oracle.sql', 'dbinfo/header.sql')

        for scriptname in self.genscripts():
            if self.args.skip_sql and scriptname in self.args.skip_sql.split(','):
                logging.debug('%s: Skipping dbinfo script %s (--skip-sql)', self.sid, scriptname)
                continue

            msg = f'{self.sid}: Running dbinfo script {scriptname}'
            progress.message(msg)

            query    = get_pkg_resource('plugins.oracle.sql', f'dbinfo/{scriptname}')
            filename = f'{self.sid}_{scriptname.replace(".sql", ".txt")}'
            savename = f'{self.sid}_{scriptname.replace(".sql", ".jsonp")}'
            outfile  = os.path.join(self.tempdir, filename)

            # Run the script and record the results
            try:
                elapsed, rc, status, outfile = self.run(scriptname, query, filename=filename, header=header)
                # Create JSONPlus file
                jsonfile = JSONPlusDBInfo(self.instance, outfile, script=scriptname, elapsed=elapsed, status=status, returncode=rc)
                jsonfile.save(os.path.join(self.tempdir, 'dbinfo', savename))

            except (SQLTimeout, SQLError) as e:
                logging.error(*e.args)
                jsonfile = JSONPlusDBInfo(
                    self.instance, outfile, script=scriptname, status='ERROR')
                jsonfile.info['status'] = 'ERROR'
                jsonfile.errors = e.args[0] % e.args[1:] if len(e.args) > 1 else str(e)
                jsonfile.save(os.path.join(self.tempdir, 'dbinfo', savename))

    @property
    def runtime(self):
        """Return the session runtime in seconds"""
        return round(time.time() - self.start, 2)

def info_processor(shared):
    """info processor - Runs the dbinfo scripts"""
    session = Session(shared)
    session.dbinfo()

    logging.info('%s: DBInfo processor finished, elapsed time %s seconds', shared.instance.sid, session.runtime)

@exception_handler
def job_generator(shared):
    """Producer - Submits AWR/SP jobs to the job queue"""
    timeout = shared.args.timeout * 60
    try:
        for job in shared.instance.jobs:
            shared.jobs.put(job, timeout=timeout)

    except Full:
        logging.error(Errors.E011, shared.instance.sid, timeout)
        sys.exit(11)

    except Exception as e: # pylint: disable=broad-exception-caught
        logging.exception(Errors.E001, e)
        sys.exit(20)

    finally:
        # Set the done flag even if failed
        shared.done.set()

@exception_handler
def job_processor(shared, n):
    """Worker process that handles SQL*Plus subprocesses"""
    session  = Session(shared)
    name = f'Worker {n}'

    while True:
        try:
            job = shared.jobs.get(timeout=10)
        except Empty:
            if shared.done.is_set():
                break
            continue

        try:
            elapsed, rc, status, spoolfile = session.run(name, job.query, job.filename)
        except (SQLError, SQLTimeout) as e:
            logging.error(*e.args)
            sys.exit(20)

        # Move the completed AWR/SP file to the awr dir
        tgtfile = os.path.join(shared.tempdir, 'awr', job.filename)
        os.rename(spoolfile, tgtfile)
