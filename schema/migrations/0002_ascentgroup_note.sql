-- Derived from Django sqlmigrate club 0002; schema and type explicitly qualified.
-- Manual STAGE phase: run only after verifying the known baseline schema.
BEGIN;
SET LOCAL lock_timeout = '5s';
ALTER TABLE public.club_ascentgroup ADD COLUMN note pg_catalog.text NULL;
COMMIT;
