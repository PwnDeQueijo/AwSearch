import importlib
from .s3.s3 import S3Enumerator
from .base import BaseEnumerator

# Dynamic import of the Lambda module to avoid keyword conflict
_lambda_mod = importlib.import_module("modules.lambda.enum_lambda")
LambdaEnumerator = getattr(_lambda_mod, "LambdaEnumerator")

def get_enumerator(service_name: str, aws_context) -> BaseEnumerator:
    """
    Factory that instantiates the correct enumerator based on service name.
    Ensures unified AWS context injection.
    """
    registry = {
        "s3": S3Enumerator,
        "lambda": LambdaEnumerator,
    }

    key = service_name.lower().strip()
    
    if key not in registry:
        supported = ", ".join(registry.keys())
        raise ValueError(f"[!] Module '{service_name}' not supported. Available: {supported}")
        
    EnumeratorClass = registry[key]
    return EnumeratorClass(aws_context)
