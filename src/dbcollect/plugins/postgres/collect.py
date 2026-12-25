"""
collect.py - PostgreSQL collection helpers
Copyright (c) 2026 - Bart Sjerps <bart@dirty-cache.com>
License: GPLv3+
"""

import os, re, grp, errno, logging, pwd, time
from subprocess import Popen, PIPE

from lib.compat import Progress, TimeoutExpired, get_pkg_resource, write_file, strerror
from lib.config import ROOTQUEUE_TIMEOUT
from lib.jsonplus import JSONPlus, JSONPlusCommand, JSONPlusFile
from plugins.postgres.config import postgres_config

SAFE_NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]*$')
POSTGRES_RE = re.compile(r'^(?P<bin>\S*postgres)(?:\s|$)')
CHILD_TITLE_RE = re.compile(r'^postgres:')
NON_SERVER_FLAGS = frozenset(('--boot', '--check', '--describe-config', '--single', '-C'))
PORT_LINE_RE = re.compile(r'^\s*port\s*=\s*(\d+)')

def psql_bin(bindir=None):
    """Return the psql path used for collection commands"""
    candidates = []
    if bindir:
        candidates.append(os.path.join(bindir, 'psql'))
    candidates.extend(('/usr/bin/psql', '/usr/local/bin/psql'))
    for path in candidates:
        if os.path.isfile(path) and os.access(path, os.X_OK):
            return path
    return '/usr/bin/psql'

def postgres_command(template, bindir=None):
    """Fill the psql path into a command template"""
    return template.format(psql=psql_bin(bindir))

def safe_archive_name(name, fallback):
    """Make a cluster or database identifier safe to use as an archive directory"""
    name = (name or '').strip().replace('/', '_').replace('\0', '')
    if not name or name in ('.', '..') or not SAFE_NAME.match(name):
        return fallback
    return name

def unique_archive_name(name, used, fallback):
    """Return a unique archive directory name, numbering duplicates as name_1, name_2, ..."""
    base = safe_archive_name(name, fallback)
    if base not in used:
        used.add(base)
        return base

    n = 1
    while True:
        candidate = f'{base}_{n}'
        if candidate not in used:
            used.add(candidate)
            return candidate
        n += 1

def queue_postgres_file(path, cluster, progress, rootqueue):
    """Queue one PostgreSQL config file under the cluster config directory"""
    jp = JSONPlusFile(path=path, progress=progress)
    archive_name = unique_archive_name(os.path.basename(path), cluster['config_names'], 'config')
    jp.name = f'postgres/{cluster["name"]}/config/{archive_name}.jsonp'
    rootqueue.put(jp, timeout=ROOTQUEUE_TIMEOUT)

def postgres_info(archive, args):
    """Run the non-root PostgreSQL commands from the config"""
    logging.info('Collecting PostgreSQL info')

    progress = Progress(args)
    for tag, cmd in postgres_config['commands'].items():
        df = JSONPlusCommand(args, cmd=postgres_command(cmd), progress=progress)
        archive.store_command('postgres', f'postgres/cmd/{tag}.jsonp', df)

    progress.clear()

def is_postgres_server(args):
    """Return True if args look like a PostgreSQL server, not a rewritten child"""
    words = (args or '').split()
    if not words or CHILD_TITLE_RE.match(words[0]) or CHILD_TITLE_RE.match(args or ''):
        return False
    if not POSTGRES_RE.match(words[0]):
        return False
    return not any(word in NON_SERVER_FLAGS for word in words[1:])

def pgdata_from_cmdline(words):
    """Return PGDATA from postgres -D / --pgdata flags, or None"""
    datadir = None
    i = 1
    while i < len(words):
        word = words[i]
        if word == '-D' and i + 1 < len(words):
            datadir = words[i + 1]
            i += 2
            continue
        if word.startswith('-D') and word != '-D' and not word.startswith('--'):
            datadir = word[2:]
        elif word == '--pgdata' and i + 1 < len(words):
            datadir = words[i + 1]
            i += 2
            continue
        elif word.startswith('--pgdata='):
            datadir = word.split('=', 1)[1]
        i += 1
    return datadir or None

