import re
import requests
import urllib3
from botocore.exceptions import ClientError
from modules.base import BaseEnumerator

# Suppresses TLS/SSL warnings for local proxies
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class S3Enumerator(BaseEnumerator):
    """
    S3 enumeration module with hybrid approach: Passive DNS -> Active Boto3.
    Minimizes noise in AWS logs by discarding non-existent targets via DNS.
    """
    def __init__(self, aws_context):
        super().__init__(aws_context)
        self.s3_client = self.ctx.client('s3')

    def _passive_dns_check(self, bucket_name: str) -> bool:
        """Probes for bucket existence via anonymous DNS/HTTP layer."""
        # S3 naming rule: only lowercase, numbers, hyphens/dots.
        if not re.match(r"^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$", bucket_name):
            return False
            
        endpoints = [f"https://{bucket_name}.s3.{self.ctx.region}.amazonaws.com"]
        
        if getattr(self.ctx, 'deep_scan', False):
            if self.ctx.region != "us-east-1":
                endpoints.append(f"https://{bucket_name}.s3.amazonaws.com")
            endpoints.append(f"https://s3.{self.ctx.region}.amazonaws.com/{bucket_name}")
            
        for url in endpoints:
            try:
                # Anonymous HEAD doesn't log to CloudTrail (only Server Access Logs)
                r = requests.head(url, timeout=2, verify=False, allow_redirects=True)
                if r.status_code != 404:
                    return True
            except requests.exceptions.RequestException:
                pass
        return False

    def enumerate(self, word: str) -> dict:
        """Performs full enumeration for the target."""
        if not self._passive_dns_check(word):
            return {"target": word, "status": "Not Found", "metadata": {}}

        # Bucket exists. Now use credentials to validate access level.
        self.ctx.jitter()
        
        metadata = {"type": "S3", "access": "Private"}
        status = "Forbidden (403)"
        
        try:
            self.s3_client.head_bucket(Bucket=word)
            metadata["access"] = "Public/Authorized"
            status = "Open/Accessible"
        except ClientError as e:
            code = e.response.get('Error', {}).get('Code', 'Unknown')
            if code == '404':
                status = "Not Found (404)"
            elif code == '400':
                status = "Found (Region Mismatch/400)"

        return {"target": word, "status": status, "metadata": metadata}

    def validate_permissions(self):
        """S3 doesn't require pre-validation for basic enumeration."""
        pass
