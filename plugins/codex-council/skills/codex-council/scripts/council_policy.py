"""Execution capabilities are separate from a collaborator's task or label.

Policy checks are metadata-only and fail closed. A successful read is evidence
of configuration at that instant, not an attestation of a later Codex process.
The sandbox constrains Codex command tools; it is not a whole-process security
boundary. In particular, read-only does not mean the rest of HOME is unreadable.
"""

from __future__ import annotations

import re
import shutil
import time
from dataclasses import asdict, dataclass
from typing import Any, Callable

from council_workspace import WorkspaceError

POLICY_KEYS = frozenset({"sandbox", "network", "external_tools", "continuity",
                         "required", "authorization", "workspace", "web_search"})
WORKSPACES = ("copy", "worktree", "live")
# The external surfaces of codex-cli that reach outside the command sandbox or
# install things. This is not a promise about tool classes a later Codex adds; a
# new surface needs its own review. multi_agent is deprecated (documented for the
# v1 tools). The v2 tools, whose spawn_agent can pick its own model and effort,
# obey agents.enabled (config_overrides) unless the user turned multi_agent_v2
# on, which takes precedence; so that feature is switched off too.
DISABLED_FEATURES = ("apps", "plugins", "browser_use", "browser_use_external",
                     "computer_use", "hooks", "multi_agent", "multi_agent_v2",
                     "image_generation",
                     "tool_suggest", "skill_mcp_dependency_install", "remote_plugin",
                     "workspace_dependencies")
# Codex splits a -c key on every "." and has no quoted-key syntax there, so only
# these names can be addressed; any other configured server blocks the run.
MCP_NAME = re.compile(r"[A-Za-z0-9_-]+")


class ServiceTierOverridden(WorkspaceError):
    """A higher-precedence configuration layer changes the checked model
    or tier; a fresh run directory cannot fix that."""


@dataclass(frozen=True)
class ExecutionPolicy:
    """Full access by default; parse_policy restricts a sandboxed role throughout."""
    sandbox: str = "bypass"
    network: bool = True
    external_tools: str = "native"
    continuity: str = "fresh"
    required: bool = True
    authorization: str | None = None
    workspace: str = "copy"
    web_search: bool = False


def parse_policy(value: Any = None) -> ExecutionPolicy:
    if value is None:
        return ExecutionPolicy()
    if not isinstance(value, dict) or set(value) - POLICY_KEYS:
        raise WorkspaceError("execution must be an object containing only "
                             + ", ".join(sorted(POLICY_KEYS)))
    if value.get("sandbox", "bypass") != "bypass":
        # Asking for a sandbox asks for a restricted role: the network and the
        # native tools, which work outside it, then have to be named.
        value = {"network": False, "external_tools": "deny", **value}
    policy = ExecutionPolicy(**value)
    if policy.sandbox not in ("read-only", "workspace-write", "bypass"):
        raise WorkspaceError("execution.sandbox must be read-only, workspace-write, or bypass")
    if policy.workspace not in WORKSPACES:
        raise WorkspaceError("execution.workspace must be copy, worktree, or live")
    if type(policy.network) is not bool or type(policy.required) is not bool:
        raise WorkspaceError("execution.network and execution.required must be booleans")
    if policy.external_tools not in ("deny", "native"):
        raise WorkspaceError("execution.external_tools must be deny or native")
    if type(policy.web_search) is not bool:
        raise WorkspaceError("execution.web_search must be a boolean")
    if policy.web_search and policy.external_tools == "native":
        raise WorkspaceError("execution.web_search is for external_tools=deny; native tools "
                             "already follow the user's own web search setting")
    if policy.continuity not in ("fresh", "resume"):
        raise WorkspaceError("execution.continuity must be fresh or resume")
    if policy.authorization is not None and (
            not isinstance(policy.authorization, str) or not policy.authorization.strip()):
        raise WorkspaceError("execution.authorization must be a nonempty string")
    if policy.workspace != "copy":
        if policy.sandbox == "read-only":
            raise WorkspaceError(f"execution.workspace={policy.workspace} requires "
                                 "workspace-write or bypass")
        if not policy.authorization:
            target = ("edit the working tree" if policy.workspace == "live"
                      else "add a Git worktree and branch to the repository")
            raise WorkspaceError(f"execution.workspace={policy.workspace} requires "
                                 "execution.authorization explaining the user's "
                                 f"permission to {target}")
    if policy.sandbox == "bypass" and not policy.network:
        raise WorkspaceError("bypass cannot enforce network=false; use sandbox read-only or "
                             "workspace-write to keep a role's commands off the network")
    if policy.sandbox == "read-only" and policy.network:
        raise WorkspaceError("network access requires workspace-write or bypass")
    return policy


