import os, sys, logging, platform
from queue import Full

from lib.compat import Progress
from lib.errors import Errors
from lib.config import linux_config, ROOTQUEUE_TIMEOUT
from lib.jsonfile import JSONPlusCommand
from plugins.proxmox import ProxmoxPlugin
from plugins.proxmox.collect import queue_proxmox_root
from plugins.docker import DockerPlugin
from plugins.docker.collect import queue_docker_root

def run_root_commands(args, rootqueue):
    """Run the Linux root commands from the config"""
    if platform.system() != 'Linux':
        return

    progress = Progress(args)
    for tag, cmd in linux_config['rootcommands'].items():
        jp = JSONPlusCommand(args, cmd=cmd, progress=progress)
        jp.name = f'cmd_root/{tag}.jsonp'
        rootqueue.put(jp, timeout=ROOTQUEUE_TIMEOUT)

    progress.clear()

def root_worker(args, exchange):
    """Collect root-only data and send it to the dbcollect worker"""
    # Wait for signal from dbcollect worker
    ready = exchange.ready.wait(10)
    if ready is False:
        logging.error(Errors.E047)
        return

    # check if user is root and root commands are not disabled
    if args.no_root:
        logging.info('Skipping root commands (--no-root)')
        exchange.queue.put(None, timeout=ROOTQUEUE_TIMEOUT)

    elif os.getuid() != 0:
        logging.info('Not running as root, skipping root commands')
        exchange.queue.put(None, timeout=ROOTQUEUE_TIMEOUT)

    else:
        try:
            logging.info('Running root tasks')
            run_root_commands(args, exchange.queue)

            try:
                if ProxmoxPlugin().detect(args):
                    queue_proxmox_root(args, exchange.queue)
            except Full:
                raise
            except Exception as e: # pylint: disable=broad-exception-caught
                logging.exception('Plugin proxmox collection failed: %s', e)

            try:
                if DockerPlugin().detect(args):
                    queue_docker_root(args, exchange.queue)
            except Full:
                raise
            except Exception as e: # pylint: disable=broad-exception-caught
                logging.exception('Plugin docker collection failed: %s', e)

            exchange.queue.put(None, timeout=ROOTQUEUE_TIMEOUT)

        except Full:
            logging.error(Errors.E045)
            sys.exit(10)

        except Exception as e: # pylint: disable=broad-exception-caught
            logging.exception(Errors.E001, e)
            sys.exit(99)
