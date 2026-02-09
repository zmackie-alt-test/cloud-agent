from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class AwsIdentity:
    arn: str
    account: str
    user_id: str


@dataclass(frozen=True)
class AwsCallResult:
    ok: bool
    response: dict[str, Any] | None
    error: str | None


class AwsClient(Protocol):
    def get_caller_identity(self) -> AwsIdentity:
        ...

    def call_api(self, service: str, operation: str, params: dict[str, Any]) -> AwsCallResult:
        ...

    def simulate_permissions(
        self, required_permissions: list[str], resource_arns: list[str] | None = None
    ) -> tuple[bool, dict[str, Any]]:
        ...

    def execute_canary(self, service: str, operation: str, params: dict[str, Any]) -> tuple[bool, dict[str, Any]]:
        ...


class BotoAwsClient:
    def __init__(
        self,
        session: Any | None = None,
        *,
        aws_access_key_id: str | None = None,
        aws_secret_access_key: str | None = None,
        aws_session_token: str | None = None,
        region_name: str | None = None,
        profile_name: str | None = None,
    ):
        self._region_name = region_name
        self._profile_name = profile_name
        if session is not None:
            self._session = session
            return
        try:
            import boto3  # type: ignore
        except ModuleNotFoundError as exc:
            raise RuntimeError(
                "boto3 is required for real AWS execution; install extras or provide a custom AwsClient"
            ) from exc
        self._session = boto3.session.Session(
            aws_access_key_id=aws_access_key_id,
            aws_secret_access_key=aws_secret_access_key,
            aws_session_token=aws_session_token,
            region_name=region_name,
            profile_name=profile_name,
        )

    def _client(self, service: str):
        return self._session.client(service)

    def get_caller_identity(self) -> AwsIdentity:
        sts = self._client("sts")
        data = sts.get_caller_identity()
        return AwsIdentity(
            arn=str(data["Arn"]),
            account=str(data["Account"]),
            user_id=str(data["UserId"]),
        )

    def call_api(self, service: str, operation: str, params: dict[str, Any]) -> AwsCallResult:
        try:
            client = self._client(service)
            method_name = _to_boto_method(operation)
            method = getattr(client, method_name)
            response = method(**params)
            if service.lower() == "sts" and operation == "AssumeRole":
                self._rotate_session_from_assume_role(response)
            return AwsCallResult(ok=True, response=response, error=None)
        except Exception as exc:  # pragma: no cover - exercised via integration environments
            return AwsCallResult(ok=False, response=None, error=str(exc))

    def simulate_permissions(
        self, required_permissions: list[str], resource_arns: list[str] | None = None
    ) -> tuple[bool, dict[str, Any]]:
        try:
            identity = self.get_caller_identity()
            principal_arn = _normalize_principal_arn(identity.arn)
            iam = self._client("iam")
            response = iam.simulate_principal_policy(
                PolicySourceArn=principal_arn,
                ActionNames=required_permissions,
                ResourceArns=resource_arns or ["*"],
            )
            results = response.get("EvaluationResults", [])
            allowed = all(item.get("EvalDecision") == "allowed" for item in results)
            return allowed, {"evaluation_results": results, "principal_arn": principal_arn}
        except Exception as exc:  # pragma: no cover - exercised via integration environments
            return False, {"error": str(exc)}

    def execute_canary(self, service: str, operation: str, params: dict[str, Any]) -> tuple[bool, dict[str, Any]]:
        result = self.call_api(service=service, operation=operation, params=params)
        return result.ok, {"response": result.response, "error": result.error}

    def _rotate_session_from_assume_role(self, response: dict[str, Any]) -> None:
        credentials = response.get("Credentials", {})
        if not isinstance(credentials, dict):
            return

        access_key = credentials.get("AccessKeyId")
        secret_key = credentials.get("SecretAccessKey")
        session_token = credentials.get("SessionToken")
        if not access_key or not secret_key or not session_token:
            return

        try:
            import boto3  # type: ignore
        except ModuleNotFoundError:
            return

        self._session = boto3.session.Session(
            aws_access_key_id=str(access_key),
            aws_secret_access_key=str(secret_key),
            aws_session_token=str(session_token),
            region_name=self._region_name,
            profile_name=self._profile_name,
        )


_ARN_RE = re.compile(r"^arn:(?P<partition>aws[a-zA-Z-]*)?:sts::(?P<account>[0-9]{12}):assumed-role/(?P<role>[^/]+)/")


def _normalize_principal_arn(arn: str) -> str:
    # simulate_principal_policy expects role ARN, not assumed-role session ARN.
    match = _ARN_RE.match(arn)
    if not match:
        return arn
    partition = match.group("partition") or "aws"
    return f"arn:{partition}:iam::{match.group('account')}:role/{match.group('role')}"


def _to_boto_method(operation: str) -> str:
    chunks: list[str] = []
    current = []
    for char in operation:
        if char == ":":
            continue
        if char.isupper() and current:
            chunks.append("".join(current).lower())
            current = [char]
        else:
            current.append(char)
    if current:
        chunks.append("".join(current).lower())
    return "_".join(chunks)
