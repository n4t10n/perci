# Percí v1.20.0 — cumplimiento legal · QA exclusivamente

**Estado:** implementación de controles y borradores; NO autorizado para publicar en Google Play ni para fusionar en main. Base: c4c8899864fac9486e202fe47458051da345f9f4 (v1.19.2).

Titular indicado: Valentín Demarco, persona humana. Contacto: valentin@iwebtecnology.com. Alcance aprobado: Argentina, edad mínima 16 años, con protección reforzada y alta condicionada a autorización validada jurídicamente para 16–17; menores de 16 excluidos. El titular aprobó deshabilitar funciones sociales de menores en la primera QA. No incluir domicilio particular ni documentación identificatoria en GitHub. Validar un domicilio de notificación apropiado y la recepción del correo.
La política `1.20.0-qa-draft` es exclusivamente de prueba; NO reemplaza la aceptación de las condiciones definitivas de lanzamiento.

## Aislamiento: condición de parada
- `main` y el Vercel de producción no se modifican.
- Proyecto de datos QA: `vafurtauwarukdcopjnh`. El proyecto compartido DEV/producción `faoilcfpfijyzichwdmj` queda excluido. No copiar cuentas, registros ni avatares reales.
- La rama rechaza API en Production y en previews sin `PERCI_LEGAL_QA_ENABLED=YES_QA_ONLY` y `SUPABASE_URL=https://vafurtauwarukdcopjnh.supabase.co`. No exponer claves administrativas. Configurar variables **solo** en QA/Preview de la rama.
- Para registro QA, `PERCI_LEGAL_QA_CONFIRM_URL` debe ser una URL HTTPS del preview de QA con `/?auth=verified`, y estar autorizada en Supabase QA, nunca la URL de producción. Si no coincide, parar.
- Verificar y probar también configuración atómica QA existente (no usar variables DEV).
- Ejecutar migración `202612280001_perci_legal_v120_qa.sql` únicamente después de comprobar en el panel el ID exacto del proyecto QA, sus previas migraciones Social, Share, Storage y respaldo de QA. Revisión SQL por pares antes de ejecución. No ejecutar desde un proyecto compartido.
- Sin conexión explícita a Supabase QA, las pruebas de API y SQL estático no certifican políticas RLS efectivas. Las pruebas de usuarios deben utilizar identidades ficticias.

## Controles incorporados
- Pantalla de edad neutral (rango sin preselección): el formulario no solicita datos personales a menores antes del paso de autorización. En QA, solo los adultos ficticios pueden registrarse. API valida versión, aceptación y auto-declaración adulta; no constituye comprobación de edad.
- Política de privacidad, condiciones, normas de comunidad, licencias, contacto y acceso web público desde `public/legal.html`. Sin datos sensibles en parámetros de URL (la referencia de moderación se recibe en el fragmento, no en el servidor).
- Recibo de aceptación versionado en Supabase, tanto en el registro como para usuarios existentes.
- Solicitud de eliminación autenticada, idempotente, con ID y estado; acceso desde Mi cuenta y página web, y cancelación antes de que comience el procesamiento. NO se anuncia borrado definitivo hasta que se ejecute y audite.
- Denuncia y bloqueo de amistades, solicitudes y propietarios de rutinas compartidas por código. Cola privada y criterio de moderación; bloqueo bilateral de búsqueda, invitación y acceso a nuevas plantillas. Las copias ya importadas no se borran remotamente; eliminar amistad no deshace un bloqueo.
- Aceptación y bloqueo se verifican a nivel de base de datos para evitar eludir controles desde el cliente. No claves secret/service-role en la aplicación.

## Menores: aprobación obligatoria antes de habilitar
El Código Civil y Comercial argentino distingue personas menores de 18 años y adolescentes desde los 13, con ejercicio de derechos según edad, madurez y actos permitidos. No presume que toda persona de 13 años pueda consentir cualquier tratamiento de datos. Validar con asesoría argentina la edad mínima de producto de 16 años y la forma de autorización de representante legal y tratamiento de datos de aptitud física/notas según Ley 25.326 arts. 4–8 y derechos.
- Diseñar flujo comprensible por edad, con consentimiento/representación verificados según el marco aplicable; no recopilar documentación sensible hasta definir su necesidad, canal seguro y retención.
- En futura variante para menores: sin Social, foto de perfil, publicación/importación de rutinas por códigos, búsqueda por email ni intercambio de información libre hasta aprobación. Imponer restricciones en servidor/RLS y no solo ocultar UI. Mantener derechos, eliminación y canales de ayuda.
- No usar publicidad comportamental, comparaciones corporales ni recomendaciones médicas para menores. Revisar edad/categorías de Play y reglas aplicables a Families, contenido generado por usuarios y seguridad infantil.
- Definir procedimiento de incidentes, denuncia y escalamiento, atención del responsable y tiempos de respuesta.
- No habilitar cuentas reales de 16–17 ni publicar la declaración de edades hasta completar este punto. Los menores de 16 quedan excluidos según la decisión del titular.

