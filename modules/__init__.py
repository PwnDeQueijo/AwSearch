import importlib
from .s3.s3 import S3Enumerator
from .base import BaseEnumerator

# Import dinâmico do módulo Lambda para evitar conflito com palavra-reservada (keyword)
_lambda_mod = importlib.import_module("modules.lambda.enum_lambda")
LambdaEnumerator = getattr(_lambda_mod, "LambdaEnumerator")

def get_enumerator(service_name: str, aws_context) -> BaseEnumerator:
    """
    Fábrica (Factory) que instancia o enumerador correto com base no nome do serviço.
    Garante a injeção do contexto AWS unificado.
    """
    registry = {
        "s3": S3Enumerator,
        "lambda": LambdaEnumerator,
    }

    key = service_name.lower().strip()
    
    if key not in registry:
        supported = ", ".join(registry.keys())
        raise ValueError(f"[!] Módulo '{service_name}' não suportado. Disponíveis: {supported}")
        
    EnumeratorClass = registry[key]
    return EnumeratorClass(aws_context)