def read_proc_environ(pid, key):
    """Return one environment variable from /proc/<pid>/environ, or None"""
    if not pid:
        return None
    try:
        with open(f'/proc/{pid}/environ', 'rb') as handle:
            data = handle.read()
    except OSError:
        return None

    prefix = f'{key}='.encode('utf-8')
    for item in data.split(b'\0'):
        if item.startswith(prefix):
            value = item[len(prefix):].decode('utf-8', errors='replace').strip()
            return value or None
    return None

def resolve_datadir(datadir, pid=None):
    """Return an absolute PGDATA path, using the process cwd for relative values"""
    if not datadir:
        return None
    if os.path.isabs(datadir):
        return os.path.normpath(datadir)

    cwd = None
    if pid:
        try:
            cwd = os.readlink(f'/proc/{pid}/cwd')
        except OSError:
            cwd = None
    if cwd:
        return os.path.normpath(os.path.join(cwd, datadir))
    return os.path.abspath(datadir)

def cmdline_option(words, names, prefixes=()):
    """Return the value of a command-line option, or None"""
    i = 1
    while i < len(words):
        word = words[i]
        if word in names and i + 1 < len(words):
            return words[i + 1]
        for prefix in prefixes:
            if word.startswith(prefix) and word != prefix:
                return word[len(prefix):]
        i += 1
    return None

def config_file_from_cmdline(words):
    """Return config_file from postgres -c flags, or None"""
    config_file = None
    for i, word in enumerate(words):
        if word == '-c' and i + 1 < len(words) and words[i + 1].startswith('config_file='):
            config_file = words[i + 1].split('=', 1)[1]
        elif word.startswith('config_file='):
            config_file = word.split('=', 1)[1]
    return config_file or None

def port_from_cmdline(words):
    """Return the listen port from postgres command-line flags, or None"""
    port = cmdline_option(words, ('-p', '--port'), prefixes=('--port=',))
    if port:
        return port
    for word in words[1:]:
        if word.startswith('-p') and word != '-p' and not word.startswith('--') and word[2:].isdigit():
            return word[2:]
    for i, word in enumerate(words):
        if word == '-c' and i + 1 < len(words) and words[i + 1].startswith('port='):
            return words[i + 1].split('=', 1)[1]
        if word.startswith('port='):
            return word.split('=', 1)[1]
    return None

def socket_from_cmdline(words):
    """Return the Unix socket directory from postgres command-line flags, or None"""
    return cmdline_option(words, ('-k',), prefixes=())

def port_from_config(config_file):
    """Return the listen port from postgresql.conf when readable"""
    if not config_file:
        return None
    try:
        with open(config_file, encoding='utf-8', errors='replace') as handle:
            for line in handle:
                match = PORT_LINE_RE.match(line.split('#', 1)[0])
                if match:
                    return match.group(1)
    except OSError:
        return None
    return None

def parse_postgres_server(user, args, pid=None, environ_pgdata=None):
    """Return cluster connection details from a postgres server command line or PGDATA, or None"""
    if not is_postgres_server(args):
        return None

    words = args.split()
    datadir = pgdata_from_cmdline(words)
    if not datadir:
        datadir = environ_pgdata or read_proc_environ(pid, 'PGDATA')
    datadir = resolve_datadir(datadir, pid)
    if not datadir:
        return None

    config_file = config_file_from_cmdline(words)
    if config_file:
        config_file = resolve_datadir(config_file, pid)
    bindir = os.path.dirname(words[0]) if os.path.isabs(words[0]) else None
    port = port_from_cmdline(words) or port_from_config(config_file) or port_from_config(os.path.join(datadir, 'postgresql.conf')) or '5432'
    host = socket_from_cmdline(words) or '/var/run/postgresql'

    return {
        'user': user,
        'pid': pid,
        'datadir': datadir,
        'config_file': config_file,
        'bindir': bindir,
        'name': None,
        'port': port,
        'host': host,
        'config_names': set(),
    }

def read_pidfile(datadir):
    """Return port and socket directory from the PostgreSQL pid file when readable"""
    path = os.path.join(datadir, 'postmaster.pid')
    try:
        with open(path, encoding='utf-8', errors='replace') as handle:
            lines = [line.strip() for line in handle.readlines()]
    except OSError:
        return None, None

    port = lines[3] if len(lines) > 3 and lines[3] else None
    host = lines[4] if len(lines) > 4 and lines[4] else None
    return port, host

