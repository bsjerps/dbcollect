"""
collect.py - Linux collection helpers
Copyright (c) 2026 - Bart Sjerps <bart@dirty-cache.com>
License: GPLv3+
"""

# pylint: disable=unused-argument

import os, re, stat, logging

from lib.config import ROOTQUEUE_TIMEOUT
from lib.errors import Errors, CustomException
from lib.user import getuser, getgroup
from lib.jsonfile import JSONPlus, JSONPlusDirectories, JSONPlusCommand, JSONPlusFile
from lib.compat import Progress, load_file, execute, listdir
from plugins.linux.config import linux_config

SYSTEMD_UNIT_SUFFIXES = (
    '.service', '.socket', '.timer', '.path', '.mount',
    '.automount', '.swap', '.target', '.slice',
)

def get_disklist():
    """Get configuration for all disks"""
    disklist = []
    lsblk = execute('lsblk -dno name')
    for dev in lsblk.stdout.rstrip().splitlines():
        info = { 'name': dev, 'properties': {} }
        for file in  ['dev', 'device/model','device/rev','device/queue_depth','device/vendor','device/serial','size','queue/scheduler']:
            path = os.path.join(f'/sys/class/block/{dev}/{file}')
            var = file.rpartition('/')[-1]
            try:
                data = load_file(path).strip()
                if var in ('queue_depth','size'):
                    data = int(data)
                info[var] = data

            except IOError:
                info[var] = None

        cmd = f'udevadm info -q symlink -n {dev}'
        udevadm = execute(cmd)
        if udevadm.returncode != 0:
            info['udevadm_cmd'] = { 'command': cmd, 'stdout': udevadm.stdout, 'stderr': udevadm.stderr, 'rc': udevadm.returncode }

        info['symlinks'] = udevadm.stdout.split()
        cmd = f'udevadm info -q property -n {dev}'
        udevinfo = execute(cmd)
        for k, v in re.findall(r'^(\S+)=(.*)', udevinfo.stdout, re.M):
            info['properties'][k] = v

        disklist.append(info)

    diskinfo = JSONPlus()
    diskinfo.set('diskinfo', {'disklist': disklist })
    return diskinfo

def get_blockdevs():
    """Get configuration for all logical block devices"""
    blockinfo = {}
    for root, _, files in os.walk('/dev'):
        for file in sorted(files):
            path = os.path.join(root, file)
            try:
                st = os.stat(path)
                if not stat.S_ISBLK(st.st_mode):
                    continue

                dev = os.path.realpath(path)
                name = os.path.basename(dev)

                if name not in blockinfo:
                    blockinfo[name] = {
                        'major': os.major(st.st_rdev),
                        'minor': os.minor(st.st_rdev),
                        'mode': st.st_mode,
                        'user': getuser(st.st_uid),
                        'group': getgroup(st.st_gid),
                        'path': dev,
                        'links': [],
                        'properties': {}
                    }
                    udevinfo = execute(f'udevadm info -q property -n {name}')
                    for k, v in re.findall(r'^(\S+)=(.*)', udevinfo.stdout, re.M):
                        blockinfo[name]['properties'][k] = v

                blockinfo[name]['links'].append(path)

            except OSError:
                continue

    blockdevs = [blockinfo[name] for name, _ in blockinfo.items()]

    blkinfo = JSONPlus()
    blkinfo.set('blockinfo', {'blockdevices': blockdevs} )
    return blkinfo

def get_niclist():
    """Get configuration for all network interfaces"""
    niclist = []
    for dev in listdir('/sys/class/net'):
        if dev == 'lo':
            continue

        info = { 'name': dev }
        directory = os.path.join('/sys/class/net', dev)
        if not os.path.isdir(directory):
            continue

        for var in ['mtu', 'speed', 'address','duplex']:
            path = os.path.join(directory, var)
            try:
                data = load_file(path).rstrip()
                if var in ('mtu','speed'):
                    data = int(data)
                info[var] = data

            except  (IOError, OSError):
                info[var] = None

        niclist.append(info)

    nicinfo = JSONPlus()
    nicinfo.set('nicinfo', {'niclist': niclist} )
    return nicinfo

def get_linux_config(archive):
    """Get Linux system configuration"""
    info = {}
    for cmd in ('sestatus','uptime'):
        try:
            completed = execute(cmd)
            if completed.returncode != 0:
                info[f'{cmd}_error'] = { 'command': cmd, 'stdout': completed.stdout, 'stderr': completed.stderr, 'rc': completed.returncode }
            if cmd == 'sestatus':
                try:
                    out = completed.stdout.split()[-1]
                except IndexError:
                    raise CustomException(Errors.E001 % 'sestatus')
                info[cmd] = out.strip()

        except OSError as e:
            info[cmd] = None
            logging.warning(Errors.W005, cmd, e)

    try:
        for file in os.listdir('/sys/class/dmi/id'):
            if file in ('modalias','uevent'):
                continue
            path = os.path.join('/sys/class/dmi/id', file)
            if os.path.isfile(path):
                try:
                    data = load_file(path)
                    info[file] = data.rstrip()
                except IOError:
                    info[file] = None

    except OSError as e:
        logging.warning(Errors.W006, e)

    hostinfo = JSONPlus()
    hostinfo.set('hostinfo', info)
    archive.writestr('linux/hostinfo.json', hostinfo.dump())

    diskinfo = get_disklist()
    archive.writestr('linux/diskinfo.json', diskinfo.dump())

    nicinfo = get_niclist()
    archive.writestr('linux/nicinfo.json', nicinfo.dump())

    blkinfo = get_blockdevs()
    archive.writestr('linux/blockinfo.json', blkinfo.dump())