def effects_possible(policy: ExecutionPolicy | None) -> bool:
    """Whether a tool call under this policy can leave effects behind.

    codex exec --json does not report every tool call (a sandbox-denied
    code-mode command emits no item), so the event stream cannot prove that
    no tool ran. Only a read-only sandbox with external tools denied (and so
    no network) makes an unseen call harmless to repeat.
    """
    return policy is not None and (policy.sandbox != "read-only"
                                   or policy.external_tools != "deny")


def policy_dict(value: Any = None) -> dict[str, Any]:
    policy = asdict(parse_policy(value))
    # Preserve the normalized contract hash of previously prepared runs.
    if policy["workspace"] == "copy":
        del policy["workspace"]
    if not policy["web_search"]:
        del policy["web_search"]
    return policy


def web_search_mode(policy: ExecutionPolicy) -> str:
    """Cached search answers from OpenAI's index: the query goes to the provider
    that already holds the prompt, no page is fetched live, and the command
    sandbox keeps its own network setting."""
    return "cached" if policy.web_search else "disabled"


def config_overrides(policy: ExecutionPolicy, mcp_names: tuple[str, ...] = ()
                     ) -> tuple[str, ...]:
    mode = "danger-full-access" if policy.sandbox == "bypass" else policy.sandbox
    overrides = [f'sandbox_mode="{mode}"', 'approval_policy="never"',
                 "sandbox_workspace_write.writable_roots=[]",
                 "sandbox_workspace_write.exclude_slash_tmp=true",
                 "sandbox_workspace_write.exclude_tmpdir_env_var=true",
                 f"sandbox_workspace_write.network_access={str(policy.network).lower()}"]
    if policy.external_tools == "deny":
        # Memories carry earlier sessions into a fresh contribution.
        overrides.append("features.memories=false")
    if policy.workspace == "copy":
        # The copy lives in the run directory: markers would climb into
        # unrelated parents. Live and worktree roles resolve natively.
        overrides.append("project_root_markers=[]")
    if policy.external_tools == "deny":
        overrides.extend(f"features.{name}=false" for name in DISABLED_FEATURES)
        overrides.append("agents.enabled=false")
        overrides.append(f'web_search="{web_search_mode(policy)}"')
        # notify runs a host program after every turn, outside the sandbox.
        overrides.append("notify=[]")
        for name in mcp_names:
            if not MCP_NAME.fullmatch(name):
                raise WorkspaceError(
                    "a configured MCP server name cannot be disabled with a Codex -c "
                    "override (only letters, digits, '_' and '-' are addressable); "
                    "external-tool isolation cannot be established")
            overrides.append(f"mcp_servers.{name}.enabled=false")
    return tuple(overrides)


def command_options(policy: ExecutionPolicy, overrides: tuple[str, ...] = ()
                    ) -> list[str]:
    if policy.sandbox == "bypass":
        result = ["--dangerously-bypass-approvals-and-sandbox"]
    else:
        # A user or project execpolicy rule with decision="allow" runs the
        # matching command outside the sandbox; never load those rules.
        result = ["--sandbox", policy.sandbox, "--ignore-rules"]
    for setting in overrides or config_overrides(policy):
        result.extend(("-c", setting))
    return result


def _at(data: dict[str, Any], path: str) -> Any:
    current: Any = data
    for key in path.split("."):
        if not isinstance(current, dict) or key not in current:
            return None
        current = current[key]
    return current


