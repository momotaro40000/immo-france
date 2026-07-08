-- Table des maisons France pour la carte.
-- A coller dans Supabase : SQL Editor > New query > Run.
-- (Le projet japonais utilise deja la table "listings" ; ici on cree "listings_fr".)

create table if not exists public.listings_fr (
  id            bigint generated always as identity primary key,
  url           text unique not null,
  source        text default 'leboncoin',
  titre         text,
  prix          numeric,
  surface_m2    numeric,
  terrain_m2    numeric,
  dpe           text,
  ville         text,
  cp            text,
  dept          text,
  lat           double precision,
  lng           double precision,
  mpr_eligible  boolean,      -- true / false / null (DPE inconnu)
  mpr_montant   numeric,      -- estimation MaPrimeRenov' en euros
  mpr_hypothese text,
  img_url       text,
  created_at    timestamptz default now()
);

-- Index pour les filtres de la carte
create index if not exists idx_listings_fr_prix    on public.listings_fr (prix);
create index if not exists idx_listings_fr_surface on public.listings_fr (surface_m2);
create index if not exists idx_listings_fr_geo     on public.listings_fr (lat, lng);

-- Lecture publique (la carte lit avec la cle publishable, comme le projet japonais).
alter table public.listings_fr enable row level security;

create policy "lecture publique listings_fr"
  on public.listings_fr for select
  using (true);

-- L'ecriture se fait via la cle publishable du scraper (meme schema que le projet
-- japonais). Si tu veux verrouiller l'ecriture, remplace la cle par une service key
-- cote scraper et retire la policy d'insert ci-dessous.
create policy "ecriture publique listings_fr"
  on public.listings_fr for insert
  with check (true);

create policy "maj publique listings_fr"
  on public.listings_fr for update
  using (true) with check (true);
