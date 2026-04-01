import uuid
from botocore.exceptions import ClientError
from modules.base import BaseEnumerator

class LambdaEnumerator(BaseEnumerator):
    """
    AWS Lambda Enumerator supporting Stealth (Invoke DryRun) and Active (GetFunction) modes.
    Implements top-down permission validation to avoid false positives.
    """
    def __init__(self, aws_context):
        super().__init__(aws_context)
        self.lambda_client = self.ctx.client('lambda')
        self.mode = getattr(self.ctx, 'lam_mode', 'stealth')

    def _invoke_stealth(self, name: str) -> tuple[bool, str, dict]:
        """Tries Invoke(DryRun) to validate existence without CloudTrail Management noise."""
        try:
            self.lambda_client.invoke(FunctionName=name, InvocationType='DryRun')
            return True, "Found (Invoke OK)", {"invoke": True}
        except ClientError as e:
            code = e.response.get('Error', {}).get('Code', 'Unknown')
            if code in ['ResourceNotFoundException', '404']:
                return False, "Not Found", {}
            if code in ['AccessDeniedException', '403']:
                return True, "Forbidden (403)", {"invoke": False}
            return True, f"Found ({code})", {}

    def _get_metadata(self, name: str, meta: dict) -> tuple[str, dict]:
        """Tries GetFunction to extract attributes and environment variables."""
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
            return "Full Read (200)", meta
        except ClientError:
            meta["get_function"] = False
            return "Visible Only (403 for Get)", meta

    def enumerate(self, word: str) -> dict:
        """Orchestrates enumeration strategy for the target."""
        self.ctx.jitter()
        
        # Step 1: Validate existence (Always Stealth)
        exists, status, meta = self._invoke_stealth(word)
        if not exists:
            return {"target": word, "status": "Not Found", "metadata": {}}

        # Step 2: Escalate to Active (if requested)
        if self.mode == 'active':
            active_status, meta = self._get_metadata(word, meta)
            status = f"{status} | {active_status}"

        return {"target": word, "status": status, "metadata": meta}

    def validate_permissions(self):
        """Top-Down validation: Ensures chosen mode is viable with current credentials."""
        ghost = f"awsearch-ghost-{uuid.uuid4().hex[:8]}"
        
        if self.mode == 'active':
            try:
                self.lambda_client.get_function(FunctionName=ghost)
            except ClientError as e:
                code = e.response.get('Error', {}).get('Code')
                if code in ['AccessDeniedException', '403']:
                    print(f"[-] Missing 'lambda:GetFunction'. Downgrading to stealth mode...")
                    self.mode = 'stealth'

        if self.mode == 'stealth':
            try:
                self.lambda_client.invoke(FunctionName=ghost, InvocationType='DryRun')
            except ClientError as e:
                code = e.response.get('Error', {}).get('Code')
                if code in ['AccessDeniedException', '403']:
                    raise RuntimeError("Credential lacks Invoke or GetFunction permissions.")
        return True
