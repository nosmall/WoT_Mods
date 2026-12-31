# Optional custom builder image for Python 2.7.18 compilation/tests.
# tools/build.py uses python:2.7.18-slim directly with isolated :ro mounts.
FROM python:2.7.18-slim

RUN useradd -m -u 1000 builder
USER builder
WORKDIR /workspace
