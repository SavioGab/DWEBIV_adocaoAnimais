-- Rode UMA vez: ajusta os pedidos aceitos antes desta correção.
update public.animal a set disponibilidade = 'ADOTADO'
where exists (select 1 from public.solicitacoes_adocao s
              where s.id_animal = a.id_animal and s.status = 'ACEITA');

update public.solicitacoes_adocao p set status = 'RECUSADA'
where p.status = 'PENDENTE'
  and exists (select 1 from public.solicitacoes_adocao s
              where s.id_animal = p.id_animal and s.status = 'ACEITA');
