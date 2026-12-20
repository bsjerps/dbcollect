"""
collect.py - Docker collection helpers
Copyright (c) 2026 - Bart Sjerps <bart@dirty-cache.com>
License: GPLv3+
"""

import os, re, glob, json, logging

from lib.compat import Progress, execute, TimeoutExpired
from lib.config import ROOTQUEUE_TIMEOUT
from lib.jsonfile import JSONPlusCommand, JSONPlusFile
from plugins.docker.config import docker_config

SAFE_ID = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.:-]*$')
SAFE_PATH = re.compile(r'^/[^\s]+$')
COMPOSE_FILENAMES = (
    'compose.yaml',
    'compose.yml',
    'docker-compose.yaml',
    'docker-compose.yml',
    'compose.override.yaml',
    'compose.override.yml',
    'docker-compose.override.yaml',
    'docker-compose.override.yml',
)

def docker_bin():
    """Return the Docker CLI path used for collection commands"""
    for path in ('/usr/bin/docker', '/usr/local/bin/docker'):
        if os.path.isfile(path) and os.access(path, os.X_OK):
            return path
    return '/usr/bin/docker'

def docker_command(template):
    """Fill the Docker CLI path into a command template"""
    return template.format(docker=docker_bin())

def queue_docker_file(path, progress, rootqueue):
    """Queue one Docker-related file for the archive"""
    jp = JSONPlusFile(path=path, progress=progress)
    jp.name = f'docker{path}.jsonp'
    rootqueue.put(jp, timeout=ROOTQUEUE_TIMEOUT)

def docker_info(archive, args):
    """Run the non-root Docker commands from the config"""
    logging.info('Collecting Docker info')

    progress = Progress(args)
    for tag, cmd in docker_config['commands'].items():
        df = JSONPlusCommand(args, cmd=docker_command(cmd), progress=progress)
        archive.store_command('docker', f'docker/cmd/{tag}.jsonp', df)

    progress.clear()

def docker_list(args_suffix):
    """Return Docker object IDs or names from a list command"""
    cmd = docker_command('{docker} ' + args_suffix)
    try:
        result = execute(cmd, timeout=60)
    except (OSError, TimeoutExpired) as e:
        logging.debug('Docker list failed (%s): %s', cmd, e)
        return []

    if result.returncode:
        logging.debug('Docker list failed (%s): %s', cmd, result.stderr.strip())
        return []

    items = []
    seen = set()
    for line in result.stdout.splitlines():
        item = line.strip()
        if not item or item in seen:
            continue
        if SAFE_ID.match(item):
            seen.add(item)
            items.append(item)
        else:
            logging.debug('Skipping unsafe Docker identifier: %s', item)
    return items

def inspect_object_name(kind, inspect_data, fallback):
    """Return the Docker object name from inspect JSON, or the fallback ID"""
    try:
        objects = json.loads(inspect_data)
        obj = objects[0]
    except (TypeError, ValueError, IndexError, KeyError):
        return fallback

    if not isinstance(obj, dict):
        return fallback

    if kind == 'containers':
        name = obj.get('Name') or fallback
        return name.lstrip('/') or fallback

    if kind == 'images':
        tags = obj.get('RepoTags') or []
        for tag in tags:
            if tag and tag != '<none>:<none>':
                return tag
        return obj.get('Id') or fallback

    return obj.get('Name') or fallback

def volume_mountpoint(inspect_data):
    """Return a safe volume Mountpoint from docker volume inspect JSON"""
    try:
        objects = json.loads(inspect_data)
        obj = objects[0]
    except (TypeError, ValueError, IndexError, KeyError):
        return None

    if not isinstance(obj, dict):
        return None

    path = obj.get('Mountpoint') or ''
    if not SAFE_PATH.match(path):
        logging.debug('Skipping unsafe Docker volume path: %s', path)
        return None
    if '..' in path.split('/'):
        logging.debug('Skipping Docker volume path with parent segments: %s', path)
        return None
    return path

def safe_inspect_filename(name):
    """Make a Docker object name safe to use as an archive filename"""
    name = (name or '').strip().lstrip('/')
    name = name.replace('/', '_').replace('\0', '')
    if not name or name in ('.', '..'):
        return 'unnamed'
    return name

def unique_inspect_filename(name, used):
    """Return a unique filename, numbering duplicates as name_1, name_2, ..."""
    base = safe_inspect_filename(name)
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

def add_compose_path(paths, seen, path):
    """Record a Compose file path if it is new"""
    if not path:
        return
    path = os.path.abspath(path)
    if path in seen:
        return
    seen.add(path)
    paths.append(path)

def add_compose_paths_from_value(paths, seen, value):
    """Split a Compose path list and record each entry"""
    if not value:
        return
    for part in value.split(','):
        add_compose_path(paths, seen, part.strip())

