# Sandbox image for executing learner-submitted Python.
#
# Hardening invariants — DO NOT relax without re-reading docs/security.md:
#   - non-root user 1000:1000 (the runner runs as `coach`, not root)
#   - container is launched with --network none, --read-only, --cap-drop=ALL,
#     no-new-privileges, mem_limit, pids_limit, and a wall-clock timeout
#     (those flags live on the host side, see backend/app/services/sandbox_runner.py)
#   - this image contains only the Python runtime + the test harness.
#     No pip, no curl/wget, no compiler, no shell utilities the user can chain.
#
# OPS — pin to a digest before any non-local use:
#   docker pull python:3.11.11-slim-bookworm
#   docker inspect --format='{{index .RepoDigests 0}}' python:3.11.11-slim-bookworm
# then replace the FROM line with `FROM python@sha256:<digest>`.
FROM python:3.11.11-slim-bookworm

# Non-root user matching the uid:gid the host launches the container with.
# Using a fixed numeric id keeps host bind-mount permissions predictable.
RUN groupadd --gid 1000 coach \
    && useradd --uid 1000 --gid 1000 --no-create-home --shell /usr/sbin/nologin coach \
    && mkdir -p /work \
    && chown 1000:1000 /work

# The harness lives in /sandbox so /work stays owned exclusively by user code.
COPY --chown=root:root runner.py /sandbox/runner.py
RUN chmod 555 /sandbox/runner.py

USER 1000:1000
WORKDIR /work

# Hardened Python defaults: no .pyc writes (read-only rootfs would reject them),
# unbuffered stdout so partial output reaches the host before a TLE kill, no
# implicit site lookup that could pick up a writable /tmp shim.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONNOUSERSITE=1 \
    PYTHONHASHSEED=0

ENTRYPOINT ["python", "-I", "/sandbox/runner.py"]