def read_proc_cmdline(pid):
    """Return the process command line from /proc/<pid>/cmdline, or None"""
    try:
        with open(f'/proc/{pid}/cmdline', 'rb') as handle:
            data = handle.read()
    except OSError:
        return None

    if not data:
        return None
    parts = [part.decode('utf-8', errors='replace') for part in data.split(b'\0') if part]
    return ' '.join(parts) or None

def proc_username(pid):
    """Return the owner name of /proc/<pid>, or the numeric uid"""
    try:
        uid = os.stat(f'/proc/{pid}').st_uid
    except OSError:
        return None
    try:
        return pwd.getpwuid(uid).pw_name
    except KeyError:
        return str(uid)

def read_nspid(pid):
    """Return NSpid values from /proc/<pid>/status, or None"""
    try:
        with open(f'/proc/{pid}/status', encoding='utf-8', errors='replace') as handle:
            for line in handle:
                if line.startswith('NSpid:'):
                    values = line.split()[1:]
                    return values or None
    except OSError:
        return None
    return None

def is_native_process(pid, collector_nspid=None):
    """Return True if pid is in the collector PID namespace"""
    nspid = read_nspid(pid)
    if not nspid:
        return True
    if collector_nspid is None:
        collector_nspid = read_nspid('self')
    if not collector_nspid:
        return True
    return len(nspid) == len(collector_nspid)

def list_processes():
    """Return pid, user, and args tuples for native processes from /proc"""
    try:
        names = os.listdir('/proc')
    except OSError:
        return []

    collector_nspid = read_nspid('self')
    processes = []
    for pid in names:
        if not pid.isdigit():
            continue
        if not is_native_process(pid, collector_nspid):
            continue
        args = read_proc_cmdline(pid)
        user = proc_username(pid)
        if not args or not user:
            continue
        processes.append((pid, user, args))
    return processes

def postgres_running():
    """Return True if the process list contains a native PostgreSQL server"""
    return any(is_postgres_server(args) for _pid, _user, args in list_processes())

def discover_clusters():
    """Return running PostgreSQL clusters from the process list"""
    clusters = []
    seen = set()
    used_names = set()
    for pid, user, args in list_processes():
        cluster = parse_postgres_server(user, args, pid=pid)
        if not cluster:
            continue
        key = cluster['datadir']
        if key in seen:
            continue
        seen.add(key)
        port, host = read_pidfile(cluster['datadir'])
        if port:
            cluster['port'] = port
        if host:
            cluster['host'] = host
        cluster['name'] = unique_archive_name(f'cluster_{cluster["port"]}', used_names, 'cluster')
        cluster['meta'] = cluster_meta(cluster)
        clusters.append(cluster)
    return clusters

def cluster_meta(cluster):
    """Return serializable PostgreSQL cluster metadata for pginfo reports"""
    return {
        'name': cluster.get('name'),
        'port': cluster.get('port'),
        'host': cluster.get('host'),
        'datadir': cluster.get('datadir'),
        'config_file': cluster.get('config_file'),
        'bindir': cluster.get('bindir'),
        'user': cluster.get('user'),
        'pid': cluster.get('pid'),
    }

def cluster_config_paths(cluster):
    """Return the requested config files from the cluster data directory"""
    datadir = cluster.get('datadir')
    if not datadir:
        return []
    return [os.path.join(datadir, name) for name in postgres_config['files']]


def run_as_user(user, argv, timeout=60):
    """Run argv as the given OS user with a minimal environment"""
    pw = pwd.getpwnam(user)

    def preexec():
        groups = [g.gr_gid for g in grp.getgrall() if user in g.gr_mem]
        os.setgid(pw.pw_gid)
        groups.append(pw.pw_gid)
        os.setgroups(groups)
        os.setuid(pw.pw_uid)

    env = {
        'PATH': '/usr/sbin:/usr/bin:/bin:/sbin',
        'HOME': pw.pw_dir,
        'USER': user,
        'LOGNAME': user,
    }
    proc = Popen(argv, env=env, stdin=PIPE, stdout=PIPE, stderr=PIPE, encoding='utf-8', errors='replace', preexec_fn=preexec)
    try:
        stdout, stderr = proc.communicate(timeout=timeout)
    except TimeoutExpired:
        proc.kill()
        proc.communicate()
        raise
    return stdout, stderr, proc.returncode

