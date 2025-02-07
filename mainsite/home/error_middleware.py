
import logging

from home.tools import conlog

logger = logging.getLogger(__name__)  # Получаем логгер для текущего модуля

conlog("_name_1", __name__)

#class ExceptionLoggingMiddleware:
#    """
#    Middleware для логирования всех исключений, возникающих в Views.
#    """
#    def __init__(self, get_response):
#        self.get_response = get_response
#
#    def __call__(self, request):
#        """
#        Метод обработки каждого запроса.
#        """
#        try:
#            # Попытка получить ответ
#            response = self.get_response(request)
#        except Exception as e:
#            # Логирование исключения
#            logger.error("Exception occurred in view", exc_info=True)
#            raise  # Повторно выбрасываем исключение, чтобы его обрабатывали другие механизмы Django
#        return response