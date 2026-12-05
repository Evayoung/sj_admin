-- Restrict the public API to storefront content only.
-- Apply this migration to the intended preview Supabase project before using
-- public document links or order lookup. Admin server requests use service_role.

create table if not exists public.client_feedback (
    id text primary key default ('fb-' || gen_random_uuid()::text),
    created_at timestamptz not null default now(),
    kind text not null check (kind in ('review', 'complaint')),
    customer_name text not null,
    customer_phone text not null default '',
    customer_email text not null default '',
    rating smallint not null default 0 check (rating between 0 and 5),
    project_category text not null default '',
    location_tag text not null default '',
    message text not null,
    order_ref text not null default '',
    complaint_type text not null default '',
    urgency text not null default 'normal' check (urgency in ('normal', 'urgent', 'priority')),
    status text not null default 'pending',
    is_published boolean not null default false,
    assigned_to text not null default '',
    resolution_notes text not null default '',
    resolved_at timestamptz
);

alter table public.client_feedback add column if not exists assigned_to text not null default '';
alter table public.client_feedback add column if not exists resolution_notes text not null default '';
alter table public.client_feedback add column if not exists resolved_at timestamptz;

create table if not exists public.audit_logs (
    id text primary key,
    actor_id text not null default 'system',
    actor_name text not null default 'System',
    actor_email text not null default '',
    action text not null,
    target_type text not null,
    target_id text not null default '',
    details text not null default '',
    ip_address text not null default '',
    created_at timestamptz not null default now()
);

create index if not exists idx_client_feedback_kind_status on public.client_feedback(kind, status, created_at desc);
create index if not exists idx_audit_logs_created_at on public.audit_logs(created_at desc);

alter table public.brand_config enable row level security;
alter table public.categories enable row level security;
alter table public.products enable row level security;
alter table public.services enable row level security;
alter table public.inquiries enable row level security;
alter table public.orders enable row level security;
alter table public.documents enable row level security;
alter table public.document_items enable row level security;
alter table public.admin_users enable row level security;

alter table public.admin_users add column if not exists email text;
alter table public.admin_users add column if not exists last_login_at timestamptz;
alter table public.admin_users add column if not exists reset_token_hash text;
alter table public.admin_users add column if not exists reset_token_expires_at timestamptz;
create unique index if not exists idx_admin_users_email_lower on public.admin_users(lower(email)) where email is not null;
create unique index if not exists idx_admin_users_reset_token_hash on public.admin_users(reset_token_hash) where reset_token_hash is not null;
alter table public.documents add column if not exists access_token_expires_at timestamptz;
alter table public.documents add column if not exists access_token_revoked_at timestamptz;
update public.documents
set access_token_expires_at = coalesce(access_token_expires_at, now() + interval '30 days')
where access_token_expires_at is null;
alter table public.client_feedback enable row level security;
alter table public.audit_logs enable row level security;

-- Remove policies created by the original master schema and likely legacy names.
drop policy if exists "Public read brand_config" on public.brand_config;
drop policy if exists "Public read categories" on public.categories;
drop policy if exists "Public read products" on public.products;
drop policy if exists "Public read services" on public.services;
drop policy if exists "Public read orders" on public.orders;
drop policy if exists "Public read documents" on public.documents;
drop policy if exists "Public read document_items" on public.document_items;
drop policy if exists "Public update documents" on public.documents;
drop policy if exists "Anonymous update documents" on public.documents;
drop policy if exists "Public insert inquiries" on public.inquiries;
drop policy if exists "Service full client_feedback" on public.client_feedback;
drop policy if exists "Service full audit_logs" on public.audit_logs;
drop policy if exists "Public read storefront brand content" on public.brand_config;
drop policy if exists "Public read active categories" on public.categories;
drop policy if exists "Public read active products" on public.products;
drop policy if exists "Public read active services" on public.services;

-- Remove any differently named legacy policies that grant public/anonymous
-- access. The following explicit policies are the complete intended public set.
do $$
declare p record;
begin
    for p in
        select schemaname, tablename, policyname
        from pg_policies
        where schemaname = 'public'
          and tablename in ('brand_config', 'categories', 'products', 'services',
                            'orders', 'documents', 'document_items', 'admin_users',
                            'inquiries', 'client_feedback', 'audit_logs')
          and (roles @> array['anon']::name[] or roles @> array['authenticated']::name[]
               or roles @> array['public']::name[])
    loop
        execute format('drop policy if exists %I on %I.%I', p.policyname, p.schemaname, p.tablename);
    end loop;
end $$;

-- Public brand content is limited to presentation data. Operational settings
-- such as smtp_* must be moved to the private admin settings table before
-- those keys are used; never add secrets to this allowlist.
create policy "Public read storefront brand content"
    on public.brand_config for select to anon, authenticated
    using (key in (
        'business_name', 'business_subtitle', 'tagline', 'short_intro',
        'whatsapp_number', 'phone_numbers', 'address', 'location_short',
        'hero_slides', 'socials', 'value_points', 'wholesale_benefits',
        'testimonials', 'transformations', 'lookbook_items', 'about_copy',
        'about_subtitle', 'about_support'
    ));

create policy "Public read active categories"
    on public.categories for select to anon, authenticated
    using (is_active is true);

create policy "Public read active products"
    on public.products for select to anon, authenticated
    using (is_active is true);

create policy "Public read active services"
    on public.services for select to anon, authenticated
    using (is_active is true);

create policy "Service full client_feedback"
    on public.client_feedback for all using (auth.role() = 'service_role')
    with check (auth.role() = 'service_role');

create policy "Service full audit_logs"
    on public.audit_logs for all using (auth.role() = 'service_role')
    with check (auth.role() = 'service_role');

-- Public inquiry writes are served through the storefront backend using its
-- server-side service role. Direct anonymous inserts are intentionally closed.
-- Orders, documents, document_items, and admin_users have no anon policies.

revoke all on public.orders, public.documents, public.document_items, public.admin_users,
    public.client_feedback, public.audit_logs
    from anon, authenticated;
revoke insert, update, delete on public.brand_config, public.categories,
    public.products, public.services, public.inquiries
    from anon, authenticated;

-- Revoke legacy fixed demo links if those records were inserted into Supabase.
update public.documents
set access_token = gen_random_uuid()::text,
    updated_at = now()
where access_token in (
    'token-qtn-meshell-2026',
    'token-pro-meshell-2026',
    'token-inv-meshell-2026'
);
