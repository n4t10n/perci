"""Percí QA-only authenticated legal requests."""
from api.shared import ApiHandler

class handler(ApiHandler):
    endpoint = '/api/legal'
