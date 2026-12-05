-- Canonical catalog/content fields shared by the admin and public apps.
-- Safe to apply after 001_admin_schema.sql and 002_public_data_security.sql.

alter table public.products
    add column if not exists price_amount numeric(12, 2),
    add column if not exists currency text not null default 'NGN';

-- Backfill numeric amounts from legacy presentation strings such as
-- "NGN 24,500". Leave non-price labels untouched for manual owner review.
update public.products
set price_amount = replace(
        substring(price from '[0-9][0-9,]*(\.[0-9]+)?'),
        ',', ''
    )::numeric
where price_amount is null
  and price ~ '[0-9][0-9,]*(\.[0-9]+)?';

do $$ begin
    if not exists (
        select 1 from pg_constraint
        where conname = 'products_price_amount_nonnegative'
          and conrelid = 'public.products'::regclass
    ) then
        alter table public.products add constraint products_price_amount_nonnegative
            check (price_amount is null or price_amount >= 0);
    end if;
    if not exists (
        select 1 from pg_constraint
        where conname = 'products_currency_iso_code'
          and conrelid = 'public.products'::regclass
    ) then
        alter table public.products add constraint products_currency_iso_code
            check (currency ~ '^[A-Z]{3}$');
    end if;
end $$;

alter table public.services
    add column if not exists items jsonb not null default '[]'::jsonb,
    add column if not exists intake_config jsonb not null default '{}'::jsonb;

create index if not exists idx_products_price_amount
    on public.products(price_amount) where is_active is true;
create index if not exists idx_categories_active_sort
    on public.categories(sort_order, slug) where is_active is true;
create index if not exists idx_products_active_sort
    on public.products(is_featured desc, name) where is_active is true;
create index if not exists idx_services_active_sort
    on public.services(sort_order, slug) where is_active is true;

comment on column public.products.price is
    'Legacy display value retained during the client migration; new writes should set price_amount and currency.';
comment on column public.products.price_amount is
    'Numeric catalog price used for validation, comparison, and sorting.';
comment on column public.services.items is
    'Structured service inclusions shown on the storefront; each entry has name and desc fields.';
