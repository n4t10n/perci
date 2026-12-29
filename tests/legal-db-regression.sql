-- ONLY on disposable CI database with synthetic identities.
\set ON_ERROR_STOP on
insert into auth.users(id,email,raw_user_meta_data) values
('11111111-1111-4111-8111-111111111111','adult-a@example.invalid','{"perci_legal_version":"1.20.0-qa-draft","perci_legal_accepted":true,"perci_adult_confirmed":true}'),
('22222222-2222-4222-8222-222222222222','adult-b@example.invalid','{}'),
('33333333-3333-4333-8333-333333333333','unaccepted@example.invalid','{}');
do $$ begin
 if has_table_privilege('authenticated','public.perci_legal_reports','select') or
    has_table_privilege('authenticated','public.perci_legal_acceptances','select') or
    has_table_privilege('authenticated','public.perci_legal_deletion_requests','select') or
    has_table_privilege('authenticated','public.perci_legal_blocks','select') or
    has_function_privilege('anon','public.perci_legal_action(text,jsonb)','execute') then
    raise exception 'Private tables or anonymous RPC exposed';
 end if;
end $$;

set role authenticated;
select set_config('request.jwt.claim.sub','11111111-1111-4111-8111-111111111111',false);
do $$ declare a jsonb; b jsonb; begin
 if (public.perci_legal_action('status','{}')->>'accepted')::boolean is not true then raise exception 'Missing signup receipt'; end if;
 a:=public.perci_legal_action('requestDeletion','{"confirmation":"ELIMINAR"}');
 b:=public.perci_legal_action('requestDeletion','{"confirmation":"ELIMINAR"}');
 if a->>'id' is distinct from b->>'id' then raise exception 'Deletion request not idempotent'; end if;
 if public.perci_legal_can_publish() then raise exception 'Pending deletion still permits publishing'; end if;
 if (public.perci_legal_action('cancelDeletion','{}')->>'cancelled')::boolean is not true then raise exception 'Cancellation failed'; end if;
end $$;
select public.perci_social_setup('Adult A')->>'code' as code_a \gset

select set_config('request.jwt.claim.sub','22222222-2222-4222-8222-222222222222',false);
do $$ declare rejected boolean:=false; begin
 if (public.perci_legal_action('status','{}')->>'accepted')::boolean then raise exception 'Cross-account receipt leak'; end if;
 begin
   perform public.perci_social_setup('Adult B');
 exception when insufficient_privilege then rejected:=true;
 end;
 if not rejected then raise exception 'Unaccepted user could publish'; end if;
 rejected:=false;
 begin
  perform public.perci_legal_action('accept','{"version":"1.20.0-qa-draft","accepted":true,"adultConfirmed":true,"ageBand":"13-15"}');
 exception when raise_exception then rejected:=true;
 end;
 if not rejected then raise exception 'Minor could accept adult conditions'; end if;
end $$;
select public.perci_legal_action('accept','{"version":"1.20.0-qa-draft","accepted":true,"adultConfirmed":true,"ageBand":"18+"}');
select public.perci_social_setup('Adult B')->>'code' as code_b \gset
select public.perci_social_invite(:'code_a');
select public.perci_share_create('r1','{"name":"Sample","exercises":[{"name":"Press","sets":3,"reps":10}]}') as routine_code \gset

select set_config('request.jwt.claim.sub','11111111-1111-4111-8111-111111111111',false);
select public.perci_social_overview()->'received'->0->>'requestId' as friendship \gset
select public.perci_social_accept(:'friendship'::uuid);
select public.perci_legal_action('report',jsonb_build_object('friendship',:'friendship','reason','spam'));
select public.perci_legal_action('report',jsonb_build_object('code',:'routine_code','reason','inappropriate'));
select public.perci_legal_action('block',jsonb_build_object('friendship',:'friendship'));
select set_config('perci.fixture.routine_code', :'routine_code', false);
select set_config('perci.fixture.code_b', :'code_b', false);
do $$ begin
 if jsonb_array_length(public.perci_social_overview()->'friends')<>0 then raise exception 'Friendship persisted after block'; end if;
 if jsonb_array_length(public.perci_legal_action('status','{}')->'blocked')<>1 then raise exception 'Block not stored'; end if;
 if public.perci_share_get(current_setting('perci.fixture.routine_code')) is not null then raise exception 'Blocked owner routine leaked'; end if;
 if (public.perci_social_find('code',current_setting('perci.fixture.code_b'))->>'found')::boolean then raise exception 'Blocked profile leaked'; end if;
end $$;

select set_config('request.jwt.claim.sub','22222222-2222-4222-8222-222222222222',false);
select set_config('perci.fixture.code_a', :'code_a', false);
do $$ declare rejected boolean:=false; begin
 begin
   perform public.perci_social_invite(current_setting('perci.fixture.code_a'));
 exception when insufficient_privilege then rejected:=true;
 end;
 if not rejected then raise exception 'Blocked user could reinvite'; end if;
 if jsonb_array_length(public.perci_legal_action('status','{}')->'blocked')<>0 then raise exception 'Another user block leaked'; end if;
end $$;

reset role;
do $$ begin
 if (select count(*) from public.perci_legal_reports)<>2 then raise exception 'Missing moderation reports'; end if;
end $$;
-- Administrative deletion fixture uses disposable auth stub; real Storage/Auth must be tested separately.
delete from auth.users where id='11111111-1111-4111-8111-111111111111';
do $$ begin
 if exists(select 1 from public.perci_legal_acceptances where user_id='11111111-1111-4111-8111-111111111111') or
    exists(select 1 from public.perci_legal_blocks where blocker_id='11111111-1111-4111-8111-111111111111') or
    exists(select 1 from public.perci_legal_reports where reporter_id='11111111-1111-4111-8111-111111111111') or
    not exists(select 1 from auth.users where id='22222222-2222-4222-8222-222222222222') then
   raise exception 'Fixture cascade or other account isolation failed';
 end if;
end $$;
