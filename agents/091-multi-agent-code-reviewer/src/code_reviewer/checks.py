"""Deterministic static checks — no API key, no model required.

AST-based where possible so findings carry real line numbers and don't fire
on comments/strings that merely mention a dangerous name. A small regex layer
covers secrets and TODO markers. If the source doesn't parse, we still run the
regex layer and report the syntax error as a correctness finding.
"""
from __future__ import annotations

import ast
import re

from .models import Finding, Severity

SECRET_RE = re.compile(
    r"""(?ix)([a-z0-9_]*(?:password|passwd|api[_-]?key|secret|access[_-]?token|auth[_-]?token))
        \s*=\s*["']([^"']{4,})["']"""
)
PLACEHOLDERS = {"changeme", "example", "placeholder", "your-key-here", "xxxx", "test", "dummy"}
TODO_RE = re.compile(r"\b(TODO|FIXME|XXX|HACK)\b[:\s]*(.*)")
LONG_FUNCTION_LINES = 50
LONG_LINE_CHARS = 120


def _snippet(lines: list[str], line: int) -> str:
    return lines[line - 1].strip()[:160] if 1 <= line <= len(lines) else ""


def _f(lines, rule, cat, sev, line, title, msg, fix):
    return Finding(rule, cat, sev, line, title, msg, fix, snippet=_snippet(lines, line))


# ---------------------------------------------------------------- security
def security_checks(source: str, tree: ast.Module | None) -> list[Finding]:
    lines = source.splitlines()
    out: list[Finding] = []
    for i, line in enumerate(lines, 1):
        m = SECRET_RE.search(line)
        if m and m.group(2).lower() not in PLACEHOLDERS and "environ" not in line and "getenv" not in line:
            f = _f(lines, "SEC001", "security", Severity.CRITICAL, i,
                   "Hardcoded secret",
                   f"`{m.group(1)}` is assigned a literal value in source. "
                   "Secrets in code leak via repos, logs, and artifacts.",
                   "Load it from an environment variable or secret manager, "
                   "and rotate the exposed value.")
            f.snippet = re.sub(r"""(["'])[^"']*(["'])""", r"\1<redacted>\2", f.snippet)
            out.append(f)
    if tree is None:
        return out
    # Simple taint tracking: variables assigned a formatted string are
    # dangerous if they later reach execute() (query = f"..."; execute(query)).
    tainted = {t.id for n in ast.walk(tree) if isinstance(n, ast.Assign)
               and _is_formatted_string(n.value)
               for t in n.targets if isinstance(t, ast.Name)}
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = _call_name(node.func)
        line = node.lineno
        if name in {"eval", "exec"}:
            out.append(_f(lines, "SEC002", "security", Severity.CRITICAL, line,
                          f"Use of {name}()",
                          f"{name}() executes arbitrary code; any attacker-controlled "
                          "input becomes remote code execution.",
                          "Replace with ast.literal_eval for literals, or an explicit "
                          "dispatch table for commands."))
        elif name in {"pickle.loads", "pickle.load", "marshal.loads"}:
            out.append(_f(lines, "SEC003", "security", Severity.HIGH, line,
                          "Unsafe deserialization",
                          f"{name}() on untrusted data allows arbitrary code execution.",
                          "Use JSON or a signed/allow-listed format instead."))
        elif name == "yaml.load" and not _has_safe_loader(node):
            out.append(_f(lines, "SEC004", "security", Severity.HIGH, line,
                          "yaml.load without SafeLoader",
                          "yaml.load can construct arbitrary Python objects.",
                          "Use yaml.safe_load()."))
        elif name in {"hashlib.md5", "hashlib.sha1", "md5", "sha1"}:
            out.append(_f(lines, "SEC005", "security", Severity.MEDIUM, line,
                          "Weak hash algorithm",
                          f"{name} is broken for security purposes (collisions).",
                          "Use hashlib.sha256, or bcrypt/argon2 for passwords."))
        elif name.startswith("subprocess.") or name in {"os.system", "os.popen"}:
            if name in {"os.system", "os.popen"} or _kw_true(node, "shell"):
                out.append(_f(lines, "SEC006", "security", Severity.HIGH, line,
                              "Shell command execution",
                              "Running through a shell invites command injection "
                              "when any argument is user-controlled.",
                              "Pass an argv list with shell=False and validate inputs."))
        elif name.endswith((".execute", ".executemany", "execute", "executemany")) and node.args:
            if _is_formatted_string(node.args[0]) or (
                    isinstance(node.args[0], ast.Name) and node.args[0].id in tainted):
                out.append(_f(lines, "SEC007", "security", Severity.CRITICAL, line,
                              "SQL built by string formatting",
                              "Interpolating values into SQL enables SQL injection.",
                              "Use parameterized queries: execute(sql, (params,))."))
        elif name in {"requests.get", "requests.post", "requests.request"} and _kw_false(node, "verify"):
            out.append(_f(lines, "SEC008", "security", Severity.HIGH, line,
                          "TLS verification disabled",
                          "verify=False accepts any certificate (MITM risk).",
                          "Remove verify=False; pin a CA bundle if needed."))
    return out


