-- NestManager: Supabase setup, part 0 (shared foundation).
--
-- Run AFTER the FastAPI backend has started once against Supabase (it creates the tables).
-- Either paste the files 00 -> 40 into Supabase Dashboard > SQL Editor, or run
--   python -m app.supabase_setup      (from the backend folder, uses DATABASE_URL)
-- Every file is safe to run again (for example after a teammate adds new tables).

-- 1. Lock every table. Supabase exposes public tables through its REST API using the
--    publishable key that ships in the frontend. With RLS on and no policy, that key can
--    read and write nothing. FastAPI connects as the database owner, so RLS never blocks it.
do $$
declare t record;
begin
  for t in select tablename from pg_tables where schemaname = 'public' loop
    execute format('alter table public.%I enable row level security', t.tablename);
  end loop;
end $$;

-- 2. A private schema for helper functions (not exposed through the REST API).
create schema if not exists private;
grant usage on schema private to authenticated;

-- 3. The signed-in user's role, read from our own users table (never from user_metadata,
--    which users can edit themselves).
create or replace function private.app_role()
returns text
language sql
stable
security definer
set search_path = ''
as $$
  select u.role from public.users u where u.id = (select auth.uid()) and u.is_active
$$;
grant execute on function private.app_role() to authenticated;
