-- Allow the storefront to read owner-managed public presentation fields.
-- Admin writes continue to use the server-side service role.
drop policy if exists "Public read storefront brand content" on public.brand_config;

create policy "Public read storefront brand content"
    on public.brand_config for select to anon, authenticated
    using (key in (
        'business_name', 'business_subtitle', 'tagline', 'short_intro',
        'whatsapp_number', 'phone_numbers', 'address', 'location_short',
        'hero_slides', 'hero_badge', 'hero_title', 'hero_note', 'hero_stats',
        'hero_eyebrow', 'hero_chips', 'categories_eyebrow', 'categories_title',
        'categories_copy', 'socials', 'value_points', 'wholesale_benefits',
        'testimonials', 'transformations', 'lookbook_items', 'about_title',
        'about_copy', 'about_subtitle', 'about_support', 'about_image_url',
        'about_image_alt', 'contact_title', 'contact_copy', 'contact_image_url',
        'contact_image_alt', 'contact_support_title', 'contact_support_items',
        'contact_form_eyebrow', 'contact_form_title', 'contact_form_copy'
    ));
