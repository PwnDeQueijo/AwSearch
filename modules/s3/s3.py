import re
import requests
import urllib3
from botocore.exceptions import ClientError
from modules.base import BaseEnumerator

# Silencia warnings de certificados (uso de proxies/interceptors)
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class S3Enumerator(BaseEnumerator):
    """
    Módulo de enumeração S3 com abordagem híbrida: DNS Passivo -> Boto3 Ativo.
    Minimiza o ruído em logs da AWS ao descartar alvos inexistentes via DNS.
    """
    def __init__(self, aws_context):
        super().__init__(aws_context)
        self.s3_client = self.ctx.client('s3')

    def _passive_dns_check(self, bucket_name: str) -> bool:
        """Sonda a existência do bucket via camada DNS/HTTP anônima."""
        # Regra de nomenclatura S3: apenas minúsculas, números e hifens/pontos.
        if not re.match(r"^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$", bucket_name):
            return False
            
        endpoints = [f"https://{bucket_name}.s3.{self.ctx.region}.amazonaws.com"]
        
        if getattr(self.ctx, 'deep_scan', False):
            if self.ctx.region != "us-east-1":
                endpoints.append(f"https://{bucket_name}.s3.amazonaws.com")
            endpoints.append(f"https://s3.{self.ctx.region}.amazonaws.com/{bucket_name}")
            
        for url in endpoints:
            try:
                # HEAD anônimo não gera log no CloudTrail do alvo (apenas Server Access Logs if enabled)
                r = requests.head(url, timeout=2, verify=False, allow_redirects=True)
                if r.status_code != 404:
                    return True
            except requests.exceptions.RequestException:
                pass
        return False

    def enumerate(self, word: str) -> dict:
        """Realiza a enumeração completa do alvo."""
        if not self._passive_dns_check(word):
            return {"target": word, "status": "Inexistente", "metadata": {}}

        # O bucket existe. Agora usamos credenciais para validar o nível de acesso.
        self.ctx.jitter()
        
        metadata = {"type": "S3", "access": "Private"}
        status = "Bloqueado (403)"
        
        try:
            self.s3_client.head_bucket(Bucket=word)
            metadata["access"] = "Public/Authorized"
            status = "Aberto/Acessível"
        except ClientError as e:
            code = e.response.get('Error', {}).get('Code', 'Unknown')
            if code == '404':
                status = "Inexistente (404)"
            elif code == '400':
                status = "Existente (Região Mismatch/400)"

        return {"target": word, "status": status, "metadata": metadata}

    def validate_permissions(self):
        """S3 não requer validação prévia de IAM para enumeração básica."""
        pass