def psql_argv(cluster, extra, dbname='postgres'):
    """Build a psql argument list for one cluster database"""
    argv = [
        psql_bin(cluster.get('bindir')),
        '-X',
        '-d', dbname,
        '-p', str(cluster.get('port') or '5432'),
    ]
    host = cluster.get('host')
    if host:
        argv.extend(['-h', host])
    argv.extend(extra)
    return argv

class JSONPlusPGInfo(JSONPlus):
    """Create a PostgreSQL psql report"""
    def __init__(self, cluster, data='', errors=None, **kwargs):
        super().__init__()
        self.info['mediatype'] = 'pginfo'
        self.info['format'] = 'psql'
        self.info['postgres'] = cluster.get('meta') or cluster_meta(cluster)
        self.info['psql'] = kwargs
        self.data = data or ''
        self.errors = errors
        self.missing = False

        status = kwargs.get('status')
        returncode = kwargs.get('returncode')
        if status:
            self.info['status'] = status
        elif returncode:
            self.info['status'] = 'FAILED'
        else:
            self.info['status'] = 'OK'

def jsonplus_pginfo(cluster, stdout, stderr, returncode, status=None, missing=False, dbname=None, script=None, elapsed=None, command=None, user=None):
    """Build a pginfo result from captured psql output"""
    if status is None:
        status = 'FAILED' if returncode else 'OK'
    jp = JSONPlusPGInfo(
        cluster,
        data=stdout,
        errors=stderr,
        script=script,
        database=dbname,
        elapsed=elapsed,
        status=status,
        returncode=returncode,
        command=command,
        user=user or cluster.get('user') or 'postgres',
    )
    jp.missing = missing
    return jp

def run_psql(cluster, extra, timeout=60, dbname='postgres', script=None):
    """Run psql for a cluster database as the database OS user"""
    argv = psql_argv(cluster, extra, dbname=dbname)
    command = ' '.join(argv)
    user = cluster.get('user') or 'postgres'
    start = time.time()
    try:
        stdout, stderr, returncode = run_as_user(user, argv, timeout=timeout)
        elapsed = round(time.time() - start, 2)
        return jsonplus_pginfo(cluster, stdout, stderr, returncode, dbname=dbname, script=script, elapsed=elapsed, command=command, user=user)
    except TimeoutExpired as e:
        elapsed = round(time.time() - start, 2)
        return jsonplus_pginfo(cluster, '', str(e), None, status='TIMEOUT', dbname=dbname, script=script, elapsed=elapsed, command=command, user=user)
    except KeyError:
        elapsed = round(time.time() - start, 2)
        return jsonplus_pginfo(cluster, '', f'Unknown user {user}', None, status='ERROR', dbname=dbname, script=script, elapsed=elapsed, command=command, user=user)
    except OSError as e:
        elapsed = round(time.time() - start, 2)
        missing = e.errno == errno.ENOENT
        return jsonplus_pginfo(cluster, '', strerror(e.errno), None, status='ERROR', missing=missing, dbname=dbname, script=script, elapsed=elapsed, command=command, user=user)

def skip_sql_scripts(args):
    """Return the set of SQL script names requested by --skip-sql"""
    if not args.skip_sql:
        return set()
    return {item.strip() for item in args.skip_sql.split(',') if item.strip()}

def script_skipped(script, skip):
    """Return True if a packaged SQL script should be skipped"""
    tag = script[:-4] if script.endswith('.sql') else script
    return script in skip or tag in skip

def parse_database_list(output):
    """Return database names from unaligned psql output"""
    names = []
    seen = set()
    for line in (output or '').splitlines():
        name = line.strip()
        if not name or name in seen:
            continue
        seen.add(name)
        names.append(name)
    return names

