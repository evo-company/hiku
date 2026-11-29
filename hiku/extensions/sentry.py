import hashlib
from typing import Any, ContextManager, Iterator

import sentry_sdk

from hiku.context import ExecutionContext
from hiku.extensions.base_extension import Extension

_SENTRY_3 = int(sentry_sdk.VERSION.split(".")[0]) >= 3


def _start_span(op: str, name: str) -> ContextManager[Any]:
    start_span: Any = sentry_sdk.start_span
    if _SENTRY_3:
        return start_span(name=name, attributes={"sentry.op": op})
    return start_span(op=op, name=name)


class SentryTracing(Extension):
    def get_resource_name(self, execution_context: ExecutionContext) -> str:
        query_hash = self._hash_query(execution_context.query_src)

        if execution_context.operation_name:
            return f"{execution_context.operation_name}:{query_hash}"

        return query_hash

    def _hash_query(self, query: str) -> str:
        return hashlib.md5(query.encode("utf-8")).hexdigest()

    def on_operation(
        self, execution_context: ExecutionContext
    ) -> Iterator[None]:
        self._operation_name = execution_context.operation_name
        name = self._operation_name or "Anonymous Query"

        with _start_span("gql", name) as span:
            set_tag = span.set_attribute if _SENTRY_3 else span.set_tag
            set_data = span.set_attribute if _SENTRY_3 else span.set_data

            try:
                yield
            finally:
                # the operation is only known once the query has been parsed
                set_tag(
                    "graphql.operation_type",
                    execution_context.operation_type_name,
                )
                set_tag(
                    "graphql.resource_name",
                    self.get_resource_name(execution_context),
                )
                set_data("graphql.query", execution_context.query_src)

    def on_validate(
        self, execution_context: ExecutionContext
    ) -> Iterator[None]:
        with _start_span("validation", "Validation"):
            yield

    def on_parse(self, execution_context: ExecutionContext) -> Iterator[None]:
        with _start_span("parsing", "Parsing"):
            yield
