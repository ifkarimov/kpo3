from os import getenv

import httpx
from fastapi import HTTPException


STORE_URL = getenv('STORE_URL', 'http://127.0.0.1:8001')
ANALYZE_URL = getenv('ANALYZE_URL', 'http://127.0.0.1:8002')


def request_service(service: str, method: str, path: str, **kwargs) -> httpx.Response:
    url = STORE_URL if service == 'Store' else ANALYZE_URL
    timeout = 12 if service == 'Analyze' else 5
    try:
        response = httpx.request(method, url + path, timeout = httpx.Timeout(timeout, connect = 2), trust_env = False, **kwargs)
    except httpx.RequestError as error:
        raise HTTPException(503, f'Сервис {service} недоступен или не ответил вовремя') from error
    if response.is_error:
        try:
            detail = response.json()['detail']
        except (ValueError, KeyError, TypeError):
            detail = f'Сервис {service} вернул ошибку {response.status_code}'
        status = 503 if response.status_code >= 500 else response.status_code
        raise HTTPException(status, detail)
    return response