def validate_observed(config: Any, policy: ExecutionPolicy,
                      mcp_names: tuple[str, ...]) -> None:
    if not isinstance(config, dict):
        raise WorkspaceError("Codex did not return a usable execution configuration")
    expected: dict[str, Any] = {
        "sandbox_mode": "danger-full-access" if policy.sandbox == "bypass" else policy.sandbox,
        "approval_policy": "never",
    }
    if policy.workspace == "copy":
        expected["project_root_markers"] = []
    if policy.sandbox == "workspace-write":
        expected.update({
            "sandbox_workspace_write.writable_roots": [],
            "sandbox_workspace_write.exclude_slash_tmp": True,
            "sandbox_workspace_write.exclude_tmpdir_env_var": True,
            "sandbox_workspace_write.network_access": policy.network,
        })
    if policy.external_tools == "deny":
        expected["features.memories"] = False
        expected.update({f"features.{name}": False for name in DISABLED_FEATURES})
        expected["agents.enabled"] = False
        expected["web_search"] = web_search_mode(policy)
        expected["notify"] = []
    for key, wanted in expected.items():
        actual = _at(config, key)
        if key == "features.multi_agent_v2" and isinstance(actual, dict):
            actual = actual.get("enabled")  # Codex also accepts a table for this one
        if type(actual) is not type(wanted) or actual != wanted:
            raise WorkspaceError(f"Codex cannot establish requested execution policy: {key}")
    if policy.external_tools == "deny":
        servers = config.get("mcp_servers")
        if not isinstance(servers, dict) or set(servers) != set(mcp_names):
            raise WorkspaceError("MCP inventory changed or is unknown; prepare policy again")
        if any(not isinstance(value, dict) or value.get("enabled") is not False
               for value in servers.values()):
            raise WorkspaceError("an MCP server is not explicitly disabled")


def validate_requirements(requirements: Any, policy: ExecutionPolicy) -> None:
    """Refuse when managed requirements forbid what this policy sends."""
    if requirements is None:
        return
    if not isinstance(requirements, dict):
        raise WorkspaceError("Codex returned unusable managed requirements")
    mode = "danger-full-access" if policy.sandbox == "bypass" else policy.sandbox
    wanted = [("allowedSandboxModes", mode), ("allowedApprovalPolicies", "never")]
    if policy.external_tools == "deny":
        wanted.append(("allowedWebSearchModes", web_search_mode(policy)))
    for key, value in wanted:
        allowed = requirements.get(key)
        if allowed is not None and (not isinstance(allowed, list) or value not in allowed):
            raise WorkspaceError(f"managed requirements forbid the requested policy: {key}")
    features = requirements.get("featureRequirements")
    if features is None:
        return
    if not isinstance(features, dict):
        raise WorkspaceError("managed requirements: unusable featureRequirements")
    # Native external tools leave the user's own harness as configured.
    disabled = ("memories", *DISABLED_FEATURES) if policy.external_tools == "deny" else ()
    for name in disabled:
        if features.get(name) is True:
            raise WorkspaceError(f"managed requirements force a disabled feature on: {name}")


def inspect_policy(root: str, policy: ExecutionPolicy, *,
                   reader: Callable[[str, tuple[str, ...]], tuple[dict[str, Any], Any]]
                   | None = None) -> dict[str, Any]:
    """Read -> enumerate MCP names -> reread with all requested restrictions.

    The reader returns (effective config, managed requirements). No credentials,
    endpoint values, or raw config leave this function. Metadata unavailability
    blocks a restricted execution instead of enabling bypass.
    """
    if reader is None:
        reader = _read_config
    # A searching role is first read without its own web_search override, so that
    # a user who turned search off is refused here instead of overruled.
    first, requirements = reader(root, tuple(
        item for item in config_overrides(policy)
        if not (policy.web_search and item.startswith("web_search="))))
    validate_requirements(requirements, policy)
    if policy.web_search and first.get("web_search") == "disabled":
        raise WorkspaceError("execution.web_search: the user's Codex configuration turns web "
                             "search off; drop the option or ask the user")
    servers = first.get("mcp_servers")
    if policy.external_tools == "deny" and not isinstance(servers, dict):
        raise WorkspaceError("Codex did not expose an MCP inventory; isolation unverified")
    names = tuple(servers) if isinstance(servers, dict) else ()
    if not all(isinstance(name, str) for name in names):
        raise WorkspaceError("invalid MCP inventory")
    names = tuple(sorted(names))
    overrides = config_overrides(policy, names)
    observed, requirements = reader(root, overrides)
    validate_requirements(requirements, policy)
    validate_observed(observed, policy, names)
    return {"requested": asdict(policy), "overrides": list(overrides),
            "attestation": "configuration-observed-not-exec-attested",
            "external_tools": policy.external_tools,
            "cwd": root, "checked_at": time.time()}