## QA: casos que requieren datos ficticios
1. Registro: sin rango no solicita identidad; menores de 16 quedan excluidos; 16–17 quedan en espera de autorización y no solicitan identidad ni crean cuenta; 18+ sin aceptación no hace POST; 18+ aceptado guarda recibo exacto en QA. Alterar booleans/versiones desde API no debe permitir registro.
2. Dos usuarios de prueba A y B sin privilegios: no leen aceptación, solicitudes, reportes o bloqueos de otro usuario; comprobar REST/RPC directo y RLS. A y B aceptan QA; A denuncia B desde amistad y código; B no puede leer cola. Denuncias repetidas y límite diario.
3. A bloquea B: elimina vínculo y oculta búsquedas; B no puede reinvitar por código ni lookup; perfiles/fotos de amistad dejan de estar accesibles; B tampoco puede importar una plantilla de A. Desbloquear no restaura amistad. Probar solicitudes en vuelo.
4. Antes de aceptación de usuario previo: crean/actualizan contenido social, foto, rutina por código y perfil solo después de aceptar. Revocar u ocultar contenido sigue permitido. No enviar historial ni pesos registrados al compartir.
5. Eliminación de prueba: usuario A pide eliminación en app y web, ambas muestran mismo ID. Cancelar pendiente; volver a crear; operador marca processing y la cancelación no tiene efecto. Ejecutar procedimiento de eliminación de QA sobre A y verificar B intacto.
6. Política accesible desde login, Mi cuenta, Ajustes y navegador sin app. Probar lector de pantalla, Android/Chrome y Safari, navegación offline de documento, pérdida de red y errores de API. Nunca mostrar éxito falso.
7. Ejecutar suites Node y Python, más compilación y el job PostgreSQL desechable (simula auth/storage con identidades ficticias y verifica SQL realmente ejecutado; no sustituye Supabase QA ni archivos Storage reales). Confirmar estado QA con cuentas ficticias antes de cualquier PR de release.

## Operación real de solicitudes: checklist del operador QA
Verificar en proyecto QA que el correo de contacto puede recibir/reply. Documentar atención de acceso, rectificación, actualización, oposición (si aplica) y supresión, validación de identidad proporcional y registro de atención. La Ley 25.326 dispone 10 días corridos para acceso y 5 días hábiles para rectificar, actualizar o suprimir datos cuando corresponda; asesoría valida aplicación exacta y excepciones.
- Revisar diariamente la cola `perci_legal_deletion_requests` y atender dentro de plazos legales. El titular debe aprobar un protocolo y disponibilidad antes del lanzamiento.
- Validar identidad y solicitud; al iniciar, marcar fila de QA `processing` en transacción supervisada. Verificar ID y proyecto otra vez. No procesar solicitudes canceladas.
- Eliminar archivos del UUID en bucket privado `perci-avatars-qa` desde Storage (API/panel oficial, no borrar solo metadatos SQL). Verificar todas las extensiones y que no existan objetos propiedad del usuario. Invalidar sesiones si procede.
- Eliminar la identidad Supabase Auth a través del procedimiento administrativo oficial. Las relaciones con claves FK `ON DELETE CASCADE` deben eliminar perfiles, rutinas, sesiones, series, hábitos, borradores, amistades, rutinas compartidas, consentimientos, cola asociada, moderación y estado de sincronización. Verificar todas las tablas y el resultado real; no asumir cascadas para nuevas tablas sin revisar. Nunca probar con usuarios reales.
- Comprobar en nueva sesión que el usuario no tiene acceso y que no quedan objetos ni datos asociados; verificar que la cuenta B de control sigue íntegra. Revisar logs/backups, retención contractual, exportaciones y copias locales. Documentar resultado sin conservar datos innecesarios. Si no se confirmó, no marcar completado.
- Informar al solicitante resultado y excepciones legítimas de conservación; ofrecer instrucciones para borrar datos locales y archivos exportados. Copias creadas por destinatarios son independientes, no incluyen historial personal.
- Solicitudes fuera de app: la URL pública propuesta será el dominio final validado + `/legal.html#eliminar`. En caso de pérdida de acceso atender mediante el correo confirmado. No publicar hasta verificar el flujo sin instalar la aplicación.

