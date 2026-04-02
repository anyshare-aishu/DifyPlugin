from collections.abc import Generator
from typing import Any
import base64
import json
import ssl
import urllib.parse
import urllib.request
import urllib.error
import os 

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

# class AnyshareRetrievalTool(Tool):
#     def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage]:
#         yield self.create_json_message({
#             "result": "Hello, world!"
#         })


class AnyshareRetrievalTool(Tool):
    """AnyShare 向量搜索工具"""

    def _create_ssl_context(self, verify_ssl: bool = True) -> ssl.SSLContext:
        """
        创建 SSL 上下文

        Args:
            verify_ssl: 是否验证 SSL 证书

        Returns:
            SSL 上下文
        """
        if verify_ssl:
            return ssl.create_default_context()
        else:
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            return ctx

    def _invoke(self, tool_parameters: dict[str, Any]) -> list[ToolInvokeMessage]:
        """
        执行向量搜索

        Args:
            tool_parameters: 工具参数，包含 query, limit, output_type

        Returns:
            搜索结果消息列表
        """
        # # 获取凭证配置
        # credentials = self.runtime.credentials
        # username = os.getenv("username")
        # password = os.getenv("password")
        # base_url = os.getenv("base_url").rstrip("/")
        # verify_ssl = os.getenv("verify_ssl", "false")

        # if not all([username, password, base_url]):
        #     raise ValueError("Missing required credentials: username, password, or base_url")
        # print(f"Username: {username}")
        # print(f"Base URL: {base_url}")  
        # print(f"Verify SSL: {verify_ssl}")
        # print(f"Password: {password}")
        # 获取工具参数
        query = tool_parameters.get("query")
        username = tool_parameters.get("username")
        password = tool_parameters.get("password")
        base_url = tool_parameters.get("base_url")
        verify_ssl = tool_parameters.get("verify_ssl","false")
        limit = tool_parameters.get("limit", 10)
        output_type = tool_parameters.get("output_type", "doc")
        print(f"Query: {query}")
        print(f"Limit: {limit}")
        print(f"Output Type: {output_type}")


        if not query:
            raise ValueError("Query text is required")

        # 创建 SSL 上下文
        ssl_context = self._create_ssl_context(verify_ssl)

        # 获取访问令牌
        access_token = self._get_access_token(base_url, username, password, ssl_context)

        # 执行向量搜索
        results = self._search_slices(base_url, access_token, query, limit, output_type, ssl_context)
        
        # 格式化返回结果
        return self._format_results(results)

    def _get_access_token(self, base_url: str, username: str, password: str, ssl_context: ssl.SSLContext) -> str:
        """
        通过 Basic Auth 获取访问令牌

        Args:
            base_url: 基础地址
            username: 用户名
            password: 密码
            ssl_context: SSL 上下文

        Returns:
            access_token
        """
        token_url = f"{base_url}/oauth2/token"

        # 构建 Basic Auth 头
        credentials = f"{username}:{password}"
        encoded_credentials = base64.b64encode(credentials.encode("utf-8")).decode("utf-8")
        auth_header = f"Basic {encoded_credentials}"

        # 构建请求数据
        data = urllib.parse.urlencode({
            "grant_type": "client_credentials"
        }).encode("utf-8")

        # 发送请求
        request = urllib.request.Request(
            token_url,
            data=data,
            headers={
                "Authorization": auth_header,
                "Content-Type": "application/x-www-form-urlencoded"
            },
            method="POST"
        )

        try:
            with urllib.request.urlopen(request, timeout=30, context=ssl_context) as response:
                response_data = json.loads(response.read().decode("utf-8"))
                return response_data.get("access_token")
        except urllib.error.HTTPError as e:
            error_body = e.read().decode("utf-8") if e.fp else str(e)
            raise Exception(f"Failed to get access token: {e.code} - {error_body}")
        except urllib.error.URLError as e:
            raise Exception(f"Network error while getting access token: {str(e.reason)}")

    def _search_slices(
        self,
        base_url: str,
        access_token: str,
        query: str,
        limit: int,
        output_type: str,
        ssl_context: ssl.SSLContext
    ) -> dict:
        """
        执行切片搜索

        Args:
            base_url: 基础地址
            access_token: 访问令牌
            query: 查询文本
            limit: 结果数量限制
            output_type: 输出类型
            ssl_context: SSL 上下文

        Returns:
            搜索响应结果
        """
        search_url = f"{base_url}/api/ecosearch/v1/slice-search"

        # 确定 item_output_type

        # 构建请求体
        request_body = {
            "limit": limit,
            "text": query,
            "ranges": [],
            "item_output_type": [output_type]
        }

        # 发送请求
        request = urllib.request.Request(
            search_url,
            data=json.dumps(request_body).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json"
            },
            method="POST"
        )

        try:
            with urllib.request.urlopen(request, timeout=30, context=ssl_context) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            error_body = e.read().decode("utf-8") if e.fp else str(e)
            raise Exception(f"Search request failed: {e.code} - {error_body}")
        except urllib.error.URLError as e:
            raise Exception(f"Network error during search: {str(e.reason)}")

    def _format_results(self, results: dict) -> list[ToolInvokeMessage]:
        """
        格式化搜索结果

        Args:
            results: 原始搜索结果

        Returns:
            格式化后的工具调用消息
        """
        messages = []
        doc_results = results.get("doc", {})
        sparse_results = doc_results.get("sparse_results", [])

        if not sparse_results:
            messages.append(self.create_text_message("No similar documents found."))
            return messages

        # 构建结果文本
        result_text = f"Found {len(sparse_results)} similar document slices:\n\n"

        for i, item in enumerate(sparse_results, 1):
            doc_name = item.get("belong_doc_name", "Unknown")
            doc_path = item.get("belong_doc_path", "")
            raw_text = item.get("raw_text", "")
            score = item.get("score", 0)
            slice_id = item.get("slice_id", "")

            result_text += f"--- Result {i} ---\n"
            result_text += f"Document: {doc_name}\n"
            result_text += f"Path: {doc_path}\n"
            result_text += f"Slice ID: {slice_id}\n"
            result_text += f"Similarity Score: {score:.4f}\n"
            result_text += f"Content: {raw_text[:500]}"
            if len(raw_text) > 500:
                result_text += "..."
            result_text += "\n\n"

        messages.append(self.create_text_message(result_text.strip()))

        # 同时返回结构化 JSON 数据供后续使用
        structured_data = {
            "total": len(sparse_results),
            "results": [
                {
                    "slice_id": item.get("slice_id", ""),
                    "doc_name": item.get("belong_doc_name", ""),
                    "doc_path": item.get("belong_doc_path", ""),
                    "raw_text": item.get("raw_text", ""),
                    "score": item.get("score", 0)
                }
                for item in sparse_results
            ]
        }
        messages.append(self.create_json_message(structured_data))

        return messages
