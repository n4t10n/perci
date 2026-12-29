"""QA-only password recovery. No auth tokens or password in responses/logs."""
import os
import re
from server import perci_legal

def handle(core, body):
    perci_legal.require_trusted_branch(core)
    if os.environ.get('PERCI_RECOVERY_QA_ENABLED') != 'YES_QA_ONLY':
        raise core.ApiError('La recuperación todavía no está habilitada en QA.', 503)
    email = body.get('email')
    if not isinstance(email, str) or len(email) > 254 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email.strip()):
        raise core.ApiError('Ingresá un correo válido.', 400)
    email = email.strip()
    action = body.get('action')
    if action == 'request':
        try:
            core.supabase('/auth/v1/recover', method='POST', data={'email': email})
        except core.ApiError as exc:
            # Never return provider details or disclose whether an account exists.
            if exc.status >= 500:
                raise core.ApiError('La recuperación no está disponible. Reintentá más tarde.', 503) from None
            if exc.status == 429:
                raise core.ApiError('Esperá antes de solicitar otro código.', 429) from None
        return {'requested': True}
    if action != 'reset':
        raise core.ApiError('Solicitud inválida.', 400)
    otp = body.get('code')
    password = body.get('password')
    if not isinstance(otp, str) or not re.fullmatch(r'[0-9]{6}', otp):
        raise core.ApiError('Ingresá el código de seis dígitos.', 400)
    if not isinstance(password, str) or not 8 <= len(password) <= 200:
        raise core.ApiError('Elegí una contraseña de 8 a 200 caracteres.', 400)
    try:
        session = core.supabase('/auth/v1/verify', method='POST',
                                data={'email': email, 'token': otp, 'type': 'recovery'})
        core.auth_tokens(session)
        access = session['access_token']
        core.supabase('/auth/v1/user', method='PUT', data={'password': password}, token=access)
    except core.ApiError as exc:
        if exc.status == 429:
            raise core.ApiError('Esperá antes de volver a intentar.', 429) from None
        raise core.ApiError('No pudimos cambiar la contraseña. Solicitá un código nuevo.', 503 if exc.status >= 500 else 400) from None
    # Revoke recovery refresh session and other refresh sessions. Existing JWTs
    # may remain valid until expiry; confirm configured JWT TTL in QA.
    try:
        core.supabase('/auth/v1/logout?scope=global', method='POST', token=access)
    except core.ApiError:
        return {'reset': True, 'sessionsRevoked': False}
    return {'reset': True, 'sessionsRevoked': True}
