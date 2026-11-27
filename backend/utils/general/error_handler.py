from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework.exceptions import ErrorDetail


def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)

    if response is not None:
        error_message = extract_error_message(response.data)
        if error_message:
            custom_error_message = {'detail': error_message}
            response = Response(custom_error_message,
                                status=response.status_code)
    return response

def extract_error_message(data):
    if isinstance(data, dict):
        for key, value in data.items():
            if isinstance(value, list) and value:
                first = value[0]
                msg = str(first) if isinstance(first, ErrorDetail) else str(first)
                # Include field name if not "non_field_errors"
                if key != "non_field_errors":
                    return f"{key}: {msg}"
                return msg
            elif isinstance(value, str):
                if key != "non_field_errors":
                    return f"{key}: {value}"
                return value
    elif isinstance(data, list) and data:
        first = data[0]
        return str(first) if isinstance(first, ErrorDetail) else str(first)
    elif isinstance(data, ErrorDetail):
        return str(data)
    elif isinstance(data, str):
        return data
    return None