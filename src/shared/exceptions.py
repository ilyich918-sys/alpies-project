"""Shared exception classes without external dependencies.

This module provides base exception classes used across the application,
particularly in the domain layer. All exceptions here have no dependencies
on app or infrastructure layers.
"""


class AppError(Exception):
    """Base application exception with user-friendly message support.

    Attributes:
        user_message: Default message to show to users
    """

    user_message: str = "Произошла ошибка."

    def __init__(self, message: str | None = None):
        """Initialize exception with optional custom message.

        Args:
            message: Custom error message, defaults to user_message if None
        """
        super().__init__(message or self.user_message)


class ExcelFormatError(AppError):
    """Excel file format validation error.

    Raised when Excel file doesn't match expected format (e.g., missing
    required columns, invalid structure).
    """

    user_message = "❌ Не удалось прочитать Excel. Проверьте формат двух колонок."


class ValidationAppError(AppError):
    """Data validation error.

    Raised when input data fails validation rules (e.g., invalid INN,
    missing required fields, business rule violations).
    """

    user_message = "❌ Данные в файле не прошли валидацию. Проверьте обязательные поля."


class ContractDateError(AppError):
    """Contract date is inconsistent with counterparty registration date.

    Raised when a payment date required by a contract falls before
    the counterparty's registration date.
    """

    user_message = "❌ Дата договора противоречит дате регистрации контрагента."


class ParseValidationError(Exception):
    """Детерминированная ошибка валидации входных данных парсера.

    Парсер сам уже отправил юзеру детальное сообщение (через
    `enqueue_parse_error`) с указанием конкретного поля/листа/значения.
    Эта exception нужна только чтобы pipeline:

    1. **НЕ ретраил** задачу (`job.retries_left = 0`) — ошибка детерминирована,
       повторный прогон того же файла ничего не починит, только спамит TG.
    2. **НЕ отправлял** generic «Внутренняя ошибка, обратитесь в поддержку» —
       парсер уже сказал юзеру что именно не так.
    """
