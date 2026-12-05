-- Keep document headers and line items in one PostgreSQL transaction.
-- Admin writes call these SECURITY INVOKER functions with service_role.

create or replace function public.create_document_with_items(
    p_document jsonb,
    p_items jsonb
)
returns jsonb
language plpgsql
security invoker
set search_path = public, pg_temp
as $$
declare
    v_document public.documents%rowtype;
    v_item jsonb;
    v_saved_items jsonb := '[]'::jsonb;
    v_saved_item jsonb;
    v_total numeric(12,2);
    v_index integer := 0;
begin
    if jsonb_typeof(p_document) <> 'object' or jsonb_typeof(p_items) <> 'array' then
        raise exception 'Document and line items must be JSON object and array';
    end if;

    select coalesce(sum(
        coalesce(nullif(item->>'quantity', '')::numeric, 1) *
        coalesce(nullif(item->>'unit_price', '')::numeric, 0)
    ), 0)::numeric(12,2)
      into v_total
      from jsonb_array_elements(p_items) as item;

    v_document := jsonb_populate_record(null::public.documents, p_document);
    v_document.total_amount := v_total;
    v_document.updated_at := now();
    insert into public.documents select (v_document).*
    returning * into v_document;

    for v_item in select value from jsonb_array_elements(p_items)
    loop
        v_index := v_index + 1;
        insert into public.document_items (
            document_id, description, quantity, unit_price, sort_order,
            category_group, specification, unit_label
        ) values (
            v_document.id,
            coalesce(nullif(v_item->>'description', ''), 'Item'),
            coalesce(nullif(v_item->>'quantity', '')::numeric, 1),
            coalesce(nullif(v_item->>'unit_price', '')::numeric, 0),
            v_index,
            coalesce(v_item->>'category_group', ''),
            coalesce(v_item->>'specification', ''),
            coalesce(v_item->>'unit_label', '')
        ) returning to_jsonb(document_items) into v_saved_item;
        v_saved_items := v_saved_items || jsonb_build_array(v_saved_item);
    end loop;

    return jsonb_build_object('document', to_jsonb(v_document), 'document_items', v_saved_items);
end;
$$;

create or replace function public.update_document_with_items(
    p_document_id uuid,
    p_document jsonb,
    p_items jsonb
)
returns jsonb
language plpgsql
security invoker
set search_path = public, pg_temp
as $$
declare
    v_existing public.documents%rowtype;
    v_document public.documents%rowtype;
    v_item jsonb;
    v_saved_items jsonb := '[]'::jsonb;
    v_saved_item jsonb;
    v_total numeric(12,2);
    v_index integer := 0;
begin
    if jsonb_typeof(p_document) <> 'object' or jsonb_typeof(p_items) <> 'array' then
        raise exception 'Document and line items must be JSON object and array';
    end if;

    select * into v_existing
      from public.documents
     where id = p_document_id
     for update;
    if not found then
        return null;
    end if;

    select coalesce(sum(
        coalesce(nullif(item->>'quantity', '')::numeric, 1) *
        coalesce(nullif(item->>'unit_price', '')::numeric, 0)
    ), 0)::numeric(12,2)
      into v_total
      from jsonb_array_elements(p_items) as item;

    v_document := jsonb_populate_record(v_existing, p_document);
    v_document.total_amount := v_total;
    v_document.updated_at := now();

    update public.documents set
        kind = v_document.kind,
        document_number = v_document.document_number,
        inquiry_id = v_document.inquiry_id,
        customer_name = v_document.customer_name,
        customer_phone = v_document.customer_phone,
        customer_email = v_document.customer_email,
        title = v_document.title,
        subtitle = v_document.subtitle,
        notes = v_document.notes,
        terms = v_document.terms,
        status = v_document.status,
        valid_until = v_document.valid_until,
        total_amount = v_document.total_amount,
        amount_paid = v_document.amount_paid,
        balance_due = v_document.balance_due,
        currency = v_document.currency,
        payment_method = v_document.payment_method,
        payment_reference = v_document.payment_reference,
        payment_date = v_document.payment_date,
        related_invoice_id = v_document.related_invoice_id,
        payment_claimed = v_document.payment_claimed,
        access_token = v_document.access_token,
        access_token_expires_at = v_document.access_token_expires_at,
        access_token_revoked_at = v_document.access_token_revoked_at,
        view_count = v_document.view_count,
        viewed_at = v_document.viewed_at,
        client_decision = v_document.client_decision,
        client_decision_at = v_document.client_decision_at,
        client_notes = v_document.client_notes,
        comments = v_document.comments,
        updated_at = v_document.updated_at
     where id = p_document_id
     returning * into v_document;

    delete from public.document_items where document_id = p_document_id;
    for v_item in select value from jsonb_array_elements(p_items)
    loop
        v_index := v_index + 1;
        insert into public.document_items (
            document_id, description, quantity, unit_price, sort_order,
            category_group, specification, unit_label
        ) values (
            p_document_id,
            coalesce(nullif(v_item->>'description', ''), 'Item'),
            coalesce(nullif(v_item->>'quantity', '')::numeric, 1),
            coalesce(nullif(v_item->>'unit_price', '')::numeric, 0),
            v_index,
            coalesce(v_item->>'category_group', ''),
            coalesce(v_item->>'specification', ''),
            coalesce(v_item->>'unit_label', '')
        ) returning to_jsonb(document_items) into v_saved_item;
        v_saved_items := v_saved_items || jsonb_build_array(v_saved_item);
    end loop;

    return jsonb_build_object('document', to_jsonb(v_document), 'document_items', v_saved_items);
end;
$$;

revoke all on function public.create_document_with_items(jsonb, jsonb) from public, anon, authenticated;
revoke all on function public.update_document_with_items(uuid, jsonb, jsonb) from public, anon, authenticated;
grant execute on function public.create_document_with_items(jsonb, jsonb) to service_role;
grant execute on function public.update_document_with_items(uuid, jsonb, jsonb) to service_role;
