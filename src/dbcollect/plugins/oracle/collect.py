"""
oracle.py - Oracle functions for DBCollect
Copyright (c) 2025 - Bart Sjerps <bart@dirty-cache.com>
License: GPLv3+
"""

import os, logging, time
from datetime import timedelta
from multiprocessing import Process
from queue import Empty

from lib.errors import Errors, CustomException, SQLPlusError, SQLTimeout
from lib.jsonplus import JSONPlusCommand
from lib.compat import Progress
from plugins.oracle.detect import get_instances
from plugins.oracle.multiproc import Shared, Tempdir
from plugins.oracle.awrstrip import awrstrip
from plugins.oracle.instance import Instance
from plugins.oracle.workers import job_generator, job_processor, info_processor

def oracle_info(archive, args):
    """Collect Oracle config and workload data"""
    logging.info('Collecting Oracle info')
    td         = Tempdir(args)
    tempdir    = td.tempdir
    instances  = []
    total_jobs = 0
    done_jobs  = 0
    orahomes   = []

    for sid, orahome, connectstring in get_instances(args):
        orahomes.append(orahome)
        try:
            instance = Instance(tempdir, sid, orahome, connectstring, timeout=args.timeout)
        except (SQLPlusError, SQLTimeout) as e:
            logging.error(*e.args)
            continue

        try:
            instance.get_jobs(args)
        except (SQLPlusError, SQLTimeout) as e:
            logging.error(*e.args)

        total_jobs += instance.num_jobs
        logging.info('%s: generating %s workload reports', sid, instance.num_jobs)
        instances.append(instance)

    for i, orahome in enumerate(sorted(set(orahomes))):
        # Get ORACLE_HOME patch info
        lspatches_cmd = f'{os.path.join(orahome, "OPatch/opatch")} lspatches'
        listener_cmd  = f'{os.path.join(orahome, "bin/lsnrctl")} status'

        jp = JSONPlusCommand(args, cmd=lspatches_cmd, ORACLE_HOME=orahome)
        archive.store_command('oracle', f'oracle/orahome_{i+1}/lspatches.jsonp', jp)

        # Get Listener services
        jp = JSONPlusCommand(args, cmd=listener_cmd, ORACLE_HOME=orahome)
        archive.store_command('oracle', f'oracle/orahome_{i+1}/listener.jsonp', jp)

    msg = 'No reports'
    starttime = time.time()
    incomplete = []
    generator_failed = None
    for instance in instances:
        shared    = Shared(args, instance, tempdir)
        dbidir    = os.path.join(tempdir, 'dbinfo')
        dbldir    = os.path.join(tempdir, 'log')
        awrdir    = os.path.join(tempdir, 'awr')
        workers   = []

        try:
            info_processor(shared)
        except Exception as e: # pylint: disable=broad-exception-caught
            logging.exception(Errors.E001, e)

        progress = Progress(args)

        generator = Process(target=job_generator, name='Generator', args=(shared,))
        generator.start()
        num_tasks = instance.tasks(args.tasks)
        for i in range(num_tasks):
            worker = Process(target=job_processor, name='Processor', args=(shared,i))
            worker.start()
            workers.append(worker)

        logging.info('%s: Started %s SQLPlus sessions', shared.instance.sid, len(workers))

        while True:
            # Pick up completed AWR or Statspack files and move them to the archive
            time.sleep(1)
            filelist = os.listdir(awrdir)
            working  = any([worker.is_alive() for worker in workers])

            # Break if no more files AND no more workers
            if not any((filelist, working)):
                break

            for filename in filelist:
                path = os.path.join(awrdir, filename)

                # If requested, strip HTML file from SQL sections
                if args.strip and filename.endswith('.html'):
                    awrstrip(path, inplace=True)
                    logging.debug('Stripped SQL code from %s', filename)

                # Store the file and remove from FS
                if not archive.store(path, f'oracle/{instance.sid}/{filename}'):
                    raise CustomException(Errors.E012, path, 'ZIP store failed')
                os.unlink(path)

                # Housekeeping
                done_jobs += 1
                pct_done   = float(done_jobs)/total_jobs
                elapsed    = time.time() - starttime
                rps        = done_jobs/elapsed
                eta        = (total_jobs - done_jobs)*elapsed/done_jobs
                elapsed_s  = timedelta(seconds=round(elapsed))
                eta_s      = timedelta(seconds=round(eta))
                msg = f'Report {done_jobs} of {total_jobs} ({pct_done:.1%} done), elapsed: {elapsed_s}, remaining: {eta_s}, reports/s: {rps:.2f}'

                progress.message(msg, debug=False)

        for worker in workers:
            worker.join()
            if worker.exitcode == 20:
                # SQLError or SQLTimeout, already logged
                pass
            elif worker.exitcode:
                logging.error(Errors.E022, worker.exitcode)

        progress.clear()
        logging.info('%s: Workers completed', instance.sid)

        # Drain leftover jobs so a blocked generator can finish after workers exit
        while generator.is_alive():
            try:
                shared.jobs.get(timeout=1)
            except Empty:
                pass

        logging.debug('%s: Waiting for job generator', instance.sid)
        generator.join()
        logging.info('%s: Job generator completed', instance.sid)

        # Pick up DBInfo and Log files
        for filename in os.listdir(dbidir):
            path = os.path.join(dbidir, filename)
            if not archive.store(path, f'oracle/dbinfo/{filename}'):
                raise CustomException(Errors.E012, path, 'ZIP store failed')
            os.unlink(path)

        for filename in os.listdir(dbldir):
            path = os.path.join(dbldir, filename)
            if not archive.store(path, f'oracle/log/{filename}'):
                raise CustomException(Errors.E012, path, 'ZIP store failed')
            os.unlink(path)

        if any([worker.exitcode for worker in workers]):
            incomplete.append(instance.sid)

        elif generator.exitcode:
            generator_failed = generator.exitcode

    if incomplete:
        raise CustomException(Errors.E039, ','.join(incomplete))

    if generator_failed:
        raise CustomException(Errors.E023, generator_failed)

    logging.info(msg)
