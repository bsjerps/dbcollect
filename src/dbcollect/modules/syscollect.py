"""
syscollect.py - OS and system functions for dbcollect
Copyright (c) 2025 - Bart Sjerps <bart@dirty-cache.com>
License: GPLv3+
"""

import os, platform, logging
from lib.errors import Errors
from lib.compat import listdir
from lib.jsonfile import JSONPlusDirectories
from modules.linux import get_linux_config, get_linux_sar, get_linux_commands, get_linux_files, get_linux_udev

def nmon_info(archive, args):
    """Get NMON reports"""
    nmondirs = args.nmon.split(',')
    nmoninfo = JSONPlusDirectories(*nmondirs)
    archive.writestr('nmoninfo.json', nmoninfo.dump())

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
            archive.store(path)

def host_info(archive, args):
    """Get OS and run the corresponding OS/SAR module"""
    system = platform.system()
    logging.info('Collecting OS info (%s)', system)

    if args.nmon:
        nmon_info(archive, args)

    if system == 'Linux':
        linux_info(archive, args)

    else:
        logging.error(Errors.E008, system)

def linux_info(archive, args):
    """System/SAR info for Linux"""

    get_linux_config(archive)
    get_linux_commands(args, archive)
    get_linux_files(args, archive)
    get_linux_udev(args, archive)
    get_linux_sar(args, archive)
