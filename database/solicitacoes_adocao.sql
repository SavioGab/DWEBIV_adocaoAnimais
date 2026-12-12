-- Rode no Supabase (SQL Editor) ANTES de subir o back-end. Pode rodar mais de uma vez.
begin;

-- Telefone do anúncio (nulo só nos anúncios antigos)
alter table public.animal add column if not exists telefone_contato text;
alter table public.animal drop constraint if exists animal_telefone_contato_formato;
alter table public.animal add constraint animal_telefone_contato_formato
    check (telefone_contato ~ '^[0-9]{10,11}$');

create table if not exists public.solicitacoes_adocao (
    id_solicitacao   bigint generated always as identity primary key,
    id_animal        integer not null references public.animal (id_animal) on delete cascade,
    id_interessado   bigint  not null references public.usuarios (id_usuario) on delete cascade,
    id_anunciante    bigint  not null references public.usuarios (id_usuario) on delete cascade,
    status           text not null default 'PENDENTE'
                     check (status in ('PENDENTE', 'ACEITA', 'RECUSADA')),
    data_solicitacao timestamptz not null default now(),
    unique (id_animal, id_interessado),
    check (id_interessado <> id_anunciante)
);
create index if not exists solicitacoes_interessado_idx on public.solicitacoes_adocao (id_interessado);
create index if not exists solicitacoes_anunciante_idx on public.solicitacoes_adocao (id_anunciante);

-- Só o servidor (service_role) acessa: sem RLS o telefone ficaria exposto
alter table public.animal enable row level security;
alter table public.solicitacoes_adocao enable row level security;
grant select, insert, update, delete on public.solicitacoes_adocao to service_role;

commit;
notify pgrst, 'reload schema';
