SELECT name, setting, unit, source, context, boot_val, reset_val
FROM pg_settings
ORDER BY name;
