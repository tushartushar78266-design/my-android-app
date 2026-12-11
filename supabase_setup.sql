-- Supabase > SQL Editor এ পুরোটা পেস্ট করে Run দিন

create table if not exists public.donors (
  id          bigint generated always as identity primary key,
  name        text not null check (char_length(name) between 2 and 80),
  gender      text not null,
  blood_group text not null check (blood_group in ('A+','A-','B+','B-','AB+','AB-','O+','O-')),
  district    text not null,
  area        text,
  phone       text not null unique check (phone ~ '^01[3-9][0-9]{8}$'),
  created_at  timestamptz not null default now()
);

alter table public.donors enable row level security;

-- সবাই ডোনার খুঁজতে পারবে
create policy "public read" on public.donors for select using (true);
-- সবাই নতুন ডোনার যোগ করতে পারবে (এডিট/ডিলিট শুধু আপনি ড্যাশবোর্ড থেকে)
create policy "public insert" on public.donors for insert with check (true);

create index if not exists donors_search_idx on public.donors (blood_group, district, area);
