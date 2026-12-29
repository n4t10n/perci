-- Percí v1.20.0: QA ONLY. Supabase project vafurtauwarukdcopjnh.
-- Do NOT run in DEV or production. Verify isolation and prior migrations first.
-- No service key; no automatic account deletion; fulfilment by authorised QA operator.
begin;

create table if not exists public.perci_legal_acceptances (
  user_id uuid not null references auth.users(id) on delete cascade,
  policy_version text not null,
  adult_confirmed boolean not null check(adult_confirmed),
  accepted_at timestamptz not null default now(),
  primary key(user_id, policy_version)
);
create table if not exists public.perci_legal_deletion_requests (
  user_id uuid primary key references auth.users(id) on delete cascade,
  request_id uuid not null unique default gen_random_uuid(),
  requested_at timestamptz not null default now(),
  status text not null default 'pending' check(status in ('pending','processing'))
);
create table if not exists public.perci_legal_blocks (
  blocker_id uuid not null references auth.users(id) on delete cascade,
  blocked_id uuid not null references auth.users(id) on delete cascade,
  created_at timestamptz not null default now(),
  primary key(blocker_id,blocked_id), check(blocker_id<>blocked_id)
);
create table if not exists public.perci_legal_reports (
  id uuid primary key default gen_random_uuid(),
  reporter_id uuid not null references auth.users(id) on delete cascade,
  reported_id uuid not null references auth.users(id) on delete cascade,
  source_kind text not null check(source_kind in ('friendship','routine')),
  source_reference text not null,
  reason text not null check(reason in ('harassment','inappropriate','spam','impersonation','copyright','other')),
  status text not null default 'pending' check(status in ('pending','reviewing','resolved','dismissed')),
  created_at timestamptz not null default now(),
  reviewed_at timestamptz,
  check(reporter_id<>reported_id)
);
create index if not exists perci_legal_reports_queue on public.perci_legal_reports(status,created_at);
create index if not exists perci_legal_reports_reporter on public.perci_legal_reports(reporter_id,created_at);
alter table public.perci_legal_acceptances enable row level security;
alter table public.perci_legal_deletion_requests enable row level security;
alter table public.perci_legal_blocks enable row level security;
alter table public.perci_legal_reports enable row level security;
revoke all on public.perci_legal_acceptances,public.perci_legal_deletion_requests,
 public.perci_legal_blocks,public.perci_legal_reports from public,anon,authenticated;

-- Receipt of voluntary affirmative registration acceptance; existing users must accept explicitly.
create or replace function public.perci_legal_signup_receipt()
returns trigger language plpgsql security definer set search_path='' as $$
begin
 if new.raw_user_meta_data->>'perci_legal_version'='1.20.0-qa-draft'
    and new.raw_user_meta_data->'perci_legal_accepted'='true'::jsonb
    and new.raw_user_meta_data->'perci_adult_confirmed'='true'::jsonb then
   insert into public.perci_legal_acceptances(user_id,policy_version,adult_confirmed)
   values(new.id,'1.20.0-qa-draft',true) on conflict do nothing;
 end if;
 return new;
end $$;
revoke all on function public.perci_legal_signup_receipt() from public,anon,authenticated;
drop trigger if exists perci_legal_signup_receipt on auth.users;
create trigger perci_legal_signup_receipt after insert on auth.users
 for each row execute function public.perci_legal_signup_receipt();

create or replace function public.perci_legal_can_publish()
returns boolean language sql stable security definer set search_path='' as $$
 select auth.uid() is not null
   and exists(select 1 from public.perci_legal_acceptances a where a.user_id=auth.uid()
      and a.policy_version='1.20.0-qa-draft' and a.adult_confirmed)
   and not exists(select 1 from public.perci_legal_deletion_requests d where d.user_id=auth.uid());
$$;
revoke all on function public.perci_legal_can_publish() from public,anon,authenticated;
grant execute on function public.perci_legal_can_publish() to authenticated;

