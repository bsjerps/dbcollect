"""
detect.py - Detect and setup running Oracle instances
Copyright (c) 2025 - Bart Sjerps <bart@dirty-cache.com>
License: GPLv3+
"""
import os, re, logging, pwd, grp

from lib.errors import Errors, CustomException, SQLError, OracleNotAvailable, LogonDenied, SQLConnectionError, SQLPlusError, SQLTimeout
from lib.compat import load_file, execute
from plugins.oracle.sqlplus import sqlplus

def sqlplus_status(args, sid, orahome, connectstring):
    """Get instance status"""
    timeout = 10
    if args.no_timeout:
        timeout = None

    proc   = sqlplus(orahome, sid, connectstring, '/tmp', timeout=timeout)
    out, _ = proc.communicate('WHENEVER SQLERROR EXIT SQL.SQLCODE\nSET HEAD OFF PAGES 0\nSELECT STATUS from v$instance;')

    if proc.returncode == 0:
        return out.strip()

    if proc.returncode == 124:
        # timeout command exit code
        raise SQLTimeout

    if proc.returncode == 127:
        # sqlplus executable 
        raise SQLPlusError(Errors.E019, sid, 'rc=127')

    for oerr, msg in re.findall(r'^(ORA-\d+):\s+(.*)', out, re.M):
        # Known errors:
        # ORA-00942: table or view does not exist
        # ORA-01017: invalid username/password; logon denied
        # ORA-01033: ORACLE initialization or shutdown in progress
        # ORA-01034: ORACLE not available
        # ORA-01045: user <user> lacks CREATE SESSION privilege; logon denied
        # ORA-12154: TNS:could not resolve the connect identifier specified
        # ORA-12514: TNS:listener does not currently know of service requested in connect
        # ORA-12528: TNS:listener: all appropriate instances are blocking new connections
        # ORA-12537: TNS:connection closed
        # ORA-12541: TNS:no listener
        # ORA-12543: TNS:destination host unreachable
        # ORA-12547, TNS:lost contact
        # ORA-28000: The account is locked.

        if oerr == 'ORA-01017':
            # usually happens when using the wrong ORACLE_HOME or incorrect groups, try the next one
            check_dba_group(sid, orahome)
            raise LogonDenied

        if oerr == 'ORA-01034':
            # usually happens when using the wrong ORACLE_HOME, try the next one
            raise OracleNotAvailable

        # Other ORA errors
        raise SQLError(oerr, msg)

    logging.debug('sqlplus output:\n%s', out)
    raise SQLConnectionError(Errors.E001, 'SQL*Plus failed without ORA-* error')

def check_dba_group(sid, orahome):
    """Check if current user is member of the OSDBA group"""
    try:
        config_c = load_file(os.path.join(orahome, 'rdbms/lib/config.c'))

    except IOError:
        logging.debug('Reading config.c failed')
        return

    r = re.search(r'^.Ldba_string:\s+.string\s+"(\w+)"', config_c, re.M)
    if not r:
        logging.warning(Errors.W010, sid)
        return

    dba_group   = r.group(1)
    user        = pwd.getpwuid(os.getuid()).pw_name
    user_groups = os.getgroups()
    try:
        user_gid = grp.getgrnam(dba_group).gr_gid
    except KeyError:
        logging.warning(Errors.W018, sid, dba_group)
        return

    if user_gid not in user_groups:
        logging.warning(Errors.W011, sid, user, dba_group)

def check_orahome(orahome):
    """Check if orahome is a valid ORACLE_HOME"""
    crsctl_bin  = os.path.join(orahome, 'bin', 'crsctl')
    sqlplus_bin = os.path.join(orahome, 'bin', 'sqlplus')

    if os.path.isfile(crsctl_bin):
        # This is a grid home
        logging.debug('Skipping %s (is GRID_HOME)', orahome)
        return False

    if not os.path.isfile(sqlplus_bin):
        # This is another oracle_home type (i.e. oraagent) - not usable
        logging.debug('Skipping ORACLE_HOME %s (no sqlplus executable %s)', orahome, sqlplus_bin)
        return False

    return True

