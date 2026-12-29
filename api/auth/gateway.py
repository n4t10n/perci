"""Shared Vercel entrypoint for the five known auth HTTP routes.

Do not infer an auth action from a user-controlled header or request body.
Vercel may forward the original source path or the rewritten destination
with its explicit routing query; both forms resolve to the same existing
ApiHandler paths. Neither form bypasses origin checks or the QA guard.
"""
from urllib.parse import parse_qs, urlsplit
from api.shared import ApiHandler

DESTINATION = '/api/auth/gateway'
ROUTE_PARAM = '__perci_auth_route'
METHODS = {
    'session': 'GET',
    'login': 'POST',
    'signup': 'POST',
    'logout': 'POST',
    'recovery': 'POST',
}
PUBLIC_ROUTES = {('/api/auth/' + action): action for action in METHODS}


def resolve_action(request_path):
    try:
        parsed = urlsplit(request_path)
        if parsed.scheme or parsed.netloc or parsed.fragment:
            return None
        query = parse_qs(parsed.query, keep_blank_values=True, max_num_fields=32)
    except (TypeError, ValueError):
        return None
    marker = query.get(ROUTE_PARAM, [])
    if parsed.path in PUBLIC_ROUTES:
        action = PUBLIC_ROUTES[parsed.path]
        # The path remains authoritative. Never allow a query to switch actions.
        if ROUTE_PARAM in query and marker != [action]:
            return None
        return action
    if parsed.path == DESTINATION:
        # The five explicit rewrites can each supply exactly one action.
        # A direct request with the same destination is equivalent, not privileged.
        if set(query) == {ROUTE_PARAM} and len(marker) == 1 and marker[0] in METHODS:
            return marker[0]
    return None


class handler(ApiHandler):
    def dispatch(self, method):
        action = resolve_action(self.path)
        if action is None:
            return self.send_json({'error': 'Ruta inexistente.'}, 404)
        # Shared ApiHandler enforces its original method contract, including
        # origin validation on POST even when the method is invalid for a route.
        # Canonicalize only the path for this request. Preserve original headers,
        # Host/Origin, cookies, method, body, and shared API dispatch/guard.
        original_path = self.path
        self.path = '/api/auth/' + action
        self.endpoint = self.path
        try:
            return super().dispatch(method)
        finally:
            self.path = original_path