def get_linux_sar(args, archive):
    """Get all (binary) SAR files"""
    if args.no_sar:
        return

    logging.info('Collecting Linux SAR files')

    sar_directories = ('/var/log/sa', '/var/log/sysstat')
    sarinfo  = JSONPlusDirectories(*sar_directories)

    try:
        sarversion = execute('sar -V')
        sarinfo.set('sar', { 'version': sarversion.stderr.strip() })

    except OSError:
        logging.warning(Errors.W008)

    archive.writestr('linux/sarinfo.json', sarinfo.dump())

    if os.path.isfile('/usr/bin/systemctl'):
        collect_timer = execute('systemctl is-active --quiet sysstat-collect.timer')
        if collect_timer.returncode != 0:
            logging.warning(Errors.W009)

    for sardir in ('/var/log/sa', '/var/log/sysstat'):
        for sarfile in listdir(sardir):
            path = os.path.join(sardir, sarfile)
            if sarfile.startswith('sa'):
                if sarfile.startswith('sar'):
                    continue
                archive.store(path, 'linux/' + path.lstrip('/'))

def get_linux_commands(args, archive):
    """Run the non-root commands for the OS specified in the config"""

    lsblk = execute('lsblk -V')
    try:
        lsblk_version = lsblk.stdout.split()[-1]
    except IndexError:
        raise CustomException(Errors.E001 % 'lsblk -V')

    progress = Progress(args)

    for tag, cmd in linux_config['commands'].items():
        # filter lsblk depending on the version of util-linux
        if tag == 'lsblk_long' and lsblk_version.startswith('2.1'):
            continue
        if tag == 'lsblk_el6' and not lsblk_version.startswith('2.1'):
            continue

        df = JSONPlusCommand(args, cmd=cmd, progress=progress)
        archive.store_command('linux', f'linux/cmd/{tag}.jsonp', df)

def get_linux_files(args, archive):
    """Get linux files from configuration"""

    progress = Progress(args)
    for file in linux_config['files']:
        df = JSONPlusFile(progress=progress, path=file)
        archive.store_file('linux', 'linux' + file + '.jsonp', df)

def get_linux_udev(args, archive):
    """Get udev rules files"""

    progress = Progress(args)
    for file in listdir('/etc/udev/rules.d/'):
        path = os.path.join('/etc/udev/rules.d/', file)
        if os.path.isfile(path) and file.endswith('.rules'):
            df = JSONPlusFile(path=path, progress=progress)
            archive.store_file('linux', 'linux' + path + '.jsonp', df)

def is_linux_systemd_file(path):
    """Return True if path is a custom systemd unit or a drop-in override"""
    if os.path.islink(path) or not os.path.isfile(path):
        return False

    name = os.path.basename(path)
    parent = os.path.basename(os.path.dirname(path))
    if parent.endswith('.d') and name.endswith('.conf'):
        return True

    return name.endswith(SYSTEMD_UNIT_SUFFIXES)

def get_linux_systemd(args, archive):
    """Get custom systemd unit files and drop-in overrides from /etc/systemd"""

    progress = Progress(args)
    for root, _, files in os.walk('/etc/systemd', followlinks=False):
        for file in sorted(files):
            path = os.path.join(root, file)
            if is_linux_systemd_file(path):
                df = JSONPlusFile(path=path, progress=progress)
                archive.store_file('linux', 'linux' + path + '.jsonp', df)

def linux_info(archive, args):
    """Collect Linux OS, command, file, udev, systemd, and SAR data"""
    logging.info('Collecting Linux info')

    get_linux_config(archive)
    get_linux_commands(args, archive)
    get_linux_files(args, archive)
    get_linux_udev(args, archive)
    get_linux_systemd(args, archive)
    get_linux_sar(args, archive)

def queue_linux_root(args, rootqueue):
    """Queue Linux root commands for the archive"""
    logging.info('Collecting Linux root info')

    progress = Progress(args)
    for tag, cmd in linux_config['rootcommands'].items():
        jp = JSONPlusCommand(args, cmd=cmd, progress=progress)
        jp.name = f'linux/cmd_root/{tag}.jsonp'
        rootqueue.put(jp, timeout=ROOTQUEUE_TIMEOUT)

    progress.clear()