create or replace function public.perci_legal_pair_blocked(a uuid,b uuid)
returns boolean language sql stable security definer set search_path='' as $$
 select exists(select 1 from public.perci_legal_blocks
    where (blocker_id=a and blocked_id=b) or (blocker_id=b and blocked_id=a));
$$;
revoke all on function public.perci_legal_pair_blocked(uuid,uuid) from public,anon,authenticated;

create or replace function public.perci_legal_pair_lock(a uuid,b uuid)
returns void language sql security definer set search_path='' as $$
 select pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(least(a,b)::text || ':' || greatest(a,b)::text,0));
$$;
revoke all on function public.perci_legal_pair_lock(uuid,uuid) from public,anon,authenticated;

create or replace function public.perci_legal_action(p_action text,p_data jsonb default '{}'::jsonb)
returns jsonb language plpgsql security definer set search_path='' as $$
declare me uuid:=auth.uid(); other_user uuid; source_kind text; source_ref text;
  deletion jsonb; blocked jsonb; rid uuid; why text; f_id uuid;
begin
 if me is null then raise exception 'Iniciá sesión.' using errcode='42501'; end if;
 if jsonb_typeof(p_data) is distinct from 'object' then raise exception 'Solicitud inválida.'; end if;
 if p_action='status' then
   select jsonb_build_object('id',d.request_id,'requestedAt',d.requested_at,'status',d.status)
     into deletion from public.perci_legal_deletion_requests d where d.user_id=me;
   select coalesce(jsonb_agg(jsonb_build_object('id',b.blocked_id,'name',coalesce(p.display_name,'Usuario de Percí')) order by b.created_at desc),'[]'::jsonb)
     into blocked from public.perci_legal_blocks b left join public.perci_social_profiles p on p.user_id=b.blocked_id
     where b.blocker_id=me;
   return jsonb_build_object('version','1.20.0-qa-draft','accepted',exists(
     select 1 from public.perci_legal_acceptances a where a.user_id=me and a.policy_version='1.20.0-qa-draft' and a.adult_confirmed),
     'deletion',deletion,'blocked',blocked);
 elsif p_action='accept' then
   if p_data->>'version' is distinct from '1.20.0-qa-draft'
     or p_data->'accepted' is distinct from 'true'::jsonb or p_data->'adultConfirmed' is distinct from 'true'::jsonb or p_data->>'ageBand' is distinct from '18+' then
     raise exception 'Confirmación inválida.';
   end if;
   insert into public.perci_legal_acceptances(user_id,policy_version,adult_confirmed)
     values(me,'1.20.0-qa-draft',true) on conflict do nothing;
   return jsonb_build_object('accepted',true);
 elsif p_action='requestDeletion' then
   if p_data->>'confirmation' is distinct from 'ELIMINAR' then raise exception 'Confirmación inválida.'; end if;
   insert into public.perci_legal_deletion_requests(user_id) values(me) on conflict do nothing;
   select request_id into rid from public.perci_legal_deletion_requests where user_id=me;
   return jsonb_build_object('requested',true,'id',rid);
 elsif p_action='cancelDeletion' then
   delete from public.perci_legal_deletion_requests where user_id=me and status='pending';
   return jsonb_build_object('cancelled',found);
 elsif p_action='unblock' then
   if coalesce(p_data->>'target','') !~ '^[0-9a-fA-F-]{36}$' then raise exception 'Identificador inválido.'; end if;
   delete from public.perci_legal_blocks where blocker_id=me and blocked_id=(p_data->>'target')::uuid;
   return jsonb_build_object('unblocked',true);
 elsif p_action in ('report','block') then
   if p_data ? 'friendship' and not (p_data ? 'code') then
     source_kind:='friendship'; source_ref:=p_data->>'friendship';
     if coalesce(source_ref,'') !~ '^[0-9a-fA-F-]{36}$' then raise exception 'Amistad inválida.'; end if;
     f_id:=source_ref::uuid;
     select case when f.requester_id=me then f.recipient_id else f.requester_id end into other_user
       from public.perci_friendships f where f.id=f_id and (f.requester_id=me or f.recipient_id=me);
   elsif p_data ? 'code' and not (p_data ? 'friendship') then
     source_kind:='routine'; source_ref:=p_data->>'code';
     if coalesce(source_ref,'') !~ '^PERC-[A-Za-z0-9_-]{16}$' then raise exception 'Código inválido.'; end if;
     select s.owner_id into other_user from public.perci_routine_shares s
       where s.code=source_ref and s.revoked_at is null and s.expires_at>now();
   else raise exception 'Indicá un contenido disponible.';
   end if;
   if other_user is null or other_user=me then raise exception 'Contenido no disponible.'; end if;
   if p_action='block' then
     perform public.perci_legal_pair_lock(me,other_user);
     insert into public.perci_legal_blocks(blocker_id,blocked_id) values(me,other_user) on conflict do nothing;
     delete from public.perci_friendships where (requester_id=me and recipient_id=other_user)
       or (requester_id=other_user and recipient_id=me);
     return jsonb_build_object('blocked',true);
   else
     why:=p_data->>'reason';
     if why is null or why not in ('harassment','inappropriate','spam','impersonation','copyright','other') then
       raise exception 'Motivo inválido.';
     end if;
     perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(me::text || ':report',0));
     select r.id into rid from public.perci_legal_reports r where r.reporter_id=me
       and r.reported_id=other_user and r.source_reference=source_ref and r.reason=why
       and r.created_at>now()-interval '1 day' limit 1;
     if rid is not null then return jsonb_build_object('reported',true,'id',rid); end if;
     if (select count(*) from public.perci_legal_reports where reporter_id=me and created_at>now()-interval '1 day')>=10
       then raise exception 'Alcanzaste el límite diario de denuncias.'; end if;
     insert into public.perci_legal_reports(reporter_id,reported_id,source_kind,source_reference,reason)
       values(me,other_user,source_kind,source_ref,why) returning id into rid;
     return jsonb_build_object('reported',true,'id',rid);
   end if;
 else raise exception 'Acción inválida.';
 end if;
