-- NestManager Supabase setup: feature 4, Property & Room Management (Sahid Hasan Mitul).

-- Room photos (feature 4): a PUBLIC bucket, so search results can show pictures without
-- signing in. Only managers and the owner may upload, and only into their own folder
-- "<their user id>/...". FastAPI then attaches the uploaded path to the room.
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('room-photos', 'room-photos', true, 5242880, array['image/jpeg', 'image/png', 'image/webp'])
on conflict (id) do update
  set public = excluded.public, file_size_limit = excluded.file_size_limit, allowed_mime_types = excluded.allowed_mime_types;

drop policy if exists "room photos: managers upload to own folder" on storage.objects;
create policy "room photos: managers upload to own folder"
on storage.objects for insert to authenticated
with check (
  bucket_id = 'room-photos'
  and (storage.foldername(name))[1] = (select auth.uid())::text
  and private.app_role() in ('owner', 'manager')
);

-- Live availability (feature 1): FastAPI broadcasts "changed" on the public topic
-- "availability" after every booking change. The message only says which room changed
-- (no personal data), so the channel needs no policy.
