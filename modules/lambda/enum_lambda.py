import uuid
from botocore.exceptions import ClientError
from modules.base import BaseEnumerator

class LambdaEnumerator(BaseEnumerator):
    """
    Enumerador AWS Lambda com suporte a modos Stealth (Invoke DryRun) e Active (GetFunction).
    Implementa validação top-down de permissões para evitar falso-positivos.
    """
    def __init__(self, aws_context):
        super().__init__(aws_context)
        self.lambda_client = self.ctx.client('lambda')
        self.mode = getattr(self.ctx, 'lam_mode', 'stealth')

    def _invoke_stealth(self, name: str) -> tuple[bool, str, dict]:
        """Tenta Invoke(DryRun) para validar existência sem ruído no CloudTrail."""
        try:
            self.lambda_client.invoke(FunctionName=name, InvocationType='DryRun')
            return True, "Existente (Invoke OK)", {"invoke": True}
        except ClientError as e:
            code = e.response.get('Error', {}).get('Code', 'Unknown')
            if code in ['ResourceNotFoundException', '404']:
                return False, "Inexistente", {}
            if code in ['AccessDeniedException', '403']:
                return True, "Bloqueado (403)", {"invoke": False}
            return True, f"Existe ({code})", {}

    def _get_metadata(self, name: str, meta: dict) -> tuple[str, dict]:
        """Tenta GetFunction para extrair atributos e variáveis de ambiente."""
        try:
            res = self.lambda_client.get_function(FunctionName=name)
            cfg = res.get('Configuration', {})
            meta.update({
                "get_function": True,
                "runtime": cfg.get("Runtime"),
                "handler": cfg.get("Handler"),
                "role": cfg.get("Role"),
                "env_vars": "Environment" in cfg
            })
            return "Leitura Completa (200)", meta
        except ClientError:
            meta["get_function"] = False
            return "Apenas Visível (403 p/ Get)", meta

    def enumerate(self, word: str) -> dict:
        """Orquestra a estratégia de enumeração para o alvo."""
        self.ctx.jitter()
        
        # Passo 1: Validar existência (Stealth sempre)
        exists, status, meta = self._invoke_stealth(word)
        if not exists:
            return {"target": word, "status": "Inexistente", "metadata": {}}

        # Passo 2: Escalação para Active (se solicitado)
        if self.mode == 'active':
            active_status, meta = self._get_metadata(word, meta)
            status = f"{status} | {active_status}"

        return {"target": word, "status": status, "metadata": meta}

    def validate_permissions(self):
        """Validação Top-Down: Garante que o modo escolhido é viável com a credencial atual."""
        ghost = f"awsearch-ghost-{uuid.uuid4().hex[:8]}"
        
        if self.mode == 'active':
            try:
                self.lambda_client.get_function(FunctionName=ghost)
            except ClientError as e:
                code = e.response.get('Error', {}).get('Code')
                if code in ['AccessDeniedException', '403']:
                    print(f"[-] Sem 'lambda:GetFunction'. Downgrade para modo stealth...")
                    self.mode = 'stealth'

        if self.mode == 'stealth':
            try:
                self.lambda_client.invoke(FunctionName=ghost, InvocationType='DryRun')
            except ClientError as e:
                code = e.response.get('Error', {}).get('Code')
                if code in ['AccessDeniedException', '403']:
                    raise RuntimeError("Credencial sem permissão de Invoke ou GetFunction.")
        return True