def inspect_service_tier(root: str, overrides: tuple[str, ...], *,
                         policy: ExecutionPolicy,
                         model: str | None, effort: str | None, tier: str,
                         native_model: str | None) -> dict[str, Any]:
    """Observe the final invocation's model/tier, including managed layers.

    Advertisement alone is insufficient: managed configuration can outrank
    CLI overrides. Use the same cwd, safety restrictions, and selection
    settings as the worker. This is configuration evidence, not a serving-tier
    attestation, and never edits config.toml or returns raw configuration.
    """
    from council_discovery import _service_tier_id

    settings = list(overrides)
    if model is not None:
        settings.append(f'model="{model}"')
    if effort is not None:
        settings.append(f'model_reasoning_effort="{effort}"')
    settings.append(f'service_tier="{tier}"')
    observed, requirements = _read_config(root, tuple(settings))
    validate_requirements(requirements, policy)
    # Use the inventory disabled by config_overrides, not the final read's
    # potentially changed set. MCP_NAME excludes dots.
    names = tuple(item.split(".")[1] for item in overrides if item.startswith("mcp_servers."))
    validate_observed(observed, policy, names)
    expected_model = model or native_model
    if expected_model is None or observed.get("model") != expected_model:
        raise ServiceTierOverridden(
            "requested service tier cannot be established: "
            "effective model differs from the checked catalog model")
    actual = observed.get("service_tier")
    if not isinstance(actual, str) or _service_tier_id(actual) != _service_tier_id(tier):
        raise ServiceTierOverridden(
            "requested service tier cannot be established: "
            "effective service_tier differs from the sent override")
    return {"sent_service_tier": tier, "request_tier": _service_tier_id(tier),
            "checked_model": expected_model, "cwd": root, "checked_at": time.time(),
            "attestation": "configuration-observed-not-exec-attested"}


def _read_config(root: str, overrides: tuple[str, ...]) -> tuple[dict[str, Any], Any]:
    # Imported lazily so pure policy/workspace tests need no runner installation.
    from council_discovery import _app_server_session

    executable = shutil.which("codex")
    if executable is None:
        raise WorkspaceError("Codex CLI is not installed")
    try:
        with _app_server_session(executable, time.monotonic() + 20,
                                 cwd=root, config_overrides=overrides) as session:
            session.request("initialize", {
                "clientInfo": {"name": "codex-council-policy", "version": "1"},
                "capabilities": {"experimentalApi": False},
            })
            session.notify("initialized")
            result = session.request("config/read", {"cwd": root, "includeLayers": False})
            managed = session.request("configRequirements/read", None)
            if session.server_requests:
                raise WorkspaceError("unexpected server request during policy inspection")
            config = result.get("config") if isinstance(result, dict) else None
            if not isinstance(config, dict):
                raise WorkspaceError("config/read did not return an object")
            if not isinstance(managed, dict) or "requirements" not in managed:
                raise WorkspaceError("configRequirements/read did not return an object")
            return config, managed["requirements"]
    except WorkspaceError:
        raise
    except Exception as exc:
        # App-server errors may carry credentials. Expose only discovery's
        # machine-safe problem/stderr categories, never raw bodies or stderr.
        problem = getattr(exc, "problem", None)
        detail = getattr(exc, "detail", None)
        category = ":".join(str(part) for part in (problem, detail) if part) or type(exc).__name__
        raise WorkspaceError(f"execution policy inspection failed ({category})") from None