end $$;
revoke all on function public.perci_legal_action(text,jsonb) from public,anon,authenticated;
grant execute on function public.perci_legal_action(text,jsonb) to authenticated;

-- DB-level gates (not only UI): shared content must follow latest accepted QA rules.
create or replace function public.perci_legal_content_guard()
returns trigger language plpgsql security definer set search_path='' as $$
begin
 if tg_table_name='perci_social_profiles' and tg_op='UPDATE' then
   -- Privacy opt-out remains available even without acceptance.
   if new.email_discoverable=false and old.email_discoverable=true
     and new.display_name is not distinct from old.display_name
     and new.username is not distinct from old.username and new.bio is not distinct from old.bio then
     return new;
   end if;
 end if;
 if auth.uid() is not null and not public.perci_legal_can_publish() then
   raise exception 'Aceptá las condiciones en Privacidad y condiciones antes de publicar.' using errcode='42501';
 end if;
 return new;
end $$;
revoke all on function public.perci_legal_content_guard() from public,anon,authenticated;
drop trigger if exists perci_legal_content_guard on public.perci_social_profiles;
create trigger perci_legal_content_guard before insert or update on public.perci_social_profiles
 for each row execute function public.perci_legal_content_guard();
drop trigger if exists perci_legal_content_guard on public.perci_social_routines;
create trigger perci_legal_content_guard before insert or update on public.perci_social_routines
 for each row execute function public.perci_legal_content_guard();
drop trigger if exists perci_legal_share_insert_guard on public.perci_routine_shares;
create trigger perci_legal_share_insert_guard before insert on public.perci_routine_shares
 for each row execute function public.perci_legal_content_guard();
drop trigger if exists perci_legal_share_update_guard on public.perci_routine_shares;
create trigger perci_legal_share_update_guard before update of payload on public.perci_routine_shares
 for each row execute function public.perci_legal_content_guard();

