-- Storefront imagery is public content. Only the admin service role uploads/deletes.
-- Public buckets allow retrieval by URL; Supabase manages storage.objects RLS.
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values (
    'admin-media',
    'admin-media',
    true,
    8388608,
    array['image/jpeg', 'image/png', 'image/gif', 'image/webp']::text[]
)
on conflict (id) do update
set public = excluded.public,
    file_size_limit = excluded.file_size_limit,
    allowed_mime_types = excluded.allowed_mime_types;
