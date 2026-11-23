-- SQL equivalent of Django migration 0003; applied by Django on STAGE/PROD.
BEGIN;
SET LOCAL lock_timeout = '5s';
ALTER TABLE public.club_climber ADD COLUMN phone pg_catalog.varchar(30) NULL;
COMMIT;
