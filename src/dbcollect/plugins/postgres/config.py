"""
config.py - PostgreSQL commands, files and SQL scripts for dbcollect
Copyright (c) 2026 - Bart Sjerps <bart@dirty-cache.com>
License: GPLv3+
"""

postgres_config = {
    'commands': {
        'psql_version': '{psql} --version',
    },
    'rootcommands': {
        # cluster SQL runs separately so it can use the database OS user
    },
    'files': [
        '/var/lib/pgsql/data/pg_hba.conf',
        '/var/lib/pgsql/data/pg_ident.conf',
        '/var/lib/pgsql/data/postgresql.conf',
        '/var/lib/pgsql/data/postgresql.auto.conf',
    ],
    'globs': [
        '/etc/postgresql/*/*/pg_hba.conf',
        '/etc/postgresql/*/*/pg_ident.conf',
        '/etc/postgresql/*/*/postgresql.conf',
        '/var/lib/postgresql/*/*/postgresql.auto.conf',
        '/var/lib/pgsql/*/data/pg_hba.conf',
        '/var/lib/pgsql/*/data/pg_ident.conf',
        '/var/lib/pgsql/*/data/postgresql.conf',
        '/var/lib/pgsql/*/data/postgresql.auto.conf',
    ],
    'sql_cluster': [
        'version.sql',
        'settings.sql',
        'databases.sql',
        'roles.sql',
        'tablespaces.sql',
        'dbsizes.sql',
        'stat_database.sql',
        'shared_buffers.sql',
        'replication.sql',
    ],
    'sql_database': [
        'extensions.sql',
        'schemas.sql',
        'tablesizes.sql',
        'toast.sql',
    ],
}
