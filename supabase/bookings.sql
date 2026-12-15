-- Bookings table read by the triage agent (triage/bookings.py).
-- Run once in the Supabase dashboard: SQL Editor -> New query -> paste -> Run.
--
-- Row Level Security is ON with no policies, so the public (publishable/anon) key can read nothing.
-- The agent reads it server-side with a SECRET key (sb_secret_... or service_role), which bypasses RLS.
-- Never add a policy that lets anon read this table: it holds door codes and Wi-Fi passwords.

create table if not exists public.bookings (
    booking_id            text primary key check (booking_id ~ '^HM[A-Z0-9]{8}$'),
    check_in_date         date not null,
    check_in_time         time not null,
    check_out_date        date not null,
    check_out_time        time not null,
    refund_status         text,
    refund_amount         numeric(10, 2),
    refund_currency       text,
    wifi_network          text,
    wifi_password         text,
    checkin_code          text,            -- text, not a number: codes like 0614 keep their leading zero
    listing_city          text,
    listing_country       text,
    host_response_status  text check (host_response_status in ('responsive', 'slow', 'no_response')),
    updated_at            timestamptz not null default now()
);

alter table public.bookings enable row level security;
