"""
compat.py - Helper functions for Python 3
Copyright (c) 2025 - Bart Sjerps <bart@dirty-cache.com>
License: GPLv3+
"""

# pylint: disable=unspecified-encoding,consider-using-with,too-few-public-methods

import sys, os, re, errno, logging, time, json
from pkgutil import get_data

from subprocess import Popen, PIPE, TimeoutExpired
from lib.errors import Errors

class Completed():
    """Results of running a Popen command"""
    def __init__(self, stdout, stderr, returncode):
        self.stdout = stdout
        self.stderr = stderr
        self.returncode = returncode

class Progress():
    """Show a non-moving progress message, wipe it after done"""
    def __init__(self, args):
        self.quiet = args.quiet
        self.debug = args.debug

    def __del__(self):
        if self.debug is False:
            self.message('')

    def clear(self):
        """Clear the progress message from the terminal"""
        if self.debug is False:
            sys.stdout.write('\033[2K\033[G')
            sys.stdout.flush()

    def message(self, msg, debug=True):
        """Display a progress message and optionally write it to the debug log"""
        if msg and debug:
            logging.debug(msg)

        if self.quiet is True:
            return

        sys.stdout.write(f'\033[2K{msg}\033[G')
        sys.stdout.flush()
        time.sleep(0.05)

class LinuxRelease():
    """Figure out the release major and minor version of the Linux OS - TBD"""
    def __init__(self, major, minor):
        self.major = major
        self.minor = minor

    def __repr__(self):
        return f'os release {self.major}.{self.minor}'

    @classmethod
    def parse(cls):
        """Detect the Linux release major and minor version"""
        try:
            # Redhat and compatible distros
            data = load_file('/etc/system-release')
            r = re.search(r'release (\d+).(\d+)', data)
            return cls(*r.groups())

        except AttributeError:
            raise ValueError('No release detected in system-release file')

        except IOError:
            pass

        try:
            # Debian and compatible distros
            data = load_file('/etc/os-release')
            r1 = re.search(r'VERSION=\"(\d+).*\"', data, re.M)
            r2 = re.search(r'VERSION=\"(\d+)\.(\d+).*\"', data, re.M)
            if r2:
                # systems with major and minor release, i.e.: VERSION="22.1 (Xia)"
                return cls(*r2.groups())
            elif r1:
                # systems with major release only, i.e. VERSION="12 (bookworm)"
                return cls(r1.group(1), None)
            else:
                return cls(None, None)

        except Exception:
            raise ValueError('No OS release detected')

def quiet():
    """Redirect all output on stdout to /dev/null"""
    sys.stdout = open('/dev/null','w')

def load_file(path):
    """Load data from given path"""
    with open(path) as f:
        return f.read()

def write_file(path, data):
    """Write data to given path"""
    with open(path, 'w') as f:
        f.write(data)

def load_files(*args):
    """Return data in the first file found. IOError if nothing is found"""
    for path in args:
        try:
            return load_file(path)

        except IOError as e:
            if e.errno in [errno.ENOENT, errno.EACCES]:
                continue

    raise IOError(errno.ENOENT, ','.join(args))

def listdir(directory):
    """Return all files/dirs in dir, or empty list if not exists or unreadable"""
    if not os.path.isdir(directory):
        return []
    try:
        return sorted(os.listdir(directory))
    except OSError as e:
        logging.error(Errors.E004, directory, strerror(e.errno))
        return []

def popen(cmd, **kwargs):
    """Wrapper for Popen with UTF-8 text mode"""
    return Popen(cmd, encoding='utf-8', errors='replace', **kwargs)

def get_pkg_resource(package, resource):
    """Get a file from the zipapp package (such as an SQL script)"""
    data = get_data(package, resource)

    if data is None:
        raise ValueError('Resource not found')

    return data.decode()

def strerror(_errno):
    """Wrapper for strerror"""
    if _errno:
        return os.strerror(_errno)

    return 'Unknown Error'

def dump_json(obj):
    """Serialize obj to a JSON string"""
    return json.dumps(obj, indent=2)

def decode(buf):
    """decode binary data into text"""
    if buf is None:
        return None

    return buf.decode(errors='replace')

def execute(cmd, timeout=None, **kwargs):
    """
    Run a command, and return a Completed object.
    kwargs are added to the environment variables (i.e. if ORACLE_HOME needs to be set)
    """

    command = cmd.split(' ')

    # Intentionally do not inherit environment variables.
    # This makes collection predictable and consistent.
    env = {}
    env.update(kwargs)

    env['PATH'] = '/usr/sbin:/usr/bin:/bin:/sbin'

    proc = Popen(command, env=env, stdin=PIPE, stdout=PIPE, stderr=PIPE, encoding='utf-8', errors='replace')
    try:
        stdout, stderr = proc.communicate(timeout=timeout)
    except TimeoutExpired:
        proc.kill()
        raise

    return Completed(stdout, stderr, proc.returncode)