## Moderación: operación
La cola `perci_legal_reports` solo la consulta personal autorizado por el titular en QA. Revisar a diario; verificar contenido reportado, aplicar medida proporcional (retirar rutina/publicación o foto, deshabilitar cuenta cuando corresponda), marcar reviewing/resolved/dismissed y fecha. Conservar únicamente lo necesario. No mostrar denunciante a denunciado. Para contenido ilegal relacionado con menores, establecer procedimiento de reporte a autoridades competentes legalmente validado. Bloquear no sustituye denunciar: se puede reportar y luego bloquear.

## Pendientes externos: no certificables por código
- Ley 25.326: identidad/domicilio del responsable, finalidad, base legal diferenciada y minimización (en especial datos que puedan revelar salud), derechos, tratamiento de menores, inscripción AAIP cuando corresponda, medidas de seguridad, registros, transferencias internacionales. Obtener revisión escrita de abogado especializado. El consentimiento genérico no subsana todas las restricciones sobre datos sensibles.
- Confirmar región primaria, backups, subencargados y acuerdos de Supabase/Vercel; comprobar fuentes remotas Google Fonts, Unsplash, SDK histórico inactivo, accesos técnicos, registro de eventos, permisos reales; no declarar datos compartidos/recogidos hasta comprobarlo.
- Confirmar titularidad de marca Percí en INPI (búsqueda por denominación, variantes y fonética; clases de software/servicios pertinentes y jurisdicción), derechos sobre logo/código y contribuciones; ausencia de LICENSE en repositorio público no equivale a licencia abierta.
- Recursos: inventario en `docs/real-exercise-sources-v1121.json` y `docs/media-inventory-v112.json`. 11 videos YMove y 6 Pexels. Créditos en Ajustes y página legal (YMove admite crédito en pantalla de licencias de una app); se conserva el modal de demostración sin enlaces externos. Archivar evidencia de licencia por URL/fecha, restricciones de personas/marcas y redistribución de archivos crudos en repositorio público; obtener confirmación o reemplazar los recursos si no hay permiso. Revisar imágenes externas (Unsplash), Google Fonts y posibles fuentes del catálogo. No afirmar licencia total sin evidencia.
- Preparar declaraciones Play Console: información de cuenta (nombre, correo, ID), actividad/fitness, fotos, contenidos de usuario y grafo de contactos/social, datos técnicos/diagnóstico si se confirman, finalidad/cifrado en tránsito/eliminación, Health apps (Activity and Fitness, no médico), público objetivo de edades aprobado, IARC, App access con cuenta de prueba, ads (verificar), UGC y estándares infantiles aplicables. Debe reflejar los flujos reales, no solo la documentación.
- Confirmar el tipo de cuenta de desarrollador (persona humana) con Play Console dada la clasificación de fitness. No pagar antes de revisar requisitos.
- Aprobar y publicar versiones legales definitivas, eliminar marca QA y noindex únicamente en un release coordinado y bajo aprobación explícita. Cualquier futuro módulo de nutrición, entrenadores, publicidad o pagos requiere una nueva valoración jurídica.

## Fuentes oficiales (revisar antes de lanzamiento)
- Ley 25.326: https://www.argentina.gob.ar/normativa/nacional/64790/actualizacion
- CCyC, arts. 25–26: https://www.argentina.gob.ar/normativa/nacional/ley-26994-235975/actualizacion
- AAIP: https://www.argentina.gob.ar/aaip/datospersonales/responsables/obligaciones
- Eliminación de cuentas: https://support.google.com/googleplay/android-developer/answer/13327111
- Datos de usuarios: https://support.google.com/googleplay/android-developer/answer/10144311
- UGC: https://support.google.com/googleplay/android-developer/answer/9876937
- Salud y servicios: https://support.google.com/googleplay/android-developer/answer/16679511
- Público objetivo: https://support.google.com/googleplay/android-developer/answer/9867159
- Families: https://support.google.com/googleplay/android-developer/answer/9893335
- Data safety: https://support.google.com/googleplay/android-developer/answer/10787469
- INPI: https://www.argentina.gob.ar/inpi/marcas/averigua-si-tu-marca-esta-registrada
- YMove: https://ymove.app/free-exercise-videos
- Pexels: https://www.pexels.com/license/
