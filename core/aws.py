import boto3
import random
import time
from botocore.config import Config

class AWSContext:
    def __init__(self, profile_name=None, akia=None, secret=None, token=None, region="us-east-1", delay_min=0, delay_max=0, deep_scan=False, lam_mode="stealth"):
        self.region = region
        self.deep_scan = deep_scan
        self.lam_mode = lam_mode
        self.delay_min = int(delay_min)
        self.delay_max = int(delay_max)
        self.spoofed_user_agent = "aws-cli/2.13.0 Python/3.11.2 Linux/5.15.0-82-generic exe/x86_64.ubuntu.22 prompt/off command/s3.api"

        self._init_session(profile_name, akia, secret, token, region)
        self._apply_stealth_hooks()
        self._validate_sts()

    def _init_session(self, profile, akia, secret, token, region):
        """Inicializa a sessão Boto3 com as credenciais fornecidas."""
        try:
            if akia and secret:
                self.session = boto3.Session(
                    aws_access_key_id=akia,
                    aws_secret_access_key=secret,
                    aws_session_token=token,
                    region_name=region
                )
            elif profile:
                self.session = boto3.Session(profile_name=profile, region_name=region)
            else:
                self.session = boto3.Session(region_name=region)
            
            if self.session.get_credentials() is None:
                raise RuntimeError("Chaves AWS Inválidas ou Inexistentes")
        except Exception as e:
            raise RuntimeError(f"Erro ao instanciar sessão: {str(e)}")

    def _apply_stealth_hooks(self):
        """Registra hooks no botocore para ofuscar cabeçalhos de rede."""
        self.session.events.register('request-created.*', self._inject_stealth_headers)

    def _inject_stealth_headers(self, request, **kwargs):
        """Injeta User-Agent spoofado em cada requisição de saída."""
        request.headers['User-Agent'] = self.spoofed_user_agent

    def _validate_sts(self):
        """Valida se a identidade da credencial é aceita pela AWS."""
        try:
            sts = self.client('sts')
            sts.get_caller_identity()
        except Exception as e:
            raise RuntimeError(f"[!] Falha na validação STS: {str(e)}")

    def jitter(self):
        """Aplica um atraso randômico entre requisições para evitar detecção."""
        if self.delay_max == 0:
            return

        if self.delay_min >= self.delay_max:
            print(f"[!] Erro: Intervalo de delay inválido. Jitter desativado.")
            self.delay_max = 0
            return

        sleep_time_ms = random.randint(self.delay_min, self.delay_max)
        time.sleep(sleep_time_ms / 1000.0)

    def client(self, service_name: str):
        """Fábrica de clientes boto3 com configuração de ofuscação integrada."""
        boto_config = Config(
            retries=dict(max_attempts=5),
            user_agent=self.spoofed_user_agent
        )
        return self.session.client(service_name, config=boto_config)
