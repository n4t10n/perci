"""Percí v1.20.0 QA-only legal workflow. No administrative keys."""
import os
import re
import urllib.parse

QA_URL = 'https://vafurtauwarukdcopjnh.supabase.co'
POLICY_VERSION = '1.20.0-qa-draft'
QA_FLAG = 'PERCI_LEGAL_QA_ENABLED'
QA_BRANCH_REF = 'qa/perci-v1.20.0-legal'
# Verified exact git branch alias (stable across deployment-specific URLs).
QA_BRANCH_HOST = 'perci-git-qa-perci-v12-4071ab-valendemarco03-gmailcoms-projects.vercel.app'
QA_CONFIRM_URL = 'https://' + QA_BRANCH_HOST + '/?auth=verified'

def deployment_guard(core):
    """Fail closed on Vercel and when opting into a local QA integration."""
    target = os.environ.get('VERCEL_ENV', '').lower()
    flag = os.environ.get(QA_FLAG)
    if not target and flag is None:
        # Reject the already identified real Supabase environments even in local mode.
        # Mock HTTP tests use fake configs; real local startup additionally requires QA.
        url = (core.CONFIG or {}).get('url', '').rstrip('/')
        if url in (QA_URL, 'https://faoilcfpfijyzichwdmj.supabase.co'):
            raise core.ApiError('Configurá el modo QA antes de usar Supabase.', 503)
        return
    if target not in ('', 'preview') or flag != 'YES_QA_ONLY':
        raise core.ApiError('Percí legal solo está habilitado en QA aislado.', 503)
    if (core.CONFIG or {}).get('url', '').rstrip('/') != QA_URL:
        raise core.ApiError('Destino Supabase QA no autorizado.', 503)

def require_qa(core):
    if os.environ.get(QA_FLAG) != 'YES_QA_ONLY':
        raise core.ApiError('Las funciones legales aún no están habilitadas en QA.', 503)
    deployment_guard(core)

def signup_metadata(core, body, name):
    if (body.get('legalVersion') != POLICY_VERSION or body.get('legalAccepted') is not True
            or body.get('adultConfirmed') is not True or body.get('ageBand') != '18+'):
        raise core.ApiError('Leé y aceptá las condiciones y confirmá que tenés 18 años o más.', 400)
    return {'full_name': name.strip(), 'perci_legal_version': POLICY_VERSION,
            'perci_legal_accepted': True, 'perci_adult_confirmed': True}

def require_trusted_branch(core):
    """For deployed QA, require Vercel system metadata to match the approved alias."""
    require_qa(core)
    if os.environ.get('VERCEL_ENV', '').lower() == 'preview':
        if (os.environ.get('VERCEL_BRANCH_URL') != QA_BRANCH_HOST or
                os.environ.get('VERCEL_GIT_COMMIT_REF') != QA_BRANCH_REF):
            raise core.ApiError('La rama de QA no coincide con el destino autorizado.', 503)

def signup_endpoint(core):
    if os.environ.get(QA_FLAG) != 'YES_QA_ONLY':
        return core.signup_auth_endpoint()  # mocked local test path
    require_trusted_branch(core)
    raw = os.environ.get('PERCI_LEGAL_QA_CONFIRM_URL', '')
    # Exact string whitelist prevents userinfo, other hosts, ports, paths, query,
    # protocol-relative URLs and encoded lookalikes. A deploy-specific URL is not
    # accepted, even if it's the current VERCEL_URL.
    if raw != QA_CONFIRM_URL:
        raise core.ApiError('Configurá la URL estable de confirmación de correo de QA.', 503)
    return '/auth/v1/signup?' + urllib.parse.urlencode({'redirect_to': raw})
def handle(core, token, user, body=None):
    require_qa(core)
    if not token or not isinstance(user, dict) or not user.get('id'):
        raise core.ApiError('Iniciá sesión para continuar.', 401)
    data = {} if body is None else body
    if not isinstance(data, dict):
        raise core.ApiError('Solicitud inválida.', 400)
    action = data.get('action', 'status')
    if action not in ('status','accept','requestDeletion','cancelDeletion','report','block','unblock'):
        raise core.ApiError('Acción legal inválida.', 400)
    payload = {}
    if action == 'accept':
        if (data.get('version') != POLICY_VERSION or data.get('accepted') is not True
                or data.get('adultConfirmed') is not True or data.get('ageBand') != '18+'):
            raise core.ApiError('Confirmá las condiciones y que sos mayor de edad.', 400)
        payload = {'version': POLICY_VERSION, 'accepted': True, 'adultConfirmed': True, 'ageBand': '18+'}
    elif action == 'requestDeletion':
        if data.get('confirmation') != 'ELIMINAR':
            raise core.ApiError('Escribí ELIMINAR para confirmar la solicitud.', 400)
        payload = {'confirmation': 'ELIMINAR'}
    elif action in ('report','block'):
        friendship, code = data.get('friendship'), data.get('code')
        if bool(friendship) == bool(code):
            raise core.ApiError('Elegí una amistad o un código de rutina.', 400)
        if friendship:
            if not isinstance(friendship,str) or not re.fullmatch(r'[0-9a-fA-F-]{36}',friendship):
                raise core.ApiError('Amistad inválida.',400)
            payload['friendship'] = friendship
        else:
            if not isinstance(code,str) or not re.fullmatch(r'PERC-[A-Za-z0-9_-]{16}',code):
                raise core.ApiError('Código de rutina inválido.',400)
            payload['code'] = code
        if action == 'report':
            reason = data.get('reason')
            if reason not in ('harassment','inappropriate','spam','impersonation','copyright','other'):
                raise core.ApiError('Elegí un motivo de denuncia.',400)
            payload['reason'] = reason
    elif action == 'unblock':
        target = data.get('target')
        if not isinstance(target,str) or not re.fullmatch(r'[0-9a-fA-F-]{36}', target):
            raise core.ApiError('Identificador inválido.',400)
        payload = {'target': target}
    result = core.supabase('/rest/v1/rpc/perci_legal_action', method='POST',
                           data={'p_action': action, 'p_data': payload}, token=token)
    if not isinstance(result,dict):
        raise core.ApiError('Respuesta legal inesperada.',502)
    return result
