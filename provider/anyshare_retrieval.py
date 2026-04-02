from typing import Any
from typing import Any
import os 
import base64
import requests



from dify_plugin import ToolProvider
from dify_plugin.errors.tool import ToolProviderCredentialValidationError


class AnyshareRetrievalProvider(ToolProvider):
    def _validate_credentials(self, credentials: dict[str, str]) -> None:
        base_url = os.getenv("base_url", "https://stys.aishu.cn")
        oauth_url = f"{base_url.rstrip('/')}/oauth2/token"

        basic_auth = f"{credentials.get('username')}:{credentials.get('password')}"
        # 进行 Basic Auth 编码
        encoded_credentials = base64.b64encode(basic_auth.encode("utf-8")).decode("utf-8")
        auth_header = f"Basic {encoded_credentials}"        
        headers = {
            "accept": "application/json",
            "authorization": auth_header,
            "Content-Type": "application/x-www-form-urlencoded",
        }
        data = {"grant_type": "client_credentials"}
        response = requests.post(oauth_url, headers=headers, data=data, timeout=30)
        if response.status_code != 200:
            raise ToolProviderCredentialValidationError(
                "anyshare app account is invalid"
            )