def list_connectable_databases(cluster, dbname):
    """List databases that allow connections, using the given maintenance database"""
    list_sql = 'SELECT datname FROM pg_database WHERE datallowconn ORDER BY datname'
    result = run_psql(cluster, ['-At', '-c', list_sql], dbname=dbname, script='databases_connectable')
    if result.info.get('status') != 'OK':
        return result, []
    return result, parse_database_list(result.data)

def choose_cluster_database(cluster):
    """Return a database name that accepts connections, preferring postgres"""
    for dbname in ('postgres', 'template1'):
        probe = run_psql(cluster, ['-At', '-c', 'SELECT 1'], dbname=dbname, script='connect')
        if probe.info.get('status') == 'OK':
            return dbname, probe
    return 'postgres', probe

def run_sql_script(args, cluster, script, dbname):
    """Run one packaged SQL script against a cluster database"""
    sqlpath = os.path.join(args.tempdir, f'dbcollect-pg-{cluster["name"]}-{safe_archive_name(dbname, "database")}-{script}')
    result = None
    try:
        sql = get_pkg_resource('plugins.postgres.sql', script)
        write_file(sqlpath, sql if sql.endswith('\n') else sql + '\n')
        os.chmod(sqlpath, 0o644)
        result = run_psql(cluster, ['-f', sqlpath], dbname=dbname, script=script)
    except Exception as e: # pylint: disable=broad-exception-caught
        logging.exception('PostgreSQL script %s failed: %s', script, e)
        result = jsonplus_pginfo(cluster, '', str(e), None, status='ERROR', dbname=dbname, script=script)
    finally:
        try:
            os.unlink(sqlpath)
        except OSError:
            pass
    return result

def queue_sql_scripts(args, rootqueue, cluster, scripts, dbname, prefix, skip):
    """Run packaged SQL scripts and queue the results"""
    for script in scripts:
        tag = script[:-4] if script.endswith('.sql') else script
        if script_skipped(script, skip):
            logging.debug('Skipping PostgreSQL script %s', script)
            continue
        result = run_sql_script(args, cluster, script, dbname)
        result.name = f'{prefix}/{tag}.jsonp'
        rootqueue.put(result, timeout=ROOTQUEUE_TIMEOUT)

def queue_cluster_sql(args, rootqueue, cluster):
    """Connect to one cluster and run packaged SQL files"""
    cluster_db, _probe = choose_cluster_database(cluster)
    show_sql = "SELECT name, setting FROM pg_settings WHERE name IN ('config_file', 'hba_file', 'ident_file', 'data_directory') ORDER BY name"
    show = run_psql(cluster, ['-At', '-F', '|', '-c', show_sql], dbname=cluster_db, script='file_settings')
    show.name = f'postgres/{cluster["name"]}/sql/file_settings.jsonp'
    rootqueue.put(show, timeout=ROOTQUEUE_TIMEOUT)

    skip = skip_sql_scripts(args)
    queue_sql_scripts(args, rootqueue, cluster, postgres_config['sql_cluster'], cluster_db, f'postgres/{cluster["name"]}/sql', skip)

    list_result, databases = list_connectable_databases(cluster, cluster_db)
    list_result.name = f'postgres/{cluster["name"]}/sql/databases_connectable.jsonp'
    rootqueue.put(list_result, timeout=ROOTQUEUE_TIMEOUT)

    if list_result.info.get('status') != 'OK':
        logging.debug('PostgreSQL database list failed for cluster %s', cluster['name'])
        return

    used_names = set()
    for dbname in databases:
        dirname = unique_archive_name(dbname, used_names, 'database')
        prefix = f'postgres/{cluster["name"]}/db/{dirname}/sql'
        queue_sql_scripts(args, rootqueue, cluster, postgres_config['sql_database'], dbname, prefix, skip)

def queue_postgres_root(args, rootqueue):
    """Queue PostgreSQL config files and SQL output for the archive"""
    logging.info('Collecting PostgreSQL root info')

    progress = Progress(args)
    clusters = discover_clusters()

    for cluster in clusters:
        for path in cluster_config_paths(cluster):
            queue_postgres_file(path, cluster, progress, rootqueue)
        queue_cluster_sql(args, rootqueue, cluster)

    progress.clear()
