-- Make business-authored home, shop, and service copy owner-editable.
-- Admin writes remain server-side through the service role.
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
        'contact_form_eyebrow', 'contact_form_title', 'contact_form_copy',
        'storefront_copy'
    ));

insert into public.brand_config (key, value, updated_at)
values (
    'storefront_copy',
    '{
      "about_benefits_title": "What we can help with",
      "about_benefits_copy": "Explore the products and project support available from the store.",
      "hero_shop_button": "Shop the Collection",
      "hero_whatsapp_button": "Order on WhatsApp",
      "shop_eyebrow": "Shop Collections",
      "shop_intro_title": "Browse SJ Interiors collections for bedrooms, windows, and soft finishing touches.",
      "shop_intro_copy": "From curtains and window blinds to bedsheets, duvets, pillows, and accessories, every item is easy to enquire about on WhatsApp.",
      "shop_filter_eyebrow": "Curated Storefront",
      "shop_filter_copy": "Filter by category, search fabrics & bedding, and add items to your WhatsApp Quote Bag.",
      "shop_quote_badge": "Multi-Item Quote Bag",
      "shop_quote_title": "Build your order in 1-click.",
      "shop_quote_copy": "Add multiple items to your Quote Bag and dispatch the complete list directly to WhatsApp in a single structured message.",
      "home_values_eyebrow": "Brand values",
      "home_testimonials_eyebrow": "Client reviews",
      "home_testimonials_title": "Feedback shared with permission",
      "home_testimonials_copy": "Reviews are shown after the store owners approve them.",
      "home_portfolio_eyebrow": "Project portfolio",
      "home_portfolio_title": "Spaces styled by the team",
      "home_portfolio_copy": "Selected projects shared by the store owners.",
      "wholesale_eyebrow": "Wholesale & retail",
      "wholesale_title": "Need a room refresh or a larger project supply order?",
      "wholesale_copy": "Contact the store to discuss your order or project.",
      "wholesale_button": "Start on WhatsApp",
      "services_eyebrow": "Our Services",
      "services_intro_title": "Professional interior styling, supply, and consultancy.",
      "services_intro_copy": "From curtain design to complete room makeovers, SJ Interiors offers a full range of services for homes and businesses.",
      "service_steps_eyebrow": "How it works",
      "service_steps_title": "From inquiry to delivery in 4 simple steps",
      "service_steps_copy": "We make it easy to get the interior products and services you need.",
      "service_steps": [
        {"number":"01","title":"Browse & Choose","description":"Explore our services and select what fits your project."},
        {"number":"02","title":"Send an Inquiry","description":"Fill out the form or message us on WhatsApp with your requirements."},
        {"number":"03","title":"Get a Quote","description":"We will confirm pricing and availability with you."},
        {"number":"04","title":"Delivery & Styling","description":"We handle delivery and can assist with installation and styling."}
      ],
      "services_contact_eyebrow": "Get in touch",
      "services_contact_title": "Tell us about your project",
      "services_contact_copy": "Select the services you are interested in and we will reach out to discuss your needs."
    }'::jsonb,
    now()
)
on conflict (key) do nothing;

-- Keep the contact page useful when this migration is applied to a fresh
-- database. These fields already belong to the public allowlist above.
insert into public.brand_config (key, value, updated_at)
values
    ('contact_title', '"Get in touch with SJ Interiors"'::jsonb, now()),
    ('contact_copy', '"Ask about products, custom orders, or an interior project. Share what you need and the store team can guide you."'::jsonb, now()),
    ('contact_support_title', '"How we can help"'::jsonb, now()),
    ('contact_support_items', '["We can help with product questions, custom requests, and project inquiries."]'::jsonb, now()),
    ('contact_form_eyebrow', '"Send an inquiry"'::jsonb, now()),
    ('contact_form_title', '"Tell us about your inquiry"'::jsonb, now()),
    ('contact_form_copy', '"Include the products or services you are interested in and the best way for the team to reach you."'::jsonb, now())
on conflict (key) do nothing;