create or replace function public.perci_legal_friendship_guard()
returns trigger language plpgsql security definer set search_path='' as $$
begin
 perform public.perci_legal_pair_lock(new.requester_id,new.recipient_id);
 if public.perci_legal_pair_blocked(new.requester_id,new.recipient_id) then
   raise exception 'Usuario no disponible.' using errcode='42501';
 end if;
 if auth.uid() is not null and not public.perci_legal_can_publish() then
   raise exception 'Aceptá las condiciones en Privacidad y condiciones.' using errcode='42501';
 end if;
 return new;
end $$;
revoke all on function public.perci_legal_friendship_guard() from public,anon,authenticated;
drop trigger if exists perci_legal_friendship_guard on public.perci_friendships;
create trigger perci_legal_friendship_guard before insert or update on public.perci_friendships
 for each row execute function public.perci_legal_friendship_guard();

-- Block hides both directions of lookup. Direct invite is also prevented by the trigger.
create or replace function public.perci_social_match(p_mode text,p_query text)
returns uuid language plpgsql security definer set search_path='' as $$
declare result_id uuid; value text:=pg_catalog.lower(pg_catalog.btrim(p_query));
begin
 if auth.uid() is null or p_mode not in ('code','username','email') or value is null or char_length(value)>254 then return null; end if;
 if p_mode='code' and value !~ '^[a-f0-9]{16}$' then return null; end if;
 if p_mode='username' and value !~ '^[a-z0-9_]{3,24}$' then return null; end if;
 if p_mode='email' and value !~ '^[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+$' then return null; end if;
 select p.user_id into result_id from public.perci_social_profiles p left join auth.users u on u.id=p.user_id
  where not public.perci_legal_pair_blocked(auth.uid(),p.user_id) and
   ((p_mode='code' and pg_catalog.lower(p.invite_code)=value)
   or (p_mode='username' and pg_catalog.lower(p.username)=value)
   or (p_mode='email' and p.email_discoverable=true and pg_catalog.lower(u.email)=value))
  limit 1;
 return result_id;
end $$;
revoke all on function public.perci_social_match(text,text) from public,anon,authenticated;

create or replace function public.perci_share_get(p_code text)
returns jsonb language plpgsql security definer set search_path='' as $$
declare v_payload jsonb;
begin
 if auth.uid() is null then raise exception 'Iniciá sesión para importar.' using errcode='42501'; end if;
 if p_code is null or p_code !~ '^PERC-[A-Za-z0-9_-]{16}$' then return null; end if;
 select payload into v_payload from public.perci_routine_shares
   where code=p_code and revoked_at is null and expires_at>now()
   and not public.perci_legal_pair_blocked(auth.uid(),owner_id);
 return v_payload;
end $$;
revoke all on function public.perci_share_get(text) from public,anon;
grant execute on function public.perci_share_get(text) to authenticated;

-- Keep existing read/delete permissions, constrain only uploads to exact QA paths.
drop policy if exists "perci_avatar_create_own" on storage.objects;
create policy "perci_avatar_create_own" on storage.objects for insert to authenticated with check (
 bucket_id='perci-avatars-qa' and name in ((select auth.uid())::text||'/avatar.webp',(select auth.uid())::text||'/avatar.jpg')
 and (select public.perci_legal_can_publish())
);
drop policy if exists "perci_avatar_replace_own" on storage.objects;
create policy "perci_avatar_replace_own" on storage.objects for update to authenticated using (
 bucket_id='perci-avatars-qa' and name in ((select auth.uid())::text||'/avatar.webp',(select auth.uid())::text||'/avatar.jpg')
 and (select public.perci_legal_can_publish())
) with check (
 bucket_id='perci-avatars-qa' and name in ((select auth.uid())::text||'/avatar.webp',(select auth.uid())::text||'/avatar.jpg')
 and (select public.perci_legal_can_publish())
);
notify pgrst,'reload schema';
commit;