def add_compose_from_workdir(paths, seen, workdir):
    """Collect standard Compose filenames from a project directory"""
    if not workdir:
        return
    workdir = os.path.abspath(workdir)
    if os.path.isfile(workdir):
        add_compose_path(paths, seen, workdir)
        return
    if not os.path.isdir(workdir):
        return
    for name in COMPOSE_FILENAMES:
        candidate = os.path.join(workdir, name)
        if os.path.isfile(candidate):
            add_compose_path(paths, seen, candidate)

def compose_paths_from_inspect(inspect_data):
    """Extract Compose file paths from docker inspect JSON"""
    paths = []
    seen = set()
    try:
        objects = json.loads(inspect_data)
    except (TypeError, ValueError):
        return paths

    if not isinstance(objects, list):
        return paths

    for obj in objects:
        if not isinstance(obj, dict):
            continue
        labels = ((obj.get('Config') or {}).get('Labels')) or {}
        if not isinstance(labels, dict):
            continue
        add_compose_paths_from_value(paths, seen, labels.get('com.docker.compose.project.config_files'))
        add_compose_from_workdir(paths, seen, labels.get('com.docker.compose.project.working_dir'))
    return paths

def compose_paths_from_ls():
    """Extract Compose file paths from docker compose ls JSON"""
    paths = []
    seen = set()
    cmd = docker_command('{docker} compose ls -a --format json')
    try:
        result = execute(cmd, timeout=60)
    except (OSError, TimeoutExpired) as e:
        logging.debug('Docker compose ls failed: %s', e)
        return paths

    if result.returncode:
        logging.debug('Docker compose ls failed: %s', result.stderr.strip())
        return paths

    try:
        projects = json.loads(result.stdout or '[]')
    except ValueError:
        logging.debug('Docker compose ls JSON could not be parsed')
        return paths

    if not isinstance(projects, list):
        return paths

    for project in projects:
        if not isinstance(project, dict):
            continue
        add_compose_paths_from_value(paths, seen, project.get('ConfigFiles'))
    return paths

def queue_docker_inspect(args, progress, rootqueue, kind, inspect_cmd, items, compose_paths, compose_seen):
    """Queue docker inspect output for each listed object"""
    used_names = set()
    for item in items:
        jp = JSONPlusCommand(args, cmd=docker_command(f'{{docker}} {inspect_cmd} {item}'), progress=progress)
        name = inspect_object_name(kind, jp.data, item) if jp.data else item
        filename = unique_inspect_filename(name, used_names)
        jp.name = f'docker/inspect/{kind}/{filename}.jsonp'
        rootqueue.put(jp, timeout=ROOTQUEUE_TIMEOUT)

        if kind == 'containers' and jp.data:
            for path in compose_paths_from_inspect(jp.data):
                add_compose_path(compose_paths, compose_seen, path)

        if kind == 'volumes' and jp.data:
            mountpoint = volume_mountpoint(jp.data)
            if mountpoint:
                du = JSONPlusCommand(args, cmd=f'du -ms {mountpoint}', progress=progress)
                du.name = f'docker/volume_size/{filename}.jsonp'
                rootqueue.put(du, timeout=ROOTQUEUE_TIMEOUT)

def queue_docker_root(args, rootqueue):
    """Queue Docker root commands, inspect data, and config files for the archive"""
    logging.info('Collecting Docker root info')

    progress = Progress(args)
    for tag, cmd in docker_config['rootcommands'].items():
        jp = JSONPlusCommand(args, cmd=docker_command(cmd), progress=progress)
        jp.name = f'docker/cmd_root/{tag}.jsonp'
        rootqueue.put(jp, timeout=ROOTQUEUE_TIMEOUT)

    for path in docker_config['files']:
        queue_docker_file(path, progress, rootqueue)

    for pattern in docker_config['globs']:
        for path in sorted(glob.glob(pattern)):
            if os.path.isfile(path):
                queue_docker_file(path, progress, rootqueue)

    compose_paths = []
    compose_seen = set()
    for path in compose_paths_from_ls():
        add_compose_path(compose_paths, compose_seen, path)

    queue_docker_inspect(
        args, progress, rootqueue, 'containers', 'inspect',
        docker_list('ps -aq --no-trunc'), compose_paths, compose_seen,
    )
    queue_docker_inspect(
        args, progress, rootqueue, 'images', 'image inspect',
        docker_list('image ls -aq --no-trunc'), compose_paths, compose_seen,
    )
    queue_docker_inspect(
        args, progress, rootqueue, 'networks', 'network inspect',
        docker_list('network ls -q --no-trunc'), compose_paths, compose_seen,
    )
    queue_docker_inspect(
        args, progress, rootqueue, 'volumes', 'volume inspect',
        docker_list('volume ls -q'), compose_paths, compose_seen,
    )

    for path in compose_paths:
        if os.path.isfile(path):
            queue_docker_file(path, progress, rootqueue)

    progress.clear()
