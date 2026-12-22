"""
config.py - PostgreSQL commands and SQL scripts for dbcollect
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
        'pg_file_settings.sql',
        'pg_hba_file_rules.sql',
    ],
    'sql_database': [
        'extensions.sql',
        'schemas.sql',
        'tablesizes.sql',
        'toast.sql',
    ],
    'files': [
        'pg_hba.conf',
        'pg_ident.conf',
        'postgresql.conf',
        'postgresql.auto.conf',
    ],
}
