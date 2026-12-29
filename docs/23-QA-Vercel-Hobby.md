# QA v1.20.0 · Vercel Hobby routing

Vercel Hobby permite doce funciones por deployment sin framework. Cinco wrappers de auth se reemplazan por un único gateway y rewrites explícitos; 9 entrypoints (11 archivos Python incluso incluyendo los auxiliares). No hay cambio en los endpoints públicos, payloads o cookies. No se toca Supabase ni producción.

- GET /api/auth/session
- POST /api/auth/login
- POST /api/auth/signup
- POST /api/auth/logout
- POST /api/auth/recovery

El gateway admite el pathname fuente conservado, o el destino con exactamente un parámetro de acción permitido. Rechaza rutas ajenas, métodos no correspondientes, acciones desconocidas y parámetros duplicados/en conflicto. Conserva los mismos Origin/Host, cookie y body y delega al ApiHandler existente, incluyendo guardia de QA. Las URLs de destino directamente invocadas siguen los mismos controles (no son rutas privilegiadas).

Post-deploy en el preview QA del commit exacto: verificar READY, /api/status y /api/auth/session GET 200 con no-store; POST de cada endpoint sin Origin devuelve 403, GET login/recovery devuelve 405, ruta desconocida y gateway sin/duplicado parámetro devuelve 404; comprobar signup/login/recovery de cuentas ficticias autorizadas solo después de validar SMTP/alias. No afirmar validación real de Vercel con tests locales.

Fuente: https://vercel.com/docs/functions/runtimes y https://vercel.com/docs/routing/rewrites.
