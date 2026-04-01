from abc import ABC, abstractmethod
from typing import Dict, Any

class BaseEnumerator(ABC):
    """
    Interface base para todos os enumeradores de serviços AWS.
    Define o contrato obrigatório de execução e validação de privilégios.
    """
    def __init__(self, aws_context):
        self.ctx = aws_context

    @abstractmethod
    def enumerate(self, word: str) -> Dict[str, Any]:
        """
        Executa a tentativa de enumeração para uma permutação específica.
        Retorna um dicionário com o status do recurso (Found/Forbidden/NotFound).
        """
        pass

    @abstractmethod
    def validate_permissions(self):
        """
        Verifica se as credenciais possuem permissões mínimas para operar o módulo.
        Deve lançar RuntimeError caso a execução seja inviável.
        """
        pass
