"""Tenant-scoped Redis progress & short-lived cache store with safe in-process TTL fallback."""

import json
import threading
import time
import uuid
from typing import Any, Literal

import redis

from apps.api.config import Settings


class RedisMemoryStore:
    """Ephemeral Tier-1 memory in Redis (or local TTL memory if Redis daemon is unavailable)."""

    def __init__(self, redis_url: str) -> None:
        self._redis_url = redis_url
        self._lock = threading.Lock()
        self._local_ttl: dict[str, tuple[float, str]] = {}
        self._client: redis.Redis | None = None
        self._backend: Literal["redis", "memory"] = "memory"

        try:
            client = redis.Redis.from_url(
                redis_url,
                decode_responses=True,
                socket_connect_timeout=0.35,
                socket_timeout=0.35,
            )
            client.ping()
            self._client = client
            self._backend = "redis"
        except Exception:
            self._client = None
            self._backend = "memory"

    @property
    def backend_name(self) -> Literal["redis", "memory"]:
        """Return whether live Redis or in-process TTL memory is active."""
        return self._backend

    @staticmethod
    def _org_prefix(organisation_id: uuid.UUID) -> str:
        return f"enquiryos:v1:org:{organisation_id}:"

    @classmethod
    def _run_key(cls, organisation_id: uuid.UUID, run_id: str) -> str:
        return f"{cls._org_prefix(organisation_id)}run:{run_id}:progress"

    @classmethod
    def _cache_key(cls, organisation_id: uuid.UUID, namespace: str, key: str) -> str:
        return f"{cls._org_prefix(organisation_id)}cache:{namespace}:{key}"

    def _set_raw(self, full_key: str, raw_json: str, ttl_seconds: int) -> None:
        if self._client is not None:
            try:
                self._client.setex(full_key, ttl_seconds, raw_json)
                return
            except Exception:
                pass
        expires_at = time.monotonic() + max(1, ttl_seconds)
        with self._lock:
            self._local_ttl[full_key] = (expires_at, raw_json)

    def _get_raw(self, full_key: str) -> str | None:
        if self._client is not None:
            try:
                val = self._client.get(full_key)
                return str(val) if val is not None else None
            except Exception:
                pass
        with self._lock:
            entry = self._local_ttl.get(full_key)
            if entry is None:
                return None
            expires_at, raw_json = entry
            if time.monotonic() > expires_at:
                del self._local_ttl[full_key]
                return None
            return raw_json

    def _delete_prefix(self, prefix: str) -> int:
        removed = 0
        if self._client is not None:
            try:
                keys = list(self._client.scan_iter(match=f"{prefix}*"))
                if keys:
                    del_res = self._client.delete(*keys)
                    if isinstance(del_res, int):
                        removed += del_res
            except Exception:
                pass
        with self._lock:
            to_del = [k for k in self._local_ttl if k.startswith(prefix)]
            for k in to_del:
                del self._local_ttl[k]
                removed += 1
        return removed

    def set_run_progress(
        self,
        organisation_id: uuid.UUID,
        run_id: str,
        payload: dict[str, Any],
        ttl_seconds: int = 900,
    ) -> None:
        """Record TTL-bounded workflow progress snapshot strictly inside tenant scope."""
        full_key = self._run_key(organisation_id, run_id)
        self._set_raw(full_key, json.dumps(payload, default=str), ttl_seconds=ttl_seconds)

    def get_run_progress(
        self,
        organisation_id: uuid.UUID,
        run_id: str,
    ) -> dict[str, Any] | None:
        """Retrieve current workflow progress from Redis / ephemeral store."""
        raw = self._get_raw(self._run_key(organisation_id, run_id))
        if raw is None:
            return None
        try:
            loaded = json.loads(raw)
            return loaded if isinstance(loaded, dict) else None
        except json.JSONDecodeError:
            return None

    def set_cache_entry(
        self,
        organisation_id: uuid.UUID,
        namespace: str,
        key: str,
        payload: dict[str, Any],
        ttl_seconds: int = 300,
    ) -> None:
        """Store short-lived tenant cache entry."""
        self._set_raw(
            self._cache_key(organisation_id, namespace, key),
            json.dumps(payload, default=str),
            ttl_seconds=ttl_seconds,
        )

    def get_cache_entry(
        self,
        organisation_id: uuid.UUID,
        namespace: str,
        key: str,
    ) -> dict[str, Any] | None:
        """Fetch short-lived tenant cache entry if present and unexpired."""
        raw = self._get_raw(self._cache_key(organisation_id, namespace, key))
        if raw is None:
            return None
        try:
            loaded = json.loads(raw)
            return loaded if isinstance(loaded, dict) else None
        except json.JSONDecodeError:
            return None

    def invalidate_ticket(self, organisation_id: uuid.UUID, ticket_id: uuid.UUID) -> int:
        """Purge ticket-scoped ephemeral cache entries across Redis and fallback store."""
        return self._delete_prefix(self._cache_key(organisation_id, "ticket", str(ticket_id)))

    def invalidate_customer(self, organisation_id: uuid.UUID, customer_id: uuid.UUID) -> int:
        """Purge customer-scoped cache entries so deleted preferences never resurface."""
        return self._delete_prefix(self._cache_key(organisation_id, "customer", str(customer_id)))

    def invalidate_namespace(self, organisation_id: uuid.UUID, namespace: str) -> int:
        """Purge an entire cache namespace (e.g. 'emb_vec') strictly for one organisation."""
        return self._delete_prefix(self._cache_key(organisation_id, namespace, ""))


_SHARED_STORES: dict[str, RedisMemoryStore] = {}
_STORES_LOCK = threading.Lock()


def get_redis_store(settings: Settings) -> RedisMemoryStore:
    """Return process-wide tenant-safe RedisMemoryStore keyed by redis_url."""
    with _STORES_LOCK:
        store = _SHARED_STORES.get(settings.redis_url)
        if store is None:
            store = RedisMemoryStore(settings.redis_url)
            _SHARED_STORES[settings.redis_url] = store
        return store


def reset_redis_stores_for_tests() -> None:
    """Clear in-memory TTL mirrors between isolated unit tests."""
    with _STORES_LOCK:
        for store in _SHARED_STORES.values():
            with store._lock:
                store._local_ttl.clear()