def _call_name(func: ast.expr) -> str:
    parts = []
    while isinstance(func, ast.Attribute):
        parts.append(func.attr)
        func = func.value
    if isinstance(func, ast.Name):
        parts.append(func.id)
    return ".".join(reversed(parts))


def _kw_true(node: ast.Call, kw: str) -> bool:
    return any(k.arg == kw and isinstance(k.value, ast.Constant) and k.value.value is True
               for k in node.keywords)


def _kw_false(node: ast.Call, kw: str) -> bool:
    return any(k.arg == kw and isinstance(k.value, ast.Constant) and k.value.value is False
               for k in node.keywords)


def _has_safe_loader(node: ast.Call) -> bool:
    return any("SafeLoader" in ast.dump(k.value) for k in node.keywords) or (
        len(node.args) > 1 and "SafeLoader" in ast.dump(node.args[1]))


def _is_formatted_string(node: ast.expr) -> bool:
    if isinstance(node, ast.JoinedStr):  # f-string
        return any(isinstance(v, ast.FormattedValue) for v in node.values)
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Mod, ast.Add)):
        return True
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
            and node.func.attr == "format":
        return True
    return False


# -------------------------------------------------------------- correctness
def correctness_checks(source: str, tree: ast.Module | None) -> list[Finding]:
    lines = source.splitlines()
    out: list[Finding] = []
    if tree is None:
        return out
    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            out.append(_f(lines, "BUG001", "correctness", Severity.MEDIUM, node.lineno,
                          "Bare except clause",
                          "Bare `except:` swallows KeyboardInterrupt/SystemExit and "
                          "hides real bugs.",
                          "Catch the specific exception type and log it."))
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for default in list(node.args.defaults) + [d for d in node.args.kw_defaults if d]:
                if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                    out.append(_f(lines, "BUG002", "correctness", Severity.HIGH, node.lineno,
                                  "Mutable default argument",
                                  f"`{node.name}` has a mutable default that is shared "
                                  "across calls and accumulates state.",
                                  "Default to None and create the container inside."))
        elif isinstance(node, ast.Compare):
            for op, comp in zip(node.ops, node.comparators):
                if isinstance(op, (ast.Eq, ast.NotEq)) and isinstance(comp, ast.Constant) \
                        and comp.value is None:
                    out.append(_f(lines, "BUG003", "correctness", Severity.LOW, node.lineno,
                                  "Comparison to None with ==",
                                  "== None can be overridden by __eq__ and mislead.",
                                  "Use `is None` / `is not None`."))
        elif isinstance(node, ast.Call) and _call_name(node.func) == "open":
            pass  # handled below via parent scan would need context; kept simple
    # open() not used as a context manager (line-level heuristic, AST-confirmed call)
    with_lines = {n.lineno for n in ast.walk(tree) if isinstance(n, (ast.With, ast.AsyncWith))}
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and _call_name(node.func) == "open" \
                and not any(abs(node.lineno - w) == 0 for w in with_lines):
            # assignment form: f = open(...)  -> still flag; `with open` shares the line
            src_line = lines[node.lineno - 1] if node.lineno <= len(lines) else ""
            if "with " not in src_line and "return" not in src_line:
                out.append(_f(lines, "BUG004", "correctness", Severity.MEDIUM, node.lineno,
                              "File opened without context manager",
                              "The handle may leak if an exception occurs before close().",
                              "Use `with open(...) as f:`."))
    return out


# -------------------------------------------------------------------- style
def style_checks(source: str, tree: ast.Module | None) -> list[Finding]:
    lines = source.splitlines()
    out: list[Finding] = []
    for i, line in enumerate(lines, 1):
        m = TODO_RE.search(line)
        if m and ("#" in line[: m.start() + 1] or line.strip().startswith("#")):
            sev = Severity.MEDIUM if m.group(1) == "FIXME" else Severity.LOW
            out.append(_f(lines, "STY001", "style", sev, i,
                          f"{m.group(1)} marker left in code",
                          f"Unresolved {m.group(1)}: {m.group(2).strip() or '(no detail)'}",
                          "Resolve it or track it in an issue and link the issue here."))
        if len(line) > LONG_LINE_CHARS:
            out.append(_f(lines, "STY002", "style", Severity.LOW, i,
                          "Line too long",
                          f"{len(line)} chars (limit {LONG_LINE_CHARS}); hurts diffs and review.",
                          "Wrap the line or extract a named variable."))
    if tree is not None:
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                length = (node.end_lineno or node.lineno) - node.lineno + 1
                if length > LONG_FUNCTION_LINES:
                    out.append(_f(lines, "STY003", "style", Severity.MEDIUM, node.lineno,
                                  "Function too long",
                                  f"`{node.name}` is {length} lines "
                                  f"(limit {LONG_FUNCTION_LINES}); hard to test and review.",
                                  "Extract cohesive blocks into named helper functions."))
                if not ast.get_docstring(node) and not node.name.startswith("_"):
                    out.append(_f(lines, "STY004", "style", Severity.INFO, node.lineno,
                                  "Public function without docstring",
                                  f"`{node.name}` has no docstring; reviewers must "
                                  "reverse-engineer its contract.",
                                  "Add a one-line docstring: purpose, args, returns."))
    return out