def get_orahome(args, sid):
    """Find ORACLE_HOME candidates for instance sid"""
    if args.orahome:
        # Use args first
        for orahome in args.orahome.split(','):
            if check_orahome(orahome):
                yield orahome

    if not args.no_oratab:
        # if entry is in oratab, use it
        try:
            oratab = load_file('/etc/oratab')
        except IOError:
            logging.error(Errors.E018)

        else:
            r = re.search(rf'^{re.escape(sid)}:(\S+):[YyNn]', oratab, re.M)
            if r:
                orahome = r.group(1)
                if check_orahome(orahome):
                    yield orahome
            else:
                logging.debug('%s not found in oratab', sid)

    if not args.no_orainv:
        # Alternatively, get all inventory candidates
        try:
            orainstloc = load_file('/etc/oraInst.loc')
        except IOError:
            logging.error(Errors.E016)

        else:
            if not orainstloc:
                logging.error(Errors.E016)
            else:
                r = re.match(r'inventory_loc=(.*)', orainstloc)
                if r:
                    inventory_path = os.path.join(r.group(1), 'ContentsXML/inventory.xml')
                    try:
                        inventory = load_file(inventory_path)
                    except IOError:
                        logging.warning(Errors.E017, inventory_path)

                    else:
                        for orahome in re.findall(r"<HOME NAME=\"\S+\"\sLOC=\"(\S+)\"", inventory):
                            if check_orahome(orahome):
                                yield orahome
                else:
                    logging.error(Errors.E016)

def try_connect(args, sid, connectstring=None):
    """Try to connect to the instance using all oracle_home candidates and methods"""
    orahomes = []
    for orahome in get_orahome(args, sid):
        # Check if orahome is used before on this instance
        if orahome in orahomes:
            logging.debug('%s: Duplicate ORACLE_HOME %s, skipping', sid, orahome)
            continue
        orahomes.append(orahome)

        if connectstring:
            logging.info('%s: Trying %s using connectstring', sid, orahome)
        else:
            logging.info('%s: Trying %s as sysdba', sid, orahome)

        try:
            status = sqlplus_status(args, sid, orahome, connectstring)
            logging.info('%s: status is %s', sid, status)
            return orahome

        except LogonDenied:
            logging.warning(Errors.W012, sid, orahome)

        except OracleNotAvailable:
            logging.warning(Errors.W017, sid, orahome)

        except SQLTimeout:
            logging.warning(Errors.E030, sid, orahome)

        except SQLError as e:
            logging.warning(Errors.W016, sid, orahome, *e.args)

        except (SQLPlusError, SQLConnectionError) as e:
            logging.warning(Errors.W016, sid, orahome, type(e).__name__, e)

    raise SQLConnectionError(Errors.E027 % sid)

def get_instances(args):
    """Gets all running sids with a valid ORACLE_HOME, return (sid, oracle_home) pairs"""
    instances = []
    excluded  = args.exclude.split(',') if args.exclude else []
    included  = args.include.split(',') if args.include else []

    # Check if timeout command works
    try:
        execute('timeout --version')
    except OSError:
        logging.debug('timeout missing')

    if args.logons:
        # Connect to services listed in the connect file
        logging.warning(Errors.W015)
        connects = load_file(args.logons)
        for connectstring in re.findall(r'^(\w+\/\S+@\S+/\S+)', connects, re.M):
            r = re.match(r'^\w+\/\S+@\S+/(\S+)', connectstring)
            if not r:
                raise CustomException(Errors.E043 % args.logons)

            sid = r.group(1)
            try:
                orahome = try_connect(args, sid, connectstring)
            except SQLConnectionError:
                logging.error(Errors.E027, sid)
                continue
            instances.append((sid, orahome, connectstring))

    else:
        # get all sids and try to connect
        logging.info('Detecting running Oracle instances')
        ps_out = execute('ps -eo pid,user,group,args')
        # Database PMON only: ora_pmon_<SID>. ASM uses asm_pmon_+ASM and is ignored here.
        # SID starts with a letter and may contain digits, _, $ and #.
        for pid, user, group, sid in re.findall(r'(\d+)\s+(\w+)\s+(\w+)\s+ora_pmon_([A-Za-z][\w$#]*)', ps_out.stdout):
            logging.info('Detected running instance %s, pid=%s, user=%s, group=%s', sid, pid, user, group)
            if sid in excluded:
                logging.warning(Errors.W013, sid)
                continue

            elif included and not sid in included:
                logging.warning(Errors.W014, sid)
                continue

            try:
                orahome = try_connect(args, sid)
            except SQLConnectionError:
                logging.error(Errors.E027, sid)
                continue
            instances.append((sid, orahome, None))

        instlist = [x[0] for x in instances]
        logging.info('Instances detected: %s', ', '.join(instlist))

    return instances
