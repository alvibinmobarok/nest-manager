-- NestManager Supabase setup: feature 18, Real-Time Notifications (Md Ashfaqul Awal).

-- FastAPI writes notification rows; each user's browser listens for its own INSERTs.
-- Realtime only delivers rows that the SELECT policy lets that user read.
grant select on public.notifications to authenticated;

drop policy if exists "notifications: users read their own" on public.notifications;
create policy "notifications: users read their own"
on public.notifications for select to authenticated
using (user_id = (select auth.uid()));

-- Add the table to the Realtime publication (once).
do $$
begin
  if not exists (select 1 from pg_publication_tables where pubname = 'supabase_realtime' and schemaname = 'public' and tablename = 'notifications') then
    alter publication supabase_realtime add table public.notifications;
  end if;
end $$;
