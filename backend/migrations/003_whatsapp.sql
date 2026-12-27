begin;
create table if not exists public.school_whatsapp_route (
    id integer primary key check (id = 1),
    enabled boolean not null default false,
    valid bigint not null default floor(extract(epoch from now()))
);
create table if not exists public.school_whatsapp_receipts (
    sid text primary key,
    received_at timestamptz not null default now()
);
alter table public.school_whatsapp_route enable row level security;
alter table public.school_whatsapp_receipts enable row level security;
revoke all on public.school_whatsapp_route, public.school_whatsapp_receipts from public, anon, authenticated;
grant select, update on public.school_whatsapp_route to service_role;
grant select, insert on public.school_whatsapp_receipts to service_role;
-- Enable only the school's existing locked destination. Preserve any later STOP.
insert into public.school_whatsapp_route (id, enabled) values (1,true) on conflict do nothing;
commit;
