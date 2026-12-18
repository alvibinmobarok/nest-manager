-- NestManager Supabase setup: feature 9, Tenant Profiles & Documents (Alvi Bin Mobarok).

-- Tenant documents (feature 9): PRIVATE bucket. Tenants upload into their own folder only.
-- Nobody reads it directly: FastAPI checks permissions and hands out short-lived signed URLs.
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('tenant-documents', 'tenant-documents', false, 5242880, array['image/jpeg', 'image/png', 'image/webp', 'application/pdf'])
on conflict (id) do update
  set public = excluded.public, file_size_limit = excluded.file_size_limit, allowed_mime_types = excluded.allowed_mime_types;

drop policy if exists "tenant documents: upload to own folder" on storage.objects;
create policy "tenant documents: upload to own folder"
on storage.objects for insert to authenticated
with check (
  bucket_id = 'tenant-documents'
  and (storage.foldername(name))[1] = (select auth.uid())::text
  and private.app_role() = 'tenant'
);
