import logging
import socket

from django.db import connection
from django.http import JsonResponse

logger = logging.getLogger(__name__)


def health_check(request):
    """Retorna 200 solo si la base de datos responde; en caso contrario 503."""
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
            cursor.fetchone()
        db_status = 'connected'
        status_code = 200
    except Exception as exc:  # noqa: BLE001
        logger.error('Health check: DB no disponible: %s', exc)
        db_status = 'unavailable'
        status_code = 503

    return JsonResponse(
        {
            'status': 'healthy' if status_code == 200 else 'unhealthy',
            'database': db_status,
            'engine': connection.vendor,
            'host': socket.gethostname(),  # permite ver que replica responde al escalar
        },
        status=status_code,
    )
