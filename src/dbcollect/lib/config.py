"""
config.py - DBCollect configuration/settings
Copyright (c) 2025 - Bart Sjerps <bart@dirty-cache.com>
License: GPLv3+
"""

DBCOLLECT_LOG     = '/tmp/dbcollect.log'
ROOTQUEUE_TIMEOUT = 10  # must be lower than the workqueue timeout
WORKQUEUE_TIMEOUT = 120 # must exceed max OS command timeout (60s)

versioninfo = {
    'author': "Bart Sjerps <info@dirty-cache.com>",
    'copyright': "Copyright 2025, Bart Sjerps",
    'license': "GPLv3+, https://www.gnu.org/licenses/gpl-3.0.html",
    'version': "1.20.7"
}

