-- Supabase > SQL Editor: পুরোটা Run দিন (আগের টেবিল থাকলেও চলবে)
create table if not exists public.donors (
  id bigint generated always as identity primary key,
  name text not null check (char_length(name) between 2 and 80),
  gender text not null,
  blood_group text not null check (blood_group in ('A+','A-','B+','B-','AB+','AB-','O+','O-')),
  district text not null, area text,
  phone text not null unique check (phone ~ '^01[3-9][0-9]{8}$'),
  created_at timestamptz not null default now()
);
alter table public.donors
  add column if not exists is_available boolean not null default true,
  add column if not exists is_hidden boolean not null default false,
  add column if not exists is_verified boolean not null default false;

create table if not exists public.notices (
  id bigint generated always as identity primary key,
  title text not null, body text,
  is_active boolean not null default true,
  created_at timestamptz not null default now()
);
create table if not exists public.admins (user_id uuid primary key references auth.users(id) on delete cascade);
alter table public.admins enable row level security;

create or replace function public.is_admin() returns boolean
language sql security definer stable set search_path = public
as $$ select exists (select 1 from public.admins where user_id = auth.uid()) $$;

grant usage on schema public to anon, authenticated;
grant select, insert on table public.donors to anon, authenticated;
grant select on table public.notices to anon, authenticated;
grant usage, select on all sequences in schema public to anon, authenticated;

alter table public.donors enable row level security;
alter table public.notices enable row level security;
drop policy if exists "public read" on public.donors;
drop policy if exists "public insert" on public.donors;
drop policy if exists "donor read" on public.donors;
drop policy if exists "donor insert" on public.donors;
drop policy if exists "donor admin" on public.donors;
drop policy if exists "notice read" on public.notices;
drop policy if exists "notice admin" on public.notices;

create policy "donor read"   on public.donors for select to anon, authenticated using (not is_hidden);
create policy "donor insert" on public.donors for insert to anon, authenticated
  with check (not is_hidden and not is_verified and is_available);
create policy "donor admin"  on public.donors for all to authenticated using (public.is_admin()) with check (public.is_admin());
create policy "notice read"  on public.notices for select to anon, authenticated using (is_active);
create policy "notice admin" on public.notices for all to authenticated using (public.is_admin()) with check (public.is_admin());

create index if not exists donors_search_idx on public.donors (blood_group, district, area);

-- নিজেকে অ্যাডমিন বানান: আগে Authentication > Users এ ইমেইল+পাসওয়ার্ড দিয়ে ইউজার খুলুন, তারপর:
-- insert into public.admins select id from auth.users where email = 'আপনার@ইমেইল';

-- ===== রক্তের অনুরোধ =====
create table if not exists public.blood_requests (
  id bigint generated always as identity primary key,
  patient_name text not null check (char_length(patient_name) between 2 and 80),
  blood_group text not null check (blood_group in ('A+','A-','B+','B-','AB+','AB-','O+','O-')),
  units int not null default 1 check (units between 1 and 10),
  district text not null, hospital text not null check (char_length(hospital) <= 150),
  contact_phone text not null check (contact_phone ~ '^01[3-9][0-9]{8}$'),
  urgency text not null default 'জরুরি', note text check (char_length(note) <= 300),
  status text not null default 'active' check (status in ('active','fulfilled','closed')),
  created_at timestamptz not null default now()
);

grant select, insert on table public.blood_requests to anon, authenticated;
grant usage, select on all sequences in schema public to anon, authenticated;

alter table public.blood_requests enable row level security;
drop policy if exists "req read" on public.blood_requests;
drop policy if exists "req insert" on public.blood_requests;
drop policy if exists "req admin" on public.blood_requests;
create policy "req read" on public.blood_requests for select to anon, authenticated
  using (status = 'active' and created_at > now() - interval '14 days');
create policy "req insert" on public.blood_requests for insert to anon, authenticated with check (status = 'active');
create policy "req admin" on public.blood_requests for all to authenticated using (public.is_admin()) with check (public.is_admin());

notify pgrst, 'reload schema';