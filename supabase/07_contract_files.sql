-- NestManager Supabase setup: feature 7, Tenancy Contracts (Alvi Bin Mobarok).

-- Contract PDFs (feature 7): PRIVATE bucket written only by FastAPI (secret key). No policies.
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('contracts', 'contracts', false, 10485760, array['application/pdf'])
on conflict (id) do update set public = excluded.public;
