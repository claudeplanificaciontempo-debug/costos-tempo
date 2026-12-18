-- Permiso "Contador de costos" · aplicado el 18-dic-2026
--
-- Qué hace en la nube: deja crear y modificar productos, fichas, materiales,
-- el historial de versiones, los maestros (marca, temporada, colección,
-- categoría, pantone) y subir fotos. NO se crea ninguna política de DELETE:
-- el borrado queda cerrado en la base misma, no solo en la pantalla.
--
-- Qué NO hace: no distingue de quién es cada ficha. Ese candado vive en la
-- app (el correo de quien la creó queda guardado en la ficha), porque la app
-- vuelve a mandar todas las filas en cada guardado y una regla por autor le
-- tumbaría el guardado entero.

alter table public.perfiles drop constraint perfiles_rol_check;
alter table public.perfiles add constraint perfiles_rol_check
  check (rol = any (array['admin','planificacion','precosteo','prearmado','precios','contador','consulta']));

do $$
declare t text;
begin
  foreach t in array array['cst_productos','cst_fichas','cst_materiales','cst_versiones',
                           'cst_marcas','cst_temporadas','cst_colecciones','cst_categorias','cst_pantones']
  loop
    execute format('create policy %I on public.%I for insert to authenticated with check (rol_actual() = %L)',
                   t||'_contador_alta', t, 'contador');
    execute format('create policy %I on public.%I for update to authenticated using (rol_actual() = %L) with check (rol_actual() = %L)',
                   t||'_contador_cambio', t, 'contador', 'contador');
  end loop;
end $$;

create policy cst_fotos_contador_subir on storage.objects
  for insert to authenticated
  with check (bucket_id = 'cst-fotos' and rol_actual() = 'contador');
create policy cst_fotos_contador_reemplazar on storage.objects
  for update to authenticated
  using (bucket_id = 'cst-fotos' and rol_actual() = 'contador')
  with check (bucket_id = 'cst-fotos' and rol_actual() = 'contador');
