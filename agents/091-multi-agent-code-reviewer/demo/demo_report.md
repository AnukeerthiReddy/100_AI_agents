# Code review: `samples/vulnerable_app.py`

**Verdict:** REQUEST CHANGES — critical/high findings must be fixed before merge

**Agents run:** parse → security_reviewer → correctness_reviewer → style_reviewer → coordinator
**LLM reviewer:** skipped (mock mode)

| Severity | Count |
|---|---|
| 🔴 critical | 4 |
| 🟠 high | 3 |
| 🟡 medium | 4 |
| 🔵 low | 2 |
| ⚪ info | 7 |

## Findings

### 🔴 [CRITICAL] Hardcoded secret — line 9 (`SEC001`, security, via security_reviewer)

`API_KEY` is assigned a literal value in source. Secrets in code leak via repos, logs, and artifacts.

```python
API_KEY = "<redacted>"
```
**Fix:** Load it from an environment variable or secret manager, and rotate the exposed value.

### 🔴 [CRITICAL] Hardcoded secret — line 10 (`SEC001`, security, via security_reviewer)

`DB_PASSWORD` is assigned a literal value in source. Secrets in code leak via repos, logs, and artifacts.

```python
DB_PASSWORD = "<redacted>"
```
**Fix:** Load it from an environment variable or secret manager, and rotate the exposed value.

### 🔴 [CRITICAL] SQL built by string formatting — line 15 (`SEC007`, security, via security_reviewer)

Interpolating values into SQL enables SQL injection.

```python
return conn.execute(query).fetchone()
```
**Fix:** Use parameterized queries: execute(sql, (params,)).

### 🔴 [CRITICAL] Use of eval() — line 33 (`SEC002`, security, via security_reviewer)

eval() executes arbitrary code; any attacker-controlled input becomes remote code execution.

```python
return eval(expression)
```
**Fix:** Replace with ast.literal_eval for literals, or an explicit dispatch table for commands.

### 🟠 [HIGH] Mutable default argument — line 18 (`BUG002`, correctness, via correctness_reviewer)

`run_report` has a mutable default that is shared across calls and accumulates state.

```python
def run_report(report_name, options=[]):
```
**Fix:** Default to None and create the container inside.

### 🟠 [HIGH] Shell command execution — line 20 (`SEC006`, security, via security_reviewer)

Running through a shell invites command injection when any argument is user-controlled.

```python
subprocess.run(f"generate-report {report_name}", shell=True)
```
**Fix:** Pass an argv list with shell=False and validate inputs.

### 🟠 [HIGH] Unsafe deserialization — line 25 (`SEC003`, security, via security_reviewer)

pickle.loads() on untrusted data allows arbitrary code execution.

```python
return pickle.loads(blob)
```
**Fix:** Use JSON or a signed/allow-listed format instead.

### 🟡 [MEDIUM] Weak hash algorithm — line 29 (`SEC005`, security, via security_reviewer)

hashlib.md5 is broken for security purposes (collisions).

```python
return hashlib.md5(password.encode()).hexdigest()
```
**Fix:** Use hashlib.sha256, or bcrypt/argon2 for passwords.

### 🟡 [MEDIUM] File opened without context manager — line 37 (`BUG004`, correctness, via correctness_reviewer)

The handle may leak if an exception occurs before close().

```python
f = open(path)
```
**Fix:** Use `with open(...) as f:`.

### 🟡 [MEDIUM] Bare except clause — line 40 (`BUG001`, correctness, via correctness_reviewer)

Bare `except:` swallows KeyboardInterrupt/SystemExit and hides real bugs.

```python
except:
```
**Fix:** Catch the specific exception type and log it.

### 🟡 [MEDIUM] FIXME marker left in code — line 45 (`STY001`, style, via style_reviewer)

Unresolved FIXME: rate limiting is missing entirely

```python
# FIXME: rate limiting is missing entirely
```
**Fix:** Resolve it or track it in an issue and link the issue here.

### 🔵 [LOW] TODO marker left in code — line 44 (`STY001`, style, via style_reviewer)

Unresolved TODO: add authentication before shipping this endpoint

```python
# TODO: add authentication before shipping this endpoint
```
**Fix:** Resolve it or track it in an issue and link the issue here.

### 🔵 [LOW] Comparison to None with == — line 48 (`BUG003`, correctness, via correctness_reviewer)

== None can be overridden by __eq__ and mislead.

```python
if user == None:
```
**Fix:** Use `is None` / `is not None`.

### ⚪ [INFO] Public function without docstring — line 13 (`STY004`, style, via style_reviewer)

`get_user` has no docstring; reviewers must reverse-engineer its contract.

```python
def get_user(conn, username):
```
**Fix:** Add a one-line docstring: purpose, args, returns.

### ⚪ [INFO] Public function without docstring — line 18 (`STY004`, style, via style_reviewer)

`run_report` has no docstring; reviewers must reverse-engineer its contract.

```python
def run_report(report_name, options=[]):
```
**Fix:** Add a one-line docstring: purpose, args, returns.

### ⚪ [INFO] Public function without docstring — line 24 (`STY004`, style, via style_reviewer)

`load_session` has no docstring; reviewers must reverse-engineer its contract.

```python
def load_session(blob):
```
**Fix:** Add a one-line docstring: purpose, args, returns.

### ⚪ [INFO] Public function without docstring — line 28 (`STY004`, style, via style_reviewer)

`hash_password` has no docstring; reviewers must reverse-engineer its contract.

```python
def hash_password(password):
```
**Fix:** Add a one-line docstring: purpose, args, returns.

### ⚪ [INFO] Public function without docstring — line 32 (`STY004`, style, via style_reviewer)

`calculate` has no docstring; reviewers must reverse-engineer its contract.

```python
def calculate(expression):
```
**Fix:** Add a one-line docstring: purpose, args, returns.

### ⚪ [INFO] Public function without docstring — line 36 (`STY004`, style, via style_reviewer)

`read_config` has no docstring; reviewers must reverse-engineer its contract.

```python
def read_config(path):
```
**Fix:** Add a one-line docstring: purpose, args, returns.

### ⚪ [INFO] Public function without docstring — line 46 (`STY004`, style, via style_reviewer)

`handle_request` has no docstring; reviewers must reverse-engineer its contract.

```python
def handle_request(request):
```
**Fix:** Add a one-line docstring: purpose, args, returns.

