SELECT setting buffers, unit, setting::int/128 size_mb FROM pg_settings WHERE name = 'shared_buffers';
